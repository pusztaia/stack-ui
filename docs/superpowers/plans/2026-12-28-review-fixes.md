# Review Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the nine confirmed findings of the 2026-12-28 review of Stack UI 1.2.0.

**Architecture:** One task per finding, each a small change in the existing module with a test that fails first. No new module, no new dependency, no new setting.

**Tech Stack:** Python 3.14 (standard library, PyYAML), the single `page.html`, `unittest` with the mock libpod and fake podman-compose.

**Spec:** the findings below (the review report is not a file); finding N is Task N.

## Global Constraints

- Repository content (code, comments, docs, commit messages) is English.
- Commit, push, tag, version bump and release only on the owner's word; no `Co-Authored-By` line.
- Never test against the real Pi or a real Podman, not even in WSL.
- Do not touch `stacks/` or `backup/`.
- Write the failing test first and watch it fail; files whose line endings matter are written with `write_bytes`.
- After the changes: `python -m ruff check .`, `python tools/test.py`, `python tools/test.py --wsl`, all clean.
- Each task adds one line under `## Unreleased` in `CHANGELOG.md` (Task 1 creates the heading).
- A commit step per task is `git commit -m "<message given in the task>"`, run only when the owner has said to commit.

## Review Focus

- A reverse proxy without `STACK_UI_TRUSTED_PROXIES` (or rootless port forwarding): every browser shares one address. Normal use with several tabs must not hit the per-address limit (Task 2 keeps it at 16 and documents it).
- A compose file that is larger than 512 KiB or a link: the other stacks' lists keep working and the page says why this one cannot be deployed (Task 7).
- A compose file that is not UTF-8 (an old Windows editor): every list still loads (existing `NotUtf8Test`, must stay green after Task 7).
- `install-pi.py --update` when `up` fails after the old container was removed: the script ends with the "Look at: ... logs" message, not silently (existing behaviour of the health check after `Start`; Task 3 keeps it).
- A roll back whose restore of the originals fails too (full disk): the first error is still the one reported (Task 8).

---

### Task 1: A protected container is not restarted through its stack

**Files:**
- Modify: `stack_ui/stackops.py` (`restart`), `stack_ui/page.html` (the container row in `tabSummary`)
- Test: `tests/test_containers.py`, `tests/test_page.py`

**Interfaces:**
- Consumes: `podman_objects.is_protected(c: dict, own_projects: set[str]) -> bool`, `core.self_projects()`.

- [ ] **Step 1: Tests.** In `ContainersTest`: `test_a_protected_container_is_not_restarted_through_a_stack`: make stacks `stack-ui` and `other`, both with a compose file naming `container_name: stack-ui`; for each, `stackops.restart(name, {'container': 'stack-ui'})` raises `ValueError` matching `protected`, and the mock container got no restart. In `test_page.py`: the page's `tabSummary` renders the `data-act="restart"` button only under `s.protected ? ''`.
- [ ] **Step 2:** `python tools/test.py containers page`: both new tests FAIL.
- [ ] **Step 3:** In `restart`, after the container is found and before `container_action`: `if is_protected(found, self_projects()): raise ValueError(...)` with the wording of `core.refuse_protected` ("is protected (this page itself, or STACK_UI_PROTECTED)"). Import `is_protected` from `.podman_objects` (same layer). In the page, leave the Restart button out when `s.protected`; the Logs button stays.
- [ ] **Step 4:** `python tools/test.py containers page page_logic page_escape`: PASS.
- [ ] **Step 5: See it.** Mock demo with a protected stack, its Containers tab at the 8 sizes of the owner's devices (375×812, 812×375, 393×852, 852×393, 440×956, 956×440, 820×1180, 1180×820): the row keeps its layout without the button.
- [ ] **Step 6: Commit** `Page: a protected container is not restarted through its stack`

### Task 2: One address cannot take every connection

**Files:**
- Modify: `stack_ui/server.py` (`Server`), `docs/HOWTO.md` (Security, and the `STACK_UI_TRUSTED_PROXIES` row)
- Test: `tests/test_connections.py`

**Interfaces:**
- Produces: `server.MAX_PER_ADDRESS = 16`.

- [ ] **Step 1: Tests.** `test_one_address_cannot_take_every_connection`: patch `MAX_PER_ADDRESS` to 2, hold two silent connections, a third `GET /session` is closed without an answer; after closing one, a new request is answered. `test_a_trusted_proxy_is_not_limited_per_address`: the same with `Config.trusted_proxies = parse_proxies('127.0.0.1')`: the third is answered 200.
- [ ] **Step 2:** `python tools/test.py connections`: the first FAILS.
- [ ] **Step 3:** `Server` keeps `dict[str, int]` of open connections per `client_address[0]` under a `threading.Lock`. `process_request` closes the request when the address already holds `MAX_PER_ADDRESS`, unless it is in `Config.trusted_proxies` (`plain_address`, as `from_trusted_proxy` does); `process_request_thread`'s `finally` counts it down and drops the zero entry. The total limit of 64 stays. Comment: `# shortcut: a per-address cap, no overall deadline for the headers; add one if several addresses trickle`.
- [ ] **Step 4:** `python tools/test.py connections login_throttle live_logs`: PASS.
- [ ] **Step 5:** HOWTO: at most 16 connections per address; a reverse proxy must be named in `STACK_UI_TRUSTED_PROXIES`.
- [ ] **Step 6: Commit** `Server: at most 16 open connections per address`

### Task 3: An update recreates the page's container

**Files:**
- Modify: `tools/install-pi.py` (the `Start` step, the header comment of the compose file, the "already runs" message), `docs/HOWTO.md` (the two update commands, near "Updates:" and "or on the host")
- Test: `tests/test_install_pi.py` (`RemoteScriptTest`)

- [ ] **Step 1: Test.** `test_an_update_recreates_the_container`: run the script with `--rootless`, then `--rootless --update`; the log contains `compose -f compose.yaml up -d --force-recreate`.
- [ ] **Step 2:** `python tools/test.py install_pi`: FAIL.
- [ ] **Step 3:** `$C -f compose.yaml up -d --force-recreate`. Every written "pull, then up -d" update command becomes `up -d --force-recreate` (podman-compose does not see that the image changed).
- [ ] **Step 4:** `python tools/test.py install_pi`: PASS.
- [ ] **Step 5: Commit** `install-pi: an update recreates the container`
- [ ] **Step 6: For the owner, on the Pi** (read-only, to confirm the finding): `sudo podman ps --filter name=stack-ui --format "{{.Image}} {{.CreatedAt}}"` and `podman-compose --version`.

### Task 4: The API token cannot set a protected secret

**Files:**
- Modify: `stack_ui/podman_objects.py` (`secret_save`), `docs/HOWTO.md` (section 15, what the token opens)
- Test: `tests/test_containers.py` (`ContainersTest`)

**Interfaces:**
- Consumes: `activity.ACTOR.source` (`'script'` for an API token request, set in `Handler.api`).

- [ ] **Step 1: Test.** With `activity.ACTOR.source = 'script'` (restored by `addCleanup`), `secret_save({'name': 'stack-ui-password', 'value': 'x', 'replace': True})` raises `ValueError` matching `signed in on the page`, and the mock's secret keeps its bytes; with `'page'` it is replaced.
- [ ] **Step 2:** run that module: FAIL.
- [ ] **Step 3:** In `secret_save`: refuse when `name in PROTECTED_SECRETS` and the source is `script`, create and replace alike (import `activity` from the package).
- [ ] **Step 4:** run again: PASS.
- [ ] **Step 5:** HOWTO section 15: the token cannot set the page's password; it can still deploy any compose file, so it is as powerful as root on the host: keep it like a password.
- [ ] **Step 6: Commit** `Secrets: the API token cannot set a protected secret`

### Task 5: Invalid YAML does not answer 500

**Files:**
- Modify: `stack_ui/stacks.py` (`external_secrets`)
- Test: `tests/test_preflight.py` (`DeployTest`)

- [ ] **Step 1: Test.** A stack with `services:\n  web: [unclosed\n`: `st.plan(f, 'compose.yaml', '.env')` returns, with `missing_secrets == []` and `errors == []`.
- [ ] **Step 2:** `python tools/test.py preflight`: FAIL with `yaml.parser.ParserError`.
- [ ] **Step 3:** `external_secrets` returns `[]` on `yaml.YAMLError`: the rule of `preflight.check` stays ("what does not parse is left to podman-compose to report"), and its message reaches the deploy log.
- [ ] **Step 4:** `python tools/test.py preflight`: PASS.
- [ ] **Step 5: Commit** `Plan: a compose file that is not YAML no longer answers 500`

### Task 6: One odd registry answer does not end the update check

**Files:**
- Modify: `stack_ui/registry.py` (`check_ref`)
- Test: `tests/test_registry_safety.py`

- [ ] **Step 1: Test.** `registry_fetch` patched to (a) return an index media type with body `b'[]'` for a digest not held locally, (b) raise `http.client.IncompleteRead(b'')`: `check_ref` returns `((), message)` with `message.startswith('registry: ')` both times.
- [ ] **Step 2:** `python tools/test.py registry_safety`: FAIL with `AttributeError` / `IncompleteRead`.
- [ ] **Step 3:** The last `except` of `check_ref` also takes `http.client.HTTPException, AttributeError, TypeError, KeyError`.
- [ ] **Step 4:** `python tools/test.py registry_safety registry_login`: PASS.
- [ ] **Step 5: Commit** `Update check: a registry's odd answer fails that image only`

### Task 7: Stack files are read with a size limit and without following a link

**Files:**
- Modify: `stack_ui/stacks.py` (new `read_text_plain`; `stack_files`, `plan`, `in_pod_args`, `images_ready`, the `read` in `deployed_diff`), `stack_ui/rollback.py` (the `read` in `diff`), `stack_ui/podman_objects.py` (`secret_refs`), `docs/HOWTO.md` (How stacks are found)
- Test: `tests/test_file_safety.py`

**Interfaces:**
- Produces: `stacks.read_text_plain(path: Path, errors: str = 'strict') -> str`: `read_plain(path)` decoded as UTF-8; raises `OSError` when `read_plain` gives `None`, so the callers' `except OSError` clauses keep working.
- `client/stack-ui-client.py` stays as it is: it reads the user's own folder and never sends `stack.json`; `tests/test_client.py` must stay green.

- [ ] **Step 1: Tests** (new class `BigAndLinkedFileTest`): a `stack.json` of `MAX_FILE + 1` bytes → `st.stack_files(folder) is None`; a `stack.json` that is a link (helper `link`, skipped where links are not allowed) → `None`; a compose file of `MAX_FILE + 1` bytes beside a second, good stack → `st.plan` of the big one raises `ValueError` matching `larger than`, `secret_list()` still answers and `st.in_pod_args` returns `['--in-pod', 'false']`.
- [ ] **Step 2:** `python tools/test.py file_safety` and with `--wsl`: FAIL.
- [ ] **Step 3:** `stack_files`: when `manifest` is a link or a file, its bytes come from `read_plain`; `None` → not a stack. `plan` turns the `OSError` of the compose file into `ValueError('the compose file is a link, no regular file, or larger than 512 KiB')`; an unreadable env file stays `None`. The other callers replace `.read_text(...)` with `read_text_plain(...)`; the two `diff` readers catch `OSError` and give `[]`.
- [ ] **Step 4:** `python tools/test.py` and `--wsl`: PASS.
- [ ] **Step 5:** HOWTO: a `stack.json` that is a link, or a stack file over 512 KiB, is not read.
- [ ] **Step 6: Commit** `Stack files: read with a size limit, links not followed`

### Task 8: A failed roll back leaves no file half restored

**Files:**
- Modify: `stack_ui/lifecycle.py` (`roll_back`)
- Test: `tests/test_rollback.py` (`RollBackTest`)

- [ ] **Step 1: Test.** `test_a_failed_second_write_puts_the_first_file_back`: write a new `.env` before `update_to_v2`, so that both it and the compose file differ from the point; call `roll_back` with a `write_file` that calls the real one, then raises `OSError` on its second call only; `StackError` is raised, and both files hold their pre-roll-back bytes.
- [ ] **Step 2:** `python tools/test.py rollback`: FAIL (the first file stays restored).
- [ ] **Step 3:** Before each write keep `st.read_plain(folder / fname)`; in the existing `except st.StackError` branch, write the kept texts back with `write_file` (newest first), then remove files that did not exist. Each restore is in its own `try` that only logs (`log(f'  could not put {fname} back: {exc}')`), so the first error is the one raised. Docstring: "files already written are put back".
- [ ] **Step 4:** `python tools/test.py rollback rollback_server`: PASS.
- [ ] **Step 5: Commit** `Roll back: a failed write puts the earlier files back`

### Task 9: `chmod` of a script cannot be redirected by a link

**Files:**
- Modify: `stack_ui/stacks.py` (`write_atomic`), `stack_ui/stackfiles.py` (`write_file`)
- Test: `tests/test_file_safety.py`

**Interfaces:**
- Produces: `write_atomic(path: Path, text: str, mode: int | None = None) -> None`: `mode` is set on the open new file (`os.fchmod`) before it is renamed over `path`.

- [ ] **Step 1: Test.** `test_the_mode_of_a_script_is_never_set_by_path`: patch `os.chmod` to fail the test when called, then `write_file(folder / 'run.sh', 'echo hi\n')`; on Linux also assert `stat.S_IMODE(path.stat().st_mode) == 0o755`.
- [ ] **Step 2:** `python tools/test.py file_safety`: FAIL.
- [ ] **Step 3:** `write_file` passes `mode=0o755 if path.name.endswith('.sh') else None` and drops its `os.chmod`. The `chmod` in `upload` stays: it works in a new random folder no container mounts.
- [ ] **Step 4:** `python tools/test.py file_safety stack_files` and `--wsl`: PASS.
- [ ] **Step 5: Commit** `Scripts: the mode is set on the new file, not by path`
