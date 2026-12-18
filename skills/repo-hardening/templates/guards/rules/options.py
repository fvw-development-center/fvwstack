"""The kit's configuration: its defaults, and the adopter's values read from guards/config.json.

The values are data, never code, so the guard-config rule can compare them with the base revision
without running anything from it. Keys starting with "_" are comments. Defaults live here, in kit
code, so the kit's own checks never depend on what the adopter sets.
"""
from dataclasses import dataclass, field, fields
import json
from typing import Mapping, Optional, Tuple

CONFIG_FILE = 'guards/config.json'
# Source files the size rule counts by default.
SOURCE_EXTENSIONS = frozenset((
    '.py', '.pyi', '.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.mts', '.cts', '.vue', '.svelte',
    '.go', '.rs', '.java', '.kt', '.kts', '.scala', '.groovy', '.cs', '.fs', '.vb', '.swift', '.m', '.mm',
    '.c', '.h', '.cc', '.cpp', '.cxx', '.hh', '.hpp', '.rb', '.php', '.ex', '.exs', '.erl', '.clj',
    '.dart', '.lua', '.r', '.jl', '.sh', '.bash', '.zsh', '.ps1', '.sql',
))
SCOPES = ('code', 'tests', 'docs', 'repo', 'runtime')
# How a history entry names a change: a GitHub PR (#12), a GitLab merge request (!12), a commit,
# a tracker id (ABC-12), or local-<name> where there is no hosting or no PR yet.
CHANGE_REF = r'(?:#\d+|!\d+|[0-9a-f]{7,40}|[A-Z][A-Z0-9]+-\d+|local-[A-Za-z0-9][\w.-]*)'


@dataclass(frozen=True)
class Config:
    test_command: Optional[Tuple[str, ...]] = None
    exclude: Tuple[str, ...] = ()
    size_limit: int = 500
    size_extensions: frozenset = SOURCE_EXTENSIONS
    size_baseline: str = 'guards/size-baseline.json'
    history: str = 'guards/HISTORY.md'
    change_ref: str = CHANGE_REF
    enforced_elsewhere: Mapping[str, Tuple[str, str]] = field(default_factory=dict)


def _strings(value, name):
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f'{name} must be a list of non-empty strings')
    return value


def parse(text, where=CONFIG_FILE):
    """(Config, the keys the file sets). Raises ValueError naming the problem."""
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ValueError(f'{where} is not JSON: {error}')
    if not isinstance(data, dict):
        raise ValueError(f'{where} must be a JSON object')
    values = {key: value for key, value in data.items() if not key.startswith('_')}
    known = {item.name for item in fields(Config)}
    unknown = sorted(set(values) - known)
    if unknown:
        raise ValueError(f"{where}: unknown setting(s) {', '.join(unknown)}")
    out = {}
    for key, value in values.items():
        name = f'{where}: {key}'
        if key == 'test_command':
            out[key] = None if value is None else tuple(_strings(value, name))
        elif key == 'exclude':
            out[key] = tuple(_strings(value, name))
        elif key == 'size_extensions':
            out[key] = frozenset(item.lower() for item in _strings(value, name))
        elif key == 'size_limit':
            if type(value) is not int or value < 1:
                raise ValueError(f'{name} must be a positive integer')
            out[key] = value
        elif key == 'enforced_elsewhere':
            if not isinstance(value, dict):
                raise ValueError(f'{name} must map rule ids to [where it runs, file]')
            out[key] = {rule_id: tuple(_strings(pair, f'{name}.{rule_id}')) for rule_id, pair in value.items()}
        else:
            if not isinstance(value, str) or not value:
                raise ValueError(f'{name} must be a non-empty string')
            out[key] = value
    return Config(**out), frozenset(out)
