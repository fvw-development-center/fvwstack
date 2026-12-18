"""Adopt the kit here: every value a repository is expected to set.

The kit is Python, the repository need not be. Rules read files as bytes or
text, or run the repository's own tools (see rules/kit.py: command_rule).
With --base, the guard-config rule refuses loosening any value below unless
HISTORY.md records the change (see HISTORY.md).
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
# How a history entry names the change that added or retired a rule: a GitHub PR (#12), a GitLab
# merge request (!12), a commit, a tracker id (ABC-12), or local-<name> where there is no hosting.
CHANGE_REF = r'(?:#\d+|!\d+|[0-9a-f]{7,40}|[A-Z][A-Z0-9]+-\d+|local-[A-Za-z0-9][\w.-]*)'


@dataclass(frozen=True)
class Config:
    # The repository's own test command, run from its root after the guards and the kit's checks,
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
    change_ref: str = CHANGE_REF
    # Rules recorded in HISTORY.md but run by something other than this command:
    # rule id -> (where it runs, the file that configures it). Where it runs is 'test_command' (a
    # test-runner hook the product tests load) or 'ci:<job name>' (a separate required CI job). The
    # file must name the rule id. This is a reference, not proof: prove each such rule with a
    # failing fixture through its real path (references/guards.md).
    enforced_elsewhere: Mapping[str, Tuple[str, str]] = field(default_factory=dict)


CONFIG = Config()
