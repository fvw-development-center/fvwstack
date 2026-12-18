import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from rules import registry
from rules.kit import command_rule
from tests.support import Repository, breaches

KIT = Path(__file__).resolve().parents[1]


class CommandRuleTest(unittest.TestCase):
    def repo(self):
        repository = Repository({'src/app.ts': 'x\n'})
        self.addCleanup(repository.close)
        return repository

    def test_a_tool_reports_breaches_in_any_language(self):
        script = "print('src/app.ts:3:7: no-console: use the logger')"
        rule = command_rule('no-console', 'code', 'console calls', [sys.executable, '-c', script], advice='(see HISTORY.md)')
        self.assertEqual(breaches(rule, self.repo().context()),
                         [('src/app.ts', 3, 'no-console: use the logger (see HISTORY.md)')])

    def test_a_clean_tool_run_is_accepted(self):
        rule = command_rule('clean', 'code', 'nothing', [sys.executable, '-c', 'pass'])
        self.assertEqual(breaches(rule, self.repo().context()), [])

    def test_a_failing_or_missing_tool_is_a_breach_not_a_pass(self):
        failing = command_rule('x', 'code', 'x', [sys.executable, '-c', 'import sys; print("boom"); sys.exit(3)'])
        missing = command_rule('y', 'code', 'y', ['no-such-tool-for-guards'])
        context = self.repo().context()
        self.assertEqual([m for _, _, m in breaches(failing, context)], ['python3 failed (exit 3): boom'.replace(
            'python3', sys.executable)])
        self.assertRegex(breaches(missing, context)[0][2], re.escape('no-such-tool-for-guards is not installed'))


@unittest.skipIf(os.environ.get('GUARDS_RUNNER_TEST'), 'already inside a runner test')
class RunnerTest(unittest.TestCase):
    """The runner as an adopter runs it, in a copy of the kit inside a throwaway repository.

    The copy's runner runs the kit's tests again, so this class marks its runs and skips itself there.
    """

    def adopt(self, test_command='()'):
        repository = Repository()
        self.addCleanup(repository.close)
        shutil.copytree(KIT, repository.root / 'guards', ignore=shutil.ignore_patterns('__pycache__'))
        config = repository.root / 'guards/config.py'
        config.write_text(config.read_text().replace('test_command: Optional[Tuple[str, ...]] = None',
                                                     f'test_command: Optional[Tuple[str, ...]] = {test_command}'))
        history = repository.root / 'guards/HISTORY.md'
        history.write_text(history.read_text().replace('#PR, YYYY-MM-DD', '#1, 2026-01-01')
                           .replace('- **Incident:** <', '- **Incident:** ').replace('>\n', '.\n'))
        repository.write({'guards/size-baseline.json': '{}'})
        return repository

    def run_kit(self, repository, *args):
        return subprocess.run([sys.executable, 'guards/run.py', *args], cwd=repository.root, capture_output=True, text=True,
                              env=dict(os.environ, GUARDS_RUNNER_TEST='1'), timeout=120)

    def test_an_adopted_kit_passes_and_its_placeholders_do_not(self):
        repository = self.adopt()
        self.assertEqual(self.run_kit(repository).returncode, 0)
        (repository.root / 'guards/HISTORY.md').write_text((KIT / 'HISTORY.md').read_text())
        result = self.run_kit(repository, '--guards')
        self.assertEqual(result.returncode, 1)
        self.assertIn('file-size: fill in **Added:**', result.stdout)

    def test_a_failing_kit_test_fails_the_run(self):
        repository = self.adopt()
        repository.write({'guards/tests/test_broken.py': 'import unittest\nclass T(unittest.TestCase):\n'
                                                         '    def test_x(self):\n        self.fail()\n'})
        self.assertEqual(self.run_kit(repository).returncode, 1)

    def test_an_unset_test_command_or_unknown_base_stops_the_run(self):
        self.assertEqual(self.run_kit(self.adopt('None')).returncode, 2)
        result = self.run_kit(self.adopt(), '--base', 'no-such-revision')
        self.assertEqual(result.returncode, 2)
        self.assertIn('is not available', result.stderr)

    def test_rule_ids_are_unique(self):
        ids = [rule.id for rule in registry()]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == '__main__':
    unittest.main()
