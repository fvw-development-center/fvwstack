"""What every rule receives and declares, and the file and Git helpers rules share."""
from dataclasses import dataclass, field
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
from typing import Callable, Iterable, Mapping, Optional, Tuple

from config import CONFIG, Config

Breach = Tuple[Path, int, str]  # (path, line, message)


class GuardError(Exception):
    """The guards cannot run at all (no Git checkout, unknown base): fix the setup, not the code."""


@dataclass(frozen=True)
class Context:
    root: Path
    base: Optional[str] = None  # a Git revision the change is compared with, e.g. the PR base
    config: Config = CONFIG
    rules: Mapping[str, str] = field(default_factory=dict)  # registered rule id -> its scope


@dataclass(frozen=True)
class Rule:
    id: str
    scope: str
    forbids: str
    check: Callable[[Context], Iterable[Breach]]


def read(path):
    """A text file as UTF-8 with LF line ends on every platform, never failing on a stray byte."""
    return Path(path).read_bytes().decode('utf-8', errors='replace').replace('\r\n', '\n')


def git(root, *args, check=True):
    result = subprocess.run(['git', *args], cwd=root, capture_output=True)
    if check and result.returncode:
        raise GuardError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result


def owned_files(context, suffixes=None):
    """Tracked and untracked-but-not-ignored regular files under the root, minus exclusions and symlinks.

    Git does the walk, so ignored trees (builds, dependencies, local output) are never entered.
    """
    out = git(context.root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', '.').stdout
    for rel in sorted(set(out.decode('utf-8', errors='replace').split('\0')) - {''}):
        if any(rel == prefix.rstrip('/') or rel.startswith(prefix.rstrip('/') + '/') for prefix in context.config.exclude):
            continue
        path = context.root / rel
        if suffixes is not None and path.suffix.lower() not in suffixes:
            continue
        if not path.is_file() or Path(os.path.realpath(path)) != Path(os.path.realpath(context.root)) / rel:
            continue  # a symlink, or under a symlinked folder: it may point outside the repository
        yield path


def at_base(context, rel):
    """A file's bytes at the base revision, or None when the base has no such file.

    `rel` is relative to the root, which may sit below the Git top level (a package in a monorepo).
    Any other failure to read the base raises GuardError: an unreadable base never counts as absent.
    """
    listed = git(context.root, 'ls-tree', '-z', context.base, '--', f'./{rel}').stdout
    if not listed:
        return None
    return git(context.root, 'cat-file', 'blob', f'{context.base}:./{rel}').stdout


def text_at_base(context, rel):
    raw = at_base(context, rel)
    return None if raw is None else raw.decode('utf-8', errors='replace').replace('\r\n', '\n')


def verify_base(root, base):
    if git(root, 'rev-parse', '--verify', '--quiet', f'{base}^{{commit}}', check=False).returncode:
        raise GuardError(f'base revision {base!r} is not available: fetch it (CI: fetch-depth: 0) or omit --base')


def relative(root, path):
    """The path as the repository names it, with forward slashes on every platform, without following links."""
    return PurePosixPath(*Path(os.path.relpath(os.path.abspath(path), os.path.abspath(root))).parts).as_posix()


def program(argv):
    """argv with its program resolved on PATH (npm.cmd on Windows), or None when it is not installed."""
    found = shutil.which(argv[0])
    return [found, *argv[1:]] if found else None


LINT_LINE = re.compile(r'^(?P<path>(?:[A-Za-z]:)?[^:\n]+):(?P<line>\d+)(?::\d+)?:\s*(?P<message>.+)$')


def command_rule(rule_id, scope, forbids, argv, pattern=LINT_LINE, advice=''):
    """A rule enforced by one of the repository's own tools (a linter, an analyzer, a script).

    The tool runs from the root. Each output line matching `pattern` (named groups path, line,
    message) is a breach; a failing exit without any matching line is reported as one breach.
    """
    def check(context):
        resolved = program(argv)
        if resolved is None:
            yield context.root, 0, f'{argv[0]} is not installed: install it, or retire the rule in HISTORY.md'
            return
        result = subprocess.run(resolved, cwd=context.root, capture_output=True)
        output = (result.stdout + result.stderr).decode('utf-8', errors='replace')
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
