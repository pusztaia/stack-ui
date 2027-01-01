// The page's logic, run in Node: node tests/page_logic.js <page.js>
// page.js is the page's <script> (tests/test_page_logic.py writes it). It is loaded whole into a sandbox whose DOM
// swallows everything (no browser needed); the checks below then call the page's own functions. Prints one line
// per check and "FAILED n" or "OK n"; exits 1 on a failure.
'use strict';
const vm = require('vm');
const fs = require('fs');

function swallow() {            // any property, call or assignment works and gives this back
  const target = function () {};
  const proxy = new Proxy(target, {
    get(_, key) {
      if (key === Symbol.toPrimitive) return () => '';
      if (key === Symbol.iterator) return function* () {};
      if (key === 'then') return undefined;              // not a promise
      if (key === 'length') return 0;
      return proxy;
    },
    set() { return true; },
    apply() { return proxy; },
    construct() { return proxy; },
  });
  return proxy;
}

const dom = swallow();
const sandbox = {
  document: dom, window: dom, navigator: dom, history: dom, URL: dom, Blob: function () {},
  location: { hash: '', pathname: '/', search: '', replace() {}, reload() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  fetch: () => new Promise(() => {}),                   // nothing answers: no load ever finishes
  setTimeout: () => 0, setInterval: () => 0, clearTimeout() {}, clearInterval() {}, requestAnimationFrame() {},
  confirm: () => false, alert() {}, console,
  URLSearchParams, Intl, encodeURIComponent, decodeURIComponent,
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), sandbox, { filename: 'page.js' });

let failed = 0;
let ran = 0;
function check(name, fn) {
  ran += 1;
  try {
    fn();
    console.log(`ok   ${name}`);
  } catch (e) {
    failed += 1;
    console.log(`FAIL ${name}: ${e.message}`);
  }
}
function eq(got, want, what = '') {
  const a = JSON.stringify(got);
  const b = JSON.stringify(want);
  if (a !== b) throw new Error(`${what} got ${a}, want ${b}`);
}
const page = (code) => vm.runInContext(code, sandbox);   // the page's top-level names (let / const too)

check('esc makes text safe in HTML', () => {
  eq(page(`esc('<a href="x">&\\'</a>')`), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
});

check("a tab that does not exist opens the summary, an object's own names too", () => {
  for (const tab of ['nope', 'constructor', 'toString']) {
    eq(page(`location.hash = '#/stacks/web/${tab}'; parseHash().tab`), 'summary', tab);
  }
});

check('plural', () => {
  eq(page(`[plural(1, 'stack'), plural(2, 'stack'), plural(0, 'restart')]`), ['1 stack', '2 stacks', '0 restarts']);
});

check('memClass: none without a limit, ok, warn from 80 %, bad from 95 %', () => {
  eq(page(`[memClass(5, 0), memClass(79, 100), memClass(80, 100), memClass(94, 100), memClass(95, 100)]`),
     ['', 't-ok', 't-warn', 't-warn', 't-bad']);
});

check('checkFailures names each stack whose registry could not be asked, with the first reason', () => {
  eq(page(`checkFailures({
    web: { status: 'current', images: [] },
    'private-app': { status: 'unknown', images: [{ status: 'current', message: '' }, { status: 'unknown', message: 'registry: HTTP 401' }] },
    odd: { status: 'unknown', images: [] },
  })`), [['private-app', 'registry: HTTP 401'], ['odd', 'no reason given']]);
  eq(page('checkFailures(undefined)'), []);
});

check('without the server\'s limits nothing is judged (the page has no number of its own)', () => {
  page(`HEALTH = null; NEAR = {}; NEAR_AT = 0;
    RES = { host: null, containers: { app: { mem: 999, limit: 1000 } } }; trackNear(); NEAR_AT += 3600000;`);
  eq(page('nearLimit()'), []);
  const loop = page(`restartTag({ restarts: 9, looping: true })`);
  if (!loop.includes('Restart loop') || /\d+ minutes/.test(loop)) throw new Error(loop);
});

check('the limits come from the server: other numbers, other checks and words', () => {
  page(`HEALTH = { limits: { nearLimit: 0.5, nearHoldSeconds: 5, loopRestarts: 3, loopWindowSeconds: 1200 } };
    NEAR = {}; NEAR_AT = 0; globalThis.__clock = 5000000; Date.now = () => globalThis.__clock;
    RES = { host: null, containers: { app: { mem: 600, limit: 1000 } } }; trackNear();
    __clock += 6000; trackNear();`);
  eq(page('nearLimit().map((n) => n.name)'), ['app'], 'over 50 % for 6 s:');
  const loop = page(`restartTag({ restarts: 9, looping: true })`);
  if (!loop.includes('within 20 minutes')) throw new Error(loop);
  if (!page('nearText(nearLimit()[0])').includes('60 %')) throw new Error(page('nearText(nearLimit()[0])'));
});

check('memory near the limit: only after 30 s of readings, and gone when it drops', () => {
  page(`HEALTH = { limits: { nearLimit: 0.9, nearHoldSeconds: 30, loopRestarts: 3, loopWindowSeconds: 600 } };
    NEAR = {}; NEAR_AT = 0;
    globalThis.__clock = 1000000; Date.now = () => globalThis.__clock;
    globalThis.__read = (mem) => { RES = { host: null, containers: { app: { mem, limit: 1000 }, small: { mem: 10, limit: 1000 } } }; trackNear(); };`);
  page('__read(950)');
  eq(page('nearLimit().map((n) => n.name)'), [], 'first reading:');
  page('__clock += 1000; __read(950)');                  // the page reads twice when it opens
  eq(page('nearLimit().map((n) => n.name)'), [], 'one second later:');
  page('__clock += 29000; __read(960)');
  eq(page('nearLimit().map((n) => n.name)'), ['app'], '30 s later:');
  page('__clock += 10000; __read(500)');
  eq(page('nearLimit()'), [], 'below again:');
  page('__clock += 10000; __read(990)');
  eq(page('nearLimit()'), [], 'a new spike starts the 30 s again:');
  page('RES = { host: null, containers: { app: { mem: 990, limit: 0 } } }; __clock += 60000; trackNear()');
  eq(page('nearLimit()'), [], 'no limit:');
});

check('healthTag names the state in its title too', () => {
  const tag = page(`healthTag('unhealthy')`);
  if (!tag.includes('title="Healthcheck: unhealthy"') || !tag.includes('t-bad')) throw new Error(tag);
  eq(page(`healthTag('')`), '');
});

check('portLinks: the ports, else "host network" for network_mode: host, else a dash', () => {
  eq(page(`portLinks({ports: [{host: '', port: 5353, protocol: 'udp'}], hostNetwork: false})`), '<span class="muted">5353/udp</span>');
  if (!page(`portLinks({ports: [], hostNetwork: true})`).includes('>host network</span>')) throw new Error('host');
  eq(page(`portLinks({ports: [], hostNetwork: false})`), '<span class="muted small">—</span>');
});

check('restartTag: nothing, a count, a loop, out of memory', () => {
  eq(page(`restartTag({ restarts: 0 })`), '');
  const count = page(`restartTag({ restarts: 2, looping: false })`);
  if (!count.includes('2× restarted') || !count.includes('t-idle')) throw new Error(count);
  const loop = page(`restartTag({ restarts: 9, looping: true, oom: true })`);
  if (!loop.includes('Restart loop') || !loop.includes('Out of memory') || !loop.includes('t-bad')) throw new Error(loop);
  const oomOnly = page(`restartTag({ restarts: 0, oom: true })`);
  if (!oomOnly.includes('Out of memory')) throw new Error(oomOnly);
});

check('activityResult colours', () => {
  const cls = (e) => /tag (t-[a-z]+)/.exec(page(`activityResult(${JSON.stringify(e)})`))[1];
  eq([cls({ result: 'ok' }), cls({ result: 'failed' }), cls({ result: 'rolled-back' }), cls({ result: 'skipped' }),
      cls({ type: 'warning', kind: 'restart-loop', result: 'started' }),
      cls({ type: 'warning', kind: 'memory-near', result: 'started' }),
      cls({ type: 'warning', kind: 'memory-near', result: 'ended' }), cls({ result: 'something new' })],
     ['t-ok', 't-bad', 't-warn', 't-idle', 't-bad', 't-warn', 't-ok', 't-idle']);
});

check('a sign-in row: its name, the client, green / red / yellow', () => {
  const row = (result) => page(`activityRows([{ at: '2026-11-28T06:00:00Z', type: 'login', kind: 'sign-in', target: '203.0.113.7', stack: '', result: '${result}', message: '', seconds: null, source: 'page' }])`);
  const ok = row('ok');
  if (!ok.includes('<b>Sign-in</b>') || !ok.includes('203.0.113.7') || !ok.includes('t-ok')) throw new Error(ok);
  if (!row('failed').includes('t-bad')) throw new Error(row('failed'));
  if (!row('throttled').includes('t-warn')) throw new Error(row('throttled'));
});

check('activityRows escapes what a container or an error message says', () => {
  const html = page(`activityRows([{ at: '2026-11-17T06:00:00Z', type: 'change', kind: '<b>x</b>', target: '<img src=x onerror=alert(1)>',
    stack: 'web"x', result: 'failed', message: '<script>alert(1)</script>', seconds: 1.5, source: 'page' }])`);
  for (const bad of ['<img', '<script', '<b>x', 'web"x']) {
    if (html.includes(bad)) throw new Error(`not escaped: ${bad}`);
  }
  if (!html.includes('page · 1.5 s')) throw new Error('the source and the time are missing');
});

check('progressHtml: nothing without progress, a bar of images done, a busy bar when the total is unknown', () => {
  eq(page('progressHtml(null)'), '');
  eq(page("progressHtml({ text: 'x' })"), '');
  const known = page(`progressHtml({ progress: { step: 'Pulling images', detail: 'jellyfin, 5 layers', done: 1, total: 4 } })`);
  for (const want of ['width:25%', 'aria-valuenow="1"', 'aria-valuemax="4"', 'Pulling images 1/4', 'jellyfin, 5 layers']) {
    if (!known.includes(want)) throw new Error(`missing ${want}: ${known}`);
  }
  const busy = page(`progressHtml({ progress: { step: 'Recreating containers', detail: '', done: null, total: null } })`);
  if (!busy.includes('progress busy') || busy.includes('aria-valuenow') || busy.includes('null')) throw new Error(busy);
  const over = page(`progressHtml({ progress: { step: 'x', detail: '', done: 5, total: 4 } })`);
  if (!over.includes('width:100%')) throw new Error(over);
});

check('progressHtml escapes what podman said', () => {
  const html = page(`progressHtml({ progress: { step: '<b>s</b>', detail: '<img src=x onerror=alert(1)>', done: 0, total: 1,
    layers: [{ id: '<i>x', state: '<u>y' }] } }, true)`);
  for (const bad of ['<img', '<b>', '<i>', '<u>']) {
    if (html.includes(bad)) throw new Error(html);
  }
});

check('progressHtml: a layer that downloads shows its bytes, and the bar counts the part of the image that came', () => {
  const html = page(`progressHtml({ progress: { step: 'Pulling images', detail: '', done: 1, total: 2, part: 0.5, layers: [
    { id: 'aaaaaaaaaaaa', state: 'pulling', current: 12100000, total: 118800000 }, { id: 'bbbbbbbbbbbb', state: 'waiting' }] } }, true)`);
  for (const want of ['width:75%', 'aria-valuenow="1.5"', 'Pulling images 1/2', '12.1 / 118.8 MB', 'width:10%', 'waiting']) {
    if (!html.includes(want)) throw new Error(`missing ${want}: ${html}`);
  }
});

check('hostLine: the host RAM, CPU and temperature from /api/host, on every view', () => {
  page("HOST = { memTotal: 4e9, memUsed: 1.9e9, cpu: 44.6, cpus: 4, temperature: { celsius: 55.2, level: 'ok' } }; HEALTH = null; RES = null");
  const line = page('hostLine()');
  for (const want of ['title="RAM"', 'title="CPU"', '44.6 %', '55 °C']) if (!line.includes(want)) throw new Error(`missing ${want}: ${line}`);
  if (line.includes('cores')) throw new Error(`no number of cores: ${line}`);
  // a pictogram on screen; a screen reader still hears the word
  for (const want of ['<span class="sr">RAM</span>', '<span class="sr">CPU</span>']) if (!line.includes(want)) throw new Error(`missing ${want}: ${line}`);
  page("HOST.temperature.level = 'bad'");
  if (!page('hostLine()').includes('tag t-bad')) throw new Error('a hot CPU is not marked');
  page('HOST = null');
  eq(page('hostLine()'), '');
});

check('imageHtml: an image name breaks after / and :, never inside a word, and stays escaped', () => {
  eq(page("imageHtml('docker.io/library/nginx:latest')"), 'docker.io/<wbr>library/<wbr>nginx:<wbr>latest');
  eq(page("imageHtml('<b>/x')"), '&lt;b&gt;/<wbr>x');
});

check('linkGroups: the running containers\' TCP ports by stack, the added ones first, the hidden ones apart', () => {
  const cs = JSON.stringify([
    { name: 'omni', state: 'running', stack: 'omniroute', ports: [{ host: '192.0.2.10', port: 20228, protocol: 'tcp' }, { host: '192.0.2.10', port: 20229, protocol: 'tcp' }] },
    { name: 'stock', state: 'running', stack: 'homestock', ports: [{ host: '0.0.0.0', port: 8768, protocol: 'tcp' }] },
    { name: 'dns', state: 'running', stack: '', ports: [{ host: '', port: 53, protocol: 'udp' }, { host: '', port: 8081, protocol: 'tcp' }] },
    { name: 'old', state: 'exited', stack: 'homestock', ports: [{ host: '', port: 9000, protocol: 'tcp' }] }]);
  const saved = JSON.stringify({ hidden: ['omni:20229'], added: [{ name: 'Router', url: 'http://192.0.2.1/' }] });
  const r = page(`linkGroups(${cs}, ${saved}, 'pi.local')`);
  eq(r.groups.map((g) => g.title).join(','), 'Added,homestock,omniroute,Other');
  eq(r.groups[0].links[0].url, 'http://192.0.2.1/');
  eq(r.groups[1].links.map((l) => l.url).join(','), 'http://pi.local:8768/');       // bound to every address: the page's host
  eq(r.groups[2].links.map((l) => l.url).join(','), 'http://192.0.2.10:20228/');    // 20229 is hidden
  eq(r.groups[3].links.map((l) => `${l.name}:${l.port}`).join(','), 'dns:8081');   // no UDP, no stopped container
  eq(r.hidden.map((l) => l.key).join(','), 'omni:20229');
  eq(page(`linkGroups([], { hidden: [], added: [] }, 'h').groups.length`), 0);
});

check('portUrl: a port that is 443 or 8443 inside the container is https, the rest http', () => {
  eq(page(`portUrl({ host: '', port: 8443, container: 443 }, 'pi.local')`), 'https://pi.local:8443/');
  eq(page(`portUrl({ host: '192.0.2.10', port: 9443, container: 8443 }, 'h')`), 'https://192.0.2.10:9443/');
  eq(page(`portUrl({ host: '0.0.0.0', port: 8443, container: 80 }, 'h')`), 'http://h:8443/');
});

check('linkHtml: the port stands out and an https link says so', () => {
  const html = page(`linkHtml({ key: 'heimdall:8443', name: 'heimdall', port: 8443, url: 'https://h:8443/' }, { title: 'heimdall' })`);
  if (!html.includes('<span class="lk-port">:8443</span>')) throw new Error(html);
  if (!html.includes('https')) throw new Error(html);
  const plain = page(`linkHtml({ key: 'a:80', name: 'a', port: 80, url: 'http://h:80/' }, { title: 'a' })`);
  if (plain.includes('https')) throw new Error(plain);
});

check('filterLinks: by name, stack, port or address, case ignored; empty groups dropped', () => {
  const groups = JSON.stringify([
    { title: 'Added', added: true, links: [{ name: 'Router', url: 'http://192.0.2.1/' }] },
    { title: 'homestock', links: [{ key: 'stock:8768', name: 'stock', port: 8768, url: 'http://h:8768/' }] },
    { title: 'omniroute', links: [{ key: 'omni:20228', name: 'omni', port: 20228, url: 'http://h:20228/' }] }]);
  const titles = (q) => page(`filterLinks(${groups}, ${JSON.stringify(q)})`).map((g) => `${g.title}:${g.links.length}`).join(',');
  eq(titles(''), 'Added:1,homestock:1,omniroute:1');
  eq(titles('ROUT'), 'Added:1,omniroute:1');      // the name Router, the stack omniroute
  eq(titles('8768'), 'homestock:1');
  eq(titles('192.0.2'), 'Added:1');
  eq(titles('nothing'), '');
});

check('parseHash: an empty address opens the chosen start page', () => {
  eq(page(`START = 'links'; location.hash = ''; parseHash().view`), 'links');
  eq(page(`START = 'stacks'; location.hash = ''; parseHash().view`), 'stacks');
  eq(page(`START = 'links'; location.hash = '#/stacks'; parseHash().view`), 'stacks');
});

check('linkHtml: the site icon from the service itself, over the first letter of the name', () => {
  const html = page(`linkHtml({ key: 'stock:8768', name: 'homestock', port: 8768, url: 'http://192.0.2.10:8768/' }, { title: 'homestock' })`);
  if (!html.includes('<span class="lk-ico" aria-hidden="true">H<img src="http://192.0.2.10:8768/favicon.ico" data-next=')) throw new Error(html);
  const added = page(`linkHtml({ name: 'router', url: 'https://192.0.2.1/admin/x', index: 0 }, { title: 'Added', added: true })`);
  if (!added.includes('src="https://192.0.2.1/favicon.ico"')) throw new Error(added);
});

check('linkHtml: an icon set by hand first, then the usual places of a site icon, one after another', () => {
  const tries = (l) => {
    const html = page(`linkHtml(${JSON.stringify(l)}, { title: 'x' })`);
    const src = html.match(/<img src="([^"]*)"/)[1];
    const next = (html.match(/data-next="([^"]*)"/) || [, ''])[1];
    return [src, ...next.split(' ').filter(Boolean)];
  };
  const auto = tries({ key: 'jellyfin:8096', name: 'jellyfin', port: 8096, url: 'http://h:8096/' });
  eq(auto[0], 'http://h:8096/favicon.ico');
  for (const path of ['/favicon.png', '/favicon.svg', '/apple-touch-icon.png', '/web/favicon.ico', '/icons/favicon-32.png', '/static/icons/favicon-32.png']) {
    if (!auto.includes(`http://h:8096${path}`)) throw new Error(`${path} is not tried: ${auto}`);
  }
  eq(tries({ key: 'j:1', name: 'j', port: 1, url: 'http://h:1/', icon: 'http://h:1/i.png' })[0], 'http://h:1/i.png');
});

check('linkGroups: an icon set by hand for an automatic link goes with it', () => {
  const cs = JSON.stringify([{ name: 'jf', state: 'running', stack: 'media', ports: [{ host: '', port: 8096, protocol: 'tcp' }] }]);
  const saved = JSON.stringify({ hidden: [], added: [], icons: { 'jf:8096': 'http://h/i.png' } });
  eq(page(`linkGroups(${cs}, ${saved}, 'h').groups[0].links[0].icon`), 'http://h/i.png');
  eq(page(`linkGroups(${cs}, { hidden: [], added: [] }, 'h').groups[0].links[0].icon`), undefined);   // an older state has no icons
});

check('serviceChoiceHtml: the services of an update, those with a newer image ticked', () => {
  const plan = (partial) => JSON.stringify({ action: 'update', partial, services: [
    { name: 'app', image: 'docker.io/x/app:1', containers: ['web-app'] }, { name: 'db', image: 'docker.io/x/db:2', containers: ['web-db'] }] });
  page("UPDATES = { checkedAt: 'x', stacks: { web: { status: 'update', images: [{ container: 'web-db', status: 'update' }] } } }");
  const html = page(`serviceChoiceHtml('web', ${plan(true)})`);
  for (const want of ['data-service="app"', 'data-service="db" checked', 'docker.io/x/db:2', 'Update available']) {
    if (!html.includes(want)) throw new Error(`missing ${want}: ${html}`);
  }
  if (html.includes('data-service="app" checked')) throw new Error(`app has no newer image: ${html}`);
  page("UPDATES = { checkedAt: '', stacks: {} }");
  const all = page(`serviceChoiceHtml('web', ${plan(true)})`);
  if (!all.includes('data-service="app" checked') || !all.includes('data-service="db" checked')) throw new Error(`none known: all ticked: ${all}`);
  const locked = page(`serviceChoiceHtml('web', ${plan(false)})`);
  if (locked.includes('data-service') || !locked.includes('Every service is updated')) throw new Error(locked);
  eq(page(`serviceChoiceHtml('web', { action: 'update', partial: true, services: [{ name: 'a', image: 'i', containers: [] }] })`), '');
  eq(page(`serviceChoiceHtml('web', { action: 'create', partial: false, services: [] })`), '');
});

check('progressHtml: a pull\'s layers with their state in a dialog, not in the bar on top', () => {
  const op = `{ progress: { step: 'Pulling images', detail: 'x', done: 0, total: 1, layers: [
    { id: 'aaaaaaaaaaaa', state: 'pulling' }, { id: 'bbbbbbbbbbbb', state: 'exists' }, { id: 'cccccccccccc', state: 'done' }] } }`;
  const dialog = page(`progressHtml(${op}, true)`);
  for (const want of ['class="layers"', 'aaaaaaaaaaaa', 'downloading', 'bbbbbbbbbbbb', 'already here', 'cccccccccccc', 'done']) {
    if (!dialog.includes(want)) throw new Error(`missing ${want}: ${dialog}`);
  }
  if (page(`progressHtml(${op})`).includes('class="layers"')) throw new Error('the bar on top lists the layers');
  if (page(`progressHtml({ progress: { step: 's', detail: '', done: 0, total: 1, layers: [] } }, true)`).includes('class="layers"')) {
    throw new Error('an empty list');
  }
});

check('the routes', () => {
  const route = (hash) => page(`location.hash = ${JSON.stringify(hash)}; parseHash()`);
  eq(route('#/activity'), { view: 'activity', stack: '' });
  eq(route('#/activity/web'), { view: 'activity', stack: 'web' });
  eq(route('#/stacks/web/files'), { view: 'detail', name: 'web', tab: 'files' });
  eq(route('#/stacks/web/nope'), { view: 'detail', name: 'web', tab: 'summary' });
  eq(route('#/health'), { view: 'health' });
  eq(route('#/whatever'), { view: 'stacks' });
});

check('moreItems: a running stack can be restarted whole, a stopped or protected one not', () => {
  page(`STACKS = [{ name: 'up', stack: { status: 1 } }, { name: 'down', stack: { status: 0 } },
    { name: 'own', protected: true, stack: { status: 1 } }]`);
  const restart = (n) => page('moreItems')(n).find((i) => i.label === 'Restart stack…');
  eq(restart('up').disabled, false);
  eq(restart('down').disabled, true);
  eq(restart('own'), undefined);
  page('STACKS = []');
});

check('queueHtml: what runs and where it is, what waits, what ended; nothing without items', () => {
  eq(page('queueHtml([], null)'), '');
  const items = [
    { id: 1, stack: 'a', action: 'restart', state: 'done', error: '', busy: '', seconds: 4 },
    { id: 2, stack: 'b', action: 'restart', state: 'running', error: '', busy: '', seconds: 12 },
    { id: 3, stack: 'c', action: 'stop', state: 'waiting', error: '', busy: '', seconds: null },
    { id: 4, stack: 'd', action: 'start', state: 'failed', error: 'no <containers>', busy: '', seconds: 1 },
  ];
  sandbox.items = items;
  const html = page(`queueHtml(items, { kind: 'stack-restart', target: 'b', progress: { step: 'Restarting', detail: 'Container b-web <started>' } })`);
  for (const want of ['Restart b', 'Running', '12 s', 'Restarting', 'Container b-web &lt;started&gt;', 'data-qcancel="2"',
    'Stop c', 'Waiting', 'data-qcancel="3"', 'Done', 'Failed', 'no &lt;containers&gt;', '1 left', 'data-qall', 'data-qclear']) {
    if (!html.includes(want)) throw new Error(`missing ${want}`);
  }
  if (html.includes('data-qcancel="1"') || html.includes('data-qcancel="4"')) throw new Error('an ended item has a cancel button');
  const ended = page(`queueHtml([{ id: 9, stack: 'a', action: 'stop', state: 'cancelled', error: '', busy: '', seconds: 2 }], null)`);
  if (ended.includes('data-qall') || !ended.includes('data-qclear') || !ended.includes('Cancelled')) throw new Error('ended only: Clear, no Cancel all');
  const busy = page(`queueHtml([{ id: 5, stack: 'e', action: 'start', state: 'waiting', error: '', busy: 'Busy: the deploy of x', seconds: null }], null)`);
  if (!busy.includes('the deploy of x')) throw new Error('a waiting item says why');
});

check('the selection bar offers start, stop and restart of the selected stacks', () => {
  for (const a of ['sel-restart', 'sel-start', 'sel-stop']) {
    if (!page('act.toString()').includes(`'${a}'`)) throw new Error(`act has no ${a}`);
    if (!page('renderTable.toString()').includes(`data-act="${a}"`)) throw new Error(`the bar has no ${a}`);
  }
});

check('a stack row says its state in words, not by colour alone', () => {
  const row = (status, states) => page(`stateTag({ stack: ${status === null ? 'null' : `{ status: ${status} }`}, containers: ${JSON.stringify(states.map((st) => ({ state: st })))} })`);
  if (!row(1, ['running']).includes('t-ok') || !row(1, ['running']).includes('>Running<')) throw new Error('running');
  if (!row(1, ['running', 'exited']).includes('t-warn')) throw new Error('partly');
  if (!row(0, ['exited']).includes('>Stopped<')) throw new Error('stopped');
  if (!row(null, []).includes('>Not deployed<')) throw new Error('not deployed');
});

check('no record of the last deploy is a quiet dash with its reason, not a grey Unknown tag', () => {
  page(`DRIFT = { a: { state: 'unknown' } }`);
  const cell = page(`driftCell({ name: 'a', stack: { status: 1 } })`);
  if (cell.includes('Unknown') || !cell.includes('—') || !cell.includes('title=')) throw new Error(cell);
  const detail = page(`driftCell({ name: 'a', stack: { status: 1 } }, true)`);
  if (!detail.includes('Not known yet')) throw new Error(`the stack page says it in words: ${detail}`);
});

check('the command palette finds views and stacks', () => {
  page(`STACKS = [{ name: 'media', containers: [] }, { name: 'grafana', containers: [] }]`);
  const hashes = (q) => page(`paletteItems(${JSON.stringify(q)})`).map((i) => i.hash || i.run);
  if (!hashes('med').includes('#/stacks/media/summary')) throw new Error('a stack');
  if (hashes('med').includes('#/stacks/grafana/summary')) throw new Error('only what matches');
  if (!hashes('heal').includes('#/health')) throw new Error('a view');
  if (page(`paletteItems('')`).length < 12) throw new Error('every view without a query');
  if (!hashes('update').includes('check-updates')) throw new Error('an action');
});

check('the health tiles: temperature, load, memory and disk, each with its level', () => {
  const tiles = page(`healthTiles({ temperature: { celsius: 72.4, level: 'warn' }, load: { one: 0.5, five: 0.4, fifteen: 0.3, cpus: 4, level: 'ok' },
    disks: [{ path: '/', percent: 91.2, level: 'bad', free: 1e9, total: 3e10 }] }, { memUsed: 2e9, memTotal: 4e9 })`);
  for (const want of ['Temperature', '72.4', 'Load', 'Memory', 'Disk', '91.2', 'data-level="warn"', 'data-level="bad"']) {
    if (!tiles.includes(want)) throw new Error(`missing ${want}`);
  }
  const none = page(`healthTiles({ temperature: null, load: null, disks: [] }, null)`);
  if (!none.includes('not available here')) throw new Error('what cannot be read says so');
});

check('the editor colours yaml and env, and never lets the text become HTML', () => {
  const hl = (t, yaml) => page(`highlight(${JSON.stringify(t)}, ${yaml})`);
  if (!hl('services:', true).includes('<span class="h-key">services</span>')) throw new Error('a key');
  if (!hl('  # note', true).includes('class="h-com"')) throw new Error('a comment');
  if (!hl('TZ=UTC', false).includes('<span class="h-key">TZ</span>')) throw new Error('an env name');
  const bad = hl('a: "<img src=x>"  # <b>', true);
  if (bad.includes('<img') || bad.includes('<b>')) throw new Error(bad);
});

check('a column with nothing in any row is left out', () => {
  eq(page(`emptyColumns(['<span class="muted small">—</span>'], ['<span class="tag t-ok">Matches</span>'])`), ['no-mem']);
  eq(page(`emptyColumns(['<span>12 MB</span>'], ['<span class="muted small" title="x">—</span>'])`), ['no-drift']);
});

(async () => {
  console.log(failed ? `FAILED ${failed} of ${ran}` : `OK ${ran}`);
  process.exit(failed ? 1 : 0);
})();
