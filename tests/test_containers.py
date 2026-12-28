import json

from tests.support import Base, compose_yaml, make_stack, fresh_server
from stack_ui import activity
from stack_ui import core
from stack_ui import podman_api as pa
from stack_ui import stackops


class ContainersTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.patch(self.ui.core, 'SELF', 'stack-ui')
        make_stack(self.stacks, 'web', compose_yaml('web'))
        self.mock.add_container('web', project='web', ports=[{'host_ip': '', 'host_port': 8080, 'container_port': 80,
                                                              'protocol': 'tcp'}, {'host_ip': '', 'host_port': 0,
                                                              'container_port': 9000, 'protocol': 'tcp'}], created=1760000000)
        self.mock.add_container('pair', project='web', ports=[{'host_ip': '0.0.0.0', 'host_port': 8764, 'container_port': 8764, 'range': 2,
                                                               'protocol': 'tcp'}])   # libpod merges 8764 and 8765 into one entry
        self.mock.add_container('orphan', project='gone')
        self.mock.add_container('stack-ui', project='stack-ui')

    def rows(self):
        return {r['name']: r for r in self.ui.container_table()['containers']}

    def test_table_marks_stack_and_protected(self):
        rows = self.rows()
        self.assertEqual((rows['web']['inStack'], rows['web']['stack'], rows['web']['protected']), (True, 'web', False))
        self.assertEqual((rows['orphan']['inStack'], rows['orphan']['stack']), (False, 'gone'))
        self.assertTrue(rows['stack-ui']['protected'])
        self.assertEqual(rows['web']['ports'], [{'host': '', 'port': 8080, 'container': 80, 'protocol': 'tcp'}])
        self.assertEqual(rows['web']['created'], 1760000000)

    def test_a_range_of_ports_is_spelled_out(self):
        # libpod hands neighbouring ports back as one entry with a range: both must show, not only the first
        self.assertEqual(self.rows()['pair']['ports'], [{'host': '0.0.0.0', 'port': 8764, 'container': 8764, 'protocol': 'tcp'},
                                                        {'host': '0.0.0.0', 'port': 8765, 'container': 8765, 'protocol': 'tcp'}])

    def test_host_network_is_marked(self):
        # libpod's list shows no port and no network for network_mode: host: only the inspect says it
        ha = self.mock.add_container('ha', project='web')
        ha['MockNetworkMode'] = 'host'
        rows = self.rows()
        self.assertEqual((rows['ha']['hostNetwork'], rows['orphan']['hostNetwork'], rows['web']['hostNetwork']),
                         (True, False, False))
        self.mock.inspected.clear()
        self.rows()
        self.assertEqual(self.mock.inspected, [])   # once for each container, and never one that publishes a port

    def test_actions(self):
        self.ui.container_do({'name': 'web', 'action': 'stop'})
        self.assertEqual(self.mock.containers[0]['State'], 'exited')
        self.ui.container_do({'name': 'web', 'action': 'start'})
        self.ui.container_do({'name': 'web', 'action': 'restart'})
        self.assertIn(('POST', '/containers/id-web/restart', {'t': '30'}), self.mock.calls)

    def test_remove_outside_stack(self):
        self.ui.container_do({'name': 'orphan', 'action': 'remove'})
        self.assertNotIn('orphan', self.rows())

    def test_remove_refused_for_stack_container(self):
        with self.assertRaises(ValueError):
            self.ui.container_do({'name': 'web', 'action': 'remove'})
        self.assertIn('web', self.rows())

    def test_protected_container_cannot_be_stopped_or_restarted(self):
        for action in ('stop', 'restart', 'remove'):
            with self.assertRaises(ValueError):
                self.ui.container_do({'name': 'stack-ui', 'action': action})
        self.assertEqual(self.rows()['stack-ui']['state'], 'running')

    def test_a_protected_container_is_not_restarted_through_a_stack(self):
        for name in ('stack-ui', 'other'):   # its own stack, and a stack that only names the container
            make_stack(self.stacks, name, compose_yaml('stack-ui'))
            with self.assertRaisesRegex(ValueError, 'protected'):
                stackops.restart(name, {'container': 'stack-ui'})
        self.assertFalse([c for c in self.mock.calls if c[1].endswith('/restart')])

    def test_a_deploy_does_not_remove_a_protected_container_in_its_way(self):
        make_stack(self.stacks, 'other', compose_yaml('stack-ui'))
        result = stackops.run_deploy('other', False, ['stack-ui'])
        self.assertFalse(result['ok'])
        self.assertIn('protected', '\n'.join(result['log']))
        self.assertIn('stack-ui', self.rows())
        self.assertFalse(self.compose_calls())

    def test_a_stack_holding_a_protected_container_is_not_stopped(self):
        make_stack(self.stacks, 'app', compose_yaml('db'))
        self.mock.add_container('db', project='app')
        self.patch(core, 'PROTECTED', {'db'})
        for action in ('stop', 'restart', 'delete'):
            with self.subTest(action), self.assertRaisesRegex(ValueError, 'protected'):
                stackops.stack_action('app', action, {'confirm': 'app'})
        self.assertFalse(self.compose_calls())

    def test_a_stack_holding_a_protected_container_is_not_redeployed(self):
        make_stack(self.stacks, 'app', compose_yaml('db'))
        self.mock.add_container('db', project='app')
        self.patch(core, 'PROTECTED', {'db'})
        result = stackops.run_deploy('app', False, [])
        self.assertFalse(result['ok'])
        self.assertIn('protected container', result['log'][-1])
        result = stackops.run_rollback('app')
        self.assertIn('protected container', result['log'][-1])
        self.assertFalse(self.compose_calls())
        row = next(s for s in stackops.overview()['stacks'] if s['name'] == 'app')
        self.assertEqual([(c['name'], c['protected']) for c in row['containers']], [('db', True)])

    def test_the_api_token_cannot_set_a_protected_secret(self):
        self.mock.secrets['stack-ui-password'] = b'old'
        self.addCleanup(setattr, activity.ACTOR, 'source', '')
        data = {'name': 'stack-ui-password', 'value': 'new', 'replace': True}
        activity.ACTOR.source = 'script'
        with self.assertRaisesRegex(ValueError, 'signed in on the page'):
            self.ui.secret_save(data)
        self.assertEqual(self.mock.secrets['stack-ui-password'], b'old')
        activity.ACTOR.source = 'page'
        self.ui.secret_save(data)
        self.assertEqual(self.mock.secrets['stack-ui-password'], b'new')

    def test_unknown_name_or_action(self):
        for data in ({'name': 'nope', 'action': 'stop'}, {'name': 'web', 'action': 'kill'}):
            with self.assertRaises(ValueError):
                self.ui.container_do(data)

    def test_details_masks_command_line_and_wider_names(self):
        c = self.mock.add_container('app2', env=['SECRET_KEY=Zq1', 'AWS_SECRET_ACCESS_KEY=Zq2',
                                                  'DATABASE_URL=postgres://u:Zq3@db/x', 'TZ=UTC'])
        c['MockCreate'] = ['podman', 'create', '-e', 'DB_PASSWORD=Zq4', '--env', 'API_TOKEN=Zq5', '--name', 'app2', 'img']
        c['MockCmd'] = ['--password', 'Zq6', '--admin-token=Zq7', '--verbose']
        info = self.ui.container_details('app2')
        self.assertNotIn('Zq', json.dumps(info))
        self.assertIn('TZ=UTC', info['Config']['Env'])
        self.assertIn('DATABASE_URL=postgres://u:••••@db/x', info['Config']['Env'])
        self.assertEqual(info['Args'], ['--password', '••••', '--admin-token=••••', '--verbose'])

    def test_details_masks_secret_env(self):
        self.mock.add_container('app', env=['TZ=UTC', 'API_KEY=abc', 'telegram_token=xyz', 'DB_PASSWORD=', 'NOEQUALS'])
        env = self.ui.container_details('app')['Config']['Env']
        self.assertEqual(env, ['TZ=UTC', 'API_KEY=••••', 'telegram_token=••••', 'DB_PASSWORD=••••', 'NOEQUALS'])
        with self.assertRaises(ValueError):
            self.ui.container_details('nope')


class ImagesManageTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        make_stack(self.stacks, 'web', compose_yaml('web'))
        self.mock.add_container('web', project='web', image_id='used1')
        self.mock.images += [
            {'Id': 'used1', 'RepoTags': ['docker.io/library/nginx:latest'], 'RepoDigests': ['docker.io/library/nginx@sha256:a'],
             'Size': 100, 'Created': 2, 'Architecture': 'arm64', 'Os': 'linux', 'Labels': {'x': '1'},
             'RootFS': {'Layers': ['l1', 'l2']}},
            {'Id': 'free1', 'RepoTags': ['docker.io/library/alpine:3', 'localhost/alp:keep'], 'RepoDigests': [], 'Size': 50, 'Created': 1},
        ]

    def test_pull(self):
        self.ui.image_pull({'reference': 'docker.io/library/redis:7'})
        self.assertEqual(self.mock.pulled, ['docker.io/library/redis:7'])

    def test_pull_error_and_bad_reference(self):
        self.mock.pull_errors['docker.io/library/nope:1'] = 'manifest unknown'
        with self.assertRaises(pa.PodmanError):
            self.ui.image_pull({'reference': 'docker.io/library/nope:1'})
        for bad in ('', 'Docker.io/x', 'x y', 'x;rm -rf /'):
            with self.assertRaises(ValueError):
                self.ui.image_pull({'reference': bad})
        self.assertEqual(self.mock.pulled, [])

    def test_tag(self):
        self.ui.image_tag({'id': 'free1', 'repo': 'localhost/alpine', 'tag': 'pinned'})
        self.assertIn('localhost/alpine:pinned', self.mock.images[1]['RepoTags'])
        for bad in ({'id': 'free1', 'repo': 'localhost/alpine', 'tag': 'bad tag'},
                    {'id': 'free1', 'repo': 'BAD', 'tag': 'x'}, {'id': 'nope', 'repo': 'localhost/a', 'tag': 'x'}):
            with self.assertRaises(ValueError):
                self.ui.image_tag(bad)

    def test_remove_unused_image_without_force(self):
        r = self.ui.image_remove({'id': 'free1'})
        self.assertEqual((r['removed'], r['freed']), ('free1', 50))
        self.assertEqual([i['Id'] for i in self.mock.images], ['used1'])
        deletes = [(path, q) for m, path, q in self.mock.calls if m == 'DELETE']
        self.assertTrue(deletes)
        self.assertTrue(all(q.get('force') != 'true' for _, q in deletes))     # Podman refuses if a container appeared

    def test_remove_refused_for_used_image(self):
        with self.assertRaises(ValueError):
            self.ui.image_remove({'id': 'used1'})
        self.assertEqual([i['Id'] for i in self.mock.images], ['used1', 'free1'])

    def test_details(self):
        d = self.ui.image_details('used1')
        self.assertEqual((d['architecture'], d['os'], d['layers'], d['usedBy']), ('arm64', 'linux', 2, ['web']))
        self.assertEqual(d['digests'], ['docker.io/library/nginx@sha256:a'])
        with self.assertRaises(ValueError):
            self.ui.image_details('nope')


class RealPodmanFormatsTest(Base):
    """Fields the way a real Podman 5 answers them (the mock's defaults are simpler)."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()

    def test_created_as_iso_date(self):
        c = self.mock.add_container('web')
        c['Created'] = '2026-10-08T06:52:56.251284638+02:00'
        row = self.ui.container_table()['containers'][0]
        self.assertEqual(row['created'], 1791435176)

    def test_created_variants(self):
        for value, expected in (('2026-10-08T04:52:56Z', 1791435176), (1791435176, 1791435176), ('', 0), (None, 0),
                                ('not a date', 0)):
            self.assertEqual(self.ui.unix_time(value), expected, value)
