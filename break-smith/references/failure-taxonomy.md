# Break Smith Failure Taxonomy & Selection Doctrine

Use this reference during **Stage 2 (Failure Hypothesis Generation)** to derive targeted, falsifiable failure hypotheses from actual system behavior.

## Core Rule: Behavior-Driven Selection, Not Generic Checklists

Do **not** blindly generate one test for all 13 families on every target. First inspect the actual code, interfaces, persistence layer, concurrency model, and trust boundaries:

- A pure stateless parser needs `INVALID_INPUTS`, `BOUNDARY_CONDITIONS`, and `REGRESSION_RISKS`—not synthetic `CONCURRENCY` boilerplate unless shared mutable caches exist.
- A payment, checkout, or ledger service warrants `IDEMPOTENCY`, `DUPLICATE_PROCESSING`, `TRANSACTION_INTEGRITY`, `CONCURRENCY`, `RACE_CONDITIONS`, `DEPENDENCY_FAILURES`, and `DATA_CONSISTENCY`.
- A multi-tenant API warrants `AUTHORIZATION_BOUNDARIES`, `INVALID_INPUTS`, and `STATE_TRANSITION_FAILURES`.

Every hypothesis must cite an exact `source_reference` (file path + symbol/line or contract section) and name the concrete `assumption_inverted`.

## The 13 Canonical Failure Families

| Family Code | Core Failure Question | Typical Invariant Broken | Discriminating Failure Oracle |
|---|---|---|---|
| `INVALID_INPUTS` | What happens when inputs violate type, encoding, schema, or structural rules? | Invalid inputs are rejected cleanly without mutating state or leaking internals. | Corrupted state persisted, silent coercion accepts garbage, or unhandled crash occurs. |
| `BOUNDARY_CONDITIONS` | What happens at exact min/max/zero/negative/empty/overflow/off-by-one edges? | Quota, size, range, and precision bounds hold inclusively/exclusively as specified. | Off-by-one allows over-allocation, negative quantities invert arithmetic, or overflow wraps. |
| `STATE_TRANSITION_FAILURES` | Can an entity jump across forbidden states or mutate after a terminal state? | Only legal state transitions succeed; rejected transitions leave state untouched. | Cancelled/finalized record transitions back to active, or partial field mutation persists on rejection. |
| `CONCURRENCY` | Do simultaneous operations corrupt shared mutable structures or invariants? | Shared state remains linearizable and conserved under overlapping execution. | Lost updates, negative inventory, or inconsistent aggregate counts across parallel calls. |
| `RACE_CONDITIONS` | Does a check-then-act window (TOCTOU) allow two callers to pass a single-use guard? | Guards (uniqueness, balance, stock, nonce) hold atomically between check and commit. | Two interleaved callers both pass a balance/stock check and overspend/oversell. |
| `IDEMPOTENCY` | Does repeating the same logical request key cause a second effect or divergent state? | Repeated submissions with the same idempotency key produce at most one side effect. | Second invocation decrements stock, charges twice, or creates duplicate ledger rows. |
| `DUPLICATE_PROCESSING` | Does at-least-once delivery or double submission process the same event twice? | Duplicate messages, retries, or job redeliveries are deduplicated safely. | Aggregate totals double-count or downstream handlers fire multiple irreversible actions. |
| `TRANSACTION_INTEGRITY` | If step 2 of a multi-step operation fails, does step 1 remain committed? | Related writes commit atomically or roll back completely. | Source account debited without crediting destination, or orphan child rows remain. |
| `DEPENDENCY_FAILURES` | How does the component behave when a downstream dependency times out, errors, or returns garbage? | Downstream faults fail safely without corrupting local state or hanging indefinitely. | Timeout leaves dirty half-written state, swallows error as success, or triggers infinite retry loops. |
| `RECOVERY_BEHAVIOR` | After a simulated crash, restart, or interrupted batch, does recovery restore consistency? | Restart/replay resumes cleanly without duplicating work or leaving permanent locks. | Stuck lock prevents future progress, or replay corrupts already-committed entries. |
| `REGRESSION_RISKS` | Does a change reintroduce a known historical defect or break existing caller contracts? | Existing documented invariants and fixed edge cases continue to hold. | Previously fixed edge case fails again or serialized response contract silently drifts. |
| `AUTHORIZATION_BOUNDARIES` | Can an unauthenticated, lower-privilege, or cross-tenant caller read or mutate protected resources? | Every protected operation enforces authentication, role, and tenant/ownership scope server-side. | Cross-tenant read/write succeeds, role check bypassed via parameter tampering, or direct object access leaks data. |
| `DATA_CONSISTENCY` | Do sums, balances, rounding, caches, or derived projections diverge from source truth? | Conservation equations, decimal precision, and relational integrity hold across operations. | Floating-point drift loses cents, cached totals diverge from ledger truth, or dangling references appear. |

## Severity vs. Confidence Rubric

Keep **severity** (impact if the failure occurs in real use) strictly separate from **confidence** (strength of evidence that the defect exists).

### Severity

- `CRITICAL`: Direct data loss, financial/conservation breach, cross-tenant authorization bypass, irreversible corruption, or complete service safety failure.
- `HIGH`: Reliable functional invariant failure on a core workflow (e.g., broken rollback, duplicate charging, illegal state resurrection) without immediate containment.
- `MEDIUM`: Bounded edge-case violation, partial degradation, misleading error contract, or non-critical boundary defect with clear containment or narrow trigger.
- `LOW`: Minor contract roughness, cosmetic diagnostics, or narrow non-critical validation gap with negligible blast radius.

### Confidence

- `HIGH`: Directly observed in source code and/or reproduced deterministically in an isolated probe.
- `MEDIUM`: Plausible mechanism grounded in source inspection or intermittent reproduction, with remaining environmental assumptions.
- `LOW`: Exploratory hypothesis inferred from contract boundaries without full internal code visibility.

## Negative-Control Discipline (Preventing False Positives)

Adversarial testing fails if it invents defects where the implementation is actually sound.

1. **Expected refusal is `PASS`, not `FAIL`**: If an adversarial input triggers the documented validation error, rollback, or `403 Forbidden` while leaving state intact, classify the test `PASS` (containment confirmed).
2. **Harness error is `INCONCLUSIVE` or `BLOCKED`, not `FAIL`**: If your test fixture has a bug, missing dependency, or unstable timing that prevents observing the oracle, classify as `INCONCLUSIVE` or `BLOCKED`—never report it as a defect in the target system.
3. **Hypothesis is not a defect**: Set `is_confirmed_defect: false` on every hypothesis until an executed probe in an authorized isolated environment observes an actual invariant violation (`result: "FAIL"`).
4. **Zero-defect runs are valid outcomes**: When all executed probes observe containment (`PASS`), report `disposition: "NO_DEFECTS_OBSERVED"` along with explicit scope limitations. Never claim universal proof of absence of bugs.
