"""Two-step sign-in: the codes (RFC 6238), turning it on and off, signing in with it."""
import base64
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from stack_ui import qr
from tests.support import Base, fresh_server

RFC_SECRET = base64.b32encode(b'12345678901234567890').decode()


class TotpTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.auth = self.ui.auth
        self.patch(self.auth, 'SETTINGS_FILE', self.tmp / 'data' / 'settings.json')
        self.patch(self.ui.Config, 'password_hash', self.auth.hash_password('pw', 1000))
        self.patch(self.ui.Config, 'username', '')
        self.now = 1_700_000_010.0
        self.patch(self.auth, 'clock', lambda: self.now)

    def code(self, secret, step=0):
        return self.auth.totp_code(secret, int(self.now // 30) + step)

    def enable(self):
        secret = self.auth.two_step({'action': 'start'})['secret']
        self.auth.two_step({'action': 'enable', 'code': self.code(secret, -1)})
        return secret

    def test_the_codes_of_the_rfc(self):
        self.assertEqual(self.auth.totp_code(RFC_SECRET, 59 // 30), '287082')
        self.assertEqual(self.auth.totp_code(RFC_SECRET, 1111111109 // 30), '081804')

    def test_it_is_on_only_after_a_right_code(self):
        started = self.auth.two_step({'action': 'start'})
        self.assertIn(f'secret={started["secret"]}', started['uri'])
        self.assertTrue(started['uri'].startswith('otpauth://totp/'))
        self.assertEqual(started['qr'], qr.matrix(started['uri']))
        with self.assertRaises(ValueError):
            self.auth.two_step({'action': 'enable', 'code': 'abc'})
        self.assertFalse(self.auth.settings_view()['totp'])
        self.auth.two_step({'action': 'enable', 'code': self.code(started['secret'])})
        self.assertTrue(self.auth.settings_view()['totp'])
        self.assertNotIn(started['secret'], json.dumps(self.auth.settings_view()))
        with self.assertRaises(ValueError):   # on already: a stolen session cannot put its own secret in
            self.auth.two_step({'action': 'start'})

    def test_turning_it_off_takes_a_code(self):
        secret = self.enable()
        with self.assertRaises(ValueError):
            self.auth.two_step({'action': 'disable', 'code': ''})
        self.auth.two_step({'action': 'disable', 'code': self.code(secret)})
        self.assertFalse(self.auth.settings_view()['totp'])

    def test_a_code_works_once_and_only_near_its_time(self):
        secret = self.enable()
        self.assertFalse(self.auth.use_code(self.code(secret, -3)))
        self.assertFalse(self.auth.use_code(self.code(secret, 3)))
        good = self.code(secret)
        self.assertTrue(self.auth.use_code(good))
        self.assertFalse(self.auth.use_code(good))

    def sign_in(self, **body):
        req = urllib.request.Request(self.base + '/login', json.dumps(body).encode(),
                                     {'Content-Type': 'application/json'}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status
        except urllib.error.HTTPError as exc:
            return exc.code

    def test_signing_in_needs_the_password_and_the_code(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'
        self.patch(self.ui.time, 'sleep', lambda s: None)

        def page():
            with urllib.request.urlopen(self.base + '/', timeout=10) as r:
                return r.read().decode()
        self.assertNotIn('id="code"', page())
        secret = self.enable()
        self.assertIn('id="code"', page())
        self.assertEqual(self.sign_in(password='pw'), 401)
        self.assertEqual(self.sign_in(password='wrong', code=self.code(secret)), 401)
        self.assertEqual(self.sign_in(password='pw', code=self.code(secret)), 200)   # a wrong password used up no code
