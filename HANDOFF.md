# Handoff: Stack UI (2026-12-19)

State for the next session. CLAUDE.md has the rules (Hungarian answers, English repository, commit / push / tag /
release only on the owner's word, no Claude attribution, never test against the real Pi or Podman, `stacks/` is
never committed); this file only says where the work stands.

## Where it stands

- Latest release: **1.1.15** (tag `v1.1.15`, image on ghcr.io, GitHub release marked Latest). Nothing
  unreleased; `CHANGELOG.md` has no `## Unreleased`. Only `main` exists on GitHub; no open PR or issue.
- The next release would be **1.1.16** (`python tools/bump.py 1.1.16`, whole suite on Windows and Linux, then
  commit, push, tag, push the tag: each on the owner's word). After 1.1.20 comes 1.2.0.
- Untracked: `backup/` (an `omniroute-module-…` copy, not ours: leave it alone, never commit it).
- Last runs: 718 tests OK on Windows (30 skipped) and on Linux; ruff clean; every GitHub run green.
- CI since `b8fef50`: `test.yml` runs on branch pushes and pull requests only; a tag's tests run inside
  `release.yml` (it calls `test.yml`). A release now shows two runs (main's test, the release), not three: not yet
  seen, the next tag shows it.

## Released 1.1.4 – 1.1.15 (for context)

- 1.1.4: layout and polish from the UI review (side menu scroll, tablet cards, 44 px touch buttons, `.sr` words).
- 1.1.5: the theme set before the page is drawn (`<script id="theme-boot">` in `<head>`: keep its `id`, the tests
  find the main script by a bare `<script>`), the system's light or dark mode followed, font sizes in rem on seven
  `--fs-*` steps.
- 1.1.6 – 1.1.10: the **Links** view (Heimdall's replacement), design in
  `docs/superpowers/specs/2026-12-19-links-design.md` (its "Later additions" list the changes after 1.1.6):
  - every published TCP port of a running container as a link, by stack (panels side by side in CSS columns);
    port 443 / 8443 inside the container opens as https;
  - *Edit*: hide a link (`<container>:<host port>`), show it again, set an icon address; *Add link*: name, address,
    optional icon; removing asks first;
  - search field (Enter opens the first, Esc clears); Settings → *Start page* (Stacks or Links, localStorage
    `stack-ui-start`);
  - icons: loaded by the browser only (the server fetches nothing): the icon set by hand, then `/favicon.ico`,
    `.png`, `.svg`, `/apple-touch-icon.png`, `/web/favicon.ico`, `/images/favicon/favicon.ico`; the first letter
    where none loads;
  - state: `stack_ui/links.py` → `STACK_UI_DATA/links.json` (`hidden`, `added`, `icons`), `GET`/`POST /api/links`,
    page only; every address http(s) only. Tests: `tests/test_links.py`, `page_logic.js`, `page_escape` (`links`).
- 1.1.11: Links icons also from `/icons/favicon-32.png` and `/static/icons/favicon-32.png` (BenchMate, CalorieLog:
  the owner saw both work on the Pi).
- 1.1.12: a whole stack can be restarted (`podman-compose restart`, the same containers, nothing pulled): *Restart*
  on the stack's page (only while it runs), *Restart stack…* in its menu (not for protected stacks). Server:
  `POST /api/stacks/<name>/restart` without `container` → `stackops.stack_action(name, 'restart')`, with one → that
  container only, as before; operation kind `stack-restart` (Activity: *Restart*). Tests: `test_activity.SourceTest`,
  `test_operations`, `page_logic.js` (moreItems).
- 1.1.13: the SIGTERM handler is set before the start-up line is printed (`server.main`): `test_shutdown` sends
  SIGTERM as soon as it reads that line and failed once on CI (exit -15, the v1.1.12 tag's test run); not
  reproduced locally (0 of 40 in WSL, before and after). Dependabot: ruff 0.17.7, `actions/setup-node` 7.2.0.
- 1.1.14: fixes from a rendered UI review: at ~1024 px the last table column gives way (`.ctab` actions
  `minmax(170px, 350px)`, `.conts` `minmax(90px, 170px)`: the buttons wrap instead of scrolling sideways); the
  stack's own button says *Restart all* (*Restart stack* pushed the More button to its own line on a phone); on a
  phone the container card labels *CPU* / *Memory*, the tab is *Compare* (title: Compare with deployed), a stack
  card's checkbox and icon stand next to the name. Tests: `test_page.LayoutTest`.
- 1.1.15: `stacks.kill_tree` waits (up to 1 s) for the leader after SIGKILL: before, a killed podman-compose stayed a
  zombie until the next Popen, and `test_run_compose`'s grace test failed on CI now and then. Deterministic test:
  `test_a_command_killed_after_the_grace_is_reaped_at_once` (POSIX only).

## Open, nothing started

- **Jellyfin and qBittorrent icons still missing on the Pi** (after 1.1.11). Waiting for the owner's output of
  read-only `curl` checks on the Pi (Jellyfin port 8096: the `<link … icon>` of `/web/` and the status of
  `/web/favicon.ico`; qBittorrent port 8080: its `<link … icon>`, and `/images/qbittorrent32.png` with and without a
  foreign `Referer`). Suspicions, unconfirmed: qBittorrent's CSRF check answers 401 to an image request whose
  Referer is another page (fix: `referrerpolicy="no-referrer"` on the `.lk-ico img`) and its icon lives under
  `/images/`; newer Jellyfin keeps its icon elsewhere than `/web/favicon.ico`. Fix with a failing test first.
- **The owner has not chosen the icon rule** for their own apps: 1) every own app also serves its icon at
  `/favicon.ico` (written into `stacks/NEW-STACK.md` and `stacks/CLAUDE.md`, local only; no Stack UI change), or
  2) a compose label `stack-ui.icon: <path>` read by Stack UI (new code; the value is untrusted stack data: validate).
  Homestock and portfolio may still show letters. The Asus router is https with its own certificate: the browser
  refuses its images.
- Ideas raised, not asked for: a "N hidden" hint outside *Edit*; the stack heading as a link to the stack; a tag on
  a restarting or unhealthy container's link; moving added links up and down.
- Not checked on a real device: touch sizes, the tablet layout, the screen-reader words.
- Roadmap: every step is released; only the in-browser container terminal stays parked (the owner's call).

## Checking a page change

- Mock demo: `ui_demo_services.py` in the previous session's scratchpad (may be gone after a reboot): it starts
  `server.Handler` on `tests.mock_libpod.MockPodman` on port 18789. Rebuild it from `tests/support.py` if missing.
  The mock containers publish no ports: for the Links view, replace `api` in the browser console so
  `/api/containers` returns containers with `ports` (`{host, port, container, protocol}`), then call `viewLinks()`.
- On Windows `/proc` is missing, so the line on top stays empty in the demo: set `HOST = {...}; renderHostBar()`.
- In the browser pane, `navigate` before `resize_window`; reset the size with the `desktop` preset afterwards.
- Linux suite: copy the checkout without `.git` and `stacks/` to a temp folder in WSL and run `python3 tools/test.py`
  (from Git Bash call it through PowerShell: `wsl bash ...`).
