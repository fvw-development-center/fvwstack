"""Tests of new, check and update. Run: python3 test_program.py"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]


class Program(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        # A copy of the skill, so that a test can change the kit.
        self.skill, self.repo = Path(self.box.name) / 'skill', Path(self.box.name) / 'repo'
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns('__pycache__'))
        self.repo.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.org')

    def git(self, *args):
        subprocess.run(['git', '-C', self.repo, *args], check=True, capture_output=True)

    def append(self, name, text):
        path = self.skill / 'templates/computer' / name
        path.write_text(path.read_text() + text)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'Change')

    def run_program(self, *args):
        done = subprocess.run([sys.executable, '-B', self.skill / 'scripts/sandboxed_agent.py', args[0], self.repo, *args[1:]],
                              capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def new(self, *more):
        code, text = self.run_program('new', '--name', 'harbor-notes', '--model', 'vendor/model-1', *more)
        self.assertEqual(code, 0, text)
        (self.repo / 'INSTRUCTIONS.md').write_text('# Read the notices\n')
        if (self.repo / 'tasks.json').exists():
            (self.repo / 'tasks.json').write_text('[{"id": "notices"}]')
        self.commit()

    def test_every_option_makes_valid_settings(self):
        self.new('--site', 'example.org', '--login', 'example=https://example.org/login', '--publish', 'owner/notes',
                 '--path', r'reports/\d{4}\.md', '--schedule', '*-*-* 07:00:00 UTC')
        self.assertEqual(self.run_program('check')[0], 0)

    def test_own_runner(self):
        (self.repo / 'collect.py').write_text('')
        self.new('--runner', 'collect.py')
        self.assertFalse((self.repo / 'tasks.json').exists())
        self.assertEqual(self.run_program('check')[0], 0)

    def test_new_overwrites_nothing(self):
        (self.repo / 'tasks.json').write_text('[{"id": "mine"}]')
        self.assertIn('Kept your tasks.json', self.run_program('new', '--name', 'harbor-notes', '--model', 'vendor/model-1')[1])
        self.assertEqual((self.repo / 'tasks.json').read_text(), '[{"id": "mine"}]')
        self.assertNotEqual(self.run_program('new', '--name', 'other', '--model', 'vendor/model-1')[0], 0)

    def test_check_finds_mistakes_in_the_task_and_settings(self):
        self.new('--publish', 'owner/notes', '--path', 'reports/x', '--schedule', '*-*-* 07:00:00 UTC')
        good = (self.repo / 'agent.toml').read_text()
        for name, text in (('tasks.json', '[{"id": "example"}]'), ('tasks.json', '[{"id": "a"}, {"id": "a"}]'), ('tasks.json', '[{"id": "../a"}]'),
                           ('tasks.json', '[]'), ('tasks.json', '{'), ('agent.toml', good.replace('reports/x', '(')),
                           ('agent.toml', good.replace('07:00:00', 'soon')), ('agent.toml', good.replace('owner/notes', 'notes'))):
            before = (self.repo / name).read_text()
            (self.repo / name).write_text(text)
            with self.subTest(text):
                self.assertEqual(self.run_program('check')[0], 1)
            (self.repo / name).write_text(before)
        self.assertEqual(self.run_program('check')[0], 0)

    def test_check_finds_placeholders_and_edits(self):
        self.run_program('new', '--name', 'harbor-notes', '--model', 'vendor/model-1')
        (self.repo / 'tasks.json').write_text('[{"id": "notices"}]')
        self.assertIn('placeholders', self.run_program('check')[1])
        with (self.repo / 'computer/seen.py').open('a') as stream:
            stream.write('# mine\n')
        self.assertIn('computer/seen.py was edited here', self.run_program('check')[1])

    def test_update(self):
        self.new()
        (self.skill / 'templates/computer/browser/extra.mjs').write_text('// new\n')
        (self.skill / 'templates/computer/seen.py').write_text('# newer\n')
        (self.skill / 'templates/computer/telegram.py').unlink()
        self.assertIn('is behind', self.run_program('check')[1])
        code, text = self.run_program('update')
        self.assertEqual(code, 0, text)
        self.assertEqual((self.repo / 'computer/seen.py').read_text(), '# newer\n')
        self.assertTrue((self.repo / 'computer/browser/extra.mjs').exists())
        self.assertFalse((self.repo / 'computer/telegram.py').exists())
        self.assertIn('Commit computer/ first', self.run_program('update')[1])

    def test_update_does_not_write_through_a_link(self):
        self.new()
        outside, mine = Path(self.box.name) / 'outside.py', self.repo / 'computer/seen.py'
        shutil.move(mine, outside)
        mine.symlink_to(outside)
        self.commit()
        before = outside.read_text()
        (self.skill / 'templates/computer/seen.py').write_text('# newer\n')
        self.assertNotEqual(self.run_program('update')[0], 0)
        self.assertEqual(outside.read_text(), before)

    def test_update_never_overwrites_an_edit(self):
        self.new()
        (self.repo / 'computer/seen.py').write_text('# mine\n')
        (self.repo / 'computer/telegram.py').write_text('# mine\n')
        self.commit()
        self.append('runtime.py', '# newer\n')
        self.assertEqual(self.run_program('update')[0], 0)  # Files the kit did not change keep the local edit.
        self.assertEqual((self.repo / 'computer/seen.py').read_text(), '# mine\n')
        self.commit()
        (self.skill / 'templates/computer/seen.py').write_text('# newer\n')
        self.append('runtime.py', '# newest\n')
        code, text = self.run_program('update')
        self.assertNotEqual(code, 0)
        self.assertIn('seen.py', text)
        self.assertNotIn('# newest', (self.repo / 'computer/runtime.py').read_text())  # All or nothing.


if __name__ == '__main__':
    unittest.main()
