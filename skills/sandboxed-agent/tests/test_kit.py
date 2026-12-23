"""Tests of the kit that need neither Docker nor a network. Run: python3 test_kit.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1] / 'templates/computer'
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT))
SCRATCH = tempfile.TemporaryDirectory()
unittest.addModuleCleanup(SCRATCH.cleanup)
os.environ['XDG_STATE_HOME'] = SCRATCH.name
import runtime
import seen
import telegram

BASE = 'name = "harbor-notes"\n[model]\nid = "vendor/model-1"\n'
WEB = BASE + '[browser]\nhosts = ["example.org"]\npages = ["example.org"]\n'


class Settings(unittest.TestCase):
    def agent(self, text):
        root = Path(tempfile.mkdtemp(dir=SCRATCH.name))
        (root / 'agent.toml').write_text(text)
        return runtime.Agent(root)

    def test_accepts(self):
        self.assertEqual(self.agent(WEB + 'blocked_pages = ["example.org/messages"]\n').name, 'harbor-notes')

    def test_refuses(self):
        for text in (BASE.replace('harbor-notes', 'Harbor Notes'), BASE.replace('vendor/', ''), WEB + 'blocked_page = ["example.org/x"]\n',
                     WEB + 'blocked_pages = "example.org/x"\n', WEB + 'blocked_pages = ["example.org"]\n',
                     WEB.replace('hosts = ["example.org"]', 'hosts = ["*.example.org"]'), WEB.replace('hosts = ["example.org"]', 'hosts = ["127.0.0.1"]'),
                     BASE + '[browser]\nhosts = ["example.org"]\n', BASE + '[agent]\nminutes = "9"\n', 'name = '):
            with self.subTest(text), self.assertRaises(runtime.SetupError):
                self.agent(text)

    def test_every_setting_is_documented(self):
        text = (KIT.parents[1] / 'references/settings.md').read_text()
        for key, value in runtime.SETTINGS.items():
            for name in [f'{key}.{inner}' for inner in value] if isinstance(value, dict) else [key]:
                self.assertIn(f'`{name}`', text)

    def test_files_stay_in_the_repository(self):
        with self.assertRaises(runtime.SetupError):
            self.agent(BASE).path('../../etc/passwd')

    def test_one_repository_per_name(self):
        self.agent(BASE).claim()
        with self.assertRaises(runtime.SetupError):
            self.agent(BASE).claim()

    def test_secrets_must_be_private(self):
        agent = self.agent(BASE.replace('harbor-notes', 'secret-notes'))
        runtime.write_private(agent.state / 'publish.env', 'A=b=c\n')
        self.assertEqual(agent.secrets('publish.env'), {'A': 'b=c'})
        (agent.state / 'publish.env').chmod(0o644)
        with self.assertRaises(runtime.SetupError):
            agent.secrets('publish.env')


class Evidence(unittest.TestCase):
    PAGES = [{'url': 'https://example.org/news#top', 'links': ['https://example.org/news/1'], 'plain': 'Ferry times\nChange on  Monday!'}]

    def test_keeps_only_what_was_on_screen(self):
        good = {'url': 'https://example.org/news/1', 'quote': 'change ‹4› on Monday'}
        page = {'url': 'https://example.org/news', 'quote': 'Ferry times'}
        bad = [{'url': 'https://example.org/news/2', 'quote': 'Ferry times'}, {'url': good['url'], 'quote': 'Change on Tuesday'},
               {'url': good['url'], 'quote': '...'}, {'url': good['url']}, {'url': 7, 'quote': 'Ferry times'}, 'text', None]
        items, dropped = seen.check({'items': [good, page, *bad]}, self.PAGES)
        self.assertEqual((items, len(dropped)), ([good, page], len(bad)))

    def test_a_quote_from_another_page_does_not_count(self):
        other = {'url': 'https://example.org/about', 'links': [], 'plain': 'Our staff'}
        items, _ = seen.check({'items': [{'url': 'https://example.org/news/1', 'quote': 'Our staff'}]}, [*self.PAGES, other])
        self.assertEqual(items, [])

    def test_malformed_results(self):
        for rows in ('text', 7, {'url': 1}, None):
            self.assertEqual(seen.check({'items': rows}, self.PAGES), ([], []))

    def test_files_can_be_checked_too(self):
        path = Path(tempfile.mkdtemp(dir=SCRATCH.name)) / 'notes.txt'
        path.write_text('Boat 7: engine  smokes')
        read = seen.from_files(path)
        self.assertTrue(read.text('engine smokes') and not read.text('engine fine'))

    def test_no_items(self):
        self.assertEqual(seen.check({}, self.PAGES), ([], []))


class Leftovers(unittest.TestCase):
    """The agent decides what is in its work folder."""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(dir=SCRATCH.name))
        self.result = self.work / 'result.json'

    def test_reads_only_a_plain_result(self):
        self.result.write_text('{"complete": true}')
        self.assertEqual(runtime.read_result(self.result), {'complete': True})
        self.result.write_text('{"text": "half ' + chr(92) + 'ud800 character"}')
        json.dumps(runtime.read_result(self.result), ensure_ascii=False).encode()
        for text in ('[' * 200_000, '{', ' ' * (runtime.RESULT_LIMIT + 1)):
            self.result.write_text(text)
            self.assertIsNone(runtime.read_result(self.result))
        self.result.unlink()
        self.assertIsNone(runtime.read_result(self.result))
        os.mkfifo(self.result)
        self.assertIsNone(runtime.read_result(self.result))
        self.result.unlink()
        self.result.symlink_to('/etc/hostname')
        self.assertIsNone(runtime.read_result(self.result))

    def test_page_text_does_not_split_records(self):
        text = 'before' + ''.join(map(chr, (0x85, 0x2028, 0x2029))) + 'after'
        page = {'url': 'https://example.org/', 'links': [], 'plain': text}
        record = self.work / 'pages.jsonl'
        record.write_text((json.dumps(page, ensure_ascii=False) + '\n') * 2, encoding='utf-8')
        self.assertEqual(runtime.read_record(record), [page, page])

    def test_clears_and_defuses(self):
        outside = Path(tempfile.mkdtemp(dir=SCRATCH.name)) / 'keep.txt'
        outside.write_text('keep')
        (self.work / 'sub/.git').mkdir(parents=True)
        (self.work / 'sub/.git/config').write_text('x')
        (self.work / 'sub/notes.txt').write_text('x')
        (self.work / 'link').symlink_to(outside)
        (self.work / 'folder-link').symlink_to(outside.parent)
        (self.work / 'closed').mkdir(mode=0)
        runtime.defuse(self.work)
        self.assertEqual(sorted(path.name for path in self.work.rglob('*')), ['closed', 'notes.txt', 'sub'])
        (self.work / 'closed').chmod(0)
        runtime.clear(self.work)
        self.assertFalse(self.work.exists())
        self.assertEqual(outside.read_text(), 'keep')
        runtime.clear(self.work)  # Nothing there is fine.

    def test_task_id_cannot_leave_the_folder(self):
        root = Path(tempfile.mkdtemp(dir=SCRATCH.name))
        (root / 'agent.toml').write_text(BASE.replace('harbor-notes', 'path-notes'))
        with self.assertRaises(runtime.SetupError):
            runtime.Computer(runtime.Agent(root)).do({'id': '../../victim'})


class Publishing(unittest.TestCase):
    """Real Git repositories, with the push guard installed as in the container."""

    def git(self, *args, cwd=None, check=True):
        return subprocess.run(['git', *args], cwd=cwd or self.repo, env=self.env, check=check, capture_output=True, text=True)

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(dir=SCRATCH.name))
        self.env = {**os.environ, 'HOME': str(self.home), 'GIT_CONFIG_NOSYSTEM': '1', 'PUBLISH_BRANCH': 'main',
                    'PUBLISH_PATHS': json.dumps([r'reports/[a-z]+\.md'])}
        self.remote = self.home / 'remote.git'
        self.git('config', '--global', 'user.name', 'Test', cwd=self.home)
        self.git('config', '--global', 'user.email', 'test@example.org', cwd=self.home)
        self.git('init', '-q', '--bare', '-b', 'main', str(self.remote), cwd=self.home)
        self.repo = self.home / 'seed'
        self.git('clone', '-q', str(self.remote), str(self.repo), cwd=self.home)
        self.write('README.md', 'one')
        self.git('checkout', '-q', '-B', 'main')
        self.git('add', '.')
        self.git('commit', '-qm', 'Start')
        self.git('push', '-q', 'origin', 'main')
        self.first = self.clone('first')

    def clone(self, name):
        run = self.home / name
        run.mkdir()
        self.repo = run / 'repo'
        self.git('clone', '-q', str(self.remote), str(self.repo), cwd=self.home)
        self.base = self.git('rev-parse', 'HEAD').stdout.strip()
        (run / 'base').write_text(self.base + '\n')
        hooks = self.home / 'hooks'
        hooks.mkdir(exist_ok=True)
        (hooks / 'pre-push').write_text(f'#!/bin/sh\nexec python3 -B "{KIT}/publisher/state.py" guard "$PWD" {self.base}\n')
        (hooks / 'pre-push').chmod(0o755)
        self.git('config', 'core.hooksPath', str(hooks))
        return run

    def write(self, name, text):
        (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / name).write_text(text)

    def state(self, *args):
        return subprocess.run([sys.executable, '-B', KIT / 'publisher/state.py', *map(str, args)], env=self.env, capture_output=True, text=True)

    def published(self):
        return self.git('ls-tree', '-r', '--name-only', 'main', cwd=self.remote).stdout.split()

    def test_publishes_allowed_files(self):
        self.write('reports/today.md', 'news')
        done = self.state('publish', self.repo, self.base, 'Update')
        self.assertEqual((done.returncode, self.published()), (0, ['README.md', 'reports/today.md']), done.stderr)

    def test_refuses_other_files(self):
        self.write('reports/today.md', 'news')
        self.write('README.md', 'two')
        self.assertIn('README.md', self.state('publish', self.repo, self.base, 'Update').stderr)
        self.assertEqual(self.published(), ['README.md'])

    def test_push_guard(self):
        self.write('README.md', 'two')
        self.git('commit', '-qam', 'Sneak')
        self.assertNotEqual(self.git('push', 'origin', 'HEAD:main', check=False).returncode, 0)
        self.git('reset', '-q', '--hard', self.base)
        # A file that comes and goes would stay in the history.
        self.write('secret.txt', 'x')
        self.git('add', '.')
        self.git('commit', '-qm', 'Add')
        self.git('rm', '-q', 'secret.txt')
        self.git('commit', '-qm', 'Remove')
        self.assertNotEqual(self.git('push', 'origin', 'HEAD:main', check=False).returncode, 0)
        self.git('checkout', '-q', '--orphan', 'fresh')
        self.git('commit', '-qm', 'Replace history')
        self.assertNotEqual(self.git('push', '--force', 'origin', 'HEAD:main', check=False).returncode, 0)
        self.git('checkout', '-q', '-B', 'main', self.base)
        for target in ('HEAD:refs/heads/other', ':refs/heads/main', 'HEAD:refs/tags/v1'):
            self.assertNotEqual(self.git('push', 'origin', target, check=False).returncode, 0, target)

    def test_rehearsal_publishes_nothing(self):
        self.write('reports/today.md', 'news')
        self.env['REHEARSAL'] = '1'
        done = self.state('publish', self.repo, self.base, 'Update')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('reports/today.md', done.stdout)
        self.git('add', '.')
        self.git('commit', '-qm', 'News')
        self.assertNotEqual(self.git('push', 'origin', 'HEAD:main', check=False).returncode, 0)
        self.assertEqual(self.published(), ['README.md'])

    def test_carries_unpublished_files_over(self):
        self.write('reports/today.md', 'news')
        self.write('README.md', 'two')
        second = self.clone('second')
        done = self.state('recover', self.first, second / 'repo')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((second / 'repo/reports/today.md').read_text(), 'news')
        self.assertEqual((second / 'repo/README.md').read_text(), 'one')


class Telegram(unittest.TestCase):
    def test_sends_once(self):
        folder, calls = tempfile.mkdtemp(dir=SCRATCH.name), []
        deliver = lambda: calls.append(1) or 7
        self.assertEqual([telegram.once('day', deliver, folder) for _ in range(2)], [7, 7])
        self.assertEqual(len(calls), 1)

    def test_unconfirmed_send_stops(self):
        folder = tempfile.mkdtemp(dir=SCRATCH.name)

        def lost():
            raise ValueError('no answer')
        with self.assertRaisesRegex(ValueError, 'no answer'):
            telegram.once('day', lost, folder)
        with self.assertRaisesRegex(ValueError, 'unconfirmed'):
            telegram.once('day', lambda: 1, folder)

    def test_rejected_send_can_be_retried(self):
        folder = tempfile.mkdtemp(dir=SCRATCH.name)

        def rejected():
            raise telegram.TelegramRejected('bad chat', 400)
        with self.assertRaises(telegram.TelegramRejected):
            telegram.once('day', rejected, folder)
        self.assertEqual(telegram.once('day', lambda: 5, folder), 5)


if __name__ == '__main__':
    unittest.main()
