"""Guard rules. Each check(root) yields (path, line, message) for every breach.

The three rules below are examples to adapt or delete. Every rule needs an entry
in HISTORY.md under Active, and a test that shows a breach it catches and a near
miss it accepts.
"""
import ast
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Callable, Iterable, Tuple

Breach = Tuple[Path, int, str]


@dataclass(frozen=True)
class Rule:
    id: str
    forbids: str
    check: Callable[[Path], Iterable[Breach]]


SKIPPED = {'.git', 'node_modules', '__pycache__', '.venv', 'venv', 'dist', 'build'}


def files(root, *suffixes, folders=('.',)):
    for folder in folders:
        base = root / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob('*')):
            if path.is_file() and path.suffix in suffixes and not SKIPPED & set(path.relative_to(root).parts):
                yield path


# --- file-size: a ratchet whose baseline can only shrink ---------------------

LIMIT = 500
SIZE_BASELINE = Path(__file__).with_name('size-baseline.json')  # {"path": lines}; delete when empty


def oversized(root):
    baseline = json.loads(SIZE_BASELINE.read_text()) if SIZE_BASELINE.exists() else {}
    seen = set()
    for path in files(root, '.py', '.ts', '.js', '.go', '.rs'):
        rel = path.relative_to(root).as_posix()
        lines = len(path.read_text(errors='replace').splitlines())
        if lines <= LIMIT:
            continue
        seen.add(rel)
        allowed = baseline.get(rel)
        if allowed is None:
            yield path, 1, f'{lines} lines, over {LIMIT}: split it into modules that each own one concept'
        elif lines > allowed:
            yield path, 1, f'{lines} lines, over its baseline of {allowed}: shrink it, never grow it'
        elif lines < allowed:
            yield path, 1, f'shrank to {lines} lines: lower its entry in {SIZE_BASELINE.name} to {lines}'
    for rel in sorted(set(baseline) - seen):
        yield SIZE_BASELINE, 1, f'{rel} is no longer over the limit: remove its entry (delete the file when empty)'


# --- no-sleep: tests wait on a condition, never on the clock -----------------

def sleeping(root):
    for path in files(root, '.py', folders=('tests',)):
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'sleep'
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == 'time'):
                yield path, node.lineno, 'time.sleep in a test: wait for the condition, or inject a clock'


# --- relative-links-resolve: docs never point at missing files ---------------

LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)\)')
FENCE = re.compile(r'^\s*(```|~~~)')
CODE_SPAN = re.compile(r'`[^`]*`')


def broken_links(root):
    for path in files(root, '.md'):
        fenced = False
        for number, text in enumerate(path.read_text().splitlines(), 1):
            if FENCE.match(text):
                fenced = not fenced
                continue
            if fenced:
                continue
            for target in LINK.findall(CODE_SPAN.sub('', text)):
                target = target.split('#', 1)[0]
                if not target or re.match(r'^[a-z][a-z0-9+.-]*:', target):
                    continue
                if not (path.parent / target).exists():
                    yield path, number, f'link to {target}, which does not exist: fix or remove it'


RULES = (
    Rule('file-size', f'source files over {LIMIT} lines, beyond a shrinking baseline', oversized),
    Rule('no-sleep', 'time.sleep in tests', sleeping),
    Rule('relative-links-resolve', 'relative Markdown links to files that do not exist', broken_links),
)
