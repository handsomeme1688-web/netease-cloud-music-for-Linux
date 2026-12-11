"""Upload user-selected audio to the signed-in NetEase music cloud."""

from contextlib import contextmanager, suppress
import hashlib
from http.client import HTTPException
import json
import os
import re
import stat
from unicodedata import category, normalize
from urllib.parse import quote, urlencode, urlsplit
from urllib.error import HTTPError
from urllib.request import Request

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

from music_downloads import (CLOUD_FORMATS, DownloadCancelled, DownloadError, LoginRequired,
                             MusicDownloads, file_label, resource_id, valid_audio_header)


UPLOAD_FORMATS = tuple(extension for extension in CLOUD_FORMATS if extension != "ncm")
MAX_UPLOAD_BYTES = 1_000_000_000
UPLOAD_CHUNK = 4 * 1024 * 1024
NOS_LOOKUP = "https://wanproxy.127.net/lbs?version=1.0&bucketname="
CATALOG_FILENAME = re.compile(r"(.+?) - (.+?) \[([1-9][0-9]{0,15})\](?: \[(?:超清母带|沉浸环绕声|FLAC|MP3)\])?")


def audio_metadata(path):
    Gst.init(None)
    player = Gst.ElementFactory.make("playbin")
    sink = Gst.ElementFactory.make("fakesink")
    if not player or not sink:
        return "", "", 0
    player.set_property("uri", path.as_uri())
    player.set_property("flags", 2)  # Audio only.
    player.set_property("audio-sink", sink)
    bus = player.get_bus()
    tags = {}
    duration = 0
    try:
        player.set_state(Gst.State.PAUSED)
        deadline = Gst.util_get_timestamp() + 2 * Gst.SECOND
        events = Gst.MessageType.TAG | Gst.MessageType.ASYNC_DONE | Gst.MessageType.ERROR
        while (remaining := deadline - Gst.util_get_timestamp()) > 0:
            message = bus.timed_pop_filtered(remaining, events)
            if not message:
                break
            if message.type != Gst.MessageType.TAG:
                if message.type == Gst.MessageType.ASYNC_DONE:
                    available, length = player.query_duration(Gst.Format.TIME)
                    if available:
                        duration = max(0, length // Gst.MSECOND)
                break
            values = message.parse_tag()
            for key in (Gst.TAG_TITLE, Gst.TAG_ARTIST):
                found, value = values.get_string(key)
                if found:
                    tags[key] = value
    finally:
        player.set_state(Gst.State.NULL)
    return tags.get(Gst.TAG_TITLE, ""), tags.get(Gst.TAG_ARTIST, ""), duration


def catalog_text(value):
    if not isinstance(value, str):
        return ""
    return "".join(c for c in normalize("NFKC", value).casefold()
                   if category(c)[0] not in "PZ" and not c.isspace())


def same_recording(song, title, artist, duration):
    length = song.get("dt")
    if song.get("t") != 0 or type(length) is not int or length <= 0 or abs(length - duration) > 2000:
        return False
    titles = [song.get("name"), *(song.get("alia") or [])]
    artists = {name for a in (song.get("ar") or []) if (name := catalog_text(a.get("name")))}
    requested = catalog_text(artist)
    performers = {catalog_text(part) for part in re.split(r"[、,，/&]", artist)}
    return catalog_text(title) in map(catalog_text, titles) and (requested in artists or performers <= artists)


@contextmanager
def upload_request(stage):
    try:
        yield
    except HTTPError as error:
        error.close()
        raise DownloadError(f"{stage}（HTTP {error.code}）") from error
    except (OSError, HTTPException, ValueError) as error:
        raise DownloadError(f"{stage}（连接异常或响应无法读取）") from error


def upload_address(value):
    if isinstance(value, str):
        try:
            url = urlsplit(value)
        except ValueError:
            return None
        if (url.scheme in ("https", "http") and re.fullmatch(r"nosup-[a-z0-9-]+\.127\.net", url.netloc)
                and url.path in ("", "/") and not url.query and not url.fragment):
            return "https://" + url.netloc
    return None


class CloudUploads:
    def __init__(self, cookies, cancelled):
        self.client = MusicDownloads(cookies, cancelled)

    def request(self, path, params, error, accepted=(200,)):
        with upload_request(error):
            result = self.client.api(path, params)
        code = result.get("code")
        if path == "/api/cloud/pub/v2" and code == 523:
            raise DownloadError("因合作方要求，网易云禁止将此歌曲添加到网盘（523）")
        if code not in accepted:
            raise DownloadError(f"{error}（网易云响应 {code if type(code) is int else '未知'}）")
        return result

    def upload_bytes(self, stream, size, extension, grant, progress):
        bucket, key, token = (grant.get(k) for k in ("bucket", "objectKey", "token"))
        if (not isinstance(bucket, str) or not re.fullmatch(r"[a-z0-9-]+", bucket) or
                not isinstance(key, str) or not key or not isinstance(token, str) or
                not re.fullmatch(r"[ -~]+", token)):
            raise DownloadError("网易云返回的上传凭证不完整")
        with upload_request("获取网易云上传服务器失败"):
            response = self.client.read_response(Request(NOS_LOOKUP + bucket))
        servers = response.get("upload")
        hosts = [upload_address(server) for server in servers] if isinstance(servers, list) else []
        host = next((host for host in hosts if host), None)
        if not host:
            raise DownloadError("无法取得网易云上传服务器")
        target = f"{host}/{bucket}/{quote(key, safe='')}"
        offset, context = 0, ""
        while offset < size:
            self.client.check_cancelled()
            length = min(size - offset, UPLOAD_CHUNK)
            data = stream.read(length)
            if len(data) != length:
                raise DownloadError("文件已更改，请重新选择")
            query = {"offset": offset, "complete": "true" if offset + length == size else "false", "version": "1.0"}
            if context:
                query["context"] = context
            request = Request(f"{target}?{urlencode(query)}", data=data,
                              headers={"x-nos-token": token, "Content-Type": "audio/mpeg" if extension == "mp3"
                                       else "application/octet-stream"})
            with upload_request(f"上传音频分片失败（已确认 {offset / 1024**2:.1f} MiB）"):
                result = self.client.read_response(request, timeout=60)
            offset += length
            context = result.get("context")
            if result.get("offset") not in (offset, str(offset)) or (
                    offset < size and not (isinstance(context, str) and context)):
                raise DownloadError("网易云未确认接收上传分片")
            progress(offset / size)

    def upload(self, path, progress):
        extension = path.suffix.lower().lstrip(".")
        if extension not in UPLOAD_FORMATS:
            raise DownloadError("请选择支持的音频文件")
        with path.open("rb") as stream:
            original = os.fstat(stream.fileno())
            size = original.st_size
            if not stat.S_ISREG(original.st_mode) or not 0 < size <= MAX_UPLOAD_BYTES:
                raise DownloadError("请选择不超过 1 GB 的音频文件")
            if not valid_audio_header(stream.read(32), extension):
                raise DownloadError("文件内容与音频扩展名不符")
            metadata = "", "", 0
            with suppress(OSError, ValueError, RuntimeError):
                metadata = audio_metadata(path)
            stream.seek(0)
            digest = hashlib.md5()
            while chunk := stream.read(UPLOAD_CHUNK):
                self.client.check_cancelled()
                digest.update(chunk)
            md5 = digest.hexdigest()
            bitrate = "999000"
            filename = file_label(path.stem, "音乐") + "." + extension
            check = self.request("/api/cloud/upload/check",
                                 {"bitrate": bitrate, "ext": "", "length": size, "md5": md5,
                                  "songId": "0", "version": 1}, "检查音频失败")
            if type(check.get("needUpload")) is not bool:
                raise DownloadError("网易云未返回音频检查结果")
            grant = self.request("/api/nos/token/alloc",
                                 {"bucket": "", "ext": extension, "filename": filename, "local": "false",
                                  "nos_product": 3, "type": "audio", "md5": md5}, "获取上传凭证失败").get("result")
            if not isinstance(grant, dict) or not resource_id(grant.get("resourceId")):
                raise DownloadError("网易云未返回网盘文件编号")
            if check["needUpload"]:
                stream.seek(0)
                self.upload_bytes(stream, size, extension, grant, progress)
            final = os.fstat(stream.fileno())
            if (final.st_size, final.st_mtime_ns) != (size, original.st_mtime_ns):
                raise DownloadError("文件已更改，请重新选择")
            info = self.request("/api/upload/cloud/info/v2", {
                "md5": md5, "songid": check.get("songId", "0"), "filename": filename,
                "song": file_label(path.stem, "音乐"), "bitrate": bitrate, "resourceId": grant["resourceId"],
            }, "保存音频信息失败")
            identifier = resource_id(info.get("songId"))
            if identifier is None:
                raise DownloadError("网易云未返回网盘歌曲编号")
            self.request("/api/cloud/pub/v2", {"songid": identifier}, "添加到网盘失败", accepted=(200, 201))
        return identifier, filename, metadata

    def song_detail(self, identifier):
        result = self.request("/api/v3/song/detail", {"c": json.dumps([{"id": identifier}])},
                              "获取歌曲信息失败", accepted=(200, 404))
        song = next((track for track in result.get("songs") or [] if track.get("id") == identifier), {})
        rights = next((row for row in result.get("privileges") or [] if row.get("id") == identifier), {})
        return song, rights

    def match_upload(self, identifier, filename, stem, metadata):
        uploaded, _ = self.song_detail(identifier)
        if not uploaded and not self.client.cancelled.wait(0.75):
            uploaded, _ = self.song_detail(identifier)
        self.client.check_cancelled()
        cloud = uploaded.get("pc") or {}
        user = resource_id(cloud.get("uid"))
        title, artist, local_duration = metadata
        duration = uploaded.get("dt") or local_duration
        if uploaded.get("t") != 1 or not user or cloud.get("fn") != filename or type(duration) is not int or duration <= 0:
            return False

        hint = CATALOG_FILENAME.fullmatch(stem)
        if hint:
            title, artist = title or hint[1], artist or hint[2]
        else:
            artist = artist or cloud.get("ar")
        if catalog_text(artist) in ("", "未知", "未知歌手", "unknown", "unknownartist"):
            artist = ""
        identities = {(title or stem, artist)} if artist else set()
        if not hint and (not title or not artist):
            parts = stem.split(" - ")
            if len(parts) == 2 and all(map(catalog_text, parts)):
                for name, performer in (parts, parts[::-1]):
                    if (not title or catalog_text(title) == catalog_text(name)) and (
                            not artist or catalog_text(artist) == catalog_text(performer)):
                        identities.add((name, performer))
        if not identities:
            return False

        def matches(song):
            return any(same_recording(song, name, performer, duration) for name, performer in identities)

        if hint:
            catalog_id = resource_id(hint[3])
        else:
            query = f"{title} {artist}" if title and artist else stem.replace(" - ", " ")
            found = self.request("/api/cloudsearch/pc", {"s": query, "type": 1, "limit": 16},
                                 "搜索曲库失败", accepted=(200, 404))
            candidates = {resource_id(song.get("id")) for song in (found.get("result") or {}).get("songs") or []
                          if matches(song)} - {None}
            catalog_id = next(iter(candidates)) if len(candidates) == 1 else None
        if not catalog_id or catalog_id == identifier:
            return False
        catalog, rights = self.song_detail(catalog_id)
        if not matches(catalog) or type(rights.get("st")) is not int or rights["st"] < 0:
            return False
        with upload_request("同步歌曲信息失败"):
            return self.client.match_cloud_song(user, identifier, catalog_id) == 200

    def run(self, paths, report):
        completed, matched, failed, error = 0, 0, 0, ""
        for index, path in enumerate(paths):
            name = file_label(path.name, "音频文件")
            try:
                self.client.check_cancelled()
                report(index, "checking", 0)
                identifier, filename, metadata = self.upload(path, lambda fraction: report(
                    index, "uploading", fraction))
            except DownloadCancelled:
                return f"已取消，已上传 {completed} 首", completed
            except LoginRequired:
                return "请重新登录网易云音乐后上传", completed
            except DownloadError as exc:
                failed += 1
                error = f"{name}：{exc}"
                report(index, "failed", None, str(exc))
            except (OSError, ValueError):
                failed += 1
                error = f"{name}：无法读取本地音频文件"
                report(index, "failed", None, "无法读取本地音频文件")
            else:
                completed += 1
                report(index, "matching", 1)
                linked = False
                try:
                    linked = self.match_upload(identifier, filename, path.stem, metadata)
                except DownloadCancelled:
                    return f"已取消，已上传 {completed} 首，已匹配 {matched} 首", completed
                except (DownloadError, OSError, HTTPException, ValueError, TypeError, AttributeError):
                    # Publishing succeeded. A failed match leaves the original cloud entry intact.
                    pass
                matched += linked
                report(index, "uploaded", 1, "已同步歌曲信息" if linked else "")
        status = f"已上传 {completed} 首，失败 {failed} 首"
        if completed:
            status += f" · 自动匹配 {matched} 首"
        return (f"{status} · {error}" if error else status), completed
