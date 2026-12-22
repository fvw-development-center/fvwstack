import assert from 'node:assert/strict';
import { createSocket } from 'node:dgram';
import { createServer } from 'node:http';
import { connect as dial, createServer as listen } from 'node:net';
import { connect as secure } from 'node:tls';
import { launch, refusal, ruleset, webOnly } from './guard.mjs';

const rules = ruleset(
  { hosts: ['example.org', 'cdn.example'], blocked_pages: ['example.org/messages', 'example.org/account/'], private: ['^/api/inbox', 'inboxQuery'], context: { people: ['ada'] } },
  { decide: ({ url, path, method, context }) => {
    const person = /^\/people\/([^/]+)/.exec(path)?.[1];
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
assert.equal(get('http://www.example.org:14000/'), 'host');
assert.equal(get('https://www.example.org:443/'), null);
for (const path of ['/messages', '/messages/1', '/Messages/', '//messages', '/%6dessages', '/messages.json', '/messages;x=1', '/messages%20', '/news/..%2fmessages', '/news/%2e%2e/messages', '/news%5c..%5cmessages', '/account', '/account/password', '/api/inbox/1', '/graphql?name=InboxQuery'])
  assert.equal(get('https://www.example.org' + path), 'private', path);
assert.equal(get('https://example.org/messages-about-us'), null);
assert.equal(post('https://example.org/news'), 'write');
assert.equal(refusal({ url: 'https://example.org/news', method: 'DELETE' }, rules), 'write');
assert.equal(post('https://example.org/api/search'), null);
assert.equal(post('https://evil.example/api/search'), 'host');
assert.equal(get('https://example.org/people/ada'), null);
assert.equal(get('https://example.org/people/bob'), 'person');
assert.equal(get('https://example.org/people/ada/..%2fbob'), 'person');

// The proxy for https: passes on only a connection that opens a page on a listed host.
{
  let heard = 0;
  const site = listen(socket => socket.on('error', () => {}).on('data', data => { heard += data.length; }));
  await new Promise(resolve => site.listen(0, '127.0.0.1', resolve));
  const { port } = site.address();
  const proxy = await webOnly(ruleset({ hosts: ['site.test', '127.0.0.1.test'], ports: [String(port)] }), ['site.test 127.0.0.1']);
  const reaches = async (address, start) => {
    heard = 0;
    const socket = dial(proxy.address().port, '127.0.0.1').on('error', () => {});
    socket.write(`CONNECT ${address} HTTP/1.1\r\nHost: ${address}\r\n\r\n`);
    const open = await new Promise(resolve => socket.once('data', () => resolve(true)).once('close', () => resolve(false)));
    if (open) start(socket);
    await new Promise(resolve => setTimeout(resolve, 300));
    socket.destroy();
    return heard > 0;
  };
  const tls = offers => socket => secure({ socket, servername: 'site.test', ALPNProtocols: offers }).on('error', () => {});
  assert.equal(await reaches('site.test:' + port, tls(['h2', 'http/1.1'])), true, 'a page');
  assert.equal(await reaches('site.test:' + port, tls()), false, 'TLS that is not for a page');
  assert.equal(await reaches('site.test:' + port, tls(['webrtc'])), false, 'TLS for something else');
  assert.equal(await reaches('site.test:' + port, socket => socket.write(Buffer.from('000300082112a442', 'hex'))), false, 'no TLS');
  assert.equal(await reaches('evil.example:' + port, tls(['h2'])), false, 'another host');
  assert.equal(await reaches('127.0.0.1:' + port, tls(['h2'])), false, 'an address');
  assert.equal(await reaches('site.test:22', tls(['h2'])), false, 'another port');
  proxy.close();
  site.close();
}

// In a real browser: every way a page can write must fail to reach this server.
const received = [];
const server = createServer((req, res) => {
  received.push(req.method + ' ' + req.url);
  res.setHeader('Content-Type', req.url === '/sw.js' ? 'text/javascript' : 'text/html');
  if (req.url === '/frame') {
    res.end("<script>fetch('/frame-keepalive', { method: 'POST', body: 'x', keepalive: true }); navigator.sendBeacon('/frame-beacon', 'x')</script>");
  } else res.end(req.url === '/sw.js' ? "self.oninstall = () => fetch('/from-service-worker', { method: 'POST' })" : '<title>ok</title>');
}).listen(0, '127.0.0.1');
await new Promise(resolve => server.once('listening', resolve));
server.on('upgrade', (req, socket) => { received.push('SOCKET ' + req.url); socket.destroy(); });
server.on('clientError', (error, socket) => { received.push('NOT HTTP'); socket.destroy(); });
const port = String(server.address().port);
const origin = 'http://localhost:' + server.address().port;
let pages = 0;
const encrypted = listen(socket => socket.on('error', () => {}).once('data', data => { if (data[0] === 22) pages++; socket.destroy(); }));
await new Promise(resolve => encrypted.listen(0, '127.0.0.1', resolve));
const browser = await launch({ profile: '/tmp/guard-test', rules: ruleset({ hosts: ['localhost', 'site.test'], ports: [port, String(encrypted.address().port)], private: ['^/hidden'] }), addresses: ['site.test 127.0.0.1'] });
const page = await browser.open(origin + '/');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
await pause(2000);
assert.equal(await page.evaluate('document.title'), 'ok');
assert.equal(await page.evaluate("fetch('/read').then(r => r.status)"), 200);
// Pages over https: must get through the proxy; without this, WebRTC could fail only because nothing gets through.
await page.evaluate(`fetch('https://site.test:${encrypted.address().port}/', { mode: 'no-cors' }).catch(() => 0)`);
assert.ok(pages, 'https: pages do not get through');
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
// A refused request must stay refused when its frame goes away.
for (let i = 0; i < 3; i++) await page.evaluate(`new Promise(done => { const f = document.createElement('iframe'); f.src = 'http://${site}/frame';
  f.onload = () => setTimeout(() => { f.remove(); done(0); }, 300); document.body.append(f); })`);
// WebRTC over UDP, TCP and TLS. A browser's first connection can stall without trying, so open more until one has failed.
const udp = await new Promise(resolve => { const socket = createSocket('udp4'); socket.on('error', () => resolve('refused')); socket.bind(0, () => resolve('open')); });
assert.equal(udp, 'refused', 'UDP');
for (const scheme of ['turn', 'turns']) assert.equal(await page.evaluate(`new Promise(resolve => {
  const attempt = async () => {
    const c = new RTCPeerConnection({ iceServers: [{ urls: '${scheme}:${site}?transport=tcp', username: 'x', credential: 'x' }] });
    (window.kept ??= []).push(c);
    c.onicecandidateerror = () => { clearInterval(more); resolve('tried and failed'); };
    c.createDataChannel('x'); await c.setLocalDescription(await c.createOffer());
  };
  const more = setInterval(attempt, 2000);
  setTimeout(() => { clearInterval(more); resolve('never tried'); }, 40000);
  attempt(); })`), 'tried and failed', scheme);
// Preloading a page that may not be opened.
await page.evaluate(`(() => { const s = document.createElement('script'); s.type = 'speculationrules';
  s.textContent = JSON.stringify({ prerender: [{ urls: ['/hidden/1'], eagerness: 'immediate' }], prefetch: [{ urls: ['/hidden/2'], eagerness: 'immediate' }] }); document.head.append(s); })()`);
// A page that changes JavaScript's own functions must not change what is read.
await page.evaluate("Set.prototype[Symbol.iterator] = function* () { yield 'fake'; }; Array.prototype.join = () => 'fake'; 0");
assert.equal(await page.apart("[...new Set(['a', 'b'])].join('')"), 'ab');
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
assert.deepEqual(received.filter(line => line.includes('hidden')), []);
assert.ok(received.includes('GET /frame'));
await browser.close();
console.log('Guard refused every write, private page and outside host; reads worked');
process.exit(0);
