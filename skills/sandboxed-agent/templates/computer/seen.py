"""Checks an agent's result against what its browser really showed. Nothing the agent wrote is trusted."""
import re

MARKS = re.compile(r'‹[^›]*›')


def letters(text):
    """Text reduced to letters and digits, so spacing, punctuation and control marks do not matter."""
    return ''.join(char for char in MARKS.sub('', text).casefold() if char.isalnum())


class Seen:
    def __init__(self, pages):
        self.pages = pages
        self.links = {link for page in pages for link in page['links']} | {page['url'].split('#')[0] for page in pages}
        self.texts = [letters(page['plain']) for page in pages]

    def text(self, text):
        return any(letters(text) in page for page in self.texts)


def check(result, pages):
    """Keep the items whose address and quote were on screen. Returns (items, dropped)."""
    seen, items, dropped = Seen(pages), [], []
    for item in result.get('items') or []:
        url, quote = (item.get('url'), item.get('quote')) if isinstance(item, dict) else (None, None)
        if not isinstance(url, str) or url.split('#')[0] not in seen.links:
            dropped.append({'item': item, 'reason': 'its address was not on screen'})
        elif not isinstance(quote, str) or not letters(quote) or not seen.text(quote):
            dropped.append({'item': item, 'reason': 'its quote was not on screen'})
        else:
            items.append(item)
    return items, dropped
