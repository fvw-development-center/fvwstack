import json
import unittest

from rules.size import RULES
from tests.support import Repository, breaches, lines

RULE = RULES[0]


class FileSizeTest(unittest.TestCase):
    def repo(self, files, baseline=None):
        repository = Repository(dict(files, **{'guards/size-baseline.json': json.dumps(baseline or {})}))
        self.addCleanup(repository.close)
        return repository

    def messages(self, repository, **kwargs):
        return [message for _, _, message in breaches(RULE, repository.context(size_limit=10, **kwargs))]

    def test_any_language_over_the_limit_is_refused_and_at_the_limit_is_accepted(self):
        repository = self.repo({'app/main.go': lines(11), 'web/view.tsx': lines(11), 'lib/ok.rs': lines(10),
                                'notes.txt': lines(50)})
        found = breaches(RULE, repository.context(size_limit=10))
        self.assertEqual([path for path, _, _ in found], ['app/main.go', 'web/view.tsx'])

    def test_ignored_excluded_and_symlinked_files_are_not_read(self):
        repository = self.repo({'.gitignore': 'out/\n', 'out/gen.py': lines(99), 'vendor/lib.js': lines(99),
                                'build/real.py': lines(11)})
        (repository.root / 'link.py').symlink_to('/etc/hostname')
        found = breaches(RULE, repository.context(size_limit=10, exclude=('vendor/',)))
        self.assertEqual([path for path, _, _ in found], ['build/real.py'])

    def test_the_baseline_holds_a_file_at_its_size_and_asks_to_lower_or_drop_entries(self):
        repository = self.repo({'big.py': lines(12), 'was.py': lines(3)}, {'big.py': 12})
        self.assertEqual(self.messages(repository), [])
        repository.write({'guards/size-baseline.json': json.dumps({'big.py': 14, 'was.py': 20})})
        self.assertEqual(self.messages(repository), [
            'shrank to 12 lines: lower its entry in guards/size-baseline.json to 12',
            'was.py is no longer over 10 lines: remove its entry'])

    def test_against_the_base_the_baseline_cannot_gain_entries_or_grow(self):
        repository = self.repo({'big.py': lines(12)}, {'big.py': 12})
        base = repository.commit()
        repository.write({'big.py': lines(13), 'new.ts': lines(20),
                          'guards/size-baseline.json': json.dumps({'big.py': 13, 'new.ts': 20})})
        self.assertEqual(self.messages(repository), [])  # fresh, so a local run alone accepts it
        self.assertEqual(self.messages(repository, base=base), [
            'big.py rose from 12 to 13: the baseline only shrinks',
            'new.ts is new in the baseline: the baseline only shrinks; split the file '
            '(a renamed large file is split, not carried over)'])

    def test_against_the_base_shrinking_is_accepted_and_deleting_the_baseline_is_not(self):
        repository = self.repo({'big.py': lines(12)}, {'big.py': 12})
        base = repository.commit()
        repository.write({'big.py': lines(11), 'guards/size-baseline.json': json.dumps({'big.py': 11})})
        self.assertEqual(self.messages(repository, base=base), [])
        (repository.root / 'guards/size-baseline.json').unlink()
        self.assertEqual(self.messages(repository, base=base),
                         ['the baseline was deleted: keep it, empty ({}) once no file is over the limit'])

    def test_a_first_baseline_is_accepted_against_a_base_without_one(self):
        repository = self.repo({'big.py': lines(12)})
        (repository.root / 'guards/size-baseline.json').unlink()
        base = repository.commit()
        repository.write({'guards/size-baseline.json': json.dumps({'big.py': 12})})
        self.assertEqual(self.messages(repository, base=base), [])


if __name__ == '__main__':
    unittest.main()
