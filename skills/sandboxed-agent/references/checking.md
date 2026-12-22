# Checking results

An agent can misread a page, fill in what it expected, or stop early and say it is done. So a program decides what counts, using what the browser recorded rather than what the agent says.

By default each entry of `items` needs a `url` that was on screen and a `quote` whose letters and digits were on screen. The rest goes to `dropped` with the reason. That proves that the words were there. It does not prove that nothing is missing, that the quote belongs to that address, or that other fields are right.

Write your own runner when the task needs more. Set `[run] command = ["python3", "-B", "collect.py"]`; `computer run` passes it any arguments:

```python
import json, os, sys
from pathlib import Path

sys.path.insert(0, os.environ['COMPUTER'])
from runtime import Agent, Computer
from seen import Seen

root, folder = Path(__file__).resolve().parent, Path(os.environ['RUN_FOLDER'])
with Computer(Agent(root)) as computer:
    for task in json.loads((root / 'tasks.json').read_text()):
        result, pages = computer.do(task)         # result is None if the agent left none
        seen = Seen(pages)                        # .links, and .text(words) for what was on screen
        kept = [row for row in (result or {}).get('rows', []) if row['url'] in seen.links and seen.text(row['title'])]
        missed = sorted(seen.links - {row['url'] for row in kept})
        (folder / 'results' / f"{task['id']}.json").write_text(json.dumps({'rows': kept, 'missed': missed}))
```

Checks worth writing:

- **Missed items:** compare every matching link that was on screen with what the agent reported.
- **Reached the end:** require proof, such as an entry older than the period, before calling a task complete.
- **Facts a program can work out:** take dates, prices or numbers from the address or page text instead of asking the agent.
- **An incomplete result stays visible:** keep what was verified, say what is missing, and start the next run from the last complete one.

The agent writes the result file. Treat every field as untrusted: check types, and never use one as a file name, command or address to fetch.
