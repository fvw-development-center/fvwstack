# Settings

Everything is in `agent.toml`, which goes into Git, so it holds no secrets. An unknown or misspelled setting is an error.

| Setting | Meaning |
|---|---|
| `name` | Unique on the machine. Names the containers, network, state folder, model client and timer. |
| `model.id` | `provider/model`. The agent's token works for this model only. |
| `agent.instructions` | The instructions file. Default `INSTRUCTIONS.md`. |
| `agent.minutes` | Longest time for one task. Default 12. |
| `agent.reads` | Files or folders of the repository the agent may read, under `/inputs/`. |
| `agent.desktop` | A virtual screen with keyboard and mouse, for programs without a command line. |
| `browser.hosts` | Every site a page may load anything from, subdomains included. Without `[browser]` there is no browser. |
| `browser.pages` | The sites that may open as a page. |
| `browser.blocked_pages` | Private areas as `host/path`. The path and everything below it is refused. |
| `browser.private` | Patterns (JavaScript regular expressions, any case) refused in the path or query of every host, for private data that pages load in place. |
| `browser.rules`, `browser.rules_test` | The [site rules](site-rules.md) and their tests. |
| `browser.timezone` | Time zone of the browser. Default UTC. |
| `browser.login` | Sign-in pages for the login window, by name. |
| `run.tasks` | The task list, a JSON file. |
| `run.command` | Your own runner instead of `run.tasks`, which is then unused; see [checking results](checking.md). |
| `run.minutes` | No new task starts after this. Your own runner must ask `computer.out_of_time()`. Default 50. |
| `run.keep` | How many earlier run days to keep. Default 7. |
| `publish.repository`, `publish.branch` | Where the results go. The branch defaults to `main`. |
| `publish.paths` | Patterns (Python, matching the whole path) of the files a push may change. Anything else stops it. |
| `publish.command` or `publish.prompt` | A program, or a task for a model. Runs in a fresh clone with `/results` read-only. `RESULTS_DATE` is the UTC day of the run that made the results; `REHEARSAL` is `1` in a rehearsal. |
| `publish.skill` | With `prompt`: a skill file in the repository that the model must follow. |
| `publish.check` | A command that must succeed before anything it left uncommitted is pushed. |
| `publish.desktop` | A virtual screen for the publishing step. |
| `publish.minutes` | Longest time for the publishing command or prompt. Default 15. |
| `publish.env` | Settings passed to the publishing step. Not for secrets. |
| `schedule.calendar` | A systemd calendar expression with its time zone, such as `Mon..Fri *-*-* 08:00:00 Europe/Madrid`. |
| `schedule.minutes` | When systemd stops the whole run. The default leaves room for the limits above. |

Secrets, the browser profile and past runs are outside the repository, in `~/.local/state/sandboxed-agents/NAME`: `model.env` (written by `setup model`), `publish.env` (written by the owner), `profile`, and `runs/DATE` with `results`, and in `work` each task's folder and its log, `ID.log`. `runs/latest` is the newest.
