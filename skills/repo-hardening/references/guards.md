# Guard rules

A guard turns a mistake agents repeat into something a program refuses, in one command that agents run before handing off and CI runs on every pull request. The kit in [templates/guards/](../templates/guards/) implements the runner, four repository rules (`file-size`, `relative-links-resolve`, `guard-history`, `guard-config`), a wrapper for the repository's own tools, and checks for each.

## Qualify the rule

A rule must be all of:

1. **Decidable.** Computed from source (parsed syntax, file layout, file contents) or from behavior counted while tests run. No heuristics, network or clock, and no threshold tuned so today's code happens to pass.
2. **Exact.** No false positives on the current repository. Legitimate exceptions are named in the rule with their reason, or declared at the site in a form that carries a reason. Never exempt a whole file or folder to silence a rule.
3. **Actionable.** The message says what to do instead.

Judgment (whether a design is right, who has authority, whether evidence is meaningful) is not a guard. Send it to review, and say in the PR that it could not be guarded and why.

A text search is rarely exact for code: it misses aliases and matches comments and strings. Parse the code with the language's own tools.

## Where a rule runs

| Rule about | Runs in | Examples |
|---|---|---|
| One language's code: imports, calls, syntax, dependency direction | That language's linter or analyzer, which parses it correctly | ESLint `no-restricted-imports`/`no-restricted-syntax`, dependency-cruiser (JS/TS); Ruff, import-linter, a small `ast` check (Python); golangci-lint `depguard`, a `go/analysis` pass (Go); Clippy, `cargo-deny` (Rust); ArchUnit (JVM); Roslyn analyzers, NetArchTest (.NET) |
| The repository: layout, file size, docs, configuration, generated files, the history itself | The kit's `guards/rules/`, in Python, reading files as bytes or text | allowed top-level folders; programs named by their current path; generated files match their generator; links resolve |
| What tests do while they run | The target's test framework hooks: a per-test counter that fails the test, with an explicit way to declare a budget and its reason | no real external tools or network; a cap on subprocesses; no sleeping (pytest fixtures in `conftest.py`, Jest/Vitest `beforeEach`/`afterEach` in setup files, a Go helper that each test calls with its injected dependency and `t.Cleanup` (not `TestMain`, which wraps the whole package and cannot count per test under `t.Parallel()`), JUnit 5 extensions) |

Every rule has a history entry wherever it runs. Bring linter rules into the one command in either of two ways:

- **Wrap the tool** with `command_rule(id, scope, forbids, argv)` in `guards/rules/`. The runner resolves the program on PATH, runs it from the root and reports each `path:line[:column]: message` line it prints as a breach (absolute, relative and Windows drive paths). A missing tool, or a failing run with no parseable line, is a breach, never a pass. Prefer this: the guard command then really enforces the rule.
- **Record where it runs** in `enforced_elsewhere` in `guards/config.json`: `"rule-id": ["test_command", "hook file"]` for a test-runner hook the product tests load (refused while `test_command` runs nothing), or `["ci:<job name>", "config file"]` for a separate required CI job. The runner prints these as configured elsewhere and not verified by it, and `guard-history` checks that the file exists and names the id as a whole word. That is a reference, not proof: prove the rule through its real path (below) and confirm the CI job is required.

The kit's static rules run before any test. Runtime rules run inside the target's tests, so the runner reaches them through `test_command`.

## Prove each rule

Show at least one breach the rule catches and one near miss it accepts, through the path that enforces it. Check kit rules in `guards/checks/check_*.py` against a throwaway Git repository (see `checks/support.py`, which also isolates the checks from the caller's Git state and the adopter's configuration); prove linter and hook rules with a fixture the real tool or hook must refuse. The runner runs the kit's checks on every full run, independently of `test_command`.

## Fix the repository in the same change

Run the rule on the repository before merging. Fix every breach in the same PR, or declare each legitimate exception with its reason. Never merge a rule the repository breaks.

When there are too many breaches to fix at once, use a **ratchet**:

1. Commit a baseline of today's breaches, keyed by identity: the path for a size limit, the `(importer, imported)` pair for a dependency rule. Counts alone can hide a new breach behind a fixed one.
2. The rule refuses any breach not in the baseline and asks to remove entries that no longer apply, so the baseline stays exact.
3. With `--base`, the rule compares the baseline with the base revision and refuses new keys and increases. Only that comparison proves the baseline shrinks: a local run without a base checks freshness only. CI passes the PR base.
4. Never delete the baseline file. An empty baseline means the rule is strict, and keeping the file means a deleted baseline is refused rather than silently resetting the ratchet. The first baseline (the base has none) is accepted; review it in that PR.
5. A file or module that moves keeps its breach as a new key, which the ratchet refuses: fix the breach as part of the move rather than carrying it.

`file-size` in the kit implements this for file sizes. Copy its shape for other ratchets.

A ratchet can also be emptied through configuration: a higher limit, a new exclusion, a dropped extension. With `--base`, the `guard-config` rule refuses any loosening of `guards/config.json` (including any change to `test_command` or to where an external rule runs) unless the affected rule's history entry gains a new valid `- **Changed:** <change>, <date>, <why>` line in the same change. It reads the base settings as data and never runs code from the base; a moved baseline or history is compared with its old path (the base's default when the base did not set one). A `Changed:` line counts only when it names a change that `change_ref` matches whole, a real date, and a reason with words in it, and `Changed:` lines are append-only: with `--base`, `guard-history` refuses editing or deleting one, and only an added record authorizes a loosening. Every record must match `change_ref`, old ones included, and old records are never rewritten; so to narrow it (say from `local-<name>` to hosted `#12`), keep the forms already used in a union, e.g. `#[0-9]+|local-[A-Za-z0-9][\w.-]*`; `null` (not set up) and `[]` (no product tests) are different `test_command` values. `config.json` is validated on load: unknown keys, an invalid `change_ref`, an extension that is not like `.ts` (a missing dot is added), and an `enforced_elsewhere` value that is not `["test_command" or "ci:<job>", file]` stop the runner with exit 2. Ask the owner to protect `guards/` with CODEOWNERS or required review as well; a rule cannot fully guard its own code.

## The history file

`guards/HISTORY.md` has one `## Active` section followed by one `## Retired` section. Each rule has one entry:

```markdown
### rule-id
- **Scope:** code | tests | docs | repo | runtime
- **Added:** #12, 2026-01-31   (or !12, a commit, OPS-12, local-<name>)
- **Prevents:** the pattern the rule makes impossible.
- **Incident:** what happened that made the rule worth having (or "preventive", and why).
- **Comply:** what to do instead, and how to declare an exception if one is allowed.
```

A retired entry moves to Retired and adds `- **Retired:** #34, 2026-03-01, the reason.` A loosened configuration adds `- **Changed:** ...` lines. Name the change by whatever the repository has: a PR, a merge request, a commit, a tracker id, or `local-<name>` before a PR exists or without hosting (`change_ref` in `guards/config.json` sets the accepted forms). The `guard-history` rule refuses: missing or placeholder fields, an unknown scope or one that differs from the registered rule, an id in both sections or twice, an Active entry nothing enforces, a rule without an Active entry, and, with `--base`, any entry present at the base and missing now. Fenced examples in the history are not entries. Read the history before adding a rule, so you extend an existing one instead of duplicating it.

## Never weaken a guard silently

Do not delete, loosen or bypass a rule, or raise a baseline, to make a change pass; fix the change. If a rule is wrong, change it in its own reviewed PR with its history entry updated. Every declared exception carries a reason a reviewer can check.
