"""The registry: every rule the runner checks. Add a module's RULES here when you add one.

To drop a kit rule, remove it here, move its HISTORY.md entry to Retired, and delete its module and
its check in guards/checks/ in the same change.
"""
from . import history, links, settings, size

RULES = size.RULES + links.RULES + history.RULES + settings.RULES


def registry():
    ids = [rule.id for rule in RULES]
    duplicates = sorted({rule_id for rule_id in ids if ids.count(rule_id) > 1})
    if duplicates:
        raise ValueError(f"rule ids registered twice: {', '.join(duplicates)}")
    return RULES
