---
name: repo-hardening
description: Use when a repository built mostly by agents ("vibe coded") needs durable structure, when agents keep reintroducing the same mistakes, or when planning how to make a codebase safe for agents to change. Covers a fast trusted test loop, deterministic guard rules with a recorded history, an agent router (AGENTS.md), one owner per rule, decision records, independent review and end-to-end verification.
---

# Repo hardening

Move a repository from "whatever the last agent wrote" to structure that a machine enforces. The governing principle is: **judgment stays with people and models; mechanics go into tooling.** Each time an agent is corrected, ask whether a program could have refused the mistake. If it could, encode it, record why, and never weaken it to let a change through.

Work in the order below. Each phase depends on the one before it: guards are useless without a fast suite, and a refactor is unsafe without guards that hold its boundaries. Do one concern per pull request, and merge only after every CI check passes.

## 0. Assess before changing anything

Read the repository and record its current state in an issue, not in the repository:

- How tests run, how long they take, whether they pass, whether CI runs them, and what makes them slow (real processes, network, sleeps, repeated subprocesses).
- The mistakes agents repeat. Look in recent fixes, review comments and reverted changes for patterns such as files dropped in the wrong place, the same rule re-implemented in several places, paths computed relative to the current file, or tests that start real tools.
- Where each kind of thing lives today, and where docs contradict each other or the code.
- The largest files, and any rule (validation, authority, state transition) implemented in more than one place.

Propose the phases that apply, with one PR per step, and get agreement before starting. Skip a phase only when the repository already meets its done criteria.

## 1. A fast, trusted change loop

Nothing else holds if checks are slow, flaky or ignored.

1. Make the suite pass. Fix the failing tests or the code; never delete a test to get green without saying why in the PR.
2. Run it in CI on every pull request and every push to the default branch. Pin third-party actions by commit SHA, and test the minimum supported runtime version.
3. Make it fast. Measure first (per-test durations, subprocess and network counts), then remove the cause: run the program in-process instead of spawning it, load only what a test needs, replace real external tools with stubs, run tests in parallel, and give a test that legitimately needs more an explicit, declared budget.
4. Organize tests to mirror the code's structure. Shared fixtures live in one support package that test modules import; test modules never import each other.

**Done when** the whole suite runs in minutes locally and in CI, and merges are gated on green checks.

## 2. Deterministic guards

This is the biggest lever. Create one home for the rules (for example `guards/`) with a runner that checks every rule and then runs the tests, so there is one command to run before handing off. Follow [references/guards.md](references/guards.md) for the rule criteria, the history file, ratchets and declared exceptions.

For a quick start, copy [templates/guards/](templates/guards/) to the repository root, set `TEST_COMMAND` in `run.py`, adapt or delete the example rules in `rules.py` and their entries in `HISTORY.md`, and make CI run `python3 guards/run.py`. The runner needs only Python 3.9+, and its rules can check sources in any language. If the repository already has a lint or check framework, put the rules there instead and keep the history file and its consistency test.

A rule qualifies only if it is **decidable** (computed from source, layout or counted runtime behavior, with no heuristics), **exact** (no false positives on the current repository) and **actionable** (its message says what to do instead). Anything that needs judgment goes to review (phase 6), not to a textual rule.

Each rule gets an entry in a history file (for example `guards/HISTORY.md`): what it prevents, the incident that motivated it and how to comply. A test fails when a rule and its entry disagree. Retired rules move to a Retired section with the reason; entries are never deleted.

Then make it a standing obligation. Add a short repository skill or an AGENTS.md rule: when you fix slop, add the guard in the same change, and never delete, loosen or bypass a guard to make a change pass.

**Done when** the runner and CI enforce the first rules (start with the mistakes the assessment found most often), and the history file and its consistency test exist.

## 3. A layout agents can navigate

Decide where each kind of thing lives and write it down once. A typical split: code, shipped resources, tests, guards, docs for people, and skills for agents working on the repository itself. Move files in dedicated PRs with no behavior change, then guard the layout: allowed top-level folders, what a folder may hold, and programs referred to by their current path. If agents use several harnesses, keep one canonical copy of each repository skill and link it into each harness's discovery folder (for example `.claude/skills/`), with a guard that checks the links.

**Done when** every file has an obvious home and a guard refuses misplaced files.

## 4. AGENTS.md as a router

Make AGENTS.md short and outward-pointing, so an agent loads context progressively: read the router, then only what its task needs. Use [references/agents-router.md](references/agents-router.md) for the shape. Link CLAUDE.md (or any harness-specific file) to it instead of duplicating it.

Split the remaining docs by audience: the README for people landing on the repository, a handbook for people operating or installing it, and guides or skills for agents. Plans, audits and analyses belong in issues and PRs, never in the guides. Remove contradictions by giving each fact one home and linking to it. Add guards that relative links and section anchors resolve.

**Done when** AGENTS.md maps every common task to what to read first, and each fact appears in one document.

## 5. One owner per rule

When the same rule is implemented in several places, the copies drift and agents add more. Follow [references/decisions.md](references/decisions.md):

1. Write a short design that names each rule's single owner (a module, aggregate or service) and the dependency direction between layers.
2. Pin down current behavior with characterization tests, including where copies of a rule have already drifted apart. Settle each divergence explicitly and record it as a decision.
3. Add the boundaries as ratchets that refuse new violations while existing ones are migrated, then migrate one owner at a time and make each rule strict once its violations reach zero.
4. Keep owners pure: decisions in one place, I/O at the edges through adapters, and every other surface asks the owner. When another language or surface needs the same vocabulary, generate it from the owner and guard that the generated copy is current.

Apply the same ratchet to large files: a size limit with a baseline that can only shrink, split files by the concept they own (never `part1`/`utils`), then make the limit strict.

**Done when** each rule has one owner, the boundary guards are strict, and no file exceeds the limit.

## 6. Decisions, and review for what guards cannot decide

- Keep a decision-record folder (ADRs). Write a record whenever a reviewer could reasonably have chosen differently. Records are numbered, dated and append-only; a changed decision supersedes the old record. This lets agents make decisions without losing them.
- For changes to authority, permissions, recovery, eligibility or publication, require a review against a written checklist or skill, and include its verdict in the PR.
- Get an independent review from a different model or harness than the one that wrote the change. Fix every finding it raises or rebut it with evidence, and repeat until it approves. Expect fixes to introduce new mistakes; that is what the next round is for.

## 7. End-to-end verification

Once the system is something agents run or users rely on, exercise it as a whole outside the repository: a disposable environment, realistic scenarios, faults injected at the points that matter, and a structured report whose dimensions are status values, with the evidence kept outside commits. Turn each finding into an issue, then into a fix plus a guard, test or decision record. Re-run the scenario that found it.

## Working discipline throughout

- One concern per PR, from a branch or worktree. Track plans as issues and link the PR to its issue.
- Merge only on green CI, gating the merge command on the check's success.
- Before handing off, run the full runner, not only the tests near the change.
- Clean up after yourself: worktrees, merged branches, background agents and temporary environments.
- Report which guards you added, extended or retired, and any slop you found but could not guard.
