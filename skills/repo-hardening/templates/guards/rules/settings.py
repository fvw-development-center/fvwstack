"""guard-config: with a base, the guards' configuration only loosens when HISTORY.md records why.

Loosening means a higher size_limit, a new exclude prefix, a dropped size extension, a moved baseline
or history file, a different change_ref, or a rule removed from enforced_elsewhere. Each needs a new
`- **Changed:** <change>, <date>, <what and why>` line in the affected rule's history entry.
"""
import re
import types

from .history import parse
from .kit import Rule, read, text_at_base

CONFIG_FILE = 'guards/config.py'
CHANGED = re.compile(r'^- \*\*Changed:\*\*\s*\S', re.MULTILINE)


def base_config(context):
    source = text_at_base(context, CONFIG_FILE)
    if source is None:
        return None
    module = types.ModuleType('guards_config_at_base')
    exec(compile(source, f'{CONFIG_FILE}@{context.base}', 'exec'), module.__dict__)
    return module.CONFIG


def loosened(before, now):
    """(rule id the change affects, what loosened) for each loosening."""
    if now.size_limit > before.size_limit:
        yield 'file-size', f'size_limit rose from {before.size_limit} to {now.size_limit}'
    for prefix in sorted(set(now.exclude) - set(before.exclude)):
        yield 'file-size', f'exclude gained {prefix}'
    for suffix in sorted(set(before.size_extensions) - set(now.size_extensions)):
        yield 'file-size', f'size_extensions dropped {suffix}'
    if now.size_baseline != before.size_baseline:
        yield 'file-size', f'size_baseline moved from {before.size_baseline} to {now.size_baseline}'
    if now.history != before.history:
        yield 'guard-history', f'history moved from {before.history} to {now.history}'
    if now.change_ref != before.change_ref:
        yield 'guard-history', 'change_ref changed'
    for rule_id in sorted(set(before.enforced_elsewhere) - set(now.enforced_elsewhere)):
        yield rule_id, f'{rule_id} left enforced_elsewhere'


def changed_lines(text, rule_id):
    parsed = parse(text) if text is not None else None
    if parsed is None:
        return 0
    for section in parsed[0].values():
        if rule_id in section:
            return len(CHANGED.findall(section[rule_id][2]))
    return 0


def checked(context):
    if not context.base:
        return
    try:
        before = base_config(context)
    except Exception as error:  # the base's own configuration is code: report it, never pass silently
        yield context.root / CONFIG_FILE, 1, f'cannot load {CONFIG_FILE} at {context.base}: {error}'
        return
    if before is None:
        return
    history_now = context.root / context.config.history
    now_text = read(history_now) if history_now.is_file() else None
    base_text = text_at_base(context, before.history)
    for rule_id, what in loosened(before, context.config):
        if changed_lines(now_text, rule_id) <= changed_lines(base_text, rule_id):
            yield context.root / CONFIG_FILE, 1, (f'{what}: loosening a guard needs a new "- **Changed:** <change>, '
                                                  f'<date>, <why>" line in the {rule_id} history entry')


RULES = (
    Rule('guard-config', 'repo', 'guard configuration loosened without a recorded reason', checked),
)
