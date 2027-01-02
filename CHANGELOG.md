# Changelog

## Unreleased

- A damaged `settings.json` no longer locks you out: a copy written with it (`settings.json.bak`) is read instead.

## 1.2.10

- Security: a sign-in that is still running when the password changes gets no session, and open log streams of the
  ended sessions close.
- Security: wrong passwords and codes in *Settings* are limited per session (parallel requests too, and turning
  two-step sign-in off), and are in the Activity log.
- Security: a `settings.json` that cannot be read signs nobody in (before: the installed password came back and
  two-step sign-in was off). It is written to the disk before it replaces the old one.
- The page and the HOWTO say what a backup holds of the password, and that the API token survives a password change.
- 4K: the sign-in page is larger too, and the row menu is placed by the measured zoom.

## 1.2.9

- A 4K screen (a window about 2200 px wide or more) shows the page larger, in a wider column.

## 1.2.8

- *Settings → Password*: change the page's password in the page (current password, and a code with two-step sign-in).
  Every device then signs in again. A password set on the host afterwards replaces it.

## 1.2.7

- Two-step sign-in: the setup shows a QR code for the authenticator app.

## 1.2.6

- Security: the image is built on Python 3.14.11 (CVE-2026-119170).

## 1.2.5

- Two-step sign-in (*Settings*): the password and a code from an authenticator app.
- Security: a new compose setting that gives control of the host is deployed only when it is accepted in the *Update*
  dialog; the API token cannot deploy one.
- The image takes in Debian's security updates when it is built, and the published image is checked for known
  vulnerabilities every week.

## 1.2.4

- The *Create* / *Update* dialog warns about compose settings that give a container control of the host
  (`privileged`, the Podman socket, a system folder, a dangerous capability, ...); one the last deploy did not have
  must be accepted first.
- The page sends a Content-Security-Policy header.

## 1.2.3

- Restart in the Containers view, *Cancel all* in the queue and *Restore and update* ask before they run.
- Enter in a dialog's field presses its main button; the floating menus work with the arrow keys and Escape; screen
  readers are told about messages, errors, dialog titles and the Go to list.
- iPhone: names are not capitalised or corrected while typed, fields no longer zoom the page, and messages and the
  More sheet stay clear of the notch and the tab bar.

## 1.2.2

- Security: a stack that holds a protected container is not redeployed, rolled back or updated by the schedule; that
  container gets no Restart button.
- An env file that is not read (a link, or too large) is named, instead of warnings about variables without a value.
- A folder left out because of its `stack.json` is named under the Stacks list.

## 1.2.1

- Security: a protected container is no longer restarted through a stack's restart (the page itself, `STACK_UI_PROTECTED`).
- Security: one address holds at most 16 connections, so a single machine cannot lock the page out. Name a reverse proxy in
  `STACK_UI_TRUSTED_PROXIES`, or every visitor behind it shares those 16.
- Updating the page: `tools/install-pi.py` and the HOWTO use `up -d --force-recreate`; without it the old container kept
  running after the pull.
- Security: the API token can no longer set a protected secret (the page's password).
- A compose file that is not valid YAML no longer makes the update dialog answer 500.
- An odd answer of one registry fails the check of that image only, not the whole update check.
- Security: stack files (`stack.json`, the compose and env file) are read with a size limit and without following a link.
- A roll back that cannot write a file puts the files it already wrote back.
- Security: a saved script's mode is set on the new file, not by its path (which could be swapped for a link).
- Security: a protected container is no longer removed by a deploy that finds it in its way, nor stopped, restarted or
  deleted with another stack that holds it.
- Odd YAML in one stack's compose file or `stack.json` is an error of that stack, not of every list; a deploy refuses a
  compose file that is not valid YAML before it changes anything.

## 1.2.0

- Security: the copy kept in a stack's `.history` folder is never written through a link. A container that mounts its stack's
  folder could plant a link at the copy's guessable name, or swap the folder for a link, and make the page write elsewhere.
- Containers: cards below 1000 px (the buttons left the screen on an upright tablet); a row shows *Logs* and *Restart* (or
  *Start*), the rest is under the ⋯ menu.
- Files: line numbers, YAML and env colours, long lines scroll instead of wrapping.
- Side menu: in three groups, with a *Go to* button (also in the phone's *More*); a *Skip to content* link for the keyboard.
- Empty views show the next step; Settings has switches, folded explanations and two columns on a wide screen.
- Stacks: a coloured edge only on a problem row; a Memory or Deployed column with nothing in it is left out.
- Logs: a taller log box; on a phone the container and line-count pickers share a row.

## 1.1.20

- *A fresher look.* Rounder cards with a soft shadow, names and headings in the normal typeface (code, files and images
  stay in the fixed-width one), shorter view descriptions, the stacks summary as tiles, and a short cross-fade between
  views (not with reduced motion).
- *Phone menu.* On a phone (upright or on its side) the menu is a bar at the bottom: Stacks, Links, Containers,
  Health, and *More* for the rest. The side menu on a computer is more compact, so Settings and Theme fit.
- *Go to* (Ctrl+K / ⌘K): a view, a stack, *Check for updates* or *Add stack* by typing.
- The stacks list says each stack's state in words beside its name; its actions stay in sight when the list scrolls
  sideways, and at 1024 px it no longer has to. *Deployed* without a record is a dash with the reason on hover (it was
  a grey *Unknown*). A stack's containers become cards below 1000 px.
- *Health* starts with tiles for temperature, load, memory and the disk.
- A new view takes the keyboard focus to its heading.
- *Tests.* The runner no longer stops on a failure text that a Windows console cannot print.
- *Tests.* `tools/test.py` shows only the FAIL / ERROR blocks of a module that did not pass (the end of the output
  of one that crashed), takes module names (`python tools/test.py power_queue page`), and `--wsl` runs the suite in
  WSL on a temp copy of the checkout.
- *Docs.* `docs/HOWTO.md`: the everyday jobs step by step, with the reference (every feature, the configuration,
  security, backup) at its end; the README is a short overview that links to it.

## 1.1.19

- The start / stop / restart queue moved to the server: every tab (and one opened again) sees the same queue, and it
  runs on when the tab is closed. Under the change bar it shows what runs (with podman-compose's last line and how
  long), what waits (and for which change) and what ended (done, failed with the reason, cancelled). A waiting item
  can be taken out, the running one cancelled (its podman-compose command is stopped and the queue goes on);
  *Cancel all* and *Clear finished*. The Stacks list's selection bar can start, stop and restart the ticked
  stacks. API: `POST /api/queue` (`{action, stacks}`), `/api/queue/cancel` (`{id}` or `{all: true}`),
  `/api/queue/clear`; `GET /api/operation` carries `queue`.
- A stack's start, stop, restart and delete say podman-compose's last line as their progress.

## 1.1.18

- *Start*, *Stop* and *Restart all* (also *Restart stack…*) wait in a queue instead of failing with *Busy* when another
  change runs: they run one after the other, the queue shows under the change bar and each item can be taken out.
  The queue lives in the browser tab; closing the tab asks first and drops what has not started.

## 1.1.17

- Images: an image kept for a stack's rollback point can be removed (alone or ticked with others) after a warning
  that names the stacks that can no longer be rolled back; *Select all* still leaves those images out. The stack's
  page then says *Rollback not possible*, and *Roll back…* names the missing image. The API refuses such an image
  unless the call says `dropRollback: true`.

## 1.1.16

- Containers: a container with `network_mode: host` (Home Assistant, NetAlertX) says *host network* in the ports
  column instead of a dash. Podman's list shows no port for it; only a container that publishes no port and joins no
  network is inspected, once.

## 1.1.15

- A podman-compose command that had to be killed (it ignored the stop at its time limit or on *Cancel*) is reaped
  at once instead of staying a zombie process until the next command (a test failed on CI now and then because of it).

## 1.1.14

- From the UI review: at about 1024 px the last buttons of a table row (*Details*, *Remove* in Containers, a
  container's *Restart* on a stack's page) were only reachable by scrolling sideways: they now wrap. The stack's own
  restart button says *Restart all* (next to each container's *Restart*). On a phone: a container's numbers are
  labelled (*CPU*, *Memory*), the stack's tabs fit (*Compare*, its full name as the tooltip), a stack card's
  checkbox and icon stand next to its name.

## 1.1.13

- A stop (`podman stop`, systemd: SIGTERM) right after the start no longer kills the page: the handler that ends
  it cleanly is set before the start-up line is printed (the test that stops it at once failed now and then on CI).
- Tools: ruff 0.17.7; CI: `actions/setup-node` 7.2.0.

## 1.1.12

- A whole stack can be restarted (`podman-compose restart`: the same containers, nothing pulled or recreated):
  *Restart* on the stack's page and *Restart stack…* in its menu; `POST /api/stacks/<name>/restart` without a
  container named. Written to the Activity log as *Restart*.

## 1.1.11

- *Links*: a site's icon is also looked for in a web app's icon folder (`/icons/favicon-32.png`,
  `/static/icons/favicon-32.png`), where BenchMate and CalorieLog keep theirs.

## 1.1.10

- *Links*: a site's icon is looked for in more places, one after another (`/favicon.ico`, `/favicon.png`,
  `/favicon.svg`, `/apple-touch-icon.png`, Jellyfin's `/web/`, Nginx Proxy Manager's `/images/favicon/`); an icon
  address can be set by hand for any link (*Edit*, the icon button; for a link added by hand, in its dialog), kept
  in `links.json` (`icons`), an http(s) address only.

## 1.1.9

- *Links*: the stacks' panels stand side by side in as many columns as fit (one on a phone), their links one under
  the other, instead of a full-width panel for each stack; the first letter shows while a site's icon loads (an
  address that does not answer left an empty box).

## 1.1.8

- *Links*: each link shows the service's own icon (its `/favicon.ico`, loaded by the browser; the server fetches
  nothing), or the first letter of its name where there is none.
- *Links*: a search field (name, stack, port or address; Enter opens the first link, Esc clears it).
- Settings, *Start page*: the page opens with Stacks or with Links (kept in this browser; an address that names a
  view still opens that view).

## 1.1.7

- *Links*: a port that is 443 or 8443 inside the container opens as `https://` and is marked *https*; the port
  stands out on each link (one container's ports were hard to tell apart); removing a link added by hand asks first.

## 1.1.6

- *Links.* A new view with the host's web pages, instead of a dashboard such as Heimdall: every published TCP port
  of a running container as a link, by stack (the address: the IP the port is bound to, else the host the page was
  opened at). *Edit* hides a link (an API, WebSocket or torrent port) and shows the hidden ones again; *Add link*
  adds one by hand (a name and an http:// or https:// address: a service with `network_mode: host`, the router),
  to edit or remove later. Kept in the data folder (`links.json`); `GET`/`POST /api/links`, not with the API token.

## 1.1.5

- *Theme.* The saved theme is set before the page is drawn (a saved light theme flashed dark first); with none
  saved the page follows the system's light or dark mode.
- *Text size.* Every font size is in rem, on one scale of seven sizes (`--fs-xs` … `--fs-h1`; there were twelve), so
  the page grows with the browser's text size; the side menu's width too. The side menu's scroll bar is hidden (on
  a short window it took 10 px of the menu and cut its words); the wheel, a finger and Tab still scroll it.

## 1.1.4

- *Layout.* A short window scrolls the side menu (Settings, the theme and sign-out were below the window); on a
  phone the menu row takes only its own height (it took a quarter of the screen); from 900 px down the Stacks list
  shows cards, so a tablet sees each stack's actions without scrolling sideways; on a touch screen the icon buttons
  are 44 px; the tab bar of a stack no longer shows a vertical scroll bar; the file pickers' button looks like the
  page's buttons.
- *Polish.* An image name breaks after `/` and `:`, not inside a word; the Stacks view's reload button is the last
  of its head, as on the other views; Resources says Podman gave no numbers instead of "No container is running"
  when the reading failed; a screen reader hears "RAM" and "CPU" in the line on top (pictograms on screen).

## 1.1.3

- *Every view.* The host's RAM, CPU and temperature sit on top of every view, not only on the Stacks list, RAM and
  CPU as pictograms (the number of cores is no longer shown). A new
  `GET /api/host` reads them from `/proc` and `/sys` alone (no Podman call), so the other views refresh them cheaply;
  the warnings (a full disk, a restart loop, a power problem, a container near its memory limit) stay next to them.
  A phone shows only the numbers.
- *Update.* A stack of several images can update some of its services: the *Update* dialog lists the services that
  pull an image, with it, and ticks those the last *Check for updates* found a newer image for (all of them when it
  found none). Only the ticked ones are pulled and brought up; the others keep running. Offered only while the
  stack's files are the ones it was last deployed with (else the others would keep an older configuration the deploy
  record calls applied): then the whole stack is updated, and the dialog says why. The API takes `services` (a list
  of compose service names) on `POST /api/stacks/<name>/deploy`; a name that is no service pulling an image is refused.

## 1.1.2

- *Progress.* The dialog of an *Update*, *Create*, *Roll back* or *Pull* lists the layers of the images being pulled,
  each with its state: waiting, downloading (with a bar and its megabytes, e.g. 59.4 / 118.8 MB), already here (the
  host had it) or done; the bar moves with the bytes of the image that downloads now, not only when an image is
  done. The bar on top keeps to its line, with the counts.
- *Pull.* An update (and the Images page's *Pull*) pulls its images one after the other through Podman's
  Docker-compatible API, which reports each layer's bytes; the images are the compose file's with the env file's
  values put in. What that API cannot pull (a short image name, which the host's registries.conf resolves; a
  registry that wants a login; an API that refuses) is pulled by `podman-compose pull` as before: its layers show
  without bytes, done when their image is. A failed pull still changes nothing; a cancelled one is not retried.

## 1.1.1

- *Update.* An update recreates only the containers the pull brought a new image for (and, as podman-compose does,
  those whose compose config changed, with what depends on them); the others keep running, without an outage. Before,
  every container of the stack was recreated. When it cannot be told (a container without a compose service label,
  a changed secret), every container is recreated as before.

## 1.1.0

- *Tests.* `python tools/test.py` runs the test modules side by side (one process each) and adds up their results:
  about 35 s instead of 2.5 minutes on Windows, 15 s instead of a minute on Linux; the CI runs it too. A Podman that
  does not answer is a connection the tests refuse at once (`podman_refuses`), no longer a closed port: Windows
  retried that for 2 s, and WSL waited for the whole timeout.

## 1.0.56

- *Stack files.* What a stack's folder holds is read without following a link also in its history: a link a
  container planted in `.history/` is no version (it was listed, and Restore wrote what it pointed at, e.g. the
  page's password hash, into the folder, where the container reads it), and a `.history` that is itself a link gets
  no copy (a save refuses). The editor, the save preview and a version's diff read the files the same way.

## 1.0.55

- *Activity.* Sign-ins are kept apart when the log is cut back: the newest 200 of them, besides the newest 2000
  changes and warnings. Anyone who reaches the sign-in page writes a line per wrong password (some 1440 a day from
  one address), which could push every change out of the log in a day and a half.
- *Installer.* `tools/install-pi.py` reads the uploaded script's name from the last line ssh prints: a login shell
  that prints its own text first no longer stops the install.

## 1.0.54

- *Stacks on a phone.* Under 760 px the stop / restart / more buttons go under the stack's name instead of beside
  it: a long name took five lines of a few letters ("immich- / machine- / learning ..."), now it takes the row's
  width. The compose file's name stays on one line (it broke inside the word: "compose.y / aml") and ends in "…"
  when it does not fit.

## 1.0.53

- *Installer.* `tools/install-pi.py` uploads its script into a new file that `mktemp` names (mode 0600), no longer
  to the fixed `/tmp/stack-ui-install.sh`: another user of the host could have put a file or link there first.
- *Tests.* The escape test also fills the daily check's runs and alerts, the update check's messages and the
  running change's bar with hostile text, and the page now polls in it (the bars were never drawn there).
- *Code.* One `cname` (podman_api) and one `stack_label` (stacks) instead of three copies; `write_lf` and the
  `from __future__` lines of the package and the tests are gone (Python 3.14).

## 1.0.52

- *Stacks.* A container's health tag ("unhealthy", "starting", "healthy") and its restart tags are never cut any
  more: a long container name beside them wraps instead (the tag read "unhealt…" just where it mattered). Its
  tooltip names the state ("Healthcheck: unhealthy").
- *Light theme.* The green and amber state tags are darker (#0f6b33, #8a5300): they were 4.4:1 against their
  tinted background, below the 4.5:1 small text needs (WCAG AA). A test computes the contrast of every state tag.

## 1.0.51

- *Sign-in.* A user name besides the password: with `STACK_UI_USERNAME` set the sign-in page asks for it, and a
  wrong name is refused like a wrong password (the same answer, the same throttle). Without it the password alone
  signs in, as before. `tools/install-pi.py --username` (the wizard asks too) writes it into the compose file; an
  update without it keeps the one there.
- *Activity.* Every sign-in to the page is in the Activity log (*Sign-ins*): right, wrong, and a lock out after
  five wrong ones (written once per lock out, not for every refused try), with the address it came from (the
  client behind a trusted proxy). What was typed is never written.
- *Safari.* The page saved in Safari (Add to Dock, Add to Home Screen, a bookmark) shows the logo: Safari takes no
  SVG icon, so the page links a 180 px PNG of it (`/apple-touch-icon.png`, also there when signed out) and names
  itself "Stack UI".

## 1.0.50

- *Dependencies.* The image has PyYAML 6.0.4 (was 6.0.3); the linter is ruff 0.17.6.

## 1.0.49

- *Backup.* A backup reads at most 64 MiB of the data folder (was 256 MiB): the archive is built in memory, and
  the larger one did not fit the container's `mem_limit: 192m`, so a too-large folder killed the page instead of
  giving the "larger than ... MiB: no backup made" message. A test keeps the limit below the memory limit of
  `compose.example.yaml` and of the installer's compose file.
- *Tests.* A test keeps the deploy script's own copy of the file rules (compose file names, the allowed endings,
  `stack.json`) the same as the page's: a new ending on one side only would leave files out of a script's upload.
- *Docs.* A diagram at the top of the README shows how the parts fit together. The README says Python 3.14 is needed for the client and the installer, and how to run the linter and
  the tests (Node.js for the page's); `compose.example.yaml` shows the registry login for private images
  (`REGISTRY_AUTH_FILE`). The examples, the installer's help and the tests use a documentation address
  (192.0.2.10) instead of a real one.

## 1.0.48

- *Progress.* An update, a create, a roll back, the automatic update and a pull on the Images page show how far they
  are, in the bar on top of every page and in their dialog: pulling images (a bar of the images done, with the image
  being pulled and the layers so far), restoring the previous images and files, recreating the containers, waiting for
  health checks. Podman gives no byte counts when it does not write to a terminal, so the bar counts images; a step
  without a count shows a busy bar. podman-compose's output is read line by line while it runs (its time limit, Cancel
  and the log are unchanged), and a dialog that waits asks for the progress every second.

## 1.0.47

- *A version kept in `.history/` cannot be a file elsewhere.* A save or a delete first copies the file's current version into
  `.history/`. A container that mounts the stack's folder could swap the file for a link between the page's check and
  its copy, and what the link pointed at landed in `.history/`, where that container can read it. The copy is read
  through one open that follows no link; a file that is no regular file stops the save with a message.

## 1.0.46

- *CI.* The image is built and published with `docker/build-push-action` 7, `setup-buildx-action` 4 and
  `login-action` 4 (Dependabot); the login runs for the first time with this release.
- *A save cannot write through a planted link.* A save, a restore, a roll back and the first extra file of a stack wrote
  into `<file>.tmp` and renamed it over the real file. A container that mounts the stack's folder could plant a link at
  that name, and the page, which writes as root, then overwrote the file the link pointed at (the stack's own file became
  a link too). The temporary file has a random name now and is created exclusively; a link at the file's own name is
  replaced, never written through.
- *A file that is not UTF-8 no longer hides every stack.* One compose file with Windows-1250 text (an old editor, or a
  container) made the Stacks, Containers and Images lists and the update check answer 400 for all stacks, and its own
  Files tab could not be opened. The lists read the container names from it with the bad bytes replaced; the Files tab
  opens it (they show as the replacement character) and saving writes UTF-8. A save compares the bytes of the file,
  so saving exactly what the page showed rewrites it.

## 1.0.45

- *Python 3.14.* The supported Python is 3.14, the image's (it was 3.9 and newer): the tests run on it only,
  and the client and the tools say so. Running the page in its image changes nothing; the client and the tools
  need Python 3.14 on the computer that runs them.

## 1.0.44

- *Internal: the warning thresholds in one place.* The restart loop (3 restarts, the last within 10 minutes) and
  memory near the limit (90 %, held for 30 seconds on the page) are set only in `health.py`; `/api/health` sends them
  (`limits`) and the page builds its checks and its words from them, the Activity watcher uses the same ones. Until
  the page has them it judges nothing. No change in behaviour.

## 1.0.43

- *Checked on a real Podman.* What the Pi's Podman 5.7.0 answered (13 containers), cut down to the fields the page
  reads and renamed, is a test fixture now (`tests/fixtures/podman-5.7`, made by `tools/podman-sample.py`). The
  restart-loop, out-of-memory, memory and port checks read it the way they read the Pi: the fields are the numbers
  they expect. The mock now lists the same container fields as the real Podman.
- *A container without a memory limit.* Podman gives it the host's memory as its limit. The Activity watcher took
  that for a limit, so such a container using most of the host's memory would have been "near its limit" with the
  advice to raise a `mem_limit` it does not have; it is left out now, like the page does. The page itself kept
  such a limit when the host's CPU could not be read; it now only needs the host's memory to tell.

## 1.0.42

- *Sign-in.* A sign-in whose body was valid JSON but no object (`[1]`) ended the request with a traceback and no
  answer; it is now a wrong password (401) like any other.
- *Tests.* The page's own logic now runs in Node (`tests/page_logic.js`): when memory near the limit warns, what
  the restart and out-of-memory tags say, the Activity colours, that an error message is escaped, the routes. The
  CI installs Node before the tests. The server's answers to requests it cannot do (a host name not allowed, a body
  that is no JSON object, an unknown route, a stack that exists or is not deployed, an unknown saved version,
  sign-out) are tested, and the connection-limit test waits for what it needs instead of fixed sleeps.

## 1.0.41

- *1.0.40 on Python 3.9.* 1.0.40 was not published: cutting the Activity log back to its newest entries used
  `Path.write_text(newline=)`, which Python 3.9 does not have, and the release's tests stopped it. The test meant
  to catch exactly that missed it (its pattern stopped at the first closing parenthesis); both are fixed. This
  release brings 1.0.40's Activity page.
- *Internal.* The data folder is named in one place (`stacks.DATA`): every module that keeps something there reads
  it, so a test points all of it away from `/data` with one patch (a test checks that no module keeps its own).
  `tools/bump.py X.Y.Z` does a release's version bump in one step (the changelog heading and `__version__`), and
  refuses when there is nothing to release or the version does not go up. No change in behaviour.

## 1.0.40

- *Activity.* A new page with what happened, newest first. Every change that holds the change lock is written
  when it ends: what, on what, its stack, the result (ok, failed with its error, cancelled, or skipped, updated,
  rolled-back for the automatic update), how long it took and where it came from: *page* (signed in), *script*
  (the API token) or *schedule* (the daily check). A watcher looks at the containers every minute, also while no
  page is open, and writes when a restart loop starts and ends, an out-of-memory kill, and memory near the limit
  (two looks in a row) starting and ending; what it saw is kept across a restart of the page. Filters (changes,
  warnings, failed, one stack); a stack's Summary shows its last five. The newest 2000 entries are kept in
  `STACK_UI_DATA/activity.jsonl`, which the backup now holds too. `GET /api/activity` is open to the API token.

## 1.0.39

- *Memory near the limit.* A container whose readings show it at or above 90 % of its memory limit for 30 seconds (a
  spike is not enough) gets a yellow *Memory near limit* chip in the header and a row on the Health page, with the
  advice to raise its `mem_limit` before the kernel kills it. Podman's usage leaves out the page cache the kernel can
  drop (`memory.current - inactive_file`), so a container that only caches files is not warned about.

## 1.0.38

- *Out of memory.* A container whose last exit was the kernel's out-of-memory kill (it reached its `mem_limit`, the
  most common cause of a restart loop on a 4 GB Pi) is marked *Out of memory* on its stack, in Containers, on the
  Summary and in the Health page's restart loops, with the advice to raise its `mem_limit`. Podman sets `OOMKilled`
  once and never clears it, so it counts only when the last exit code is a kill (137); only such a container is
  inspected, once for each exit.

## 1.0.37

- *Restart loops.* A container that keeps crashing looked "running" between two crashes. libpod's `Restarts` (how
  often the restart policy started it again) and `StartedAt` show it: 3 or more restarts and the last start within 10
  minutes (or the state `restarting`) is a *Restart loop*: a red tag on its stack (which then counts as Unhealthy), in
  Containers and on the stack's Summary, a row on the Health page, a header chip, and the Health level warns. A
  container restarted earlier shows the count (`2× restarted`) in Containers and on the Summary.

## 1.0.36

- *Many connections at once.* The page's listen queue was socketserver's default of 5: a burst of connections beyond it
  (a page load with its parallel requests and followed logs, on a busy Pi) could be reset by the kernel before the page
  saw it. The queue now holds as many as may run at once (`MAX_CONNECTIONS`, 64). Found by a test that failed now and
  then on GitHub (20 parallel logins, 2 reset).

## 1.0.35

- *Live logs.* Closing a followed log (leaving the Logs page, Pause) could end its reader thread with a traceback
  (`AttributeError: 'NoneType' object has no attribute 'close'`) in the page's own container log: http.client fails
  that way when the connection is closed under a running read. The reader now ends quietly.
- *Tests.* The refusals of the stack file checks (env lines, the compose file, the files field, uploads: name, ignored
  or existing stack, file names, the chosen compose / env file, a save through a link, an unknown saved version), every
  `${VAR...}` default form of the deploy check, and the registry's login and HTTP errors; a SyntaxWarning in a test.

## 1.0.34

- *Why an image check failed.* The toast after *Check for updates* names each stack whose registry could not be asked
  and the reason (it said only how many, and to hover a badge); the stack's Summary shows the reason as text under
  *Why the check failed* (a hover title cannot be read on a phone).
- *Deploy check, port ranges in the compose file.* A range the stack publishes (`"8764-8765:8764-8765"`) was skipped
  by the port check, so a port of it that another container holds was found only when `up` failed. Each port of the
  range is now checked; a host range for one container port (`"8764-8766:80"`) is still left to Podman, which takes
  any free port of it.

## 1.0.33

- *Update check, private images.* A private image (for example a private GHCR package) always showed *Check failed*:
  the check asked the registry anonymously, so a stack of such an image never showed *Update available* and its
  automatic update never ran. The check now asks the registry's token with the login that `REGISTRY_AUTH_FILE` (the
  file Podman already pulls with) holds for that registry, only when the token address is on the registry's own host.
- *Registry redirects.* A redirect to another host no longer carries the login or the pull token along.

## 1.0.32

- *Containers, port ranges.* libpod returns neighbouring published ports (for example 8764 and 8765) as ONE entry with
  a `range`, and the page read only its first port: the Containers table showed 8764 and lost 8765. The ports are now
  spelled out one by one (`podman_api.host_ports`). The deploy's port check had the same blind spot: a port inside
  such a range counted as free, so a stack asking for it passed the check and failed at start. It now counts every
  port of a range as held.

## 1.0.31

- *Backup.* *Settings > Backup*: *Download backup* gives the page's own state (its data folder: the API token's
  hash, the schedule, the record of each stack's last deploy, the rollback points) as a `.tar.gz`; *Save on the
  server* writes it into `STACK_UI_BACKUP_DIR` (a mounted host folder; the newest `STACK_UI_BACKUP_KEEP`, 10, are
  kept). Taken while no change runs; regular files only, no link followed; the page only, not the API token.
  README *Backup*: what is in it, what is not, and how to restore.

## 1.0.30

- *Page, on a phone.* The Containers table fell apart (the image column was 0 px wide, its text one letter per
  line): a rule of the stacks list's phone layout reached its name cell too. It now applies to the stacks list only.
- *Page.* A tag in a table (a stack's name on Containers and Resources, *Kept for rollback* on Images) is cut at
  its cell with an ellipsis, the whole text on hover, instead of running into the next column; many ports wrap.

## 1.0.29

- *Page.* Containers: the state column fits "running" with its health tag (it no longer runs into the ports), and
  the buttons wrap instead of being cut off with a larger font. Settings: the panels have one width, and every
  choice list is as wide as its choices.

## 1.0.28

- *Internal.* `server.py` (2375 lines) is split into its parts: `core`, `auth`, `stackfiles`, `stackops`,
  `registry`, `usage`, `image_ops`, `podman_objects`, `autoupdate`; `server.py` keeps the HTTP side (534 lines).
  Nothing changes in how the page behaves. The tests can no longer write to the real data folder.
- *Internal.* The `/api/` routes are one table (method, path, what it runs, whether the scripts' API token may use
  it) instead of a chain of `if`s; a test checks that every route is reached and which ones the token may not use.
- *Internal.* `deploy`, `stack_action` and `roll_back` moved to `lifecycle.py`, above `stacks`, `rollback` and
  `schedule`: none of those imports another one back any more.

## 1.0.27

- *Image.* Built on Python 3.14 (was 3.13), with PyYAML 6.0.3. Nothing changes in how the page behaves.
- *CI.* Every push and pull request builds the image for both platforms and starts it, so a change that would
  break the image build shows before a release.

## 1.0.26

- *Automatic update, small fixes.* The look that decides whether an update came up is taken twice, 10 seconds
  apart: a container that restarts in a loop (not running at one of the two moments, or with a new start time)
  now counts as failed and is rolled back. The note "failed on ...: waiting for a newer image" goes away once the
  daily check finds no update for the stack any more (it was updated by hand). A *Run now* still running at the
  set time is the day's run: no second run follows it. *Dismiss* clears only the alerts the bar showed.
- *Roll back.* When a roll back is undone after a failed step, a name that no image held before is taken off the
  old image again (the image stays).

## 1.0.25

- *Security: the record of the last deploy moved out of the stack's folder.* The files a deploy used were kept in
  `.deployed/` of the stack's folder, where a container that mounts the folder can write: *Differs*, the Diff tab,
  the *Changed* marks and the content of the next rollback point were read from it. They are now kept in
  `STACK_UI_DATA/deployed/<stack>/`; nothing in a stack's folder is read as a record, and a `.deployed/` left there
  is removed by the stack's next deploy. At the first start an old record is taken over only when it matches the
  hashes 1.0.24 stored at a deploy from the page; any other stack shows *Unknown* until its next *Update*.
  The record is made from the files as they were read right before the containers were brought up (one read per
  file, no link followed, up to 512 KiB), not from the folder afterwards.
- *Roll back, five fixes.* A roll back of a stack without containers keeps its point; when an image name cannot
  be given back, the names already moved are put back and no file has been written; the dialog no longer lists
  files a roll back keeps as deleted; the files a roll back writes go through the checks of a save first; an
  image referenced as `sha256:...` gets no invented name.
- *Automatic update, comfort.* Filter *Automatic update* and *Auto-update on / off* for the ticked stacks. An
  update that replaces a rollback point removes the images only the old point kept, when they have no name, no
  container and no other stack's point (a switch on *Settings*, on by default; the log names what was removed).
  Of a partly stopped stack the schedule updates only the running services, and a roll back of such an update
  recreates only those.
- *Operations.* The image starts the page under `tini`, so the processes a cancelled `podman-compose` leaves
  behind are reaped (pull the new image; no change to your compose file). What a `podman-compose` command printed
  before it was cancelled or ran into its time limit is kept in the change's log (its last 200 lines).

## 1.0.24

- *Scheduled update check and automatic update.* The registries are asked once a day (Settings: on/off, the time,
  *Run now*, the last runs). Per stack an *Automatic update* switch (Summary tab, off by default): after the check
  a newer image is pulled and the containers are recreated, then watched (what ran before must run, nothing may be
  unhealthy); an update that does not come up is rolled back to its rollback point, the failed image version is
  not tried again, and a bar on every page reports it until dismissed. Held back, with the reason in the run's
  record: files that are not exactly the ones last deployed from the page (their hashes are kept in the data
  folder, so nothing written from inside a container is deployed by the schedule; a stack deployed before this
  version needs one *Update* from the page first), a stopped stack, a plan that needs a decision, a protected
  stack, another change in progress. No notification leaves the host. The API token of the scripts cannot read or change the schedule.

## 1.0.23

- *Security: the rollback point moved out of the stack's folder.* 1.0.22 kept it in `.previous/` of the stack's
  folder. A container that mounts its stack's folder could write there, and the page acts on a point as root: a
  planted point could have another image given a stack's image name on *Roll back*, a FIFO in its place blocked
  every change of the page, and a large file in it was read into memory with every listing of the images. The point
  is now kept in the page's own data folder (`STACK_UI_DATA/rollback/<stack>/`); nothing in a stack's folder is
  read as one, and a `.previous/` left there is removed by the stack's next deploy (rollback points written by
  1.0.22 are not carried over: the next update makes a new one). Files of a point and of the last deploy are read
  only as regular files up to 512 KiB. A point that cannot be written (no writable data folder) no longer stops a
  deploy: it says so in the log. Deleting a stack's folder, and uploading a new stack of an old name, drop the point.

## 1.0.22

- *Roll back an update.* Every update of a stack that was deployed from the page keeps what the stack ran with before
  it as a rollback point in `.previous/` of the stack's folder (the previous deploy's files and the images its
  containers were created from). *Roll back…* on the stack's page, and in the dialog of a deploy that failed, puts
  the files and the image names back and recreates the containers without a download; what the files held is kept
  in `.history/`. The state rolled back from becomes the new point, so the same button leads forward again. One
  point per stack; the images it needs are marked *Kept for rollback* on the Images page and cannot be removed until
  the point is discarded (or the stack deleted). Volumes and host data are not rolled back.

## 1.0.21

- *New look: an operator console.* Near-black slate with one cyan signal colour; green, amber and red only mean state.
  Identifiers, numbers, table headings and tabs are monospace, the current page is marked by a bar on the menu's edge,
  notes and the operation bar carry a coloured edge. A matching light theme; no external fonts or files.

## 1.0.20

- *A change that hangs no longer freezes the page.* Only one change runs at a time, as before, but a second one is
  now refused at once with the running one named ("Busy: the deploy of crownsec has been running for 3 minutes ...")
  instead of waiting behind it without a word. A bar on every page shows what runs and for how long, and a
  `podman-compose` command (deploy, start, stop, delete) can be cancelled from it: the command and the processes it
  started are stopped, the containers it already created stay, and *Stop* or *Delete* work again. A command that does
  not finish in 5 minutes (`STACK_UI_UP_TIMEOUT`; a pull still 15) is ended, and the error names the containers
  that are not healthy yet. API: `GET /api/operation`, `POST /api/operation/cancel`; a refused change answers `409`.
  Quick changes (a secret, a network, a volume, an image, a container) also get the `409` while a deploy runs.

## 1.0.19

- *Logs*: follow a container's log as it is written. *Follow* (on by default) streams new lines at once instead of
  reloading the whole tail every 5 seconds; *Pause* freezes the view (with a count of the lines that came in),
  scrolling up stops the follow (*Jump to latest* goes back), the filter marks its matches, error lines are red and
  warnings yellow, and *Download* saves what the page holds (at most 5000 lines) as a `.log` file. A stopped or
  restarted container is picked up again by itself. At most 4 logs can be followed at once. API:
  `GET /api/containers/<name>/logs/stream` (newline-delimited JSON; read-only, the same sign-in as the rest).
- *Health*: a Raspberry Pi's power and throttling flags (from the firmware's `get_throttled`). Under-voltage, a capped
  CPU speed, throttling or the soft temperature limit right now is red, one that only happened since boot is yellow;
  the sentences say which, and the Stacks list shows a *Power problem* / *Power dipped* tag only then. Where the file
  is not there (not a Raspberry Pi, or not shown in the container) the row says so.

## 1.0.18

- *Health*: a new page for the Pi in one place - CPU temperature, load against the cores, memory, uptime, disk use
  and what Podman holds. The Stacks list shows the temperature next to the host's RAM and CPU, and a disk that is
  filling up (yellow from 80 %, red from 90 %). The temperature is yellow from 70 °C and red from 80 °C.
- API: `GET /api/health`. Setting: `STACK_UI_HEALTH_PATHS` names more paths whose file system is shown.

## 1.0.17

- *Checks before a deploy*: the plan now lists `errors` and `warnings`. An external network that does not exist and
  a host port that another running container publishes stop the deploy with a plain message (the dialog, the API
  client and `--dry-run` alike); an image name without a registry and a `${VARIABLE}` with no value and no default
  only warn. The stack's own containers never count as holding its ports.
- API: `GET /api/stacks/<name>/plan` also answers `{errors, warnings}`.

## 1.0.16

- New look: slate-blue enamel with one signal-blue accent instead of purple (dark and light), a DIN-like face for titles
  and figures, a lit lamp marks the current page in the side bar, and a row's state runs down its left edge in the
  tables (running, partly running, stopped, failed). The sign-in page and the icon match. Layout, texts and
  behaviour are unchanged.
- `tools/install-pi.py` without arguments is interactive: it asks for the SSH user and host, install or update,
  rootful / rootless, the page's address and port, a build on the host and (optionally) the advanced settings, shows
  the equivalent command line and then logs in over SSH as before. The arguments still work.

## 1.0.15

- *Images*: remove several images at once. Every image no container uses has a tick box (and one in the header for
  all of them); a bar shows how many are ticked and their size, and *Delete…* lists them for a last check. An image
  that a container uses has no tick box, and it is checked again on the host when you confirm: a used one is
  skipped and named, the others are still removed. *Select untagged* ticks the old images that pulls leave
  behind; it replaces the *Clean up* button (the dialog after *Update several stacks* still offers it).
- API: `POST /api/images/delete` also takes `{ids: [...]}` and answers `{removed, freed, errors}`.

## 1.0.14

- The page now stops on SIGTERM (`podman stop`, `podman-compose up --force-recreate`, systemd) at once, and waits up
  to 8 seconds for a change in progress (a deploy, a pull) to finish. Before, a container's main process ignored
  SIGTERM, so every stop or recreate waited the full 10 seconds and ended with SIGKILL
  ("StopSignal SIGTERM failed to stop container stack-ui in 10 seconds").

## 1.0.13

- The session cookie is `Secure` when a trusted proxy (`STACK_UI_TRUSTED_PROXIES`) says the browser came in over
  https (`X-Forwarded-Proto`); on a direct plain-http connection it stays as it was.
- New password hashes use 600 000 PBKDF2 iterations (was 300 000, below today's recommendation). A hash made
  earlier keeps working with its own count; sign-in takes correspondingly longer on a small board.
- `client/stack-ui-client.py` warns once when `STACK_UI_URL` is plain http to another machine: the API token and
  the stack files would cross the network unencrypted.
- The image is built from pinned parts: the base image by digest, the Python packages by hash
  (`requirements.txt`, `pip --require-hashes`), and the release workflow's actions by commit; the release image
  carries a build provenance and an SBOM. Dependabot proposes updates to all three weekly.
- `tools/install-pi.py` installs (or updates) Stack UI on a Podman host over SSH from Windows PowerShell, macOS or
  Linux: socket, password secret (only a hash is sent), compose file, start; it changes nothing when a `stack-ui`
  container already runs. See the README.
- `compose.example.yaml` runs the page with all capabilities dropped except `CHOWN`, `DAC_OVERRIDE` and `FOWNER`
  (it writes into stack folders of other owners), a read-only root file system and tmpfs on `/tmp` and `/run/secrets` (a
  read-only root file system cannot mount a Podman secret without the latter). Tried with
  rootful Podman 5.7; with an existing install, add the lines to your copy of the compose file.

## 1.0.12

- *Check for updates*: a registry can no longer send the page somewhere else. The address it names for an anonymous
  pull token, and every redirect it answers with, must be https and either the registry's own host or a host that
  resolves only to public addresses; otherwise the check of that image fails with a message
  ("the registry named a token address that is not allowed"). Before, any URL was fetched (`file:`, plain http,
  localhost, the LAN, a cloud metadata address).

## 1.0.11

Security fixes from an audit.

- A connection can no longer hold a thread for good: a missing, negative or non-numeric `Content-Length` is refused
  at once (413), a connection silent for 30 seconds is dropped, and at most 64 connections are served at a time
  (the rest are closed), so a flood of open connections cannot use up the container's process limit.
- `stack.json` can only name plain files of the stack's own folder (`compose`, `env`): a path outside it makes the
  folder no stack. A link (symlink) in a stack's folder is never followed: it is not listed, read, or written
  over, and a save or restore that meets one stops before writing anything.
- The login throttle (5 wrong passwords, a few minutes) counts every attempt, also parallel ones. Behind a reverse
  proxy every client used to be the proxy's address; `STACK_UI_TRUSTED_PROXIES` names the proxies whose
  `X-Forwarded-For` is believed, so each client is counted on its own.

## 1.0.10

- *Check for updates*: an image built on the host (`localhost/…`, which Podman gives a digest too) or pinned to a
  digest shows *Built here* and is never asked of a registry; before, it was counted as a failed check ("The
  registry could not be asked for 1 stack").

## 1.0.9

- *Delete stack* can delete the stack's folder too: a tick box (on by default) in the dialog, which lists the
  folder's files and sizes first and warns when it holds subfolders (a compose file may mount one, e.g. `./data`,
  and that is the application's own data). Only a plain folder directly inside `STACKS_DIR` is removed, and only
  after the containers are gone. Data outside the folder stays.
- A stack without containers (a leftover folder) has *Delete stack folder…* too, which removes only the folder.

## 1.0.8

- The running version shows on every page: small under the menu (`v1.0.8`, with a tooltip) and in the browser
  tab's title (`Stack UI 1.0.8`), not only on the Settings page.

## 1.0.7

- *Resources*: the current CPU and memory of every running container and of the host, on a new page (largest
  memory use first), as a *Memory* column and a host line on the Stacks list, and on a stack's Summary tab.
  CPU is a share of the whole host, computed from two readings (Podman's own figure is an average since the
  container started). A container with no memory limit shows `no limit`.
- *Settings*: how often the numbers refresh (off, 5, 10, 30, 60 seconds; default 10; paused while the tab is hidden).
- API: `GET /api/resources`.

## 1.0.6

- Healthchecks: a container's `healthy` / `unhealthy` / `starting` state shows next to it (Stacks list, a stack's
  page, Containers), and the Stacks list has an *Unhealthy* filter.
- *Differs* says what differs: its tooltip lists each changed file with the lines added and removed since the last
  deploy (`/api/drift` gives `{state, changes}` per stack).
- Before the first *Check for updates* the Image column of a deployed stack says *Not checked* instead of `—`.

## 1.0.5

- *Files* tab: *Load from files…* reads a new compose and/or env file from your computer into the editors
  (whatever their names) and shows the difference to the stack's folder before anything is saved.
- A running stack's folder stays what runs: on the page every save, history restore and file delete of a deployed
  stack is followed by an update (without a pull); the plain *Save* is gone for it. A stack that is not deployed
  is only saved, as before. When the folder already differed from the last deploy, the dialog says so. The API
  and the client are unchanged.

## 1.0.4

- *Check for updates* no longer marks an image as newer forever when only its multi-arch index changed (another
  platform's image, attestations) while this host's image stays the same (e.g. `redis:8-alpine` on arm64): when
  the tag's digest is not a local one, the index is read once and its manifest for the host's platform counts.

## 1.0.3

- `STACK_UI_HIDE_UNDEPLOYED=true`: the Stacks page lists only the stacks that have containers (running or
  stopped). Folders without containers stay in `STACKS_DIR` and in the API; after *Add stack* the new stack's own
  page opens, where it is created.
- *Add stack*: the compose file, the env file (optional) and the other files are chosen in separate fields.

## 1.0.2

- Client: a folder with a `stack.json` can be deployed (the manifest itself is no longer sent as a file, which Stack UI refused).

## 1.0.1

- A stack runs without a pod by default, like Docker Compose: `userns_mode` (e.g. `keep-id`) failed with
  "--userns and --pod cannot be set together". A compose file can still ask for a pod with
  `x-podman: {in_pod: true}`. A stack started in a pod before keeps its old pod (`pod_<name>`) until it is
  removed by hand (`podman pod rm pod_<name>`); the next update recreates the containers without it.

## 1.0.0

First release: split out of a private home-server repository; Podman only.

- A stack's other files (scripts, JSON/YAML configs, dashboards it mounts) are saved, checked, versioned,
  compared with the last deploy and deletable; the client sends them.
