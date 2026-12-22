"""tools/test.py runs the test modules side by side and adds up what each module's unittest said."""
import importlib.util
import unittest

from tests.support import ROOT

spec = importlib.util.spec_from_file_location('test_runner_tool', ROOT / 'tools' / 'test.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class OutcomeTest(unittest.TestCase):
    def test_a_passing_module_with_skips(self):
        out = 'activity: not written (x)\n......s\n------\nRan 7 tests in 0.31s\n\nOK (skipped=1)\n'
        self.assertEqual(runner.outcome(out, 0), (7, {'skipped': 1}, True))

    def test_a_failing_module(self):
        out = 'F.E\n------\nRan 3 tests in 1.0s\n\nFAILED (failures=1, errors=1)\n'
        self.assertEqual(runner.outcome(out, 1), (3, {'failures': 1, 'errors': 1}, False))

    def test_a_module_that_crashed_before_its_summary_did_not_pass(self):
        self.assertEqual(runner.outcome('Traceback (most recent call last):\n  ...\nSyntaxError: x\n', 1), (0, {}, False))
        self.assertFalse(runner.outcome('Ran 2 tests in 0.1s\n\nOK\n', 1)[2], 'a non-zero exit is a failure')

    def test_every_test_module_is_found(self):
        found = runner.modules()
        self.assertIn('tests.test_runner', found)
        self.assertEqual(len(found), len(list((ROOT / 'tests').glob('test_*.py'))))


FAILED_OUT = ('..F\n/x/y.py:3: ResourceWarning: unclosed <socket>\n'
              '======================================================================\n'
              'FAIL: test_x (tests.test_a.T.test_x)\n'
              '----------------------------------------------------------------------\n'
              'Traceback (most recent call last):\n  File "a.py", line 1\nAssertionError: 1 != 2\n\n'
              '----------------------------------------------------------------------\n'
              'Ran 3 tests in 0.1s\n\nFAILED (failures=1)\n')


class ReportTest(unittest.TestCase):
    def test_a_failed_module_shows_only_its_failures(self):
        text = runner.report(FAILED_OUT)
        self.assertIn('FAIL: test_x', text)
        self.assertIn('AssertionError: 1 != 2', text)
        self.assertNotIn('ResourceWarning', text)
        self.assertNotIn('Ran 3 tests', text)

    def test_a_module_that_crashed_shows_the_end_of_its_output(self):
        out = '\n'.join(f'line {i}' for i in range(100)) + '\nSyntaxError: x\n'
        text = runner.report(out)
        self.assertIn('SyntaxError: x', text)
        self.assertNotIn('line 10\n', text)


class ChoiceTest(unittest.TestCase):
    def test_modules_can_be_named_short(self):
        self.assertEqual(runner.chosen(['power_queue', 'tests.test_page', 'test_runner']),
                         ['tests.test_power_queue', 'tests.test_page', 'tests.test_runner'])

    def test_an_unknown_name_is_refused(self):
        with self.assertRaises(SystemExit):
            runner.chosen(['no_such_module'])

    def test_the_checkout_path_in_wsl(self):
        self.assertEqual(runner.wsl_path(r'C:\Users\x\stack-ui'), '/mnt/c/Users/x/stack-ui')


if __name__ == '__main__':
    unittest.main()
