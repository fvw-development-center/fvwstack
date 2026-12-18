"""Throwaway Git repositories for the guards' tests. Not collected as tests (no test_ prefix)."""
from dataclasses import replace
from pathlib import Path
import subprocess
import tempfile

from config import CONFIG
from rules.kit import Context, relative

IDENTITY = ('-c', 'user.name=guards', '-c', 'user.email=guards@example.invalid', '-c', 'commit.gpgsign=false')


class Repository:
    """A Git repository in a temporary directory; register close() with addCleanup."""

    def __init__(self, files=None):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.git('init', '-q')
        self.write(files or {})

    def close(self):
        self._tmp.cleanup()

    def git(self, *args):
        return subprocess.run(['git', *IDENTITY, *args], cwd=self.root, check=True, capture_output=True)

    def write(self, files):
        for rel, content in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content)

    def commit(self, message='base'):
        self.git('add', '-A')
        self.git('commit', '-q', '--allow-empty', '-m', message)
        return self.git('rev-parse', 'HEAD').stdout.decode().strip()

    def context(self, base=None, rule_ids=(), **config):
        return Context(self.root, base, replace(CONFIG, **config), frozenset(rule_ids))


def breaches(rule, context):
    """(path relative to the root, line, message) for each breach, sorted."""
    return sorted((relative(context.root, path), line, message) for path, line, message in rule.check(context))


def lines(count):
    return ''.join(f'line {i}\n' for i in range(count))
