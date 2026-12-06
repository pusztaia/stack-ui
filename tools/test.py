"""The whole test suite with its modules side by side, one process each: the same tests as
`python -m unittest discover -s tests`, several times faster.

    python tools/test.py           # every tests/test_*.py
    python tools/test.py -j 4      # at most 4 modules at once (default: the CPU count)

Prints the output of each module that did not pass, then unittest's own two lines over all of them
(`Ran N tests in S` and `OK (skipped=K)` or `FAILED (...)`); exit 1 when a module did not pass.
Python 3.14+, standard library only."""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAN = re.compile(r'^Ran (\d+) tests? in ', re.M)
RESULT = re.compile(r'^(OK|FAILED)(?: \((.*)\))?\s*$', re.M)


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


def run(module: str) -> tuple[str, subprocess.CompletedProcess]:
    return module, subprocess.run([sys.executable, '-m', 'unittest', module], cwd=ROOT, capture_output=True,
                                  text=True, encoding='utf-8', errors='replace')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('-j', type=int, default=os.cpu_count() or 4, help='modules at once')
    args = parser.parse_args()
    started = time.monotonic()
    total, counts, failed = 0, {}, []
    with ThreadPoolExecutor(max_workers=max(1, args.j)) as pool:
        for module, r in pool.map(run, modules()):
            ran, found, passed = outcome(r.stderr, r.returncode)   # unittest writes its report to stderr
            total += ran
            for k, v in found.items():
                counts[k] = counts.get(k, 0) + v
            if not passed:
                failed.append(module)
                print(f'===== {module} =====\n{r.stdout}{r.stderr}', flush=True)
    print(f'Ran {total} tests in {time.monotonic() - started:.1f}s ({len(modules())} modules)\n')
    if failed:
        counts['modules'] = len(failed)
    detail = ', '.join(f'{k}={v}' for k, v in sorted(counts.items()))
    print(('FAILED' if failed else 'OK') + (f' ({detail})' if detail else ''))
    if failed:
        print('failed: ' + ' '.join(failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
