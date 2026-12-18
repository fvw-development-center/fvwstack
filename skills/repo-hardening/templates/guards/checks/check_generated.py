import json
import shlex
import sys
import unittest

from checks.support import Repository, breaches, symlink
from rules.generated import RULES
from rules.kit import GuardError
from rules.options import parse

RULE = RULES[0]
PRINT = (sys.executable, '-c', 'print("a"); print("b")')
SHOWN = ' '.join(shlex.quote(part) for part in PRINT)


class GeneratedTest(unittest.TestCase):
    def repository(self, files):
        repository = Repository(files)
        self.addCleanup(repository.close)
        return repository

    def found(self, files, generated, repository=None):
        repository = repository or self.repository(files)
        return breaches(RULE, repository.context(generated=generated))

    def test_a_current_file_holds_whatever_its_line_ends(self):
        self.assertEqual(self.found({'out.txt': 'a\nb\n'}, {'out.txt': PRINT}), [])
        self.assertEqual(self.found({'out.txt': b'a\r\nb\r\n'}, {'out.txt': PRINT}), [])

    def test_a_stale_missing_or_failing_file_is_refused(self):
        self.assertEqual(self.found({'out.txt': 'a\nB\n'}, {'out.txt': PRINT}), [
            ('out.txt', 2, f'differs from the output of `{SHOWN}`: regenerate it with `{SHOWN} > out.txt` '
                           '(POSIX shell) and commit both; never edit it by hand')])
        self.assertEqual(self.found({}, {'out.txt': PRINT}),
                         [('out.txt', 1, f'missing: generate it with `{SHOWN} > out.txt` (POSIX shell) and commit it')])
        failing = (sys.executable, '-c', 'import sys; sys.exit("boom")')
        shown = ' '.join(shlex.quote(part) for part in failing)
        self.assertEqual(self.found({'out.txt': ''}, {'out.txt': failing}),
                         [('out.txt', 1, f'`{shown}` failed (exit 1): boom')])

    def test_bytes_are_compared_not_decoded_text(self):
        printer = (sys.executable, '-c', 'import sys; sys.stdout.buffer.write(bytes([255, 10]))')
        self.assertEqual(self.found({'out.bin': b'\xff\n'}, {'out.bin': printer}), [])
        self.assertEqual(len(self.found({'out.bin': b'\xfe\n'}, {'out.bin': printer})), 1)

    def test_a_generator_that_writes_files_is_refused_and_its_rewrite_put_back(self):
        writer = (sys.executable, 'gen.py')
        repository = self.repository({'gen.py': 'open("out.txt", "w").write("x\\n"); print("x")', 'out.txt': 'HAND\n'})
        found = self.found(None, {'out.txt': writer}, repository)
        self.assertEqual([(path, message.split(':')[0]) for path, _, message in found],
                         [('out.txt', f'`{shlex.quote(sys.executable)} gen.py` changed out.txt')])
        self.assertEqual((repository.root / 'out.txt').read_text(), 'HAND\n')
        stray = self.repository({'gen.py': 'open("other.txt", "w").write("x"); print("x")', 'out.txt': 'x\n'})
        self.assertIn('changed other.txt', self.found(None, {'out.txt': writer}, stray)[0][2])

    def test_the_file_is_a_regular_file_git_sees(self):
        ignored = {'.gitignore': 'out.txt\n', 'out.txt': 'a\nb\n'}
        self.assertEqual([message.split(',')[0] for _, _, message in self.found(ignored, {'out.txt': PRINT})],
                         ['is ignored by Git'])
        repository = self.repository({'real.txt': 'a\nb\n'})
        symlink(repository.root / 'out.txt', 'real.txt', self)
        self.assertEqual([message.split(':')[0] for _, _, message in self.found(None, {'out.txt': PRINT}, repository)],
                         ['is a link or lies under one'])

    def test_a_generator_runs_from_the_root_and_setup_problems_stop_the_run(self):
        script = (sys.executable, 'gen.py')
        self.assertEqual(self.found({'gen.py': 'print(open("in.txt").read(), end="")', 'in.txt': 'x\n', 'out.txt': 'x\n'},
                                    {'out.txt': script}), [])
        with self.assertRaises(GuardError):
            self.found({'out.txt': ''}, {'out.txt': ('no-such-generator',)})
        repository = self.repository({'out.txt': '', 'gen': '#!/no/such/interpreter\n'})
        (repository.root / 'gen').chmod(0o755)
        if sys.platform != 'win32':
            with self.assertRaises(GuardError):
                self.found(None, {'out.txt': ('./gen',)}, repository)

    def test_settings_are_validated_and_normalized(self):
        self.assertEqual(parse(json.dumps({'generated': {'./docs//ref.md': ['x'], './/tmp/x': ['y']}}))[0].generated,
                         {'docs/ref.md': ('x',), 'tmp/x': ('y',)})
        for bad in ({'docs/ref.md': []}, {'.': ['x']}, {'/tmp/x': ['x']}, {'./D:/out': ['x']},
                    {'a/../../x': ['x']}, {'docs/ref.md': ['x'], './docs/ref.md': ['y']}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(json.dumps({'generated': bad}))


if __name__ == '__main__':
    unittest.main()
