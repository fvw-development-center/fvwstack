---
name: repo-hardening
description: Use when a repository that agents built without much structure ("vibe coded") needs durable, machine-enforced guardrails because agents keep breaking it in the same ways, or to plan that work - a trusted test and CI loop, deterministic guards with a recorded history, an AGENTS.md router, one owner per rule, decision records and review. Repository-wide only; not for fixing one bug, a security audit or a style pass.
---

# Repo hardening

Move a repository from "whatever the last agent wrote" to structure that a machine enforces and that agents can navigate. The governing principle: **judgment stays with people and models; mechanics go into tooling.** When an agent is corrected, ask whether a program could have refused the mistake. If it could, encode it, record why, and never weaken it to let a change through.

## Operating mode

- **Plan first, in chat.** Assess the repository (step 0) and return a scoped plan. Do not change, publish or delete anything until the user agrees to the plan.
- **Each outward step needs its own authorization:** creating issues, commits, pushes, pull requests, merges, CI or branch-protection changes, and anything that touches shared services. Approval of the plan is not approval to merge.
- **Report gates you cannot close as pending.** A missing CI provider, admin permission, second model or test suite is reported with the step that would close it. Never claim a gate is enforced until you have seen it refuse a failing change.
- **Clean up only what this work created:** its branches, worktrees, scratch environments and background agents.

## The target repository's language

The kit's runner and repository rules are Python (3.9+, standard library only) and Git, because they check files, layout and history, which look the same in any language. The target need not be Python and must not be treated as if it were:

- Enforce rules about one language's code in that language's own linter or analyzer, wrapped into the runner or recorded in the history ([references/guards.md](references/guards.md#where-a-rule-runs)).
- Use the target's own test runner, fixture conventions and layout. The kit keeps its checks in `guards/checks/check_*.py`, which pytest and unittest's default discovery do not collect.
- If Python is not acceptable in the target's toolchain, port the runner's contract to the target's language instead: one command, rules with id/scope/message, a history file with its consistency check, ratchets compared with the PR base, and the guard skill adapted to it.
- The kit is exercised on Linux and reports paths with forward slashes. On Windows or macOS, run its checks there before relying on it.

## 0. Assess

Read the repository and record, in your plan, with evidence:

- Languages, build and test tooling, and existing linters or checks.
- Hosting and CI: what exists, whether you can see a failing check block a merge, and who can change that.
- How tests run, how long they take, whether they pass, what they really exercise, and what makes them slow.
- The mistakes agents repeat, from recent fixes, reverts and review comments.
- Where each kind of thing lives, who consumes paths (packaging, installers, other repositories, deploy scripts), and where docs contradict each other or the code.
- Rules implemented in more than one place, and file sizes against the repository's own distribution.

Propose only the steps the evidence supports, each with its prerequisites and a check that shows it is done. For a small repository the right plan may be a passing test command, one or two guards, the guard skill and a short AGENTS.md; do not add a handbook, a size limit or a migration without a problem that calls for it.

## Steps

Each step lists what it needs first. Steps whose prerequisites hold may run in parallel; the order below is the usual one, not a requirement. One concern per pull request. Guard rules, decision records and review apply from the first change, not only after their own step.

### 1. A trusted change loop

Needs: nothing. Done when one command runs the checks in a time the team accepts, CI runs it, and you have seen a failing check block a merge, or those last two are reported as pending.

- **No tests yet:** first capture current behavior through the public surface (a CLI call, an HTTP request, a library entry point): one success and one failure for each behavior that matters.
- **Failing tests:** fix the code or the test; never delete a test to get green without saying why.
- **CI:** run the command on every pull request and push to the default branch, pin third-party actions by commit SHA, and test the target's minimum supported runtime. [templates/ci/guards.yml](templates/ci/guards.yml) is a starting point for GitHub Actions: pull requests always compare with their base and fail if it cannot be read; add the target's toolchain to it.
- **Speed without losing coverage:** measure first (durations, process and network counts). Replace a real process, service or tool with an in-process call or a stub only where the boundary is not what the test is about; keep tests that exercise entry points, environment, crashes and concurrency for real. Before switching a test to the fast path, run both and compare results. Check that tests exercise the candidate revision (the working tree, not an installed or committed copy).
- **Structure:** follow the target language's conventions for test layout and shared fixtures; compare discovered test counts before and after any reorganization.

### 2. Deterministic guards and the guard skill

Needs: a command that runs (it can come before CI and before the suite is fast; one cheap guard early is fine). Done when: the guard command enforces the first rules, each with a complete history entry and a check that proves it; the guard skill is installed with no `{{` left, its commands run from the root, and each harness the team uses lists it; and CI compares ratchets with the PR base, or that gate is reported as pending with step 1.

The kit registers seven rules, plus one rule for each pattern you declare. `layout` and `generated-files-current` check nothing until configured in `guards/config.json`. `agent-skills-discoverable` checks each skill's SKILL.md whenever the skills folder exists, and harness links once `skill_harnesses` is set. Retire a rule you do not configure (as `guards/HISTORY.md` explains) rather than invent an incident for it; the runner refuses settings for a rule that is not registered, so restore the rule before configuring it later. `guards/HISTORY.md` holds each one's full entry: what it prevents and how to comply.

| Rule | What it refuses | Drop it? |
|---|---|---|
| `file-size` | A source file over `size_limit` lines (500 by default) that is not in `guards/size-baseline.json`. Files already over the limit can only shrink, and with `--base` the baseline can only lose entries or go down. Any language counts, by file extension. | Yes, if large files are not a problem in the repository. |
| `relative-links-resolve` | A relative Markdown link or `#section` anchor that points at nothing, or that leads outside the repository. | Yes, for example if the repository already runs a link checker; enforce links with it through `command_rule`. |
| `layout` | An entry the layout does not allow directly in a configured folder: `layout` maps a folder (`.` for the root) to allowed names, as globs with `/` for folders. Tracked and untracked files, symlinks and submodules count; ignored paths do not, and `exclude` does not apply. | Yes; with an empty `layout` it restricts nothing. |
| `agent-skills-discoverable` | A skill in `skills_folder` (default `.agent/skills/`) without a SKILL.md whose front matter gives `name:` (the folder name) and a non-empty `description:`; and, in each folder of `skill_harnesses` (such as `.claude/skills/`), a missing link to a skill, a copy instead of a link, or a stale, absolute or outside link. A harness folder may instead be one relative link to the skills folder. Only what Git sees counts. | Yes, if the repository has no skills for agents; keep it when it does. |
| `generated-files-current` | A file listed in `generated` that differs from what its command prints to stdout (an argv run from the root, bytes compared with CRLF read as LF), is missing, ignored or a link, or whose command fails or writes to the working tree (reported, never undone). | Yes; with an empty `generated` it checks nothing. |
| Pattern rules (`patterns`) | Text matching a regular expression in the files a pattern applies to, outside the files that own it. Each pattern has its own id, scope and history entry, and may `skip` vendored or generated files, for example no sleeping in tests, paths computed only by one helper, or old program paths after a move. Matching is lexical and line by line, and a `files` glob that matches no file is a breach. | Each is declared by the repository, none ships. Prefer the language's linter when it has the rule. |
| `guard-history` | A rule without a complete `guards/HISTORY.md` entry, an entry nothing enforces, or a scope that differs from the registered one. With `--base`, also a deleted entry or an edited or deleted `Changed:` line. | No, always kept. |
| `guard-config` | With `--base`, loosening `guards/config.json` without a new `Changed:` line in the affected rule's entry. That covers a higher limit, a new exclusion (recorded by each rule it hides: `file-size` and `relative-links-resolve`), a dropped extension, a moved data file, any change to `test_command` or to where an external rule runs, a layout that allows more, a dropped skill harness, a generated file dropped or given another command, and a pattern removed or changed. Retiring the rule in the same change, with its `Retired:` record, also counts. | No, always kept. |

`python3 guards/run.py` runs these rules, then the kit's own checks (`guards/checks/`), then the repository's tests (`test_command`). `--guards` runs only the rules; `--checks` runs the rules and the kit's checks. Rules run by another tool are listed in `enforced_elsewhere` and reported as configured, not verified.

- Copy [templates/guards/](templates/guards/) to `guards/` at the target root and set it up in `guards/config.json` (data only, with `_` keys as comments): `test_command`, `exclude` for vendored or generated paths, and the source extensions. Choose `size_limit` from the repository's own file-size distribution, or drop the size rule if large files are not a problem there.
- Fill in `guards/HISTORY.md`: the runner refuses its placeholders until each kept rule records the adopting change, date and incident. Before a PR exists, or without hosting, name the change `local-<name>`. Drop rules you do not adopt as the history explains.
- Install the guard skill: adapt [templates/agent-skills/deterministic-guards/SKILL.md](templates/agent-skills/deterministic-guards/SKILL.md) to the actual commands, linters, hooks and CI status (replace every `{{...}}`, delete what does not apply), save it as `.agent/skills/deterministic-guards/SKILL.md`, link it into each harness's skill folder the team uses (for example `.claude/skills/`), list those folders in `skill_harnesses` so the links are guarded, and reference it from AGENTS.md. It tells every agent working there how to respond to a refusal and how to add a guard. This is part of this step even if step 3 is skipped.
- Start with the mistakes the assessment found most often. [references/guards.md](references/guards.md) covers the criteria, where each kind of rule runs, ratchets, configuration changes and declared exceptions.
- Recommend that the owner protect `guards/` with CODEOWNERS or required review, since the guards' own configuration is part of what they enforce.

If the repository already has a lint or check framework that every contributor runs, put the rules there, keep the history file and its check, wire both into one command, and adapt the guard skill to that command.

### 3. A navigable layout

Needs: guards (to hold the layout) and the path inventory from step 0. Done when the allowed placements are written down and a guard refuses a misplaced file in a check.

- Decide where each kind of thing lives: code, shipped resources, tests, guards, docs for people, and skills for agents working on the repository.
- Before moving anything, make every path consumer (packaging, installers and updaters, deploy and CI scripts, other repositories, installed clients) able to read the new layout, and release that first if old installations fetch from the default branch. Then move files with no behavior change, and land the layout guards in the same PR.
- Exercise an upgrade from the old layout and a fresh checkout before merging.
- Write the placements into `layout` in `guards/config.json`, so the `layout` rule refuses a misplaced file. When the move renames paths that docs or scripts mention, add a pattern rule that refuses the old paths.
- Keep one canonical copy of each repository skill (for example `.agent/skills/`) linked into each harness's discovery folder; `agent-skills-discoverable` with `skill_harnesses` set checks the links.

### 4. AGENTS.md as a router

Needs: the guard skill installed. Done when AGENTS.md routes every common task to what to read first, each harness the team uses is verified to load it, and its links are guarded.

Follow [references/agents-router.md](references/agents-router.md). Split docs by audience, give each fact one home, and keep plans and audits in issues and PRs. For a small repository, one short router that points to the existing commands and docs is enough.

### 5. One owner per rule

Needs: guards and tests that cover the rules to be moved, and the review below. Done when each migrated rule has one owner, its boundary guard is strict, and every behavior difference found was settled in its own reviewed change.

Follow [references/decisions.md](references/decisions.md): characterize the copies, ratchet the boundaries, move one owner at a time without changing behavior, then settle each divergence separately with a decision record and a regression test. Keep verifiers independent: a test or verifier never asks the production owner for its expected answer.

### 6. Decisions and review (from the first change)

- Write a decision record whenever a reviewer could reasonably have chosen differently. When the plan adopts them, install [templates/decisions/README.md](templates/decisions/README.md) as the record folder's index and template.
- For changes to authority, permissions, recovery, eligibility or publication, run the ownership review and put its verdict and evidence in the PR. Install [templates/agent-skills/decision-ownership-review/SKILL.md](templates/agent-skills/decision-ownership-review/SKILL.md) next to the guard skill (adapted the same way) so agents working there run it too.
- Get an independent review from a different model or harness than the one that wrote the change, if one is available. Fix each finding or rebut it with evidence. If findings repeat without converging, or no independent reviewer exists, report the open gate to the user rather than looping.

### 7. End-to-end verification

Needs: a system that runs as a whole, and the user's approval of where it runs. Done when each scenario has a recorded pass, fail or inconclusive result on a named revision, and each finding is an issue, a fix with a guard or test, or a decision record.

Follow [references/verification.md](references/verification.md): an approved candidate, an isolated environment, authorized faults and stop conditions, an expected outcome, and observation that does not trust the system's own report.

## Working discipline

- One concern per PR, from a branch or worktree; track plans as issues once the user authorizes them.
- Merge only after checks pass, and only with the user's authorization.
- Run the full command before handing off, not only the checks near the change.
- Report which guards you added, extended or retired, which gates are still pending, and any slop you found but could not guard.
