"""Compose stacks on a Podman host: which folders are stacks, and podman-compose on them.

A stack is a direct subfolder of STACKS_DIR named like a podman-compose project (lowercase letters, digits,
- and _) that holds a compose file: the one stack.json names ({"compose": ..., "env": ...}), else the first of
compose.yaml, compose.yml, docker-compose.yml, docker-compose.yaml, else its only *.yaml / *.yml. The env file
is stack.json's, else .env, else the only *.env, else none. STACK_UI_IGNORE (comma separated) skips folders.

A stack runs as the podman-compose project of its folder's name (label io.podman.compose.project), with the
folder's files as they are, from the folder (relative paths resolve there: mount STACKS_DIR at the same path
in the container as on the host). A deploy keeps the files it used in STACK_UI_DATA/deployed/<stack>/ (drift;
not in the stack's folder, which a container may mount and write). Compose
secrets marked external are Podman secrets; a deploy refuses to start while one is missing. PODMAN_COMPOSE is
the podman-compose command, PODMAN_PATH the podman it runs (only the bare name podman or a full path work).
"""
import difflib
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import stat
import subprocess
import threading
import time
from pathlib import Path

import yaml

from . import podman_api as pa
from . import preflight

STACKS_DIR = Path(os.environ['STACKS_DIR']).resolve() if os.environ.get('STACKS_DIR') else None
IGNORE = {x.strip() for x in os.environ.get('STACK_UI_IGNORE', '').split(',') if x.strip()}
STACK_NAME = re.compile(r'^[a-z0-9][a-z0-9_-]{0,62}$')
MANIFEST = 'stack.json'
ALLOWED_SUFFIXES = ('.yaml', '.yml', '.env', '.sh', '.md', '.txt', '.json')
FILE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$')
MAX_FILE = 512 * 1024
COMPOSE_NAMES = ('compose.yaml', 'compose.yml', 'docker-compose.yml', 'docker-compose.yaml')
PROJECT_LABEL = 'io.podman.compose.project'
COMPOSE_PROJECT_LABELS = ('com.docker.compose.project', 'io.podman.compose.project')
DATA = Path(os.environ.get('STACK_UI_DATA') or '/data')     # the page's own folder; the one place it is named
DEPLOYED = '.deployed'          # where the record was kept until 1.0.24, in the stack's folder: never read, removed on sight
COMPOSE_CMD = os.environ.get('PODMAN_COMPOSE', 'podman-compose')
PODMAN_PATH = os.environ.get('PODMAN_PATH', 'podman')
LONG_TIMEOUT = 900          # pull
try:                        # up, start, stop, down: a command that does not finish in this time is ended
    OP_TIMEOUT = max(30, int(os.environ.get('STACK_UI_UP_TIMEOUT') or 300))
except ValueError:
    OP_TIMEOUT = 300
KILL_GRACE = 3.0            # seconds between SIGTERM and SIGKILL when a command is ended
CANCELLED = 'cancelled: the command was stopped on request; what it had already created is still there'
MAX_OUTPUT_LINES = 200      # of a command that was stopped (cancelled, or at its time limit): its last lines are logged
RUNNING = threading.local()   # .op: the operation (server.py) the calling thread runs; run_compose registers with it
chown = getattr(os, 'chown', None)


class StackError(Exception):
    pass


# ---------- which folders are stacks ----------

def plain_file(path: Path) -> bool:
    """A regular file that is not a link: a link in a stack's folder (planted by a container that mounts it) must
    not make the page read or write a file elsewhere."""
    return path.is_file() and not path.is_symlink()


def read_plain(path: Path, limit: int | None = None) -> bytes | None:
    """The bytes of a regular file of at most limit bytes (MAX_FILE), read through one open that follows no link;
    None for anything else (missing, a link, a folder, a FIFO, larger). Checking a path and then opening it would
    let a container swap the file for a link in between."""
    limit = MAX_FILE if limit is None else limit
    try:
        if path.is_symlink():           # (where O_NOFOLLOW does not exist)
            return None
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
                     | getattr(os, 'O_BINARY', 0))
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            return None
        data = b''
        while len(data) <= limit:
            chunk = os.read(fd, limit + 1 - len(data))
            if not chunk:
                break
            data += chunk
        return data if len(data) <= limit else None
    except OSError:
        return None
    finally:
        os.close(fd)


def read_text_plain(path: Path, errors: str = 'strict') -> str:
    """read_plain as text; OSError when it gives nothing, like a file that cannot be opened."""
    data = read_plain(path)
    if data is None:
        raise OSError(f'"{path.name}" is a link, no regular file, or larger than {MAX_FILE // 1024} KiB')
    return data.decode('utf-8', errors)


def snapshot(folder: Path, compose_file: str, env_file: str | None) -> dict[str, bytes | None]:
    """{file name: bytes} of the stack's files (compose, env, the others), each read once; None for one that is
    no regular file of a size a stack file may have."""
    try:
        names = stack_file_names(folder, compose_file, env_file)
    except OSError:
        names = []
    return {fname: read_plain(folder / fname) for fname in (compose_file, env_file, *names) if fname}


def hashes(snap: dict[str, bytes | None]) -> dict[str, str] | None:
    """{file name: SHA-256} of a snapshot; None when a file of it could not be read."""
    if not snap or any(data is None for data in snap.values()):
        return None
    return {fname: hashlib.sha256(data).hexdigest() for fname, data in snap.items()}


def plain_name(name: str) -> bool:
    """A bare file name of the stack's own folder (no path, so stack.json cannot point outside it)."""
    return FILE_NAME.match(name) is not None or name == '.env'


def stack_files(folder: Path) -> tuple[str, str | None] | None:
    """(compose file, env file or None) of a folder, or None when it is not a stack."""
    manifest = folder / MANIFEST
    if manifest.is_file():    # (a dangling link is no manifest; read_text_plain refuses one that leads somewhere)
        try:
            m = json.loads(read_text_plain(manifest))
            compose, env = str(m['compose']), m.get('env')
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return None
        env = str(env) if env else None
        if not plain_name(compose) or (env is not None and not plain_name(env)):
            return None
        return (compose, env) if plain_file(folder / compose) else None
    compose = next((n for n in COMPOSE_NAMES if plain_file(folder / n)), None)
    if compose is None:
        yamls = sorted(p.name for p in folder.iterdir() if plain_file(p) and p.suffix in ('.yaml', '.yml'))
        if len(yamls) != 1:
            return None
        compose = yamls[0]
    if plain_file(folder / '.env'):
        return compose, '.env'
    envs = sorted(p.name for p in folder.glob('*.env') if plain_file(p))
    return compose, envs[0] if len(envs) == 1 else None


def is_stack_file_name(name: str) -> bool:
    """A name a stack folder's file may have: flat, allowed suffix, not the manifest."""
    return ((FILE_NAME.match(name) is not None or name == '.env') and name.endswith(ALLOWED_SUFFIXES)
            and name != MANIFEST)


def stack_file_names(folder: Path, compose_file: str, env_file: str | None) -> list[str]:
    """The stack's other files (scripts, configs, dashboards): every regular file with an allowed name, except
    the compose and env file."""
    return sorted(p.name for p in folder.iterdir() if plain_file(p) and is_stack_file_name(p.name)
                  and p.name not in (compose_file, env_file) and not p.name.startswith('.'))


def discover() -> list[tuple[Path, str, str | None]]:
    """Every stack of STACKS_DIR: (folder, compose file, env file or None)."""
    if STACKS_DIR is None or not STACKS_DIR.is_dir():
        raise StackError(f'STACKS_DIR is not set or not a directory ({STACKS_DIR})')
    found = []
    for folder in sorted(p for p in STACKS_DIR.iterdir() if p.is_dir()):
        if folder.name in IGNORE or not STACK_NAME.match(folder.name):
            continue
        try:
            files = stack_files(folder)
            if files and (files[1] is None or plain_file(folder / files[1])):
                found.append((folder, *files))
        except OSError:  # an unreadable folder (e.g. another user's 0700) is not a stack; the others still are
            continue
    return found


def ignored_folders() -> list[str]:
    """Folders that have a stack.json which makes them no stack: named on the page instead of just missing."""
    listed = {folder.name for folder, _, _ in discover()}
    return sorted(p.name for p in STACKS_DIR.iterdir()
                  if p.name not in listed and p.name not in IGNORE and STACK_NAME.match(p.name)
                  and os.path.lexists(p / MANIFEST))


# ---------- containers of a stack ----------

def container_names(compose: str) -> list[str]:
    return re.findall(r'^\s+container_name:\s*["\']?([\w.-]+)', compose, flags=re.MULTILINE)


def container_names_of(folder: Path, compose_file: str) -> list[str]:
    """The container names a stack's compose file gives. Bytes that are no UTF-8 are replaced and a file that cannot be
    read gives none: a compose file saved by an old editor (Windows-1250 comments) must not stop every list on the page,
    the other stacks included."""
    data = read_plain(folder / compose_file)
    return [] if data is None else container_names(data.decode('utf-8', 'replace'))


cname = pa.cname


def stack_label(c: dict) -> str:
    """The compose project a container belongs to ('' when none)."""
    labels = c.get('Labels') or {}
    return next((str(labels[k]) for k in (PROJECT_LABEL, 'com.docker.compose.project') if labels.get(k)), '')


SERVICE_LABELS = ('io.podman.compose.service', 'com.docker.compose.service')


def service_of(c: dict) -> str:
    """The compose service a container runs ('' when none)."""
    labels = c.get('Labels') or {}
    return next((str(labels[k]) for k in SERVICE_LABELS if labels.get(k)), '')


def belongs(c: dict, stack: str, names: list[str]) -> bool:
    """The container has one of the stack's container names, or belongs to the compose project of that name."""
    labels = c.get('Labels') or {}
    return cname(c) in names or any(labels.get(label) == stack for label in COMPOSE_PROJECT_LABELS)


def project_containers(name: str, containers: list[dict] | None = None) -> list[dict]:
    containers = pa.containers() if containers is None else containers
    return [c for c in containers if (c.get('Labels') or {}).get(PROJECT_LABEL) == name]


def projects(containers: list[dict]) -> set[str]:
    return {str((c.get('Labels') or {}).get(PROJECT_LABEL) or '') for c in containers} - {''}


def blocking(name: str, compose_text: str, containers: list[dict] | None = None) -> list[dict]:
    """Containers holding one of the stack's container names that are not of its podman-compose project."""
    names = container_names(compose_text)
    containers = pa.containers() if containers is None else containers
    return [c for c in containers if cname(c) in names and (c.get('Labels') or {}).get(PROJECT_LABEL) != name]


def load_yaml(text: str):
    """yaml.safe_load; ValueError for every way it fails (odd YAML also raises KeyError, AttributeError, ...)."""
    try:
        return yaml.safe_load(text)
    except Exception as exc:   # noqa: BLE001 - PyYAML lets many kinds through; all of them mean: not readable
        raise ValueError(f'not valid YAML: {str(exc) or type(exc).__name__}') from None


def external_secrets(compose_text: str) -> list[str]:
    try:
        data = load_yaml(compose_text) or {}
    except ValueError:            # plan() names it as the error
        return []
    declared = data.get('secrets') if isinstance(data, dict) else None
    if not isinstance(declared, dict):
        return []
    return sorted(str(k) for k, v in declared.items() if isinstance(v, dict) and (v.get('external') or v.get('name')))


def missing_secrets(compose_text: str) -> list[str]:
    wanted = external_secrets(compose_text)
    if not wanted:
        return []
    have = {s['name'] for s in pa.secrets()}
    return [s for s in wanted if s not in have]


# ---------- files written as root keep the folder's owner ----------

def _is_root() -> bool:
    return hasattr(os, 'geteuid') and os.geteuid() == 0


def match_owner(*paths: Path) -> None:
    """Running as root (a rootful container), what is written into STACKS_DIR gets the owner of its parent
    directory, so the stacks stay editable by their owner."""
    if not _is_root():
        return
    for path in paths:
        info = path.parent.stat()
        chown(path, info.st_uid, info.st_gid, follow_symlinks=False)   # a link planted there is not chowned through


def write_atomic(path: Path, text: str | bytes, mode: int | None = None) -> None:
    """Replace path with text (LF line ends, the folder's owner): the text goes into a new file of a random name, which
    is renamed over path. A container that mounts the folder can plant a link at a name it can guess; O_EXCL makes
    that fail instead of writing through it, and a link at path itself is replaced, never written through."""
    tmp = path.with_name(f'.{path.name}.{secrets.token_hex(4)}.tmp')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(tmp, flags, 0o666)
    try:
        with os.fdopen(fd, 'wb') as fh:
            fh.write(text if isinstance(text, bytes) else text.encode('utf-8'))
            if mode is not None:
                os.fchmod(fh.fileno(), mode)    # on the open file: a chmod by path would follow a link planted there
        match_owner(tmp)
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


# ---------- podman-compose ----------

def plan(folder: Path, compose_file: str, env_file: str | None = None) -> dict:
    try:
        compose = read_text_plain(folder / compose_file)
    except OSError as exc:
        raise ValueError(str(exc)) from None
    try:
        env = read_text_plain(folder / env_file) if env_file else None
    except OSError:
        env = None
    env_unread = bool(env_file) and env is None and os.path.lexists(folder / env_file)
    containers = pa.containers()
    names = container_names(compose)
    try:
        load_yaml(compose)
    except ValueError as exc:     # nothing may be changed for a file podman-compose cannot read
        checks = {'errors': [f'{compose_file} is {exc}'], 'warnings': [], 'risks': []}
    else:
        checks = preflight.check(compose, env, [c for c in containers if not belongs(c, folder.name, names)],
                                 [str(n.get('name')) for n in pa.networks()], env_known=not env_unread,
                                 stacks_dir=STACKS_DIR.as_posix() if STACKS_DIR else '')
    old = deployed_risks(folder, compose_file, env_file)
    checks['risks'] = [{'text': r, 'new': r not in old} for r in checks['risks']]
    if env_unread:
        checks['warnings'].append(f'{env_file} is not read (a link, or larger than {MAX_FILE // 1024} KiB): '
                                  'its values are not checked')
    return {'action': 'update' if project_containers(folder.name, containers) else 'create',
            'blocking': blocking(folder.name, compose, containers),
            'missing_secrets': missing_secrets(compose), **checks}


def risks_of(compose: bytes | None, env: bytes | None) -> list[str]:
    if compose is None:
        return []
    return preflight.check(compose.decode('utf-8', 'replace'), None if env is None else env.decode('utf-8', 'replace'), [], [],
                           stacks_dir=STACKS_DIR.as_posix() if STACKS_DIR else '')['risks']


def deployed_risks(folder: Path, compose_file: str, env_file: str | None) -> set[str]:
    """The risks of the files of the stack's last deploy: those were accepted then."""
    record = record_dir(folder)
    env = read_plain(record / env_file) if env_file else None
    return set(risks_of(read_plain(record / compose_file), env))


def in_pod_args(folder: Path, compose_file: str) -> list[str]:
    """No pod per stack (like Docker Compose and Portainer: userns_mode and friends work), unless the compose file
    decides itself with `x-podman: {in_pod: ...}` (the command line would override that)."""
    try:
        data = load_yaml(read_text_plain(folder / compose_file)) or {}
    except (OSError, ValueError):
        data = {}
    x_podman = data.get('x-podman') if isinstance(data, dict) else None
    return [] if isinstance(x_podman, dict) and 'in_pod' in x_podman else ['--in-pod', 'false']


def duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 60:
        return f'{seconds} second{"" if seconds == 1 else "s"}'
    minutes = seconds // 60
    return f'{minutes} minute{"" if minutes == 1 else "s"}'


def kill_tree(proc, grace: float | None = None) -> None:
    """End a command and everything it started. POSIX: its process group (it has one of its own), also when the
    leader has already exited: a child that outlived it keeps the group, and the output pipe, alive. SIGTERM, a
    moment for the leader, then SIGKILL for whatever is left. Elsewhere (development): the process itself."""
    if not hasattr(os, 'killpg'):
        if proc.poll() is None:
            proc.kill()
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return                                      # nothing of the group is left
    try:
        proc.wait(KILL_GRACE if grace is None else grace)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)         # what outlived the SIGTERM
    except (ProcessLookupError, PermissionError):
        pass
    try:
        proc.wait(1)                                # reaped: no zombie left until Python's next Popen
    except subprocess.TimeoutExpired:
        pass


def not_ready(project: str) -> list[str]:
    """The project's containers that are unhealthy or still starting, as 'name (unhealthy)'; [] when unknown."""
    try:
        rows = project_containers(project)
    except (pa.PodmanError, OSError):
        return []
    found = []
    for c in rows:
        status = str(c.get('Status') or '').lower()
        if 'unhealthy' in status:
            found.append(f'{cname(c)} (unhealthy)')
        elif 'starting' in status:
            found.append(f'{cname(c)} (starting)')
    return found


def canonical(ref: str) -> str:
    """An image reference as Podman lists it: docker.io/library/nginx:latest for nginx."""
    first, _, rest = ref.partition('/')
    if not rest:
        ref = f'docker.io/library/{ref}'
    elif '.' not in first and ':' not in first and first != 'localhost':
        ref = f'docker.io/{ref}'
    return ref if ':' in ref.rsplit('/', 1)[-1] else ref + ':latest'


def images_ready(folder: Path, compose_file: str) -> bool:
    """Whether every service's image is already on the host, so that `up` has nothing to download or build. False
    when unsure (a variable or digest in the reference, build:, Podman not answering): `up` then gets the long limit."""
    try:
        data = load_yaml(read_text_plain(folder / compose_file)) or {}
        have = {tag for image in pa.images() for tag in image.get('RepoTags') or []}
    except (OSError, ValueError, yaml.YAMLError, pa.PodmanError, AttributeError, TypeError):
        return False
    services = data.get('services') if isinstance(data, dict) else None
    if not isinstance(services, dict) or not services:
        return False
    for service in services.values():
        ref = service.get('image') if isinstance(service, dict) else None
        if not isinstance(ref, str) or '$' in ref or '@' in ref or service.get('build'):
            return False
        if canonical(ref) not in have:
            return False
    return True


def set_progress(step: str, detail: str = '', done: int | None = None, total: int | None = None, op=None,
                 layers: list[dict] | None = None, part: float = 0) -> None:
    """What the change this thread runs (or op) is doing now, for the page's progress bar (core.Operation.progress);
    layers: a pull's layers with their state (and bytes); part: how much of the next image has come (0..1)."""
    op = op if op is not None else getattr(RUNNING, 'op', None)
    if op is not None:
        op.progress = {'step': step, 'detail': detail, 'done': done, 'total': total,
                       **({'layers': layers} if layers is not None else {}), **({'part': part} if part else {})}


class PullProgress:
    """How far a pull is, for the page. Two sources: podman pull's lines (podman-compose pull; it pulls the images
    possibly at once, so their lines interleave), where an image is done at the line with its id and a layer starts
    at its "Copying blob" line ("... skipped: already exists" when the host has it), but no bytes and no end of a
    layer are said, so a layer is done when no pull is left that may still be copying it; and the events of the
    Docker-compatible API (event(), one image after the other: start(), image_done()), which say each layer's
    bytes while it downloads and when it is complete."""
    IMAGE_ID = re.compile(r'^[0-9a-f]{64}$')
    LAYER_ID = re.compile(r'^[0-9a-f]{12}$')
    BLOB = re.compile(r'^Copying blob (?:sha256:)?([0-9a-f]{12})[0-9a-f]*( skipped: already exists)?')
    WORDS = (('pulling', 'downloading'), ('waiting', 'waiting'), ('done', 'done'), ('exists', 'already here'))
    EVENTS = {'Pulling fs layer': 'waiting', 'Waiting': 'waiting', 'Downloading': 'pulling',
              'Verifying Checksum': 'pulling', 'Download complete': 'done', 'Extracting': 'done',
              'Pull complete': 'done', 'Already exists': 'exists'}

    def __init__(self, total: int | None, step: str = 'Pulling images'):
        self.total, self.step = total, step
        self.done = self.started = 0
        self.current = ''
        self.layers: dict[str, dict] = {}    # short id -> {state, current, total}, in the order they came
        self.image: set[str] = set()          # the layers of the image the API pulls now
        self.op = getattr(RUNNING, 'op', None)   # taken here: the lines come in run_compose's reader thread

    def __call__(self, line: str) -> None:
        line = line.strip()
        blob = self.BLOB.match(line)
        if line.startswith('Trying to pull '):
            self.current = line[len('Trying to pull '):].rstrip('.')
            self.started += 1
        elif blob:
            layer = self.layers.setdefault(blob[1], {'state': 'pulling'})
            if blob[2]:
                layer['state'] = 'exists'
        elif self.IMAGE_ID.match(line):
            self.done += 1
            self.total = max(self.total or 0, self.done)
            if self.done >= self.started:
                self.finish(self.layers)
        else:
            return
        self.report()

    def start(self, ref: str) -> None:
        """The API starts to pull this image."""
        self.current, self.image = ref, set()
        self.report()

    def event(self, item) -> None:
        """One item of the API's pull stream. A cancelled change stops here: the caller's pull ends with it."""
        if self.op is not None and self.op.cancelled:
            raise StackError(CANCELLED)
        if not isinstance(item, dict) or not self.LAYER_ID.match(str(item.get('id') or '')):
            return
        state = self.EVENTS.get(str(item.get('status') or ''))
        if state is None:
            return
        lid = str(item['id'])
        layer = self.layers.setdefault(lid, {'state': state})
        self.image.add(lid)
        if layer['state'] != 'done' or state == 'exists':
            layer['state'] = state
        detail = item.get('progressDetail') or {}
        got, size = detail.get('current'), detail.get('total')
        if isinstance(got, int) and isinstance(size, int) and 0 <= got <= size and size > 0:
            layer['current'], layer['total'] = got, size
        if state == 'done' and 'total' in layer:
            layer['current'] = layer['total']
        self.report()

    def image_done(self) -> None:
        self.done += 1
        self.total = max(self.total or 0, self.done)
        self.finish({k: self.layers[k] for k in self.image})
        self.image = set()
        self.report()

    @staticmethod
    def finish(layers: dict) -> None:
        for layer in layers.values():
            if layer['state'] in ('pulling', 'waiting'):
                layer['state'] = 'done'
                if 'total' in layer:
                    layer['current'] = layer['total']

    def part(self) -> float:
        """How much of the image the API pulls now has come, by the bytes of its layers whose size is known."""
        sized = [self.layers[k] for k in self.image if 'total' in self.layers[k]]
        size = sum(x['total'] for x in sized)
        return round(sum(x['current'] for x in sized) / size, 3) if size else 0

    def report(self) -> None:
        states = [x['state'] for x in self.layers.values()]
        counts = ', '.join(f'{states.count(k)} {word}' for k, word in self.WORDS if k in states)
        summary = f'{len(states)} layer{"s" if len(states) != 1 else ""}: {counts}' if states else ''
        set_progress(self.step, ', '.join(x for x in (self.current, summary) if x), self.done, self.total, op=self.op,
                     layers=[{'id': k, **v} for k, v in self.layers.items()], part=self.part())


def pull_images(folder: Path, compose_file: str, env_file: str | None, services: list[str] | None = None) -> list[str] | None:
    """The images a pull fetches: those of the (named) services, each once; None when the compose file cannot be
    read."""
    found = service_images(folder, compose_file, env_file)
    if found is None:
        return None
    return sorted({image for name, image in found.items() if services is None or name in services})


def service_images(folder: Path, compose_file: str, env_file: str | None) -> dict[str, str] | None:
    """The services that pull an image, with it, as podman-compose resolves them (the env file's values put into
    the compose file): those neither built here nor kept (pull_policy: never); None when the compose file cannot
    be read."""
    raw = read_plain(folder / compose_file)
    env = read_plain(folder / env_file) if env_file else None
    try:
        data = load_yaml(raw.decode('utf-8')) if raw is not None else None
    except ValueError:                 # not UTF-8, not YAML
        return None
    if not isinstance(data, dict) or not isinstance(data.get('services'), dict):
        return None
    data = preflight.resolve(data, env.decode('utf-8', 'replace') if env is not None else None)
    return {str(name): str(s['image']) for name, s in data['services'].items()
            if isinstance(s, dict) and isinstance(s.get('image'), str) and s['image'] and not s.get('build')
            and s.get('pull_policy') != 'never'}


API_REF = re.compile(r'^(?:[a-z0-9-]+\.[a-z0-9.-]+|localhost)(?::\d+)?/[a-z0-9._/-]+(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}'
                     r'|@sha256:[0-9a-f]{64})?$')


def api_pullable(ref: str) -> bool:
    """A full image name (with its registry) the Docker-compatible API pulls as podman pull would: a short name is
    resolved by the host's registries.conf, which that API does not use."""
    return bool(API_REF.match(ref))


def emit_tail(text, log) -> None:
    """What a stopped command had printed: its last lines go to the log."""
    if isinstance(text, bytes):     # (what a TimeoutExpired carries may be undecoded)
        text = text.decode('utf-8', 'replace')
    for line in (text or '').splitlines()[-MAX_OUTPUT_LINES:]:
        log(line)


def run_compose(folder: Path, compose_file: str, env_file: str | None, args: list[str], log,
                timeout: int | None = None, on_line=None) -> None:
    """Run podman-compose; its output goes to log when it has ended, and to on_line (the progress) line by line while
    it runs."""
    cmd = [*shlex.split(COMPOSE_CMD), '--podman-path', PODMAN_PATH, *in_pod_args(folder, compose_file),
           '-p', folder.name, '-f', compose_file, *(['--env-file', env_file] if env_file else []), *args]
    if timeout is None:
        timeout = LONG_TIMEOUT if args[0] == 'pull' else OP_TIMEOUT
    log('$ podman-compose ' + ' '.join(args))
    op = getattr(RUNNING, 'op', None)
    try:
        proc = subprocess.Popen(cmd, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding='utf-8', errors='replace',
                                **({'start_new_session': True} if hasattr(os, 'killpg') else {}))
    except FileNotFoundError:
        raise StackError(f'podman-compose is not installed ({COMPOSE_CMD})') from None
    if op is not None:
        op.proc = proc                  # cancel ends it from another thread
        if op.cancelled:                # cancelled before it had started
            kill_tree(proc)
    lines: list[str] = []

    def read() -> None:        # a thread: the lines arrive while the command runs (the progress bar)
        for line in proc.stdout:
            lines.append(line.rstrip('\r\n'))
            if on_line is not None:
                try:
                    on_line(lines[-1])
                except Exception:  # noqa: BLE001 - the progress never fails the command
                    pass
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    deadline = time.monotonic() + timeout
    try:
        proc.wait(timeout=timeout)
        reader.join(max(0.0, deadline - time.monotonic()))
        if reader.is_alive():            # the leader exited, a child of it still holds the output pipe
            raise subprocess.TimeoutExpired(cmd, timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        reader.join(KILL_GRACE + 2)      # bounded: a process outside the group may still hold the pipe
        emit_tail('\n'.join(lines), log)
        if op is not None and op.cancelled:
            raise StackError(CANCELLED) from None
        waiting = not_ready(folder.name)
        raise StackError(f'podman-compose {args[0]} did not finish in {duration(timeout)}'
                         + (f'; not ready: {", ".join(waiting)}' if waiting else '')) from None
    except BaseException:
        kill_tree(proc)
        raise
    finally:
        if op is not None:
            op.proc = None
    if op is not None and op.cancelled:
        emit_tail('\n'.join(lines), log)
        raise StackError(CANCELLED)
    for line in lines:
        log(line)
    if proc.returncode:
        raise StackError(f'podman-compose {args[0]} failed (exit code {proc.returncode})')

def check_config(folder: Path, compose_file: str, env_file: str | None) -> None:
    """podman-compose reads the compose and env file (read-only, `config`); StackError when it cannot."""
    out: list[str] = []
    try:
        run_compose(folder, compose_file, env_file, ['config'], out.append, timeout=60)
    except StackError as exc:
        raise StackError(f'{exc}: ' + ' | '.join(out[-5:])) from None


def record_dir(folder: Path) -> Path:
    """Where the files of the stack's last deploy are kept: in the page's data folder, since a container that
    mounts its stack's folder can write everything in it."""
    return DATA / 'deployed' / folder.name


def _remove(path: Path) -> None:
    try:
        if path.is_symlink():
            path.unlink()               # never followed
        elif path.exists():
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


def drop_legacy_record(folder: Path) -> None:
    _remove(folder / DEPLOYED)


def drop_record(folder: Path) -> None:
    final = record_dir(folder)
    _remove(final)
    _remove(final.with_name(final.name + '.new'))
    drop_legacy_record(folder)


def write_record(folder: Path, snap: dict[str, bytes | None], compose_file: str, log=None) -> bool:
    """Keep these files as the ones the stack's last deploy used (whole or not at all). A file that could not be
    read (too large, no regular file) is left out, and log says so; without the compose file there is no record.
    A record that cannot be written is no reason to fail a deploy that has run: there is none then."""
    final = record_dir(folder)
    new = final.with_name(final.name + '.new')
    try:
        if snap.get(compose_file) is None:
            raise OSError(f'{compose_file} could not be read')
        final.parent.mkdir(parents=True, exist_ok=True)
        _remove(new)
        new.mkdir()
        for fname, data in snap.items():
            if data is None:
                if log is not None:
                    log(f'warning: {fname} is not kept in the record of this deploy (no regular file of at most '
                        f'{MAX_FILE // 1024} KiB)')
                continue
            (new / fname).write_bytes(data)
        _remove(final)
        os.replace(new, final)
        return True
    except OSError as exc:
        _remove(new)
        _remove(final)
        if log is not None:
            log(f'warning: the record of this deploy could not be written ({exc}): the stack shows Unknown')
        return False


def save_deployed(folder: Path, compose_file: str, env_file: str | None, log=None, snap=None) -> None:
    """Keep the files this deploy used: snap (what was read right before the containers were brought up), or the
    folder's files as they are now. The leftover of older versions in the stack's folder goes."""
    write_record(folder, snapshot(folder, compose_file, env_file) if snap is None else snap, compose_file, log)
    drop_legacy_record(folder)


def diff_lines(path: Path) -> list[str]:
    """The file's lines for a diff; one line saying so when something is there that read_plain does not read."""
    data = read_plain(path)
    if data is None:
        return [f'(not read: a link, or larger than {MAX_FILE // 1024} KiB)'] if os.path.lexists(path) else []
    return data.decode('utf-8', 'replace').splitlines()


def deployed_diff(folder: Path, compose_file: str, env_file: str | None, label: str) -> dict | None:
    """The last deploy's files against the folder's (deployed -> label): {'compose', 'env', 'files': {name: diff}}
    (a file new or removed since the deploy diffs from / to empty); None without a record."""
    record = record_dir(folder)
    if not plain_file(record / compose_file) or (env_file and not plain_file(record / env_file)):
        return None

    def udiff(fname: str | None) -> str:
        if not fname:
            return ''
        return '\n'.join(difflib.unified_diff(diff_lines(record / fname), diff_lines(folder / fname), f'deployed: {fname}',
                                              f'{label}: {fname}', lineterm=''))

    names = set(stack_file_names(folder, compose_file, env_file)) | set(stack_file_names(record, compose_file, env_file))
    return {'compose': udiff(compose_file), 'env': udiff(env_file), 'files': {n: udiff(n) for n in sorted(names)}}


def has_differences(d: dict) -> bool:
    return bool(d['compose'] or d['env'] or any(d['files'].values()))
