import json
import os

from tests.support import Base, fresh_server

GOOD = {'hidden': ['omniroute-next:20229', 'heimdall:8443'],
        'added': [{'name': 'Home Assistant', 'url': 'http://homeassistant.local:8123/',
                   'icon': 'http://homeassistant.local:8123/static/icons/favicon.ico'}],
        'icons': {'jellyfin:8096': 'http://192.0.2.10:8096/web/favicon.ico'}}
EMPTY = {'hidden': [], 'added': [], 'icons': {}}


class LinksTest(Base):
    """The Links view's own state: the automatic links hidden and the links added by hand, in STACK_UI_DATA."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.file = self.ui.st.DATA / 'links.json'

    def test_nothing_saved_is_an_empty_state(self):
        self.assertEqual(self.ui.links.view(), EMPTY)

    def test_a_saved_state_is_kept_in_the_data_folder(self):
        self.assertEqual(self.ui.links.save(GOOD), GOOD)
        self.assertEqual(json.loads(self.file.read_text(encoding='utf-8')), GOOD)
        self.assertEqual(self.ui.links.view(), GOOD)
        if os.name == 'posix':
            self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

    def test_a_hidden_link_is_one_container_and_port_each(self):
        r = self.ui.links.save({'hidden': ['a:1', 'a:1', 'b:2'], 'added': []})
        self.assertEqual(r['hidden'], ['a:1', 'b:2'])
        for bad in (['a'], ['a:port'], [':80'], ['a:123456'], [7], 'a:1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.ui.links.save({'hidden': bad, 'added': []})

    def test_an_added_link_needs_a_name_and_a_web_address(self):
        for bad in ({'name': '', 'url': 'http://x/'}, {'name': 'x', 'url': 'javascript:alert(1)'},
                    {'name': 'x', 'url': 'ftp://x/'}, {'name': 'x', 'url': 'http://'}, {'name': 'x', 'url': 'http://a b/'},
                    {'name': 'x' * 81, 'url': 'http://x/'}, {'name': 'x', 'url': 'http://x/' + 'a' * 2000},
                    {'name': 'x'}, 'http://x/'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.ui.links.save({'hidden': [], 'added': [bad]})
        ok = self.ui.links.save({'hidden': [], 'added': [{'name': ' Router ', 'url': 'HTTPS://192.0.2.1/'}]})
        self.assertEqual(ok['added'], [{'name': 'Router', 'url': 'HTTPS://192.0.2.1/'}])

    def test_a_tampered_file_keeps_only_what_is_valid(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps({'hidden': ['ok:80', 'bad'], 'added': [
            {'name': 'x', 'url': 'javascript:alert(1)'}, {'name': 'y', 'url': 'http://y/'}]}), encoding='utf-8')
        self.assertEqual(self.ui.links.view(), {'hidden': ['ok:80'], 'added': [{'name': 'y', 'url': 'http://y/'}], 'icons': {}})
        self.file.write_text(json.dumps({'icons': {'ok:80': 'http://x/i.png', 'bad': 'http://x/', 'b:1': 'javascript:x'}}),
                             encoding='utf-8')
        self.assertEqual(self.ui.links.view()['icons'], {'ok:80': 'http://x/i.png'})
        self.file.write_text('not json', encoding='utf-8')
        self.assertEqual(self.ui.links.view(), EMPTY)

    def test_an_icon_is_a_web_address_too(self):
        ok = self.ui.links.save({'added': [{'name': 'x', 'url': 'http://x/', 'icon': ' '}], 'icons': {'a:1': 'https://a/i.svg'}})
        self.assertEqual(ok['added'], [{'name': 'x', 'url': 'http://x/'}])       # an empty icon is no icon
        self.assertEqual(ok['icons'], {'a:1': 'https://a/i.svg'})
        for bad in ({'added': [{'name': 'x', 'url': 'http://x/', 'icon': 'javascript:alert(1)'}]},
                    {'icons': {'a:1': 'data:image/png;base64,AA'}}, {'icons': {'a': 'http://a/'}},
                    {'icons': ['a:1']}, {'icons': {f'a:{i}': 'http://a/' for i in range(1, 202)}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.ui.links.save(bad)

    def test_the_routes_are_the_pages_only(self):
        for method in ('GET', 'POST'):
            route = self.ui.find_route(method, ['api', 'links'])[0]
            self.assertTrue(route and route.page_only, method)
