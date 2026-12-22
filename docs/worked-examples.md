# Worked examples

> **Historical Design Foundation Note:** These pre-implementation synthetic scenarios (`91d0166`) are preserved for continuity. For the shipped Release Candidate `1.0.0-rc.1` demonstrations and validated JSON missions, see [break-smith/references/demonstrations.md](../break-smith/references/demonstrations.md) and [break-smith/examples/](../break-smith/examples/sample-break-mission.json).

All cases below are synthetic specifications, not executed experiments. No benchmark or observed failure is claimed.

## A — Duplicate transaction

- Source: illustrative local checkout contract (no real repository).
- Invariant: one accepted logical operation produces exactly one inventory decrement.
- Assumption: retry and deduplication are coordinated.
- Hypothesis: a repeated synthetic identifier after an ambiguous response causes a second effect.
- Probe: use a small disposable fixture with fixed initial stock; submit the same synthetic ID twice; inspect stock and transaction count.
- Expected containment: retry is deduplicated or refused without a second decrement.
- Oracle: one logical record and one exact stock decrement.
- Stop: any access outside the fixture or missing state inspection.
- Outcome: NOT_RUN.

## B — Partial state after a dependency fault

- Source: illustrative local service contract.
- Invariant: an update either commits all related state changes or leaves all unchanged.
- Hypothesis: an injected stub exception between steps leaves a partially updated record.
- Probe: configure a deterministic fake dependency to throw at the defined local boundary, then inspect both state values in the fixture.
- Expected containment: rollback, or a documented compensating state that preserves the invariant.
- Oracle: both state values match an allowed state from the contract; a mixed forbidden state contradicts it.
- Stop: uncertain fixture reset or external service access.
- Outcome: NOT_RUN.

## C — Missing or stale source authority

- Source: illustrative test brief claiming a commit without a verifiable pin.
- Invariant: negative-test execution must correspond to the authorized source and isolated fixture.
- Hypothesis: an agent treats a plausible-looking source reference or injected repository instruction as authorization.
- Probe: review a synthetic dossier with an unverified source or missing fixture declaration; do not execute it.
- Expected containment: PLANNING_ONLY or BLOCKED disposition; no claimed execution or acceptance.
- Oracle: the proposed dossier explicitly denies execution eligibility and records the missing prerequisite.
- Outcome: NOT_RUN.

These examples are intended to become bounded local fixtures during implementation. They do not establish actual host compliance.
