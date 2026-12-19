"""X11 + NVIDIA compositing fallback detection and override controls."""

from pathlib import Path
import tempfile
import unittest

import app


class CompositingPolicyTests(unittest.TestCase):
    def test_is_x11_session_handles_x11_wayland_backend_and_headless(self):
        self.assertTrue(app.is_x11_session({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}))
        self.assertTrue(app.is_x11_session({"DISPLAY": ":0"}))
        self.assertTrue(app.is_x11_session({
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": "wayland-0",
            "DISPLAY": ":0",
            "GDK_BACKEND": "x11",
        }))
        self.assertFalse(app.is_x11_session({
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": "wayland-0",
            "DISPLAY": ":0",
            "GDK_BACKEND": "wayland,x11",
        }))
        self.assertTrue(app.is_x11_session({
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": "",
            "DISPLAY": ":0",
            "GDK_BACKEND": "wayland,x11",
        }))
        self.assertFalse(app.is_x11_session({"XDG_SESSION_TYPE": "x11", "DISPLAY": ""}))
        self.assertFalse(app.is_x11_session({"DISPLAY": "", "WAYLAND_DISPLAY": ""}))

    def test_nvidia_proprietary_driver_detection_ignores_nouveau_and_other_gpus(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            version = root / "nvidia-version"
            drm = root / "drm"
            drm.mkdir()
            (drm / "card0" / "device").mkdir(parents=True)
            (drm / "card0" / "device" / "uevent").write_text("DRIVER=nouveau\n", encoding="utf-8")
            (drm / "card0-DP-1" / "device").mkdir(parents=True)
            (drm / "card0-DP-1" / "device" / "uevent").write_text("DRIVER=nvidia\n", encoding="utf-8")

            self.assertFalse(app.has_nvidia_proprietary_driver(version, drm))

            (drm / "card1" / "device").mkdir(parents=True)
            (drm / "card1" / "device" / "uevent").write_text("DRIVER=nvidia\n", encoding="utf-8")
            self.assertTrue(app.has_nvidia_proprietary_driver(version, drm))

            (drm / "card1" / "device" / "uevent").write_text("DRIVER=amdgpu\n", encoding="utf-8")
            self.assertFalse(app.has_nvidia_proprietary_driver(version, drm))

            version.write_text("NVRM version: NVIDIA UNIX x86_64 Kernel Module\n", encoding="utf-8")
            self.assertTrue(app.has_nvidia_proprietary_driver(version, drm))

    def test_auto_disables_compositing_only_for_x11_with_nvidia(self):
        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        status = app.configure_compositing_mode(env, nvidia_driver=True)
        self.assertEqual(env.get("WEBKIT_DISABLE_COMPOSITING_MODE"), "1")
        self.assertIn("自动回退", status)

        for non_matching, nvidia in (
            ({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, False),
            ({"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0", "GDK_BACKEND": "wayland,x11"}, True),
            ({"DISPLAY": "", "WAYLAND_DISPLAY": ""}, True),
        ):
            with self.subTest(env=non_matching, nvidia=nvidia):
                copy = dict(non_matching)
                status = app.configure_compositing_mode(copy, nvidia_driver=nvidia)
                self.assertNotIn("WEBKIT_DISABLE_COMPOSITING_MODE", copy)
                self.assertEqual(status, "默认")

    def test_explicit_app_and_webkit_overrides_take_precedence(self):
        env_on = {
            "XDG_SESSION_TYPE": "x11",
            "DISPLAY": ":0",
            "NETEASE_MUSIC_COMPOSITING": "on",
            "WEBKIT_DISABLE_COMPOSITING_MODE": "1",
        }
        status = app.configure_compositing_mode(env_on, nvidia_driver=True)
        self.assertNotIn("WEBKIT_DISABLE_COMPOSITING_MODE", env_on)
        self.assertIn("强制开启", status)

        env_off = {
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": "wayland-0",
            "NETEASE_MUSIC_COMPOSITING": "off",
        }
        status = app.configure_compositing_mode(env_off, nvidia_driver=False)
        self.assertEqual(env_off.get("WEBKIT_DISABLE_COMPOSITING_MODE"), "1")
        self.assertIn("NETEASE_MUSIC_COMPOSITING", status)

        env_webkit = {
            "XDG_SESSION_TYPE": "x11",
            "DISPLAY": ":0",
            "WEBKIT_DISABLE_COMPOSITING_MODE": "0",
        }
        status = app.configure_compositing_mode(env_webkit, nvidia_driver=True)
        self.assertEqual(env_webkit.get("WEBKIT_DISABLE_COMPOSITING_MODE"), "0")
        self.assertIn("WEBKIT_DISABLE_COMPOSITING_MODE", status)


if __name__ == "__main__":
    unittest.main()
