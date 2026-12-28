"""Two things a stack's files must survive: a link planted at the temp name of a save (a container that mounts the stack's
folder can plant one: the page writes as root), and a file that is not UTF-8 text (an old editor, a container)."""
import json
import os
import stat
import unittest
from datetime import datetime

from tests.support import Base, compose_yaml, make_stack, fresh_server
from tests.test_stack_paths import link
from stack_ui import stacks as st


class TempNameLinkTest(Base):
    """The page writes a file into <name>.tmp and renames it over the real one; a link at that name must not be followed."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.outside = self.tmp / 'outside'
        self.outside.mkdir()
        self.victim = self.outside / 'victim.txt'
        self.victim.write_text('ORIGINAL\n', encoding='utf-8')
        self.folder = make_stack(self.stacks, 'web', compose_yaml('web'))

    def test_a_save_does_not_write_through_a_link_at_the_temp_name(self):
        for name in ('.compose.yaml.tmp', '.env.tmp'):
            link(self.victim, self.folder / name)
        r = self.ui.save_files('web', {'composeText': compose_yaml('web') + '# changed\n', 'envText': 'TZ=UTC\n'})
        self.assertEqual(sorted(r['saved']), ['.env', 'compose.yaml'])
        self.assertEqual(self.victim.read_text(encoding='utf-8'), 'ORIGINAL\n', 'what the link pointed at was overwritten')
        compose = self.folder / 'compose.yaml'
        self.assertFalse(compose.is_symlink())
        self.assertIn('# changed', compose.read_text(encoding='utf-8'))
        self.assertEqual((self.folder / '.env').read_text(encoding='utf-8'), 'TZ=UTC\n')
        self.assertEqual([f.name for f, _, _ in st.discover()], ['web'], 'the stack must still be one')

    def test_the_manifest_is_not_written_through_a_dangling_link(self):
        target = self.outside / 'created-by-the-page.json'
        link(target, self.folder / 'stack.json')
        self.ui.save_files('web', {'composeText': compose_yaml('web'), 'envText': 'TZ=Europe/Budapest\n',
                                   'files': {'extra.json': '{}\n'}})
        self.assertFalse(target.exists(), 'the page created a file where the link pointed')
        manifest = self.folder / 'stack.json'
        self.assertFalse(manifest.is_symlink())
        self.assertEqual(json.loads(manifest.read_text(encoding='utf-8'))['compose'], 'compose.yaml')

    def test_the_history_copy_does_not_follow_a_link(self):
        """A container can swap a file for a link between the page's check and its copy: backup() reads without following it
        (what the link points at would land in .history/, which the container can read)."""
        secret = self.outside / 'settings.json'
        secret.write_text('{"api_token_sha256": "SECRET"}\n', encoding='utf-8')
        link(secret, self.folder / 'app.json')
        with self.assertRaises(ValueError):
            self.ui.stackfiles.backup(self.folder / 'app.json')
        history = self.folder / '.history'
        self.assertEqual(list(history.iterdir()) if history.is_dir() else [], [], 'something was copied')

    def test_no_temp_file_is_left_behind(self):
        self.ui.save_files('web', {'composeText': compose_yaml('web') + '# a\n', 'envText': 'TZ=UTC\n'})
        self.assertEqual([p.name for p in self.folder.iterdir() if p.name.endswith('.tmp')], [])

    def test_a_saved_file_keeps_its_mode_rules(self):
        self.ui.save_files('web', {'composeText': compose_yaml('web'), 'envText': 'TZ=UTC\n',
                                   'files': {'run.sh': '#!/bin/sh\necho hi\n'}})
        if os.name != 'nt':
            self.assertTrue(os.access(self.folder / 'run.sh', os.X_OK), 'a .sh file is executable')


class HistoryLinkTest(Base):
    """A container that mounts its stack's folder can plant links in .history/ (or make .history itself one): a planted
    "version" that points at the page's password hash would be written into the folder by Restore, where the
    container reads it. The page reads what is in that folder without following a link."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.folder = make_stack(self.stacks, 'web', compose_yaml('web'))
        (self.folder / 'notes.md').write_bytes(b'notes\n')
        self.outside = self.tmp / 'outside'
        self.outside.mkdir()
        self.secret = self.outside / 'stack-ui-password'
        self.secret.write_bytes(b'pbkdf2_sha256$600000$SECRET\n')

    def test_a_planted_version_is_not_listed_shown_or_restored(self):
        (self.folder / '.history').mkdir()
        version = 'notes.md.20991231T000000Z'
        link(self.secret, self.folder / '.history' / version)
        self.assertEqual(self.ui.stackfiles.history('web'), [])
        for call in (lambda: self.ui.stackfiles.history_version('web', version),
                     lambda: self.ui.stackfiles.restore('web', {'version': version})):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual((self.folder / 'notes.md').read_bytes(), b'notes\n')

    def test_a_history_folder_that_is_a_link_gets_nothing(self):
        link(self.outside, self.folder / '.history')
        with self.assertRaises(ValueError):
            self.ui.save_files('web', {'composeText': compose_yaml('web'), 'envText': 'TZ=UTC\n',
                                       'files': {'notes.md': 'changed\n'}})
        self.assertEqual(sorted(p.name for p in self.outside.iterdir()), ['stack-ui-password'], 'a copy went outside')
        self.assertEqual(self.ui.stackfiles.history('web'), [])

    def test_the_editor_and_the_preview_do_not_show_what_a_link_points_at(self):
        # discover() leaves out a stack whose env file is a link: the container swaps it in after that look
        found = self.ui.core.find_module('web')
        self.patch(self.ui.stackfiles, 'find_module', lambda name: found)
        (self.folder / '.env').unlink()
        link(self.secret, self.folder / '.env')
        with self.assertRaises(ValueError):
            self.ui.stackfiles.files('web')
        preview = self.ui.stackfiles.preview_files('web', {'composeText': compose_yaml('web'), 'envText': 'TZ=UTC\n'})
        self.assertNotIn('SECRET', json.dumps(preview))


class HistoryWriteTest(Base):
    """The name of a history copy can be guessed (file name and second), and the page writes it as root."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.folder = make_stack(self.stacks, 'web', compose_yaml('web'))
        self.outside = self.tmp / 'outside'
        self.outside.mkdir()

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                self.on_now()
                return datetime(2030, 1, 1, 12, 0, 0, tzinfo=tz)
        self.on_now = lambda: None
        self.patch(self.ui.stackfiles, 'datetime', Clock)

    def test_a_dangling_link_at_the_guessed_name_is_not_written_through(self):
        (self.folder / '.history').mkdir()
        target = self.outside / 'planted'
        link(target, self.folder / '.history' / 'compose.yaml.20300101T120000Z')
        self.ui.stackfiles.backup(self.folder / 'compose.yaml')
        self.assertFalse(target.exists(), 'the copy was written where the link points')
        self.assertTrue((self.folder / '.history' / 'compose.yaml.20300101T120000Z-2').is_file())

    @unittest.skipUnless(os.open in os.supports_dir_fd, 'POSIX only')
    def test_a_history_folder_swapped_for_a_link_gets_nothing(self):
        history = self.folder / '.history'
        history.mkdir()

        def swap():
            history.rename(self.folder / 'moved')
            link(self.outside, history)
        self.on_now = swap
        self.ui.stackfiles.backup(self.folder / 'compose.yaml')
        self.assertEqual(list(self.outside.iterdir()), [], 'the copy went outside')


class NotUtf8Test(Base):
    """One stack whose compose file is Windows-1250 text must not take the others down with it."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        make_stack(self.stacks, 'web', compose_yaml('web'))
        old = make_stack(self.stacks, 'old', compose_yaml('old'))
        # a Hungarian comment as an old Windows editor saves it: 0xF5 and 0xFB are no UTF-8 (a lone start byte)
        (old / 'compose.yaml').write_bytes(compose_yaml('old').encode('utf-8') + '# őűáé\n'.encode('cp1250'))
        self.mock.add_container('web', project='web')

    def test_the_stacks_are_all_listed(self):
        self.assertEqual([s['name'] for s in self.ui.overview()['stacks']], ['old', 'web'])

    def test_the_container_and_image_lists_work(self):
        self.assertIn('containers', self.ui.container_table())
        self.assertIsInstance(self.ui.images(), dict)

    def test_the_update_check_lists_the_others(self):
        self.mock.images.append({'Id': 'img1', 'RepoTags': ['docker.io/library/nginx:latest'], 'RepoDigests': [],
                                 'Size': 1, 'Created': 1})
        self.assertIn('web', self.ui.registry.stack_images())

    def test_the_page_can_open_and_fix_the_file(self):
        shown = self.ui.files('old')
        self.assertIn('�', shown['composeText'], 'the bad bytes show as the replacement character')
        self.ui.preview_files('old', {'composeText': shown['composeText'], 'envText': shown['envText']})
        # saving exactly what the page showed must still write: the file's bytes differ from that text
        r = self.ui.save_files('old', {'composeText': shown['composeText'], 'envText': shown['envText']})
        self.assertEqual(r['saved'], ['compose.yaml'])
        (self.stacks / 'old' / 'compose.yaml').read_bytes().decode('utf-8')    # valid UTF-8 now
        fixed = compose_yaml('old') + '# fixed\n'
        r = self.ui.save_files('old', {'composeText': fixed, 'envText': shown['envText']})
        self.assertEqual(r['saved'], ['compose.yaml'])
        self.assertEqual((self.stacks / 'old' / 'compose.yaml').read_text(encoding='utf-8'), fixed)


if __name__ == '__main__':
    unittest.main()


class BigAndLinkedFileTest(Base):
    """A container that mounts its folder can leave a huge (sparse) file or a link where the page reads."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.folder = make_stack(self.stacks, 'web', compose_yaml('web'))

    def too_big(self, name):
        (self.folder / name).write_bytes(b'#' * (st.MAX_FILE + 1))

    def test_a_huge_manifest_is_not_read(self):
        (self.folder / 'stack.json').write_bytes(b'{"compose": "compose.yaml"}' + b' ' * st.MAX_FILE)   # valid JSON
        self.assertIsNone(st.stack_files(self.folder))

    def test_a_linked_manifest_is_not_followed(self):
        (self.tmp / 'm.json').write_bytes(b'{"compose": "compose.yaml"}')
        link(self.tmp / 'm.json', self.folder / 'stack.json')
        self.assertIsNone(st.stack_files(self.folder))

    def test_a_huge_compose_file_stops_its_own_plan_only(self):
        make_stack(self.stacks, 'good', compose_yaml('good'))
        self.too_big('compose.yaml')
        with self.assertRaisesRegex(ValueError, 'larger than'):
            st.plan(self.folder, 'compose.yaml', '.env')
        self.ui.secret_list()
        self.assertEqual(st.in_pod_args(self.folder, 'compose.yaml'), ['--in-pod', 'false'])

    def test_the_diffs_do_not_read_a_huge_file(self):
        st.save_deployed(self.folder, 'compose.yaml', None)
        self.too_big('compose.yaml')
        diff = st.deployed_diff(self.folder, 'compose.yaml', None, 'folder')
        self.assertNotIn('+####', diff['compose'])

    def test_the_mode_of_a_script_is_never_set_by_path(self):
        self.patch(os, 'chmod', lambda *a, **k: self.fail('chmod by path follows a link'))
        self.ui.write_file(self.folder / 'run.sh', 'echo hi\n')
        if os.name != 'nt':
            self.assertEqual(stat.S_IMODE((self.folder / 'run.sh').stat().st_mode), 0o755)

    def test_a_huge_env_file_is_named_not_its_variables(self):
        (self.folder / 'compose.yaml').write_bytes(compose_yaml('web').encode() + b'    environment: [ "A=${A}" ]\n')
        self.too_big('.env')
        warnings = ' '.join(st.plan(self.folder, 'compose.yaml', '.env')['warnings'])
        self.assertIn('.env is not read', warnings)
        self.assertNotIn('has no value', warnings)

    def test_a_folder_whose_manifest_is_not_used_is_named(self):
        (self.folder / 'stack.json').write_bytes(b'{')
        make_stack(self.stacks, 'good', compose_yaml('good'))
        view = self.ui.overview()
        self.assertEqual(([s['name'] for s in view['stacks']], view['ignored']), (['good'], ['web']))
