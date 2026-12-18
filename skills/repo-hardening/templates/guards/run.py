#!/usr/bin/env python3
"""Check every guard rule, run the guards' own tests, then the repository's tests. Exit 0 only if all pass.

    python3 guards/run.py                       # everything
    python3 guards/run.py --guards              # guard rules only, while iterating
    python3 guards/run.py --base origin/main    # also compare with the base (CI: the PR base)

The kit needs Python 3.9+ and Git; the repository may be in any language. Set it up in
guards/config.py. Every rule has an entry in guards/HISTORY.md, which the guard-history rule checks.
"""
import argparse
from pathlib import Path
import subprocess
import sys

KIT = Path(__file__).resolve().parent
ROOT = KIT.parent
sys.path.insert(0, str(KIT))

from config import CONFIG  # noqa: E402
from rules import registry  # noqa: E402
from rules.kit import Context, GuardError, relative, verify_base  # noqa: E402


def check(context):
    """Every breach as (path relative to the root, line, rule id, message), sorted."""
    breaches = []
    for rule in registry():
        for path, line, message in rule.check(context):
            breaches.append((relative(context.root, path), line, rule.id, message))
    return sorted(breaches)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--guards', action='store_true', help='check the guard rules only')
    parser.add_argument('--base', help='Git revision to compare with, so ratchets and history only move forward')
    args = parser.parse_args(argv)
    try:
        if args.base:
            verify_base(ROOT, args.base)
        context = Context(ROOT, args.base, CONFIG, frozenset(rule.id for rule in registry()))
        breaches = check(context)
    except (GuardError, ValueError) as error:
        print(f'guards cannot run: {error}', file=sys.stderr)
        return 2
    for path, line, rule_id, message in breaches:
        print(f'{path}:{line}: [{rule_id}] {message}')
    if breaches:
        print(f'{len(breaches)} guard breach(es); guards/HISTORY.md says why each rule exists and how to comply.')
        return 1
    print(f'{len(registry())} guard rules hold' + (f' against {args.base}.' if args.base else '.'), flush=True)
    if args.guards:
        return 0
    kit_tests = [sys.executable, '-m', 'unittest', 'discover', '-s', str(KIT / 'tests'), '-t', str(KIT)]
    if subprocess.run(kit_tests, cwd=KIT).returncode:
        print('the guards\' own tests failed.', file=sys.stderr)
        return 1
    if CONFIG.test_command is None:
        print('set test_command in guards/config.py (or () with the reason there is none).', file=sys.stderr)
        return 2
    if CONFIG.test_command and subprocess.run(list(CONFIG.test_command), cwd=ROOT).returncode:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
