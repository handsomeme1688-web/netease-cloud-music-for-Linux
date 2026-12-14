"""Run with xvfb-run. Reproduce the web player's separate header and scrolling pane offline."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import CACHE_SETTINGS_WORLD, GLib, Gtk, HOME_URL, PLAYER_LAYOUT, WebKit2

HTML = """
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<header><div class="cmd-anchor-link-wrapper"><div class="cmd-anchor-link">
  <div class="cmd-anchor-link-title cmd-anchor-link-title-active">关于网易云音乐</div>
</div></div></header>
<div id="page_pc_setting" style="height:200px;overflow:auto">
  <section id="about" style="margin-top:500px"><div class="web-about"></div></section>
</div>
"""

CHECK = """
(async () => {
    const nav = document.querySelector('header');
    for (let i = 0; i < 2; i++) {
        if (i) {
            nav.replaceWith(nav.cloneNode(true));
            const pane = document.getElementById('page_pc_setting');
            pane.replaceWith(pane.cloneNode(true));
        }
        await new Promise(resolve => setTimeout(resolve, 0));
        const links = document.querySelectorAll('header .cmd-anchor-link-title');
        const section = document.getElementById('about').nextElementSibling;
        if (links.length !== 2 || links[1].textContent !== '关于本软件' ||
            section?.id !== 'ncm-project-about' || section.nextElementSibling) throw Error('mount');
        updateSoftwareStatus('1.2.3', true, false, '已检查');
        links[1].click();
        if (location.hash || !links[1].hasAttribute('aria-current') ||
            !document.getElementById('page_pc_setting').scrollTop) throw Error('navigation');
        if (!section.querySelector('input').checked ||
            getComputedStyle(section.querySelector('button')).height !== '28px' ||
            getComputedStyle(links[1]).display !== 'block') throw Error('controls');
        links[0].click();
        if (links[1].hasAttribute('aria-current')) throw Error('selection');
    }
    return 'ok';
})().catch(String).then(result => window.webkit.messageHandlers.testResult.postMessage(result));
"""

view = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
manager = view.get_user_content_manager()
frames = WebKit2.UserContentInjectedFrames.TOP_FRAME
manager.add_style_sheet(WebKit2.UserStyleSheet.new(PLAYER_LAYOUT, frames, WebKit2.UserStyleLevel.USER, None, None))
script = (ROOT / "assets/cache-settings.js").read_text(encoding="utf-8")
manager.add_script(WebKit2.UserScript.new_for_world(
    script + CHECK, frames, WebKit2.UserScriptInjectionTime.END, CACHE_SETTINGS_WORLD, None, None))
for name in ("cacheSettings", "testResult"):
    manager.register_script_message_handler_in_world(name, CACHE_SETTINGS_WORLD)

results = []


def finished(_manager, message):
    results.append(message.get_js_value().to_string())
    Gtk.main_quit()


manager.connect("script-message-received::testResult", finished)
window = Gtk.Window()
window.add(view)
window.show_all()
view.load_html(HTML, HOME_URL)
GLib.timeout_add_seconds(20, Gtk.main_quit)
Gtk.main()
assert results == ["ok"], results or "Settings check timed out"
