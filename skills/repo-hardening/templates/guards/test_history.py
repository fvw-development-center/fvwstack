"""Every rule in rules.py has an entry under Active in HISTORY.md, and every Active entry has a rule."""
from pathlib import Path
import re
import sys
import unittest

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

from rules import RULES  # noqa: E402


def active_entries(text):
    active = text.split('\n## Active', 1)[1].split('\n## Retired', 1)[0]
    return re.findall(r'^### (\S+)\s*$', active, re.MULTILINE)


class HistoryTest(unittest.TestCase):
    def test_rules_and_active_entries_match(self):
        entries = active_entries((KIT / 'HISTORY.md').read_text())
        self.assertEqual(len(entries), len(set(entries)), 'an Active entry appears twice')
        rules = {rule.id for rule in RULES}
        self.assertEqual(set(entries) - rules, set(), 'Active entries without a rule: retire them or add the rule')
        self.assertEqual(rules - set(entries), set(), 'rules without an Active entry in HISTORY.md')


if __name__ == '__main__':
    unittest.main()
