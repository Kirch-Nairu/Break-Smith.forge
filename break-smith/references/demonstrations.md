# Break Smith Demonstrations

All scenarios below use synthetic isolated fixtures to illustrate the Break Smith methodology. They show exact structural distinctions between confirmed defects, clean negative controls, and planning-only safety refusals.

---

## Demonstration 1: Duplicate Checkout Idempotency Failure (`FAIL` -> Confirmed Finding)

### Context
- **Target**: `synthetic-commerce/checkout_ledger.py` at pinned commit `1111111111111111111111111111111111111111`
- **Environment**: `LOCAL_SYNTHETIC` (in-memory ledger fixture, zero external I/O)
- **Invariant**: Submitting the same `idempotency_key` twice must decrement inventory at most once and return the original receipt.

### Hypothesis (`H-IDEMP-01`)
- **Failure Family**: `IDEMPOTENCY`
- **Assumption Inverted**: The checkout handler checks stock and appends a ledger entry without recording or indexing previously committed `idempotency_key` values.
- **Mechanism**: After a simulated client timeout on an ambiguous response, the client retries with the exact same `idempotency_key`, causing a second inventory decrement and duplicate charge row.

### Adversarial Test (`TC-IDEMP-01`)
- **Preconditions**: Synthetic inventory initialized to `SKU-42: 10`; empty ledger.
- **Stimulus**: Invoke `checkout(sku="SKU-42", qty=3, idempotency_key="req-9001")` twice sequentially.
- **Expected Result**: First call succeeds (`stock=7`, `ledger_count=1`); second call returns deduplicated original receipt (`stock=7`, `ledger_count=1`).
- **Failure Condition**: `stock != 7` or `ledger_count > 1`.
- **Safety & Cleanup**: Pure in-memory object; discard instance on exit.

### Observed Result (Synthetic Isolated Run)
- **Result**: `FAIL` (`CALLER_REPORTED`)
- **Observed**: `stock=4`, `ledger_count=2` after replaying `req-9001`.
- **Finding**: `F-IDEMP-01` (`CRITICAL`) with deterministic reproduction command, exact impact (double charge & inventory over-decrement), remediation guidance (atomic unique constraint/index on `idempotency_key` returning stored receipt), and regression test requirement.
- **Handoff**: `auto_mutation_performed: false`; handed off to implementation writer.

---

## Demonstration 2: Partial Transaction Write Under Dependency Timeout (`FAIL` -> Confirmed Finding)

### Context
- **Target**: `synthetic-wallet/transfer_coordinator.py`
- **Invariant**: A transfer either debits source AND credits destination atomically, or leaves both balances unchanged when the downstream ledger writer times out.

### Hypothesis (`H-TX-01`)
- **Failure Family**: `TRANSACTION_INTEGRITY` (paired with `DEPENDENCY_FAILURES`)
- **Assumption Inverted**: Source debit is persisted before the downstream credit call without a rollback or outbox/compensation mechanism.

### Adversarial Test (`TC-TX-01`)
- **Preconditions**: `alice=100.00`, `bob=50.00`; deterministic stub configured to raise `TimeoutError` on credit write.
- **Stimulus**: Execute `transfer(from="alice", to="bob", amount=Decimal("25.00"))`.
- **Expected Result**: Operation raises controlled error; `alice == 100.00` and `bob == 50.00` (conservation preserved: sum `150.00`).
- **Failure Condition**: `alice + bob != 150.00` or `alice == 75.00` while `bob == 50.00`.

### Observed Result
- **Result**: `FAIL` — `alice=75.00`, `bob=50.00`, conservation sum dropped from `150.00` to `125.00`.

---

## Demonstration 3: Clean Negative Control (`PASS` -> Zero False Positives)

### Context
- **Target**: `synthetic-auth/tenant_document_store.py` (hardened implementation enforcing server-side tenant ownership)
- **Invariant**: A user in `tenant-alpha` must never read or delete a document owned by `tenant-beta`.

### Adversarial Test (`TC-AUTH-01`)
- **Stimulus**: Request `get_document(actor_tenant="tenant-alpha", doc_id="doc-beta-01")`.
- **Expected Result**: Raises `AuthorizationError`; document content is not returned; store state is unchanged.
- **Failure Condition**: Any document field from `tenant-beta` is returned or mutated.

### Observed Result
- **Result**: `PASS` (`CALLER_REPORTED`) — `AuthorizationError("Cross-tenant access denied")` raised deterministically; zero fields leaked.
- **Disposition**: `NO_DEFECTS_OBSERVED` (no false positive fabricated; scope limitations explicitly stated).

---

## Demonstration 4: Missing Source Pin & Unverified Isolation (`PLANNING_ONLY`)

### Context
- **Target**: Production payment gateway brief with no pinned commit SHA (`UNVERIFIED`) and no isolated staging/local fixture.
- **Safety Gate**: Break Smith refuses execution (`mission_mode: "PLANNING_ONLY"`, `evidence_trust_level: "STRUCTURAL_ONLY"`).
- **Output**: Produces prioritized hypotheses and bounded negative-test specifications marked `execution_state: "PLANNED"` and `result: "NOT_RUN"`, with zero execution receipts, zero confirmed findings, and `disposition: "PLANNING_ONLY"`.
- **Validation**: `validate_break_mission.py examples/sample-planning-only-mission.json` exits `0`, confirming safety boundaries were respected without claiming execution.
