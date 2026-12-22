// Lets the agent use the signed-in browser through a few plain commands on a Unix socket.
// It has no command for cookies, storage, scripts, headers or guard settings.
import { appendFileSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { launch, loadRules } from './guard.mjs';

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const within = (promise, ms) => Promise.race([promise, pause(ms).then(() => { throw new Error('the page did not answer'); })]);

const rules = await loadRules();

// Runs in the page. Controls get a number, ‹12›, that click and type accept.
// `keep` picks the link paths worth showing (all of them without it); `mark` names the address of an element that has no link.
function render(keep, mark) {
  const nodes = window.__computerNodes = [], out = [], links = new Set();
  const walk = el => {
    if (el.nodeType === Node.TEXT_NODE) { out.push(el.data.replace(/\s+/g, ' ')); return; }
    if (el.nodeType !== Node.ELEMENT_NODE || /^(script|style|noscript|svg|template|head)$/i.test(el.tagName)) return;
    if (el.tagName === 'BR') { out.push('\n'); return; }
    const style = getComputedStyle(el);
    if (style.display === 'none') return;
    const block = !/^(inline|contents)/.test(style.display);
    if (block) out.push('\n');
    const marked = mark?.(el);
    if (marked) {
      links.add(marked);
      out.push('\n[link ' + marked + ']\n');
    }
    if (el.tagName === 'IMG') { if (el.alt.trim()) out.push(el.alt.length > 2 ? ' {image: ' + el.alt.slice(0, 1500) + '} ' : el.alt); return; }
    const start = out.length;
    for (const child of el.shadowRoot?.childNodes ?? el.childNodes) walk(child);
    if (el.matches('a[href], button, input, textarea, [role=button], [role=link], [role=tab], [role=textbox], [contenteditable=true]')) {
      const empty = !out.slice(start).join('').trim();
      const label = empty ? (el.getAttribute('aria-label') || el.placeholder || '').slice(0, 80) : '';
      const web = el.tagName === 'A' && /^https?:$/.test(el.protocol) && (!keep || keep.test(el.pathname));
      const address = web && (keep ? el.origin + el.pathname : el.href.split('#')[0]);
      const path = !web ? '' : ' ' + (el.origin === location.origin ? address.slice(el.origin.length) || '/' : address);
      if (web) links.add(address);
      if (label || path || !empty) out.push(label + '‹' + (nodes.push(el) - 1) + path + '› ');
    }
    if (block) out.push('\n');
  };
  walk(document.body);
  const alts = [...document.images].map(image => image.alt).join('\n');
  return {
    url: location.href, title: document.title, links: [...links],
    text: out.join('').replace(/[ \t]*\n\s*/g, '\n').trim(),
    plain: document.body.innerText + '\n' + alts,
  };
}

const refused = new Set();
// Runs in the page. Some sites scroll an inner panel, not the document.
function scroller() {
  let el = document.elementFromPoint(600, 450);
  while (el && !(el.scrollHeight > el.clientHeight + 100 && /auto|scroll/.test(getComputedStyle(el).overflowY))) el = el.parentElement;
  el ??= document.scrollingElement;
  return { top: Math.round(el.scrollTop), end: el.scrollHeight - el.clientHeight };
}

const browser = await launch({ profile: '/profile/chromium', rules, onRefused: (reason, { url, method }) => {
  const { hostname, pathname } = new URL(url);
  const line = [reason, method, hostname + pathname.slice(0, 100)].join(' ') + '\n';
  if (!refused.has(line)) appendFileSync('/record/refused.txt', line);
  refused.add(line);
} });
const page = await browser.open('about:blank');
const settle = async (ms = 2500) => {
  for (let i = 0; i < 30; i++) {
    if (await within(page.apart('document.readyState'), 5000).catch(() => '') === 'complete') break;
    await pause(500);
  }
  await pause(ms);
};
const where = () => within(page.apart('location.href'), 5000);
const target = async (number, ready = '') => {
  if (!/^\d+$/.test(number ?? '')) throw new Error('expected a control number from the last read');
  const spot = await within(page.apart(`(() => {
    const el = window.__computerNodes?.[${number}];
    if (!el?.isConnected) return null;
    el.scrollIntoView({ block: 'center', behavior: 'instant' });
    el.removeAttribute('target');
    const box = el.getBoundingClientRect();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  })()`), 5000);
  if (!spot) throw new Error('that control is gone; read the page again');
  for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased'])
    await page.send('Input.dispatchMouseEvent', { type, ...spot, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
};
const KEYS = { Enter: 13, Escape: 27, Tab: 9, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40 };

const commands = {
  async open(url) {
    const link = new URL(url);
    if (link.protocol !== 'https:') throw new Error('only https addresses'); // Not file:, javascript: or chrome:
    const { errorText } = await page.send('Page.navigate', { url: link.href });
    if (errorText) throw new Error(errorText + ' (this browser opens only the sites in the agent\'s settings)');
    await settle(5000);
    return where();
  },
  async read() {
    const { plain, links, text, ...rest } = await within(page.apart(`(${render})(${rules.link ?? null}, ${rules.mark ?? null})`), 15000);
    appendFileSync('/record/pages.jsonl', JSON.stringify({ url: rest.url, links, plain: plain.slice(0, 2_000_000) }) + '\n');
    const cut = text.length > 40000 ? text.slice(0, 40000) + '\n(cut: scroll and read again)' : text;
    return `${rest.title}\n${rest.url}\n---\n${cut}`;
  },
  async click(number) { await target(number); await settle(); return where(); },
  async type(number, ...words) {
    await target(number);
    await page.send('Input.insertText', { text: words.join(' ') });
    return 'typed';
  },
  async press(key) {
    if (!KEYS[key]) throw new Error('keys: ' + Object.keys(KEYS).join(' '));
    const event = { key, code: key, windowsVirtualKeyCode: KEYS[key], ...(key === 'Enter' && { text: '\r' }) };
    await page.send('Input.dispatchKeyEvent', { type: 'keyDown', ...event });
    await page.send('Input.dispatchKeyEvent', { type: 'keyUp', ...event });
    await settle();
    return where();
  },
  async scroll(screens = '1') {
    const count = Math.max(-5, Math.min(5, Number(screens) || 1));
    for (let i = 0; i < Math.abs(count); i++) {
      await page.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 600, y: 450, deltaX: 0, deltaY: 750 * Math.sign(count) });
      await pause(1200);
    }
    // At the end of the page, give more content time to load.
    const position = () => within(page.apart('(' + scroller + ')()'), 5000);
    const { end } = await position();
    for (let i = 0, now; i < 16 && (now = await position()).end === end && now.top > end - 400; i++) await pause(500);
    await settle(1500);
    const { top, end: last } = await position();
    return `scrolled ${top} of ${last}`;
  },
  async back() { await page.apart('history.back()'); await settle(); return where(); },
  async shot() { return (await within(page.send('Page.captureScreenshot', { format: 'png' }), 15000)).data; },
};

let queue = Promise.resolve();
rmSync('/run/browser/browser.sock', { force: true });
createServer(async (req, res) => {
  let body = '';
  for await (const chunk of req) body += chunk;
  queue = queue.then(async () => {
    try {
      const [name, ...args] = JSON.parse(body);
      appendFileSync('/record/commands.txt', new Date().toISOString() + ' ' + [name, ...args].join(' ').slice(0, 200) + '\n');
      if (!Object.hasOwn(commands, name)) throw new Error('commands: ' + Object.keys(commands).join(' '));
      const answer = await commands[name](...args);
      if (name === 'scroll') appendFileSync('/record/commands.txt', '  ' + answer + '\n');
      res.end(answer);
    } catch (error) {
      res.statusCode = 400;
      res.end(error.message);
    }
  });
}).listen('/run/browser/browser.sock', () => console.log('ready'));
process.on('SIGTERM', async () => { await Promise.race([browser.close(), pause(5000)]); process.exit(0); });
