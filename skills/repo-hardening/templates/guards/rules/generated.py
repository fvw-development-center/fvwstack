"""generated-files-current: a checked-in generated file is exactly what its generator prints.

`generated` in guards/config.json maps a file to the command (an argv, run from the root with no shell)
that prints it to stdout. The file must be a regular file Git does not ignore. Its bytes are read
before the command runs and compared with the output, with CRLF read as LF. The command must write
nothing: one that changes the working tree is a breach, and a generated file it rewrote is put
back. Wrap pipelines in a script of the repository. `exclude` does not apply.
"""
import os
import shlex
import subprocess

from .kit import GuardError, Rule, git, program, repository_paths

TIMEOUT = 600


def first_difference(left, right):
    a, b = left.split(b'\n'), right.split(b'\n')
    for number, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return number
    return min(len(a), len(b)) + 1


def status(root):
    """The working tree's changes, tracked and untracked, as Git reports them."""
    return set(git(root, 'status', '--porcelain', '-z', '--untracked-files=all', '--', '.').stdout.split(b'\0'))


def placement(context, rel, visible):
    path = context.root / rel
    if not os.path.lexists(path):
        return 'missing'
    if os.path.realpath(path) != os.path.join(os.path.realpath(context.root), *rel.split('/')):
        return 'is a link or lies under one: a generated file is a regular file in the repository'
    if not path.is_file():
        return 'is not a file: list each generated file in generated'
    if rel not in visible:
        return 'is ignored by Git, so a fresh checkout has none: commit it, or remove it from generated'
    return None


def checked(context):
    root, items = context.root, sorted(context.config.generated.items())
    visible = set(repository_paths(context, honor_exclude=False))
    files = {rel: (root / rel).read_bytes() for rel, _ in items if placement(context, rel, visible) is None}
    for rel, argv in items:
        path, command = root / rel, ' '.join(shlex.quote(part) for part in argv)
        regenerate = f'`{command} > {shlex.quote(rel)}` (POSIX shell)'
        problem = placement(context, rel, visible)
        if problem == 'missing':
            yield path, 1, f'missing: generate it with {regenerate} and commit it'
            continue
        if problem:
            yield path, 1, problem
            continue
        resolved = program(list(argv), root)
        if resolved is None:
            raise GuardError(f'generated: program not found for {rel}: {argv[0]} (install it, or fix guards/config.json)')
        before = status(root)
        try:
            result = subprocess.run(resolved, cwd=root, capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            yield path, 1, f'`{command}` ran longer than {TIMEOUT}s: make the generator faster'
            continue
        except OSError as error:
            raise GuardError(f'generated: cannot run {argv[0]} for {rel}: {error}')
        rewrote = sorted(other for other, raw in files.items() if (root / other).read_bytes() != raw)
        for other in rewrote:
            (root / other).write_bytes(files[other])
        changed = status(root) - before
        if changed or rewrote:
            shown = sorted({entry[3:].decode('utf-8', errors='replace') for entry in changed if entry} | set(rewrote))
            yield path, 1, (f"`{command}` changed {', '.join(shown)}: a generator listed in generated prints the "
                            'file to stdout and writes nothing (generated files it rewrote were put back)')
            continue
        if result.returncode:
            tail = result.stderr.decode('utf-8', errors='replace').strip().splitlines()[-3:]
            yield path, 1, f"`{command}` failed (exit {result.returncode}): {' / '.join(tail) or 'no output'}"
            continue
        expected = result.stdout.replace(b'\r\n', b'\n')
        actual = files[rel].replace(b'\r\n', b'\n')
        if actual != expected:
            yield path, first_difference(actual, expected), (
                f'differs from the output of `{command}`: regenerate it with {regenerate} and commit both; '
                'never edit it by hand')


RULES = (
    Rule('generated-files-current', 'code', 'generated files edited by hand or left stale', checked),
)
