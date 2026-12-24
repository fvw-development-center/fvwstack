# Checking results

An agent can misread a page, fill in what it expected, or stop early and say it is done. So a program decides what counts, using what the browser recorded rather than what the agent says.

With `run.tasks` and a browser, each entry of `items` needs a `url` that was on screen and a `quote` that was on screen at that address or on a page that links to it; only letters and digits are compared. The rest goes to `dropped` with the reason. That does not prove that nothing is missing or that other fields are right. Without a browser, results are not checked at all.

Write your own runner when the task needs more: `new --runner collect.py`, or `[run] command = ["python3", "-B", "collect.py"]`. `computer run` passes it any arguments:

```python
import json, os, sys
from pathlib import Path

sys.path.insert(0, os.environ['COMPUTER'])
from runtime import Agent, Computer
from seen import Seen

root, folder, incomplete = Path(__file__).resolve().parent, Path(os.environ['RUN_FOLDER']), False
tasks = [{'id': 'news', 'start': 'https://news.example/'}]  # Work out here what changes from run to run.
with Computer(Agent(root)) as computer:
    for task in tasks:
        result, pages = (None, []) if computer.out_of_time() else computer.do(task)
        result = result if isinstance(result, dict) else {}  # None if the agent left no readable result.
        seen = Seen(pages)
        rows = [row for row in result.get('rows') or [] if isinstance(row, dict)
                and isinstance(row.get('url'), str) and isinstance(row.get('title'), str) and seen.text(row['title'], row['url'])]
        missed = sorted({link for page in pages for link in page['links']} - {row['url'] for row in rows})
        complete = result.get('complete') is True and not missed
        incomplete |= not complete
        (folder / 'results' / f"{task['id']}.json").write_text(json.dumps({'complete': complete, 'rows': rows, 'missed': missed}))
sys.exit(incomplete)  # `computer status` shows it.
```

- `do` returns the agent's result and `pages`, one entry for each time it read the page: `url`, `links` (addresses) and `plain` (all text on the page, in reading order). A link is not tied to its text there; use the order of the text, or open each page.
- `Seen(pages)` has `links`, and `text(words, url)` for words at an address. Leave out `url` to look everywhere.
- For an agent that reads files, use `from_files(path, ...)` from `seen` the same way: check that every quote is in a file and that every row of the input was answered exactly once.
- `results` may hold files from an earlier run on the same day. Replace them all in a full run, or reuse them on purpose.
- The runner runs on this machine with your rights, unlike the agent. Keep it to preparing tasks, collecting what they need and checking results. If the result calls for judgment, a runner that writes the conclusions itself, or calls `do` only for a side task, has replaced the agent: see [judgment.md](judgment.md).

Checks worth writing:

- **Missed items:** compare every matching link that was on screen with what the agent reported.
- **Dates and periods:** compute the period in the runner and pass it in the task, so that the agent and the check use the same one.
- **Reached the end:** require proof, such as an entry older than the period, before calling a task complete.
- **Facts a program can work out:** take dates, prices or numbers from the address or page text instead of asking the agent. This is about facts: what they mean stays with the agent.
- **An incomplete result stays visible:** keep what was verified, say what is missing, and start the next run from the last complete one.

The agent writes the result file. Treat every field as untrusted: check types, and never use one as a file name, command or address to fetch.
