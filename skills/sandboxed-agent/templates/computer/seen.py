"""Checks an agent's result against what its browser really showed. Nothing the agent wrote is trusted."""
import re
from pathlib import Path

MARKS = re.compile(r'‹[^›]*›')


def letters(text):
    """Text reduced to letters and digits, so spacing, punctuation and control marks do not matter."""
    return ''.join(char for char in MARKS.sub('', text).casefold() if char.isalnum())


class Seen:
    """What was on screen: `links`, and whether some words were there."""

    def __init__(self, pages):
        self.pages = [({page['url'].split('#')[0], *(link for link in page['links'] if isinstance(link, str))}, letters(str(page['plain'])))
                      for page in pages]
        self.links = {link for links, _ in self.pages for link in links}

    def text(self, words, url=None):
        """Whether the words were on screen; with `url`, on that page or on one that links to it."""
        words = letters(words)
        return bool(words) and any(words in text for links, text in self.pages if url is None or url.split('#')[0] in links)


def from_files(*paths):
    """The same check for an agent that read files instead of pages."""
    return Seen([{'url': str(path), 'links': [], 'plain': Path(path).read_text(encoding='utf-8')} for path in paths])


def check(result, pages):
    """Keep the items whose quote was on screen at their address, or next to a link to it. Returns (items, dropped)."""
    seen, items, dropped = Seen(pages), [], []
    rows = result.get('items')
    for item in rows if isinstance(rows, list) else []:
        url, quote = (item.get('url'), item.get('quote')) if isinstance(item, dict) else (None, None)
        if not isinstance(url, str) or url.split('#')[0] not in seen.links:
            dropped.append({'item': item, 'reason': 'its address was not on screen'})
        elif not isinstance(quote, str) or not seen.text(quote, url):
            dropped.append({'item': item, 'reason': 'its quote was not on screen at that address'})
        else:
            items.append(item)
    return items, dropped
