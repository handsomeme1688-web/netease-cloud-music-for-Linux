from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from unittest import TestCase
from unittest.mock import patch

from cloud_uploads import CloudUploads, upload_address
from music_downloads import DownloadError


class CloudUploadTests(TestCase):
    def run_with_catalog(self, stem, tags, results, match_result=None, duration=200_000):
        task = CloudUploads({"MUSIC_U": "fixture"}, Event())
        with TemporaryDirectory() as folder:
            path = Path(folder) / (stem + ".flac")
            path.write_bytes(b"fLaCfixture")
            private = {"id": 17, "t": 1, "dt": duration, "pc": {"uid": 37, "fn": path.name}}
            catalog = {"id": 51, "name": "示例歌曲", "ar": [{"name": "示例歌手"}], "t": 0, "dt": 200_430}
            replies = [{"code": 200, "needUpload": False, "songId": "0"},
                       {"code": 200, "result": {"resourceId": 16}},
                       {"code": 200, "songId": 17},
                       {"code": 201},
                       {"code": 200, "songs": [private]}]
            if "[51]" not in stem:
                replies.append({"code": 200, "result": {"songs": [dict(catalog, **r) for r in results]}})
            replies += [{"code": 200, "songs": [catalog], "privileges": [{"id": 51, "st": 0}]},
                        {"code": 200} if match_result is None else match_result]
            with patch.object(task.client, "api", side_effect=replies) as api, \
                    patch("cloud_uploads.audio_metadata", return_value=(*tags, 200_000)):
                status, count = task.run([path], lambda *_: None)
            self.assertEqual(path.read_bytes(), b"fLaCfixture")
            self.assertEqual(count, 1)
            self.assertIn("失败 0 首", status)
        return status, [(call.args[0], call.args[1]) for call in api.call_args_list]

    def test_published_upload_with_embedded_tags_is_linked(self):
        status, requests = self.run_with_catalog("音轨 01", ("示例歌曲", "示例歌手"), [{}], duration=0)
        self.assertIn("自动匹配 1 首", status)
        self.assertEqual(requests[3][0], "/api/cloud/pub/v2")
        self.assertEqual(requests[-1], ("/api/cloud/user/song/match",
                                        {"userId": 37, "songId": 17, "adjustSongId": 51}))

    def test_catalog_id_in_download_filename_works_without_embedded_tags(self):
        status, requests = self.run_with_catalog("示例歌曲 - 示例歌手 [51] [超清母带]", ("", ""), [])
        self.assertIn("自动匹配 1 首", status)
        self.assertNotIn("/api/cloudsearch/pc", [request[0] for request in requests])

    def test_artist_first_filename_and_unmatched_recordings(self):
        status, _ = self.run_with_catalog("示例歌手 - 示例歌曲", ("", ""), [{}])
        self.assertIn("自动匹配 1 首", status)
        for results in ([], [{"dt": 208_000}], [{}, {"id": 52}]):
            with self.subTest(results=results):
                status, requests = self.run_with_catalog("示例歌手 - 示例歌曲", ("", ""), results)
                self.assertIn("自动匹配 0 首", status)
                self.assertEqual(requests[-1][0], "/api/cloudsearch/pc")

    def test_catalog_write_failure_preserves_the_published_upload(self):
        for failure in ({"code": 500}, TimeoutError()):
            with self.subTest(failure=failure):
                status, requests = self.run_with_catalog("音轨 01", ("示例歌曲", "示例歌手"), [{}], failure)
                self.assertIn("自动匹配 0 首", status)
                self.assertEqual(requests[-1][0], "/api/cloud/user/song/match")

    def test_batch_progress_is_reported_per_file(self):
        task = CloudUploads({}, Event())
        events = []

        def upload(path, progress):
            progress(.4)
            if path.name == "first.flac":
                raise DownloadError("连接失败")
            progress(1)
            return 17, path.name, ("", "", 0)

        with patch.object(task, "upload", side_effect=upload), patch.object(task, "match_upload", return_value=True):
            _, count = task.run([Path("first.flac"), Path("second.flac")], lambda *event: events.append(event))
        self.assertEqual(count, 1)
        self.assertEqual(events, [(0, "checking", 0), (0, "uploading", .4), (0, "failed", None, "连接失败"),
                                  (1, "checking", 0), (1, "uploading", .4), (1, "uploading", 1),
                                  (1, "matching", 1), (1, "uploaded", 1, "已同步歌曲信息")])

    def test_sends_ordered_chunks_to_netease_over_https(self):
        task = CloudUploads({"MUSIC_U": "fixture"}, Event())
        grant = {"bucket": "music-test", "objectKey": "file/测试", "token": "NOS fixture"}
        responses = [{"upload": ["https://example.org", "http://nosup-jd1.127.net"]},
                     {"offset": 3, "context": "state"}, {"offset": 5}]
        progress = []
        with patch("cloud_uploads.UPLOAD_CHUNK", 3), \
                patch.object(task.client, "read_response", side_effect=responses) as send:
            task.upload_bytes(BytesIO(b"12345"), 5, "mp3", grant, progress.append)
        first, last = (call.args[0] for call in send.call_args_list[1:])
        self.assertEqual(first.host, "nosup-jd1.127.net")
        self.assertEqual(first.type, "https")
        self.assertEqual(first.get_header("X-nos-token"), "NOS fixture")
        self.assertFalse(first.has_header("Cookie"))
        self.assertEqual((first.data, last.data), (b"123", b"45"))
        self.assertEqual(parse_qs(urlsplit(last.full_url).query),
                         {"context": ["state"], "offset": ["3"], "complete": ["true"], "version": ["1.0"]})
        self.assertEqual(progress, [0.6, 1])
        for url in ("https://nosup-jd1.127.net@other.example", "https://nosup-jd1.127.net/other"):
            self.assertIsNone(upload_address(url))

    def test_does_not_add_song_when_storage_did_not_accept_the_file(self):
        task = CloudUploads({}, Event())
        with TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.flac"
            path.write_bytes(b"fLaCfixture")
            replies = [{"code": 200, "needUpload": True, "songId": "0"},
                       {"code": 200, "result": {"resourceId": 17}}]
            with patch.object(task.client, "api", side_effect=replies) as api, \
                    patch.object(task, "upload_bytes", side_effect=DownloadError("上传中断")):
                status, count = task.run([path], lambda *_: None)
        self.assertEqual(count, 0)
        self.assertIn("失败 1 首", status)
        self.assertIn("上传中断", status)
        self.assertEqual([call.args[0] for call in api.call_args_list],
                         ["/api/cloud/upload/check", "/api/nos/token/alloc"])

    def test_distinguishes_netease_publish_restriction_from_http_error(self):
        task = CloudUploads({}, Event())
        with patch.object(task.client, "api", return_value={"code": 523}):
            with self.assertRaisesRegex(DownloadError, "因合作方要求.*523"):
                task.request("/api/cloud/pub/v2", {"songid": 17}, "添加到网盘失败")
        error = HTTPError("https://music.163.com/api/upload/cloud/info/v2", 404, "", {}, BytesIO())
        with patch.object(task.client, "api", side_effect=error):
            with self.assertRaisesRegex(DownloadError, "保存音频信息失败.*HTTP 404"):
                task.request("/api/upload/cloud/info/v2", {}, "保存音频信息失败")

    def test_reports_http_error_from_audio_chunk(self):
        task = CloudUploads({}, Event())
        grant = {"bucket": "music-test", "objectKey": "fixture", "token": "NOS fixture"}
        error = HTTPError("https://nosup-jd1.127.net/", 404, "", {}, BytesIO())
        replies = [{"upload": ["https://nosup-jd1.127.net"]}, error]
        with patch.object(task.client, "read_response", side_effect=replies):
            with self.assertRaisesRegex(DownloadError, "上传音频分片失败.*HTTP 404"):
                task.upload_bytes(BytesIO(b"fixture"), 7, "flac", grant, lambda _: None)
