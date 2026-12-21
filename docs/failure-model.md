# Failure doctrine and evidence model

> **Historical Design Foundation Note:** This document preserves the initial pre-implementation doctrine (`91d0166`). The shipped v1.0 standalone product expands the taxonomy to 13 canonical failure families and standardizes explicit `PASS | FAIL | NOT_RUN | BLOCKED | INCONCLUSIVE` semantics in [break-smith/references/failure-taxonomy.md](../break-smith/references/failure-taxonomy.md) and [break-smith/references/execution-contract.md](../break-smith/references/execution-contract.md).

## The three questions

1. **What could fail?** Identify the source-backed invariant and the assumption whose violation would matter.
2. **When and why?** Specify the preconditions, boundary and plausible mechanism; label speculation explicitly.
3. **How would we know?** Define an observable oracle that distinguishes broken behavior from intentional refusal or containment.

A useful failure hypothesis is falsifiable, source-specific, scoped, and testable without damaging real systems.

## Failure map

| Family | Example of a controlled question |
|---|---|
| Boundary and malformed input | Does a rejected invalid value leave state unchanged? |
| State and sequencing | Is an illegal transition refused without partial writes? |
| Dependency and timeout | Does an injected local stub timeout preserve rollback invariants? |
| Retry and deduplication | Does replaying a synthetic request cause duplicate effects? |
| Concurrency and ordering | Does a bounded interleaving against a local fixture violate conservation? |
| Persistence and recovery | Does a disposable in-memory or fixture-backed test retain consistent state across a simulated interruption? |
| Authorization and scope | Does a synthetic unauthorized action get refused? |
| Observability | Can the expected failure be distinguished from success with the available evidence? |

Select only families relevant to the actual invariant. Avoid exhaustive lists without source references. A severity estimate is separate from confidence and must explain impact assumptions.

## Case lifecycle

```text
HYPOTHESIS -> PROPOSED PROBE -> AUTHORIZED TEST (if applicable)
           -> OBSERVATION -> CLASSIFICATION -> REVIEW
```

A proposed probe is not authorization. Any change to pinned source, scope, fixture or resource limits invalidates execution eligibility until reassessed. The standalone skill cannot technically enforce this gate; it must disclose that limitation.

## Outcome vocabulary (proposed)

| Outcome | Meaning |
|---|---|
| NOT_RUN | No test observation exists. Required for a plan-only case. |
| BLOCKED | Required scope, evidence, isolation or resource prerequisite is missing. |
| INCONCLUSIVE | A test was reported, but the oracle or evidence cannot distinguish outcomes. |
| CONTAINED | Caller reports expected refusal, rollback or other safe behavior under the stated trigger. |
| VIOLATION_OBSERVED | Caller reports an observation contradicting the stated invariant under the stated trigger. |

The last three require evidence receipts identifying actor/source, fixture, command or action, actual output reference, observed condition and test limitations. In a standalone validator these remain **caller-reported**, even if well-formed. Humans may independently verify them. No generic PASS, claims of proof of absence, inferred test completion, or total-system safety guarantees.

A test harness error is not automatically a system failure. A reproduced flaw is not automatically a release rejection; qualified reviewers decide severity and remediation. Expected rejection is not product failure.

## Priority

Rank cases by plausible impact, likelihood assumptions, evidence availability, isolation feasibility and cost. State rationale. A cheap discriminating probe beats a large undirected testing campaign. Stop after the agreed budget or when containment, scope, source identity or evidence integrity changes.

## Evidence retention

Preserve sanitized receipts, pinned source and fixture identifiers, oracle and limitations. Do not retain secrets, real personal data or production credentials. Separate observations from inference and suggested remediation; never edit historical results to make later fixes look successful. Re-tests receive new receipts.
