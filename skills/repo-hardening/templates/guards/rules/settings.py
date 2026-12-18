"""guard-config: with a base, guards/config.json only loosens when HISTORY.md records why.

Loosening means a higher size_limit, a new exclude prefix, a dropped size extension, a moved baseline
or history file, a different change_ref, a rule removed from enforced_elsewhere or moved to another
place, or any change to test_command (runtime rules and the product tests run through it). Each
needs a new valid `- **Changed:** <change>, <date>, <what and why>` line in the affected rule's
history entry. The base's settings are read as data, never run. A setting the base file did not
set is compared with the kit's default. A moved data file is still compared with its old path by
the rule that owns it, so a recorded move never resets a ratchet.
"""
from .history import parse, valid_changes
from .kit import Rule, base_config, base_path, read, text_at_base
from .options import CONFIG_FILE


def loosened(before, now):
    """(rule id the change affects, what loosened) for each loosening."""
    if now.size_limit > before.size_limit:
        yield 'file-size', f'size_limit rose from {before.size_limit} to {now.size_limit}'
    for prefix in sorted(set(now.exclude) - set(before.exclude)):
        yield 'file-size', f'exclude gained {prefix}'
    for suffix in sorted(set(before.size_extensions) - set(now.size_extensions)):
        yield 'file-size', f'size_extensions dropped {suffix}'
    for name, rule_id in (('size_baseline', 'file-size'), ('history', 'guard-history'), ('change_ref', 'guard-history')):
        if getattr(now, name) != getattr(before, name):
            yield rule_id, f'{name} changed'
    for rule_id, where in sorted(before.enforced_elsewhere.items()):
        if rule_id not in now.enforced_elsewhere:
            yield rule_id, f'{rule_id} left enforced_elsewhere'
        elif now.enforced_elsewhere[rule_id] != where:
            yield rule_id, f'{rule_id} moved from {where[0]} to {now.enforced_elsewhere[rule_id][0]}'
    if now.test_command != before.test_command:  # null (not set up) and [] (no product tests) differ too
        yield 'guard-config', 'test_command changed (runtime rules and the product tests run through it)'


def records(text, rule_id, change_ref):
    """The parsed valid Changed records in one rule's entry: (change, date, reason with spaces collapsed)."""
    parsed = parse(text) if text is not None else None
    if parsed is None:
        return []
    for section in parsed[0].values():
        if rule_id in section:
            return valid_changes(section[rule_id][2], change_ref)
    return []


def recorded(before, now):
    """Whether `now` holds a new decision: a record whose change and whose (date, reason) are both new.

    Rewording, reformatting, duplicating or renaming the reference of an old record is not a new decision.
    """
    changes = {change for change, _, _ in before}
    reasons = {(day, reason) for _, day, reason in before}
    return any(change not in changes and (day, reason) not in reasons for change, day, reason in set(now))


def checked(context):
    if not context.base:
        return
    where = context.root / CONFIG_FILE
    try:
        before = base_config(context)
    except ValueError as error:
        yield where, 1, f'cannot read the base settings: {error}'
        return
    if before is None:
        return
    history_now = context.root / context.config.history
    now_text = read(history_now) if history_now.is_file() else None
    base_text = text_at_base(context, base_path(context, 'history'))
    for rule_id, what in loosened(before[0], context.config):
        # Each revision's records are read with that revision's own change_ref.
        if not recorded(records(base_text, rule_id, before[0].change_ref),
                        records(now_text, rule_id, context.config.change_ref)):
            yield where, 1, (f'{what}: loosening a guard needs a new "- **Changed:** <change>, <date>, <why>" line '
                             f'in the {rule_id} history entry')


RULES = (
    Rule('guard-config', 'repo', 'guard configuration loosened without a recorded reason', checked),
)
