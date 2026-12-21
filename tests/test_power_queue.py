import os
import threading
import time

from tests.support import Base, compose_yaml, make_stack, fresh_server


class PowerQueueTest(Base):
    """Start, stop and restart of several stacks: one after the other, on the server, each one cancellable."""

    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.q = self.ui.power_queue
        self.patch(self.q, 'RETRY', 0.05)
        for name in ('a', 'b', 'c'):
            make_stack(self.stacks, name, compose_yaml(name))
            self.mock.add_container(name, project=name)
        self.addCleanup(os.environ.pop, 'FAKE_COMPOSE_HANG', None)
        self.addCleanup(self.settle)

    def settle(self, seconds: float = 20) -> dict:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            view = self.q.view()
            if not any(i['state'] in ('waiting', 'running') for i in view['items']):
                return view
            time.sleep(0.05)
        self.fail(f'the queue did not finish: {self.q.view()}')

    def until(self, check, seconds: float = 10) -> None:
        deadline = time.monotonic() + seconds
        while not check():
            if time.monotonic() > deadline:
                self.fail(f'not reached: {self.q.view()}')
            time.sleep(0.02)

    def started(self) -> bool:
        """The hanging podman-compose has printed its first line (its call is recorded by then)."""
        op = self.ui.core.CURRENT
        return bool(op is not None and (op.progress or {}).get('detail'))

    def states(self) -> list[tuple]:
        return [(i['stack'], i['action'], i['state']) for i in self.q.view()['items']]

    def test_the_stacks_run_one_after_the_other_in_order(self):
        self.q.add({'action': 'restart', 'stacks': ['a', 'b', 'c']})
        self.settle()
        self.assertEqual(self.states(), [('a', 'restart', 'done'), ('b', 'restart', 'done'), ('c', 'restart', 'done')])
        restarted = [call[-1] for call in self.compose_calls() if 'restart' in call]
        self.assertEqual(len(restarted), 3)

    def test_a_bad_request_is_refused_before_anything_is_queued(self):
        for data in ({'action': 'delete', 'stacks': ['a']}, {'action': 'stop', 'stacks': []},
                     {'action': 'stop', 'stacks': 'a'}, {'action': 'stop', 'stacks': ['a', 'nosuch']}):
            with self.assertRaises((ValueError, LookupError), msg=data):
                self.q.add(data)
        self.assertEqual(self.q.view()['items'], [])

    def test_the_same_waiting_item_is_not_queued_twice(self):
        os.environ['FAKE_COMPOSE_HANG'] = 'stop:30'
        self.q.add({'action': 'stop', 'stacks': ['a', 'b']})
        self.q.add({'action': 'stop', 'stacks': ['b', 'c']})
        self.assertEqual([(i['stack'], i['action']) for i in self.q.view()['items']], [('a', 'stop'), ('b', 'stop'), ('c', 'stop')])
        self.q.cancel({'all': True})

    def test_a_waiting_item_is_taken_out_and_the_running_one_is_cancelled_then_the_next_runs(self):
        os.environ['FAKE_COMPOSE_HANG'] = 'stop:30'
        items = self.q.add({'action': 'stop', 'stacks': ['a', 'b', 'c']})['items']
        self.until(self.started)
        self.q.cancel({'id': items[1]['id']})            # b waits: out at once, never run
        self.assertEqual(self.states()[1], ('b', 'stop', 'cancelled'))
        os.environ.pop('FAKE_COMPOSE_HANG')
        self.q.cancel({'id': items[0]['id']})            # a runs: its podman-compose is stopped
        self.settle()
        self.assertEqual(self.states(), [('a', 'stop', 'cancelled'), ('b', 'stop', 'cancelled'), ('c', 'stop', 'done')])
        stopped = [call for call in self.compose_calls() if 'stop' in call]
        self.assertEqual([call[call.index('-p') + 1] for call in stopped], ['a', 'c'])

    def test_a_cancel_before_the_running_item_has_taken_the_lock_still_stops_it(self):
        os.environ['FAKE_COMPOSE_HANG'] = 'stop:30'
        entered, gate = threading.Event(), threading.Event()
        real = self.ui.stackops.stack_action

        def late(*args):                                  # the moment between "running" and its change starting
            entered.set()
            gate.wait(5)
            return real(*args)
        self.patch(self.ui.stackops, 'stack_action', late)
        self.q.add({'action': 'stop', 'stacks': ['a']})
        self.assertTrue(entered.wait(5))
        threading.Timer(0.2, gate.set).start()
        self.q.cancel({'all': True})
        view = self.settle(8)                             # not the 30 s the command hangs
        self.assertEqual([i['state'] for i in view['items']], ['cancelled'])

    def test_cancel_all_and_clear(self):
        os.environ['FAKE_COMPOSE_HANG'] = 'restart:30'
        self.q.add({'action': 'restart', 'stacks': ['a', 'b', 'c']})
        self.until(self.started)
        self.q.cancel({'all': True})
        self.settle()
        self.assertEqual([i['state'] for i in self.q.view()['items']], ['cancelled'] * 3)
        self.q.clear()
        self.assertEqual(self.q.view()['items'], [])

    def test_it_waits_while_another_change_runs_and_says_why(self):
        with self.ui.operation('deploy', 'other', cancellable=True):
            self.q.add({'action': 'start', 'stacks': ['a']})
            self.until(lambda: self.q.view()['items'][0]['busy'])
            item = self.q.view()['items'][0]
            self.assertEqual(item['state'], 'waiting')
            self.assertIn('the deploy of other', item['busy'])
        self.settle()
        self.assertEqual(self.states(), [('a', 'start', 'done')])

    def test_a_failure_is_kept_with_its_reason_and_the_rest_still_run(self):
        self.mock.containers[:] = [c for c in self.mock.containers if c['Names'] != ['b']]   # b has no containers
        self.q.add({'action': 'start', 'stacks': ['a', 'b', 'c']})
        view = self.settle()
        self.assertEqual([i['state'] for i in view['items']], ['done', 'failed', 'done'])
        self.assertTrue(view['items'][1]['error'])

    def test_a_protected_stack_is_refused(self):
        self.patch(self.ui.core, 'PROTECTED', {'b'})
        with self.assertRaises(ValueError):
            self.q.add({'action': 'stop', 'stacks': ['a', 'b']})
        self.assertEqual(self.q.view()['items'], [])

    def test_the_operation_answer_carries_the_queue(self):
        self.q.add({'action': 'start', 'stacks': ['a']})
        self.settle()
        self.assertEqual(self.ui.operation_route([], {}, {})['queue']['items'][0]['stack'], 'a')

    def test_a_stack_action_says_its_last_line_as_progress(self):
        os.environ['FAKE_COMPOSE_HANG'] = 'restart:30'
        self.q.add({'action': 'restart', 'stacks': ['a']})
        self.until(lambda: (self.ui.core.CURRENT and self.ui.core.CURRENT.progress or {}).get('detail'))
        progress = self.ui.core.CURRENT.progress
        self.assertEqual(progress['step'], 'Restarting')
        self.assertIn('fake podman-compose started', progress['detail'])
        self.q.cancel({'all': True})


if __name__ == '__main__':
    import unittest
    unittest.main()
