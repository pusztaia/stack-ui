# CLAUDE.md

Guidance for Claude Code in this repository: **Stack UI**, a web page that manages the podman-compose stacks of a
Podman host (the owner runs it on a Raspberry Pi 4 with rootful Podman). Python 3.14 (the image's), standard library and PyYAML
only; the page is one HTML file with inline CSS and JavaScript, no build step. `stacks/` (the Pi's stack modules)
has its own `stacks/CLAUDE.md` and is gitignored: never commit, push or publish anything from it.

## Working agreements

- The owner writes in Hungarian: answer in Hungarian. Everything in the repository (code, comments, docs, commit
  messages) stays English.
- Commit, push and tag only when the owner says so; they say each one separately. A version bump, a release, a
  change to the repository's GitHub settings and anything sent to GitHub (PR comments, closing PRs) also need their word.
- No `Co-Authored-By` (or any other Claude attribution) line in commit messages.
- Never test against the real Pi or a real Podman, not even in WSL: the tests use a mock libpod and a fake
  podman-compose. Commands for the Pi go to the owner to run.
- No secrets in compose or env files (the page refuses them). Do not bring up HTTPS / a reverse proxy for the page
  unless asked; the in-browser container terminal is parked; outgoing notifications were dropped.

## Layout

`stack_ui/`, lowest layer first; a module imports only from its own row or the rows above it:

| module | |
|---|---|
| `podman_api.py` | the libpod REST API over the socket (a pull with each layer's bytes: its Docker-compatible API) |
| `preflight.py`, `health.py` | compose checks before a deploy; host health numbers |
| `stacks.py` | which folders are stacks, podman-compose (`run_compose`, its output read line by line), the progress of the running change (`set_progress`, `PullProgress`), the record of the last deploy (`STACK_UI_DATA/deployed/`), drift |
| `rollback.py`, `schedule.py`, `activity.py`, `links.py` | the rollback point (`STACK_UI_DATA/rollback/`); the daily check's state, the approved hashes (`schedule.json`); the Activity log and its watcher (`activity.jsonl`; `core.operation` writes every change); the Links view's hidden and added links (`links.json`) |
| `lifecycle.py` | deploy, start / stop / delete, roll back: everything around them |
| `core.py` | the shared settings, the one change lock (`operation()`, `Conflict`, `CURRENT`), protected stacks |
| `backups.py` | the backup of the data folder (download, or `STACK_UI_BACKUP_DIR`) |
| `auth.py` (and `qr.py`, the QR code of the two-step key), `stackfiles.py`, `stackops.py`, `registry.py`, `usage.py`, `image_ops.py`, `podman_objects.py`, `autoupdate.py` | the parts behind the routes |
| `server.py` | HTTP: sign-in, sessions, the route table `ROUTES`, start-up |

`page.html` is the whole front end. `client/stack-ui-client.py` deploys from a script (API token). `tools/`:
`install-pi.py` (SSH installer), `release-notes.py` (a version's CHANGELOG section), `bump.py` (the version bump),
`podman-sample.py` (a real Podman's answers as a test fixture), `test.py` (the test modules side by side). `docs/superpowers/`: specs
and plans of the larger changes. `docs/HOWTO.md` is the user guide (the steps, then the Reference: every feature,
the configuration, security, backup); `README.md` stays a short overview that links to it. A feature change updates
the HOWTO.

Rules the code relies on:

- **A value that changes while the page runs, or that a test sets, is read through its module** (`core.CURRENT`,
  `core.SOURCE`, `core.PROTECTED`, `auth.SETTINGS_FILE`, `registry.updates`, ...), never copied with
  `from .x import name`. `server.py` star-imports the parts only so the handler and the tests find the names.
- **The data folder is named once:** `stacks.DATA` (`STACK_UI_DATA`); every module reads `st.DATA`, so a test
  points it away from `/data` with one patch (`tests/support.py`). `tests/test_isolation.py` keeps it so.
- **Threat model:** a container that mounts its stack's folder can write everything in it, and the page acts as
  root. Nothing in a stack's folder is trusted as the page's own state: the deploy record, rollback points, hashes
  and settings live in `STACK_UI_DATA`. Files are read once, without following a link (`stacks.read_plain`).
- **Routes** are lines of `ROUTES` in `server.py`; `page_only=True` keeps the scripts' API token out (settings,
  schedule, backup, the automatic-update switches). `tests/test_routes.py` lists them.
- Every change of Podman state holds the one change lock (`core.operation`); a second one gets 409 at once.
- **Copies outside the package:** `client/stack-ui-client.py` keeps its own file rules (`tests/test_client.py` keeps
  them equal); `stacks/stack-ui/install-stack-ui.py` signs in through `/login` to make the API token. A change to
  either reaches them too.

## Tests

```bash
python tools/test.py                           # the whole suite, its modules side by side: about 35 s on Windows; prints only failures and the Ran / OK lines
python tools/test.py --wsl                     # the same on Linux (WSL), on a temp copy without .git and stacks/: about 18 s
python tools/test.py power_queue page          # only these modules: while working on a change, before the whole suite
python -m ruff check .                         # the linter CI runs first (ruff.toml; `pip install -r requirements-dev.txt`): run it before a commit
```

- Run the whole suite after every change and again after a version bump, on Windows **and** on Linux
  (`--wsl`). Windows skips the link and FIFO tests; Linux runs them. Do not pipe the runner's output through
  `tail` or into a file: it is already short (a failure shows only unittest's FAIL / ERROR blocks).
- `tests/support.py`: `Base` gives each test its own stacks folder, data folder (`STACK_UI_DATA` and the settings
  file point into it, so no test can write the real `/data`), mock libpod and fake podman-compose.
  `fresh_server()` reloads every server part in order; use it instead of `importlib.reload`. A Podman that does not
  answer: patch `podman_api._connection` with `podman_refuses`, never a closed port (2 s on Windows, a whole timeout in WSL).
- `tests/fixtures/podman-5.7/`: what the Pi's real Podman answered, cut down and renamed by `tools/podman-sample.py`;
  `tests/test_podman_sample.py` runs the page's checks on it, and keeps the mock's container fields the same as the
  real ones. To take a new sample (a new Podman), the owner runs on the Pi, read-only:
  `S=/run/podman/podman.sock; B=http://d/v4.0.0/libpod; sudo curl -s --unix-socket $S "$B/containers/json?all=true"`
  (and `/version`, `/containers/stats?stream=false`, `/containers/<name>/json` for each) into `stacks/_podman-sample/`
  (ignored: it holds env values and mounts); never commit the raw files.
- `tests/page_logic.js`: the page's script run in Node (a DOM that swallows everything) with checks on its own
  functions; `tests/test_page_logic.py` runs it (skipped without Node).
- `tests/page_escape.js`: the page's script run in Node against a real test server that holds hostile text (names, labels,
  ports, compose content, Podman's error messages); it records every HTML string a view builds. `tests/test_page_escape.py`
  fails when the raw text reaches the HTML (skipped without Node) and when a view that should show it shows nothing. A view that
  gets a new place for server data: add its route to `DATA_ROUTES` there and put the data into `setUp`.
- Write the failing test first and watch it fail. In tests write files with `write_bytes` when line endings
  matter (`write_text` gives CRLF on Windows).
- The page: `tests/test_page.py` checks strings in it; check its script with `node --check`; look at a change in
  the browser with a mock demo (a small script that starts `server.Handler` on the mock libpod). A click on a
  download button in the browser pane saves a real file into the owner's Downloads folder: delete it afterwards.
- The page's colours are tokens on `:root` and `:root[data-theme="light"]`; `tests/test_page.py` computes the light
  theme's state-tag contrast (4.5:1). The mock demo: `tests/mock_libpod.MockPodman` + `lifecycle.deploy(..., pull=False)`,
  `Config.password_hash = ''`, `registry.updates` patched for the image column.

## Release

1. `CHANGELOG.md`: the changes under `## Unreleased`.
2. `python tools/bump.py X.Y.Z`: that heading becomes `## X.Y.Z` and `stack_ui/__init__.py` says `__version__ = 'X.Y.Z'`
   (refused when there is nothing to release or the version does not go up); run the whole suite again.
   Numbering (the owner's rule): the last number goes up to 20, then the middle one: 1.1.20 is followed by 1.2.0,
   1.2.20 by 1.3.0.
3. Commit, push `main`, then tag `vX.Y.Z` and push the tag (each on the owner's word).
4. The tag runs `.github/workflows/release.yml`: tests, the image for amd64 and arm64 on `ghcr.io/pusztaia/stack-ui`
   (tags `X.Y.Z`, `X.Y`, `X`, `latest`), then the GitHub release with the version's CHANGELOG section, marked latest.
   `test.yml` runs the tests on Python 3.14 and builds and starts the image on every push to a branch and every pull
   request (a tag gets them through `release.yml`).

`main` has a ruleset: no force push, no deletion. Only `main` exists; branches of merged or closed work are deleted.
