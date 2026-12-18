import unittest

from checks.support import Repository, breaches
from rules import registry
from rules.options import Pattern, parse
from rules.patterns import rules_for

SLEEP = Pattern('no-sleep-in-tests', 'tests', r'\btime\.sleep\(', ('tests/**/*.py',),
                'wait for the condition itself', ('tests/support/**',))


class PatternsTest(unittest.TestCase):
    def found(self, files, pattern=SLEEP, **config):
        repository = Repository(files)
        self.addCleanup(repository.close)
        context = repository.context(patterns=(pattern,), **config)
        return breaches(rules_for(context.config)[0], context)

    def test_the_pattern_is_refused_in_its_files_except_its_owners(self):
        files = {'tests/a/test_x.py': 'import time\n\ntime.sleep(1)\n', 'tests/support/wait.py': 'time.sleep(0.1)\n',
                 'src/app.py': 'time.sleep(1)\n', 'tests/test_y.py': 'asleep = time.sleep_ish(1)\n'}
        self.assertEqual(self.found(files), [
            ('tests/a/test_x.py', 3, 'wait for the condition itself Allowed only in tests/support/**.')])

    def test_binary_ignored_and_excluded_files_are_skipped(self):
        files = {'tests/blob.py': b'\0time.sleep(1)', '.gitignore': 'tests/gen/\n', 'tests/gen/x.py': 'time.sleep(1)',
                 'tests/vendor/y.py': 'time.sleep(1)'}
        self.assertEqual(self.found(files, exclude=('tests/vendor/',)), [])

    def test_each_pattern_is_a_registered_rule_with_its_scope(self):
        config = parse('{"patterns": [{"id": "no-sleep-in-tests", "scope": "tests", "pattern": "x", '
                       '"files": ["**"], "message": "m"}]}')[0]
        self.assertIn(('no-sleep-in-tests', 'tests'), [(rule.id, rule.scope) for rule in registry(config)])
        clash = parse('{"patterns": [{"id": "guard-history", "scope": "repo", "pattern": "x", "files": ["**"], '
                      '"message": "m"}]}')[0]
        with self.assertRaises(ValueError):
            registry(clash)

    def test_patterns_are_validated_on_load(self):
        good = {'id': 'p', 'scope': 'code', 'pattern': 'x', 'files': ['**'], 'message': 'm'}
        for bad in (dict(good, id='Bad Id'), dict(good, scope='nowhere'), dict(good, pattern='('),
                    dict(good, files=[]), dict(good, message=' '), dict(good, extra=1), dict(good, owners='x')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(__import__('json').dumps({'patterns': [bad]}))
        with self.assertRaises(ValueError):
            parse(__import__('json').dumps({'patterns': [good, good]}))


if __name__ == '__main__':
    unittest.main()
