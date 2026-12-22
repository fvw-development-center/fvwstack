# Site rules

The lists in `agent.toml` cover most sites. The guard lets a page read anything from `hosts` (GET, HEAD and OPTIONS) and refuses every other kind of request. Write a rules module, for example `sites.mjs`, when that is not enough:

```js
// Optional: which link paths to show the agent and record. Without it, all links.
export const link = /\/articles\/\d+/;

// Optional: the address of a block that has no link of its own. Runs inside the page, so it cannot use anything outside itself.
export function mark(el) {
  const id = el.getAttribute('data-article-id');
  return id && 'https://news.example/articles/' + id;
}

// Optional: return a reason to refuse, 'allow' to let a POST through, or null for the usual rules.
// It cannot allow a host outside `hosts` or a blocked page.
// `path` is url.pathname decoded, in lowercase and without '..': refuse by `path`, allow by the exact url.pathname.
export function decide({ url, path, method, headers, postData, context }) {
  if (path.startsWith('/members/') && !context.members?.includes(path.split('/')[2])) return 'member';
  if (method === 'POST' && url.hostname === 'news.example' && url.pathname === '/api/search') return 'allow';
  return null;
}
```

`context` is what your own runner passes to `Computer(agent, context=...)`; it is empty otherwise.

## Allowing a POST

Allow one only if you can say from its address, and if needed its body, that it reads:

- Match the exact host and the whole path. A prefix such as `/api/` lets writes through.
- If one address both reads and writes, as with GraphQL, look at the operation name in every place the site puts it, and refuse when a name is missing or the places disagree.
- Signals a site collects to detect abuse carry no action by the user. Letting them through is honest; hiding them would disguise the browser. Ads, analytics and logging can stay refused.

## What the guard cannot do

- It judges requests, not their meaning: a site that changes something on a plain GET is not caught. Block such addresses.
- A listed site can still learn what the agent reads there, and can put anything into its own pages.
- Whoever controls the DNS of a listed site can point it at this machine or its network. Only ports 80 and 443 are open, so do not list a site you do not trust if private services without a password listen there.
- The login window has no guard. Only the owner should use it.

## Tests

Every rule needs tests, in the file named by `browser.rules_test`. `computer test` runs them with the real settings:

```js
import assert from 'node:assert/strict';
import { loadRules, refusal } from '/opt/computer/browser/guard.mjs';

const rules = { ...await loadRules(), context: { members: ['ada'] } };
const post = url => refusal({ url, method: 'POST' }, rules);
assert.equal(post('https://news.example/api/search'), null);
assert.equal(post('https://news.example/api/comment'), 'write');
```

For everything you allow, test the nearest thing that must stay refused: the write next to the read, the private page next to the public one.
