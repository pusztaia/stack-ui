"""Does the page escape what the server tells it? The server is filled with hostile text (container, image, network, volume
and secret names, labels, ports, compose file content, Podman's error messages), the page's script runs in Node
(tests/page_escape.js) against it, and every HTML string the page builds for every view is searched for the raw text.
tests/test_page.py only looks for strings in the page and tests/page_logic.js calls single functions; this follows the data
through the real views. Skipped where Node is not installed; the CI installs it before the tests."""
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from tests.support import Base, fresh_server, make_stack, ROOT

PAYLOADS = {
    'img': '<img src=x onerror=PWN1()>',
    'svg': '"><svg onload=PWN2()>',
    'script': "'><script>PWN3()</script>",
    'cell': '</td><b id=PWN4>',
}
# (route, does hostile text reach it?) - the views that list what Podman and the stack folders hold
DATA_ROUTES = ['stacks', 'stacks/web', 'stacks/web/files', 'containers', 'links', 'images', 'networks', 'volumes', 'secrets']
OTHER_ROUTES = ['stacks/web/history', 'stacks/web/diff', 'resources', 'health', 'activity', 'settings']


def hostile_compose() -> str:
    q = json.dumps
    return (f'services:\n  app:\n    image: {q(PAYLOADS["svg"])}\n    container_name: web\n'
            f'    labels:\n      {q(PAYLOADS["script"])}: {q(PAYLOADS["img"])}\n'
            f'  {q(PAYLOADS["cell"])}:\n    image: docker.io/library/nginx:latest\n')


@unittest.skipUnless(shutil.which('node'), 'needs Node')
class PageEscapeTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.patch(self.ui.auth, 'SETTINGS_FILE', self.tmp / 'settings.json')
        self.ui.Config.password_hash = ''
        make_stack(self.stacks, 'web', hostile_compose())
        p = PAYLOADS
        self.mock.add_container(p['img'], project='web', image=p['svg'], networks=[p['cell']], volumes=[p['script']],
                                labels={p['script']: p['img']}, env=[f'K={p["svg"]}'],
                                ports=[{'host_ip': p['svg'], 'container_port': 80, 'host_port': 8080, 'protocol': p['cell']},
                                       {'host_ip': p['svg'], 'container_port': 81, 'host_port': 8081, 'protocol': 'tcp'}])
        self.mock.add_container(p['svg'], image=p['script'], state=p['cell'], labels={'io.podman.compose.project': p['img']})
        self.mock.images.append({'Id': 'imgA', 'RepoTags': [p['svg'], p['script']], 'RepoDigests': [p['img']], 'Size': 1, 'Created': 1})
        self.mock.networks.append({'name': p['img'], 'driver': p['svg'], 'subnets': [{'subnet': p['script'], 'gateway': p['cell']}]})
        self.mock.volumes.append({'Name': p['cell'], 'Driver': p['svg'], 'Mountpoint': p['script']})
        self.mock.secrets[p['img']] = b'x'
        self.ui.links.save({'hidden': [], 'added': [{'name': p['img'] + p['script'], 'url': 'http://x/?' + p['cell'].replace(' ', '').replace('<', '').replace('>', '')}]})
        server = ThreadingHTTPServer(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'

    def served_script(self) -> str:
        """The page's script as the server serves it: with the page token its API calls must carry."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            html = r.read().decode('utf-8')
        return re.search(r'<script nonce="[^"]+">(.*)</script>', html, re.S).group(1)

    def run_node(self, routes) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / 'page.js'
            script.write_bytes(self.served_script().encode('utf-8'))
            config = Path(tmp) / 'config.json'
            config.write_text(json.dumps({'payloads': PAYLOADS, 'routes': routes}), encoding='utf-8')
            r = subprocess.run(['node', str(ROOT / 'tests' / 'page_escape.js'), str(script), self.base, str(config)],
                               capture_output=True, timeout=90)
        out = r.stdout.decode('utf-8', 'replace')
        err = r.stderr.decode('utf-8', 'replace')
        self.assertEqual(r.returncode, 0, out + err)
        return json.loads(out.strip().splitlines()[-1])

    def check(self, routes):
        routes = [{'path': r, 'expect': expect} for r, expect in routes]
        result = self.run_node(routes)
        self.assertEqual(result['violations'], [], 'hostile text reached the page as HTML')
        for route in (r['path'] for r in routes if r['expect']):
            self.assertTrue(any(key.startswith(route + ':') for key in result['seen']),
                            f'{route} never showed the hostile text (escaped): the test would pass for nothing')
        return result

    def test_what_the_server_lists_is_escaped(self):
        self.check([(r, True) for r in DATA_ROUTES] + [(r, False) for r in OTHER_ROUTES])

    def test_the_schedule_the_updates_and_the_running_change_are_escaped(self):
        p, ui = PAYLOADS, self.ui
        bad = p['img'] + p['svg'] + p['script']
        with ui.schedule.LOCK:   # /api/schedule (Settings) and the alert bar (/api/operation)
            ui.schedule._state = ui.schedule.clean({
                'runs': [{'started': bad, 'error': bad, 'checked': 1,
                          'results': [{'stack': 'web', 'result': 'failed', 'reason': bad, 'log': [bad]}]}],
                'alerts': [{'stack': 'web', 'at': '', 'result': 'failed', 'reason': bad}]})
        self.patch(ui.registry, 'updates', lambda check: {'checkedAt': '2026-11-30T04:00:00+00:00', 'stacks': {
            'web': {'status': 'unknown', 'images': [{'container': p['img'], 'image': p['svg'], 'status': 'unknown',
                                                    'message': bad}]}}})
        # the running change's bar; not cancellable: the stub DOM "has" a Cancel button, so a cancellable one only
        # updates the bar's text (textContent) instead of building it
        self.patch(ui.core, 'CURRENT', ui.core.Operation('deploy', bad))
        # the queue under the bar (/api/operation): Podman's error and the busy text are not the page's own
        self.patch(ui.power_queue, 'ITEMS', [
            {'id': 1, 'stack': bad, 'action': 'stop', 'state': 'failed', 'error': bad, 'busy': '', 'started': 1, 'ended': 2, 'cancel': False},
            {'id': 2, 'stack': 'web', 'action': 'start', 'state': 'waiting', 'error': '', 'busy': bad, 'started': None, 'ended': None, 'cancel': False}])
        self.check([('settings', True), ('stacks', True), ('stacks/web', True)])

    def test_the_services_of_an_update_are_escaped(self):
        # the Update dialog lists the services to choose from (their names and images come from the compose file)
        # while the stack's files are the deployed ones
        compose = self.stacks / 'web' / 'compose.yaml'   # a risk names the host path from the compose file
        volume = json.dumps('/etc/' + PAYLOADS['svg'] + ':/x')
        compose.write_bytes(compose.read_bytes().replace(b'    image:', f'    volumes: [{volume}]\n    image:'.encode(), 1))
        self.ui.st.save_deployed(self.stacks / 'web', 'compose.yaml', '.env')
        self.check([("call:startDeploy('web')", True)])

    def test_podmans_error_messages_are_escaped(self):
        for method, path in (('GET', '/containers/json'), ('GET', '/images/json'), ('GET', '/networks/json')):
            self.mock.fail[(method, path)] = (500, PAYLOADS['img'] + PAYLOADS['svg'] + PAYLOADS['script'])
        self.check([('stacks', True), ('containers', True), ('images', True), ('networks', True)])


if __name__ == '__main__':
    unittest.main()
