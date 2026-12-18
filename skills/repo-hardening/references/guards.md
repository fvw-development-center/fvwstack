# Guard rules

A guard turns a mistake agents repeat into something a program refuses, in one command that agents run before handing off and CI runs on every pull request. The kit in [templates/guards/](../templates/guards/) implements the runner, seven repository rules (`file-size`, `relative-links-resolve`, `layout`, `agent-skills-discoverable`, `generated-files-current`, `guard-history`, `guard-config`), pattern rules declared in its settings, a wrapper for the repository's own tools, and checks for each.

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

## Repository rules the kit ships

Beyond `file-size` and the links rule, the kit has three rules and one rule shape for repository-wide placements, configured in `guards/config.json`. Paths and globs there are relative to the root, with forward slashes; globs use one dialect everywhere (`*`, `?` and `[set]` within a folder, `**` across folders). `exclude` applies only to `file-size` and to the links rule's sources; these rules scope themselves.

- **`layout`**: the entry names allowed directly in each listed folder; inert until set. List the root first; add a folder when its entries have a fixed shape (`docs` holds only `*.md`). Symlinks, submodules and untracked files count, so a stray file is caught before it is committed. It checks names only: whether a file is executable, or whether each source package has its tests, needs a check of its own (see the recipes).
- **`agent-skills-discoverable`**: one canonical folder per skill with a valid SKILL.md, checked whenever the skills folder exists. Each harness folder in `skill_harnesses` holds a relative link to every skill (`ln -s ../../.agent/skills/<name> .claude/skills/<name>`), or is itself one relative link to the skills folder (`ln -s ../.agent/skills .claude/skills`), which needs no new link per skill. Copies are refused, because they drift; absolute links are refused, because they break in every other checkout. Links need a checkout with symlinks enabled (on Windows, `core.symlinks=true` with developer mode).
- **`generated-files-current`**: each generated file equals what its generator prints to stdout. The command runs from the root without a shell and must write nothing: the rule reports any path it adds, deletes or changes, and never writes back, so only list commands that only print. Put a pipeline in a script of the repository. Use it for API clients, schemas, CLI reference docs and vocabulary files that native code reads. For generators that write files in place (many code generators do), use a script run by CI or `command_rule` instead: require a clean tree (`git status --porcelain --untracked-files=all` prints nothing), regenerate, then fail on any output of `git status --porcelain --untracked-files=all -- <output folders>`, which also catches new files, and fail when Git or the generator fails. When code reads a generated file, also keep it the only copy: a pattern rule lets only its owner name the file, and a small check refuses any other file of that name in the consumer's tree (the source repository checks both).
- **Pattern rules**: `patterns` declares text allowed only in its owners. Each pattern is a rule with its own id, scope and history entry, so it carries its reason like any other rule. Each `files` glob must match at least one file, so a mistyped glob cannot leave it inert. `skip` leaves out files the repository does not own (vendored or generated code), which `owners` would misdescribe. For a broad glob such as `**/*.py`, add `guards/checks/**` to `skip`: the kit's fixtures hold text written to match patterns. Typical uses: paths computed only by one helper (`__file__`, `import.meta.url`, `os.Executable`); no sleeping in tests; old program or folder paths refused after a move. Matching is lexical and line by line, so a mention in a comment counts; when the language's linter can express the rule, wrap the linter instead.

## Recipes for rules that belong in the target's tools

These come from repositories that grew past a few modules. They are language-specific, so build them with the target's own tools and record them in the history: wrap them with `command_rule`, or name them in `enforced_elsewhere`.

- **Import boundaries.** Declare the layer order (for example model, then application, then adapters, then entry points) and refuse imports against it, and imports of another package's private names (a leading `_`, `internal/`, or non-exported members). Tools: import-linter (Python), dependency-cruiser or eslint-plugin-boundaries (JS/TS), Go's `internal/` packages with depguard, Rust crates in a workspace with `pub(crate)` visibility and `cargo-deny` bans, ArchUnit (JVM), NetArchTest (.NET). Every package must have a place in the order, or the rule cannot hold it.
- **Side-effect boundaries.** Name the modules that may read or write files, run processes, ask the clock or parse stored records, and refuse those calls elsewhere: models stay pure, records are parsed by one repository module each, and thin entry points or native clients only map names and shapes. Imports cover modules; calls such as `Date.now()` or `time.time()` need a syntax-aware rule per path: ESLint `no-restricted-syntax` or `no-restricted-properties`, Ruff `banned-api`, golangci-lint `forbidigo`, Clippy `disallowed-methods`, ArchUnit.
- **What tests may do while they run.** Count, per test, what it starts: real processes of the program under test, installed external tools or the network, and expensive calls. Fail the test past zero (or past a budget) unless it declares why, with a reason from a fixed list (entry point, concurrency, crash injection). Counts give the same verdict on every machine, unlike timings. Build it in the framework's hooks (pytest fixtures, Jest or Vitest setup files, a Go helper with `t.Cleanup`, a JUnit 5 extension), with a PATH of stubs for external tools.
- **Test structure.** Test modules never import each other; shared fixtures live in one support package; tests mirror the source packages they exercise, so a missing test is visible. The first is an import rule, and where the support package lives fits `layout`. Mirroring compares two trees: a small check in the target's language that lists the source packages and requires a test package for each, wrapped with `command_rule`. That support files define no tests is a syntax check in the test tools.
- **Shipped equals declared.** Where a manifest lists what ships (an installer's file list, `package.json` `files`, `MANIFEST.in`, a list of guides or programs), check that every entry in the shipped folder is listed and every listed entry exists, and that programs are executable. `layout` checks names only; this check carries the rest.
- **Registries name real code.** Where a table maps names to code (commands, routes, handlers, migrations, permission checks), check that every entry resolves and every public module is registered. This is a small check in the target's language, run by its tests or wrapped with `command_rule`.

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
