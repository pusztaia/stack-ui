# Stack UI

A small web page for the compose stacks of a [Podman](https://podman.io) host. Every folder with a compose file is a
stack; Stack UI runs it with [podman-compose](https://github.com/containers/podman-compose) through the Podman socket.
One container, Python 3.14 (standard library) + PyYAML, no database.

<p align="center"><img src="docs/architecture.svg" width="860" alt="A browser and a deploy script reach the Stack UI container over HTTP. On the Podman host Stack UI runs podman-compose and talks to Podman over its socket; Podman runs the stacks' containers. Stack UI keeps its own state in STACK_UI_DATA and edits the stacks' files in STACKS_DIR, which a container may mount. It asks image registries whether a newer image exists."></p>

The page's own state lives in `STACK_UI_DATA`, never in a stack's folder: a container that mounts its folder could
write it.

- **Stacks:** create, edit (every save versioned, a diff first), update only what changed, roll back, start / stop /
  restart in a queue, delete; checks before a deploy, with a warning for settings that give a container control of
  the host.
- **Image updates:** a daily check against the registries; *Automatic update* per stack, rolled back when it fails.
- **Links:** every published web port of the host in one place, with hidden and added links.
- **Containers, Images, Networks, Volumes, Secrets, Logs:** the usual Podman objects; old images freed safely.
- **Resources, Health, Activity:** CPU, memory, temperature, disks, restart loops, out-of-memory kills, power
  problems; a log of every change.
- **Backup** of the page's own state, and an **API token** with `client/stack-ui-client.py` for scripts.

**How to use it:** [docs/HOWTO.md](docs/HOWTO.md), step by step, with the reference (every feature, the
configuration, security, backup) at its end.

## Screenshots

With demo data.

<p align="center"><img src="docs/screenshots/stacks.png" width="860" alt="The Stacks view: five running stacks with their containers, memory, deploy state and an available image update."></p>
<p align="center">
<img src="docs/screenshots/links.png" width="425" alt="The Links view: every published web port of the host, grouped by stack.">
<img src="docs/screenshots/resources.png" width="425" alt="The Resources view: CPU and memory of the host and of each container.">
</p>
<p align="center"><img src="docs/screenshots/files.png" width="860" alt="A stack's Files tab: the compose and env editor with line numbers and colours."></p>

## Install

From your computer, over SSH (Python 3.14+; put in your own user and host):

```powershell
python tools\install-pi.py USER@HOST --dry-run   # the plan, nothing is sent
python tools\install-pi.py USER@HOST             # install: asks the page's password, then the host's
python tools\install-pi.py USER@HOST --update    # pull and recreate it
```

Then open `http://<host>:8770`. By hand on the host, rootless, behind a reverse proxy, and every setting:
[docs/HOWTO.md](docs/HOWTO.md#install).

## Security in short

Whoever controls the page controls your containers: with rootful Podman that is root on the host. Off loopback it
needs a password, and it answers only to the names in `STACK_UI_ALLOWED_HOSTS`; use HTTPS (a reverse proxy) on a
network.

- **Two-step sign-in** (optional): a code from an authenticator app besides the password, set up in *Settings* by
  scanning a QR code.
- A new setting that gives a container control of the host (privileged, the Podman socket, a system folder, …) is
  deployed only from the page's dialog, after a tick; not by *Update* for several stacks or by a script.
- Env files must not hold secrets: use Podman secrets.
- The published image is built with Debian's security updates and checked for known vulnerabilities every week.

Details: [docs/HOWTO.md](docs/HOWTO.md#security).

## Development

Python 3.14, and Node.js for the tests that run the page's script (they are skipped without it):

```bash
pip install pyyaml -r requirements-dev.txt
ruff check .                              # the linter (rules in ruff.toml), as the CI runs it
python tools/test.py                      # the whole suite, its modules side by side (or: python -m unittest discover -s tests)
python tools/test.py power_queue          # only tests/test_power_queue.py; --wsl runs it in WSL (Linux) on a copy
```

The tests use a mock libpod API and a fake podman-compose, never a real Podman. What a real Podman answers is
checked against a cut-down sample of one (`tests/fixtures/podman-5.7`, made by `tools/podman-sample.py`).


## License

MIT
