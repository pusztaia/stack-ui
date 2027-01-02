"""The settings file (the API token's hash, the two-step sign-in secret, a changed password) and the page password's hash."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

from . import __version__
from . import qr
from . import stacks as st
from .core import Busy

HASH_ITERATIONS = 600_000   # new hashes; an older hash keeps the count it was made with
SETTINGS_FILE = Path(os.environ.get('STACK_UI_SETTINGS_FILE') or st.DATA / 'settings.json')
SETTINGS_LOCK = threading.Lock()
clock = time.time          # the tests set the time
TOTP = {'pending': '', 'used': 0}   # a secret shown but not confirmed yet; the time step of the last code taken
TOTP_LOCK = threading.Lock()
ATTEMPTS: dict[str, list[float]] = {}   # session -> when Settings was given a password or code that was not right
ATTEMPT_LOCK = threading.Lock()
TRIES, WINDOW = 5, 900
CALLER = threading.local()   # .id: the session of this request (server.dispatch sets it)


class Wrong(ValueError):
    """A password or code in Settings that is not right."""


def count_attempt() -> float:
    """Counted before it is checked, so parallel guesses count too; forget_attempt() takes a right one back. Per
    session: a stolen one cannot lock the owner's out."""
    who, now = getattr(CALLER, 'id', ''), clock()
    with ATTEMPT_LOCK:
        for k in [k for k, v in ATTEMPTS.items() if now - v[-1] >= WINDOW]:
            del ATTEMPTS[k]
        recent = [t for t in ATTEMPTS.get(who, []) if now - t < WINDOW]
        if len(recent) >= TRIES:
            raise Busy('too many attempts: wait 15 minutes')
        ATTEMPTS[who] = [*recent, now]
    return now


def forget_attempt(at: float) -> None:
    who = getattr(CALLER, 'id', '')
    with ATTEMPT_LOCK:
        left = ATTEMPTS.get(who, [])
        if at in left:
            left.remove(at)
        if not left:
            ATTEMPTS.pop(who, None)


def settings_copy() -> Path:
    return SETTINGS_FILE.with_name(f'{SETTINGS_FILE.name}.bak')


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def read_settings() -> dict | None:
    """The settings; {} without a file (deleting it resets them); a damaged file is read from its copy, and None
    when that cannot be read either."""
    if not os.path.lexists(SETTINGS_FILE):
        return {}
    data = _read(SETTINGS_FILE)
    return _read(settings_copy()) if data is None else data


def load_settings() -> dict:
    return read_settings() or {}


def write_settings(new: dict) -> None:
    """Replace the settings file, then its copy, each atomically, 0600 (call with SETTINGS_LOCK held)."""
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    for path in (SETTINGS_FILE, settings_copy()):
        _write(path, new)


def _write(path: Path, new: dict) -> None:
    tmp = path.with_name(f'.{path.name}.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(new, fh)
        fh.flush()
        os.fsync(fh.fileno())   # a power cut must not leave an empty file in the old one's place
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def api_token(data: dict) -> dict:
    """A new API token for the deploy scripts (shown once; only its SHA-256 is kept), or {revoke: true}."""
    with SETTINGS_LOCK:
        current = load_settings()
        token = '' if data.get('revoke') else secrets.token_urlsafe(32)
        if token:
            current['api_token_sha256'] = token_hash(token)
        else:
            current.pop('api_token_sha256', None)
        write_settings(current)
    return {'token': token, 'tokenSet': bool(token)}


def bearer_ok(header: str) -> bool:
    if not header.startswith('Bearer '):
        return False
    stored = str(load_settings().get('api_token_sha256') or '')
    return bool(stored) and hmac.compare_digest(token_hash(header[7:].strip()), stored)


def totp_code(secret: str, step: int) -> str:
    """The 6-digit code of a 30 s time step (RFC 6238, SHA-1: what authenticator apps use)."""
    digest = hmac.new(base64.b32decode(secret), step.to_bytes(8, 'big'), hashlib.sha1).digest()
    at = digest[-1] & 15
    return f'{(int.from_bytes(digest[at:at + 4], "big") & 0x7fffffff) % 1_000_000:06d}'


def totp_secret() -> str:
    return str(load_settings().get('totp_secret') or '')


def _step_of(secret: str, code: str) -> int:
    """The time step the code belongs to, one step early or late allowed; 0 for a wrong or used one."""
    code = code.replace(' ', '').encode('utf-8')
    now = int(clock() // 30)
    for step in (now - 1, now, now + 1):
        if step > TOTP['used'] and hmac.compare_digest(totp_code(secret, step).encode(), code):
            return step
    return 0


def use_code(code: str, secret: str = '') -> bool:
    """A right code of the secret (default: the saved one) that was not used before; it is used up."""
    with TOTP_LOCK:
        secret = secret or totp_secret()
        step = _step_of(secret, code) if secret else 0
        if step:
            TOTP['used'] = step
        return bool(step)


def two_step(data: dict) -> dict:
    """{action: start} -> a new secret to put into an authenticator app; {action: enable, code} turns it on once the
    app gives a right code; {action: disable, code}. A lost phone: remove totp_secret from settings.json."""
    action, code = data.get('action'), str(data.get('code') or '')
    on = bool(totp_secret())
    if action == 'start' and not on:
        TOTP['pending'] = base64.b32encode(secrets.token_bytes(20)).decode()
        uri = f'otpauth://totp/Stack%20UI?secret={TOTP["pending"]}&issuer=Stack%20UI'
        return {'secret': TOTP['pending'], 'uri': uri, 'qr': qr.matrix(uri)}
    if action == 'enable' and not on and TOTP['pending']:
        secret, value = TOTP['pending'], TOTP['pending']
    elif action == 'disable' and on:
        secret, value = '', None
    else:
        raise ValueError('two-step sign-in: nothing to do (it is on or off already: reload the page)')
    attempt = count_attempt()
    if not use_code(code, secret):
        raise Wrong('that code is not right: enter the one the app shows now')
    forget_attempt(attempt)
    with SETTINGS_LOCK:
        current = load_settings()
        if value:
            current['totp_secret'] = value
        else:
            current.pop('totp_secret', None)
        write_settings(current)
    TOTP['pending'] = ''
    return {'totp': bool(value)}


def current_password_hash(base: str) -> str:
    """The hash that signs in: the one changed in Settings while it replaces this base (the hash the page started
    with), else the base. So a new password set on the host wins again."""
    data = load_settings()
    return str(data['password_hash']) if data.get('password_hash') and data.get('password_base') == token_hash(base) else base


def change_password(data: dict, base: str) -> None:
    """{current, new, code (with two-step sign-in)}: a stolen session alone cannot change the password."""
    current, new, code = (str(data.get(k) or '') for k in ('current', 'new', 'code'))
    if not base:
        raise ValueError('this page has no password')
    if len(new) < 10:
        raise ValueError('the new password needs at least 10 characters')
    if read_settings() is None:
        raise ValueError('settings.json cannot be read: delete it on the host')
    attempt = count_attempt()
    if not check_password(current, current_password_hash(base)):
        raise Wrong('the current password is not right')
    if totp_secret() and not use_code(code):
        raise Wrong('that code is not right: enter the one the app shows now')
    forget_attempt(attempt)
    hashed = hash_password(new, HASH_ITERATIONS)
    with SETTINGS_LOCK:
        settings = load_settings()
        settings.update(password_hash=hashed, password_base=token_hash(base))
        write_settings(settings)


def settings_view() -> dict:
    return {'tokenSet': bool(load_settings().get('api_token_sha256')), 'totp': bool(totp_secret()), 'version': __version__}


def hash_password(password: str, iterations: int = HASH_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations)
    return f'pbkdf2_sha256${iterations}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}'


def read_password_hash(path: Path) -> str:
    """The last pbkdf2_sha256$ line of the file (prompts or CRs around it are ignored); '' when there is none."""
    lines = [x.strip() for x in path.read_text(encoding='utf-8', errors='replace').splitlines()]
    return next((x for x in reversed(lines) if x.startswith('pbkdf2_sha256$')), '')


def check_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.strip().split('$')
        if algo != 'pbkdf2_sha256':
            return False
        got = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(got, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False
