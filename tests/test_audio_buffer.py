"""Native CDN request boundaries and complete, bounded audio delivery."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

import app
from audio_buffer import AudioBuffer, MAX_DOWNLOAD_BYTES, audio_uri, delivery_script, open_audio_range
from gi.repository import GLib


class AudioBufferTests(unittest.TestCase):
    def setUp(self):
        self.send = Mock()
        self.buffer = AudioBuffer(app.WEBKIT_API, self.send)

    def job(self, size=0, declared=0):
        job = {'id': 'fixture-1', 'cancel': app.Gio.Cancellable(), 'stream': Mock(),
               'size': size, 'declared': declared, 'mime': 'audio/mpeg'}
        self.buffer.jobs[job['id']] = job
        return job

    def test_only_music_cdn_https_destinations_are_allowed(self):
        self.assertEqual(audio_uri('http://m10.music.126.net/song.mp3?key=test'),
                         'https://m10.music.126.net/song.mp3?key=test')
        for uri in ('file:///tmp/a', 'https://127.0.0.1/a', 'https://m10.music.126.net.example.com/a',
                    'https://user@m10.music.126.net/a', 'https://m10.music.126.net:8080/a',
                    'https://[broken', 'https://music.163.com/api/a'):
            with self.subTest(uri=uri):
                self.assertIsNone(audio_uri(uri))

    def test_invalid_destination_does_not_start_request(self):
        with patch.object(self.buffer, 'start') as start:
            self.buffer.request('fixture-1', 'http://127.0.0.1/private')
            start.assert_not_called()
        self.send.assert_called_once_with('fixture-1', 'failed', {})

    def test_audio_always_uses_explicit_direct_proxy_resolver(self):
        self.assertIsInstance(self.buffer.session.props.proxy_resolver, app.Gio.SimpleProxyResolver)
        self.assertEqual(self.buffer.session.props.proxy_resolver.lookup(
            'https://m10.music.126.net/fixture.mp3', None), ['direct://'])

    def test_native_session_delivers_complete_audio_across_soup_versions(self):
        payload = b'fixture-audio-' * 12000
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get('Referer')))
                self.send_response(200)
                self.send_header('Content-Type', 'audio/mpeg')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        loop = GLib.MainLoop()
        chunks, outcomes, heads = [], [], []

        def deliver(identifier, event, data, continuation=None):
            if event == 'head':
                # The page learns the length first, before any audio data.
                self.assertEqual(chunks, [])
                heads.append(data)
                continuation()
            elif event == 'chunk':
                chunks.append(data['data'])
                continuation()
            else:
                outcomes.append((event, data))
                loop.quit()

        def timeout():
            outcomes.append(('timeout', {}))
            loop.quit()
            return GLib.SOURCE_REMOVE

        server = HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.buffer.send = deliver
        timer = GLib.timeout_add_seconds(10, timeout)
        try:
            # The loopback fixture checks the native transport; production URL
            # validation is tested separately and still permits only the CDN.
            with patch('audio_buffer.audio_uri', return_value=(
                    'http://127.0.0.1:%d/fixture.mp3' % server.server_port)):
                self.buffer.request('fixture-1', 'https://m10.music.126.net/fixture.mp3')
            loop.run()
            self.assertEqual(heads, [{'bytes': len(payload), 'mime': 'audio/mpeg'}])
            self.assertEqual(outcomes, [('complete', {'bytes': len(payload), 'mime': 'audio/mpeg'})])
            self.assertEqual(b''.join(chunks), payload)
            self.assertEqual(requests, [('/fixture.mp3', 'https://music.163.com/')])
        finally:
            if outcomes != [('timeout', {})]:
                GLib.source_remove(timer)
            self.buffer.cancel_all()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_cancel_invalidates_late_callbacks(self):
        job = self.job()
        self.buffer.cancel(job['id'])
        self.assertFalse(self.buffer.active(job))
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'data')
        self.buffer.received(stream, object(), job)
        self.send.assert_not_called()

    def test_range_requires_exact_partial_response(self):
        with patch('audio_buffer.build_opener') as opener:
            resource = opener.return_value.open
            first = 'https://m10.music.126.net/cloud.flac'
            for status, content_range in [(206, 'bytes 10-12/20'), (206, 'bytes 11-13/20'),
                                           (206, 'bytes 10-12/30'), (200, None)]:
                response = MagicMock(status=status, headers={'Content-Range': content_range})
                resource.return_value = response
                if status == 206 and content_range == 'bytes 10-12/20':
                    self.assertIs(open_audio_range(first, 10, 12, 20), response)
                    self.assertEqual(resource.call_args.args[0].get_header('Range'), 'bytes=10-12')
                else:
                    with self.assertRaises(ValueError):
                        open_audio_range(first, 10, 12, 20)
                    response.close.assert_called_once()

    def test_chunks_are_delivered_with_backpressure(self):
        job = self.job(declared=3)
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'abc')
        self.buffer.received(stream, object(), job)
        identifier, event, data, continuation = self.send.call_args.args
        self.assertEqual((identifier, event), ('fixture-1', 'chunk'))
        self.assertEqual(data['data'], b'abc')
        job['stream'].read_bytes_async.assert_not_called()
        continuation()
        job['stream'].read_bytes_async.assert_called_once()

    def test_truncated_audio_is_never_completed(self):
        job = self.job(size=3, declared=4)
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'')
        self.buffer.received(stream, object(), job)
        self.send.assert_called_once_with('fixture-1', 'failed', {})
        self.assertEqual(self.buffer.jobs, {})

    def test_slow_link_stops_only_background_downloads(self):
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'audio')
        job = self.job(declared=100)
        job.update(background=True, started=10)
        with patch('audio_buffer.time.monotonic', return_value=17):
            self.buffer.received(stream, object(), job)
        self.send.assert_called_once_with('fixture-1', 'failed', {})

        self.send.reset_mock()
        job = self.job(declared=100)
        job.update(background=True, started=10)
        self.buffer.promote(job['id'])
        with patch('audio_buffer.time.monotonic', return_value=17):
            self.buffer.received(stream, object(), job)
        self.assertEqual(self.send.call_args.args[1], 'chunk')

    def test_complete_audio_has_verified_length(self):
        job = self.job(size=3, declared=3)
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'')
        self.buffer.received(stream, object(), job)
        self.send.assert_called_once_with('fixture-1', 'complete', {'bytes': 3, 'mime': 'audio/mpeg'})

    def test_stream_without_content_length_still_has_size_limit(self):
        job = self.job(size=MAX_DOWNLOAD_BYTES)
        stream = Mock()
        stream.read_bytes_finish.return_value = GLib.Bytes.new(b'x')
        self.buffer.received(stream, object(), job)
        self.send.assert_called_once_with('fixture-1', 'failed', {})

    def test_delivery_quotes_untrusted_values_as_data(self):
        script = delivery_script('fixture-1', 'failed', {'mime': "';throw new Error();//"})
        self.assertIn('"mime":', script)
        self.assertTrue(script.startswith('window.__musicNativeAudio &&'))


if __name__ == '__main__':
    unittest.main()
