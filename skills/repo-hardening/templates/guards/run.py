#!/usr/bin/env python3
"""Check every guard rule, then run the tests. Exits 0 only if both pass.

    python3 guards/run.py              # guards, then the full test command
    python3 guards/run.py --guards     # guards only

Copy guards/ into the repository root and set TEST_COMMAND. Rules live in
guards/rules.py; each one has an entry in guards/HISTORY.md, and
guards/test_history.py fails when the two disagree. Requires Python 3.9+.
"""
import argparse
from pathlib import Path
import subprocess
import sys

KIT = Path(__file__).resolve().parent
ROOT = KIT.parent
sys.path.insert(0, str(KIT))

from rules import RULES  # noqa: E402

# The repository's own test command, run from ROOT. The history check runs first.
TEST_COMMAND = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests']
HISTORY_TEST = [sys.executable, '-m', 'unittest', 'guards.test_history']


def check(root=ROOT):
    """Every breach as (rule id, path relative to root, line, message), sorted."""
    breaches = []
    for rule in RULES:
        for path, line, message in rule.check(root):
            breaches.append((rule.id, Path(path).resolve().relative_to(root.resolve()).as_posix(), line, message))
    return sorted(breaches)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--guards', action='store_true', help='check the guards only')
    args = parser.parse_args()
    breaches = check()
    for rule_id, path, line, message in breaches:
        print(f'{path}:{line}: [{rule_id}] {message}')
    if breaches:
        print(f'{len(breaches)} guard breach(es); see guards/HISTORY.md for each rule and how to comply.')
        return 1
    print(f'{len(RULES)} guard rules hold.', flush=True)
    if args.guards:
        return 0
    for command in (HISTORY_TEST, TEST_COMMAND):
        if subprocess.run(command, cwd=ROOT).returncode:
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
