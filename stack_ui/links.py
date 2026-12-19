"""The Links view's own state: the automatic links hidden ("<container>:<host port>"), the links added by hand
({name, url, icon?}) and the icons set by hand for automatic links ({"<container>:<host port>": url}), in
STACK_UI_DATA/links.json, never in a stack's folder. The automatic links themselves are the running containers'
published TCP ports (GET /api/containers): the page builds them.
See docs/superpowers/specs/2026-12-19-links-design.md."""
import json
import os
import re
import threading
from urllib.parse import urlsplit

from . import stacks as st

FILE = 'links.json'
MAX_FILE = 256 * 1024
MAX_LINKS, MAX_NAME, MAX_URL = 200, 80, 2000
HIDDEN = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,254}:\d{1,5}$')
LOCK = threading.Lock()


def _hidden(item) -> str:
    if not isinstance(item, str) or not HIDDEN.match(item) or not 0 < int(item.rsplit(':', 1)[1]) < 65536:
        raise ValueError(f'a hidden link is "<container>:<port>", not {str(item)[:60]!r}')
    return item


def _web(url: str, what: str) -> str:
    parts = urlsplit(url)
    # http(s) only: a javascript: or data: address would run in the page
    if (len(url) > MAX_URL or parts.scheme.lower() not in ('http', 'https') or not parts.netloc
            or re.search(r'[\s<>"\'`]', url)):
        raise ValueError(f'{what}: the address must be an http:// or https:// URL')
    return url


def _added(item) -> dict:
    if not isinstance(item, dict):
        raise ValueError('a link added by hand is {name, url}')
    name, url = str(item.get('name') or '').strip(), str(item.get('url') or '').strip()
    if not name or len(name) > MAX_NAME:
        raise ValueError(f'a link needs a name of at most {MAX_NAME} characters')
    out = {'name': name, 'url': _web(url, f'"{name}"')}
    icon = str(item.get('icon') or '').strip()
    if icon:
        out['icon'] = _web(icon, f'"{name}", its icon')
    return out


def _icons(data: dict, strict: bool) -> dict:
    value = data.get('icons', {})
    if not isinstance(value, dict) or len(value) > MAX_LINKS:
        if strict:
            raise ValueError(f'icons: at most {MAX_LINKS} of "<container>:<port>": address')
        return {}
    out = {}
    for key, url in value.items():
        try:
            out[_hidden(key)] = _web(str(url or '').strip(), f'the icon of {key}')
        except ValueError:
            if strict:
                raise
    return out


def _list(data: dict, key: str) -> list:
    value = data.get(key, [])
    if not isinstance(value, list) or len(value) > MAX_LINKS:
        raise ValueError(f'{key}: a list of at most {MAX_LINKS}')
    return value


def clean(data, strict: bool) -> dict:
    """The state with its entries checked: a bad one is refused (strict, a save) or left out (the file, which
    anything with access to the data folder could have changed)."""
    if not isinstance(data, dict):
        if strict:
            raise ValueError('the links: {hidden, added}')
        data = {}
    out = {'hidden': [], 'added': [], 'icons': _icons(data, strict)}
    for key, check in (('hidden', _hidden), ('added', _added)):
        try:
            items = _list(data, key)
        except ValueError:
            if strict:
                raise
            items = []
        for item in items:
            try:
                value = check(item)
            except ValueError:
                if strict:
                    raise
                continue
            if value not in out[key]:
                out[key].append(value)
    return out


def view() -> dict:
    raw = st.read_plain(st.DATA / FILE, MAX_FILE)
    try:
        data = json.loads(raw) if raw is not None else {}
    except ValueError:
        data = {}
    return clean(data, strict=False)


def save(data) -> dict:
    state = clean(data, strict=True)
    with LOCK:
        st.DATA.mkdir(parents=True, exist_ok=True)
        tmp = st.DATA / f'.{FILE}.tmp'
        if tmp.is_symlink():
            tmp.unlink()
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump(state, fh, ensure_ascii=False)
        os.chmod(tmp, 0o600)
        os.replace(tmp, st.DATA / FILE)
    return state
