# Handoff: Stack UI (2026-12-27, after 1.1.20)

State for the next session. CLAUDE.md has the rules (Hungarian answers, English repository, commit / push / tag /
release only on the owner's word, no Claude attribution, never test against the real Pi or Podman, `stacks/` is
never committed); this file only says where the work stands.

## Where it stands

- Latest release: **1.1.20** (tag `v1.1.20`, commit `f73767e`, image on ghcr.io, GitHub release marked Latest).
  Unreleased (`## Unreleased` in `CHANGELOG.md`): the `.history` link fix and the second UI round (12 findings).
  Only `main` exists on GitHub; no open PR or issue.
- The owner was told how to install it on the Pi (`python stacks\stack-ui\install-stack-ui.py`, the image tag
  `1` follows 1.x); not yet confirmed that the Pi runs 1.1.20.
- The next release is **1.2.0** (numbering: after X.Y.20 comes X.(Y+1).0), then 1.2.1 …
- Untracked: `backup/` (an `omniroute-module-…` copy, not ours: leave it alone, never commit it).
- Last runs: 758 tests OK on Windows (32 skipped) and on Linux (`--wsl`); ruff clean; every GitHub run green.
- CI since `da8ed22`: `test.yml` runs on branch pushes and pull requests only; a tag's tests run inside
  `release.yml` (it calls `test.yml`).
- History rewrite (2026-12-23): every Claude co-author line was removed from all commits (`git filter-branch
  --msg-filter`, tags rewritten, the ruleset turned off for the force push and back on). GitHub's Contributors
  sidebar may still show *claude* from its cache and the old `refs/pull/*`: only GitHub Support can clear that
  (offered to draft the text; no answer). `~/.claude/settings.json` has `attribution` set to empty.
- Docs: `docs/HOWTO.md` is the user guide (steps 1–17, then the Reference moved from the README); the README is a
  short overview. A feature change updates the HOWTO.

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

## Unreleased after 1.1.20

- Security: `stackfiles.backup()` creates the history copy with `O_EXCL | O_NOFOLLOW` inside a held `.history`
  folder; `st.match_owner` does not chown through a link. A ponytail audit found both; it did not read podman_api,
  registry, run_compose, schedule, autoupdate, preflight, health, the page script, client or tools.
- Page: Containers cards below 1000 px with a ⋯ menu; editor line numbers and colours (`codeBox`, `highlight`,
  `paintCode`, `.code-text`); *Go to* buttons (`.go-top`, `.go-more`), grouped side menu, skip link; `emptyState`;
  Settings switches; `markEmptyColumns`.
- Not checked: a real iPhone (the editor overlay in Safari), a problem row's left edge, Images / Activity /
  Resources with data. Rapid view changes log a harmless `ViewTransition AbortError` (from 1.1.20, `swapView`).

## Released 1.1.4 – 1.1.19 (for context)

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

## Checking a page change

- Mock demo: `review_demo.py` (5 stacks, port 18789) in the previous session's scratchpad (may be gone after a
  reboot): it starts `server.Handler` on `tests.mock_libpod.MockPodman` on port 18789. Rebuild it from `tests/support.py` if missing.
  The mock containers publish no ports: for the Links view, replace `api` in the browser console so
  `/api/containers` returns containers with `ports` (`{host, port, container, protocol}`), then call `viewLinks()`.
- On Windows `/proc` is missing, so the line on top stays empty in the demo: set `HOST = {...}; renderHostBar()`.
- In the browser pane, `navigate` before `resize_window`; reset the size with the `desktop` preset afterwards.
- Linux suite: `python tools/test.py --wsl` (a temp copy in WSL without `.git` and `stacks/`).
