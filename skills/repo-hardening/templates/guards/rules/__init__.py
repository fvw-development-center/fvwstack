"""The registry: every rule the runner checks. Add a module's RULES here when you add one.

Pattern rules are declared in guards/config.json, not here. To drop a kit rule, remove it here, move its HISTORY.md entry to Retired, and delete its module and
its check in guards/checks/ in the same change.
"""
from . import generated, history, layout, links, patterns, settings, size, skills

RULES = (size.RULES + links.RULES + layout.RULES + skills.RULES + generated.RULES + history.RULES
         + settings.RULES)


def registry(config=None):
    """The kit's rules, plus one rule for each pattern in the configuration."""
    rules = RULES + (patterns.rules_for(config) if config is not None else ())
    ids = [rule.id for rule in rules]
    duplicates = sorted({rule_id for rule_id in ids if ids.count(rule_id) > 1})
    if duplicates:
        raise ValueError(f"rule ids registered twice: {', '.join(duplicates)}")
    return rules
