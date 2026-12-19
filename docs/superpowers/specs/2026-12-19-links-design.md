# Links page (instead of Heimdall)

## Intent

One page in Stack UI with a clickable link to every web service of the host, so the owner opens a service from
the page they already use and Heimdall can go. The links come by themselves from what runs; the owner hides what
is no web page and adds what the ports cannot show.

## Approaches

- **A) From the published ports, with hiding and links added by hand** (picked by the owner). New stacks show up
  without any work; the noise (API, WebSocket, HTTPS, torrent ports) is hidden once.
- B) Only a list made by hand on the page, as in Heimdall: full control, everything typed in.
- C) A label in each stack's compose file (`stack-ui.link`): travels with the stack, but every stack is edited.

## Goals

- A *Links* view in the side menu: the running containers' published TCP ports as links, grouped by stack
  (containers outside a stack under *Other*), each as the container's name and the port.
- The link's address: the published host IP when the port is bound to one (`${HOST_IP}`), else the host name the
  page was opened at, as the Containers view's port links already do (`portLinks` in `page.html`). No address is
  written into the repository.
- Hide a link (an *Edit* switch shows a hide button on each, and the hidden ones to show again).
- Add a link by hand: a name and an http(s) URL (Home Assistant, Plex, NetAlertX, Orb run with
  `network_mode: host` and publish nothing; the router or the NAS too). Edit and remove those.

## Non-goals

- Renaming an automatic link, icons, ordering by drag, health pings of the services, tiles: not asked for.
- Telling a web port from another by probing it.

## Constraints

- What is hidden and what was added is the page's own state: `STACK_UI_DATA/links.json` (`st.DATA`), never a
  stack's folder (the threat model in CLAUDE.md).
- A URL added by hand must be `http://` or `https://` (no `javascript:`), at most a sane length; names and URLs are
  escaped where shown (`tests/page_escape.js` gets the view and hostile links).
- The change routes are `page_only=True` (the scripts' API token stays out, like the settings).
- Standard library only; the view in `page.html`, no build step.

## Calls made by the builder's side (the owner may change them)

- Only running containers are listed (a stopped one's link leads nowhere); a container that stops drops out and
  comes back with its hidden state kept.
- A hidden automatic link is remembered as `<container name>:<host port>`: a recreated container keeps the same
  name, so a hidden link stays hidden after an update.
- The manual links sit in their own group *Added*, above the stacks, in the order they were added.
- No change lock (`core.operation`): this is no Podman state. Not in the Activity log either (revised while
  building: a settings change is not recorded there, so a link change is not).
- Menu place: right after *Stacks*.

## Left to the builder

- The exact route names (e.g. `GET /api/links`, `POST /api/links` for the whole saved state), the icon, the
  view's layout on a phone, the file's write (atomic, like the settings).

## Later additions

- Each link shows the service's own `/favicon.ico`, loaded by the browser (the server fetches nothing); the
  first letter of the name stands in where there is none. A search field, and Links as a possible start page.
- The icon is looked for in several usual places in turn; an icon address can be set by hand for any link
  (`icons` in `links.json` for the automatic ones, `icon` on a link added by hand), http(s) only.
