# AGENTS.md as a router

AGENTS.md is the first file an agent reads. Its job is to route, not to explain: say what the repository is, the few rules that apply to every change, and where to read for each kind of task. Details live in the documents it points to. Aim for one screen; when a section grows, move it out and link to it.

Keep CLAUDE.md (and any other harness file) as a one-line include of AGENTS.md, for example `@AGENTS.md`, so there is one source.

## Shape

```markdown
# Repository guide

<One paragraph: what this repository holds, who uses it, and where the human landing page is.>

Read this file first, then only what your task needs from the table below.

## Rules for every change

- <Principle that decides ambiguous cases, e.g. "Judgment stays with people and models; mechanics go into tooling.">
- <Guards: keep them in mind on all work; never weaken or bypass one; when you fix slop, add a guard (link the guard skill).>
- <Sensitive data: what must never be committed or printed.>
- <Authorization: commits, pushes and PRs each need their own; what stays local.>
- <Compatibility: what must never be renamed, removed or overwritten.>

## What to read for your task

| Task | Read first |
|---|---|
| <Changing the core code> | <architecture doc or skill: where each rule's owner lives> |
| <Writing tests or a guard rule> | <tests README and the guard skill> |
| <Changing authority, permissions or recovery> | <the review checklist or skill, and what to include in the PR> |
| <Making a decision a reviewer could make differently> | <the decision-record folder> |
| <Installing, releasing or operating> | <the handbook pages> |

## Where things live

| Home | Holds |
|---|---|
| `src/` | <code> |
| `resources/` | <what ships besides code> |
| `.agent/skills/` | <skills for agents working on this repository, linked into each harness> |
| `handbook/` | <docs for people> |
| `tests/`, `guards/` | <tests, and the deterministic rules with their history> |

## Before you finish

<The one command that runs the guards and the tests; what to run while iterating; that CI runs the same.>
```

## Rules for the router itself

- Every row points to a document; no row explains the topic inline.
- Each fact has one home. If two documents state the same rule, keep it in one and link from the other.
- Plans, audits and analyses go in issues and PRs, never in the router or the guides it links.
- Guard that every relative link and anchor in it resolves.
