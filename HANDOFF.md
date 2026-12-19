# Handoff: Stack UI (2026-12-19)

State for the next session. CLAUDE.md has the rules (Hungarian answers, English repository, commit / push / tag /
release only on the owner's word, no Claude attribution, never test against the real Pi or Podman, `stacks/` is
never committed); this file only says where the work stands.

## Where it stands

- `main` = `origin/main` at `2890b5a`. Latest release: **1.1.10** (tag `v1.1.10`, image on ghcr.io, GitHub
  release marked Latest). Nothing unreleased; `CHANGELOG.md` has no `## Unreleased`.
- The next release would be **1.1.11** (`python tools/bump.py 1.1.11`, whole suite on Windows and Linux, then
  commit, push, tag, push the tag: each on the owner's word). After 1.1.20 comes 1.2.0.
- Untracked: `backup/` (an `omniroute-module-…` copy, not ours: leave it alone, never commit it).
- Last runs: 711 tests OK on Windows (29 skipped) and on Linux; ruff clean.

## Released 1.1.4 – 1.1.10 (for context)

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

## Open, nothing started

- The owner's screenshot (1.1.9) showed letters instead of icons for their own apps (benchmate, calorielog,
  homestock, portfolio), Jellyfin, qBittorrent, Nginx Proxy Manager and the routers. 1.1.10 tries more places and
  allows an icon set by hand; not yet seen on the Pi. Their own apps get an icon only by serving `/favicon.ico`
  themselves (work in those repositories). The Asus router is https with its own certificate: the browser refuses
  its images.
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
