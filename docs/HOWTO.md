# Stack UI how-to

Step by step, for the everyday jobs. The [Reference](#reference) at the end has the details (every feature, the settings, the security model,
the backup by hand). The labels below are the page's own.

Contents:

1. [Install and sign in](#1-install-and-sign-in)
2. [Find your way around](#2-find-your-way-around)
3. [Add a stack](#3-add-a-stack)
4. [Edit a stack's files](#4-edit-a-stacks-files)
5. [Update images](#5-update-images)
6. [Roll back an update](#6-roll-back-an-update)
7. [Start, stop and restart: the queue](#7-start-stop-and-restart-the-queue)
8. [Delete a stack](#8-delete-a-stack)
9. [Automatic updates](#9-automatic-updates)
10. [Free disk space: images](#10-free-disk-space-images)
11. [Links: the host's web pages](#11-links-the-hosts-web-pages)
12. [When something is wrong: Health, Activity, Logs](#12-when-something-is-wrong-health-activity-logs)
13. [Secrets](#13-secrets)
14. [Back up and restore](#14-back-up-and-restore)
15. [Deploy from a script](#15-deploy-from-a-script)
16. [Update Stack UI itself](#16-update-stack-ui-itself)
17. [Troubleshooting](#17-troubleshooting)
18. [Reference](#reference): features in detail, how stacks are found, install, rootful or rootless, security, configuration, backup

---

## 1. Install and sign in

From your own computer, with `ssh` and Python 3.14 or newer (examples use the address `192.0.2.10` and the SSH user
`ubuntu`: put in your own):

```powershell
python tools\install-pi.py ubuntu@192.0.2.10 --dry-run   # see the plan; nothing is sent
python tools\install-pi.py ubuntu@192.0.2.10             # install: asks the page's password, then the host's
```

The installer finds out whether Podman runs rootful or rootless, enables the Podman socket, stores only the hash of
the page's password (a Podman secret `stack-ui-password`), writes `~/stack-ui/compose.yaml` and starts the container.
Without the installer: [Install](#install) in the Reference.

Open `http://<host>:8770`. Off the host itself the page asks for the password (and the user name, if
`STACK_UI_USERNAME` is set). Five wrong tries lock your address out for a few minutes. A session lasts 12 hours;
*Sign out* is at the bottom of the side bar.

The page answers only to the names in `STACK_UI_ALLOWED_HOSTS`: open it by an address you put there.

## 2. Find your way around

- **Side bar:** *Go to*, then Stacks, Links, Containers; Health, Resources, Activity, Logs; Images, Networks, Volumes,
  Secrets, Settings; *Theme* switches light / dark. On a phone (upright, or on its side) it is a bar at the bottom
  with Stacks, Links, Containers and Health; *More* opens the rest, *Go to* among them. With the keyboard, the first
  Tab offers *Skip to content*.
- **Large screen:** in a window about 2200 px wide or more (a 4K screen at Windows 150 %) the page is shown a quarter
  larger, in a wider column.
- **Go to (Ctrl+K, ⌘K on a Mac):** type part of a view's or a stack's name, or *Check for updates* / *Add stack*;
  the arrows choose, Enter goes.
- **The stacks list:** each stack says its state in words beside its name (*Running*, *Partly running*, *Stopped*,
  *Not deployed*). *Deployed* shows *Matches*, *Changed* or, before the first *Update* through the page, a dash.
- **The line on top** of every view: the host's memory, CPU and temperature, and a warning when a disk fills up, a
  container is in a restart loop or the power supply is weak.
- **The change bar:** one change runs at a time. While it runs, a bar under the line on top says what it is and how
  far it is (pulling images: how many, how many bytes; recreating containers; waiting for health checks). A
  `podman-compose` command can be stopped there with *Cancel*. Under it is the start / stop / restart queue
  (section 7).
- **Settings:** the start page (Stacks or Links), how often the numbers refresh, the daily check's switches and time,
  the API token, the backup.
- **Editing files:** the editor numbers the lines and colours YAML and env files (not above 200 000 characters); a
  long line scrolls sideways instead of wrapping.

## 3. Add a stack

A stack is a folder of `STACKS_DIR` with a compose file ([How stacks are found](#how-stacks-are-found)).

**From the page:**

1. *Stacks* > *Add stack*.
2. Give the folder name (lowercase letters, digits, `-`, `_`), then choose the compose file, the env file (optional)
   and the stack's other files (configs, scripts the compose file mounts with `./name`).
3. The page checks them: the YAML and JSON must parse, and no env value may be a literal secret (`*TOKEN`,
   `*PASSWORD`, `*SECRET`, `*API_KEY`). A secret goes into a Podman secret instead (section 13).
4. On the new stack's page press *Create*. The checks before a deploy run first: a missing external network, a host
   port another container already publishes, or a missing Podman secret stop it with a plain message; an image
   name without a registry (`nginx` instead of `docker.io/library/nginx`) or a `${VAR}` without a value only warn.
5. The change bar shows the pull and the start; the stack turns *Running*.

An image built on the host itself must already be there: the page pulls, it does not build.

**From a folder you already put on the host:** it shows up in *Stacks* by itself; press *Create* on it.

## 4. Edit a stack's files

1. *Stacks* > the stack's name.
2. Edit the compose file, the env file or one of its other files on the page, or *Load from files…* to replace them
   with files from your computer.
3. *Save* (on a running stack: *Save and update*). You see the diff first; confirm it.
4. A running stack is updated with the save, so what runs is always what the folder holds.

Every save keeps the previous version in the folder's `.history/`: the *History* tab shows them and restores one
(for a running stack it asks first: the restore updates it).
*Differs* on the Stacks list (and the *Diff* tab) means the files are no longer the ones last deployed from the
page: someone edited them on the host. Click it to see the difference; an *Update* deploys the current files.

## 5. Update images

1. *Stacks* > *Check for updates*. The page asks the registries whether a newer image exists for each tag (no
   download). Stacks with a newer image get *Update available*.
2. Press *Update available* (or *Update* in the stack's menu). A stack of several images lets you tick which
   services to update; the ones with a newer image are ticked.
3. The dialog shows each layer as it downloads. Then only the containers that got a new image or a changed config
   are recreated; the others keep running.
4. Several at once: tick the stacks on the list, then *Update* in the selection bar.

Before every update the page keeps the previous state as the stack's **rollback point** (section 6).

The check also runs by itself once a day (04:00 by default; *Settings* changes the time; set `TZ` for your clock).
A private image is asked with the login of `REGISTRY_AUTH_FILE`.

## 6. Roll back an update

When an update went wrong:

1. The stack's page > *Roll back…*.
2. The dialog says what it returns to: the files, the image names and the containers of the rollback point. Nothing
   is downloaded: the old images are still on the host. Volumes and host data are **not** touched, so a database
   that an update already migrated stays migrated.
3. Confirm. The change bar shows it; the stack runs the old version again.

*Rollback not possible* on the stack's page means an image of its rollback point is gone (someone removed it, see
section 10). The point stays, but it cannot be used until the next update makes a new one.

## 7. Start, stop and restart: the queue

- One stack: its page or its menu on the list > *Start*, *Stop* or *Restart all* (every container of the stack;
  nothing pulled or recreated).
- Several: tick them on the Stacks list > *Start*, *Stop* or *Restart* in the selection bar.

These go into a queue the server runs one after the other, so you do not have to wait for one to finish before you
press the next. Under the change bar:

- **the running one**, with podman-compose's last line and how long it runs; *Cancel* stops it (what it already
  started stays) and the queue goes on with the next;
- **the waiting ones**, and what they wait for (*busy*: another change, such as an update, runs); *Take out*
  removes one;
- **the ended ones**: done, failed (with the reason) or cancelled; *Clear finished* removes them;
- *Cancel all* empties the queue and stops the running one (it asks first).

The queue lives on the server: every open tab shows the same, and it goes on when you close the page.

A single container (Containers view, or a stack's *Containers* tab) can be started, stopped and restarted on its own;
that does not go through the queue. Stop and Restart in the Containers view ask first.

The page's own stack and the ones in `STACK_UI_PROTECTED` are never stopped, restarted or removed from the page.

## 8. Delete a stack

1. The stack's menu (*More*, the three dots) > *Delete stack…*.
2. By default only its containers go; the folder stays, and the stack shows as not created. Tick the folder too to
   remove it: the dialog lists what the folder holds first. Volumes and host data outside the folder stay.

## 9. Automatic updates

For stacks whose images you trust (the page does not check image signatures):

1. The stack's *Summary* tab > switch *Automatic update* on. Several at once: tick them on the list >
   *Auto-update on*.
2. At the daily check, a stack with a newer image is updated like *Update* does, then the page waits for its health
   checks. When the containers do not come up, it rolls back by itself, never tries that image version again, and a
   bar on every page says so.

It holds back, and does nothing, when a decision is needed: the files are not exactly the ones last deployed from
the page, the stack is stopped, a container is in the way, or it is the page's own stack. Of a partly stopped stack
only the running services are updated. The Activity view (*schedule*) says what it did.

## 10. Free disk space: images

Old images are what fill a small SD card. *Images*:

1. *Select untagged* ticks the leftovers of pulls (`<none>`); tick any other unused image you no longer need.
2. Remove them. The page removes only images no container uses.
3. An image marked *Kept for rollback* is the old version a stack's rollback point needs. It can be removed too
   (*Remove (kept for rollback)…*), after a warning: that stack then cannot be rolled back (*Rollback not possible*).

By default an update also removes the images only the replaced rollback point kept (*Settings* switches it off).

Do **not** run `podman image prune -a` on the host: it removes the rollback points' images as well.

Other big users of the SD card are outside the page: the system journal (`sudo journalctl --vacuum-size=200M`) and
the stacks' own data folders.

## 11. Links: the host's web pages

*Links* lists every published TCP port of a running container as a link, by stack.

- *Edit* hides what is no web page (an API, a torrent port) and shows the hidden ones again.
- *Add link* adds what the ports do not show: a service with `network_mode: host`, the router, another host. Give a
  name and an `http://` or `https://` address.
- The search field filters; Enter opens the first match.
- *Settings* can make Links the page's start page.

The icons come from the services themselves (their favicon); a service that serves none shows its first letter.

## 12. When something is wrong: Health, Activity, Logs

- **Health:** CPU temperature (yellow from 70 °C, red from 80 °C), load, memory, uptime, how full the disks are
  (yellow from 80 %, red from 90 %), and on a Raspberry Pi under-voltage and throttling (a weak power supply).
  Containers in a *Restart loop* (restarted 3 or more times, the last within 10 minutes), *Out of memory* (killed at
  their `mem_limit`: raise it in the env file) or *Memory near limit*.
- **Resources:** CPU and memory of each running container; one near its memory limit turns yellow (80 %), then red
  (95 %).
- **Activity:** every change with its result, how long it took and where it came from (*page*, *script*,
  *schedule*), every sign-in, and what the watcher saw while no page was open (restart loops, out-of-memory kills).
  Filter by changes, warnings, failed, or one stack.
- **Logs:** a container's log as it is written. *Follow*, *Pause*, *Jump to latest*, a filter that marks its
  matches, *Download* of the last 5000 lines. From a stack: the *Logs* button next to a container.
- **Containers > details:** the container's inspect, with secret-looking values masked.

## 13. Secrets

Env files must not hold secrets (a save with a non-empty `*TOKEN` / `*PASSWORD` / `*SECRET` / `*API_KEY` is
refused). Instead:

1. *Secrets* > create one: a name and the value. The value is never shown again.
2. In the stack's compose file:

   ```yaml
   services:
     app:
       secrets: [db_password]          # the app reads /run/secrets/db_password
   secrets:
     db_password: {external: true}
   ```

3. Save and update the stack. The checks before a deploy stop it when the secret does not exist.

`stack-ui-password` (the page's password hash) is never removed from the page.

## 14. Back up and restore

The page's own state (deploy records, rollback points, the schedule, the Activity log, the API token's hash) is in
its data folder. *Settings > Backup*:

- *Download backup*: a `stack-ui-backup-<date>-<time>.tar.gz` to your browser (it survives losing the host);
- *Save on the server*: into `STACK_UI_BACKUP_DIR`, keeping the newest `STACK_UI_BACKUP_KEEP` (10).

It waits until no change runs. It does **not** hold the stacks folder, the password set at the install, the secrets'
values, the stacks' volumes or the images: back those up your own way. It does hold the hash of a password changed in
*Settings* and the two-step key: keep the file private. Restore: [Backup](#backup) in the Reference.

## 15. Deploy from a script

1. *Settings* > generate an API token (it is shown once).
2. On any machine with Python 3.14+:

   ```bash
   export STACK_UI_URL=http://192.0.2.10:8770 STACK_UI_API_TOKEN=...
   python client/stack-ui-client.py deploy ./my-app --dry-run   # the differences and the plan
   python client/stack-ui-client.py deploy ./my-app             # save the files, then create or update
   ```

It sends the stack's other files too, and lists the files that exist only on the host (delete them on the page if
they are not needed).

The token opens the API but not the page, and not the settings, the schedule, the backup or the automatic-update
switches, and it cannot set a protected secret such as the page's password. It can still deploy any compose file, so it
is as powerful as root on the host: keep it like a password. The Activity log shows its changes as *script*.

## 16. Update Stack UI itself

From your computer:

```powershell
python tools\install-pi.py ubuntu@192.0.2.10 --update
```

or on the host, in the folder of its compose file: `podman-compose pull && podman-compose up -d --force-recreate` (with `sudo` when
rootful). The tag `:1` follows every 1.x release; pin `:1.1.19` for a fixed version. The page cannot update its own
stack (it is protected).

## 17. Troubleshooting

| You see | What it means, what to do |
|---|---|
| *Busy* / a change is refused | Another change runs (the change bar names it). Wait, or *Cancel* it. Start / stop / restart wait in the queue instead. |
| The page does not open by a new address | Add the address to `STACK_UI_ALLOWED_HOSTS` and recreate the page's container. |
| Locked out after wrong passwords | Wait a few minutes; the Activity log shows the tries. |
| A dash under *Deployed* on every stack | The data folder was lost or is new: the next *Update* of each stack records it again. |
| *Differs* | The files were changed outside the page. See the diff; *Update* deploys them. |
| *Rollback not possible* | An image of the rollback point was removed. The next update makes a new point. |
| A deploy stops at its checks | The message names the missing network, the taken port or the missing secret: create it, or change the compose file. |
| A command ended after 5 minutes | `up`, `start`, `stop`, `down` may run 5 minutes (`STACK_UI_UP_TIMEOUT`), a pull 15. The error names the containers that are not healthy yet: see their logs. |
| *Restart loop* / *Out of memory* | Health and the container's logs say why; for out of memory, raise its `mem_limit`. |
| *Power problem* | The Pi saw under-voltage: use a stronger power supply. |
| A link has no icon | The service serves no favicon where the page looks; its first letter is shown instead. |

---

## Reference

The details behind the steps above.

### Features in detail

- **Stacks**: list with state, containers and their healthchecks; edit the compose and env file, or load a new version of them from
  your files (every save keeps the previous version in `.history/`, a save shows its diff first; a running stack is
  updated with every save, restore or file delete on the page, so its folder stays what runs); create, update
  (pull, then only the containers that got a new image or a changed config are recreated: the others keep
  running; a stack of several images can update some of its services: the dialog ticks those *Check for updates*
  found a newer image for, while the files are the ones last deployed), start, stop, restart (*Restart all*: every
  container of the stack, nothing pulled or recreated), delete (the containers, and, if
  you tick it, the stack's folder too: the dialog lists
  what the folder holds first; a stack without containers can be deleted that way as well); an update keeps the
  previous state as a rollback point, and *Roll back…* returns the files, the image names and the containers to
  it (no download; volumes and host data are not touched);
  compare a stack with what was deployed last (the files of the last deploy are kept in the page's data folder,
  not in the stack's folder, which a container may mount and write); upload a new stack (its compose file, env file and other files chosen separately); update several stacks at once. One change runs at a time: a bar on every page shows it; *Start*, *Stop* and *Restart all*, of one stack or of the ticked ones, go into a queue the server runs one after the other (under the bar: what runs and its last line, what waits and why, what ended; a waiting one can be taken out, the running one cancelled; every tab sees the same queue, `POST /api/queue`)
  and, for a `podman-compose` command, offers *Cancel* (the command and what it started are stopped; the containers
  it already created stay); another change meanwhile is refused with a message that names the running one. The bar,
  and the dialog of an *Update*, *Create*, *Roll back* or *Pull*, shows how far it is: pulling images (how many of how
  many are done, and the bytes of the one that downloads now; the dialog lists each layer: waiting, downloading with
  its megabytes, already here or done), recreating the containers, waiting for health checks (the automatic update).
  The images are pulled through Podman's Docker-compatible API, which reports the bytes; what it cannot pull (a short
  image name, a registry that wants a login) is pulled by `podman-compose pull`, whose layers show without bytes. A
  command that does not finish in 5 minutes (`up`, `start`, `stop`, `down`; a pull gets 15) is ended, and the error
  names the containers that are not healthy yet.
- **A stack's other files**: the scripts, JSON/YAML configs and dashboards its compose file mounts with
  `./name` are saved with it, checked (syntax, no secret literals), versioned in `.history/`, compared with the
  last deploy, viewable and deletable on the page.
- **Image updates**: asks the registries (HEAD requests) whether a newer image exists for each running
  tag and marks the stacks. A private image is asked with the login of `REGISTRY_AUTH_FILE` (see *Configuration* below), the rest anonymously. Once a day (04:00 by the server's clock unless changed on *Settings*; set `TZ`) it
  asks by itself. A stack whose *Automatic update* is switched on (its Summary tab) is then updated like *Update*
  does; an update whose containers do not come up is rolled back, that image version is not tried again, and a
  bar on every page says so. Nothing that needs a decision is done automatically (files that are not exactly
  the ones last deployed from the page, a stopped stack, a container in the way, the page's own stack), and
  nothing is sent anywhere. Of a partly stopped stack only the running services are updated. An update removes
  the images only the replaced rollback point kept (unnamed, unused; *Settings* switches it off). The stack list
  filters on *Automatic update* and switches it for the ticked stacks at once. A stack that was last deployed
  before 1.0.24 must be updated from the page once before the schedule touches it. Switch it on only for
  images you trust: the page does not verify signatures.
- **Links**: the web pages of the host in one place (instead of a dashboard such as Heimdall): every published TCP
  port of a running container as a link, by stack. *Edit* hides what is no web page (an API or a torrent port);
  *Add link* adds what the ports do not show (a service with `network_mode: host`, the router), with a name and an
  http(s) address. What is hidden and added is kept in the data folder (`links.json`). A search field filters
  them (Enter opens the first); Settings can make Links the page's start page.
- **Containers**: every container, its stack, state and published ports (as links). A row has *Logs* and *Restart*
  (or *Start*); its ⋯ menu has stop, details (the inspect, secret-looking values masked) and remove (only outside a
  stack).
- **Images**: sizes and users; pull, tag, remove (only unused: tick several to remove them at once, *Select untagged*
  ticks the leftovers of pulls). An image kept for a stack's rollback point can be removed too, after a warning: the
  point stays, and the stack's page says *Rollback not possible*.
- **Resources**: the CPU and memory of every running container and of the host; also on the Stacks list (a
  *Memory* column) and on a stack's Summary tab; the host's RAM, CPU and temperature stay on top of every view
  (read from `/proc` and `/sys` alone, without asking Podman: `GET /api/host`). A container near its
  memory limit turns yellow (80 %), then red (95 %). Refreshed every 10 seconds by default; *Settings* has the
  choice (off, 5, 10, 30, 60 seconds), kept in the browser. The page asks Podman for the numbers; nothing is
  stored.
- **Health**: the Pi in one place - CPU temperature (yellow from 70 °C, red from 80 °C, where a Raspberry Pi 4 slows
  down), load against the number of cores, memory, uptime, the file systems that hold the root, the stacks folder and
  any `STACK_UI_HEALTH_PATHS` (each file system once; yellow from 80 % full, red from 90 %), and what Podman holds.
  A container that keeps crashing looks "running" between two crashes: one that its restart policy started again
  3 or more times, the last within 10 minutes, is a *Restart loop* (red, on the Health page, in the header, on its
  stack and in Containers, and the stack counts as Unhealthy); the containers also show how often they were restarted.
  A container whose last exit was the kernel's out-of-memory kill (it reached its `mem_limit`) is marked *Out of
  memory*: raise its limit in the env file.
  Before that: a container whose readings show it at or above 90 % of its memory limit for 30 seconds gets a yellow
  *Memory near limit* (in the header and on the Health page); the usage leaves out the page cache the kernel can drop.
  The line on top shows a disk that is filling up, a restart loop or a power problem next to the host's numbers
  (on the views that read the resources; a phone shows only the numbers). What the
  container cannot read (no thermal zone in a virtual machine) shows as not available; the rest still works.
  On a Raspberry Pi it also reads the firmware's flags: under-voltage and throttling right now (red) or since boot
  (yellow), the usual sign of a weak power supply; the Stacks list shows a *Power problem* tag only then.
- **Checks before a deploy**: the dialog (and `stack-ui-client.py deploy`, also with `--dry-run`) stops with a plain
  message when an external network of the compose file does not exist, a host port is already published by another
  running container, or a Podman secret is missing; it only warns about an image name without a registry
  (`jc21/nginx-proxy-manager` instead of `docker.io/jc21/nginx-proxy-manager`) and a `${VARIABLE}` that has no value
  and no default. The env file's values and the `${VAR:-default}` forms are applied first.
- **Settings that give control of the host**: the dialog lists them before a deploy: `privileged`, `pid: host`, the
  capabilities `ALL`, `SYS_ADMIN`, `SYS_MODULE`, `SYS_PTRACE`, `SYS_RAWIO`, `DAC_READ_SEARCH`, `BPF`,
  `seccomp` / `apparmor` unconfined, a disk device, and a bind mount of a system folder (`/`, `/etc`, `/run`, ...),
  of the Podman socket or of the folder that holds all stacks (`extends` / `include` are reported, their files are
  not read). One the last deploy did not have is marked *new*, and the button waits until you tick that you trust
  the compose file. A *new* one is deployed only from that dialog: *Update* of several selected stacks and the script
  (the API token) are refused, with the setting named.
- **Activity**: what happened, newest first. Every change, written when it ends: deploy, update, start / stop /
  restart / delete, roll back, container, image, network, volume and secret changes, the automatic update, the backup; with
  its result (and error), how long it took and where it came from (*page*, *script*: the API token, *schedule*: the
  daily check). And what a watcher saw while no page may have been open (a look every minute): a restart loop
  starting and ending, an out-of-memory kill, memory near the limit (two looks in a row) starting and ending.
  Filters: changes, warnings, failed, one stack; a stack's Summary shows its last five. The newest 2000 entries
  are kept (`activity.jsonl`); the scripts' API token may read it (`GET /api/activity?show=&stack=&limit=`).
- **Logs**: a container's log, followed as it is written (*Follow*; *Pause*, *Jump to latest*, a filter that marks
  its matches, errors red and warnings yellow, *Download* of what the page holds: its last 5000 lines),
  **Networks**, **Volumes** and **Secrets** (Podman secrets: a value goes in and is never shown again).
- An **API token** for scripts, and `client/stack-ui-client.py` that deploys a folder through the API.

### How stacks are found

A `stack.json` that is a link is not followed, and a stack file over 512 KiB is not read. A folder whose `stack.json`
cannot be used is named under the Stacks list.

A stack is a direct subfolder of `STACKS_DIR` named like a podman-compose project (lowercase letters, digits, `-`
and `_`) that holds a compose file:

1. the one `stack.json` names: `{"compose": "my.yaml", "env": "my.env"}` (`env` may be `null`);
2. else the first of `compose.yaml`, `compose.yml`, `docker-compose.yml`, `docker-compose.yaml`;
3. else its only `*.yaml` / `*.yml` (two or more unknown YAML files and no `stack.json`: not a stack).

The env file is `stack.json`'s, else `.env`, else the only `*.env`, else none.

A stack runs **without a pod**, like Docker Compose (so `userns_mode: keep-id` and the like work), unless its
compose file says otherwise: `x-podman: {in_pod: true}` (or a pod name).

A stack's **other files** are the rest of its folder with one of the suffixes `.yaml .yml .env .sh .md .txt
.json` (flat: no subfolders; at most 512 KiB each). A save or an upload checks them: JSON and YAML must parse,
and a secret-looking key (`*TOKEN`, `*PASSWORD`, `*SECRET`, `*API_KEY`, …) must not hold a literal value —
references are fine: `${VAR}`, `$__file{/run/secrets/x}`, `$__env{VAR}`, `/run/secrets/x`. `.sh` files are made
executable. Hidden folders and the names in
`STACK_UI_IGNORE` are skipped. A stack runs as the podman-compose project of its folder's name, from the folder
(relative paths in the compose file resolve there).

### Install

On the Podman host:

```bash
# 1. the Podman socket (rootful)
sudo systemctl enable --now podman.socket
# 2. the page's password (at least 10 characters): only its hash goes into a Podman secret
read -rs -p 'Stack UI password: ' PW; echo
printf '%s\n' "$PW" | sudo podman run --rm -i ghcr.io/pusztaia/stack-ui:1 --hash-password | sudo podman secret create stack-ui-password -
unset PW
# 3. the example compose file
curl -LO https://raw.githubusercontent.com/pusztaia/stack-ui/main/compose.example.yaml
# 4. where your stacks are, and how you open the page
export STACKS_DIR=/srv/stacks STACK_UI_ALLOWED_HOSTS=127.0.0.1,localhost
# 5. start it
sudo -E podman-compose -f compose.example.yaml up -d
```

Open `http://127.0.0.1:8770` on that host (or through an SSH tunnel). To open it on the LAN, change the port line
to your host's address (e.g. `192.168.1.10:8770:8770`) and add that address to `STACK_UI_ALLOWED_HOSTS`; better,
put it behind a reverse proxy with HTTPS.

**Rootless:** the same without `sudo`: `systemctl --user enable --now podman.socket`, and in the compose file use
the commented socket line (`/run/user/<your UID>/podman/podman.sock`).

Updates: `podman-compose -f compose.example.yaml pull && podman-compose -f compose.example.yaml up -d --force-recreate`. The tag
`:1` follows every 1.x release, `:1.1` only the 1.1.x ones; pin `:1.1.0` for a fixed version.

#### From another computer (Windows PowerShell, macOS, Linux)

`tools/install-pi.py` does the steps above over SSH, with the `ssh` of your computer (Windows 11 has it) and
Python 3.14 or newer there (standard library only):

```powershell
python tools\install-pi.py                                 # interactive: asks the host, rootful / rootless, port ... then goes on
python tools\install-pi.py USER@HOST --dry-run            # the plan and the script, nothing is sent
python tools\install-pi.py USER@HOST                      # install: asks the page's password, then the host's
python tools\install-pi.py USER@HOST --update             # pull and recreate an install made by it
```

Replace `USER@HOST` with the SSH user and the address of your own host (for example `ubuntu@192.168.1.10`).

It finds out whether the host runs Podman rootful or rootless (`--rootful` / `--rootless` to say it), enables the
socket, creates the `stack-ui-password` secret from a hash made on your computer (the password itself is never
sent), writes `~/stack-ui/compose.yaml` (with the hardening of `compose.example.yaml`) and starts it. It changes
nothing when a container named `stack-ui` already runs. `--build` builds the image on the host from this
repository; `--trusted-proxies`, `--allowed-hosts`, `--stacks-dir`, `--loopback` and the rest: `--help`.

### Rootful or rootless?

| | Rootful | Rootless |
|---|---|---|
| Who reaches the socket gets | root on the host | your user's rights |
| Ports below 1024 | yes | needs `net.ipv4.ip_unprivileged_port_start` |
| `privileged`, devices, `network_mode: host` | full | limited |
| Files of bind mounts on the host | the container's UIDs | shifted UIDs (subuid) |
| Networking | native | slower (pasta/slirp) |

Prefer **rootless** where your stacks allow it. Use **rootful** when a stack needs `privileged` containers,
devices or ports below 1024 — and then remember that this page is as powerful as root on that host.

### Security

- Whoever controls the page controls your containers: with a rootful socket that is root on the host.
- Off loopback the page needs a password (its PBKDF2 hash in the `stack-ui-password` Podman secret), a session
  cookie (HttpOnly, SameSite=Strict, 12 h; Secure behind a trusted https proxy), the page's token, and an allowed Host header
  (`STACK_UI_ALLOWED_HOSTS`). With `STACK_UI_USERNAME` set it asks for that user name too. Five wrong sign-ins
  lock an address out for a few minutes. Every sign-in (right, wrong, locked out) is in the Activity log with the
  address it came from, never with what was typed.
- One address holds at most 16 open connections (64 in all); a trusted proxy is not limited per address. Rootless port
  forwarding can make every client look like one address: then all of them share the 16. Put a reverse proxy in front
  and name it in `STACK_UI_TRUSTED_PROXIES`; never name the forwarder itself, which would let any client claim an
  address in `X-Forwarded-For` and get around the sign-in throttle.
- **Changing the password** (*Settings → Password*): the current one, the new one twice (at least 10 characters) and,
  with two-step sign-in, a code. Every device signs in again. The new hash is kept in `settings.json` (so a backup
  holds it); the one set at the install stays on the host. **Forgotten:** set a new one on the host as at the install
  (or delete `password_hash` from `settings.json`, which brings the installed one back) and restart the container; a
  password set on the host replaces the changed one. An API token keeps working: revoke it if someone else may have
  been signed in. Five wrong passwords or codes in *Settings* stop that session's tries for 15 minutes.
- **A damaged `settings.json`** (it cannot be read): the page reads its copy, `settings.json.bak`, written with it. With
  both damaged nobody can sign in, so that an old password does not come back: delete `settings.json` on the host (the
  installed password then signs in) or restore it from a backup. After a hand edit of the file, delete the copy too.
- **Two-step sign-in** (*Settings*, with a password set): signing in also takes the 6-digit code of an authenticator
  app (RFC 6238). Set it up by scanning the QR code (or with the key shown, or on the phone itself with the link),
  then confirm with one code. A lost phone: remove the `totp_secret` line
  from `settings.json` in the data folder on the host. A backup of the data folder holds the key: keep it private.
- The port binds to `127.0.0.1` by default. Use HTTPS (a reverse proxy) when you open it on a network.
- The page sends a Content-Security-Policy: only its own scripts run (a nonce per request), they talk only to the
  page's own server, and no other site can frame it.
- Env files must not hold secrets: a save or an upload with a non-empty `*TOKEN` / `*PASSWORD` / `*SECRET` /
  `*API_KEY` variable is refused. Give a stack a secret as a Podman secret: in its compose file
  `secrets: {my_secret: {external: true}}` (and under the service), created on the *Secrets* page.
- The page's own container (`STACK_UI_SELF`) and its compose project, and `STACK_UI_PROTECTED`, are never stopped,
  restarted, redeployed or removed from the page; the `stack-ui-password` secret (and `STACK_UI_PROTECTED_SECRETS`)
  is never removed.
- Running as root (rootful), files the page writes into `STACKS_DIR` get the owner of their folder, so the stacks
  stay editable by their owner.

### Configuration

| Variable | Default | |
|---|---|---|
| `STACKS_DIR` | — (required) | the stacks folder; mount it at the same path in the container |
| `STACK_UI_ALLOWED_HOSTS` | `127.0.0.1,localhost` | the host names / addresses the page answers to |
| `STACK_UI_PASSWORD_FILE` | `/run/secrets/stack-ui-password` | the password hash (`--hash-password`) |
| `STACK_UI_USERNAME` | (none) | a user name the sign-in asks for besides the password (letters, digits, `. _ -`, at most 64) |
| `STACK_UI_SELF` | the container's `HOSTNAME` | this page's container name (protected) |
| `STACK_UI_PROTECTED` | — | more containers or compose projects that are never stopped or removed |
| `STACK_UI_PROTECTED_NETWORKS` | `podman` | networks that are never removed |
| `STACK_UI_HEALTH_PATHS` | — | More paths whose file system the Health page shows (comma separated; they must be mounted into the container) |
| `STACK_UI_PROTECTED_SECRETS` | — | Podman secrets that are never removed (besides `stack-ui-password`) |
| `STACK_UI_TRUSTED_PROXIES` | — | addresses / networks of the reverse proxies in front of the page (e.g. `172.18.0.0/16`): their `X-Forwarded-For` tells the login throttle who the client is; without it every client behind a proxy counts as the proxy, and they share its 16 connections |
| `STACK_UI_UP_TIMEOUT` | `300` | seconds a `podman-compose` `up` / `start` / `stop` / `down` may run before it is ended (at least 30) |
| `STACK_UI_IGNORE` | — | folders of `STACKS_DIR` that are not stacks |
| `STACK_UI_HIDE_UNDEPLOYED` | `false` | `true`: the Stacks page lists only the stacks that have containers (a new one shows up once created; its own page opens after *Add stack*) |
| `STACK_UI_DATA` | `/data` | where the settings (the API token's hash), the files of each stack's last deploy, the rollback points and the schedule's state are kept; keep it a volume no stack mounts, and back it up (see *Backup* below) |
| `REGISTRY_AUTH_FILE` | — | a `podman login --authfile` file: Podman pulls private images with it, and the update check asks a private image's registry with the login it holds for that registry (sent only to a token address on the registry's own host, over https) |
| `PODMAN_SOCKET` | `/run/podman/podman.sock` | the Podman socket inside the container |
| `STACK_UI_BIND`, `STACK_UI_PORT` | `0.0.0.0`, `8770` | where the page listens in the container |
| `STACK_UI_BACKUP_DIR` | — | a folder in the container (mount a host folder there) where *Settings > Backup > Save on the server* writes; without it only the download is offered |
| `STACK_UI_BACKUP_KEEP` | `10` | how many of its backups the page keeps in `STACK_UI_BACKUP_DIR` (the newest; nothing else there is touched) |

### Backup

The page keeps its own state in its data folder (`STACK_UI_DATA`, `/data` in the container):

| | |
|---|---|
| `settings.json`, `settings.json.bak` | the API token's hash, the two-step key, a changed password's hash; the copy is read when the file is damaged (a backup holds the file only) |
| `schedule.json` | the daily check: its time, the stacks switched to *Automatic update*, the hashes of each stack's files as last deployed from the page, the image versions that failed, the last runs |
| `activity.jsonl`, `activity-watch.json` | the Activity log (the newest 2000 entries), and what its watcher saw last |
| `deployed/<stack>/` | the files of each stack's last deploy (*Differs*, the *Diff* tab) |
| `rollback/<stack>/` | each stack's rollback point |

Lost, the page still works, but no stack can say under *Deployed* whether it matches until its next *Update*, no stack has a rollback
point, the automatic update holds back every stack until it is updated from the page once, and the scripts need a
new API token.

It does not hold (back these up your own way): the stacks folder `STACKS_DIR` (the compose and env files and
their `.history/`); the page's password hash (the `stack-ui-password` Podman secret, or the file your compose file
mounts); the values of Podman secrets (Podman does not give them out: keep them where you made them); the stacks'
own volumes; the images. A rollback point needs its old image on the host: on a new host, *Roll back* says the
image is missing.

*Settings > Backup* makes it: *Download backup* gives a `stack-ui-backup-<date>-<time>.tar.gz` to the browser
(it survives the loss of the host), *Save on the server* writes it into `STACK_UI_BACKUP_DIR` (readable by its
owner only: it holds the API token's hash) and keeps the newest `STACK_UI_BACKUP_KEEP`. It waits for no change to
be running (*Busy* otherwise), so it never holds a deploy half way. The archive holds the files above and
`stack-ui-backup.json` (the version and the time).

By hand instead, while no change runs (the bar at the top of the page is empty). With rootful Podman, run the
commands with `sudo`. First, where `/data` comes from: a volume (`volume <name> …`) or a host folder
(`bind  <path>`):

```bash
podman inspect stack-ui --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Type}} {{.Name}} {{.Source}}{{end}}{{end}}'
```

A volume (Podman 4 or later):

```bash
podman volume export --output stack-ui-data.tar <name>
```

A host folder:

```bash
tar -C <path> -czf stack-ui-data.tar.gz .
```

To restore (a backup from the page, or one made by hand), stop the page, put the files back, and start it again.
A backup from the page unpacks into the data folder as it is (`stack-ui-backup.json` can stay or go):

```bash
podman stop stack-ui
podman volume import <name> stack-ui-data.tar     # a volume: the files are added to what is there
tar -C <path> -xzf stack-ui-data.tar.gz           # a host folder
podman start stack-ui
```

(The `podman volume export` / `import` lines follow Podman's documentation; they were not run against a real
Podman while this was written.)
