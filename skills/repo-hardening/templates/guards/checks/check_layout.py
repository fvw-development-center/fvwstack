import unittest

from checks.support import Repository, breaches, symlink
from rules.layout import RULES

RULE = RULES[0]
LAYOUT = {'': ('src/', 'tests/', 'docs/', 'README.md', '.*'), 'docs': ('*.md', 'images/')}


class LayoutTest(unittest.TestCase):
    def found(self, files, layout=LAYOUT, **config):
        repository = Repository(files)
        self.addCleanup(repository.close)
        self.repository = repository
        return [(path, message.split(' is not allowed')[0]) for path, _, message in
                breaches(RULE, repository.context(layout=layout, **config))]

    def test_allowed_entries_hold_and_others_are_refused(self):
        files = {'src/app.ts': 'x', 'tests/a.ts': 'x', 'README.md': 'x', '.gitignore': 'x', 'docs/guide.md': 'x',
                 'docs/images/a.png': 'x', 'notes.txt': 'x', 'scripts/run.sh': 'x', 'docs/plan.txt': 'x',
                 'docs/old/a.md': 'x'}
        self.assertEqual(self.found(files), [('docs/old', 'docs/old/'), ('docs/plan.txt', 'docs/plan.txt'),
                                             ('notes.txt', 'notes.txt'), ('scripts', 'scripts/')])

    def test_a_folder_pattern_does_not_allow_a_file_of_that_name_or_the_reverse(self):
        self.assertEqual(self.found({'src': 'x', 'README.md/a': 'x'}), [('README.md', 'README.md/'), ('src', 'src')])

    def test_ignored_and_excluded_paths_are_not_entries_and_unlisted_folders_are_free(self):
        files = {'.gitignore': 'build/\n', 'build/out.js': 'x', 'vendor/lib.js': 'x', 'src/deep/any/thing.bin': 'x'}
        self.assertEqual(self.found(files, exclude=('vendor/',)), [])

    def test_symlinks_are_entries_too(self):
        repository = Repository({'src/a.ts': 'x'})
        self.addCleanup(repository.close)
        symlink(repository.root / 'link', 'src', self)
        self.assertEqual([path for path, _, _ in breaches(RULE, repository.context(layout=LAYOUT))], ['link'])

    def test_no_layout_means_no_restriction(self):
        self.assertEqual(self.found({'anything.txt': 'x'}, layout={}), [])


if __name__ == '__main__':
    unittest.main()
