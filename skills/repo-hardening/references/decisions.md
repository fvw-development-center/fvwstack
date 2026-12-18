# One owner per rule, ownership review and decision records

## Find the duplicated rules

List the rules the code enforces: validation, state transitions, permissions, retries, naming, file formats. For each, find every place that decides it, including prompts, scripts, docs and other languages. Search by effect, not by symbol name: follow entry points, error messages, record readers and writers, background jobs and upgrade paths. A rule with more than one implementation is a candidate. Note where copies already disagree.

## Design before moving

Write a short design, in a document agents read, that gives:

- Each rule's single owner: the module, aggregate or service that decides it.
- The layers and their allowed dependency direction, with adapters for files, processes and network at the edges.
- How records are read and written: only through the owner's repository module.

Record the design choices that a reviewer could have made differently as decision records.

## Characterize, move, then settle

1. **Characterize.** Pin down what each copy does today through its public surface, including every input on which the copies give different answers. Assert both answers as they are.
2. **Ratchet the boundaries.** Encode the layer and ownership rules as guards keyed by each crossing (importer and imported), with a baseline compared with the PR base ([guards.md](guards.md#fix-the-repository-in-the-same-change)), so no new crossing appears during the migration.
3. **Move without changing behavior.** Migrate dependencies before their dependents. Move one rule into its owner per PR, make the other surfaces call it, and keep every characterization test green as it was.
4. **Settle each divergence separately.** In its own PR, choose the answer, write the decision record, update the characterization test into a regression test for the losing case, and get the ownership review below.
5. **Make it strict.** When an owner's crossings reach zero, empty its baseline.

Generate rather than copy: when another language or surface needs the owner's vocabulary (states, statuses), generate it from the owner and guard that the generated file is current.

**Keep verifiers independent.** Tests, verifiers and reviewers derive their expected answer from the requirement or a fresh observation of the target, never by calling the production owner. A check that asks the code under test for its expected answer agrees with it when both are wrong. A consumer may also enforce its own documented role constraint, or reject a target that changed since the decision; that is not a competing policy.

## Ownership review

Run this read-only review before designing a transition that changes authority, permissions, recovery, eligibility or publication, and independently before approving it.

1. Name the decision as a question about an effect, for example "may this actor replace this writer now?" Identify the authoritative evidence, the owner, the point where the effect happens, and the consumers.
2. Trace one allowed path and one refused or interrupted path from request to durable effect, through sibling callers outside the diff.
3. Compare equivalent inputs across consumers: hold the facts fixed and vary the entry point or role. Then vary one decisive fact (a missing receipt, a stale approval, a duplicate session) and record each consumer's action, refusal and next step. Look for a state where every participant says another must act.
4. Separate policy from evidence collection, transport, last-moment target checks and independent verification (above).
5. For each fork, cite both locations, a concrete input and the divergent effects, and name the owner to keep, the copy to delete and the smallest test that exercises both paths.

Return **PASS**, **CHANGES REQUIRED** or **INCONCLUSIVE** with the scope and evidence. Block approval for a new competing policy, a bypass or a missing safe transition, and require a regression test for the counterexample and a refusal case. Missing evidence makes the result inconclusive, never a pass.

## Decision records

Write a record whenever you choose between options a reviewer could reasonably have chosen differently: settling a divergence, placing a rule, bending the design to a constraint, accepting a tradeoff. Keep them in one folder with an index, numbered in order, and write each in the same PR as the change it governs.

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
<What changes, what it costs, what to watch. If it corrects an earlier record, say what was wrong.>
```

Records are append-only. To change a decision, write a new record and mark the old one superseded.
