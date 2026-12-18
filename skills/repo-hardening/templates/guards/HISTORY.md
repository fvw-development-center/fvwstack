# Guard history

Every deterministic guard rule, why it exists, and how to comply. `guards/run.py` enforces the registered rules; CI runs it on every pull request with `--base` set to the PR's base. Rules run by another tool (a test-runner hook, a separate CI job) are recorded here too, and named in `enforced_elsewhere` in `guards/config.json`.

The `guard-history` rule refuses a rule without a complete entry, an entry without a rule, a scope that differs from the registered one, and, against the base, a deleted entry. Entries and their `Changed:` lines are never edited away or deleted: a retired rule moves to **Retired** with a `Retired:` field giving the change, the date and the reason. Loosening a rule's configuration (a higher limit, a new exclusion, a moved file, a changed `test_command`) adds a new `- **Changed:** <change>, <date>, <why>` line to the affected entry; the `guard-config` rule refuses the loosening without one. A moved baseline or history is still compared with its old path, so a move never resets a ratchet.

A change is named by its PR (`#12`), merge request (`!12`), commit, tracker id (`OPS-12`), or `local-<name>` where there is no hosting or the PR does not exist yet.

The kit's own entries below ship with placeholders, and the runner refuses them until you fill them in: the change that adopts the kit, the date, and what made each rule worth having in this repository. To leave out a rule, remove it from `guards/rules/__init__.py`, delete its module and its check in `guards/checks/`, and record it under Retired, in the same change. `guard-history` is always kept.

## Active

### file-size
- **Scope:** code
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** source files that grow past the point an agent can read and change them whole.
- **Incident:** <the oversized files and what went wrong in them; why this limit fits this repository's distribution>
- **Comply:** split the file into modules that each own one concept, named for what they hold (not part1 or utils). Files already over the limit are listed in `guards/size-baseline.json`, which may only shrink; CI compares it with the PR base.

### relative-links-resolve
- **Scope:** docs
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** documentation that sends agents to files or sections that moved or never existed.
- **Incident:** <the broken link and who followed it>
- **Comply:** fix the link or its anchor, or remove the link if the target is gone. Links to other sites use a full URL; links never point at ignored or outside files.

### guard-history
- **Scope:** repo
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** rules nobody can explain, and history that silently loses entries.
- **Incident:** <preventive: adopted with the kit so every rule carries its reason>
- **Comply:** give each rule an entry with every field filled in and its registered scope; to drop a rule, move its entry to Retired with the change, date and reason.

### guard-config
- **Scope:** repo
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** emptying a ratchet or a rule through its configuration instead of fixing the code.
- **Incident:** <preventive: adopted with the kit so the ratchets cannot be loosened silently>
- **Comply:** keep `guards/config.json` at least as strict as the base, and record any change to `test_command`. When loosening is right, add `- **Changed:** <change>, <date>, <what and why>` to the affected rule's entry in the same change.

## Retired
