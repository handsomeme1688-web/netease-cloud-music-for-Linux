from hashlib import md5
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import gi

from audio_buffer import CHUNK_BYTES
from music_downloads import (CLOUD_DOWNLOAD_PATH, DESKTOP_DOWNLOAD, DOWNLOAD_PATH, FORMATS, DownloadError,
                             DownloadQueue, DownloadRateLimited, DownloadRequest, DownloadUnavailable, MusicDownloads,
                             download_target, downloadable_audio, downloaded_songs, load_preferences)


def permission(song=42, **fields):
    sample = b"fLaC" + b"test"
    return {"code": 200, "data": dict({"id": song, "code": 200, "url": "https://m8.music.126.net/music.flac",
                                      "type": "flac", "size": len(sample), "md5": md5(sample).hexdigest(),
                                      "flag": 0, "payed": 0}, **fields)}


class DownloadTests(unittest.TestCase):
    def test_metadata_keeps_song_and_artist_separate_for_catalog_and_cloud(self):
        task = MusicDownloads({}, Event())
        response = {"songs": [
            {"id": 42, "name": "曲目", "ar": [{"name": "歌手甲"}, {"name": "歌手乙"}]},
            {"id": 43, "ar": [], "pc": {"fn": "上传曲目.flac", "ar": "网盘歌手"}},
        ]}
        with patch.object(task, "api", return_value=response):
            self.assertEqual(task.track_metadata([42, 43, 44]),
                             {42: ("曲目", "歌手甲、歌手乙"), 43: ("上传曲目.flac", "网盘歌手")})
            self.assertEqual(task.titles([42]), {42: "曲目 - 歌手甲、歌手乙", 43: "上传曲目.flac - 网盘歌手"})

    def test_queue_starts_two_downloads_and_keeps_later_clicks_in_order(self):
        queue = DownloadQueue()
        one, two, three, four = [DownloadRequest("track", i, Path("/tmp"), "mp3") for i in range(1, 5)]
        queue.add([one, two])
        self.assertEqual([request for request, _ in queue.start(object)], [one, two])
        queue.add([DownloadRequest("track", 1, Path("/tmp"), "mp3", "Duplicate"), three, four, three])
        self.assertFalse(list(queue.start(object)))
        self.assertEqual(list(queue.waiting), [three, four])
        queue.finish(two)
        self.assertEqual([request for request, _ in queue.start(object)], [three])
        queue.finish(three, retry=True)
        self.assertEqual([request for request, _ in queue.start(object)], [three])
        queue.finish(one)
        self.assertEqual([request for request, _ in queue.start(object)], [four])
        queue.add([one])
        queue.clear()
        self.assertEqual(queue.requests, {three, four})
        self.assertFalse(queue.waiting)

    def test_queue_applies_new_limit_without_interrupting_active_downloads(self):
        queue = DownloadQueue()
        requests = [DownloadRequest("track", i, Path("/tmp"), "mp3") for i in range(1, 13)]
        queue.add(requests)
        self.assertEqual(len(list(queue.start(object, 1))), 1)
        self.assertEqual(len(list(queue.start(object, 10))), 9)
        self.assertEqual(len(queue.active), 10)
        for request in requests[:9]:
            queue.finish(request)
            self.assertFalse(list(queue.start(object, 1)))
        queue.finish(requests[9])
        self.assertEqual([request for request, _ in queue.start(object, 1)], [requests[10]])

    def test_http_429_reaches_the_queue_with_retry_after(self):
        task = MusicDownloads({}, Event())
        task.titles = lambda _: {42: "Song"}
        for stage in ("authorization", "transfer"):
            with self.subTest(stage=stage), TemporaryDirectory() as tmp:
                error = HTTPError("https://music.163.com/", 429, "", {"Retry-After": "17"}, BytesIO())
                effects = [error] if stage == "authorization" else [BytesIO(json.dumps(permission()).encode()), error]
                with patch.object(task.opener, "open", side_effect=effects):
                    with self.assertRaises(DownloadRateLimited) as raised:
                        task.run("track", 42, Path(tmp), "flac", lambda *_: None)
                self.assertEqual(raised.exception.delay, 17)
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_playlist_selection_downloads_only_selected_tracks_in_configured_format(self):
        target = download_target('track-batch:["43","42","43"]')
        self.assertEqual(target, ("track-batch", [43, 42]))
        self.assertIsNone(download_target('track-batch:["42",43]'))
        task = MusicDownloads({}, Event())
        sample = b"fLaCtest"

        def media(*_args, **_kwargs):
            response = BytesIO(sample)
            response.status = 200
            return response

        with TemporaryDirectory() as tmp, patch.object(task, "playlist") as playlist, \
                patch.object(task, "titles", return_value={43: "First", 42: "Second"}) as titles, \
                patch.object(task, "download_grant", side_effect=lambda song, _: permission(song)) as grant, \
                patch.object(task.opener, "open", side_effect=media):
            directory = Path(tmp)
            progress = []
            status = task.run(*target, directory, "flac", lambda done, total, _: progress.append(done / total))
            playlist.assert_not_called()
            titles.assert_called_once_with([43, 42])
            self.assertEqual([call.args for call in grant.call_args_list], [(43, FORMATS["flac"]), (42, FORMATS["flac"])])
            self.assertEqual({file.name for file in directory.iterdir()}, {"First [43].flac", "Second [42].flac"})
            self.assertIn("已下载 2 首，跳过 0 首，失败 0 首", status)
            self.assertEqual(progress[-1], 1)

    def test_cloud_batch_downloads_only_selected_ids_and_continues_after_unavailable_file(self):
        target = download_target('cloud-batch:["41","42","41","43"]')
        self.assertEqual(target, ("cloud-batch", [41, 42, 43]))
        for invalid in ('cloud-batch:[]', 'cloud-batch:["41","bad"]', 'cloud-batch:[true]',
                        'cloud-batch:{"id":"41"}'):
            self.assertIsNone(download_target(invalid))
        task = MusicDownloads({}, Event())
        sample = b"fLaC" + b"fixture"
        seen = []

        def grant(path, params):
            self.assertEqual(path, CLOUD_DOWNLOAD_PATH)
            song = params["songId"]
            seen.append(song)
            if song == 42:
                return {"code": 404}
            return {"code": 200, "name": f"Cloud {song}.flac", "size": len(sample),
                    "url": "https://m8.music.126.net/upload.flac"}

        def media(*args, **kwargs):
            response = BytesIO(sample)
            response.status = 200
            return response

        with TemporaryDirectory() as tmp, patch.object(task, "api", side_effect=grant), \
                patch.object(task.opener, "open", side_effect=media):
            directory = Path(tmp)
            progress, saved = [], []
            status = task.run(*target, directory, "mp3", lambda done, total, _: progress.append(done / total), saved.append)
            self.assertEqual(seen, [41, 42, 43])
            self.assertEqual(saved, ["cloud:41", "cloud:43"])
            self.assertEqual(downloaded_songs(directory, "mp3"), set(saved))
            self.assertIn("已下载 2 首，跳过 1 首，失败 0 首", status)
            self.assertEqual(progress[-1], 1)

    def test_cloud_download_saves_the_authorized_original_without_catalog_lookup(self):
        task = MusicDownloads({}, Event())
        sample = b"fLaC" + b"original fixture"
        grant = {"code": 200, "name": "../Cloud upload.FLAC", "size": len(sample),
                 "url": "https://m8.music.126.net/upload.flac"}
        with TemporaryDirectory() as tmp, patch.object(task, "api", return_value=grant) as api, \
                patch.object(task.opener, "open") as media:
            directory = Path(tmp)
            saved = []
            media.return_value = BytesIO(sample)
            media.return_value.status = 200
            result = task.run("cloud", 42, directory, "mp3", lambda *_: None, saved.append)
            api.assert_called_once_with(CLOUD_DOWNLOAD_PATH, {"songId": 42})
            self.assertIn("已保存", result)
            self.assertEqual((directory / "Cloud upload [42] [网盘].flac").read_bytes(), sample)
            self.assertEqual(saved, ["cloud:42"])
            self.assertEqual(downloaded_songs(directory, "mp3"), {"cloud:42"})

    def test_only_official_plain_download_grants_for_the_requested_format_are_used(self):
        self.assertEqual(downloadable_audio(permission(), 42, "flac")[1], 8)
        for grant, song, format_name in (
            (permission(flag=4), 42, "flac"),
            (permission(flag=32, payed=2), 42, "flac"),
            (permission(code=404), 42, "flac"),
            (permission(freeTrialInfo={"end": 30}), 42, "flac"),
            (permission(url="https://example.org/audio.flac"), 42, "flac"),
            (permission(), 43, "flac"),
            (permission(), 42, "mp3"),
        ):
            with self.assertRaises(DownloadUnavailable):
                downloadable_audio(grant, song, format_name)

    def test_optional_payment_field_does_not_block_a_plain_file(self):
        self.assertEqual(downloadable_audio(permission(payed=None), 42, "flac")[1], 8)
        with self.assertRaisesRegex(DownloadError, "授权信息不完整"):
            downloadable_audio(permission(flag=None), 42, "flac")

    def test_membership_grant_can_download_a_plain_file(self):
        grant = permission(flag=4, payed=1, fee=1, encryptFile=False)
        self.assertEqual(downloadable_audio(grant, 42, "flac")[1], 8)

    def test_single_download_explains_why_no_file_was_saved(self):
        task = MusicDownloads({}, Event())
        task.titles = lambda _: {42: "Song"}
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for grant, expected in (
                (permission(flag=32), "未提供可保存的加密版本"),
                (permission(freeTrialInfo={"end": 30}), "只返回了试听片段"),
            ):
                task.api = lambda *_: grant
                status = task.run("track", 42, directory, "flac", lambda *_: None)
                self.assertIn(expected, status)
                self.assertEqual(list(directory.iterdir()), [])

    def test_desktop_request_uses_the_selected_high_quality(self):
        task = MusicDownloads({}, Event())
        with patch('music_downloads.encode_request', return_value=b'params=fixture') as encode, \
                patch.object(task, 'read_response', return_value={}) as send:
            task.download_grant(42, FORMATS['sky'])
        params, path = encode.call_args.args
        self.assertEqual((path, params['id'], params['level'], params['immerseType']),
                         (DOWNLOAD_PATH, 42, 'sky', 'c51'))
        self.assertEqual(send.call_args.args[0].full_url, DESKTOP_DOWNLOAD)

    def test_high_quality_does_not_accept_a_lower_quality_flac(self):
        with self.assertRaisesRegex(DownloadUnavailable, "超清母带"):
            downloadable_audio(permission(level="lossless"), 42, "jymaster")
        self.assertEqual(downloadable_audio(permission(level="jymaster"), 42, "jymaster")[-1], "flac")

    def test_protected_download_saves_only_the_original_ncm_bytes(self):
        task = MusicDownloads({}, Event())
        sample = b"CTENFDAM" + b"encrypted fixture"
        task.download_grant = lambda *_: permission(
            level="sky", flag=32, encryptFile=True, size=len(sample), md5=md5(sample).hexdigest())

        class Media(BytesIO):
            status = 200

        with TemporaryDirectory() as tmp, patch.object(task.opener, 'open') as open_media:
            directory = Path(tmp)
            open_media.return_value = Media(b"fLaC" + sample[4:])
            with self.assertRaisesRegex(DownloadUnavailable, "要求加密保存"):
                task.download(directory, 42, "Song", "sky")
            self.assertEqual(list(directory.iterdir()), [])
            open_media.return_value = Media(sample)
            path = task.download(directory, 42, "Song", "sky")
            self.assertEqual(path.name, "Song [42] [沉浸环绕声].ncm")
            self.assertEqual(path.read_bytes(), sample)
            self.assertIsNone(task.download(directory, 42, "Song", "sky"))

    def test_playlist_walks_all_ids_and_skips_unavailable_files(self):
        task = MusicDownloads({}, Event())
        songs = [41, 42, 43]

        def api(path, params):
            if path.endswith("/playlist/detail"):
                return {"code": 200, "playlist": {"name": "../Playlist", "trackCount": len(songs),
                                                   "trackIds": [{"id": song} for song in songs]}}
            if path.endswith("/song/detail"):
                return {"code": 200, "songs": [{"id": song, "name": f"Song/{song}"} for song in songs]}
            return permission(params["id"], flag=32 if params["id"] == 42 else 0)

        class Media(BytesIO):
            status = 200

        class Opener:
            def open(self, request, timeout):
                return Media(b"fLaCtest")

        task.api = api
        task.opener = Opener()
        with TemporaryDirectory() as tmp:
            seen = []
            summary = task.run("playlist", 99, Path(tmp), "flac",
                               lambda done, total, message: seen.append((done, total)))
            self.assertIn("已下载 2 首，跳过 1 首，失败 0 首", summary)
            self.assertEqual(seen, [(0, 3), (1, 3), (1, 3), (2, 3), (3, 3)])
            written = list(Path(tmp).rglob("*.flac"))
            self.assertEqual(sorted(path.name for path in written), ["Song_41 [41].flac", "Song_43 [43].flac"])
            self.assertTrue(all(path.read_bytes() == b"fLaCtest" for path in written))
            self.assertEqual(list(Path(tmp).rglob("*.part")), [])

    def test_single_song_reports_byte_progress_then_reaches_full_after_save(self):
        task = MusicDownloads({}, Event())
        task.titles = lambda _: {42: "Song"}
        sample = b"fLaC" + b"\0" * (2 * CHUNK_BYTES - 4)
        task.download_grant = lambda *_: permission(size=len(sample), md5=md5(sample).hexdigest())
        media = BytesIO(sample)
        media.status = 200
        with TemporaryDirectory() as tmp, patch.object(task.opener, "open", return_value=media):
            target = Path(tmp) / "Song [42].flac"
            updates = []

            def progress(done, total, message):
                updates.append((done / total, target.exists()))

            self.assertIn("已保存", task.run("track", 42, target.parent, "flac", progress))
            self.assertEqual(updates, [(0, False), (.5, False), (1, True)])

    def test_invalid_preferences_restore_default(self):
        with TemporaryDirectory() as tmp:
            fallback = Path(tmp) / "Downloads"
            config = Path(tmp) / "downloads.json"
            config.write_text('{"directory": "relative", "format": "flac"}', encoding="utf-8")
            self.assertEqual(load_preferences(config, fallback), (fallback, "mp3", 2))
            config.write_text(json.dumps({"directory": str(fallback), "format": "jymaster"}), encoding="utf-8")
            self.assertEqual(load_preferences(config, fallback), (fallback, "jymaster", 2))
            for limit in (1, 10, 0, 11, True, "3"):
                with self.subTest(limit=limit):
                    config.write_text(json.dumps({"directory": str(fallback), "format": "flac",
                                                  "concurrency": limit}), encoding="utf-8")
                    expected = limit if type(limit) is int and 1 <= limit <= 10 else 2
                    self.assertEqual(load_preferences(config, fallback), (fallback, "flac", expected))

    def test_downloaded_status_respects_quality_and_existing_playlist_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            playlist = root / "Playlist [99]"
            playlist.mkdir()
            normal = root / "Song [42].flac"
            normal.write_bytes(b"fLaC")
            (root / "Song [43] [超清母带].flac").write_bytes(b"fLaC")
            (playlist / "Song [44] [超清母带].ncm").write_bytes(b"CTENFDAM")
            (playlist / "Song [45] [FLAC].ncm").write_bytes(b"CTENFDAM")
            (playlist / "Song [46] [超清母带].flac.part").write_bytes(b"fLaC")
            (root / "Song [47].flac").symlink_to(normal)
            (root / "Song [48].flac").touch()
            self.assertEqual(downloaded_songs(root, "flac"), {"42", "45"})
            self.assertEqual(downloaded_songs(root, "jymaster"), {"43", "44"})
            normal.unlink()
            self.assertEqual(downloaded_songs(root, "flac"), {"45"})

    def test_right_clicking_the_title_resolves_the_play_button_in_the_same_row(self):
        try:
            gi.require_version("JavaScriptCore", "4.1")
        except ValueError:
            gi.require_version("JavaScriptCore", "4.0")
        from gi.repository import JavaScriptCore

        context = JavaScriptCore.Context.new()
        context.evaluate("""
            const location = {origin:'https://music.163.com', pathname:'/st/webplayer'};
            let rightClick, click, action;
            class Element {}
            const row = new Element(), title = new Element(), play = new Element();
            row.querySelector = selector => selector === 'button.play-btn' ? play : null;
            title.closest = selector => selector.includes('.tr') ? row : null;
            title.parentElement = row;
            play.__reactFiber$fixture = {memoizedProps:{data:{resourceType:'track',resource:{id:42}}}};
            const document = {addEventListener(type, listener) { rightClick = listener; }};
            const window = {addEventListener(_, listener) { click = listener; }, dispatchEvent(event) { action = event.detail; }};
            class CustomEvent { constructor(_, {detail}) { this.detail = detail; } }
            class MutationObserver { observe() {} }
            const setTimeout = () => {};
        """, -1)
        script = Path(__file__).resolve().parents[1] / "assets/download-targets.js"
        context.evaluate(script.read_text(encoding="utf-8"), -1)
        action = context.evaluate("""
            rightClick({isTrusted:true,target:title,clientX:100,clientY:200,preventDefault() {}});
            action;
        """, -1)
        error = context.get_exception()
        self.assertIsNone(error, error.get_message() if error else "")
        self.assertEqual(json.loads(action.to_string()), {"kind": "track", "id": "42", "x": 100, "y": 200})
        targets = context.evaluate("""
            play.__reactFiber$fixture.memoizedProps.data = {resourceType:'cloudTrack',resource:{id:73}};
            window.__musicLyricPlayback = () => ({id:'42',kind:'track'});
            const button = new Element();
            button.dataset = {};
            button.closest = selector => selector.includes('.tr') ? row : button;
            button.classList = {contains: () => false};
            click({isTrusted:true,target:button});
            rightClick({isTrusted:true,target:title,clientX:100,clientY:200,preventDefault() {}});
            JSON.stringify({row:button.dataset.ncmDownload,menu:JSON.parse(action)});
        """, -1)
        error = context.get_exception()
        self.assertIsNone(error, error.get_message() if error else "")
        self.assertEqual(json.loads(targets.to_string()), {
            "row": "cloud:73", "menu": {"kind": "cloud", "id": "73", "x": 100, "y": 200}})
