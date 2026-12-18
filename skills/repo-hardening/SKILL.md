---
name: repo-hardening
description: Use when asked to give a repository durable, machine-enforced structure because agents keep reintroducing the same kinds of mistakes across it, or to plan that work. Repository-wide only; not for fixing one bug, a security audit, or a style pass. Works for any language.
---

# Repo hardening

Move a repository from "whatever the last agent wrote" to structure that a machine enforces and that agents can navigate. The governing principle: **judgment stays with people and models; mechanics go into tooling.** When an agent is corrected, ask whether a program could have refused the mistake. If it could, encode it, record why, and never weaken it to let a change through.

## Operating mode

- **Plan first, in chat.** Assess the repository (step 0) and return a scoped plan. Do not change, publish or delete anything until the user agrees to the plan.
- **Each outward step needs its own authorization:** creating issues, commits, pushes, pull requests, merges, CI or branch-protection changes, and anything that touches shared services. Approval of the plan is not approval to merge.
- **Report gates you cannot close as pending.** A missing CI provider, admin permission, second model or test suite is reported with the step that would close it. Never claim a gate is enforced until you have seen it refuse a failing change.
- **Clean up only what this work created:** its branches, worktrees, scratch environments and background agents.

## The target repository's language

The kit's runner and repository rules are Python (3.9+, standard library only) and Git, because they check files, layout and history, which look the same in any language. The target repository need not be Python and must not be treated as if it were:

- Enforce rules about one language's code in that language's own linter or analyzer, wrapped into the runner or recorded in the history ([references/guards.md](references/guards.md#where-a-rule-runs)).
- Use the target's own test runner, fixture conventions and directory layout. Do not impose Python's.
- If Python is not acceptable in the target's toolchain, port the runner's contract to the target's language instead: one command, rules with id/scope/message, a history file with a consistency check, and ratchets compared with the PR base.

## 0. Assess

Read the repository and record, in your plan, with evidence:

- Languages, build and test tooling, and existing linters or checks.
- Hosting and CI: what exists, whether you can see a failing check block a merge, and who can change that.
- How tests run, how long they take, whether they pass, what they really exercise, and what makes them slow.
- The mistakes agents repeat, from recent fixes, reverts and review comments.
- Where each kind of thing lives, who consumes paths (packaging, installers, other repositories, deploy scripts), and where docs contradict each other or the code.
- Rules implemented in more than one place, and file sizes against the repository's own distribution.

Propose only the steps the evidence supports, each with its prerequisites and a check that shows it is done. For a small repository the right plan may be a passing test command, one or two guards and a short AGENTS.md; do not add a handbook, a size limit or a migration without a problem that calls for it.

## Steps

Each step lists what it needs first. Steps whose prerequisites hold may run in parallel; the order below is the usual one, not a requirement. One concern per pull request. Guard rules, decision records and review apply from the first change, not only after their own step.

### 1. A trusted change loop

Needs: nothing. Done when one command runs the checks in a time the team accepts, CI runs it, and you have seen a failing check block a merge (or reported that gate as pending).

- **No tests yet:** first capture current behavior through the public surface (a CLI call, an HTTP request, a library entry point): one success and one failure for each behavior that matters.
- **Failing tests:** fix the code or the test; never delete a test to get green without saying why.
- **CI:** run the command on every pull request and push to the default branch, pin third-party actions by commit SHA, and test the minimum supported runtime. [templates/ci/guards.yml](templates/ci/guards.yml) is a starting point for GitHub Actions.
- **Speed without losing coverage:** measure first (durations, process and network counts). Replace a real process, service or tool with an in-process call or a stub only where the boundary is not what the test is about; keep tests that exercise entry points, environment, crashes and concurrency for real. Before switching a test to the fast path, run both and compare results. Check that tests exercise the candidate revision (the working tree, not an installed or committed copy).
- **Structure:** follow the target language's conventions for test layout and shared fixtures; compare discovered test counts before and after any reorganization.

### 2. Deterministic guards

Needs: a command that runs (it can come before CI and before the suite is fast; one cheap guard early is fine). Done when the runner enforces the first rules, each with a history entry, their tests, and CI comparing ratchets with the PR base.

- Copy [templates/guards/](templates/guards/) to `guards/` at the target root and set it up in `guards/config.py`: `test_command`, `exclude` for vendored or generated paths, and the source extensions. Choose `size_limit` from the repository's own file-size distribution, or drop the size rule if large files are not a problem there.
- Fill in `guards/HISTORY.md`: the runner refuses its placeholders until each kept rule records the adopting PR, date and incident. Remove rules you do not adopt, together with their entries.
- Install [templates/agent-skills/deterministic-guards/](templates/agent-skills/deterministic-guards/SKILL.md) as `.agent/skills/deterministic-guards/SKILL.md` (adjust its relative link to `guards/HISTORY.md` if you place it elsewhere), link it into each harness's skill folder (step 3), and reference it from AGENTS.md. It tells every agent working in the repository how to respond to a refusal and how to add a guard.
- Start with the mistakes the assessment found most often. [references/guards.md](references/guards.md) covers the criteria, where each kind of rule runs, ratchets and declared exceptions.

If the repository already has a lint or check framework that every contributor runs, put the rules there, keep the history file and its check, and wire both into one command.

### 3. A navigable layout

Needs: guards (to hold the layout) and the path inventory from step 0. Done when the allowed placements are written down and a guard refuses a misplaced file in a test fixture.

- Decide where each kind of thing lives: code, shipped resources, tests, guards, docs for people, and skills for agents working on the repository.
- Before moving anything, make every path consumer (packaging, installers and updaters, deploy and CI scripts, other repositories, installed clients) able to read the new layout, and release that first if old installations fetch from the default branch. Then move files with no behavior change, and land the layout guards in the same PR.
- Exercise an upgrade from the old layout and a fresh checkout before merging.
- Keep one canonical copy of each repository skill (for example `.agent/skills/`) and link it into each harness's discovery folder that the team uses (for example `.claude/skills/`), with a guard or test that the links resolve.

### 4. AGENTS.md as a router

Needs: the layout decided. Done when AGENTS.md routes every common task to what to read first, each harness the team uses is verified to load it, and its links are guarded.

Follow [references/agents-router.md](references/agents-router.md). Split docs by audience, give each fact one home, and keep plans and audits in issues and PRs. For a small repository, one short router that points to the existing commands and docs is enough.

### 5. One owner per rule

Needs: guards and tests that cover the rules to be moved. Done when each migrated rule has one owner, its boundary guard is strict, and every behavior difference found was settled in its own reviewed change.

Follow [references/decisions.md](references/decisions.md): characterize the copies, ratchet the boundaries, move one owner at a time without changing behavior, then settle each divergence separately with a decision record and a regression test. Keep verifiers independent: a test or verifier never asks the production owner for its expected answer.

### 6. Decisions and review (from the first change)

- Write a decision record whenever a reviewer could reasonably have chosen differently ([references/decisions.md](references/decisions.md#decision-records)).
- For changes to authority, permissions, recovery, eligibility or publication, run the ownership review in [references/decisions.md](references/decisions.md#ownership-review) and put its verdict and evidence in the PR.
- Get an independent review from a different model or harness than the one that wrote the change, if one is available. Fix each finding or rebut it with evidence. If findings repeat without converging, or no independent reviewer exists, report the open gate to the user rather than looping.

### 7. End-to-end verification

Needs: a system that runs as a whole, and the user's approval of where it runs. Done when each scenario has a recorded pass, fail or inconclusive result on a named revision, and each finding is an issue, a fix with a guard or test, or a decision record.

Follow [references/verification.md](references/verification.md): an approved candidate, an isolated environment, authorized faults and stop conditions, an expected outcome, and observation that does not trust the system's own report.

## Working discipline

- One concern per PR, from a branch or worktree; track plans as issues once the user authorizes them.
- Merge only after checks pass, and only with the user's authorization.
- Run the full command before handing off, not only the checks near the change.
- Report which guards you added, extended or retired, which gates are still pending, and any slop you found but could not guard.
