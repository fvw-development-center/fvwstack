import unittest

from checks.check_history import entry, history
from checks.support import Repository, breaches
from rules.settings import RULES

RULE = RULES[0]


def config_source():
    """A base guards/config.py shaped like the kit's."""
    return ('from dataclasses import dataclass, field\nfrom typing import Mapping, Tuple\n\n'
            '@dataclass(frozen=True)\nclass Config:\n    test_command = ()\n    exclude: Tuple[str, ...] = ()\n'
            '    size_limit: int = 500\n    size_extensions = frozenset(("." + "py", "." + "ts"))\n'
            "    size_baseline: str = 'guards/size-baseline.json'\n    history: str = 'guards/HISTORY.md'\n"
            "    change_ref: str = '#\\\\d+'\n"
            '    enforced_elsewhere: Mapping = field(default_factory=dict)\n\nCONFIG = Config()\n')


class GuardConfigTest(unittest.TestCase):
    def found(self, now, history_now, history_before=None, base_config=True):
        before_history = history_before or history([entry('file-size')])
        files = {'guards/HISTORY.md': before_history}
        if base_config:
            files['guards/config.py'] = config_source()
        repository = Repository(files)
        self.addCleanup(repository.close)
        base = repository.commit()
        repository.write({'guards/HISTORY.md': history_now})
        defaults = dict(size_extensions=frozenset(('.py', '.ts')), change_ref=r'#\d+', test_command=())
        defaults.update(now)
        return [m for _, _, m in breaches(RULE, repository.context(base, **defaults))]

    def test_loosening_without_a_recorded_change_is_refused(self):
        self.assertEqual(sorted(self.found(dict(size_limit=5000, exclude=('src/',), size_extensions=frozenset(('.py',))),
                                           history([entry('file-size')]))), [
            'exclude gained src/: loosening a guard needs a new "- **Changed:** <change>, <date>, <why>" line in the '
            'file-size history entry',
            'size_extensions dropped .ts: loosening a guard needs a new "- **Changed:** <change>, <date>, <why>" line '
            'in the file-size history entry',
            'size_limit rose from 500 to 5000: loosening a guard needs a new "- **Changed:** <change>, <date>, <why>" '
            'line in the file-size history entry'])

    def test_a_recorded_loosening_and_any_tightening_are_accepted(self):
        recorded = history([entry('file-size', Changed='#7, 2026-02-01, generated code moved to src/gen.')])
        self.assertEqual(self.found(dict(exclude=('src/gen/',)), recorded), [])
        self.assertEqual(self.found(dict(size_limit=300), history([entry('file-size')])), [])

    def test_nothing_is_compared_when_the_base_has_no_configuration(self):
        self.assertEqual(self.found(dict(size_limit=5000), history([entry('file-size')]), base_config=False), [])


if __name__ == '__main__':
    unittest.main()
