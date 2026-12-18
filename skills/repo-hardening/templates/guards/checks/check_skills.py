import os
import unittest

from checks.support import Repository, breaches, symlink
from rules.skills import RULES

RULE = RULES[0]


def skill(name, description='Use when testing.'):
    return f'---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n'


class SkillsTest(unittest.TestCase):
    def repository(self, files):
        repository = Repository(files)
        self.addCleanup(repository.close)
        return repository

    def link(self, repository, harness, name, target=None):
        place = repository.root / harness
        place.mkdir(parents=True, exist_ok=True)
        symlink(place / name, target or os.path.relpath(repository.root / '.agent/skills' / name, place), self)

    def found(self, repository, harnesses=('.claude/skills',)):
        return [(path, message) for path, _, message in
                breaches(RULE, repository.context(skill_harnesses=tuple(harnesses)))]

    def test_complete_linked_skills_hold(self):
        repository = self.repository({'.agent/skills/review/SKILL.md': skill('review')})
        self.link(repository, '.claude/skills', 'review')
        self.link(repository, '.omp/skills', 'review')
        self.assertEqual(self.found(repository, ('.claude/skills', '.omp/skills')), [])

    def test_a_skill_needs_a_skill_md_with_its_name_and_a_description(self):
        repository = self.repository({'.agent/skills/a/notes.md': 'x', '.agent/skills/b/SKILL.md': '# b\n',
                                      '.agent/skills/c/SKILL.md': skill('other', description='')})
        self.assertEqual([message.split(':')[0] for _, message in self.found(repository, ())], [
            '.agent/skills/a has no SKILL.md', 'SKILL.md starts with front matter between --- lines, giving name',
            'front matter description', 'front matter name'])

    def test_each_harness_links_every_skill_and_nothing_else(self):
        repository = self.repository({'.agent/skills/review/SKILL.md': skill('review'),
                                      '.agent/skills/plan/SKILL.md': skill('plan'),
                                      '.claude/skills/copied/SKILL.md': skill('copied'), 'elsewhere/x/SKILL.md': 'x'})
        self.link(repository, '.claude/skills', 'review')
        self.link(repository, '.claude/skills', 'gone', '../../.agent/skills/gone')
        self.link(repository, '.claude/skills', 'outside', '../../elsewhere/x')
        self.link(repository, '.claude/skills', 'renamed', '../../.agent/skills/review')
        self.assertEqual([(path, message.split(':')[0]) for path, message in self.found(repository)], [
            ('.claude/skills/copied', '.claude/skills/copied is not a link'),
            ('.claude/skills/gone', '.claude/skills/gone is a stale link or points outside .agent/skills/'),
            ('.claude/skills/outside', '.claude/skills/outside is a stale link or points outside .agent/skills/'),
            ('.claude/skills/plan', 'plan is not linked for this harness'),
            ('.claude/skills/renamed', '.claude/skills/renamed is a stale link or points outside .agent/skills/')])

    def test_the_missing_link_message_gives_the_command(self):
        repository = self.repository({'.agent/skills/review/SKILL.md': skill('review')})
        self.assertEqual(self.found(repository)[0][1],
                         'review is not linked for this harness: ln -s ../../.agent/skills/review .claude/skills/review')

    def test_no_skills_folder_and_no_harnesses_hold(self):
        self.assertEqual(self.found(self.repository({'README.md': 'x'}), ()), [])


if __name__ == '__main__':
    unittest.main()
