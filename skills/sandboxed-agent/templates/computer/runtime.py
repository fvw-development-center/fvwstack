"""An agent's own computer: its settings, containers, browser and model connection. Standard library only."""
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path

KIT = Path(__file__).resolve().parent
STATES = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'sandboxed-agents'
SETTINGS = {
    'name': str,
    'model': {'id': str},
    'agent': {'instructions': str, 'minutes': int, 'reads': list, 'desktop': bool},
    'browser': {'hosts': list, 'pages': list, 'blocked_pages': list, 'private': list, 'rules': str, 'rules_test': str,
                'timezone': str, 'login': dict},
    'run': {'tasks': str, 'command': list, 'minutes': int, 'keep': int},
    'publish': {'repository': str, 'branch': str, 'paths': list, 'command': list, 'prompt': str, 'skill': str,
                'check': list, 'desktop': bool, 'minutes': int, 'env': dict},
    'schedule': {'calendar': str, 'minutes': int},
}


TASK_ID = re.compile(r'[a-z0-9][a-z0-9._-]*')
RESULT_LIMIT = 10_000_000


class SetupError(Exception):
    """Something the owner has to set up or fix."""


def now():
    return datetime.now(timezone.utc)


def write_private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f'.{path.name}.new')
    draft.unlink(missing_ok=True)
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
        stream.write(text)
    draft.replace(path)


def clear(folder):
    """Delete a folder that an agent could write to, whatever modes or depth it left there."""
    if folder.is_dir() and not folder.is_symlink():
        subprocess.run(['chmod', '-R', 'u+rwX', '--', folder], stderr=subprocess.DEVNULL)
    subprocess.run(['rm', '-rf', '--', folder], check=True)


def defuse(work):
    """Leave only plain files and folders: a link could lead the reader elsewhere, and Git runs commands from .git."""
    subprocess.run(['chmod', '-R', 'u+rwX', '--', work], stderr=subprocess.DEVNULL)
    subprocess.run(['find', work, '-mindepth', '1', '(', '-name', '.git', '-prune', '-o', '-not', '-type', 'f', '-not', '-type', 'd', ')',
                    '-exec', 'rm', '-rf', '--', '{}', '+'], check=True)


def read_result(path):
    """The JSON an agent wrote, or None. It may have left a link, a pipe, or anything else under this name."""
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None
            body = stream.read(RESULT_LIMIT + 1)
        if len(body) > RESULT_LIMIT:
            return None
        # Written out and read again, so that no half character is left that could not be saved.
        return json.loads(json.dumps(json.loads(body), ensure_ascii=False).encode('utf-8', 'replace'))
    except (OSError, ValueError, RecursionError):
        return None


def read_record(path):
    """The pages the browser recorded, one JSON object per line. Only a newline ends a line: pages may hold other separators."""
    return [json.loads(line) for line in path.read_text(encoding='utf-8').split('\n') if line]


def typed(values, schema, where=''):
    # A misspelled limit must not pass as no limit.
    for key, value in values.items():
        expected = schema.get(key)
        if expected is None:
            raise SetupError(f'agent.toml: unknown setting {where}{key}')
        if isinstance(expected, dict):
            if not isinstance(value, dict):
                raise SetupError(f'agent.toml: [{key}] must be a table')
            typed(value, expected, f'{key}.')
        elif type(value) is not expected:
            raise SetupError(f'agent.toml: {where}{key} must be a {expected.__name__}')


class Agent:
    """The settings in ROOT/agent.toml and this agent's private state outside the repository."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        try:
            self.settings = tomllib.loads((self.root / 'agent.toml').read_text(encoding='utf-8'))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise SetupError(f'agent.toml: {exc}') from None
        typed(self.settings, SETTINGS)
        self.name = self.settings.get('name', '')
        if not re.fullmatch(r'[a-z][a-z0-9]*(-[a-z0-9]+)*', self.name) or len(self.name) > 40:
            raise SetupError('agent.toml: name must be short lowercase words joined by hyphens')
        self.model = self.part('model').get('id', '')
        if not re.fullmatch(r'[\w.-]+/[\w./:-]+', self.model):
            raise SetupError('agent.toml: model.id must be provider/model')
        self.browser = self.part('browser')
        if self.browser:
            for key in ('hosts', 'pages'):
                if not self.browser.get(key):
                    raise SetupError(f'agent.toml: [browser] needs {key}')
            for host in self.browser['hosts'] + self.browser['pages']:
                if not re.fullmatch(r'[a-z0-9-]+(\.[a-z0-9-]+)+', host) or re.fullmatch(r'[\d.]+', host):
                    raise SetupError(f'agent.toml: {host} must be a plain host name such as example.org')
            for page in self.browser.get('blocked_pages', []):
                if not re.fullmatch(r'[a-z0-9.-]+/[^?#*]+', page):
                    raise SetupError(f'agent.toml: blocked page {page} must be host/path')
        self.state = STATES / self.name

    def part(self, name):
        return self.settings.get(name, {})

    def path(self, text):
        path = (self.root / text).resolve()
        if not path.is_relative_to(self.root) or not path.exists():
            raise SetupError(f'agent.toml: {text} is not in this repository')
        return path

    def claim(self):
        """Two repositories with one name would share a browser profile and secrets."""
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        owner = self.state / 'owner'
        if not owner.exists():
            write_private(owner, f'{self.root}\n')
        elif owner.read_text().strip() != str(self.root):
            raise SetupError(f'the name {self.name} belongs to {owner.read_text().strip()}; choose another, '
                             f'or edit {owner} if that repository moved here')

    def secrets(self, file):
        path = self.state / file
        if not path.is_file():
            raise SetupError(f'{path} is missing')
        if path.stat().st_mode & 0o077:
            raise SetupError(f'{path} must have mode 600')
        pairs = (line.split('=', 1) for line in path.read_text().splitlines() if '=' in line and not line.startswith('#'))
        return {name.strip(): value.strip().strip('"\'') for name, value in pairs}

    def tasks(self):
        """The task list, checked: ids become file names and choose what to run."""
        file = self.part('run').get('tasks')
        if not file:
            raise SetupError('agent.toml: [run] needs tasks or command')
        try:
            tasks = json.loads(self.path(file).read_text(encoding='utf-8'))
        except ValueError as exc:
            raise SetupError(f'{file}: {exc}') from None
        if not isinstance(tasks, list) or not tasks or not all(isinstance(task, dict) for task in tasks):
            raise SetupError(f'{file}: expected a list of tasks, each an object')
        ids = [str(task.get('id')) for task in tasks]
        if len(set(ids)) != len(ids) or not all(TASK_ID.fullmatch(name) for name in ids):
            raise SetupError(f'{file}: every task needs its own id, in lowercase letters, digits, dots and hyphens')
        return tasks

    def publishing(self):
        """The [publish] settings, checked."""
        settings = self.part('publish')
        if not re.fullmatch(r'[\w.-]+/[\w.-]+', settings.get('repository', '')) or not settings.get('paths'):
            raise SetupError('agent.toml: [publish] needs repository, as owner/name, and paths')
        if bool(settings.get('command')) == bool(settings.get('prompt')):
            raise SetupError('agent.toml: [publish] needs either command or prompt')
        for pattern in settings['paths']:
            try:
                re.compile(pattern)
            except (re.error, TypeError) as exc:
                raise SetupError(f'agent.toml: publish.paths {pattern!r}: {exc}') from None
        return settings

    def lock(self, name, busy):
        self.claim()
        stream = (self.state / f'{name}.lock').open('w')
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            stream.close()
            raise SetupError(busy) from None
        return stream


def gateway():
    try:
        return json.loads((STATES / 'gateway.json').read_text())
    except FileNotFoundError:
        raise SetupError('no model gateway on this machine; run: computer setup gateway') from None


def docker(*args, **options):
    return subprocess.run(['docker', *map(str, args)], text=True, **options)


def quiet(*args):
    return docker(*args, capture_output=True)


def named(agent, part):
    """A container's name, and whose it is."""
    return ['--name', f'{agent.name}-{part}', '--label', f'sandboxed-agent={agent.state}']


def drop(agent, *parts, seconds=0):
    """Remove this agent's containers. Another program's container of the same name is left alone."""
    for part in parts:
        found = quiet('ps', '-aq', '--filter', f'name=^/?{agent.name}-{part}$', '--filter', f'label=sandboxed-agent={agent.state}')
        for container in found.stdout.split():
            if seconds:
                quiet('stop', '-t', seconds, container)
            quiet('rm', '-f', container)


def box(*args, memory='2g', pids=256):
    return ['--rm', '--init', '--user', f'{os.getuid()}:{os.getgid()}', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges', '--pids-limit', pids, '--memory', memory, '--cpus', 4,
            '--tmpfs', '/tmp:rw,nosuid,nodev,size=1g', *bind(KIT, '/opt/computer', 'readonly'), *args]


def bind(source, target, *flags):
    return ['--mount', ','.join([f'type=bind,src={source},dst={target}', *flags])]


def image(kind, rebuild=False):
    """Named after its Dockerfile, so agents with the same kit share it and a changed one is built anew."""
    recipe = KIT / kind / 'Dockerfile'
    tag = f'sandboxed-agent-{kind}:{hashlib.sha256(recipe.read_bytes()).hexdigest()[:12]}'
    if rebuild or quiet('image', 'inspect', tag).returncode:
        print(f'Building {tag}', flush=True)
        fresh = ['--pull', '--no-cache'] if rebuild else []
        docker('build', '-q', *fresh, '-t', tag, KIT / kind, check=True, stdout=subprocess.DEVNULL)
    return tag


def browser_box(agent, policy):
    """Docker arguments for this agent's browser. It has a network of its own that nothing else joins."""
    network = f'{agent.name}-browser'
    if quiet('network', 'inspect', network).returncode:
        docker('network', 'create', network, check=True, stdout=subprocess.DEVNULL)
    config = agent.state / 'config' / policy
    shutil.rmtree(config, ignore_errors=True)
    config.mkdir(parents=True)
    rules = json.loads((KIT / 'browser/policy.json').read_text())
    if policy == 'browse':
        # A second barrier behind the guard: only listed sites open as pages.
        rules['URLBlocklist'] = ['*', 'file://*', 'chrome://*', *agent.browser.get('blocked_pages', [])]
        rules['URLAllowlist'] = ['about:blank', *agent.browser['pages']]
    (config / 'policy.json').write_text(json.dumps(rules))
    shared = {key: agent.browser[key] for key in ('hosts', 'pages', 'blocked_pages', 'private') if key in agent.browser}
    (config / 'settings.json').write_text(json.dumps(shared))
    for key, name in (('rules', 'sites.mjs'), ('rules_test', 'sites.test.mjs')):
        if key in agent.browser:
            shutil.copyfile(agent.path(agent.browser[key]), config / name)
    return [*box(memory='4g', pids=1024), '--security-opt', f'seccomp={KIT}/browser/seccomp.json', '--shm-size', '1g',
            # Names are resolved over TCP, because seccomp.json refuses UDP.
            '--dns-opt', 'use-vc', '--network', network, '--env', f"TZ={agent.browser.get('timezone', 'UTC')}", *bind(config, '/config', 'readonly'),
            *bind(config / 'policy.json', '/etc/chromium/policies/managed/computer.json', 'readonly')], config


class Computer:
    """Starts the containers for one run. Each task gets a fresh agent; they share the browser.

    with Computer(agent, context={...}) as computer:
        result, pages = computer.do({'id': 'one', ...})

    Each task gets `today` (a UTC date) unless it has one. `context` reaches the agent's site rules. `pages` is what the
    browser really showed during the task: for each read, its `url`, its `links` and its text as `plain`."""

    def __init__(self, agent, context=None, profile=None):
        self.agent, self.context, self.profile = agent, context or {}, profile
        self.began = time.monotonic()

    def __enter__(self):
        agent = self.agent
        self.held = agent.lock('computer', 'this agent\'s computer is in use; close its login window or wait for the run')
        try:
            self.start()
        except BaseException:
            self.__exit__()
            raise
        return self

    def start(self):
        agent, self.run = self.agent, self.agent.state / 'run'
        self.stop()  # Left over from a run that was killed; the lock proves nothing is using them.
        clear(self.run)
        for folder in ('model', 'browser', 'record'):
            (self.run / folder).mkdir(parents=True)
        self.token = agent.secrets('model.env').get('MODEL_GATEWAY_TOKEN', '')
        if not self.token:
            raise SetupError('no model token for this agent; run: computer setup model')
        if '{{' in agent.path(agent.part('agent').get('instructions', 'INSTRUCTIONS.md')).read_text(encoding='utf-8'):
            raise SetupError('the instructions still have {{placeholders}}')
        self.image, waiting = image('agent'), [self.run / 'model/model.sock']
        docker('run', '-d', *named(agent, 'relay'), *box(*bind(self.run / 'model', '/run/model')), '--entrypoint', 'bun',
               self.image, '/opt/computer/browser/relay.mjs', '/run/model/model.sock', gateway()['address'],
               check=True, stdout=subprocess.DEVNULL)
        if agent.browser:
            profile = self.profile or agent.state / 'profile'
            (profile / 'chromium').mkdir(parents=True, exist_ok=True, mode=0o700)
            options, config = browser_box(agent, 'browse')
            settings = json.loads((config / 'settings.json').read_text())
            (config / 'settings.json').write_text(json.dumps({**settings, 'context': self.context}))
            docker('run', '-d', *named(agent, 'browser'), '--hostname', f'{agent.name}-browser', *options,
                   *bind(profile, '/profile'), *bind(self.run / 'browser', '/run/browser'), *bind(self.run / 'record', '/record'),
                   image('browser'), 'serve', check=True, stdout=subprocess.DEVNULL)
            waiting.append(self.run / 'browser/browser.sock')
        for _ in range(60):
            if all(path.exists() for path in waiting):
                return
            time.sleep(0.5)
        raise SetupError('the ' + ' and '.join(path.stem for path in waiting if not path.exists()) + ' connection did not start')

    def stop(self):
        drop(self.agent, 'agent')
        drop(self.agent, 'browser', seconds=15)  # Chromium needs a moment to save its cookies.
        drop(self.agent, 'relay')

    def __exit__(self, *_):
        self.stop()
        self.held.close()

    def container(self, work, *command, log=None, minutes=5):
        """Run a command where the agent runs: no network, no secrets but the model token, only the work folder to write."""
        agent = self.agent
        # Read-only still lets it connect to the sockets, but not delete them.
        options = box(*bind(work, '/work'), *bind(self.run / 'model', '/run/model', 'readonly'),
                      *bind(agent.path(agent.part('agent').get('instructions', 'INSTRUCTIONS.md')), '/instructions.md', 'readonly'))
        for folder in agent.part('agent').get('reads', []):
            options += bind(agent.path(folder), f'/inputs/{Path(folder).name}', 'readonly')
        if agent.browser:
            options += bind(self.run / 'browser', '/run/browser', 'readonly')
        env = {'AGENT_MODEL': agent.model, 'AGENT_MINUTES': str(agent.part('agent').get('minutes', 12)),
               'AGENT_DESKTOP': '1' if agent.part('agent').get('desktop') else '', 'MODEL_GATEWAY_TOKEN': self.token}
        try:
            return docker('run', *named(agent, 'agent'), *options, '--network', 'none',
                          *(item for name in env for item in ('--env', name)), '--entrypoint', '/bin/bash', self.image, *command,
                          env={**os.environ, **env}, stdout=log, stderr=subprocess.STDOUT, timeout=minutes * 60).returncode
        except subprocess.TimeoutExpired:
            drop(agent, 'agent')
            return None

    def out_of_time(self):
        """Whether run.minutes have passed, so that no new task should start."""
        return time.monotonic() - self.began > self.agent.part('run').get('minutes', 50) * 60

    def do(self, task, work=None):
        """(result or None, pages): what the agent wrote, and every page the browser showed it meanwhile.

        Its log is next to the work folder, as NAME.log, where the agent cannot change it."""
        if work is None and not TASK_ID.fullmatch(str(task.get('id'))):
            raise SetupError('a task id must be lowercase letters, digits, dots and hyphens')
        # RUN_FOLDER keeps the agent's log after the run; without it, the next start clears the folder.
        work = Path(work or Path(os.environ.get('RUN_FOLDER', self.run)) / 'work' / str(task['id']))
        task = {'today': now().date().isoformat(), **task}
        clear(work)
        work.mkdir(parents=True)
        record = self.run / 'record/pages.jsonl'
        record.write_text('')
        (work / 'task.json').write_text(json.dumps(task, ensure_ascii=False, indent=1) + '\n')
        with work.with_name(work.name + '.log').open('w') as log:
            self.container(work, '/opt/computer/agent/start.sh', log=log,
                           minutes=self.agent.part('agent').get('minutes', 12) + 3)
        defuse(work)
        return read_result(work / 'result.json'), read_record(record)
