# Stack UI how-to

Step by step, for the everyday jobs. The [README](../README.md) is the reference (every feature, the settings, the
security model); this page says which buttons to press. The labels below are the page's own.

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
Without the installer: README, *Install*.

Open `http://<host>:8770`. Off the host itself the page asks for the password (and the user name, if
`STACK_UI_USERNAME` is set). Five wrong tries lock your address out for a few minutes. A session lasts 12 hours;
*Sign out* is at the bottom of the side bar.

The page answers only to the names in `STACK_UI_ALLOWED_HOSTS`: open it by an address you put there.

## 2. Find your way around

- **Side bar:** Stacks, Links, Containers, Resources, Health, Activity, Images, Logs, Networks, Volumes, Secrets,
  Settings; *Theme* switches light / dark. On a narrow screen (a phone, under 900 px) it is a row at the top that scrolls sideways.
- **The line on top** of every view: the host's memory, CPU and temperature, and a warning when a disk fills up, a
  container is in a restart loop or the power supply is weak.
- **The change bar:** one change runs at a time. While it runs, a bar under the line on top says what it is and how
  far it is (pulling images: how many, how many bytes; recreating containers; waiting for health checks). A
  `podman-compose` command can be stopped there with *Cancel*. Under it is the start / stop / restart queue
  (section 7).
- **Settings:** the start page (Stacks or Links), how often the numbers refresh, the daily check's time, the API
  token, the backup.

## 3. Add a stack

A stack is a folder of `STACKS_DIR` with a compose file (README, *How stacks are found*).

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

Every save keeps the previous version in the folder's `.history/`: the *History* tab shows them and restores one.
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
- *Cancel all* empties the queue and stops the running one.

The queue lives on the server: every open tab shows the same, and it goes on when you close the page.

A single container (Containers view, or a stack's *Containers* tab) can be started, stopped and restarted on its own;
that does not go through the queue.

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

It waits until no change runs. It does **not** hold the stacks folder, the page's password, the secrets' values,
the stacks' volumes or the images: back those up your own way. Restore: README, *Backup*.

## 15. Deploy from a script

1. *Settings* > generate an API token (it is shown once).
2. On any machine with Python 3.14+:

   ```bash
   export STACK_UI_URL=http://192.0.2.10:8770 STACK_UI_API_TOKEN=...
   python client/stack-ui-client.py deploy ./my-app --dry-run   # the differences and the plan
   python client/stack-ui-client.py deploy ./my-app             # save the files, then create or update
   ```

The token opens the API but not the page, and not the settings, the schedule, the backup or the automatic-update
switches. The Activity log shows its changes as *script*.

## 16. Update Stack UI itself

From your computer:

```powershell
python tools\install-pi.py ubuntu@192.0.2.10 --update
```

or on the host, in the folder of its compose file: `podman-compose pull && podman-compose up -d` (with `sudo` when
rootful). The tag `:1` follows every 1.x release; pin `:1.1.19` for a fixed version. The page cannot update its own
stack (it is protected).

## 17. Troubleshooting

| You see | What it means, what to do |
|---|---|
| *Busy* / a change is refused | Another change runs (the change bar names it). Wait, or *Cancel* it. Start / stop / restart wait in the queue instead. |
| The page does not open by a new address | Add the address to `STACK_UI_ALLOWED_HOSTS` and recreate the page's container. |
| Locked out after wrong passwords | Wait a few minutes; the Activity log shows the tries. |
| *Unknown* on every stack | The data folder was lost or is new: the next *Update* of each stack records it again. |
| *Differs* | The files were changed outside the page. See the diff; *Update* deploys them. |
| *Rollback not possible* | An image of the rollback point was removed. The next update makes a new point. |
| A deploy stops at its checks | The message names the missing network, the taken port or the missing secret: create it, or change the compose file. |
| A command ended after 5 minutes | `up`, `start`, `stop`, `down` may run 5 minutes (`STACK_UI_UP_TIMEOUT`), a pull 15. The error names the containers that are not healthy yet: see their logs. |
| *Restart loop* / *Out of memory* | Health and the container's logs say why; for out of memory, raise its `mem_limit`. |
| *Power problem* | The Pi saw under-voltage: use a stronger power supply. |
| A link has no icon | The service serves no favicon where the page looks; its first letter is shown instead. |
