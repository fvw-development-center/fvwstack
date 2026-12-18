---
name: deterministic-guards
description: Work with this repository's deterministic guards. Use on every change here, and always when a guard refuses your change, when you fix a defect or review a change, or when you see a mistake a program could have refused.
---

# Deterministic guards

This repository refuses known mistakes mechanically. `python3 guards/run.py` checks every guard rule, runs the guards' own tests, then runs the repository's tests; CI runs it on every pull request with `--base` set to the PR's base. Every rule, why it exists and how to comply is in [guards/HISTORY.md](../../../guards/HISTORY.md). Some rules are enforced by the repository's own linters or test hooks; `enforced_elsewhere` in `guards/config.py` says where.

The guards are written in Python, the repository need not be. Rules for one language's code usually live in that language's own tooling, and the history still records them.

## When a guard refuses your change

1. Read the rule's entry in `guards/HISTORY.md`: what it prevents and how to comply.
2. Fix the change so it complies. Do not delete, loosen, skip or bypass a rule, edit its baseline upward, or move code somewhere the rule does not look.
3. If the rule is wrong, say so and stop. Changing a rule is its own reviewed change, with its history entry updated, never a side effect of the change it blocked.

While iterating run `python3 guards/run.py --guards`. Before you hand off, run the full `python3 guards/run.py`.

## When you fix slop, add a guard

Slop is a pattern that is wrong for this codebase and easy for an agent to repeat. A fix is not finished while the same mistake can come back unnoticed. Ask: **could a program have refused this?** Read `guards/HISTORY.md` first, to extend an existing rule instead of adding a near duplicate.

A guard must be all of:

1. **Decidable.** Computed from source, file layout or behavior counted while tests run, with no heuristics, network or clock, and no threshold tuned so today's code happens to pass.
2. **Exact.** No false positives on this repository. Legitimate exceptions are named in the rule with their reason, or declared at the site in a form a reviewer can check. Never silence a whole file or folder.
3. **Actionable.** Its message says what to do instead.

Anything that needs judgment (whether a design is right, who may decide, whether evidence means what it claims) is not a guard; leave it to review and say in your report why it could not be guarded.

## Add the guard

1. **Choose where it runs.**
   - A rule about one language's code (imports, calls, syntax) goes in that language's linter or analyzer if it can express it exactly: for example ESLint `no-restricted-imports` or `no-restricted-syntax`, dependency-cruiser, Ruff or import-linter, golangci-lint or a `go/analysis` pass, Clippy, ArchUnit, Roslyn analyzers. Name it in `enforced_elsewhere`, or wrap the tool with `command_rule` in `guards/rules/` so its breaches come back through the runner.
   - A rule about the repository (layout, file size, docs, configuration, generated files) goes in `guards/rules/` as a `Rule(id, scope, forbids, check)`. Its check yields `(path, line, message)`. List it in its module's `RULES` and add the module to `guards/rules/__init__.py`.
   - A rule about what tests do while they run (start processes, call the network, sleep) goes in the test framework's hooks, with a per-test counter that fails the test and an explicit way to declare a budget. Record it in `enforced_elsewhere`.
2. **Prove it.** Add a test that shows one breach it catches and one near miss it accepts, next to the rule (`guards/tests/` for kit rules, the linter's own test mechanism otherwise).
3. **Run it on the repository.** Fix every existing breach in the same change, or declare each legitimate exception with its reason. If there are too many to fix now, use a ratchet: a committed baseline of today's breaches, keyed by what each one is (a path, an import pair), that the rule lets only shrink and that CI compares with the PR base. Never merge a rule the repository breaks.
4. **Record it** in `guards/HISTORY.md` under Active: scope, the PR and date, what it prevents, the incident that motivated it (or "preventive" and why), and how to comply. The `guard-history` rule refuses an incomplete or missing entry.
5. Run `python3 guards/run.py`.

## Never weaken a guard silently

History entries are never deleted. To drop a rule, move its entry to Retired with the PR, the date and the reason, in its own reviewed change. Every declared exception carries a reason a reviewer can check.

When you report your work, list any guard you added, extended or retired, and any slop you found but could not guard, with why.
