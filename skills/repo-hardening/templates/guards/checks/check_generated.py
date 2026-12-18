import sys
import unittest

from checks.support import Repository, breaches
from rules.generated import RULES
from rules.kit import GuardError

RULE = RULES[0]
PRINT = (sys.executable, '-c', 'print("a"); print("b")')


class GeneratedTest(unittest.TestCase):
    def found(self, files, generated):
        repository = Repository(files)
        self.addCleanup(repository.close)
        return [(path, line, message.split(':')[0]) for path, line, message in
                breaches(RULE, repository.context(generated=generated))]

    def test_a_current_file_holds_whatever_its_line_ends(self):
        self.assertEqual(self.found({'out.txt': 'a\nb\n'}, {'out.txt': PRINT}), [])
        self.assertEqual(self.found({'out.txt': b'a\r\nb\r\n'}, {'out.txt': PRINT}), [])

    def test_a_stale_missing_or_failing_file_is_refused(self):
        self.assertEqual(self.found({'out.txt': 'a\nB\n'}, {'out.txt': PRINT}),
                         [('out.txt', 2, 'differs from the output of `' + ' '.join(
                             __import__('shlex').quote(p) for p in PRINT) + '`')])
        self.assertEqual(self.found({}, {'out.txt': PRINT})[0][2], 'missing')
        failing = (sys.executable, '-c', 'import sys; sys.exit("boom")')
        self.assertTrue(self.found({'out.txt': ''}, {'out.txt': failing})[0][2].endswith('failed (exit 1)'))

    def test_a_generator_runs_from_the_root_and_a_missing_program_stops_the_run(self):
        script = (sys.executable, 'gen.py')
        self.assertEqual(self.found({'gen.py': 'print(open("in.txt").read(), end="")', 'in.txt': 'x\n', 'out.txt': 'x\n'},
                                    {'out.txt': script}), [])
        with self.assertRaises(GuardError):
            self.found({'out.txt': ''}, {'out.txt': ('no-such-generator',)})


if __name__ == '__main__':
    unittest.main()
