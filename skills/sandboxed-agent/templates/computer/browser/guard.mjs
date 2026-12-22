// Starts Chromium over a private pipe and refuses every request that the agent's settings do not allow.
// Page content cannot change these rules, and nor can an agent that only drives the browser.
import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const inHosts = (host, hosts) => hosts.some(name => host === name || host.endsWith('.' + name));
const tidy = path => decodeURIComponent(path).replace(/\/+/g, '/').toLowerCase();

export function ruleset({ hosts, blocked_pages = [], private: patterns = [], context = {} }, site = {}) {
  return {
    hosts, context,
    blocked: blocked_pages.map(page => [page.split('/')[0], tidy(page.slice(page.indexOf('/'))).replace(/\/$/, '')]),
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
  const { protocol, hostname, pathname, search } = address;
  if (protocol === 'data:' || protocol === 'blob:') return null;
  if (!inHosts(hostname, rules.hosts)) return 'host';
  const path = tidy(pathname);
  if (rules.blocked.some(([host, start]) => inHosts(hostname, [host]) && (path === start || path.startsWith(start + '/')))) return 'private';
  if (rules.patterns.some(rule => rule.test(path) || rule.test(decodeURIComponent(search).slice(1)))) return 'private';
  // Site rules may refuse anything with a reason of their own, but can only 'allow' a request on a listed host.
  const verdict = rules.decide?.({ url: address, method, headers, postData, context: rules.context });
  if (verdict && verdict !== 'allow') return verdict;
  return verdict === 'allow' || ['GET', 'HEAD', 'OPTIONS'].includes(method) ? null : 'write';
}

// WebSockets are not requests, so Fetch never sees them. Send them to a proxy that does not exist.
const NO_SOCKETS = 'data:application/x-ns-proxy-autoconfig;base64,' + Buffer.from(
  "function FindProxyForURL(url) { return /^https?:/.test(url) ? 'DIRECT' : 'PROXY 127.0.0.1:9'; }").toString('base64');

export async function launch({ profile, rules, addresses = [], onRefused = () => {} }) {
  const resolver = [...addresses.map(pair => 'MAP ' + pair), 'MAP * ~NOTFOUND', ...rules.hosts.filter(h => !addresses.some(pair => pair.startsWith(h + ' '))).flatMap(h => ['EXCLUDE ' + h, 'EXCLUDE *.' + h])].join(', ');
  const child = spawn('/usr/bin/chromium', [
    '--user-data-dir=' + profile, '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-quic', '--start-maximized', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp', '--host-resolver-rules=' + resolver, '--proxy-pac-url=' + NO_SOCKETS, '--remote-debugging-pipe', 'about:blank',
  ], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const waiting = new Map(), listeners = new Set();
  let id = 0, buffer = '';
  // Fail closed: the browser never outlives the guard.
  process.on('exit', () => child.kill('SIGKILL'));
  child.on('exit', () => { for (const { reject } of waiting.values()) reject(new Error('Chromium exited')); });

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
      await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] }, sessionId);
      await send('Network.enable', {}, sessionId);
      await send('Network.setBypassServiceWorker', { bypass: true }, sessionId);
      await send('Page.enable', {}, sessionId);
    }
    await autoAttach(sessionId).catch(() => {});
    await send('Runtime.runIfWaitingForDebugger', {}, sessionId);
  }

  function paused({ requestId, request }, sessionId) {
    let reason;
    try { reason = refusal(request, rules); } catch { reason = 'unreadable'; }
    if (reason) onRefused(reason, request);
    // The page may have gone by the time we answer; an unanswered request stays blocked.
    if (!reason) send('Fetch.continueRequest', { requestId }, sessionId).catch(() => {});
    // Some pages retry refused telemetry at once and forever, so answer slowly.
    else setTimeout(() => send('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' }, sessionId).catch(() => {}), 1000);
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
        paused(message.params, message.sessionId);
      } else if (message.method === 'Page.javascriptDialogOpening') {
        const accept = message.params.type === 'beforeunload';
        send('Page.handleJavaScriptDialog', { accept }, message.sessionId).catch(() => {});
      }
      for (const listen of listeners) listen(message);
    }
  });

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
    const evaluate = async expression => {
      const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, session);
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
      return result.value;
    };
    const { errorText } = await send('Page.navigate', { url }, session);
    return { errorText, evaluate, send: (method, params) => send(method, params, session), close: () => send('Target.closeTarget', { targetId }) };
  }
  return { open, send, close: () => send('Browser.close').catch(() => {}) };
}
