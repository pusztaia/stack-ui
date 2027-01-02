# Handoff: Stack UI (2027-01-02, after 1.2.9)

State for the next session. CLAUDE.md has the rules (Hungarian answers, English repository, commit / push / tag /
release only on the owner's word, no Claude attribution, never test against the real Pi or Podman, `stacks/` is
never committed); this file only says where the work stands.

## Where it stands

- Latest release: **1.2.9** (tag `v1.2.9`, commit `f74efe0`, image on ghcr.io, GitHub release marked Latest).
  Nothing under `## Unreleased`. Only `main` exists. The next release is 1.2.10 (after X.Y.20 comes X.(Y+1).0).
- The owner installs it with `python stacks\stack-ui\install-stack-ui.py`. Their install pins the exact image tag
  (local config): set it to the new version after every release, or the Pi stays on the old one. Not confirmed that
  the Pi runs 1.2.8 or 1.2.9. The owner has turned two-step sign-in on.
- Untracked: `backup/` (not ours: leave it alone, never commit it).
- Last runs: 805 tests OK on Windows (35 skipped) and on Linux (`--wsl`, 1 skipped: no QR decoder there); ruff clean.
- CI: `test.yml` on branch pushes and pull requests, `release.yml` on a tag (it calls `test.yml`), `scan.yml` weekly
  and by hand (`gh workflow run scan.yml`, last run green). `test.yml` extracts the page's script itself ("page
  script syntax"): a change to the `<script>` tag must reach it, the local suite does not run that step.
- GitHub: Dependabot security updates and CodeQL (default setup) are on. Open CodeQL alerts in the app code, judged
  false positives or intended: `js/xss-through-dom` (the editor's highlighter escapes), clear-text logging in
  `tools/install-pi.py`, clear-text storage in `rollback.py`; the many in `tests/` are test data. No open PR or
  issue, no Dependabot alert; merging a Dependabot PR (squash) is the owner's word.
- Docs: `docs/HOWTO.md` is the user guide; the README is a short overview with desktop screenshots
  (`docs/screenshots/`, demo data). A feature change updates the HOWTO.

## 1.2.0 – 1.2.9 (CHANGELOG.md has the list)

- 1.2.0: the `.history` link fix and the second UI round. 1.2.1 / 1.2.2: security and review fixes (protected
  containers and secrets, connections per address, size-limited link-safe reads). 1.2.3: confirmations, keyboard,
  screen reader, iPhone fixes (from the Vercel web interface guidelines; their minor findings stay open).
- 1.2.4, compose risks: `preflight._risks` (privileged, `pid: host`, dangerous capabilities, unconfined
  seccomp / apparmor, disk devices, system folders, sockets, the stacks folder; `extends` / `include` only reported).
  `stacks.plan` marks each `new` against the last deploy's record; the dialog lists them and asks for a tick on a new
  one. Since 1.2.5 the server enforces it (`lifecycle.deploy(refuse_new_risks=...)`, checked again on the files right
  before `up`): only the dialog (`acceptRisks`, page session) deploys a new one; bulk *Update* and the API token are
  refused.
- 1.2.4, CSP: `Handler.send_page` puts a per-request nonce into `__NONCE__` (page and sign-in page); `img-src` allows
  http / https for the Links icons. Not seen: an external icon loading under it.
- 1.2.5, two-step sign-in: TOTP in `auth.py` (`two_step`, `use_code`; a code works once, one step early or late),
  secret in `settings.json` (so backups hold it; lost phone: delete `totp_secret` there). The sign-in page shows the
  code field only when it is on; the installer asks for the code when it has to make a new API token. 1.2.7 adds a QR
  code to the setup: `stack_ui/qr.py` (fixed version 5-L, mask 0, no dependency; `tests/test_qr.py` reads it back
  with zxing-cpp where installed, else compares with the accepted code).
- 1.2.5 / 1.2.6, image: `apt-get upgrade` in the Dockerfile, Python 3.14.11. `.grype.yaml` leaves out the Go stdlib
  inside Debian's `podman-remote` (no release of ours can fix it): remove it when Debian rebuilds podman. A red scan
  means a fix exists: bump the base image digest or just release again.

- 1.2.8, *Settings → Password*: `auth.change_password` keeps the new hash in `settings.json` with `password_base` (the
  hash the page started with), so a password set on the host replaces it; every session ends; 5 wrong current
  passwords lock the change for 15 minutes. A forgotten one is set on the host again (the
  HOWTO), then the container is restarted. Asked and answered: a link on the page cannot start a
  terminal.
- 1.2.9, 4K: one CSS step, `@media (min-width: 2200px) and (min-height: 1000px)`: `zoom: var(--z)` (1.25) on
  `:root`, `.content` 1600 px (the owner runs Windows at 150 %, about 2560 px). Zoom scales `vh` too, so every `vh`
  is written `calc(Nvh / var(--z, 1))` (`tests/test_page.py` refuses a bare one), and `openMenu` divides the screen
  coordinates by the zoom. Seen only in Chromium emulation (Stacks, Logs, Settings, the menu): not on a real 4K
  screen, not in Firefox or Safari, dialogs not looked at zoomed.

## In progress: backup of a stack's data (brainstorming, no design doc yet)

- Decided: against a bad update; automatic before *Update*; no media files.
- Facts: a stack's data is usually in host folders (bind mounts), which Stack UI's container does not see.
- Proposed, not yet confirmed by the owner: a short-lived helper container that sees only that stack's folders, no
  network (better for security than mounting the data root into Stack UI). Flow: pull, stop, copy, start; one copy per
  stack, tied to the rollback point; no `Update` without the copy when space is short; `:ro` mounts skipped, subfolders
  can be excluded.
- Next: the short design for approval (`docs/superpowers/specs/`), then the plan.

## Open, nothing started

- The update check felt slow on the Pi: each registry answered in 0.8–1.5 s. Waiting for the owner's timing of
  `registry.stack_images()` and `registry.updates(True)` and how long *Checking…* stays.
- Security idea offered and not taken: HTTPS (a reverse proxy; the owner had dropped it). Without it a session can
  be read on the local network, two-step sign-in or not.
- Feature ideas offered: a "what takes the space" view, CPU / memory / temperature history, a notice of a new Stack UI
  version.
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
- **The Pi's SD card**: on 2026-12-21 4.8 GB free of 29 GB (images 14.8 GB, journal 2.7 GB). After the owner's
  cleanup (2026-12-22): 15 GB free (45 % used); 61 images (14 in use) 7.4 GB, 1.1 GB reclaimable; journal 161 MB;
  15 containers (the owner removed Home Assistant's container for space; its image may still be on disk, its data
  and `home-assistant_v2.db` stay in its host folder). Not `podman image prune -a`: it removes the rollback points'
  images. Asked whether the kept images could be archived to the SSD: two ways offered, A) Stack
  UI saves a replaced point's images as tar files into a set folder and loads them back on roll back (new code;
  the archive holds whole images, the SD card frees only their own layers), B) move Podman's storage (`graphroot`)
  to the SSD (no code; recommended). The owner has not chosen.
- Ideas raised, not asked for: a "N hidden" hint outside *Edit*; the stack heading as a link to the stack; a tag on
  a restarting or unhealthy container's link; moving added links up and down.
- Not checked on a real device: touch sizes, the tablet layout, the screen-reader words.
- Roadmap: every step is released; only the in-browser container terminal stays parked (the owner's call).
- Older, in 1.2.0 and not checked: a real iPhone (the editor overlay in Safari); rapid view changes log a harmless
  `ViewTransition AbortError` (`swapView`).

## 1.1.20 (the design refresh from the 2027-trends UI review, all 13 findings)

- Tokens: `--sans`, `--r: 8px`, `--r-lg: 12px` (cards, panels, tables, dialogs, menus, queue, links), `--elev`
  (a soft shadow, per theme). Names, table headers, panel h2, `.sec-title`, nav, tabs, kv dt and tags are sans in
  normal case; mono stays for files, images, code, ports.
- Phone menu: `@media (max-width: 760px), (max-height: 500px)` makes `.side` a fixed bottom bar (safe-area padding,
  `viewport-fit=cover`): Stacks, Links, Containers, Health, `#nav-more`; the rest sits in `.nav-more-list`
  (`display: contents` on a desktop, a 3-column sheet when `.side.open`; `closeMore()` on render, Esc, a click
  outside). `main`, `.selbar`, `.toasts` are lifted above the bar. Desktop nav is more compact (fits 820 px tall).
- Stacks list: `stateTag(s)` beside the name (`STATE_TAG`), sticky actions column (`.stacks .c-act`, rows opaque),
  `driftCell(s, detail)`: a dash with a title in the list, a sentence on the stack's page. `#chips` has `tiles`.
- `.conts` (a stack's containers) become cards below 1000 px (moved out of the 760 px block).
- Health: `healthTiles(h, host)` (`.hl-tiles`, not `.tiles`: that class is on the chips); the duplicate kv rows
  for temperature / memory are gone, Load keeps its 5 / 15 min line.
- Router: `swapView()` = `render()` + `focusHeading()`, inside `document.startViewTransition` unless reduced motion.
- Palette: `<dialog id="palette">`, Ctrl/Cmd+K; `paletteItems(q)` (views from `NAV_VIEWS`, stacks, actions
  `PALETTE_ACTIONS`); an action sets `PENDING_CLICK` and `viewStacks` presses that button once drawn.
- Subtitles: one short sentence each; `test_view_subtitles_are_one_short_sentence` keeps them under 90 characters.
- `tools/test.py` reconfigures stdout with `errors='replace'` (a failure text a Windows console could not print
  crashed the runner).
- Not checked: the version number is hidden in the phone bar (Settings shows it); view transitions seen only in
  Chromium; full Tab order not walked.

## Released 1.1.4 – 1.1.19 (for context)

- 1.1.4: layout and polish from the UI review (side menu scroll, tablet cards, 44 px touch buttons, `.sr` words).
- 1.1.5: the theme set before the page is drawn (`<script id="theme-boot">` in `<head>`: keep its `id`, the tests
  find the main script by its `<script nonce=…>`), the system's light or dark mode followed, font sizes in rem on seven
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
- 1.1.16: Containers: a `network_mode: host` container says *host network* in the ports column.
- 1.1.17: an image kept for a rollback point can be removed (Images: its own checkbox and *Remove (kept for
  rollback)…*, a warning naming the stacks that lose their rollback; *Select all* still leaves it out). The point
  stays; `overview` gives `rollbackBlocked` (one `pa.images()` call, only when some point exists) and the stack's
  page shows *Rollback not possible*; *Roll back…* already named the missing image and offers no *Roll back*. API:
  `POST /api/images/delete` refuses such an image unless `dropRollback: true`; the answer has `rollbackLost`.
  Tests: `test_rollback_server`, `test_page`, `test_images` (the single form's answer shape).
- 1.1.18: *Start*, *Stop*, *Restart all* / *Restart stack…* go through a queue in the page (`POWER_Q`,
  `queuePower`, `unqueuePower`, `runQueue`, `renderQueue` into `#queuebar` under the change bar) instead of failing
  with *Busy*: one after the other, a 409 is asked again every 2 s, a failure is a toast and the queue goes on, one
  runner only (`QUEUE_RUNS`), `beforeunload` asks while something waits. The server keeps its one change lock (the
  owner asked whether changes could run side by side: advised against, a per-stack lock would touch shared images,
  the change bar, Cancel and Activity). `api()` errors carry `status`. Tests: the async checks at the end of
  `page_logic.js`. A single container's *Restart* and *Update* are not queued. (Replaced by 1.1.19.)
- 1.1.19: the start / stop / restart queue is on the server (`stack_ui/power_queue.py`): one worker thread, each
  item takes the one change lock through `stackops.stack_action` (a `Conflict` puts it back to waiting, with the
  reason in `busy`, asked again every `RETRY` 2 s); items `waiting` / `running` / `done` / `failed` / `cancelled`
  stay until *Clear finished*. Routes `POST /api/queue` (`{action, stacks}`; every name checked first, protected
  refused), `queue/cancel` (`{id}` or `{all: true}`), `queue/clear`; `GET /api/operation` carries `queue`. Cancelling
  the running item waits (up to 5 s, `_stop`) for its change to take the lock, then cancels that change by its
  `since/kind/target`: before, a cancel in that moment was lost (a test failed now and then on Linux). The page:
  `queueHtml` / `renderQueue` into `#queuebar` (one delegated click listener: the list is rebuilt every second
  while active, `QUEUE_TIMER`), the running item's podman-compose last line from `OPERATION.progress`
  (`lifecycle.stack_action` now sets it), *Take out* / *Cancel* / *Cancel all* / *Clear finished*; the Stacks
  selection bar has *Start*, *Stop*, *Restart* (`confirmPower` takes one name or a list). The server side was
  started by another session ("Home Assistant átnézés") in this folder and finished here; that session reverted
  its copy and is idle. Tests: `tests/test_power_queue.py`, `page_logic.js` (queueHtml, the selection bar),
  `test_page_escape` (the queue's error and busy text), `test_operations` (the answer's shape).

## Checking a page change

- Mock demo: a scratch script that starts `server.Handler` on `tests.mock_libpod.MockPodman` on port 18789. Rebuild it from `tests/support.py` if missing.
  The mock containers publish no ports: for the Links view, replace `api` in the browser console so
  `/api/containers` returns containers with `ports` (`{host, port, container, protocol}`), then call `viewLinks()`.
- On Windows `/proc` is missing, so the line on top stays empty in the demo: set `HOST = {...}; renderHostBar()`.
- In the browser pane, `navigate` before `resize_window`; reset the size with the `desktop` preset afterwards.
- Linux suite: `python tools/test.py --wsl` (a temp copy in WSL without `.git` and `stacks/`).
