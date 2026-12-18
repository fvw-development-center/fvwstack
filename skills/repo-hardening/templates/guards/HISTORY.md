# Guard history

Every deterministic guard rule, why it exists, and how to comply. `guards/run.py` enforces them, and CI runs it on every pull request with `--base` set to the PR's base. The `guard-history` rule refuses a rule without a complete entry, an entry without a rule, and a deleted entry. Rules enforced by another tool (a linter, a test-runner hook) are recorded here too, and named in `enforced_elsewhere` in `guards/config.py`.

Entries are never deleted. A retired rule moves to **Retired** with a `Retired:` field giving the PR, the date and the reason.

The kit's own entries below ship with placeholders, and the runner refuses them until you fill them in: the PR that adopts the kit, the date, and what made each rule worth having in this repository. To leave out a rule, remove it from `guards/rules/__init__.py` and its entry here in the same change.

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
- **Comply:** fix the link or its anchor, or remove the link if the target is gone. Links to other sites use a full URL.

### guard-history
- **Scope:** repo
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** rules nobody can explain, and history that silently loses entries.
- **Incident:** <preventive: adopted with the kit so every rule carries its reason>
- **Comply:** give each rule an entry with every field filled in; to drop a rule, move its entry to Retired with the PR, date and reason.

## Retired
