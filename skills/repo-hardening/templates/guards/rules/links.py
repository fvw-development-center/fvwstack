"""relative-links-resolve: relative Markdown links and their section anchors point at something real.

A dependency-free subset of CommonMark and GitHub rendering, chosen to refuse no valid link in
ordinary docs. If the repository already runs a renderer-aware link checker, enforce links with it
through command_rule instead and retire this rule.

Checked: inline links and images (titles, <angle> destinations, balanced parentheses, backslash
escapes), reference definitions, percent-encoded paths, queries, repository-absolute paths (/x),
and anchors in Markdown targets (GitHub heading slugs with collision suffixes, id/name attributes).
A target must be a file or folder the repository holds (tracked, or untracked and not ignored,
including excluded vendored paths) and stay inside it after resolving symlinks.

Skipped: fenced code (any length of ` or ~, also inside block quotes), indented code blocks, code
spans (also across lines of one paragraph or list item), HTML comments, URLs with a scheme, HTML links,
reference-style uses ([text][ref]; their definitions are checked), links split across lines, and
anchors into non-Markdown files (#L10). Not modelled: list-item fences indented four or more spaces,
anchors produced by HTML headings, and raw HTML blocks.
"""
import os
import re
from pathlib import Path
from urllib.parse import unquote

from .kit import Rule, owned_files, read, relative

MARKDOWN = frozenset(('.md', '.markdown'))
QUOTE = re.compile(r'^ {0,3}(?:> ?)+')
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
LIST_ITEM = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s')
HEADING = re.compile(r'^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$')
SETEXT = re.compile(r'^ {0,3}(=+|-+)\s*$')
DEFINITION = re.compile(r'^ {0,3}\[(?:[^\]\\]|\\.)+\]:\s*(<[^>\n]*>|\S+)')
CODE_SPAN = re.compile(r'(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)', re.DOTALL)
SCHEME = re.compile(r'^[A-Za-z][A-Za-z0-9+.-]*:')
EXPLICIT_ANCHOR = re.compile(r'''<[A-Za-z][^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']''')


def _blank(match):
    return re.sub(r'[^\n]', ' ', match[0])


HEADING_LINE = re.compile(r'^ {0,3}#{1,6}(?:\s|$)')
BLOCK_START = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s|^ {0,3}#{1,6}(?:\s|$)|^\s*\|')


def _without_comments(text, comment):
    """(text with HTML comments blanked, whether a comment is still open at its end)."""
    kept, rest = '', text
    while rest:
        if comment:
            end = rest.find('-->')
            if end < 0:
                kept, rest = kept + re.sub(r'[^\n]', ' ', rest), ''
            else:
                kept += re.sub(r'[^\n]', ' ', rest[:end + 3])
                rest, comment = rest[end + 3:], False
        else:
            start = rest.find('<!--')
            if start < 0:
                kept, rest = kept + rest, ''
            else:
                kept += rest[:start] + '    '
                rest, comment = rest[start + 4:], True
    return kept, comment


def prose(text):
    """(line number, line) outside code blocks and HTML comments, with code spans blanked.

    Lines are grouped into inline blocks: a paragraph ends at a blank line, a list item, a table row,
    a change of quote depth or a code block, and a heading is a block of its own. Code spans are
    blanked over the whole block first, so a <!-- inside inline code (even across lines) is text;
    comments are then removed, and may run on across blocks. Inside an open comment, fences and
    indented lines are comment text, not code.
    """
    paragraph, state = [], {'comment': False}

    def flush():
        joined = CODE_SPAN.sub(_blank, '\n'.join(line for _, line in paragraph))
        joined, state['comment'] = _without_comments(joined, state['comment'])
        for (number, _), line in zip(paragraph, joined.split('\n')):
            if line.strip():
                yield number, line
        paragraph.clear()

    fence, depth = None, 0
    previous_blank, in_indented, in_list = True, False, False
    for number, raw in enumerate(text.split('\n'), 1):
        quote = QUOTE.match(raw)
        quote_depth = quote[0].count('>') if quote else 0
        line = raw[quote.end():] if quote else raw
        if fence:
            closing = FENCE.match(line)
            if closing and closing[1][0] == fence[0] and len(closing[1]) >= len(fence) and not closing[2].strip():
                fence = None
            continue
        blank = not line.strip()
        if blank or quote_depth != depth or BLOCK_START.match(line):
            yield from flush()
        depth = quote_depth
        opening = FENCE.match(line)
        if opening and not (opening[1][0] == '`' and '`' in opening[2]):
            yield from flush()
            if not state['comment']:
                fence = opening[1]
                previous_blank = in_indented = False
                continue
        indented = line.startswith(('    ', '\t'))
        in_indented = (indented and not blank and not state['comment']
                       and (in_indented or (previous_blank and not in_list)))
        if LIST_ITEM.match(line):
            in_list = True
        elif not blank and not indented:
            in_list = False
        previous_blank = blank
        if in_indented:
            continue
        if not blank:
            paragraph.append((number, line))
        if HEADING_LINE.match(line):
            yield from flush()
    yield from flush()


def destinations(line):
    """Each inline link or image destination in one line of prose: an unescaped [..] followed by (."""
    opens, i = [], 0
    while i < len(line):
        char = line[i]
        if char == '\\':
            i += 2
            continue
        if char == '[':
            opens.append(i)
        elif char == ']' and opens:
            opens.pop()
            if line.startswith('(', i + 1):
                destination, i = _destination(line, i + 2)
                if destination is not None:
                    yield destination
                continue
        i += 1


def _destination(line, i):
    while i < len(line) and line[i] == ' ':
        i += 1
    if line.startswith('<', i):
        end = line.find('>', i)
        return (None, i) if end < 0 else (line[i + 1:end], end + 1)
    depth, j = 0, i
    while j < len(line) and not line[j].isspace():
        if line[j] == '\\':
            j += 2
            continue
        if line[j] == '(':
            depth += 1
        elif line[j] == ')':
            if depth == 0:
                break
            depth -= 1
        j += 1
    return line[i:j], j


def slug(title):
    """GitHub's heading id: rendered text, lowercased, punctuation dropped, spaces to hyphens."""
    codes = []

    def keep(match):
        codes.append(match[2])
        return f'\0{len(codes) - 1}\0'

    text = CODE_SPAN.sub(keep, title)
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'(?<![\w\\])[*_]+|[*_]+(?![\w])', '', text)
    text = re.sub(r'\0(\d+)\0', lambda m: codes[int(m[1])], text).strip().lower()
    return re.sub(r'\s', '-', re.sub(r'[^\w\- ]', '', text))


def anchors(path):
    found = set()
    raw = read(path).split('\n')
    lines = dict(prose('\n'.join(raw)))
    for number, line in lines.items():
        heading = HEADING.match(QUOTE.sub('', raw[number - 1]))
        title = heading[2] if heading else None
        if not title and number < len(raw) and SETEXT.match(raw[number]) and not LIST_ITEM.match(line):
            title = QUOTE.sub('', raw[number - 1]).strip()
        if title:
            base, candidate, n = slug(title), slug(title), 0
            while candidate in found:
                n += 1
                candidate = f'{base}-{n}'
            found.add(candidate)
        for match in EXPLICIT_ANCHOR.finditer(line):
            found.add(match[1].lower())
    return found


class Targets:
    """What a link may point at: files the repository owns, and folders holding them."""

    def __init__(self, context):
        self.root = os.path.realpath(context.root)
        self.files = {relative(context.root, path) for path in owned_files(context, honor_exclude=False)}
        self.folders = {'.'} | {os.path.dirname(rel) or '.' for rel in self.files}
        for rel in list(self.folders):
            while rel not in ('', '.'):
                rel = os.path.dirname(rel) or '.'
                self.folders.add(rel)

    def owned(self, resolved):
        real = os.path.realpath(resolved)
        if os.path.commonpath((self.root, real)) != self.root:
            return None
        rel = Path(os.path.relpath(real, self.root)).as_posix()
        return rel if rel in self.files or rel in self.folders else None


ESCAPED = re.compile(r'\\([!-/:-@\[-`{-~])')


def resolve(context, targets, source, target):
    """None when the target is fine, else the problem."""
    target = ESCAPED.sub(r'\1', target)  # CommonMark backslash escapes, e.g. guide\(v2\).md
    if not target or target.startswith('//') or SCHEME.match(target):
        return None
    target, _, fragment = target.partition('#')
    path = unquote(target.partition('?')[0])
    root = os.path.abspath(context.root)
    if path:
        base = root if path.startswith('/') else os.path.dirname(os.path.abspath(source))
        resolved = os.path.normpath(os.path.join(base, path.lstrip('/')))
        if os.path.commonpath((root, resolved)) != root:
            return f'link to {target} leaves the repository: link to a URL instead'
        if not os.path.exists(resolved):
            return f'link to {target}, which does not exist: fix or remove it'
        if targets.owned(resolved) is None:
            return f'link to {target}, which the repository does not hold (ignored, or outside it): fix or remove it'
    else:
        resolved = os.path.abspath(source)
    if fragment and Path(resolved).suffix.lower() in MARKDOWN and os.path.isfile(resolved):
        if unquote(fragment).lower() not in anchors(Path(resolved)):
            return f'link to section #{fragment}, which {target or "this file"} does not have: fix the anchor'
    return None


def broken_links(context):
    targets = Targets(context)
    for path in owned_files(context, MARKDOWN):
        for number, line in prose(read(path)):
            definition = DEFINITION.match(line)
            found = [definition[1].strip('<>')] if definition else list(destinations(line))
            for target in found:
                problem = resolve(context, targets, path, target)
                if problem:
                    yield path, number, problem


RULES = (
    Rule('relative-links-resolve', 'docs', 'relative Markdown links and anchors that point at nothing', broken_links),
)
