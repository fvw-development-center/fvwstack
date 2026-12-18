# Guard history

Every deterministic guard rule in `guards/rules.py`, why it exists, and how to comply. `guards/run.py` enforces all of them, and CI runs it on every pull request. `guards/test_history.py` fails when a rule has no entry here, or an Active entry has no rule.

Entries are append-only. A retired rule moves to **Retired** with the reason and the PR that retired it; it is never deleted.

## Active

### file-size
- **Scope:** code
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** source files that grow past the point an agent can read and change them whole.
- **Incident:** <the file that grew too large, and what went wrong>.
- **Comply:** split the file into modules that each own one concept, named for what they hold. Existing large files are listed in `guards/size-baseline.json`, which may only shrink.

### no-sleep
- **Scope:** tests
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** tests that wait on the clock, which are slow and flaky.
- **Incident:** <the flaky or slow test>.
- **Comply:** wait for the condition you need, or inject a clock.

### relative-links-resolve
- **Scope:** docs
- **Added:** #PR, YYYY-MM-DD
- **Prevents:** documentation that points agents at files that moved or never existed.
- **Incident:** <the broken link and who followed it>.
- **Comply:** fix the link, or remove it if the target is gone.

## Retired

<None yet. Move an entry here with "Retired: #PR, YYYY-MM-DD, reason".>
