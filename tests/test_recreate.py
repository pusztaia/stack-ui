"""A deploy with a pull recreates only the containers whose image the pull changed: the others keep running (no
outage for them). podman-compose itself recreates a service whose compose config changed, and never notices a new
image under the same tag."""
import unittest

from tests.test_rollback import REF, RollbackBase

SERVICE = 'io.podman.compose.service'
DB = 'docker.io/library/postgres:16'


class RecreateTest(RollbackBase):
    def setUp(self):
        super().setUp()
        self.container['Labels'][SERVICE] = 'web'
        self.mock.images.append({'Id': 'db1', 'RepoTags': [DB], 'RepoDigests': [], 'Size': 10, 'Created': 1})
        self.db = self.mock.add_container('db', project='web', image=DB, image_id='db1', labels={SERVICE: 'db'})

    def ups(self) -> list[list[str]]:
        return [c[c.index('up'):] for c in self.compose_calls() if 'up' in c]

    def new_image(self, ref=REF, iid='sha256:new1'):
        """What a pull of a newer image leaves: the tag names another image (Podman may prefix the id)."""
        for image in self.mock.images:
            if ref in (image['RepoTags'] or []):
                image['RepoTags'] = None
        self.mock.images.append({'Id': iid, 'RepoTags': [ref], 'RepoDigests': [], 'Size': 11, 'Created': 2})

    def test_only_the_service_with_a_new_image_is_recreated(self):
        self.new_image()
        self.deploy(pull=True)
        self.assertEqual(self.ups(), [['up', '-d', '--no-deps', '--force-recreate', 'web'], ['up', '-d']])

    def test_a_pull_that_brought_nothing_new_recreates_nothing(self):
        self.deploy(pull=True)
        self.assertEqual(self.ups(), [['up', '-d']])

    def test_the_same_id_with_and_without_its_prefix_is_the_same_image(self):
        self.db['ImageID'] = 'sha256:db1'
        self.deploy(pull=True)
        self.assertEqual(self.ups(), [['up', '-d']])

    def test_named_services_only(self):
        self.new_image()
        self.new_image(DB, 'db2')
        self.deploy(pull=True, services=['db'])
        self.assertEqual(self.ups(), [['up', '-d', '--no-deps', '--force-recreate', 'db'], ['up', '-d', 'db']])

    def test_a_container_without_a_service_label_recreates_everything_as_before(self):
        del self.container['Labels'][SERVICE]
        self.deploy(pull=True)
        self.assertEqual(self.ups(), [['up', '-d', '--force-recreate']])

    def test_a_changed_secret_still_recreates_everything(self):
        self.deploy(recreate=True)
        self.assertEqual(self.ups(), [['up', '-d', '--force-recreate']])


if __name__ == '__main__':
    unittest.main()
