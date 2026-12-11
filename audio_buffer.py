"""Bounded native downloads of the music CDN's already authorized audio URLs."""
import json
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import gi
from gi.repository import Gio, GLib

MAX_DOWNLOAD_BYTES = 1024 ** 3
# Keep native transfers bounded, including large lossless tracks.
CHUNK_BYTES = 64 * 1024
AUDIO_HEADERS = {'Referer': 'https://music.163.com/', 'User-Agent': 'NeteaseMusicDesktop/3.1.17.204416'}


def audio_uri(value):
    if not isinstance(value, str) or len(value) > 8192:
        return None
    try:
        uri = urlsplit(value)
        if (uri.scheme not in ('http', 'https') or not uri.hostname
                or not uri.hostname.endswith('.music.126.net') or uri.username
                or uri.password or uri.port not in (None, 80, 443)):
            return None
        # Music CDN requests use HTTPS, including URLs returned with an HTTP prefix.
        host = uri.hostname + (':443' if uri.port == 443 else '')
        return urlunsplit(('https', host, uri.path or '/', uri.query, ''))
    except ValueError:
        return None


class AudioRedirect(HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        uri = audio_uri(newurl)
        return super().redirect_request(req, fp, code, msg, headers, uri) if uri else None


def open_audio_range(uri, start, end, size):
    uri = audio_uri(uri)
    if not uri:
        raise ValueError('Invalid audio URL')
    request = Request(uri, headers={**AUDIO_HEADERS, 'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'})
    response = build_opener(ProxyHandler({}), AudioRedirect()).open(request, timeout=8)
    if (response.status != 206 or response.headers.get('Content-Range') != f'bytes {start}-{end}/{size}'
            or response.headers.get('Content-Encoding', 'identity') != 'identity'):
        response.close()
        raise ValueError('Invalid audio range')
    return response


class AudioBuffer:
    def __init__(self, api, send):
        gi.require_version('Soup', '3.0' if api == '4.1' else '2.4')
        from gi.repository import Soup
        self.Soup = Soup
        self.api = api
        self.send = send
        self.jobs = {}
        self.session = Soup.Session(timeout=30)
        if api == '4.0':
            self.session.props.ssl_strict = True
        self.session.props.proxy_resolver = Gio.SimpleProxyResolver(default_proxy=None)

    def cancel_all(self):
        for identifier in list(self.jobs):
            self.cancel(identifier)

    def cancel(self, identifier):
        job = self.jobs.pop(identifier, None)
        if job:
            job['cancel'].cancel()
            if job.get('stream'):
                job['stream'].close_async(GLib.PRIORITY_DEFAULT, None, None, None)

    def request(self, identifier, uri, *, background=False):
        safe_uri = audio_uri(uri)
        if (not isinstance(identifier, str) or not identifier or len(identifier) > 64
                or not all(character.isalnum() or character in '-_' for character in identifier)):
            return
        if not safe_uri or len(self.jobs) >= 2 or identifier in self.jobs:
            self.send(identifier, 'failed', {})
            return
        job = {'id': identifier, 'uri': safe_uri, 'cancel': Gio.Cancellable(),
               'size': 0, 'declared': 0, 'redirects': 0, 'stream': None, 'background': background}
        self.jobs[identifier] = job
        self.start(job)

    def promote(self, identifier):
        job = self.jobs.get(identifier)
        if job:
            job['background'] = False

    def active(self, job):
        return self.jobs.get(job['id']) is job and not job['cancel'].is_cancelled()

    def fail(self, job):
        if not self.active(job):
            return
        identifier = job['id']
        self.cancel(identifier)
        self.send(identifier, 'failed', {})

    def start(self, job):
        message = self.Soup.Message.new('GET', job['uri'])
        if message is None:
            self.fail(job)
            return
        message.set_flags(self.Soup.MessageFlags.NO_REDIRECT)
        if self.api == '4.1':
            headers = message.get_request_headers()
        else:
            headers = message.request_headers
        for name, value in AUDIO_HEADERS.items():
            headers.replace(name, value)
        job['message'] = message
        if self.api == '4.1':
            self.session.send_async(message, GLib.PRIORITY_DEFAULT, job['cancel'], self.opened, job)
        else:
            self.session.send_async(message, job['cancel'], self.opened, job)

    def opened(self, session, result, job):
        try:
            stream = session.send_finish(result)
        except GLib.Error:
            self.fail(job)
            return
        if not self.active(job):
            stream.close_async(GLib.PRIORITY_DEFAULT, None, None, None)
            return
        job['stream'] = stream
        message = job['message']
        if self.api == '4.1':
            status, headers = message.get_status(), message.get_response_headers()
        else:
            status, headers = message.status_code, message.response_headers
        if status in (301, 302, 303, 307, 308):
            target = audio_uri(urljoin(job['uri'], headers.get_one('Location') or ''))
            stream.close_async(GLib.PRIORITY_DEFAULT, None, None, None)
            job['stream'] = None
            if not target or job['redirects'] >= 5:
                self.fail(job)
                return
            job['uri'] = target
            job['redirects'] += 1
            self.start(job)
            return
        if status != 200 or headers.get_one('Content-Range'):
            self.fail(job)
            return
        try:
            job['declared'] = int(headers.get_one('Content-Length') or '0')
        except ValueError:
            self.fail(job)
            return
        if job['declared'] < 0 or job['declared'] > MAX_DOWNLOAD_BYTES:
            self.fail(job)
            return
        job['mime'] = (headers.get_one('Content-Type') or 'audio/mpeg').split(';', 1)[0]
        if not (job['mime'].startswith('audio/') or job['mime'] in ('application/octet-stream', 'application/ogg')):
            self.fail(job)
            return
        job['started'] = time.monotonic()
        # The page uses the announced length to decide how long to wait.
        self.send(job['id'], 'head', {'bytes': job['declared'], 'mime': job['mime']}, lambda: self.read(job))

    def read(self, job):
        if self.active(job):
            job['stream'].read_bytes_async(CHUNK_BYTES, GLib.PRIORITY_DEFAULT, job['cancel'], self.received, job)

    def received(self, stream, result, job):
        try:
            data = stream.read_bytes_finish(result).get_data()
        except GLib.Error:
            self.fail(job)
            return
        if not self.active(job):
            return
        if not data:
            if not job['size'] or (job['declared'] and job['size'] != job['declared']):
                self.fail(job)
                return
            self.jobs.pop(job['id'], None)
            stream.close_async(GLib.PRIORITY_DEFAULT, None, None, None)
            self.send(job['id'], 'complete', {'bytes': job['size'], 'mime': job['mime']})
            return
        job['size'] += len(data)
        if job['size'] > MAX_DOWNLOAD_BYTES:
            self.fail(job)
            return
        if job.get('background'):
            elapsed = time.monotonic() - job['started']
            if elapsed >= 6 and job['size'] < elapsed * 384 * 1024:
                self.fail(job)
                return
        self.send(job['id'], 'chunk', {'data': data},
                  lambda: self.continue_reading(job))

    def continue_reading(self, job):
        if job.get('background'):
            # Yield between reads so speculative songs leave bandwidth available.
            GLib.timeout_add(16, self.read, job)
        else:
            self.read(job)


def delivery_script(identifier, event, value):
    return 'window.__musicNativeAudio && window.__musicNativeAudio(%s,%s,%s)' % (
        json.dumps(identifier), json.dumps(event), json.dumps(value))
