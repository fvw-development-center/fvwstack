"""Pattern rules: text a repository allows only in the files that own it, declared in guards/config.json.

Each entry of `patterns` is a rule of its own, with its own id and HISTORY.md entry: a regular
expression, the files it applies to, the files allowed to contain it (its owners), and what to do
instead. Matching is line by line and lexical: comments and strings count too. Where the language's
linter has the same rule, use it through command_rule instead.
"""
import re

from .kit import Rule, glob, owned_files, read, relative


def rule(pattern):
    expression = re.compile(pattern.pattern)
    files = [glob(item) for item in pattern.files]
    owners = [glob(item) for item in pattern.owners]
    hint = f" Allowed only in {', '.join(pattern.owners)}." if pattern.owners else ''

    def checked(context):
        for path in owned_files(context):
            rel = relative(context.root, path)
            if not any(item.match(rel) for item in files) or any(item.match(rel) for item in owners):
                continue
            raw = path.read_bytes()
            if b'\0' in raw[:8192]:
                continue  # binary
            for number, line in enumerate(read(path).split('\n'), 1):
                if expression.search(line):
                    yield path, number, pattern.message + hint

    return Rule(pattern.id, pattern.scope, f'text matching {pattern.pattern} outside its owners', checked)


def rules_for(config):
    return tuple(rule(pattern) for pattern in config.patterns)


RULES = ()  # pattern rules come from the configuration: see rules_for
