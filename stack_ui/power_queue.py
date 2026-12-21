"""Start, stop and restart of several stacks, one after the other: the queue the page shows under the change bar.

The server keeps it, so every tab (and a closed one opened again) sees the same queue. One thread runs it: each item
takes the one change lock like a single start (stackops.stack_action); while another change holds the lock, the
item waits and says why. A waiting item can be taken out; the running one is cancelled like any podman-compose
command (core.cancel_operation), and the queue goes on with the next. Finished items stay until cleared."""
import itertools
import threading
import time

from . import core
from . import stackops

ACTIONS = ('start', 'stop', 'restart')
ACTIVE = ('waiting', 'running')
RETRY = 2.0                  # seconds between asks while another change holds the lock
LOCK = threading.Lock()      # guards ITEMS and WORKER
ITEMS: list[dict] = []
WORKER: threading.Thread | None = None
_IDS = itertools.count(1)


def add(data: dict) -> dict:
    """{action: start | stop | restart, stacks: [names]}: queues each stack not already waiting for the same action.
    Every name is checked first (it exists, it is not protected): a bad one queues nothing."""
    global WORKER
    action, names = data.get('action'), data.get('stacks')
    if action not in ACTIONS:
        raise ValueError(f'unknown action "{action}": start, stop or restart')
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
        raise ValueError('name the stacks: {"stacks": ["name", ...]}')
    for name in names:
        core.find_module(name)           # LookupError: no such stack
        core.refuse_protected(name)
    with LOCK:
        for name in dict.fromkeys(names):
            if not any(i['stack'] == name and i['action'] == action and i['state'] in ACTIVE for i in ITEMS):
                ITEMS.append({'id': next(_IDS), 'stack': name, 'action': action, 'state': 'waiting', 'error': '',
                              'busy': '', 'started': None, 'ended': None, 'cancel': False})
        if WORKER is None:
            WORKER = threading.Thread(target=_run, name='power-queue', daemon=True)
            WORKER.start()
    return view()


def _finish(item: dict, state: str, error: str = '') -> None:
    item.update(state=state, error=error, ended=time.time())


def _run() -> None:
    global WORKER
    while True:
        with LOCK:
            item = next((i for i in ITEMS if i['state'] == 'waiting'), None)
            if item is None:
                WORKER = None
                return
            item.update(state='running', started=time.time())
        try:
            stackops.stack_action(item['stack'], item['action'], {})
        except core.Conflict as exc:      # another change holds the lock: wait for it, saying which
            with LOCK:
                if item['cancel']:
                    _finish(item, 'cancelled')
                else:
                    item.update(state='waiting', busy=str(exc), started=None)
            time.sleep(RETRY)
            continue
        except Exception as exc:  # noqa: BLE001 - one stack's failure is its item's result; the rest still run
            with LOCK:
                _finish(item, 'cancelled') if item['cancel'] else _finish(item, 'failed', str(exc) or type(exc).__name__)
            continue
        with LOCK:
            _finish(item, 'done')


def cancel(data: dict) -> dict:
    """{id} or {all: true}: a waiting item is taken out; the running one's podman-compose command is stopped."""
    with LOCK:
        chosen = [i for i in ITEMS if i['state'] in ACTIVE and (data.get('all') is True or i['id'] == data.get('id'))]
        if not chosen:
            raise core.Conflict('nothing in the queue to cancel: it has already finished')
        running = None
        for item in chosen:
            item['cancel'] = True
            if item['state'] == 'waiting':
                _finish(item, 'cancelled')
            else:
                running = item
    if running is not None:
        _stop(running)
    return view()


def _stop(item: dict, wait: float = 5.0) -> None:
    """Cancel the running item's change. Between the item starting and its change taking the lock there is no change
    to cancel yet: wait for it (or for the item to end, or to go back to waiting behind another change)."""
    kind, deadline = f'stack-{item["action"]}', time.monotonic() + wait
    while item['state'] == 'running' and time.monotonic() < deadline:
        op = core.CURRENT
        if op is not None and (op.kind, op.target) == (kind, item['stack']):
            try:
                core.cancel_operation({'since': int(op.started), 'kind': op.kind, 'target': op.target})
            except core.Conflict:
                pass                      # it ended meanwhile
            return
        time.sleep(0.02)


def clear() -> dict:
    """Drop the finished items (done, failed, cancelled); what waits or runs stays."""
    with LOCK:
        ITEMS[:] = [i for i in ITEMS if i['state'] in ACTIVE]
    return view()


def view() -> dict:
    now = time.time()
    with LOCK:
        return {'items': [{'id': i['id'], 'stack': i['stack'], 'action': i['action'], 'state': i['state'],
                           'error': i['error'], 'busy': i['busy'] if i['state'] == 'waiting' else '',
                           'seconds': int((i['ended'] or now) - i['started']) if i['started'] else None}
                          for i in ITEMS]}
