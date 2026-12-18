"""agent-skills-discoverable: every skill for agents working here is complete and visible to each harness.

Skills live in `skills_folder` (default .agent/skills), one folder each, with a SKILL.md whose front
matter gives `name:` (the folder's name) and a `description:`. Each folder in `skill_harnesses`
(e.g. .claude/skills, .omp/skills) holds a link to every skill and nothing else: no copies, no
stale links, no links outside the skills folder. Links need a checkout with symlinks enabled.
"""
import os
from pathlib import Path
import re

from .kit import Rule, read

FRONT = re.compile(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', re.DOTALL)


def front_matter(text):
    """{key: value} from the SKILL.md front matter's top-level `key: value` lines, or None without one."""
    found = FRONT.match(text)
    if not found:
        return None
    values = {}
    for line in found[1].split('\n'):
        pair = re.match(r'([A-Za-z_][\w-]*):[ \t]*(.*)$', line)
        if pair:
            values[pair[1]] = pair[2].strip().strip('"\'')
    return values


def skills(folder):
    return sorted(entry.name for entry in folder.iterdir()
                  if entry.is_dir() and not entry.is_symlink() and not entry.name.startswith('.'))


def checked(context):
    config = context.config
    folder = context.root / config.skills_folder
    names = skills(folder) if folder.is_dir() else []
    for name in names:
        skill = folder / name / 'SKILL.md'
        if not skill.is_file():
            yield folder / name, 1, f'{config.skills_folder}/{name} has no SKILL.md: add one, or move the folder out'
            continue
        values = front_matter(read(skill))
        if values is None:
            yield skill, 1, 'SKILL.md starts with front matter between --- lines, giving name: and description:'
            continue
        if values.get('name') != name:
            yield skill, 1, f'front matter name: must be {name}, the folder name'
        if not values.get('description'):
            yield skill, 1, 'front matter description: says when to use the skill; harnesses list skills by it'
    real_folder = Path(os.path.realpath(folder))
    for harness in config.skill_harnesses:
        place = context.root / harness
        present = {entry.name: entry for entry in place.iterdir()} if place.is_dir() else {}
        for name in names:
            target = os.path.relpath(folder / name, place)
            entry = present.get(name)
            if entry is None:
                yield place / name, 1, (f'{name} is not linked for this harness: '
                                        f'ln -s {Path(target).as_posix()} {harness}/{name}')
        for entry_name, entry in sorted(present.items()):
            if not entry.is_symlink():
                yield entry, 1, (f'{harness}/{entry_name} is not a link: put the skill in {config.skills_folder}/ '
                                 'and link it here, so every harness sees the same skill')
                continue
            resolved = Path(os.path.realpath(entry))
            if resolved.parent != real_folder or resolved.name not in names or entry_name != resolved.name:
                yield entry, 1, (f'{harness}/{entry_name} is a stale link or points outside {config.skills_folder}/: '
                                 'remove it, or point it at the skill with the same name')


RULES = (
    Rule('agent-skills-discoverable', 'repo', 'skills that are incomplete or that a harness cannot see', checked),
)
