
import shutil
from tests.support import Base, make_stack, fresh_server
from stack_ui import preflight as pf
from stack_ui import lifecycle
from stack_ui import stacks as st

NET = '''services:
  app:
    image: docker.io/library/nginx:latest
    networks:
      - proxy
networks:
  proxy:
    name: ${PROXY_NETWORK:-proxy-net}
    external: true
'''


def web(*ports, image='docker.io/library/nginx:latest', extra=''):
    lines = ''.join(f'      - {p}\n' for p in ports)
    return f'services:\n  app:\n    image: {image}\n{extra}' + (f'    ports:\n{lines}' if ports else '')


def holder(name='other', host_port=8080, protocol='tcp', host_ip='', state='running'):
    return {'Names': [name], 'State': state,
            'Ports': [{'host_ip': host_ip, 'host_port': host_port, 'container_port': 80, 'protocol': protocol}]}


class ExternalNetworkTest(Base):
    def test_a_missing_external_network_is_an_error(self):
        r = pf.check(NET, None, [], ['podman'])
        self.assertEqual(len(r['errors']), 1)
        self.assertIn('proxy-net', r['errors'][0])
        self.assertEqual(r['warnings'], [])

    def test_an_existing_external_network_is_fine(self):
        self.assertEqual(pf.check(NET, None, [], ['podman', 'proxy-net'])['errors'], [])

    def test_the_name_comes_from_the_env_file(self):
        r = pf.check(NET, 'PROXY_NETWORK=lan\n', [], ['podman', 'proxy-net'])
        self.assertEqual(len(r['errors']), 1)
        self.assertIn('lan', r['errors'][0])
        self.assertNotIn('proxy-net', r['errors'][0])

    def test_without_a_name_the_key_is_the_name(self):
        r = pf.check('services:\n  a:\n    image: docker.io/x/y:1\nnetworks:\n  lan:\n    external: true\n', None, [], [])
        self.assertIn('lan', r['errors'][0])

    def test_a_network_the_stack_creates_is_not_checked(self):
        text = 'services:\n  a:\n    image: docker.io/x/y:1\nnetworks:\n  back: {}\n'
        self.assertEqual(pf.check(text, None, [], [])['errors'], [])


class PortTest(Base):
    def test_a_port_another_container_holds_is_an_error(self):
        r = pf.check(web('"${HTTP_PORT:-8080}:80"'), None, [holder()], [])
        self.assertEqual(len(r['errors']), 1)
        self.assertIn('8080', r['errors'][0])
        self.assertIn('other', r['errors'][0])

    def test_a_port_inside_a_range_another_container_holds_is_an_error(self):
        # libpod returns 8764 and 8765 as ONE entry (host_port 8764, range 2): the second port is held too
        held = {'Names': ['pair'], 'State': 'running', 'Ports': [{'host_ip': '0.0.0.0', 'host_port': 8764, 'container_port': 8764, 'range': 2, 'protocol': 'tcp'}]}
        r = pf.check(web('"8765:80"'), None, [held], [])
        self.assertEqual(len(r['errors']), 1)
        self.assertIn('8765', r['errors'][0])
        self.assertEqual(pf.check(web('"8766:80"'), None, [held], [])['errors'], [])

    def test_a_range_the_stack_publishes_is_checked_port_by_port(self):
        held = [holder(name='other', host_port=8765)]
        for spec in ('"8764-8765:8764-8765"', '"192.0.2.10:8764-8766:80-82/tcp"', '"${A:-8764}-${B:-8765}:80-81"'):
            r = pf.check(web(spec), None, held, [])
            self.assertEqual(r['errors'], ['port 8765/tcp is already used by the container "other"'], spec)
        self.assertEqual(pf.check(web('"8766-8767:80-81"'), None, held, [])['errors'], [])
        self.assertEqual(pf.check(web('"8764-8765:80-81/udp"'), None, held, [])['errors'], [])

    def test_a_host_range_for_one_container_port_is_left_to_podman(self):
        # "8764-8766:80" (and the long form's published range): Podman takes any free port of the range
        held = [holder(host_port=8765)]
        self.assertEqual(pf.check(web('"8764-8766:80"'), None, held, [])['errors'], [])
        long = web() + '    ports:\n      - target: 80\n        published: "8764-8766"\n'
        self.assertEqual(pf.check(long, None, held, [])['errors'], [])

    def test_every_default_form_is_read_like_podman_compose(self):
        # ${A-x}: x only when A is unset; ${A:+x} / ${A+x}: x when A is set (and not empty / even if empty)
        held = [holder(host_port=8080)]
        cases = [('"${P-8080}:80"', '', 1), ('"${P-8080}:80"', 'P=9090\n', 0), ('"${P-9090}:80"', 'P=\n', 0),
                 ('"${P:+8080}:80"', 'P=1\n', 1), ('"${P:+8080}:80"', 'P=\n', 0),
                 ('"${P+8080}:80"', 'P=\n', 1), ('"${P+8080}:80"', '', 0)]
        for spec, env, errors in cases:
            self.assertEqual(len(pf.check(web(spec), env, held, [])['errors']), errors, (spec, env))

    def test_the_env_file_sets_the_port(self):
        text = web('"${HTTP_PORT:-8080}:80"')
        self.assertEqual(pf.check(text, 'HTTP_PORT=9090\n', [holder()], [])['errors'], [])
        self.assertEqual(len(pf.check(text, 'HTTP_PORT=9090\n', [holder(host_port=9090)], [])['errors']), 1)

    def test_protocol_matters(self):
        self.assertEqual(pf.check(web('"8080:80"'), None, [holder(protocol='udp')], [])['errors'], [])
        self.assertEqual(len(pf.check(web('"7359:7359/udp"'), None, [holder(host_port=7359, protocol='udp')], [])['errors']), 1)

    def test_a_stopped_container_holds_nothing(self):
        self.assertEqual(pf.check(web('"8080:80"'), None, [holder(state='exited')], [])['errors'], [])

    def test_addresses(self):
        mine = web('"192.0.2.10:8080:80"')
        self.assertEqual(pf.check(mine, None, [holder(host_ip='127.0.0.1')], [])['errors'], [])
        self.assertEqual(len(pf.check(mine, None, [holder(host_ip='')], [])['errors']), 1)
        self.assertEqual(len(pf.check(mine, None, [holder(host_ip='192.0.2.10')], [])['errors']), 1)
        self.assertEqual(len(pf.check(web('"8080:80"'), None, [holder(host_ip='127.0.0.1')], [])['errors']), 1)

    def test_long_syntax_and_a_port_without_a_host_port(self):
        long = web(extra='') + '    ports:\n      - target: 80\n        published: 8080\n        protocol: tcp\n'
        self.assertEqual(len(pf.check(long, None, [holder()], [])['errors']), 1)
        self.assertEqual(pf.check(web('"80"', '9000'), None, [holder(host_port=80)], [])['errors'], [])


class ShortImageTest(Base):
    def test_short_names_warn_with_the_full_name(self):
        for image, full in (('jc21/nginx-proxy-manager:latest', 'docker.io/jc21/nginx-proxy-manager'),
                            ('orbforge/orb', 'docker.io/orbforge/orb'), ('nginx', 'docker.io/library/nginx'),
                            ('redis:8-alpine', 'docker.io/library/redis')):
            with self.subTest(image=image):
                r = pf.check(web(image=image), None, [], [])
                self.assertEqual(r['errors'], [])
                self.assertEqual(len(r['warnings']), 1)
                self.assertIn(full, r['warnings'][0])

    def test_qualified_names_do_not(self):
        for image in ('docker.io/jc21/x', 'ghcr.io/a/b:1', 'lscr.io/linuxserver/x', 'localhost/x:dev',
                      'registry:5000/x', '192.168.1.5:5000/x'):
            with self.subTest(image=image):
                self.assertEqual(pf.check(web(image=image), None, [], [])['warnings'], [])

    def test_a_locally_built_image_is_left_alone(self):
        text = web(image='${IMG:-tools-for-gaggimate}:${TAG:-1.3}', extra='    pull_policy: never\n')
        self.assertEqual(pf.check(text, None, [], [])['warnings'], [])

    def test_the_name_may_come_from_a_variable(self):
        r = pf.check(web(image='${IMG:-jc21/x}:latest'), None, [], [])
        self.assertIn('docker.io/jc21/x', r['warnings'][0])


class UnsetVariableTest(Base):
    def test_a_variable_without_a_value_warns(self):
        r = pf.check(web(image='docker.io/x/y:${TAG}'), None, [], [])
        self.assertEqual(r['errors'], [])
        self.assertEqual(len(r['warnings']), 1)
        self.assertIn('TAG', r['warnings'][0])

    def test_defined_defaulted_and_escaped_are_fine(self):
        text = web(image='docker.io/x/y:${TAG}')
        self.assertEqual(pf.check(text, 'TAG=1\n', [], [])['warnings'], [])
        self.assertEqual(pf.check(text, 'export TAG="1"\n', [], [])['warnings'], [])
        self.assertEqual(pf.check(web(image='docker.io/x/y:${TAG:-1}'), None, [], [])['warnings'], [])
        self.assertEqual(pf.check(web(image='docker.io/x/y:1', extra='    command: echo $$HOME\n'), None, [], [])['warnings'], [])

    def test_a_comment_is_not_scanned(self):
        text = '# the tag is ${TAG}\n' + web(image='docker.io/x/y:1')
        self.assertEqual(pf.check(text, None, [], [])['warnings'], [])

    def test_a_variable_is_named_once(self):
        r = pf.check(web('"${P}:80"', image='docker.io/x/y:${P}'), None, [], [])
        self.assertEqual(len([w for w in r['warnings'] if '${P}' in w or ' P ' in w]), 1)

    def test_not_yaml_is_left_to_podman_compose(self):
        self.assertEqual(pf.check('services: [', None, [], []), {'errors': [], 'warnings': [], 'risks': []})


class DeployTest(Base):
    def stack(self, compose=NET, env='TZ=Europe/Budapest\n'):
        return make_stack(self.stacks, 'web', compose, env=env)

    def test_a_compose_file_that_is_not_yaml_still_gets_a_plan(self):
        p = st.plan(self.stack('services:\n  web: [unclosed\n'), 'compose.yaml', '.env')
        self.assertEqual(p['missing_secrets'], [])
        self.assertIn('not valid YAML', p['errors'][0])

    def test_yaml_that_breaks_the_loader_in_other_ways_is_an_error_too(self):
        for text in ('x: !!timestamp abc\n', 'x: !!bool maybe\n', 'x: ' + '[' * 100000):
            with self.subTest(text[:20]):
                f = self.stack(text)
                self.assertEqual(st.external_secrets(text), [])
                self.assertEqual(st.in_pod_args(f, 'compose.yaml'), ['--in-pod', 'false'])
                self.assertIn('not valid YAML', st.plan(f, 'compose.yaml', '.env')['errors'][0])
                shutil.rmtree(f)
        (f := self.stack()).joinpath('stack.json').write_bytes(b'[' * 200000)
        self.assertIsNone(st.stack_files(f))

    def test_plan_lists_the_problems(self):
        f = self.stack()
        p = st.plan(f, 'compose.yaml', '.env')
        self.assertIn('proxy-net', p['errors'][0])
        self.assertEqual(p['warnings'], [])

    def test_a_deploy_with_an_error_stops_before_compose(self):
        f = self.stack()
        with self.assertRaises(st.StackError) as ctx:
            lifecycle.deploy(f, 'compose.yaml', '.env', approve=lambda cs: True, log=lambda _: None)
        self.assertIn('proxy-net', str(ctx.exception))
        self.assertEqual(self.compose_calls(), [])

    def test_the_network_makes_it_deploy(self):
        f = self.stack()
        self.mock.networks.append({'name': 'proxy-net', 'driver': 'bridge', 'subnets': []})
        lifecycle.deploy(f, 'compose.yaml', '.env', pull=False, approve=lambda cs: True, log=lambda _: None)
        self.assertTrue(self.compose_calls())

    def test_a_warning_does_not_stop_and_is_logged(self):
        f = self.stack(web(image='jc21/x:latest'))
        lines = []
        lifecycle.deploy(f, 'compose.yaml', '.env', pull=False, approve=lambda cs: True, log=lines.append)
        self.assertTrue(self.compose_calls())
        self.assertTrue(any('docker.io/jc21/x' in line for line in lines))

    def test_the_stacks_own_containers_do_not_hold_its_ports(self):
        f = self.stack(web('"8080:80"'))
        self.mock.add_container('web', project='web', ports=[{'host_ip': '', 'host_port': 8080, 'container_port': 80,
                                                              'protocol': 'tcp'}])
        self.assertEqual(st.plan(f, 'compose.yaml', '.env')['errors'], [])
        self.mock.add_container('rival', project='rival', ports=[{'host_ip': '', 'host_port': 8080, 'container_port': 80,
                                                                  'protocol': 'tcp'}])
        self.assertIn('rival', st.plan(f, 'compose.yaml', '.env')['errors'][0])

    def test_dry_run_logs_the_problems_and_does_not_raise_for_warnings(self):
        f = self.stack(web(image='jc21/x:latest'))
        lines = []
        lifecycle.deploy(f, 'compose.yaml', '.env', dry_run=True, approve=lambda cs: True, log=lines.append)
        self.assertTrue(any('docker.io/jc21/x' in line for line in lines))
        self.assertEqual(self.compose_calls(), [])


class ApiTest(Base):
    def test_the_plan_answer_carries_errors_and_warnings(self):
        ui = fresh_server()
        make_stack(self.stacks, 'web', NET.replace('docker.io/library/nginx:latest', 'jc21/x:latest'))
        p = ui.plan('web')
        self.assertIn('proxy-net', p['errors'][0])
        self.assertIn('docker.io/jc21/x', p['warnings'][0])
        self.assertEqual(p['missingSecrets'], [])


def svc(extra: str) -> str:
    return 'services:\n  app:\n    image: docker.io/x/y:1\n' + extra


class RiskTest(Base):
    def risks(self, extra, env=None):
        return pf.check(svc(extra), env, [], [], stacks_dir='/srv/stacks')['risks']

    def test_settings_that_give_control_of_the_host(self):
        for extra in ('    privileged: true\n',
                      '    privileged: ${P:-true}\n',
                      '    pid: host\n',
                      '    cap_add: [CAP_SYS_ADMIN]\n',
                      '    cap_add: [all]\n',
                      '    security_opt: [seccomp=unconfined]\n',
                      '    security_opt: ["apparmor:unconfined"]\n',
                      '    devices: ["/dev/sda:/dev/sda"]\n',
                      '    volumes: ["/:/host:ro"]\n',
                      '    volumes: ["/run/podman/podman.sock:/run/podman/podman.sock"]\n',
                      '    volumes: ["/var/run/docker.sock:/var/run/docker.sock:ro"]\n',
                      '    volumes: ["/etc:/x"]\n',
                      '    volumes: ["/var:/x"]\n',
                      '    volumes: ["~/.ssh:/x"]\n',
                      '    volumes: ["../../..:/x"]\n',
                      '    volumes: ["/srv/stacks:/x"]\n',
                      '    volumes: ["/srv:/x"]\n',
                      '    volumes: ["${D:-/root}:/x"]\n',
                      '    volumes: [{type: bind, source: /boot, target: /x}]\n',
                      '    volumes: ["d:/x"]\nvolumes:\n  d:\n    driver_opts: {type: none, o: bind, device: /etc}\n',
                      '    extends: {file: other.yaml, service: a}\n'):
            with self.subTest(extra=extra):
                self.assertEqual(len(self.risks(extra)), 1, self.risks(extra))

    def test_ordinary_settings_are_not_reported(self):
        self.assertEqual(self.risks(
            '    network_mode: host\n    cap_add: [CHOWN, NET_ADMIN]\n    security_opt: [no-new-privileges:true]\n'
            '    devices: [/dev/dri:/dev/dri, /dev/ttyUSB0]\n    privileged: false\n'
            '    volumes: [/mnt/ssd/app:/data, ./conf:/conf, /etc/localtime:/etc/localtime:ro, named:/n, /tmp:/t,\n'
            '      /srv/stacks/web:/s, /x]\n'), [])

    def test_the_plan_says_which_risks_the_last_deploy_did_not_have(self):
        folder = make_stack(self.stacks, 'web', svc('    privileged: true\n'))
        self.assertEqual([r['new'] for r in st.plan(folder, 'compose.yaml', '.env')['risks']], [True])
        log = []
        lifecycle.deploy(folder, 'compose.yaml', '.env', approve=lambda c: True, pull=False, log=log.append)
        self.assertIn('privileged', '\n'.join(log))
        self.assertEqual([r['new'] for r in st.plan(folder, 'compose.yaml', '.env')['risks']], [False])
        (folder / 'compose.yaml').write_bytes(svc('    privileged: true\n    pid: host\n').encode())
        self.assertEqual([r['new'] for r in st.plan(folder, 'compose.yaml', '.env')['risks']], [False, True])


class NewRiskDeployTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.folder = make_stack(self.stacks, 'web', svc('    privileged: true\n'))

    def deploy(self, data, source):
        from stack_ui import activity
        activity.ACTOR.source = source
        self.addCleanup(setattr, activity.ACTOR, 'source', '')
        return self.ui.deploy_route(['web'], {'pull': False, **data}, {})

    def test_a_new_risk_is_deployed_only_when_accepted_on_the_page(self):
        for data, source in (({}, 'page'), ({}, 'script'), ({'acceptRisks': True}, 'script')):
            with self.subTest(data=data, source=source):
                r = self.deploy(data, source)
                self.assertFalse(r['ok'])
                self.assertIn('privileged', r['log'][-1])
                self.assertEqual(self.compose_calls(), [])
        self.assertTrue(self.deploy({'acceptRisks': True}, 'page')['ok'])
        self.assertTrue(self.deploy({}, 'script')['ok'])   # accepted: it is no longer new

    def test_a_risk_written_while_the_images_are_pulled_is_not_started(self):
        (self.folder / 'compose.yaml').write_bytes(svc('').encode())

        def meanwhile(*args, **kw):
            (self.folder / 'compose.yaml').write_bytes(svc('    privileged: true\n').encode())
        self.patch(lifecycle, 'pull_images', meanwhile)
        with self.assertRaisesRegex(st.StackError, 'privileged'):
            lifecycle.deploy(self.folder, 'compose.yaml', '.env', approve=lambda c: True, pull=True, refuse_new_risks=True)
        self.assertEqual([c for c in self.compose_calls() if 'up' in c], [])

