// check.mjs URL...: opens each page with the saved sessions and reports what the guard refused there.
import { launch, loadRules } from './guard.mjs';

const refused = {};
const browser = await launch({ profile: '/profile/chromium', rules: await loadRules(), onRefused: (reason, { url, method }) => {
  const { hostname, pathname } = new URL(url);
  const key = [reason, method, hostname + (reason === 'host' ? '' : pathname.slice(0, 90))].join(' ');
  refused[key] = (refused[key] ?? 0) + 1;
} });
for (const url of process.argv.slice(2)) {
  const page = await browser.open(url);
  await new Promise(resolve => setTimeout(resolve, 10000));
  const seen = page.errorText ?? await page.evaluate(
    '({ at: location.href, title: document.title, links: document.links.length, characters: document.body.innerText.length, starts: document.body.innerText.replace(/\\s+/g, " ").slice(0, 300) })');
  console.log(JSON.stringify({ url, seen }));
  await page.close();
}
console.log(JSON.stringify({ refused }, null, 1));
await browser.close();
process.exit(0);
