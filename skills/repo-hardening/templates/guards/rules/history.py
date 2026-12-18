"""guard-history: every rule has a complete entry in HISTORY.md, and no entry is ever deleted.

Active entries match the registered rules plus the rules enforced elsewhere (config.enforced_elsewhere),
each field is filled in, and a Retired entry says which PR retired it and why. With a base revision,
every entry at the base is still present (Active or Retired).
"""
import re

from config import SCOPES
from .kit import Rule, at_base

FIELDS = ('Scope', 'Added', 'Prevents', 'Incident', 'Comply')
ENTRY = re.compile(r'^### (\S+)[ \t]*$', re.MULTILINE)
SECTION = re.compile(r'^## (Active|Retired)[ \t]*$', re.MULTILINE)
FIELD = re.compile(r'^- \*\*([A-Za-z]+):\*\*[ \t]*(.*)$', re.MULTILINE)
PLACEHOLDER = re.compile(r'<[^>\n]*>|#PR\b|YYYY|\bTODO\b|\bTBD\b')
PR_AND_DATE = re.compile(r'#\d+, \d{4}-\d{2}-\d{2}')


def parse(text):
    """{'Active': {id: (line, fields)}, 'Retired': {...}} plus duplicate ids, in file order."""
    sections, duplicates = {'Active': {}, 'Retired': {}}, []
    marks = [(m.start(), m[1]) for m in SECTION.finditer(text)]
    for i, (start, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[start:end]
        heads = list(ENTRY.finditer(body))
        for j, head in enumerate(heads):
            stop = heads[j + 1].start() if j + 1 < len(heads) else len(body)
            line = text.count('\n', 0, start + head.start()) + 1
            fields = dict(FIELD.findall(body[head.end():stop]))
            for section in sections.values():
                if head[1] in section:
                    duplicates.append((line, head[1]))
            sections[name][head[1]] = (line, fields)
    return sections, duplicates


def complete(fields, retired):
    filled = {}
    for name in FIELDS + (('Retired',) if retired else ()):
        value = fields.get(name, '').strip()
        if not value or PLACEHOLDER.search(value):
            yield f'fill in **{name}:**'
        else:
            filled[name] = value
    if 'Scope' in filled and filled['Scope'] not in SCOPES:
        yield f"Scope is one of {', '.join(SCOPES)}"
    for name in ('Added', 'Retired'):
        if name in filled and not PR_AND_DATE.match(filled[name]):
            yield f'{name} starts with "#<PR>, <YYYY-MM-DD>"'
    if 'Retired' in filled and PR_AND_DATE.match(filled['Retired']) and not re.search(
            r'\d{4}-\d{2}-\d{2}[,;:]?\s+\S', filled['Retired']):
        yield 'Retired gives the reason after the PR and date'


def checked(context):
    path = context.root / context.config.history
    if not path.is_file():
        yield path, 1, f'missing: record every rule in {context.config.history}'
        return
    text = path.read_text()
    if [m[1] for m in SECTION.finditer(text)] != ['Active', 'Retired']:
        yield path, 1, 'needs exactly one "## Active" section followed by one "## Retired" section'
        return
    sections, duplicates = parse(text)
    for line, rule_id in duplicates:
        yield path, line, f'{rule_id} has more than one entry: keep one, in Active or Retired'
    for name, entries in sections.items():
        for rule_id, (line, fields) in entries.items():
            for problem in complete(fields, name == 'Retired'):
                yield path, line, f'{rule_id}: {problem}'
    enforced = {}
    for rule_id, where in context.config.enforced_elsewhere.items():
        target = context.root / where
        if not target.is_file() or rule_id not in target.read_text(errors='replace'):
            yield path, 1, f'{rule_id} is said to be enforced in {where}, which does not name it: fix config.py'
        enforced[rule_id] = where
    expected = set(context.rule_ids) | set(enforced)
    active = set(sections['Active'])
    for rule_id in sorted(expected - active):
        yield path, 1, f'{rule_id} has no Active entry: add one (or move it back from Retired)'
    for rule_id in sorted(active - expected):
        yield path, sections['Active'][rule_id][0], (f'{rule_id} is Active but no rule enforces it: register it, '
                                                     'name it in config.enforced_elsewhere, or move it to Retired')
    if context.base:
        raw = at_base(context, context.config.history)
        if raw is not None:
            before, _ = parse(raw.decode(errors='replace'))
            now = active | set(sections['Retired'])
            for rule_id in sorted((set(before['Active']) | set(before['Retired'])) - now):
                yield path, 1, f'{rule_id} was deleted from the history: entries are never deleted; move it to Retired'


RULES = (
    Rule('guard-history', 'repo', 'rules without a complete history entry, and deleted entries', checked),
)
