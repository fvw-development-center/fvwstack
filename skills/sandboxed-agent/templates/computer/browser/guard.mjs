// Starts Chromium over a private pipe and refuses every request that the agent's settings do not allow.
// Page content cannot change these rules, and nor can an agent that only drives the browser.
import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { connect, createServer } from 'node:net';
import { pathToFileURL } from 'node:url';

const inHosts = (host, hosts) => hosts.some(name => host === name || host.endsWith('.' + name));
// One spelling for all the ways to write a path: decoded, lowercase, without empty, '.' and '..' steps.
const tidy = path => '/' + decodeURIComponent(path).toLowerCase().split(/[\\/]+/).reduce((steps, step) =>
  step === '..' ? steps.slice(0, -1) : step === '.' || !step ? steps : [...steps, step], []).join('/');

export function ruleset({ hosts, blocked_pages = [], private: patterns = [], context = {}, ports = [] }, site = {}) {
  return {
    hosts, context, ports,
    blocked: blocked_pages.map(page => [page.split('/')[0], tidy(page.slice(page.indexOf('/')))]),
    patterns: patterns.map(pattern => new RegExp(pattern, 'i')),
    decide: site.decide, link: site.link, mark: site.mark,
  };
}

// /config holds the [browser] settings and, if the agent has one, its site rules module.
export async function loadRules(folder = '/config') {
  const site = existsSync(folder + '/sites.mjs') ? await import(pathToFileURL(folder + '/sites.mjs')) : {};
  return ruleset(JSON.parse(readFileSync(folder + '/settings.json', 'utf8')), site);
}

// Returns the reason to refuse a request, or null to let it through.
export function refusal({ url, method, headers = {}, postData = '' }, rules) {
  const address = new URL(url);
  const { protocol, hostname, port, pathname, search } = address;
  if (protocol === 'data:' || protocol === 'blob:') return null;
  // A listed name can point at this machine or its network; other ports are where private services listen.
  if (!inHosts(hostname, rules.hosts) || (port && !rules.ports.includes(port))) return 'host';
  const path = tidy(pathname);
  if (rules.blocked.some(([host, start]) => inHosts(hostname, [host]) && path.startsWith(start) && !/[a-z0-9_-]/.test(path[start.length] ?? ''))) return 'private';
  if (rules.patterns.some(rule => rule.test(path) || rule.test(decodeURIComponent(search).slice(1)))) return 'private';
  // Site rules may refuse anything with a reason of their own, but can only 'allow' a request on a listed host.
  const verdict = rules.decide?.({ url: address, path, method, headers, postData, context: rules.context });
  if (verdict && verdict !== 'allow') return verdict;
  return verdict === 'allow' || ['GET', 'HEAD', 'OPTIONS'].includes(method) ? null : 'write';
}

// WebSockets and WebRTC's TCP connections are not requests, so Fetch never sees them. Chromium asks for a proxy for each:
// a WebSocket is ws: or wss:, but WebRTC looks like https:. So https: goes through webOnly, which tells them apart, and
// anything else but http: goes to a proxy that does not exist. WebRTC and WebTransport over UDP are refused by seccomp.json.
const proxies = (ports, port) => 'data:application/x-ns-proxy-autoconfig;base64,' + Buffer.from(
  `function FindProxyForURL(url) { var web = /^(https?):\\/\\/[^\\/:]+(:(${['80', '443', ...ports].join('|')}))?\\//.exec(url);
    return !web ? 'PROXY 127.0.0.1:9' : web[1] === 'http' ? 'DIRECT' : 'PROXY guard.invalid:${port}'; }`).toString('base64');

// Whether these bytes open a TLS connection that offers to speak HTTP; undefined while more bytes are needed.
// Chromium always offers it for a page. WebRTC sends no TLS, or TLS without the offer, and a page cannot change that.
export function opensWeb(bytes) {
  if (!bytes.length) return;
  if (bytes[0] !== 22) return false;
  if (bytes.length < 5 || bytes.length < 5 + bytes.readUInt16BE(3)) return;
  try {
    const hello = bytes.subarray(5, 5 + bytes.readUInt16BE(3));
    if (hello[0] !== 1) return false;
    let at = 38; // type, length, version and random
    at += 1 + hello.readUInt8(at);
    at += 2 + hello.readUInt16BE(at);
    at += 1 + hello.readUInt8(at) + 2;
    for (; at < hello.length; at += 4 + hello.readUInt16BE(at + 2)) {
      if (hello.readUInt16BE(at) !== 16) continue;
      const offers = hello.subarray(at + 6, at + 4 + hello.readUInt16BE(at + 2));
      for (let i = 0; i < offers.length; i += 1 + offers[i])
        if (['h2', 'http/1.1'].includes(offers.toString('latin1', i + 1, i + 1 + offers[i]))) return true;
    }
  } catch { /* cut short: not a page */ }
  return false;
}

// The proxy for https:. It never decrypts: it reads the first message and connects only if that opens a page on a listed host.
export async function webOnly(rules, addresses = []) {
  const known = new Map(addresses.map(pair => pair.split(' ')));
  const server = createServer(client => {
    let bytes = Buffer.alloc(0), target;
    const drop = () => client.destroy();
    client.on('error', drop).setTimeout(30000, drop);
    client.on('data', function read(chunk) {
      bytes = Buffer.concat([bytes, chunk]);
      if (bytes.length > 65536) return drop();
      if (!target) {
        const end = bytes.indexOf('\r\n\r\n');
        if (end < 0) return;
        const [, host, port] = /^CONNECT ([^\s:]+):(\d+) HTTP\/1\.1\r\n/.exec(bytes.toString('latin1', 0, end + 2)) ?? [];
        if (!host || !inHosts(host.toLowerCase(), rules.hosts) || !['443', ...rules.ports].includes(port)) return drop();
        target = { host: known.get(host.toLowerCase()) ?? host, port: Number(port) };
        bytes = bytes.subarray(end + 4);
        client.write('HTTP/1.1 200 OK\r\n\r\n');
      }
      const web = opensWeb(bytes);
      if (web === undefined) return;
      if (!web) return drop();
      client.off('data', read).pause().setTimeout(0);
      const site = connect(target, () => { site.write(bytes); client.pipe(site).pipe(client); });
      site.on('error', drop).on('close', drop);
      client.on('close', () => site.destroy());
    });
  });
  await new Promise((resolve, reject) => server.on('error', reject).listen(0, '127.0.0.1', resolve));
  return server;
}

export async function launch({ profile, rules, addresses = [], onRefused = () => {} }) {
  // A name for the proxy, since this also refuses plain addresses. No host is listed under .invalid, so no page can use it.
  const resolver = ['MAP guard.invalid 127.0.0.1', ...addresses.map(pair => 'MAP ' + pair), 'MAP * ~NOTFOUND', ...rules.hosts.filter(h => !addresses.some(pair => pair.startsWith(h + ' '))).flatMap(h => ['EXCLUDE ' + h, 'EXCLUDE *.' + h])].join(', ');
  const filter = await webOnly(rules, addresses);
  const child = spawn('/usr/bin/chromium', [
    '--user-data-dir=' + profile, '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-quic', '--start-maximized', 
    // Reports that Chromium itself would POST to a site, which Fetch never sees either.
    '--disable-features=Reporting,NetworkErrorLogging,DocumentReporting',
    '--host-resolver-rules=' + resolver, '--proxy-pac-url=' + proxies(rules.ports, filter.address().port), '--remote-debugging-pipe', 'about:blank',
  ], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const waiting = new Map(), listeners = new Set();
  let id = 0, buffer = '';
  // Fail closed: the browser never outlives the guard.
  process.on('exit', () => child.kill('SIGKILL'));
  child.on('exit', () => { filter.close(); for (const { reject } of waiting.values()) reject(new Error('Chromium exited')); });

  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    waiting.set(++id, { resolve, reject });
    child.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0');
  });
  const autoAttach = session => send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true }, session);

  async function arm({ sessionId, targetInfo }) {
    // One tab only: a popup would be a page that nobody is watching.
    if (['service_worker', 'shared_worker'].includes(targetInfo.type) || (targetInfo.type === 'page' && targetInfo.openerId)) {
      await send('Target.closeTarget', { targetId: targetInfo.targetId });
      return;
    }
    if (['page', 'iframe'].includes(targetInfo.type)) {
      await send('Network.enable', {}, sessionId);
      await send('Network.setBypassServiceWorker', { bypass: true }, sessionId);
      await send('Page.enable', {}, sessionId);
    }
    await autoAttach(sessionId).catch(() => {});
    await send('Runtime.runIfWaitingForDebugger', {}, sessionId);
  }

  function paused({ requestId, request }) {
    let reason;
    try { reason = refusal(request, rules); } catch { reason = 'unreadable'; }
    if (reason) onRefused(reason, request);
    // The page may have gone by the time we answer; an unanswered request stays blocked.
    if (!reason) send('Fetch.continueRequest', { requestId }).catch(() => {});
    // Some pages retry refused telemetry at once and forever, so answer slowly.
    else setTimeout(() => send('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' }).catch(() => {}), 1000);
  }

  child.stdio[4].setEncoding('utf8').on('data', chunk => {
    buffer += chunk;
    for (let end; (end = buffer.indexOf('\0')) >= 0; buffer = buffer.slice(end + 1)) {
      const message = JSON.parse(buffer.slice(0, end));
      if (message.id) {
        const call = waiting.get(message.id);
        waiting.delete(message.id);
        message.error ? call.reject(new Error(message.error.message)) : call.resolve(message.result);
      } else if (message.method === 'Target.attachedToTarget') {
        arm(message.params).catch(() => {}); // Never resumed, so an unguarded target cannot load.
      } else if (message.method === 'Fetch.requestPaused') {
        paused(message.params);
      } else if (message.method === 'Page.javascriptDialogOpening') {
        const accept = message.params.type === 'beforeunload';
        send('Page.handleJavaScriptDialog', { accept }, message.sessionId).catch(() => {});
      }
      for (const listen of listeners) listen(message);
    }
  });

  // For the whole browser, not for each frame: a frame that goes away would release its refused requests.
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  await autoAttach();
  async function open(url) {
    let targetId, session;
    const attached = new Promise(resolve => {
      const listen = ({ method, params }) => {
        if (method === 'Target.attachedToTarget' && params.targetInfo.type === 'page' && params.targetInfo.targetId === targetId) {
          listeners.delete(listen);
          resolve(params.sessionId);
        }
      };
      listeners.add(listen);
    });
    // The attach event can precede the createTarget reply, so look the session up by a blank page first.
    const early = new Map();
    const note = ({ method, params }) => { if (method === 'Target.attachedToTarget') early.set(params.targetInfo.targetId, params.sessionId); };
    listeners.add(note);
    ({ targetId } = await send('Target.createTarget', { url: 'about:blank' }));
    session = early.get(targetId) ?? await attached;
    listeners.delete(note);
    const evaluate = async (expression, contextId) => {
      const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, contextId, awaitPromise: true, returnByValue: true }, session);
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
      return result.value;
    };
    // The same page, but with JavaScript of its own, so that the page's scripts cannot change what is read.
    const apart = async expression => {
      const { frameTree } = await send('Page.getFrameTree', {}, session);
      const world = await send('Page.createIsolatedWorld', { frameId: frameTree.frame.id, worldName: 'computer' }, session);
      return evaluate(expression, world.executionContextId);
    };
    const { errorText } = await send('Page.navigate', { url }, session);
    return { errorText, evaluate, apart, send: (method, params) => send(method, params, session), close: () => send('Target.closeTarget', { targetId }) };
  }
  return { open, send, close: () => send('Browser.close').catch(() => {}) };
}
