"""Check the project's public GitHub releases without using the player session."""

from http.client import HTTPException, HTTPSConnection
import json
import re
import threading
import time
from typing import NamedTuple

from gi.repository import GLib


REPO = "handsomeme1688-web/netease-cloud-music-for-Linux"
CHECK_INTERVAL = 3600
REMIND_AFTER = 24 * 3600


class Release(NamedTuple):
    tag: str
    notes: str

    @property
    def version(self):
        return self.tag.lstrip("vV")

    @property
    def url(self):
        return f"https://github.com/{REPO}/releases/tag/{self.tag}"


def version_key(tag):
    if not isinstance(tag, str) or not re.fullmatch(r"[vV]?[0-9]{1,9}(?:\.[0-9]{1,9}){2}", tag):
        raise ValueError("Invalid release tag")
    return tuple(map(int, tag.lstrip("vV").split(".")))


def highlights(body):
    """Prefer the first list of changes over installation commands."""
    bullets, paragraphs = [], []
    fenced = False
    for line in body[:16000].splitlines():
        line = line.strip()
        if line.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and line and not line.startswith(("<!--", ">")):
            if line.startswith("#"):
                if bullets:
                    break
                continue
            line = re.sub(r"!?\[([^\[\]]*)\]\([^)]*\)", r"\1", line)
            line = line.replace("`", "").replace("**", "").replace("\x00", "")
            item = re.match(r"(?:[-*+]|\d+[.)])\s+(.+)", line)
            if item:
                bullets.append("•  " + item[1])
                if len(bullets) == 6:
                    break
            elif not bullets:
                paragraphs.append(line)
    text = "\n".join(bullets or paragraphs[:3])
    return (text[:900] + "…" if len(text) > 900 else text) or "此版本未附更新说明，请前往 GitHub 查看详情。"


def latest_update(current):
    conn = HTTPSConnection("api.github.com", timeout=12)
    try:
        conn.request("GET", f"/repos/{REPO}/releases/latest", headers={
            "Accept": "application/vnd.github+json", "User-Agent": "netease-cloud-music-for-Linux"})
        response = conn.getresponse()
        if response.status != 200:
            raise HTTPException(response.status)
        data = response.read(512 * 1024 + 1)
        if len(data) > 512 * 1024:
            raise ValueError("Release metadata too large")
        info = json.loads(data.decode("utf-8"))
    finally:
        conn.close()
    if not isinstance(info, dict):
        raise ValueError("Invalid release")
    if info.get("draft") or info.get("prerelease"):
        return None
    tag = info.get("tag_name")
    if version_key(tag) <= version_key(current):
        return None
    body = info.get("body")
    text = body if isinstance(body, str) else ""
    return Release(tag, highlights(text.encode("utf-8", "replace").decode("utf-8")))


class UpdateChecker:
    def __init__(self, path, version, status, notify):
        self.path, self.version = path, version
        self.status, self.notify = status, notify
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError, RecursionError):
            state = {}
        self.state = state if isinstance(state, dict) else {}
        self.enabled = self.state.get("enabled") is not False
        self.running = self.manual = self.closed = False
        self.message = ""
        self.timer = 0
        self._schedule(10)

    def _save(self, **changes):
        self.state.update(changes)
        temp = self.path.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(self.state), encoding="utf-8")
            temp.replace(self.path)
        except OSError:
            self.message = "更新设置仅本次生效，无法写入配置目录。"

    def _schedule(self, seconds):
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = (GLib.timeout_add_seconds(seconds, self._automatic)
                      if self.enabled and not self.running and not self.closed else 0)

    def _automatic(self):
        self.timer = 0
        self.check(manual=False)
        return False

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.message = ""
        self._save(enabled=enabled)
        self._schedule(10)
        self.refresh()

    def refresh(self):
        self.status(self.version, self.enabled, self.running, self.message)

    def check(self, manual=True):
        if self.closed or not (manual or self.enabled):
            return
        self.manual = self.manual or manual
        if self.running:
            return
        self.running = True
        self.message = ""
        self.refresh()
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            release = latest_update(self.version)
        except (OSError, HTTPException, ValueError, RecursionError):
            GLib.idle_add(self._finish, None, True)
        else:
            GLib.idle_add(self._finish, release, False)

    def _finish(self, release, failed):
        if self.closed:
            return
        manual = self.manual
        self.running = self.manual = False
        self._schedule(CHECK_INTERVAL)
        if failed:
            self.message = "暂时无法从 GitHub 获取版本信息，请稍后重试。" if manual else ""
        elif not release:
            self.message = "当前已是最新版本。" if manual else ""
        elif manual or self.enabled:
            self.message = "发现新版本 " + release.version
            last = self.state.get("prompted_at")
            recent = (self.state.get("prompted") == release.version and isinstance(last, int)
                      and 0 <= time.time() - last < REMIND_AFTER)
            if manual or (self.state.get("skipped") != release.version and not recent):
                self._save(prompted=release.version, prompted_at=int(time.time()))
                self.notify(release)
        self.refresh()

    def skip(self, release):
        self.message = "已跳过版本 " + release.version
        self._save(skipped=release.version)
        self.refresh()

    def close(self, *_):
        self.closed = True
        self._schedule(0)
