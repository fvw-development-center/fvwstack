# Guard rules

A guard turns a mistake agents repeat into something a program refuses. It runs before the tests, in the same command, and in CI.

## Qualify the rule

A rule must be all of:

1. **Decidable.** Computed from source (a parsed syntax tree, file layout, file contents) or from behavior counted while a test runs. No heuristics, no network, no clock, and no thresholds tuned so today's code happens to pass.
2. **Exact.** No false positives on the current repository. If the honest rule has legitimate exceptions, name each one in the rule next to its reason, or let the code declare it at the site (for example a decorator or comment that carries a reason). Never exempt a whole file or folder to silence it.
3. **Actionable.** The message says what to do instead, not only what is wrong.

If a pattern needs judgment (whether a design is right, whether evidence is meaningful, who has authority), it is not a guard. Send it to review, and say in the PR that it could not be guarded and why.

## Kinds of rule

| Scope | Checks | Examples |
|---|---|---|
| tests (static) | how tests are written | no `sleep`; no helpers named like tests; fixtures only from the support package; paths from the repository root, not `__file__` |
| runtime | what a test does while it runs | no real external tools (only stubs); no real subprocesses of the program without a declared reason; a cap on subprocess calls unless a budget is declared |
| code | the structure of the code | files only in allowed folders; layer direction; owners stay pure (no I/O); records parsed only by their repository; no other package's private names; file size |
| docs | documentation stays true | relative links and anchors resolve; programs named by their current path; every repository skill is discoverable in each harness |

Prefer parsing over text search: match the syntax tree for code, the Markdown structure (outside code fences and code spans) for docs.

## Prove each rule

For every rule, add a test that shows at least one breach it catches and one near miss it accepts. For code rules, introduce the defect into a temporary copy of the repository and assert the exact breach (path, line, message). Keep shared helpers for these tests in a support module, not in a test module.

## Fix the repository in the same change

Run the rule on the repository before merging. Fix every existing breach in the same PR, or declare each legitimate exception with its reason. Never merge a rule the repository breaks.

When there are too many existing breaches to fix at once, use a **ratchet**:

1. Record today's breaches in a committed baseline (for example `path: count`).
2. The rule refuses anything not in the baseline, and any entry that grows.
3. The rule also fails when an entry shrinks or disappears without the baseline being updated, so the baseline can only go down and is never stale.
4. When the baseline is empty, delete it and make the rule strict in its own PR.

## The history file

Every rule has an entry under **Active**:

```markdown
### rule-id
- **Scope:** tests | runtime | code | docs
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** the pattern the rule makes impossible.
- **Incident:** what happened that made the rule worth having (or "preventive", and why).
- **Comply:** what to do instead, and how to declare an exception if one is allowed.
```

A test compares rule ids in the registry with the headings under Active and fails on any difference. Retiring a rule moves its entry to **Retired** with the PR and the reason. Entries are never deleted. Read the history before adding a rule, to extend an existing one instead of duplicating it.

## Never weaken a guard silently

Do not delete, loosen or bypass a rule to make a change pass; fix the change. If a rule is wrong, change it in its own reviewed PR, with its history entry updated. Every declared exception carries a reason a reviewer can check.
