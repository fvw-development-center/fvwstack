"""Adopt the kit here: every value a repository is expected to set.

The kit is Python, the repository need not be. Rules read files as bytes or
text, or run the repository's own tools (see rules/kit.py: command_rule).
"""
from dataclasses import dataclass, field
from typing import Mapping, Optional, Tuple

# Source files the size rule counts. Add the repository's languages; remove what it does not own.
SOURCE_EXTENSIONS = frozenset((
    '.py', '.pyi', '.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.mts', '.cts', '.vue', '.svelte',
    '.go', '.rs', '.java', '.kt', '.kts', '.scala', '.groovy', '.cs', '.fs', '.vb', '.swift', '.m', '.mm',
    '.c', '.h', '.cc', '.cpp', '.cxx', '.hh', '.hpp', '.rb', '.php', '.ex', '.exs', '.erl', '.clj',
    '.dart', '.lua', '.r', '.jl', '.sh', '.bash', '.zsh', '.ps1', '.sql',
))
SCOPES = ('code', 'tests', 'docs', 'repo', 'runtime')


@dataclass(frozen=True)
class Config:
    # The repository's own test command, run from its root after the guards and the kit's tests,
    # e.g. ('npm', 'test'), ('go', 'test', './...'), ('cargo', 'test'), ('python3', '-m', 'pytest').
    # None stops the runner until it is set; () runs no product tests (say why in a comment).
    test_command: Optional[Tuple[str, ...]] = None
    # Path prefixes the repository does not own (vendored or generated code), relative to the root.
    # Files ignored by Git are never checked; untracked files that are not ignored are.
    exclude: Tuple[str, ...] = ()
    # Lines a source file may hold. Choose it from the repository's own distribution and record why
    # in HISTORY.md; 500 suited a codebase whose median file held about 130 lines.
    size_limit: int = 500
    size_extensions: frozenset = SOURCE_EXTENSIONS
    size_baseline: str = 'guards/size-baseline.json'
    history: str = 'guards/HISTORY.md'
    # Rules recorded in HISTORY.md but enforced by another tool (a linter, a test-runner hook):
    # rule id -> the file that configures it. That file must exist and name the rule id.
    enforced_elsewhere: Mapping[str, str] = field(default_factory=dict)


CONFIG = Config()
