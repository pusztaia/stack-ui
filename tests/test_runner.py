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


if __name__ == '__main__':
    unittest.main()
