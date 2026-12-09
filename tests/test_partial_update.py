"""An update of some of a stack's services (one image of several): only their images are pulled and only their
containers recreated. Allowed only while the stack's files are the ones it was last deployed with: otherwise the
other services would keep running an older configuration that the deploy record says is applied."""
import unittest

from tests.support import Base, fresh_server, make_stack
from stack_ui import lifecycle

TWO = ('services:\n'
       '  app:\n    image: docker.io/library/nginx:1\n    container_name: web-app\n'
       '  db:\n    image: ${DB_IMAGE:-docker.io/library/postgres}:16\n    container_name: web-db\n'
       '  tool:\n    build: .\n    image: localhost/tool:1\n')    # built here: nothing to pull, not listed
SERVICE = 'io.podman.compose.service'


class PartialUpdateTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.folder = make_stack(self.stacks, 'web', TWO)
        for name, service, image in (('web-app', 'app', 'docker.io/library/nginx:1'),
                                     ('web-db', 'db', 'docker.io/library/postgres:16')):
            self.mock.add_container(name, project='web', image=image, labels={SERVICE: service})
        lifecycle.deploy(self.folder, 'compose.yaml', '.env', pull=False, approve=lambda c: True, log=lambda _: None)
        self.compose_log.unlink()

    def ups(self):
        return [c[c.index('up'):] for c in self.compose_calls() if 'up' in c]

    def test_the_plan_lists_the_services_that_pull_an_image(self):
        p = self.ui.plan('web')
        self.assertEqual(p['services'], [
            {'name': 'app', 'image': 'docker.io/library/nginx:1', 'containers': ['web-app']},
            {'name': 'db', 'image': 'docker.io/library/postgres:16', 'containers': ['web-db']}])
        self.assertTrue(p['partial'])

    def test_changed_files_allow_only_the_whole_stack(self):
        (self.folder / 'compose.yaml').write_bytes((TWO + '# changed\n').encode('utf-8'))
        self.assertFalse(self.ui.plan('web')['partial'])
        r = self.ui.run_deploy('web', pull=True, remove=[], services=['app'])
        self.assertFalse(r['ok'])
        self.assertIn('changed since the last deploy', r['log'][-1])
        self.assertEqual((self.mock.pulled, self.compose_calls()), ([], []))

    def test_without_a_deploy_record_only_the_whole_stack(self):
        self.patch(self.ui.stackops.st, 'deployed_diff', lambda *a: None)
        self.assertFalse(self.ui.plan('web')['partial'])

    def test_only_the_chosen_service_is_pulled_and_brought_up(self):
        r = self.ui.run_deploy('web', pull=True, remove=[], services=['app'])
        self.assertTrue(r['ok'], r)
        self.assertEqual(self.mock.pulled, ['docker.io/library/nginx:1'])
        self.assertEqual(self.ups()[-1], ['up', '-d', 'app'])

    def test_all_of_them_is_the_whole_stack(self):
        r = self.ui.run_deploy('web', pull=True, remove=[], services=['db', 'app'])
        self.assertTrue(r['ok'], r)
        self.assertEqual(self.ups()[-1], ['up', '-d'])

    def test_a_name_that_is_no_service_of_it_is_refused(self):
        for services in (['nope'], ['tool'], [], ['app', 7]):
            r = self.ui.run_deploy('web', pull=True, remove=[], services=services)
            self.assertFalse(r['ok'], services)
        self.assertEqual((self.mock.pulled, self.compose_calls()), ([], []))

    def test_the_route_takes_a_list_of_names(self):
        with self.assertRaises(ValueError):
            self.ui.deploy_route(['web'], {'services': 'app'}, {})


if __name__ == '__main__':
    unittest.main()
