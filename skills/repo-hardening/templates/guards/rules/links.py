"""relative-links-resolve: relative Markdown links and their section anchors point at something real.

Dependency-free subset of CommonMark, chosen to have no false positives on ordinary docs:
- Checked: inline links and images (with titles, <angle> destinations, balanced parentheses),
  reference definitions, percent-encoded paths, queries, repository-absolute paths (/x), anchors
  in Markdown targets (GitHub heading slugs, explicit id/name anchors).
- Skipped: fenced code (any length of ` or ~), indented code blocks, code spans, URLs with a scheme,
  HTML links, links that span lines, and anchors into non-Markdown files (#L10).
If the repository already runs a Markdown link checker, enforce links with it through command_rule.
"""
import os
import re
from pathlib import Path
from urllib.parse import unquote

from .kit import Rule, owned_files

MARKDOWN = frozenset(('.md', '.markdown'))
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
LIST_ITEM = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s')
HEADING = re.compile(r'^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$')
SETEXT = re.compile(r'^ {0,3}(=+|-+)\s*$')
DEFINITION = re.compile(r'^ {0,3}\[[^\]]+\]:\s*(<[^>\n]*>|\S+)')
CODE_SPAN = re.compile(r'(`+)(?:.+?)(?<!`)\1(?!`)')
SCHEME = re.compile(r'^[A-Za-z][A-Za-z0-9+.-]*:')
EXPLICIT_ANCHOR = re.compile(r'''<a\s[^>]*?\b(?:id|name)\s*=\s*["']([^"']+)["']|\bid\s*=\s*["']([^"']+)["']''')


def prose(text):
    """(line number, line) outside fenced and indented code, with code spans blanked."""
    fence = None
    previous_blank, in_indented, in_list = True, False, False
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            closing = FENCE.match(line)
            if closing and closing[1][0] == fence[0] and len(closing[1]) >= len(fence) and not closing[2].strip():
                fence = None
            continue
        opening = FENCE.match(line)
        if opening and not (opening[1][0] == '`' and '`' in opening[2]):
            fence = opening[1]
            continue
        blank = not line.strip()
        indented = line.startswith(('    ', '\t'))
        in_indented = indented and not blank and (in_indented or (previous_blank and not in_list))
        if LIST_ITEM.match(line):
            in_list = True
        elif not blank and not indented:
            in_list = False
        previous_blank = blank
        if not in_indented and not blank:
            yield number, CODE_SPAN.sub(lambda m: ' ' * len(m[0]), line)


def destinations(line):
    """Each inline link or image destination in one line of prose."""
    start = 0
    while True:
        at = line.find('](', start)
        if at < 0:
            return
        i = at + 2
        while i < len(line) and line[i] == ' ':
            i += 1
        if line.startswith('<', i):
            end = line.find('>', i)
            if end < 0:
                return
            yield line[i + 1:end]
            start = end
            continue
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
        yield line[i:j]
        start = max(j, at + 2)


def slug(text):
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text).replace('`', '')
    text = re.sub(r'(?<!\w)[*_]+|[*_]+(?!\w)', '', text).strip().lower()
    return re.sub(r'\s', '-', re.sub(r'[^\w\- ]', '', text))


def anchors(path):
    found, counts = set(), {}
    text = path.read_text(errors='replace')
    raw = text.splitlines()
    for number, _ in prose(text):
        line = raw[number - 1]
        heading = HEADING.match(line)
        title = heading[2] if heading else None
        if not title and number < len(raw) and SETEXT.match(raw[number]) and not LIST_ITEM.match(line):
            title = line.strip()
        if title:
            base = slug(title)
            n = counts.get(base, 0)
            counts[base] = n + 1
            found.add(base if n == 0 else f'{base}-{n}')
        for match in EXPLICIT_ANCHOR.finditer(line):
            found.add((match[1] or match[2]).lower())
    return found


def resolve(context, source, target):
    """None when the target is fine, else the problem."""
    if not target or target.startswith('//') or SCHEME.match(target):
        return None
    target, _, fragment = target.partition('#')
    target = target.partition('?')[0]
    path = unquote(target)
    root = os.path.abspath(context.root)
    if path:
        base = root if path.startswith('/') else os.path.dirname(os.path.abspath(source))
        resolved = os.path.normpath(os.path.join(base, path.lstrip('/')))
        if os.path.commonpath((root, resolved)) != root:
            return f'link to {target} leaves the repository: link to a URL instead'
        if not os.path.exists(resolved):
            return f'link to {target}, which does not exist: fix or remove it'
    else:
        resolved = os.path.abspath(source)
    if fragment and Path(resolved).suffix.lower() in MARKDOWN and os.path.isfile(resolved):
        if unquote(fragment).lower() not in anchors(Path(resolved)):
            return f'link to section #{fragment}, which {target or "this file"} does not have: fix the anchor'
    return None


def broken_links(context):
    for path in owned_files(context, MARKDOWN):
        for number, line in prose(path.read_text(errors='replace')):
            definition = DEFINITION.match(line)
            targets = [definition[1].strip('<>')] if definition else list(destinations(line))
            for target in targets:
                problem = resolve(context, path, target)
                if problem:
                    yield path, number, problem


RULES = (
    Rule('relative-links-resolve', 'docs', 'relative Markdown links and anchors that point at nothing', broken_links),
)
