# One owner per rule, and decision records

## Find the duplicated rules

List the rules the code enforces: validation, state transitions, permissions, retries, naming, file formats. For each, find every place that decides it, including prompts, scripts, docs and other languages. A rule with more than one implementation is a candidate. Note where the copies already disagree; those are bugs waiting to happen.

## Design before moving

Write a short design (in a repository skill or doc for agents, not in an issue) that gives:

- Each rule's single owner: the module, aggregate or service that decides it.
- The layers and their allowed dependency direction, for example commands → owners → nothing; adapters for files, processes and network at the edge.
- How records are read and written: only through the owner's repository module, never parsed ad hoc.

## Characterize, then migrate

1. **Characterization tests.** Before moving a rule, pin down what it does today through its public surface, including each place where copies diverge. A divergence is settled on purpose and recorded as a decision, never by accident during the move.
2. **Ratchets.** Encode the boundaries as guard rules with a baseline of today's violations (see [guards.md](guards.md)), so no new crossing can appear while migration is under way.
3. **One owner at a time.** Move the rule into its owner, make every other surface call it, and remove the copies. One PR per owner.
4. **Strict.** When an owner's violations reach zero, make its rule strict. When all do, record that the migration is complete.

Generate rather than copy: if another language or surface needs the owner's vocabulary (state names, statuses), generate it from the owner and guard that the generated file is current.

## Decision records (ADRs)

Write a record whenever you choose between options a reviewer could reasonably have chosen differently: settling a divergence, placing a rule, bending the design to a constraint, or accepting a tradeoff. Keep them in one folder with an index, numbered in order.

```markdown
# ADR-NNN: <the decision, stated as a fact>

- **Status:** Accepted | Superseded by ADR-MMM
- **Date:** YYYY-MM-DD

## Context
<What forced the choice, with links to the issue, incident or code.>

## Options
<Each option with its tradeoffs.>

## Decision
<What was chosen and why.>

## Consequences
<What changes, what it costs, what to watch. If the decision corrects an earlier one, say what was wrong.>
```

Records are append-only. To change a decision, write a new record and mark the old one superseded. An agent allowed to make decisions on its own must write the record in the same PR as the change.
