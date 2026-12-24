"""The whole test suite with its modules side by side, one process each: the same tests as
`python -m unittest discover -s tests`, several times faster.

    python tools/test.py                 # every tests/test_*.py
    python tools/test.py power_queue page  # only tests/test_power_queue.py and tests/test_page.py
    python tools/test.py -j 4            # at most 4 modules at once (default: the CPU count)
    python tools/test.py --wsl           # the same in WSL, on a copy without .git and stacks/ (from Windows)

Prints only the failures of each module that did not pass (unittest's FAIL / ERROR blocks, or the end of
the output of one that crashed), then two lines over all of them (`Ran N tests in S` and `OK (skipped=K)`
or `FAILED (...)`); exit 1 when a module did not pass. Short on purpose: an agent reads all of it.
Python 3.14+, standard library only."""
import argparse
import os
import re
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAN = re.compile(r'^Ran (\d+) tests? in ', re.M)
RESULT = re.compile(r'^(OK|FAILED)(?: \((.*)\))?\s*$', re.M)
BLOCKS = re.compile(r'^={70}\n(?:FAIL|ERROR|UNEXPECTED SUCCESS):.*?(?=^-{70}\nRan |\Z)', re.M | re.S)
TAIL = 30   # lines shown of a module that crashed before its report


def modules() -> list[str]:
    """Every test module, the largest first: they take longest, so they start before the small ones."""
    files = sorted((ROOT / 'tests').glob('test_*.py'), key=lambda p: p.stat().st_size, reverse=True)
    return [f'tests.{p.stem}' for p in files]


def outcome(output: str, returncode: int) -> tuple[int, dict[str, int], bool]:
    """(tests run, counts such as skipped / failures / errors, passed) from a module's unittest output; one that
    stopped before its summary, or exited non-zero, did not pass."""
    ran, result = RAN.findall(output), RESULT.findall(output)
    if not ran or not result:
        return 0, {}, False
    status, detail = result[-1]
    counts = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', detail)}
    return int(ran[-1]), counts, status == 'OK' and returncode == 0


def chosen(names: list[str]) -> list[str]:
    """Module names from the command line: `power_queue`, `test_power_queue` or `tests.test_power_queue`."""
    known, picked = set(modules()), []
    for name in names:
        module = 'tests.test_' + name.removeprefix('tests.').removeprefix('test_')
        if module not in known:
            sys.exit(f'no test module {name!r}')
        picked.append(module)
    return picked


def report(output: str) -> str:
    """What to show of a module that did not pass: its failures without the warnings and dots around them."""
    blocks = BLOCKS.findall(output)
    if blocks:
        return ''.join(blocks).rstrip() + '\n'
    return '\n'.join(output.rstrip().splitlines()[-TAIL:]) + '\n'


def wsl_path(path: str) -> str:
    drive, rest = path.replace('\\', '/').split(':', 1)
    return f'/mnt/{drive.lower()}{rest}'


def in_wsl(args: list[str]) -> int:
    """The suite in WSL on a fresh copy of the checkout (Linux runs the link and FIFO tests Windows skips)."""
    script = ('set -e; D=$(mktemp -d /tmp/stack-ui-test.XXXXXX); trap \'rm -rf "$D"\' EXIT; '
              f'cd {shlex.quote(wsl_path(str(ROOT)))}; '
              'tar -c --exclude=.git --exclude=__pycache__ --exclude=stacks --exclude=.superpowers --exclude=backup . '
              '| tar -x -C "$D"; cd "$D"; python3 tools/test.py ' + ' '.join(map(shlex.quote, args)))
    return subprocess.run(['wsl', '--exec', 'bash', '-c', script]).returncode


def run(module: str) -> tuple[str, subprocess.CompletedProcess]:
    return module, subprocess.run([sys.executable, '-m', 'unittest', module], cwd=ROOT, capture_output=True,
                                  text=True, encoding='utf-8', errors='replace')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('-j', type=int, default=os.cpu_count() or 4, help='modules at once')
    parser.add_argument('--wsl', action='store_true', help='run it in WSL on a copy of the checkout')
    parser.add_argument('names', nargs='*', help='only these modules (power_queue, test_page, ...)')
    args = parser.parse_args()
    sys.stdout.reconfigure(errors='replace')   # a failure's text may not fit a Windows console's code page
    if args.wsl:
        return in_wsl([f'-j{args.j}', *args.names])
    selected = chosen(args.names) if args.names else modules()
    started = time.monotonic()
    total, counts, failed = 0, {}, []
    with ThreadPoolExecutor(max_workers=max(1, args.j)) as pool:
        for module, r in pool.map(run, selected):
            ran, found, passed = outcome(r.stderr, r.returncode)   # unittest writes its report to stderr
            total += ran
            for k, v in found.items():
                counts[k] = counts.get(k, 0) + v
            if not passed:
                failed.append(module)
                print(f'===== {module} =====\n{report(r.stdout + r.stderr)}', flush=True)
    print(f'Ran {total} tests in {time.monotonic() - started:.1f}s ({len(selected)} modules)\n')
    if failed:
        counts['modules'] = len(failed)
    detail = ', '.join(f'{k}={v}' for k, v in sorted(counts.items()))
    print(('FAILED' if failed else 'OK') + (f' ({detail})' if detail else ''))
    if failed:
        print('failed: ' + ' '.join(failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
