"""Exercise the source installer without touching the user's desktop."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from app import APP_ID, VERSION


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.geteuid() == 0, "Source installation runs as a desktop user")
class DesktopInstallTests(unittest.TestCase):
    def test_user_upgrade_and_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            data, bin_dir = home / "音乐 100%", home / "bin"
            env = dict(os.environ, HOME=directory, XDG_DATA_HOME=str(data), XDG_BIN_HOME=str(bin_dir),
                       XDG_CACHE_HOME=str(home / "cache"), XDG_CONFIG_HOME=str(home / "config"))

            def run(*args):
                return subprocess.check_output(args, env=env, cwd=ROOT, text=True)

            launcher = bin_dir / "netease-cloud-music"
            menus = data / "applications"
            menus.mkdir(parents=True)
            legacy = menus / "netease-cloud-music.desktop"
            legacy.write_text(f'[Desktop Entry]\nExec="{launcher}"\nStartupWMClass={APP_ID}\n')
            icons = data / "icons/hicolor"
            old_icon = icons / "scalable/apps/netease-cloud-music.svg"
            old_icon.parent.mkdir(parents=True)
            old_icon.write_bytes((ROOT / "assets" / old_icon.name).read_bytes())
            run("bash", "install.sh")

            desktop = menus / (APP_ID + ".desktop")
            installed = [icons / f"{s}x{s}/apps/{APP_ID}.png" for s in (48, 512)]
            self.assertEqual(list(menus.glob("*.desktop")), [desktop])
            self.assertFalse(old_icon.exists())
            self.assertTrue(all(icon.is_file() for icon in installed))
            self.assertEqual(run(launcher, "--version").strip(), VERSION)
            script = data / "netease-cloud-music/app/app.py"
            checker = script.parent / "release_updates.py"
            self.assertTrue(checker.is_file())
            preferences = home / "config/netease-cloud-music/updates.json"
            preferences.parent.mkdir(parents=True, exist_ok=True)
            preferences.write_text('{"enabled": false}')
            notices = [script.parent / name for name in ("LICENSE", "NOTICE")]
            for notice in notices:
                self.assertEqual(notice.read_bytes(), (ROOT / notice.name).read_bytes())
            self.assertIn(f'Exec=/usr/bin/python3 "{str(script).replace("%", "%%")}"',
                          desktop.read_text().splitlines())

            other = "[Desktop Entry]\nExec=/opt/other-player\n"
            legacy.write_text(other)
            run("bash", "install.sh")
            run("bash", "uninstall.sh")
            self.assertEqual(legacy.read_text(), other)
            for path in (desktop, launcher, script, checker, *installed, *notices):
                self.assertFalse(path.exists(), path)
            self.assertEqual(preferences.read_text(), '{"enabled": false}')
            run("bash", "uninstall.sh", "--purge")
            self.assertFalse(preferences.exists())
