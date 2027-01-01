"""Checks made before a stack is deployed, from its compose file, its env file and what runs on the host.

check() returns {'errors': [...], 'warnings': [...], 'risks': [...]} (risks: settings that give control of the host). An error is a deploy that would fail (an external network that does
not exist, a host port another container holds); a warning is something likely to go wrong (an image name without a
registry, a variable with no value). The compose file is read the way podman-compose reads it: the env file's values
and the ${VAR:-default} forms are applied first. Anything that does not parse is left to podman-compose to report."""
import posixpath
import re

import yaml

from . import podman_api as pa

WILD = {'', '0.0.0.0', '::'}
VAR = re.compile(r'\$\$|\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?[-?+])([^}]*))?\}|\$([A-Za-z_][A-Za-z0-9_]*)')
PORT = re.compile(r'^(?:(?P<ip>\[[^\]]+\]|[\d.]+):)?(?P<host>\d+)(?:-(?P<host_end>\d+))?:(?P<cont>\d+)(?:-(?P<cont_end>\d+))?$')


def parse_env(text: str | None) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in (text or '').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.removeprefix('export ').partition('=')
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        else:
            value = re.split(r'\s+#', value, maxsplit=1)[0].strip()
        values[key.strip()] = value
    return values


def _interpolate(value: str, env: dict[str, str], unset: dict[str, None]) -> str:
    def one(m: re.Match) -> str:
        if m.group(0) == '$$':
            return '$'
        name, op, arg = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(4), None, None)
        have = name in env
        if op == ':-':
            return env[name] if have and env[name] else arg
        if op == '-':
            return env[name] if have else arg
        if op == ':+':
            return arg if have and env[name] else ''
        if op == '+':
            return arg if have else ''
        if not have:
            unset[name] = None   # a plain ${NAME}, or ${NAME:?error} / ${NAME?error}: nothing to fall back on
        return env.get(name, '')
    return VAR.sub(one, value)


def _resolve(node, env: dict[str, str], unset: dict[str, None]):
    if isinstance(node, str):
        return _interpolate(node, env, unset)
    if isinstance(node, list):
        return [_resolve(x, env, unset) for x in node]
    if isinstance(node, dict):
        return {k: _resolve(v, env, unset) for k, v in node.items()}
    return node


def resolve(data, env_text: str | None):
    """The compose data with the env file's values and the ${VAR:-default} forms put in, as podman-compose reads it."""
    return _resolve(data, parse_env(env_text), {})


def _external_networks(data: dict) -> list[str]:
    declared = data.get('networks')
    names = []
    for key, spec in (declared.items() if isinstance(declared, dict) else []):
        if not isinstance(spec, dict) or not spec.get('external'):
            continue
        external = spec.get('external')
        name = spec.get('name') or (external.get('name') if isinstance(external, dict) else None) or key
        names.append(str(name))
    return names


def _published(service: dict) -> list[tuple[str, int, str]]:
    """(host address, host port, protocol) of every host port the service asks for by number. A range mapped onto a
    range of the same length ("8764-8765:80-81") asks for each of its ports; a host range for one container port
    ("8764-8766:80") lets Podman take any free one of them, so it names no port."""
    found = []
    for item in service.get('ports') or []:
        ip, port, proto = '', 0, 'tcp'
        if isinstance(item, dict):
            ip, proto = str(item.get('host_ip') or ''), str(item.get('protocol') or 'tcp').lower()
            port = int(item['published']) if str(item.get('published') or '').isdigit() else 0
        elif isinstance(item, str):
            spec, _, p = item.partition('/')
            m = PORT.match(spec.strip())
            if m:
                ip, proto = (m.group('ip') or '').strip('[]'), (p or 'tcp').lower()
                first, last = int(m.group('host')), int(m.group('host_end') or m.group('host'))
                count = int(m.group('cont_end') or m.group('cont')) - int(m.group('cont')) + 1
                if last - first + 1 == count and 0 < first <= last <= 65535:
                    found.extend((ip, port, proto) for port in range(first, last + 1))
                continue
        if port:
            found.append((ip, port, proto))
    return found


def _holds(containers: list[dict]) -> list[tuple[str, int, str, str]]:
    held = []
    for c in containers:
        if c.get('State') != 'running':
            continue
        for p in pa.host_ports(c):   # a range libpod merged (8764-8765) holds every port in it
            held.append((p['host_ip'], p['host_port'], p['protocol'].lower(), pa.cname(c)))
    return held


def _short_image(image: str) -> str | None:
    """The full name to write, when the image has no registry in front of it."""
    ref = image.split('@', 1)[0]
    first = ref.split('/', 1)[0] if '/' in ref else ''
    if first and ('.' in first or ':' in first or first == 'localhost'):
        return None
    return ('docker.io/' if '/' in ref else 'docker.io/library/') + ref


# capabilities and host folders that amount to control of the host
CAPS = {'ALL', 'SYS_ADMIN', 'SYS_MODULE', 'SYS_PTRACE', 'SYS_RAWIO', 'DAC_READ_SEARCH', 'BPF'}
SYSTEM_DIRS = ('/bin', '/boot', '/dev', '/etc', '/home', '/lib', '/proc', '/root', '/run', '/sbin', '/sys', '/usr',
               '/var/lib/containers', '/var/run')
HARMLESS = {'/etc/localtime', '/etc/timezone'}
DISKS = re.compile(r'^/dev(/?$|/(sd|hd|vd|mmcblk|nvme|dm-|md|loop|disk|mapper|mem|kmsg))')


def _risky_source(source: str, stacks_dir: str) -> bool:
    """A bind mount's host side that reaches the system, the Podman socket or every stack's files."""
    if source.startswith('~'):
        return True
    if not source.startswith('/'):
        return posixpath.normpath(source or '.').split('/')[0] == '..'   # ./conf is the stack's own; ../ leaves it
    path = '/' + posixpath.normpath(source).lstrip('/')
    if path in HARMLESS:
        return False
    above = path.rstrip('/') + '/'
    return (path.endswith('.sock')
            or any(path == d or path.startswith(d + '/') or d.startswith(above) for d in SYSTEM_DIRS)
            or bool(stacks_dir) and (stacks_dir.rstrip('/') + '/').startswith(above))


def _list(node) -> list:
    return node if isinstance(node, list) else [node] if node else []


def _risks(data: dict, stacks_dir: str) -> list[str]:
    """The settings that let a container take over the host, one line each.

    shortcut: files pulled in with extends / include are not read (only reported); read them if the stacks use them."""
    found: list[str] = []
    volumes = data.get('volumes') if isinstance(data.get('volumes'), dict) else {}
    services = data.get('services') if isinstance(data.get('services'), dict) else {}
    for name, service in services.items():
        if not isinstance(service, dict):
            continue
        says = []
        if str(service.get('privileged')).lower() == 'true':
            says.append('runs privileged')
        if service.get('pid') == 'host':
            says.append("sees and can signal the host's processes (pid: host)")
        for cap in map(str, _list(service.get('cap_add'))):
            if cap.upper().removeprefix('CAP_') in CAPS:
                says.append(f'gets the capability {cap}')
        for opt in map(str, _list(service.get('security_opt'))):
            if opt.replace(':', '=') in ('seccomp=unconfined', 'apparmor=unconfined'):
                says.append(f'turns off a protection ({opt})')
        for device in _list(service.get('devices')):
            device = str(device).split(':')[0]
            if DISKS.match(device):
                says.append(f'gets the device {device}')
        for item in _list(service.get('volumes')):
            if isinstance(item, dict):
                source = str(item.get('source') or '')
            else:
                source, colon, _ = str(item).partition(':')
                if not colon:
                    continue                      # a target only: an anonymous volume
            spec = volumes.get(source)            # a named volume may be a bind mount in disguise
            if isinstance(spec, dict) and isinstance(spec.get('driver_opts'), dict):
                source = str(spec['driver_opts'].get('device') or '')
            named = source in volumes or not source.startswith(('/', '.', '~'))
            if source and not named and _risky_source(source, stacks_dir):
                says.append(f'mounts the host path {source}')
        if 'extends' in service:
            says.append('takes settings from another file (extends), which is not checked')
        found.extend(f'{name}: {what}' for what in says)
    if 'include' in data:
        found.append('the compose file includes other files, which are not checked')
    return found


def check(compose_text: str, env_text: str | None, containers: list[dict], networks: list[str],
          env_known: bool = True, stacks_dir: str = '') -> dict:
    """containers: the containers that are not this stack's own; networks: the names of the host's networks."""
    errors: list[str] = []
    warnings: list[str] = []
    try:
        data = yaml.safe_load(compose_text)
    except yaml.YAMLError:
        return {'errors': errors, 'warnings': warnings, 'risks': []}
    if not isinstance(data, dict):
        return {'errors': errors, 'warnings': warnings, 'risks': []}
    unset: dict[str, None] = {}
    data = _resolve(data, parse_env(env_text), unset)

    for name in _external_networks(data):
        if name not in networks:
            errors.append(f'the external network "{name}" does not exist: create it first (Networks)')

    held = _holds(containers)
    services = data.get('services') if isinstance(data.get('services'), dict) else {}
    for service in services.values():
        if not isinstance(service, dict):
            continue
        for ip, port, proto in _published(service):
            for h_ip, h_port, h_proto, owner in held:
                if h_port == port and h_proto == proto and (ip in WILD or h_ip in WILD or ip == h_ip):
                    msg = f'port {port}/{proto} is already used by the container "{owner}"'
                    if msg not in errors:
                        errors.append(msg)
        image = str(service.get('image') or '')
        if image and service.get('pull_policy') != 'never' and 'build' not in service:
            full = _short_image(image)
            if full:
                warnings.append(f'the image "{image}" has no registry in front of it, so Podman may not find it: '
                                f'write "{full}"')
    for name in unset if env_known else ():
        warnings.append(f'${{{name}}} has no value: the compose file uses it without a default and the env file '
                        f'does not set it')
    return {'errors': errors, 'warnings': warnings, 'risks': _risks(data, stacks_dir)}
