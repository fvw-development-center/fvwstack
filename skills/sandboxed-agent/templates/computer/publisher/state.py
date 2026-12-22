"""Keeps an agent's pushes inside publish.paths, and carries finished files over from a run that could not push them."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

BRANCH = os.environ.get('PUBLISH_BRANCH', 'main')
PATHS = [re.compile(pattern) for pattern in json.loads(os.environ.get('PUBLISH_PATHS', '[]'))]


def allowed(name):
    return any(pattern.fullmatch(name) for pattern in PATHS)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.DEVNULL, timeout=60)


def changed(repo, base):
    names = git(repo, 'diff', '--name-only', '-z', '--no-renames', base) + git(
        repo, 'ls-files', '-z', '--others', '--exclude-standard')
    return {name.decode() for name in names.split(b'\0') if name}


def recover(old_run, new):
    old = old_run / 'repo'
    base = (old_run / 'base').read_text().strip()
    tracked = set(git(old, 'ls-tree', '-rz', '--name-only', base).decode().split('\0'))
    for name in sorted(changed(old, base)):
        if not allowed(name):
            continue
        source, dest = old / name, new / name
        if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(old.resolve()):
            continue
        body = source.read_bytes()
        published = dest.read_bytes() if dest.is_file() else None
        before = git(old, 'show', f'{base}:{name}') if name in tracked else None
        if published == body:
            continue
        if published != before:
            raise ValueError(f'An unpublished file conflicts with {BRANCH}: {name}; reconcile before rerunning')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)


def guard(repo, base, updates):
    if os.environ.get('REHEARSAL'):
        raise ValueError('A rehearsal never pushes')
    for line in updates:
        _, local, target, _ = line.split()
        if target != f'refs/heads/{BRANCH}' or set(local) == {'0'}:
            raise ValueError('This agent may only publish to its own branch')
        # Every commit counts, not only the outcome: a file added and deleted again would stay in the history.
        if git(repo, 'merge-base', base, local).decode().strip() != base:
            raise ValueError('The push would drop published commits')
        paths = git(repo, 'log', '-m', '--format=', '--name-only', '--no-renames', '-z', f'{base}..{local}').split(b'\0')
        if any(not allowed(path.decode()) for path in paths if path):
            raise ValueError('The push includes files outside publish.paths')


def publish(repo, base, message):
    """Commit what is left uncommitted and push. A run that touched anything else publishes nothing."""
    outside = sorted(name for name in changed(repo, base) if not allowed(name))
    if outside:
        raise ValueError('The run changed files outside publish.paths: ' + ', '.join(outside[:5]))
    if os.environ.get('REHEARSAL'):
        print('A real run would publish:', *sorted(changed(repo, base)) or ['nothing'], sep='\n  ')
        return
    pending = sorted(changed(repo, 'HEAD'))
    if pending:
        git(repo, 'add', '--all', '--', *pending)
        git(repo, 'commit', '-m', message)
    if git(repo, 'rev-parse', 'HEAD').decode().strip() != base:
        git(repo, 'push', 'origin', f'HEAD:refs/heads/{BRANCH}')
    remote = git(repo, 'ls-remote', 'origin', f'refs/heads/{BRANCH}').split()
    if not remote or remote[0] != git(repo, 'rev-parse', 'HEAD').strip() or changed(repo, 'HEAD'):
        raise ValueError('The results are not fully published')


if __name__ == '__main__':
    try:
        mode, *args = sys.argv[1:]
        if mode == 'recover':
            recover(*map(Path, args))
        elif mode == 'publish':
            publish(Path(args[0]), *args[1:])
        elif mode == 'guard':
            guard(Path(args[0]), args[1], sys.stdin)
        else:
            raise ValueError('Expected recover, guard, or publish')
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Publishing: {exc}') from None
