"""An update pulls its images through Podman's Docker-compatible API, which reports each layer and, while it
downloads, its bytes: the page shows how far each layer is. What that API cannot pull (a short image name, a
registry that wants a login, Podman refusing) is left to podman-compose pull, as before."""
import unittest

from tests.support import Base, compose_yaml, make_stack
from tests.test_progress import ProgressBase
from stack_ui import core, lifecycle
from stack_ui import podman_api as pa
from stack_ui import stacks as st

REF = 'docker.io/library/nginx:latest'
A, B = 'a' * 12, 'b' * 12


class PullLayersTest(Base):
    def test_each_event_comes_as_it_is(self):
        got = []
        pa.pull_layers('docker.io/library/redis:7', got.append)
        self.assertEqual([e['status'] for e in got],
                         ['Pulling fs layer', 'Pulling fs layer', 'Downloading', 'Download complete', 'Already exists'])
        self.assertEqual(got[2]['progressDetail'], {'current': 1000, 'total': 4000})
        self.assertIn(('POST', '/compat/images/create', {'fromImage': 'docker.io/library/redis:7'}), self.mock.calls)

    def test_an_error_line_fails_the_pull(self):
        self.mock.pull_errors['docker.io/library/redis:7'] = 'manifest unknown'
        with self.assertRaises(pa.PodmanError) as caught:
            pa.pull_layers('docker.io/library/redis:7', lambda e: None)
        self.assertIn('manifest unknown', str(caught.exception))


class LayerEventsTest(ProgressBase):
    def event(self, track, status, lid, **detail):
        track.event({'status': status, 'progressDetail': detail, 'id': lid})

    def test_a_layer_downloads_then_is_done(self):
        track = st.PullProgress(1)
        track.start('ghcr.io/example/app:1')
        self.event(track, 'Pulling fs layer', A)
        self.event(track, 'Already exists', B)
        self.assertEqual(self.op.progress['layers'], [{'id': A, 'state': 'waiting'}, {'id': B, 'state': 'exists'}])
        self.event(track, 'Downloading', A, current=25, total=100)
        p = self.op.progress
        self.assertEqual(p['layers'][0], {'id': A, 'state': 'pulling', 'current': 25, 'total': 100})
        self.assertEqual(p['part'], 0.25)
        self.assertEqual(p['detail'], 'ghcr.io/example/app:1, 2 layers: 1 downloading, 1 already here')
        self.event(track, 'Download complete', A)
        self.assertEqual(self.op.progress['layers'][0], {'id': A, 'state': 'done', 'current': 100, 'total': 100})
        self.assertEqual(self.op.progress['part'], 1.0)
        track.image_done()
        self.assertEqual((self.op.progress['done'], self.op.progress.get('part', 0)), (1, 0))

    def test_the_next_image_starts_its_own_part(self):
        track = st.PullProgress(2)
        track.start('a:1')
        self.event(track, 'Downloading', A, current=50, total=100)
        track.image_done()
        track.start('b:1')
        self.event(track, 'Downloading', B, current=10, total=100)
        self.assertEqual((self.op.progress['done'], self.op.progress['part']), (1, 0.1))

    def test_what_it_does_not_know_is_left_out(self):
        track = st.PullProgress(1)
        for item in ({'status': 'Downloading', 'id': '<b>x'}, {'status': 'Resolving'}, 'text', {'id': A},
                     {'status': 'Downloading', 'id': A, 'progressDetail': {'current': 'x', 'total': -1}}):
            track.event(item)
        self.assertEqual([x['state'] for x in (self.op.progress or {}).get('layers', [])], ['pulling'])
        self.assertNotIn('current', self.op.progress['layers'][0])

    def test_a_cancelled_change_stops_at_the_next_event(self):
        track = st.PullProgress(1)
        self.op.cancelled = True
        with self.assertRaises(st.StackError) as caught:
            self.event(track, 'Downloading', A, current=1, total=2)
        self.assertEqual(str(caught.exception), st.CANCELLED)


class PullImagesTest(Base):
    def test_the_images_as_podman_compose_resolves_them(self):
        folder = make_stack(self.stacks, 'web', 'services:\n'
                            '  a:\n    image: ${A_IMAGE:-docker.io/library/nginx}:${A_TAG:-1}\n'
                            '  b:\n    image: docker.io/library/nginx:2\n'
                            '  c:\n    image: docker.io/library/nginx:2\n'       # the same image once
                            '  d:\n    build: .\n    image: localhost/mine:1\n'  # built here
                            '  e:\n    image: localhost/kept:1\n    pull_policy: never\n',
                            env='A_TAG=3\n')
        self.assertEqual(st.pull_images(folder, 'compose.yaml', '.env'),
                         ['docker.io/library/nginx:2', 'docker.io/library/nginx:3'])
        self.assertEqual(st.pull_images(folder, 'compose.yaml', '.env', ['a']), ['docker.io/library/nginx:3'])
        self.assertEqual(st.pull_images(folder, 'compose.yaml', None), ['docker.io/library/nginx:1', 'docker.io/library/nginx:2'])
        (folder / 'compose.yaml').write_bytes(b'not: [yaml')
        self.assertIsNone(st.pull_images(folder, 'compose.yaml', '.env'))

    def test_which_names_the_api_pulls(self):
        for ref in ('docker.io/library/nginx:1', 'ghcr.io/a/b:latest', 'localhost:5000/x:1', 'quay.io/a/b@sha256:' + 'f' * 64):
            self.assertTrue(st.api_pullable(ref), ref)
        for ref in ('nginx', 'nginx:1', 'library/nginx:1', 'docker.io/x/${TAG}', 'docker.io/a b:1', ''):
            self.assertFalse(st.api_pullable(ref), ref)


class DeployPullTest(Base):
    def setUp(self):
        super().setUp()
        self.folder = make_stack(self.stacks, 'web', compose_yaml('web'))
        self.log = []

    def deploy(self, **kw):
        return lifecycle.deploy(self.folder, 'compose.yaml', '.env', approve=lambda c: True, pull=True,
                                log=self.log.append, **kw)

    def compose_commands(self):
        return [c[c.index('.env') + 1] for c in self.compose_calls()]

    def test_the_images_are_pulled_through_the_api_not_podman_compose(self):
        self.deploy()
        self.assertEqual(self.mock.pulled, [REF])
        self.assertEqual(self.compose_commands(), ['up'])
        self.assertIn(f'pulling {REF}', self.log)

    def test_the_api_refusing_leaves_the_pull_to_podman_compose(self):
        self.mock.fail[('POST', '/compat/images/create')] = (500, 'no')
        self.deploy()
        self.assertEqual(self.compose_commands(), ['pull', 'up'])
        self.assertTrue(any('podman-compose pulls' in line for line in self.log), self.log)

    def test_a_failed_api_pull_is_tried_by_podman_compose(self):
        self.mock.pull_errors[REF] = 'unauthorized: authentication required'
        self.deploy()
        self.assertEqual(self.compose_commands(), ['pull', 'up'])

    def test_a_short_image_name_is_pulled_by_podman_compose(self):
        (self.folder / 'compose.yaml').write_bytes(b'services:\n  app:\n    image: nginx:1\n    container_name: web\n')
        self.deploy()
        self.assertEqual((self.mock.pulled, self.compose_commands()), ([], ['pull', 'up']))

    def test_a_cancelled_pull_changes_nothing_and_is_not_retried(self):
        with core.operation('deploy', 'web', cancellable=True) as op:
            op.cancelled = True
            with self.assertRaises(st.StackError) as caught:
                self.deploy()
        self.assertEqual(str(caught.exception), st.CANCELLED)
        self.assertEqual(self.compose_commands(), [])


if __name__ == '__main__':
    unittest.main()
