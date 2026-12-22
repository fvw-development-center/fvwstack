#!/usr/bin/env python3
"""Put the sandboxed-agent kit into an agent's repository and keep it current. Python 3.11+, standard library only.

  new REPO --name NAME --model PROVIDER/MODEL [options]   add computer/, agent.toml and starter files
  check REPO                                              is the setup complete, unedited and current?
  update REPO                                             bring computer/ to this kit's version, as a change to review

Options of new:
  --site HOST          a site the agent may read (repeat); without one it gets no browser
  --login NAME=URL     a sign-in page for the owner's login window (repeat)
  --publish OWNER/REPO GitHub repository that receives the results
  --path REGEX         a file the publishing step may change, as a full-match pattern (repeat)
  --schedule CALENDAR  when it runs, for example "Mon *-*-* 07:00:00 Europe/Madrid" (systemd calendar expression)
  --runner FILE        your own Python runner instead of tasks.json
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1] / 'templates/computer'
RECORD = 'KIT.json'
STARTER = [{'id': 'example'}]
INSTRUCTIONS = '''# {{What this agent does, in one line}}

{{The task: what `/work/task.json` holds, what to look for, where to start and when to stop.}}

## Result

```json
%s
```

{{What each field means, and when `complete` must be false.}}
'''


def files(folder):
    # A link counts as an edit, even to an identical file: updating through it would write somewhere else.
    return {path.relative_to(folder).as_posix(): 'link' if path.is_symlink() else hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob('*'))
            if (path.is_file() or path.is_symlink()) and '__pycache__' not in path.parts and path.name != RECORD}


def version(names):
    return hashlib.sha256(json.dumps(names, sort_keys=True).encode()).hexdigest()[:12]


def record(folder, names):
    (folder / RECORD).write_text(json.dumps({'kit': 'sandboxed-agent', 'version': version(names), 'files': names}, indent=1) + '\n')


def compare(repo):
    """What update would do: (recorded files, {name: action}). An edited file is never replaced."""
    folder = repo / 'computer'
    try:
        before = json.loads((folder / RECORD).read_text())['files']
    except (OSError, ValueError, KeyError):
        sys.exit(f'{folder} was not made by this program: {RECORD} is missing or unreadable')
    here, kit, actions = files(folder), files(KIT), {}
    for name in sorted({*before, *here, *kit}):
        old, mine, new = before.get(name), here.get(name), kit.get(name)
        if mine == new:
            continue
        if mine == old:
            actions[name] = 'replace' if new else 'remove'
        else:
            actions[name] = 'edited' if new == old else 'conflict'
    return before, actions


def quoted(values):
    return json.dumps(list(values), ensure_ascii=False)


def new(args):
    repo = args.repo.resolve()
    if not repo.is_dir():
        sys.exit(f'{repo} is not a folder')
    taken = [name for name in ('computer', 'agent.toml') if (repo / name).exists()]
    if taken:
        sys.exit(f"{repo} already has {' and '.join(taken)}; use check or update")
    if (args.login or args.path) and not (args.site if args.login else args.publish):
        sys.exit('--login needs --site, and --path needs --publish')
    if args.publish and not args.path:
        sys.exit('--publish needs at least one --path')
    logins = [entry.partition('=') for entry in args.login]
    for name, _, url in logins:
        if not re.fullmatch(r'[a-z0-9_-]+', name) or not url.startswith('https://'):
            sys.exit('--login must be NAME=https://...')
    parts = [f'name = {json.dumps(args.name)}\n', f'[model]\nid = {json.dumps(args.model)}\n',
             '[agent]\ninstructions = "INSTRUCTIONS.md"\nminutes = 12\n']
    if args.site:
        parts.append('[browser]\n# Every site a page may load anything from. Add what `computer check URL` lists as refused only if reading needs it.\n'
                     f'hosts = {quoted(args.site)}\n# Sites that may open as a page.\npages = {quoted(args.site)}\n'
                     '# Private areas, as host/path: messages, settings, checkout, sign-out.\nblocked_pages = []\n')
        if logins:
            parts.append('[browser.login]\n' + ''.join(f'{name} = {json.dumps(url)}\n' for name, _, url in logins))
    parts.append('[run]\n' + (f'command = {quoted(["python3", "-B", args.runner])}\n' if args.runner else 'tasks = "tasks.json"\n')
                 + 'minutes = 50\n# How many earlier run days to keep.\nkeep = 7\n')
    if args.publish:
        parts.append(f'[publish]\nrepository = {json.dumps(args.publish)}\n'
                     '# Runs in a fresh clone, with /results read-only.\ncommand = ["python3", "publish.py"]\n'
                     f'paths = {quoted(args.path)}\nminutes = 15\n')
    if args.schedule:
        parts.append(f'[schedule]\ncalendar = {json.dumps(args.schedule)}\n')
    result = {'items': [{'url': 'https://...', 'quote': 'copied from the page'}]} if args.site else {'answer': '...'}
    shutil.copytree(KIT, repo / 'computer', ignore=shutil.ignore_patterns('__pycache__'))
    record(repo / 'computer', files(KIT))
    starters = {'agent.toml': '\n'.join(parts),
                'INSTRUCTIONS.md': INSTRUCTIONS % json.dumps({**result, 'complete': True, 'reason': '', 'warnings': []}, indent=2)}
    if not args.runner:
        starters['tasks.json'] = json.dumps(STARTER, indent=1) + '\n'
    for name, text in starters.items():
        if (repo / name).exists():
            print(f'Kept your {name}')
        else:
            (repo / name).write_text(text, encoding='utf-8')
    settings_error(repo, stop=True)
    print(f"Added computer/ {version(files(KIT))}, {', '.join(starters)} to {repo}\n"
          f"Next: write the instructions and {args.runner or 'tasks'}, then run check")


def settings_error(repo, stop=False):
    """Validate agent.toml with the kit's own reader."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(KIT))
    from runtime import Agent, SetupError
    try:
        agent = Agent(repo)
        for name in (agent.part('agent').get('instructions', 'INSTRUCTIONS.md'), agent.part('run').get('tasks'),
                     agent.browser.get('rules'), agent.browser.get('rules_test'), *agent.part('agent').get('reads', [])):
            if name:
                agent.path(name)
        if agent.browser.get('rules') and not agent.browser.get('rules_test'):
            raise SetupError('agent.toml: [browser] rules needs rules_test')
        if not agent.part('run').get('command') and agent.tasks() == STARTER and not stop:
            raise SetupError('tasks.json still holds the example task')
        if agent.part('publish'):
            agent.publishing()
        if calendar := agent.part('schedule').get('calendar'):
            if shutil.which('systemd-analyze') and subprocess.run(['systemd-analyze', 'calendar', calendar], capture_output=True).returncode:
                raise SetupError(f'agent.toml: schedule.calendar {calendar!r} is not a systemd calendar expression')
        text = agent.path(agent.part('agent').get('instructions', 'INSTRUCTIONS.md')).read_text(encoding='utf-8')
        return 'the instructions still have {{placeholders}}' if '{{' in text and not stop else None
    except SetupError as exc:
        if stop:
            sys.exit(str(exc))
        return str(exc)


def check(args):
    repo = args.repo.resolve()
    before, actions = compare(repo)
    problems = [error for error in [settings_error(repo)] if error]
    problems += [f'computer/{name} was edited here' for name, action in actions.items() if action in ('edited', 'conflict')]
    behind = [name for name, action in actions.items() if action != 'edited']
    if behind:
        problems.append(f"computer/ {version(before)} is behind kit {version(files(KIT))}: {', '.join(behind)}")
    print('\n'.join(problems) or f'computer/ {version(before)} is current and unedited, and agent.toml is valid')
    return 1 if problems else 0


def update(args):
    repo = args.repo.resolve()
    folder = repo / 'computer'
    before, actions = compare(repo)
    dirty = subprocess.run(['git', '-C', str(repo), 'status', '--porcelain', '--', 'computer'], capture_output=True, text=True)
    if dirty.returncode or dirty.stdout.strip():
        sys.exit('Commit computer/ first, so that the update is a change you can review')
    conflicts = [name for name, action in actions.items() if action == 'conflict']
    if conflicts:
        sys.exit('Edited here and changed in the kit; nothing was updated. Move your change into the kit or undo it:\n  '
                 + '\n  '.join(conflicts))
    for name, action in actions.items():
        if action == 'replace':
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(KIT / name, folder / name)
        elif action == 'remove':
            (folder / name).unlink(missing_ok=True)
        else:
            print(f'Kept your edited computer/{name}')
    record(folder, files(KIT))
    print(f'computer/ went from {version(before)} to {version(files(KIT))}. Review the diff, then run: computer/computer test')
    return 0


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = cli.add_subparsers(dest='command', required=True)
    for name, action in (('new', new), ('check', check), ('update', update)):
        command = commands.add_parser(name)
        command.set_defaults(action=action)
        command.add_argument('repo', type=Path)
        if name == 'new':
            command.add_argument('--name', required=True)
            command.add_argument('--model', required=True)
            for option in ('site', 'login', 'path'):
                command.add_argument(f'--{option}', action='append', default=[])
            command.add_argument('--publish')
            command.add_argument('--schedule')
            command.add_argument('--runner')
    args = cli.parse_args()
    return args.action(args)


if __name__ == '__main__':
    sys.exit(main())
