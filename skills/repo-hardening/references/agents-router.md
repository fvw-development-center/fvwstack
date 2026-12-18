# AGENTS.md as a router

AGENTS.md is the first file an agent reads. Its job is to route, not to explain: say what the repository is, the few rules that apply to every change, and where to read for each kind of task. Details live in the documents it points to. Aim for one screen; when a section grows, move it out and link to it. For a small repository, a short router that names the commands and links the existing docs is enough; add rows only for tasks that exist.

## Make every harness load it

Harnesses discover instructions differently. Check each harness the team uses, rather than assuming:

- Many read `AGENTS.md` directly.
- Claude Code reads `CLAUDE.md`; make it a one-line import of the router (`@AGENTS.md`) so there is one source.
- Others use their own file or setting. Point it at AGENTS.md, or make the file a link to it where the harness follows links.

Verify by starting each harness in the repository and asking it to name a rule from AGENTS.md without reading files. Do the same for repository skills: confirm each harness lists the skills linked into its discovery folder.

## Shape

```markdown
# Repository guide

<One paragraph: what this repository holds, who uses it, and where the human landing page is.>

Read this file first, then only what your task needs from the table below.

## Rules for every change

- <The principle that decides ambiguous cases, e.g. "Judgment stays with people and models; mechanics go into tooling.">
- Guards: keep them in mind on all work; never weaken or bypass one; when you fix slop, add a guard. See [deterministic-guards](.agent/skills/deterministic-guards/SKILL.md).
- <Sensitive data: what must never be committed or printed.>
- <Authorization: commits, pushes, PRs and merges each need their own; what stays local.>
- <Compatibility: what must never be renamed, removed or overwritten, and who consumes it.>

## What to read for your task

| Task | Read first |
|---|---|
| <Changing the core code> | <the design doc or skill naming each rule's owner> |
| <Writing tests or a guard rule> | <the test conventions, and the guard skill> |
| <Changing authority, permissions or recovery> | [decision-ownership-review](.agent/skills/decision-ownership-review/SKILL.md), if installed, and what to put in the PR |
| <Making a decision a reviewer could make differently> | <the decision-record folder> |
| <Installing, releasing or operating> | <the docs for people> |

## Where things live

| Home | Holds |
|---|---|
| <folder> | <what belongs there, and what does not> |

## Before you finish

<The guard command and what it runs, e.g. "`python3 guards/run.py` runs the guards, their checks and the tests; `--guards` runs only the guards while iterating." Then the CI status: what CI runs, or that it is not set up yet.>
```

## Rules for the router itself

- Every row points to a document; no row explains the topic inline.
- Each fact has one home. When two documents state the same rule, keep it in one and link from the other. Record in the PR which documents you checked.
- Plans, audits and analyses go in issues and PRs, never in the router or the guides it links.
- The kit's `relative-links-resolve` rule keeps its links and anchors true.
- Test it: give a fresh agent three representative tasks and check that it opens the right documents first.
