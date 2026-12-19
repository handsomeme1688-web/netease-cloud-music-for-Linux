"""WebKitGTK sandbox preflight checks and explicit fallback policy."""

import io
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import app


class SandboxPolicyTests(unittest.TestCase):
    def test_sandbox_override_reads_app_and_webkit_env_vars(self):
        self.assertIsNone(app.sandbox_override({}))
        for value in ("0", "false", "off", "OFF", "no", "disabled"):
            self.assertIs(app.sandbox_override({"NETEASE_MUSIC_SANDBOX": value}), False)
        for value in ("1", "true", "on", "ON", "yes", "enabled"):
            self.assertIs(app.sandbox_override({"NETEASE_MUSIC_SANDBOX": value}), True)
        self.assertIs(app.sandbox_override({"WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS": "1"}), False)
        self.assertIsNone(app.sandbox_override({"WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS": "0"}))
        self.assertIs(
            app.sandbox_override({
                "NETEASE_MUSIC_SANDBOX": "on",
                "WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS": "1",
            }),
            True,
        )

    def test_apparmor_sysctl_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            sysctl = Path(directory) / "apparmor_restrict_unprivileged_userns"
            self.assertFalse(app.apparmor_restricts_userns(sysctl))
            sysctl.write_text("0\n", encoding="utf-8")
            self.assertFalse(app.apparmor_restricts_userns(sysctl))
            sysctl.write_text("1\n", encoding="utf-8")
            self.assertTrue(app.apparmor_restricts_userns(sysctl))

    def test_probe_reports_apparmor_uid_map_permission_denied(self):
        def fake_run(command, **_kwargs):
            self.assertEqual(command[:4], ["/usr/bin/bwrap", "--ro-bind", "/", "/"])
            return SimpleNamespace(
                returncode=1,
                stdout="",
                stderr="bwrap: setting up uid map: Permission denied\n",
            )

        issue = app.probe_webkit_sandbox(
            which=lambda name: f"/usr/bin/{name}",
            run=fake_run,
            apparmor_restricted=True,
        )

        self.assertIsNotNone(issue)
        self.assertTrue(issue["apparmor_restricted"])
        self.assertIn("uid map: Permission denied", issue["detail"])

    def test_probe_ignores_healthy_missing_or_unrelated_bwrap_results(self):
        self.assertIsNone(app.probe_webkit_sandbox(which=lambda _name: None))
        self.assertIsNone(app.probe_webkit_sandbox(
            which=lambda name: f"/usr/bin/{name}",
            run=lambda *_a, **_k: SimpleNamespace(returncode=0, stdout="", stderr=""),
            apparmor_restricted=True,
        ))
        self.assertIsNone(app.probe_webkit_sandbox(
            which=lambda name: f"/usr/bin/{name}",
            run=Mock(side_effect=subprocess.TimeoutExpired(["bwrap"], 3)),
            apparmor_restricted=True,
        ))
        self.assertIsNone(app.probe_webkit_sandbox(
            which=lambda name: f"/usr/bin/{name}",
            run=lambda *_a, **_k: SimpleNamespace(returncode=2, stdout="", stderr="unknown option"),
            apparmor_restricted=False,
        ))

    def test_check_summary_describes_sandbox_states(self):
        self.assertEqual(
            app.sandbox_check_summary(environ={"NETEASE_MUSIC_SANDBOX": "off"}, probe=Mock(side_effect=AssertionError)),
            "网页沙箱：已关闭（由环境变量指定）",
        )
        self.assertEqual(
            app.sandbox_check_summary(environ={}, probe=lambda: None),
            "网页沙箱：可用",
        )
        self.assertEqual(
            app.sandbox_check_summary(environ={"NETEASE_MUSIC_SANDBOX": "on"}, probe=lambda: None),
            "网页沙箱：强制开启",
        )
        restricted = app.sandbox_check_summary(
            environ={},
            probe=lambda: {"detail": "bwrap: setting up uid map: Permission denied", "apparmor_restricted": True},
        )
        self.assertIn("AppArmor", restricted)
        self.assertIn("NETEASE_MUSIC_SANDBOX=off", restricted)

    def test_resolve_policy_does_not_silently_disable_sandbox(self):
        issue = {"detail": "bwrap: setting up uid map: Permission denied", "apparmor_restricted": True}
        application = SimpleNamespace(
            sandbox_enabled=True,
            startup_aborted=False,
            prompt_sandbox_fallback=Mock(return_value=False),
        )
        stderr = io.StringIO()

        with patch("sys.stderr", stderr):
            proceed = app.MusicApplication.resolve_sandbox_policy(
                application, probe=lambda: issue, environ={},
            )

        self.assertFalse(proceed)
        self.assertTrue(application.startup_aborted)
        self.assertTrue(application.sandbox_enabled)
        application.prompt_sandbox_fallback.assert_called_once()
        self.assertTrue(application.prompt_sandbox_fallback.call_args.kwargs["allow_continue"])
        self.assertIn("AppArmor", stderr.getvalue())
        self.assertIn("uid map: Permission denied", stderr.getvalue())

    def test_resolve_policy_allows_explicit_user_confirmation_to_continue(self):
        issue = {"detail": "bwrap: setting up uid map: Permission denied", "apparmor_restricted": True}
        application = SimpleNamespace(
            sandbox_enabled=True,
            startup_aborted=False,
            prompt_sandbox_fallback=Mock(return_value=True),
        )

        with patch("sys.stderr", io.StringIO()):
            proceed = app.MusicApplication.resolve_sandbox_policy(
                application, probe=lambda: issue, environ={},
            )

        self.assertTrue(proceed)
        self.assertFalse(application.startup_aborted)
        self.assertFalse(application.sandbox_enabled)

    def test_resolve_policy_strict_on_forbids_fallback(self):
        issue = {"detail": "bwrap: setting up uid map: Permission denied", "apparmor_restricted": True}
        application = SimpleNamespace(
            sandbox_enabled=True,
            startup_aborted=False,
            prompt_sandbox_fallback=Mock(return_value=False),
        )

        with patch("sys.stderr", io.StringIO()):
            proceed = app.MusicApplication.resolve_sandbox_policy(
                application, probe=lambda: issue, environ={"NETEASE_MUSIC_SANDBOX": "on"},
            )

        self.assertFalse(proceed)
        self.assertTrue(application.startup_aborted)
        self.assertFalse(application.prompt_sandbox_fallback.call_args.kwargs["allow_continue"])

    def test_resolve_policy_explicit_off_skips_probe_and_prompt(self):
        probe = Mock()
        application = SimpleNamespace(
            sandbox_enabled=True,
            startup_aborted=False,
            prompt_sandbox_fallback=Mock(),
        )

        proceed = app.MusicApplication.resolve_sandbox_policy(
            application, probe=probe, environ={"NETEASE_MUSIC_SANDBOX": "off"},
        )

        self.assertTrue(proceed)
        self.assertFalse(application.sandbox_enabled)
        probe.assert_not_called()
        application.prompt_sandbox_fallback.assert_not_called()

    def test_aborted_startup_skips_window_creation(self):
        application = SimpleNamespace(startup_aborted=True, main_window=None)
        with patch.object(app, "MusicWindow") as window_cls:
            app.MusicApplication.do_activate(application)
        window_cls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
