---
name: decision-ownership-review
description: Review a change or this repository for more than one implementation of the same policy, especially authority, permissions, lifecycle, recovery, eligibility and publication decisions. Use before designing such a transition and, independently, before approving it.
---

<!-- Installed by repo-hardening at .agent/skills/decision-ownership-review/SKILL.md. Replace the
{{...}} with this repository's facts, then delete this comment. -->

# Decision ownership review

Read-only. Review behavior, not textual similarity. Each rule in this repository has one owner ({{where the design names the owners, e.g. a design doc or architecture skill}}); every other surface asks that owner. For a change, inspect its callers and sibling paths outside the diff; for a repository audit, state the areas sampled and the gaps.

1. Name the decision as a question about an effect, for example **may this actor replace this writer now?** Identify the authoritative evidence, the owner, the point where the effect happens and the consumers. Trace one allowed path and one refused or interrupted path from request to durable effect.
2. Search by effect, not by symbol: follow competing entry points, error messages, record readers and writers, background jobs, retries, upgrade paths and instructions. Include refusals: a caller that vetoes a legal transition on its own can strand work just as a permissive caller can bypass a gate.
3. Compare equivalent inputs across consumers. Hold the facts fixed and vary the role, location or entry point. Then vary one decisive fact (a missing receipt, a stale approval, a duplicate session, a partial write) and record each consumer's action, refusal and next step. Look for a reachable state where every participant says another must act.
4. Separate policy from evidence collection, transport, last-moment target checks and independent verification. A consumer may reject a target that changed, or enforce a documented constraint of its own role; it must not reinterpret unchanged authority. Do not make a test or verifier call the production decision for its expected answer.
5. For each fork, cite both locations, a concrete input and the divergent effects. Name the owner to keep, the copy to delete, how callers migrate, and the smallest test that exercises both paths.

## Verdict

Return **PASS**, **CHANGES REQUIRED** or **INCONCLUSIVE**, with the scope and evidence, and put it in the PR. Block approval for a new or widened competing policy, a bypass, a contradictory hold or a missing safe transition; require a regression test for the counterexample and a refusal case. If an owner or a reachable path cannot be established, the verdict is inconclusive and names the missing evidence. Separate existing debt from what the change introduces.

A decision a reviewer could reasonably have made differently gets a record in [the decision records]({{path to the decision-record folder, e.g. ../../../docs/decisions/README.md}}).
