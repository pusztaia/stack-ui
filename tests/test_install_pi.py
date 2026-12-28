import builtins
import contextlib
import importlib.util
import io
import os
import shutil
import stat
import subprocess
import unittest

import yaml

from tests.support import ROOT, Base
from stack_ui import server as srv

spec = importlib.util.spec_from_file_location('install_pi', ROOT / 'tools' / 'install-pi.py')
ip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ip)

# the host's side, run with a real bash and stand-ins for sudo, podman, podman-compose, systemctl ...
FAKES = {
    'sudo': '#!/bin/bash\nif [ "$1" = -E ]; then shift; fi\nexec "$@"\n',
    'podman': '#!/bin/bash\necho "podman $*" >> "$FAKE_LOG"\n'
              'case "$1 $2" in\n'
              '  "container exists") [ -n "${FAKE_EXISTS:-}" ] && exit 0 || exit 1;;\n'
              '  "secret inspect") [ -n "${FAKE_SECRET:-}" ] && exit 0 || exit 1;;\n'
              '  "secret create") cat > "$FAKE_DIR/secret-value"; exit 0;;\n'
              'esac\n[ "$1" = ps ] && echo "${FAKE_PS:-}"\nexit 0\n',
    'podman-compose': '#!/bin/bash\necho "compose $*" >> "$FAKE_LOG"\ncase "$*" in *" up -d"*) exit "${FAKE_UP_EXIT:-0}" ;; esac\n',
    'systemctl': '#!/bin/bash\necho "systemctl $*" >> "$FAKE_LOG"\n',
    'loginctl': '#!/bin/bash\nexit 0\n',
    'curl': '#!/bin/bash\necho 200\n',
}


class InstallPiTest(Base):
    def args(self, *extra):
        return ip.parse(['ubuntu@192.0.2.10', *extra])

    def test_hash_is_what_stack_ui_checks(self):
        h = ip.hash_password('a-long-password')
        self.assertTrue(srv.check_password('a-long-password', h))
        self.assertFalse(srv.check_password('another-password', h))
        self.assertEqual(h.split('$')[1], str(srv.HASH_ITERATIONS))

    def test_the_image_starts_the_page_under_an_init_process(self):
        """As PID 1 the page would never reap what a cancelled podman-compose leaves behind: tini does."""
        text = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
        self.assertRegex(text, r'apt-get install -y --no-install-recommends[^\n&]*\btini\b')
        self.assertIn('ENTRYPOINT ["tini", "--", "python3", "-m", "stack_ui", "--no-browser"]', text)

    def test_compose_is_valid_yaml_and_matches_the_example(self):
        text = ip.render_compose('ghcr.io/pusztaia/stack-ui:1', '192.0.2.10', 8770, '127.0.0.1,localhost', '', True)
        mine = yaml.safe_load(text.replace('@SOCK@', '/s').replace('@STACKS_DIR@', '/x'))['services']['stack-ui']
        example = yaml.safe_load((ROOT / 'compose.example.yaml').read_text(encoding='utf-8'))['services']['stack-ui']
        for key in ('cap_drop', 'cap_add', 'read_only', 'tmpfs', 'security_opt', 'mem_limit', 'cpus', 'pids_limit',
                    'secrets', 'restart', 'container_name'):
            self.assertEqual(mine[key], example[key], key)
        self.assertEqual(mine['ports'], ['192.0.2.10:8770:8770/tcp'])
        plain = ip.render_compose('i:1', '127.0.0.1', 8770, 'localhost', '', False)
        self.assertNotIn('cap_drop', yaml.safe_load(plain.replace('@SOCK@', '/s').replace('@STACKS_DIR@', '/x'))['services']['stack-ui'])
        # an unquoted heredoc runs backticks and expands $: the text may hold only the two values the host fills in
        self.assertNotIn('`', text)
        self.assertNotIn('$', text.replace('@SOCK@', '').replace('@STACKS_DIR@', ''))

    def test_arguments(self):
        a = self.args()
        self.assertEqual((a.bind, a.image, a.mode, a.hosts), ('192.0.2.10', 'ghcr.io/pusztaia/stack-ui:1', 'auto',
                                                              '127.0.0.1,localhost,192.0.2.10'))
        self.assertEqual(self.args('--loopback').hosts, '127.0.0.1,localhost')
        self.assertEqual(self.args('--build').image, 'localhost/stack-ui:dev')
        self.assertEqual(self.args('--rootful').mode, 'rootful')
        self.assertEqual(self.args('--trusted-proxies', '127.0.0.1,172.18.0.0/16').trusted_proxies, '127.0.0.1,172.18.0.0/16')
        for bad in (['--image', 'x; rm -rf /'], ['--allowed-hosts', 'a b'], ['--trusted-proxies', '$(id)'],
                    ['--stacks-dir', 'relative/dir'], ['--stacks-dir', '/a b'], ['--port', '0'], ['--bind', 'a;b']):
            with self.assertRaises(ip.InstallError, msg=bad):
                self.args(*bad)
        self.assertEqual(self.args('--username', 'admin').username, 'admin')
        self.assertEqual(self.args().username, '')
        for bad in (['--username', 'a b'], ['--username', '$(id)'], ['--username', 'x' * 65]):
            with self.assertRaises(ip.InstallError, msg=bad):
                self.args(*bad)
        for target in ('nohost', 'a b@c', 'u@h;x', '@h'):
            with self.assertRaises(ip.InstallError, msg=target):
                ip.parse([target])

    def answers(self, *lines):
        it = iter(lines)
        self.patch(builtins, 'input', lambda _prompt='': next(it))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            return ip.interactive_argv(), out.getvalue()

    def test_interactive_defaults_make_a_plain_install(self):
        # user, host, install, auto mode, LAN address, port, no build, no advanced settings, no dry run
        argv, out = self.answers('', '192.0.2.10', '', '', '', '', '', '', '', '', '')
        self.assertEqual(argv, ['ubuntu@192.0.2.10'])
        self.assertEqual(ip.parse(argv).bind, '192.0.2.10')
        self.assertIn('Same as: python tools', out)

    def test_interactive_asks_every_option(self):
        argv, _ = self.answers('pi', 'raspberrypi.local', '2', '3', '2', '8771', 'admin', 'y', 'y',
                               'localhost/stack-ui:dev', '$HOME/s', '', 'stackui.lan', '172.18.0.0/16', 'n', 'y')
        self.assertEqual(argv, ['pi@raspberrypi.local', '--update', '--rootless', '--loopback', '--port=8771', '--username=admin', '--build',
                                '--image=localhost/stack-ui:dev', '--stacks-dir=$HOME/s', '--allowed-hosts=stackui.lan',
                                '--trusted-proxies=172.18.0.0/16', '--no-hardening', '--dry-run'])
        a = ip.parse(argv)
        self.assertEqual((a.mode, a.bind, a.port, a.update, a.build), ('rootless', '127.0.0.1', 8771, True, True))

    def test_interactive_asks_again_after_a_mistake_and_a_bad_number(self):
        # a bad host first (the whole round is repeated), a letter where a number is wanted, a port out of range
        argv, out = self.answers('ubuntu', 'bad host', '99', '', '', '', '70000', '', '', '', '', '',
                                 'ubuntu', 'good-host', '', '', '', '', '', '', '', '')
        self.assertEqual(argv, ['ubuntu@good-host'])
        self.assertIn('ERROR', out)
        self.assertIn('Type a number', out)
        self.assertIn('The port must be 1-65535', out)

    def test_no_arguments_and_no_terminal_is_an_error(self):
        self.patch(ip.sys.stdin, 'isatty', lambda: False)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(ip.main([]), 2)
        self.assertIn('no terminal', err.getvalue())

    def test_interrupt_in_the_wizard_does_nothing(self):
        self.patch(ip.sys.stdin, 'isatty', lambda: True)
        self.patch(ip, 'interactive_argv', lambda: (_ for _ in ()).throw(KeyboardInterrupt()))
        self.patch(ip.subprocess, 'run', lambda *a, **k: self.fail('ssh must not run'))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ip.main([]), 1)

    def test_dry_run_connects_to_nothing_and_leaves_the_hash_out(self):
        self.patch(ip.subprocess, 'run', lambda *a, **k: self.fail('ssh must not run'))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ip.main(['ubuntu@192.0.2.10', '--dry-run']), 0)
        self.assertIn('podman-compose', out.getvalue())
        self.assertNotIn('pbkdf2', out.getvalue())

    def test_hash_goes_through_stdin_only(self):
        calls = []

        def fake_run(cmd, input=None, check=False, stdout=None):
            calls.append((cmd, input))
            return subprocess.CompletedProcess(cmd, 0, b'/tmp/stack-ui-install.Ab12Cd\n' if input else None)
        self.patch(ip.subprocess, 'run', fake_run)
        self.patch(ip.shutil, 'which', lambda _: 'ssh')
        self.patch(ip, 'ask_password', lambda: 'a-long-password')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ip.main(['ubuntu@192.0.2.10', '--yes']), 0)
        (upload, data), (run, none) = calls
        self.assertIsNone(none)
        self.assertIn(b'pbkdf2_sha256$600000$', data)
        self.assertNotIn(b'a-long-password', data)
        self.assertNotIn(b'\r', data)
        for cmd in (upload, run):
            self.assertNotIn('pbkdf2', ' '.join(cmd))
        self.assertIn('-t', run)
        self.assertNotIn('-t', upload)

    def ssh_calls(self, answer: bytes):
        calls = []

        def fake_run(cmd, input=None, check=False, stdout=None):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, answer if input else None)
        self.patch(ip.subprocess, 'run', fake_run)
        self.patch(ip.shutil, 'which', lambda _: 'ssh')
        self.patch(ip, 'ask_password', lambda: 'a-long-password')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = ip.main(['ubuntu@192.0.2.10', '--yes'])
        return rc, calls

    def test_the_script_goes_into_a_new_private_file_and_that_file_runs(self):
        rc, (upload, run) = self.ssh_calls(b'/tmp/stack-ui-install.Ab12Cd\n')
        self.assertEqual(rc, 0)
        self.assertIn('umask 077', upload[-1])
        self.assertIn('mktemp', upload[-1])
        self.assertIn('bash /tmp/stack-ui-install.Ab12Cd;', run[-1])
        self.assertIn('rm -f /tmp/stack-ui-install.Ab12Cd;', run[-1])

    def test_what_the_login_shell_prints_before_the_file_name_is_passed_over(self):
        rc, (upload, run) = self.ssh_calls(b'Welcome to the Pi\n/tmp/stack-ui-install.Ab12Cd\n')
        self.assertEqual(rc, 0)
        self.assertIn('bash /tmp/stack-ui-install.Ab12Cd;', run[-1])

    def test_an_odd_file_name_from_the_host_runs_nothing(self):
        rc, calls = self.ssh_calls(b'/tmp/x; rm -rf ~\n')
        self.assertEqual(rc, 1)
        self.assertEqual(len(calls), 1)

@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'the host script needs bash (run on Linux)')
class RemoteScriptTest(Base):
    """Runs the generated script with a real bash and stand-ins for the host's commands."""

    def setUp(self):
        super().setUp()
        self.home = self.tmp / 'home'
        self.bin = self.tmp / 'bin'
        self.fake = self.tmp / 'fake'
        for d in (self.home, self.bin, self.fake):
            d.mkdir()
        for name, body in FAKES.items():
            f = self.bin / name
            f.write_text(body, encoding='utf-8')
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
        self.log = self.fake / 'log'
        self.log.write_text('')

    def run_script(self, *argv, pwhash='pbkdf2_sha256$1$c2FsdA==$ZGlnZXN0', **env):
        args = ip.parse(['ubuntu@192.0.2.10', *argv])
        compose = ip.render_compose(args.image, args.bind, args.port, args.hosts, args.trusted_proxies, True)
        text = ip.build_remote_script(args, pwhash, compose)
        guard = '[ -S "$SOCK" ] ||'
        self.assertEqual(text.count(guard), 1)
        text = text.replace(guard, 'true ||')       # a stand-in cannot make /run/podman/podman.sock
        script = self.tmp / 'install.sh'
        with open(script, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
        environment = {**os.environ, 'PATH': f'{self.bin}:{os.environ["PATH"]}', 'HOME': str(self.home),
                       'FAKE_LOG': str(self.log), 'FAKE_DIR': str(self.fake), **env}
        return subprocess.run(['bash', str(script)], env=environment, capture_output=True, text=True, timeout=60)

    def test_install_writes_the_compose_file_and_starts_it(self):
        r = self.run_script('--rootful', '--stacks-dir', '$HOME/mystacks', '--trusted-proxies', '172.18.0.0/16')
        text = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, text)
        compose = (self.home / 'stack-ui' / 'compose.yaml').read_text(encoding='utf-8')
        self.assertIn('/run/podman/podman.sock:/run/podman/podman.sock', compose)
        self.assertIn(f'{self.home}/mystacks:{self.home}/mystacks', compose)
        self.assertIn('STACK_UI_TRUSTED_PROXIES: 172.18.0.0/16', compose)
        self.assertEqual((self.fake / 'secret-value').read_text(), 'pbkdf2_sha256$1$c2FsdA==$ZGlnZXN0\n')
        self.assertTrue((self.home / 'mystacks').is_dir())
        log = self.log.read_text()
        self.assertIn('compose -f compose.yaml pull', log)
        self.assertIn('compose -f compose.yaml up -d', log)
        self.assertIn('systemctl enable --now podman.socket', log)

    def test_the_user_name_goes_into_the_compose_file_and_an_update_keeps_it(self):
        r = self.run_script('--rootless', '--username', 'admin')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        compose = self.home / 'stack-ui' / 'compose.yaml'
        self.assertIn('STACK_UI_USERNAME: "admin"', compose.read_text(encoding='utf-8'))
        r = self.run_script('--rootless', '--update')   # not given again: the one in the compose file stays
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('STACK_UI_USERNAME: "admin"', compose.read_text(encoding='utf-8'))

    def test_an_update_recreates_the_container(self):
        for args in (('--rootless',), ('--rootless', '--update')):
            r = self.run_script(*args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('compose -f compose.yaml up -d --force-recreate', self.log.read_text())   # it does not see a new image

    def test_a_failed_up_says_where_to_look(self):
        r = self.run_script('--rootless', FAKE_UP_EXIT='125')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Look at: podman logs stack-ui', r.stdout)

    def test_without_a_user_name_the_value_is_empty(self):
        r = self.run_script('--rootless')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        text = (self.home / 'stack-ui' / 'compose.yaml').read_text(encoding='utf-8')
        self.assertIn('STACK_UI_USERNAME: ""', text)
        self.assertEqual(yaml.safe_load(text)['services']['stack-ui']['environment']['STACK_UI_USERNAME'], '')

    def test_a_local_image_is_not_pulled(self):
        r = self.run_script('--rootless', '--image', 'localhost/stack-ui:mine')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn('compose -f compose.yaml pull', self.log.read_text())
        self.assertIn('compose -f compose.yaml up -d', self.log.read_text())

    def test_an_existing_stack_ui_container_is_left_alone(self):
        r = self.run_script('--rootless', FAKE_EXISTS='1')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('nothing was changed', r.stdout)
        self.assertFalse((self.home / 'stack-ui').exists())
        self.assertNotIn('secret create', self.log.read_text())

    def test_no_password_and_no_secret_stops(self):
        r = self.run_script('--rootless', pwhash='')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.fake / 'secret-value').exists())
