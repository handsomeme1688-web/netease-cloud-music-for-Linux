"""Network-free checks for GitHub metadata and the desktop notification policy."""

from http.client import HTTPException
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import release_updates as updates


class Releases(unittest.TestCase):
    def latest(self, data, current="1.4.2", status=200):
        with patch.object(updates, "HTTPSConnection") as connect:
            conn = connect.return_value
            response = conn.getresponse.return_value
            response.status = status
            response.read.return_value = data if isinstance(data, bytes) else json.dumps(data).encode()
            result = updates.latest_update(current)
            connect.assert_called_once_with("api.github.com", timeout=12)
            self.assertEqual(conn.request.call_args.args, ("GET", f"/repos/{updates.REPO}/releases/latest"))
            self.assertEqual(set(conn.request.call_args.kwargs["headers"]), {"Accept", "User-Agent"})
            conn.close.assert_called_once()
            return result

    def test_numeric_order_and_fixed_destination(self):
        release = self.latest({"tag_name": "v1.4.10", "html_url": "https://example.org/"})
        self.assertEqual(release.version, "1.4.10")
        self.assertEqual(release.url, f"https://github.com/{updates.REPO}/releases/tag/v1.4.10")
        self.assertTrue(self.latest({"tag_name": "2.0.0"}))
        for tag in ("1.4.2", "v1.4.2", "v1.3.99", "0.99.99"):
            self.assertIsNone(self.latest({"tag_name": tag}))

    def test_ignore_unpublished_releases(self):
        for flag in ("draft", "prerelease"):
            self.assertIsNone(self.latest({"tag_name": "v2.0.0", flag: True}))

    def test_malformed_tags_and_responses(self):
        for tag in (None, 5, "v1.5.0/other", "v2.0.0-beta", "v2.3.0?test", "1.5.0\n"):
            with self.assertRaises(ValueError):
                self.latest({"tag_name": tag})
        for response in ([], b"{", b" " * 524289):
            with self.assertRaises(ValueError):
                self.latest(response)
        for status in (302, 403, 404, 429, 502):
            with self.assertRaises(HTTPException):
                self.latest({}, status=status)

    def test_show_changes_without_commands_and_markdown(self):
        text = ("## 新版功能\n- 加入 **更新**\n- 修复 [图标](https://example.com)\n"
                "\n~~~sh\nsudo apt update\n~~~\n## 安装\n- 步骤\n")
        self.assertEqual(updates.highlights(text), "•  加入 更新\n•  修复 图标")
        self.assertEqual(updates.highlights("普通说明"), "普通说明")
        self.assertTrue(updates.highlights(""))
        self.assertLessEqual(len(updates.highlights("a" * 5000)), 901)


class UpdatePolicy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "updates.json"
        self.status, self.notify = Mock(), Mock()
        self.timer = self.mock(updates, "GLib")
        self.timer.timeout_add_seconds.return_value = 12
        self.thread = self.mock(updates.threading, "Thread")
        self.now = self.mock(updates.time, "time")
        self.now.return_value = 1700000000
        self.release = updates.Release("v1.4.3", "更新说明")
        self.checker = self.create_checker()

    def mock(self, target, name):
        mocked = patch.object(target, name)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def create_checker(self):
        return updates.UpdateChecker(self.path, "1.4.2", self.status, self.notify)

    def test_startup_checks_in_background_then_hourly(self):
        self.timer.timeout_add_seconds.assert_called_once_with(10, self.checker._automatic)
        self.assertFalse(self.checker._automatic())
        self.thread.assert_called_once_with(target=self.checker._fetch, daemon=True)
        self.thread.return_value.start.assert_called_once()
        with patch.object(updates, "latest_update", return_value=self.release):
            self.checker._fetch()
        self.timer.idle_add.assert_called_once_with(self.checker._finish, self.release, False)
        self.assertFalse(self.notify.called)
        self.checker._finish(self.release, False)
        self.notify.assert_called_once_with(self.release)
        self.timer.timeout_add_seconds.assert_called_with(3600, self.checker._automatic)

    def test_snooze_survives_restart_and_expires(self):
        self.checker._finish(self.release, False)
        self.now.return_value += 86399
        self.create_checker()._finish(self.release, False)
        self.assertEqual(self.notify.call_count, 1)
        self.now.return_value += 1
        self.create_checker()._finish(self.release, False)
        self.assertEqual(self.notify.call_count, 2)

    def test_skip_is_version_specific_and_manual_check_overrides(self):
        self.checker.skip(self.release)
        self.now.return_value += 86401
        checker = self.create_checker()
        checker._finish(self.release, False)
        self.notify.assert_not_called()
        checker.check()
        checker._finish(self.release, False)
        self.notify.assert_called_once_with(self.release)
        other = updates.Release("v1.5.0", "")
        checker._finish(other, False)
        self.notify.assert_called_with(other)

    def test_no_duplicates_and_inflight_manual_feedback(self):
        self.checker._automatic()
        self.checker.check()
        self.checker.check()
        self.thread.assert_called_once()
        self.checker._finish(None, False)
        self.assertIn("最新版本", self.status.call_args.args[-1])
        self.assertFalse(self.notify.called)

    def test_disabled_during_check_and_manual_only_after_restart(self):
        self.checker._automatic()
        self.checker.set_enabled(False)
        self.checker._finish(self.release, False)
        self.notify.assert_not_called()
        checker = self.create_checker()
        self.assertFalse(checker.enabled or checker.timer)
        checker.check()
        checker._finish(self.release, False)
        self.notify.assert_called_once_with(self.release)
        self.assertFalse(checker.timer)
        checker.set_enabled(True)
        self.assertTrue(self.create_checker().timer)

    def test_failure_is_silent_except_manual(self):
        self.checker._automatic()
        with patch.object(updates, "latest_update", side_effect=TimeoutError):
            self.checker._fetch()
        self.timer.idle_add.assert_called_once_with(self.checker._finish, None, True)
        self.checker._finish(None, True)
        self.assertEqual(self.status.call_args.args[-1], "")
        self.checker.check()
        self.checker._finish(None, True)
        self.assertIn("稍后重试", self.status.call_args.args[-1])
        self.assertFalse(self.notify.called)

    def test_late_result_cannot_reopen_window(self):
        self.checker.check()
        self.checker.close()
        self.checker._finish(self.release, False)
        self.assertFalse(self.notify.called or self.checker.timer)
        self.timer.source_remove.assert_called_once_with(12)
