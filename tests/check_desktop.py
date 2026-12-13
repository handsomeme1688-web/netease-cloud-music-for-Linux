"""Check the installed package in an isolated desktop profile."""

from importlib import import_module
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio


APP_ID = "io.github.neteasecloudmusic.WebPlayer"
DESKTOP = APP_ID + ".desktop"


def check_launcher():
    info = Gio.DesktopAppInfo.new(DESKTOP)
    assert info and info.should_show()
    assert any(label in info.get_name() for label in ("第三方", "Unofficial"))
    assert info.get_filename() == "/usr/share/applications/" + DESKTOP
    subprocess.run(["desktop-file-validate", info.get_filename()], check=True)
    assert info.get_commandline() == "/usr/bin/netease-cloud-music"
    assert info.get_startup_wm_class() == APP_ID
    assert info.get_icon().to_string() == APP_ID
    for size in (48, 512):
        icon = GdkPixbuf.Pixbuf.new_from_file(f"/usr/share/icons/hicolor/{size}x{size}/apps/{APP_ID}.png")
        assert icon.get_width() == icon.get_height() == size and icon.get_has_alpha()
    GdkPixbuf.Pixbuf.new_from_file("/usr/share/netease-cloud-music/assets/netease-cloud-music.svg")
    for term in ("网易云音乐", "NetEase", "wangyiyun"):
        assert any(DESKTOP in group for group in Gio.DesktopAppInfo.search(term)), term


def check_tree(desktop):
    name, version, prefix = {
        "GNOME": ("GMenu", "3.0", "gnome"),
        "MATE": ("MateMenu", "2.0", "mate"),
        "X-Cinnamon": ("CMenu", "3.0", "cinnamon"),
    }[desktop]
    gi.require_version(name, version)
    library = import_module("gi.repository." + name)
    tree = library.Tree.new(prefix + "-applications.menu", library.TreeFlags.NONE)
    tree.load_sync()
    entry = tree.get_entry_by_id(DESKTOP)
    assert entry and entry.get_parent().get_menu_id() == "Multimedia", desktop


def check_xfce():
    gi.require_version("Garcon", "1.0")
    from gi.repository import Garcon

    Garcon.set_environment("XFCE")
    menu = Garcon.Menu.new_applications()
    menu.load(None)
    groups = [group.get_name() for group in menu.get_menus() for item in group.get_items()
              if item.get_desktop_id() == DESKTOP and item.get_visible()]
    assert groups == ["Multimedia"], groups


def check_plasma(profile, plasma):
    # A rule saved by the menu editor can hide the old ID even when GIO sees it.
    menus = profile / "config/menus"
    menus.mkdir(parents=True, exist_ok=True)
    prefix = "kf5-" if plasma == "5" else "plasma-"
    env = dict(os.environ, XDG_CURRENT_DESKTOP="KDE", XDG_MENU_PREFIX=prefix)
    for legacy in (False, True):
        if legacy:
            (menus / "applications-kmenuedit.menu").write_text(
                "<Menu><Name>Applications</Name><Menu><Name>Multimedia</Name>"
                "<Exclude><Filename>netease-cloud-music.desktop</Filename></Exclude></Menu></Menu>")
        output = subprocess.check_output(["kbuildsycoca" + plasma, "--noincremental", "--menutest"],
                                         env=env, text=True)
        entries = [row.split()[:2] for row in output.splitlines()]
        assert entries.count(["Multimedia/", DESKTOP]) == 1, output
        assert ["Multimedia/", "netease-cloud-music.desktop"] not in entries, output


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        profile = Path(directory)
        desktop = sys.argv[1] if len(sys.argv) > 1 else ""
        os.environ.update(XDG_CURRENT_DESKTOP="KDE" if desktop.startswith("KDE") else desktop,
                          XDG_DATA_HOME=directory + "/data",
                          XDG_CONFIG_HOME=directory + "/config", XDG_CACHE_HOME=directory + "/cache")
        if desktop in ("KDE5", "KDE6"):
            check_plasma(profile, desktop[-1])
        elif desktop == "XFCE":
            check_xfce()
        elif desktop:
            check_tree(desktop)
        else:
            check_launcher()
