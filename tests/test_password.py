"""Changing the page password in Settings."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from tests.support import Base, fresh_server

OLD, NEW = 'the old password', 'a new long password'


class PasswordTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.auth = self.ui.auth
        self.patch(self.auth, 'SETTINGS_FILE', self.tmp / 'data' / 'settings.json')
        self.patch(self.ui.Config, 'password_hash', self.auth.hash_password(OLD, 1000))
        self.patch(self.ui.Config, 'username', '')
        self.patch(self.auth, 'HASH_ITERATIONS', 1000)
        self.patch(self.ui.time, 'sleep', lambda s: None)
        server = ThreadingHTTPServer(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'

    def call(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data, headers or {}, method='GET' if data is None else 'POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.headers, r.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read().decode()

    def sign_in(self, password):
        status, headers, _ = self.call('/login', {'password': password})
        if status != 200:
            return None
        cookie = headers['Set-Cookie'].split(';')[0]
        token = self.call('/', headers={'Cookie': cookie})[2].split("const TOKEN = '")[1].split("'")[0]
        return {'Cookie': cookie, 'X-UI-Token': token}

    def change(self, session, current=OLD, new=NEW, **extra):
        return self.call('/api/settings/password', {'current': current, 'new': new, **extra}, session)[0]

    def test_the_new_password_signs_in_and_every_session_ends(self):
        here, elsewhere = self.sign_in(OLD), self.sign_in(OLD)
        self.assertEqual(self.change(here), 200)
        for session in (here, elsewhere):
            self.assertEqual(self.call('/api/settings', headers=session)[0], 401)
        self.assertIsNone(self.sign_in(OLD))
        self.assertIsNotNone(self.sign_in(NEW))
        self.assertNotIn(NEW, self.auth.SETTINGS_FILE.read_text(encoding='utf-8'))

    def test_a_password_set_on_the_host_wins_again(self):
        self.change(self.sign_in(OLD))
        self.ui.Config.password_hash = self.auth.hash_password('set on the host', 1000)
        self.assertIsNone(self.sign_in(NEW))
        self.assertIsNotNone(self.sign_in('set on the host'))

    def test_a_wrong_current_password_or_a_short_new_one_changes_nothing(self):
        session = self.sign_in(OLD)
        self.assertEqual(self.change(session, current='wrong'), 400)
        self.assertEqual(self.change(session, new='short'), 400)
        self.assertIsNotNone(self.sign_in(OLD))

    def test_guessing_the_current_password_is_stopped(self):
        session = self.sign_in(OLD)
        for _ in range(5):
            self.assertEqual(self.change(session, current='wrong'), 400)
        self.assertEqual(self.change(session), 429)

    def test_with_two_step_sign_in_it_takes_a_code(self):
        session = self.sign_in(OLD)
        secret = self.auth.two_step({'action': 'start'})['secret']
        self.patch(self.auth, 'clock', lambda: 1_700_000_010.0)
        step = 1_700_000_010 // 30
        self.auth.two_step({'action': 'enable', 'code': self.auth.totp_code(secret, step - 1)})
        self.assertEqual(self.change(session), 400)
        self.assertEqual(self.change(session, code=self.auth.totp_code(secret, step)), 200)

    def test_the_api_token_cannot(self):
        token = self.auth.api_token({})['token']
        self.assertEqual(self.change({'Authorization': f'Bearer {token}'}), 403)
