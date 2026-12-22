# Lessons

Read the entry that matches the problem before changing anything.

## Sessions

- Chromium saves cookies only when it closes properly. The kit closes its windows before stopping it; killing the container loses the sign-in.
- One profile, one browser. Close the login window before a run; the kit refuses to start a second one.
- Passkeys do not work in the login window. The owner needs a password and a code.
- The login window has no guard, because signing in needs requests that reading does not. A page that works there and fails in a run is usually missing a host or a rule.
- Some sites show people who viewed their profile. If that matters, refuse profiles outside the task with a site rule instead of only asking the agent.

## CAPTCHAs and refusals

- A CAPTCHA that returns after the owner signed in again means that the site does not want this reader, or that the guard refuses a check the site relies on. Do not work around it. Look for an official API or feed, or drop the site and tell the owner.
- Some pages repeat a refused request endlessly. The guard answers refusals slowly for that reason; do not make it faster.
- A page that stays empty: run `computer check URL` and look at the refused lines first. If nothing loads at all, not even from an allowed host, check that this machine can resolve the name.

## Reading pages

- Long lists drop entries that leave the screen. Read after every scroll.
- Some sites scroll an inner panel. The kit scrolls whatever is under the middle of the page.
- "Nothing more loaded" is not "the end". Ask for a few more scrolls, and otherwise for `complete: false`.
- "Older" links can lead back to the same page. Stop when a page brings nothing new, and find another way to prove that the end was reached, such as an archive or category page.
- One item can have several addresses. Turn them into one form before comparing or removing duplicates.

## Time

- Limits are nested: task, run, publishing, systemd. The outer one must have room for the inner ones, or it cuts off work without a report. Leave `schedule.minutes` out unless you have a reason.
- A model's command tool has its own time limit, often a few minutes. In `publish.prompt` or its skill, name the limit to use for slow commands.
- When time runs out, start next time with whatever has waited longest, so that the same tasks do not always lose.

## Running twice

- A run can stop after sending and before recording it. `telegram.once` then refuses to send again until the owner has looked at the chat. Do not remove its `.pending` file on your own.
- A failed push keeps the finished files; the next run carries them over.

## Reports and issues

- An agent that files issues opens duplicates, because it words the same problem differently each time. Give every problem a key made from the stage and the kind of failure, without dates or messages; list the open issues first, reuse the key, and add only new evidence.
- Keep page text, private data and keys out of issues.
- Asked for a summary, a model fills gaps: gender, motives, importance. Tell it to use only what the text says, and to leave out what it does not know.
