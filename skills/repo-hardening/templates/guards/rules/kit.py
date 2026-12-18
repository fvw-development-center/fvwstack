"""What every rule receives and declares, and the file and Git helpers rules share."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
from typing import Callable, FrozenSet, Iterable, Optional, Tuple

from config import CONFIG, Config

Breach = Tuple[Path, int, str]  # (path, line, message)


class GuardError(Exception):
    """The guards cannot run at all (no Git checkout, unknown base): fix the setup, not the code."""


@dataclass(frozen=True)
class Context:
    root: Path
    base: Optional[str] = None  # a Git revision the change is compared with, e.g. the PR base
    config: Config = CONFIG
    rule_ids: FrozenSet[str] = frozenset()


@dataclass(frozen=True)
class Rule:
    id: str
    scope: str
    forbids: str
    check: Callable[[Context], Iterable[Breach]]


def git(root, *args, check=True):
    result = subprocess.run(['git', *args], cwd=root, capture_output=True)
    if check and result.returncode:
        raise GuardError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result


def owned_files(context, suffixes=None):
    """Tracked and untracked-but-not-ignored regular files, minus exclusions and symlinks, as Paths.

    Git does the walk, so ignored trees (builds, dependencies, local output) are never entered.
    """
    out = git(context.root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard').stdout
    for rel in sorted(set(out.decode().split('\0')) - {''}):
        if any(rel == prefix.rstrip('/') or rel.startswith(prefix.rstrip('/') + '/') for prefix in context.config.exclude):
            continue
        path = context.root / rel
        if suffixes is not None and path.suffix.lower() not in suffixes:
            continue
        if path.is_symlink() or not path.is_file():
            continue
        yield path


def at_base(context, rel):
    """A file's bytes at the base revision, or None when it did not exist there."""
    result = git(context.root, 'show', f'{context.base}:{rel}', check=False)
    return result.stdout if result.returncode == 0 else None


def verify_base(root, base):
    if git(root, 'rev-parse', '--verify', '--quiet', f'{base}^{{commit}}', check=False).returncode:
        raise GuardError(f'base revision {base!r} is not available: fetch it (CI: fetch-depth: 0) or omit --base')


def relative(root, path):
    """The path as the repository names it, without following links."""
    return os.path.relpath(os.path.abspath(path), os.path.abspath(root))


LINT_LINE = re.compile(r'^(?P<path>[^:\n]+):(?P<line>\d+)(?::\d+)?:\s*(?P<message>.+)$')


def command_rule(rule_id, scope, forbids, argv, pattern=LINT_LINE, advice=''):
    """A rule enforced by one of the repository's own tools (a linter, an analyzer, a script).

    The tool runs from the root. Each output line matching `pattern` (named groups path, line,
    message) is a breach; a failing exit without any matching line is reported as one breach.
    """
    def check(context):
        try:
            result = subprocess.run(argv, cwd=context.root, capture_output=True)
        except FileNotFoundError:
            yield context.root, 0, f'{argv[0]} is not installed: install it, or retire the rule in HISTORY.md'
            return
        output = (result.stdout + result.stderr).decode(errors='replace')
        matched = False
        for line in output.splitlines():
            found = pattern.match(line.strip())
            if found:
                matched = True
                yield context.root / found['path'], int(found['line']), f"{found['message']} {advice}".strip()
        if result.returncode and not matched:
            tail = ' | '.join(output.strip().splitlines()[-3:]) or 'no output'
            yield context.root, 0, f'{argv[0]} failed (exit {result.returncode}): {tail}'

    return Rule(rule_id, scope, forbids, check)
