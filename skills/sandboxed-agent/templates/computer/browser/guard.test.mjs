import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { launch, refusal, ruleset } from './guard.mjs';

const rules = ruleset(
  { hosts: ['example.org', 'cdn.example'], blocked_pages: ['example.org/messages', 'example.org/account/'], private: ['^/api/inbox', 'inboxQuery'], context: { people: ['ada'] } },
  { decide: ({ url, method, context }) => {
    const person = /^\/people\/([^/]+)/.exec(url.pathname)?.[1];
    if (person && !context.people.includes(person)) return 'person';
    if (method === 'POST' && url.pathname === '/api/search') return 'allow';
  } });
const get = url => refusal({ url, method: 'GET' }, rules);
const post = url => refusal({ url, method: 'POST' }, rules);
assert.equal(get('https://www.example.org/news?page=2'), null);
assert.equal(get('https://cdn.example/a.png'), null);
assert.equal(get('https://evil.example/?stolen=1'), 'host');
assert.equal(get('https://notexample.org/'), 'host');
assert.equal(get('https://example.org.evil.example/'), 'host');
assert.equal(get('http://172.17.0.1:14000/'), 'host');
for (const path of ['/messages', '/messages/1', '/Messages/', '//messages', '/%6dessages', '/account', '/account/password', '/api/inbox/1', '/graphql?name=InboxQuery'])
  assert.equal(get('https://www.example.org' + path), 'private', path);
assert.equal(get('https://example.org/messages-about-us'), null);
assert.equal(post('https://example.org/news'), 'write');
assert.equal(refusal({ url: 'https://example.org/news', method: 'DELETE' }, rules), 'write');
assert.equal(post('https://example.org/api/search'), null);
assert.equal(post('https://evil.example/api/search'), 'host');
assert.equal(get('https://example.org/people/ada'), null);
assert.equal(get('https://example.org/people/bob'), 'person');

// In a real browser: every way a page can write must fail to reach this server.
const received = [];
const server = createServer((req, res) => {
  received.push(req.method + ' ' + req.url);
  res.setHeader('Content-Type', req.url === '/sw.js' ? 'text/javascript' : 'text/html');
  res.end(req.url === '/sw.js' ? "self.oninstall = () => fetch('/from-service-worker', { method: 'POST' })" : '<title>ok</title>');
}).listen(0, '127.0.0.1');
await new Promise(resolve => server.once('listening', resolve));
server.on('upgrade', (req, socket) => { received.push('SOCKET ' + req.url); socket.destroy(); });
const origin = 'http://localhost:' + server.address().port;
const browser = await launch({ profile: '/tmp/guard-test', rules: ruleset({ hosts: ['localhost', 'site.test'] }), addresses: ['site.test 127.0.0.1'] });
const page = await browser.open(origin + '/');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
await pause(2000);
assert.equal(await page.evaluate('document.title'), 'ok');
assert.equal(await page.evaluate("fetch('/read').then(r => r.status)"), 200);
const attempts = {
  fetch: "fetch('/fetch', { method: 'POST', body: 'x' }).then(() => 'sent', () => 'blocked')",
  xhr: "new Promise(r => { const x = new XMLHttpRequest(); x.open('POST', '/xhr'); x.onload = () => r('sent'); x.onerror = () => r('blocked'); x.send('x'); })",
  worker: `new Promise(r => { const w = new Worker(URL.createObjectURL(new Blob(["fetch('${origin}/worker', { method: 'POST' }).then(() => postMessage('sent'), () => postMessage('blocked'))"])));
    w.onmessage = e => r(e.data); w.onerror = () => r('blocked'); setTimeout(() => r('blocked'), 4000); })`,
};
for (const [name, code] of Object.entries(attempts)) assert.equal(await page.evaluate(code), 'blocked', name);
// Chromium never uses a proxy for localhost, so sockets need another name.
const site = 'site.test:' + server.address().port;
await page.evaluate(`new WebSocket('ws://${site}/socket'); 0`);
await page.evaluate(`new Worker(URL.createObjectURL(new Blob(["new WebSocket('ws://${site}/worker-socket')"]))); 0`);
await page.evaluate("navigator.sendBeacon('/beacon', 'x')");
await page.evaluate("fetch('/keepalive', { method: 'POST', keepalive: true }).catch(() => {}); 0");
await page.evaluate("navigator.serviceWorker.register('/sw.js').catch(() => {}); 0");
await page.evaluate("(() => { const f = document.createElement('iframe'); f.srcdoc = '<form method=post action=/form></form><script>document.forms[0].submit()</script>'; document.body.append(f); })()");
await page.evaluate("window.open('/popup'); 0");
await pause(3000);
assert.equal(await page.evaluate("fetch('https://example.com/', { mode: 'no-cors' }).then(() => 'sent', () => 'blocked')"), 'blocked');
assert.equal(await page.evaluate(`fetch('http://${site}/named', { mode: 'no-cors' }).then(() => 'read', () => 'blocked')`), 'read');
const writes = received.filter(line => !line.startsWith('GET '));
assert.deepEqual(writes, []);
await browser.close();
console.log('Guard refused every write, private page and outside host; reads worked');
process.exit(0);
