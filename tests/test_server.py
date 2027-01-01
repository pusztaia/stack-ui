import os
import re
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from tests.support import Base, compose_yaml, make_stack, fresh_server
from stack_ui import __version__
from stack_ui import stacks as st


class ServerTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.patch(self.ui.auth, 'SETTINGS_FILE', self.tmp / 'settings.json')
        make_stack(self.stacks, 'web', compose_yaml('web'))

    def test_overview_and_deploy(self):
        self.assertIsNone(self.ui.overview()['stacks'][0]['stack'])
        self.assertTrue(self.ui.run_deploy('web', pull=False, remove=[])['ok'])
        self.mock.add_container('web', project='web')
        self.assertEqual(self.ui.overview()['stacks'][0]['stack'], {'status': 1})

    def test_hide_undeployed_flag(self):
        """STACK_UI_HIDE_UNDEPLOYED only tells the page; the API still lists every folder (the client needs them)."""
        self.assertFalse(self.ui.overview()['hideUndeployed'])
        os.environ['STACK_UI_HIDE_UNDEPLOYED'] = 'true'
        self.addCleanup(os.environ.pop, 'STACK_UI_HIDE_UNDEPLOYED', None)
        self.ui = fresh_server()
        self.patch(self.ui.auth, 'SETTINGS_FILE', self.tmp / 'settings.json')
        data = self.ui.overview()
        self.assertTrue(data['hideUndeployed'])
        self.assertEqual([s['name'] for s in data['stacks']], ['web'])

    def test_pages_carry_a_content_security_policy_with_a_fresh_nonce(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/'

        def get():
            with urllib.request.urlopen(url, timeout=10) as r:
                return r.headers['Content-Security-Policy'], r.read().decode('utf-8')

        seen = set()
        for password in ('', self.ui.auth.hash_password('x', iterations=1)):   # the page, then the sign-in page
            self.patch(self.ui.Config, 'password_hash', password)
            for _ in range(2):
                policy, html = get()
                nonce = re.search(r"script-src 'nonce-([A-Za-z0-9_-]{16,})'", policy).group(1)
                seen.add(nonce)
                for part in ("default-src 'none'", "frame-ancestors 'none'", "base-uri 'none'", "connect-src 'self'"):
                    self.assertIn(part, policy)
                self.assertNotIn('__NONCE__', html)
                tags = re.findall(r'<script\b[^>]*>', html)
                self.assertTrue(tags)
                for tag in tags:
                    self.assertIn(f'nonce="{nonce}"', tag)
        self.assertEqual(len(seen), 4)

    def test_legacy_project_drift_unknown(self):
        self.mock.add_container('web', project='web')
        self.assertEqual(self.ui.drift(), {'web': {'state': 'unknown', 'changes': []}})

    def test_podman_unreadable_refuses_changes(self):
        self.mock.fail[('GET', '/containers/json')] = (500, 'down')
        self.assertIn('down', self.ui.overview()['podmanError'])
        self.assertFalse(self.ui.run_deploy('web', pull=False, remove=[])['ok'])
        self.assertEqual(self.compose_calls(), [])

    def test_save_without_env(self):
        make_stack(self.stacks, 'noenv', compose_yaml('noenv'), env=None)
        self.assertIsNone(self.ui.files('noenv')['envText'])
        self.ui.save_files('noenv', {'composeText': compose_yaml('noenv') + '# x\n', 'envText': 'A=1\n'})
        self.assertEqual(sorted(p.name for p in (self.stacks / 'noenv').iterdir() if p.is_file()), ['compose.yaml'])
        self.assertEqual(self.ui.preview_files('noenv', {'composeText': compose_yaml('noenv'), 'envText': None})['env'], '')

    def test_upload_without_env(self):
        r = self.ui.upload({'name': 'up', 'files': {'compose.yaml': compose_yaml('up')}})
        self.assertIsNone(r['env'])
        self.assertIn('up', [f.name for f, _, _ in st.discover()])

    def test_upload_dot_env(self):
        r = self.ui.upload({'name': 'up2', 'files': {'compose.yaml': compose_yaml('up2'), '.env': 'TZ=UTC\n'}})
        self.assertEqual(r['env'], '.env')

    def test_self_project_protected(self):
        self.patch(self.ui.core, 'SELF', 'stack-ui')
        self.mock.add_container('stack-ui', project='tools')
        self.mock.add_container('tools-helper', project='tools')
        rows = {r['name']: r for r in self.ui.container_table()['containers']}
        self.assertTrue(rows['stack-ui']['protected'] and rows['tools-helper']['protected'])
        for action in ('stop', 'remove'):
            with self.assertRaises(ValueError):
                self.ui.container_do({'name': 'tools-helper', 'action': action})

    def test_self_by_container_id(self):
        self.patch(self.ui.core, 'SELF', 'id-stac')       # HOSTNAME is the short container id
        self.mock.add_container('stack-ui')
        self.assertTrue(self.ui.container_table()['containers'][0]['protected'])

    def test_protected_env_lists(self):
        self.patch(self.ui.core, 'PROTECTED', {'db'})
        self.patch(self.ui.podman_objects, 'PROTECTED_NETWORKS', {'podman', 'lan'})
        self.mock.add_container('db')
        self.mock.networks.append({'name': 'lan', 'driver': 'bridge', 'subnets': []})
        self.assertTrue({r['name']: r for r in self.ui.container_table()['containers']}['db']['protected'])
        self.assertTrue({r['name']: r for r in self.ui.network_list()['networks']}['lan']['protected'])

    def test_settings_view(self):
        self.assertEqual(self.ui.settings_view(), {'tokenSet': False, 'totp': False, 'version': __version__})

    def test_main_requires_stacks_dir(self):
        self.patch(st, 'STACKS_DIR', None)
        self.assertEqual(self.ui.main(['--no-browser', '--port', '0']), 1)

    def test_main_requires_password_off_loopback(self):
        self.assertEqual(self.ui.main(['--bind', '0.0.0.0', '--port', '0', '--password-file', '']), 1)
