import unittest

from rules.history import RULES
from tests.support import Repository, breaches

RULE = RULES[0]


def entry(rule_id, scope='code', retired=None, **fields):
    values = dict(Scope=scope, Added='#3, 2026-01-02', Prevents='a pattern.', Incident='what happened.',
                  Comply='what to do.')
    values.update(fields)
    if retired:
        values['Retired'] = retired
    return f'### {rule_id}\n' + ''.join(f'- **{k}:** {v}\n' for k, v in values.items() if v is not None) + '\n'


def history(active=(), retired=()):
    return '# Guard history\n\n## Active\n\n' + ''.join(active) + '## Retired\n\n' + ''.join(retired)


class HistoryTest(unittest.TestCase):
    def found(self, text, rule_ids=('a',), base_text=None, **config):
        repository = Repository({'guards/HISTORY.md': base_text if base_text is not None else text})
        self.addCleanup(repository.close)
        base = None
        if base_text is not None:
            base = repository.commit()
            repository.write({'guards/HISTORY.md': text})
        return [(line, message) for _, line, message in breaches(RULE, repository.context(base, rule_ids, **config))]

    def test_complete_entries_for_each_rule_are_accepted(self):
        text = history([entry('a')], [entry('old', retired='#9, 2026-02-03, replaced by a.')])
        self.assertEqual(self.found(text), [])

    def test_placeholders_bad_scope_and_missing_fields_are_refused(self):
        text = history([entry('a', scope='lint', Added='#PR, YYYY-MM-DD', Incident='<what happened>', Comply=None)])
        self.assertEqual(sorted(message for _, message in self.found(text)), sorted([
            'a: fill in **Added:**', 'a: fill in **Incident:**', 'a: fill in **Comply:**',
            'a: Scope is one of code, tests, docs, repo, runtime']))

    def test_rules_and_entries_must_match_and_appear_once(self):
        text = history([entry('a'), entry('stale')], [entry('a', retired='#9, 2026-02-03, gone.')])
        self.assertEqual(sorted(message for _, message in self.found(text, rule_ids=('a', 'b'))), [
            'a has more than one entry: keep one, in Active or Retired',
            'b has no Active entry: add one (or move it back from Retired)',
            'stale is Active but no rule enforces it: register it, name it in config.enforced_elsewhere, '
            'or move it to Retired'])

    def test_a_retired_entry_needs_its_reason(self):
        text = history([entry('a')], [entry('old', retired='#9, 2026-02-03')])
        self.assertEqual([message for _, message in self.found(text)],
                         ['old: Retired gives the reason after the PR and date'])

    def test_rules_enforced_elsewhere_need_an_entry_and_a_config_that_names_them(self):
        text = history([entry('a'), entry('no-sleep', scope='tests')])
        self.assertEqual([message for _, message in self.found(text, enforced_elsewhere={'no-sleep': 'eslint.config.js'})],
                         ['no-sleep is said to be enforced in eslint.config.js, which does not name it: fix config.py'])

    def test_against_the_base_entries_may_retire_but_never_disappear(self):
        before = history([entry('a'), entry('b')])
        retired = history([entry('a')], [entry('b', retired='#9, 2026-02-03, superseded.')])
        self.assertEqual(self.found(retired, base_text=before), [])
        self.assertEqual([message for _, message in self.found(history([entry('a')]), base_text=before)],
                         ['b was deleted from the history: entries are never deleted; move it to Retired'])


if __name__ == '__main__':
    unittest.main()
