import unittest

from rules.links import RULES
from tests.support import Repository, breaches

RULE = RULES[0]
TARGETS = {
    'docs/guide.md': ('# Guide\n\n## Set up the `CLI` *fast*\n\nText\n\nOther title\n-----------\n\n'
                      '## Set up the `CLI` *fast*\n\n<a id="custom-anchor"></a>\n'),
    'docs/space name.md': '# Space\n',
    'docs/p(a).md': '# Parens\n',
    'src/main.go': 'package main\n',
}


class LinksTest(unittest.TestCase):
    def found(self, readme):
        repository = Repository(dict(TARGETS, **{'README.md': readme}))
        self.addCleanup(repository.close)
        return [(line, message) for _, line, message in breaches(RULE, repository.context())]

    def test_valid_links_are_accepted(self):
        readme = '\n'.join((
            '[a](docs/guide.md) [b](docs/space%20name.md) [c](<docs/space name.md>) [d](docs/p(a).md)',
            '[e](docs/guide.md?raw=1) [f](HTTPS://example.com/x) [g](mailto:x@y.z) [h](//cdn.example/x)',
            '[i](docs/guide.md#set-up-the-cli-fast) [j](docs/guide.md#set-up-the-cli-fast-1) [k](docs/guide.md#other-title)',
            '[l](docs/guide.md#custom-anchor) [m](src/main.go#L1) [n](/docs/guide.md "Title") ![o](docs/)',
            '[p](#top) and `[q](missing.md)` and ``[r](`missing.md`)``',
            '', '# Top', '', '[def]: docs/guide.md#guide',
        ))
        self.assertEqual(self.found(readme), [])

    def test_code_is_skipped_by_fence_length_and_indentation(self):
        readme = '````md\n```\n[x](missing-1.md)\n```\n````\n\n    [y](missing-2.md)\n\n~~~\n[z](missing-3.md)\n~~~\n'
        self.assertEqual(self.found(readme), [])

    def test_broken_links_are_refused(self):
        readme = '\n'.join((
            '[a](gone.md "Title")',
            '[b](docs/guide.md#no-such-section)',
            '[c](#nowhere)',
            '[d]: docs/missing.md',
            '- item',
            '',
            '    - nested [e](also-gone.md)',
            '````',
            '```',
            '````',
            '[f](after-fence.md)',
            '[g](../outside.md)',
        ))
        self.assertEqual(self.found(readme), [
            (1, 'link to gone.md, which does not exist: fix or remove it'),
            (2, 'link to section #no-such-section, which docs/guide.md does not have: fix the anchor'),
            (3, 'link to section #nowhere, which this file does not have: fix the anchor'),
            (4, 'link to docs/missing.md, which does not exist: fix or remove it'),
            (7, 'link to also-gone.md, which does not exist: fix or remove it'),
            (11, 'link to after-fence.md, which does not exist: fix or remove it'),
            (12, 'link to ../outside.md leaves the repository: link to a URL instead'),
        ])


if __name__ == '__main__':
    unittest.main()
