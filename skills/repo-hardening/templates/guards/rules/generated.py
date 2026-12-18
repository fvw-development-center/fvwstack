"""generated-files-current: a checked-in generated file is exactly what its generator prints.

`generated` in guards/config.json maps a file to the command (an argv, run from the root with no shell)
whose output it must equal, compared with LF line ends. Wrap pipelines in a script of the repository.
"""
import shlex
import subprocess

from .kit import GuardError, Rule, program

TIMEOUT = 600


def first_difference(left, right):
    a, b = left.split('\n'), right.split('\n')
    for number, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return number
    return min(len(a), len(b)) + 1


def checked(context):
    for rel, argv in sorted(context.config.generated.items()):
        command = ' '.join(shlex.quote(part) for part in argv)
        resolved = program(list(argv), context.root)
        if resolved is None:
            raise GuardError(f'generated: program not found for {rel}: {argv[0]} (install it, or fix guards/config.json)')
        try:
            result = subprocess.run(resolved, cwd=context.root, capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            yield context.root / rel, 1, f'`{command}` ran longer than {TIMEOUT}s: make the generator faster'
            continue
        path = context.root / rel
        if result.returncode:
            tail = result.stderr.decode('utf-8', errors='replace').strip().splitlines()[-3:]
            yield path, 1, f"`{command}` failed (exit {result.returncode}): {' / '.join(tail) or 'no output'}"
            continue
        expected = result.stdout.decode('utf-8', errors='replace').replace('\r\n', '\n')
        if not path.is_file():
            yield path, 1, f'missing: generate it with `{command} > {rel}` and commit it'
            continue
        actual = path.read_bytes().decode('utf-8', errors='replace').replace('\r\n', '\n')
        if actual != expected:
            yield path, first_difference(actual, expected), (
                f'differs from the output of `{command}`: regenerate it (`{command} > {rel}`) and commit both; '
                'never edit it by hand')


RULES = (
    Rule('generated-files-current', 'code', 'generated files edited by hand or left stale', checked),
)
