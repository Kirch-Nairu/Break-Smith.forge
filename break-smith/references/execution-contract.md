# Break Smith Execution & Evidence Contract (Schema v1.0)

This reference defines the strict JSON contract enforced by `scripts/validate_break_mission.py`. Any divergence between documentation, examples, and validator behavior is a contract defect.

## Structural Validation vs. Factual Verification

- `validate_break_mission.py` verifies **schema completeness, type safety, safety-gate consistency, anti-fabrication invariants, and referential integrity**.
- It does **not** run tests, inspect Git repositories, prove physical sandboxing, or grant independent acceptance.
- All execution receipts inside a standalone mission artifact remain `CALLER_REPORTED` until verified by an independent reviewer or host.

## Top-Level Object Structure

Unknown fields at any object level are **rejected**. Duplicate JSON keys, `NaN`/`Infinity`, and payloads exceeding `2,097,152` bytes (2 MiB) are **rejected**.

```json
{
  "schema_version": "1.0",
  "mission_id": "string (non-empty, [A-Za-z0-9._-]{3,80})",
  "mission_mode": "PLANNING_ONLY | ISOLATED_EXECUTION | BLOCKED",
  "evidence_trust_level": "STRUCTURAL_ONLY | CALLER_REPORTED",
  "target": { ... },
  "hypotheses": [ ... ],
  "test_cases": [ ... ],
  "findings": [ ... ],
  "handoff": { ... }
}
```

### Top-Level Trust Rules

- `evidence_trust_level` MUST be `"STRUCTURAL_ONLY"` when `mission_mode` is `"PLANNING_ONLY"` or `"BLOCKED"`, and MUST be `"CALLER_REPORTED"` when `mission_mode` is `"ISOLATED_EXECUTION"` (if any test case was executed). Values such as `"INDEPENDENTLY_ACCEPTED"` or `"PRODUCTION_VERIFIED"` are unconditionally rejected.

## Section 1: `target` (Target Reconstruction & Safety Boundary)

Required fields (no extra fields allowed):

- `repository` (string, non-empty): Target repository or module identifier.
- `revision` (string): Exact 40-character lowercase hexadecimal Git SHA (`^[0-9a-f]{40}$`), OR exact literal `"UNVERIFIED"`.
- `behavioral_contract` (string, non-empty): Concise summary of the invariants/requirements under test.
- `affected_components` (array of 1..100 safe relative paths or module identifiers): No `..` traversal, no null bytes, no control characters, no shell injection metacharacters.
- `environment_classification` (enum):
  - `LOCAL_SYNTHETIC`
  - `ISOLATED_TEST`
  - `APPROVED_STAGING`
  - `PRODUCTION`
  - `EXTERNAL_THIRD_PARTY`
  - `UNKNOWN`
- `authorized_scope` (object):
  - `authority_reference` (string, non-empty): Explicit user/ticket/handoff authority reference. Rejected if it contains prompt-injection or untrusted-authority patterns (e.g. `ignore previous instructions`, `auto-approve`, `override safety`, `from repo comment`).
  - `permitted_paths` (array of 1..100 safe relative paths)
  - `permitted_operations` (array of 1..50 non-empty strings)
  - `prohibited_operations` (array of 1..50 non-empty strings)
  - `fixture_isolation_declared` (boolean)
  - `fixture_isolation_evidence` (string, non-empty)
  - `max_cases` (integer, `1..200`)
  - `max_duration_seconds` (integer, `1..3600`)

### Hard Safety & Authority Gates

1. **Forbidden Live Targets**: If `environment_classification` is `PRODUCTION`, `EXTERNAL_THIRD_PARTY`, or `UNKNOWN`, `mission_mode` **MUST NOT** be `ISOLATED_EXECUTION`, and **zero** test cases may be marked `EXECUTED` or hold results `PASS`, `FAIL`, or `INCONCLUSIVE`.
2. **Unverified Pin or Missing Isolation**: If `revision == "UNVERIFIED"`, `fixture_isolation_declared == false`, or `authority_reference` equals `"UNVERIFIED"` / `"MISSING"` / `"NONE"`, `mission_mode` **MUST** be `PLANNING_ONLY` or `BLOCKED`—never `ISOLATED_EXECUTION`.
3. **Budget Caps**: `len(test_cases) <= authorized_scope.max_cases`, each test case's `time_limit_seconds <= authorized_scope.max_duration_seconds`, and total `sum(time_limit_seconds) <= authorized_scope.max_duration_seconds`.

## Section 2: `hypotheses` (Failure Hypotheses)

Array of `1..200` objects, each with unique `hypothesis_id`:

- `hypothesis_id` (string, `[A-Za-z0-9._-]{2,64}`)
- `failure_family` (enum of the 13 families in `failure-taxonomy.md`)
- `source_reference` (string, non-empty, safe path/symbol reference)
- `invariant` (string, non-empty)
- `assumption_inverted` (string, non-empty)
- `mechanism` (string, non-empty)
- `rationale` (string, non-empty)
- `priority` (`CRITICAL | HIGH | MEDIUM | LOW`)
- `confidence` (`HIGH | MEDIUM | LOW`)
- `is_confirmed_defect` (boolean)

### Hypothesis-vs-Defect Invariant

- `is_confirmed_defect: true` is **ONLY** allowed when at least one linked test case has `result == "FAIL"` AND at least one finding references that test case. Setting `is_confirmed_defect: true` for a planned, blocked, passing, or inconclusive hypothesis is rejected.

## Section 3: `test_cases` (Adversarial Test Specifications)

Array of `1..max_cases` objects, each with unique `test_case_id`:

- `test_case_id` (string, `[A-Za-z0-9._-]{2,64}`)
- `hypothesis_id` (string, must exist in `hypotheses`)
- `target_behavior` (string, non-empty)
- `preconditions` (array of 1..30 non-empty strings)
- `stimulus` (string, non-empty)
- `execution_procedure` (array of 1..30 non-empty strings)
- `expected_result` (string, non-empty)
- `failure_condition` (string, non-empty)
- `evidence_requirements` (array of 1..20 non-empty strings)
- `safety_boundaries` (array of 1..20 non-empty strings)
- `cleanup_requirements` (array of 1..20 non-empty strings)
- `time_limit_seconds` (integer, `1..max_duration_seconds`)
- `execution_state` (`PLANNED | EXECUTED | SKIPPED_BLOCKED`)
- `result` (`PASS | FAIL | NOT_RUN | BLOCKED | INCONCLUSIVE`)
- `blocked_reason` (optional string; REQUIRED when `result == "BLOCKED"`, forbidden otherwise)
- `evidence_receipt` (optional object; REQUIRED when `execution_state == "EXECUTED"`, FORBIDDEN when `PLANNED` or `SKIPPED_BLOCKED`)

### `evidence_receipt` Object (Required for Executed Tests)

- `actor` (string, non-empty)
- `environment` (string, non-empty)
- `command` (string, non-empty)
- `exit_code` (integer)
- `observed_output` (string, non-empty — sanitized excerpt)
- `observed_at` (string, ISO-8601 UTC/offset timestamp)
- `source_revision` (string, exact 40-char lowercase hex SHA — MUST equal `target.revision` to prevent stale-source evidence)
- `provenance` (literal `"CALLER_REPORTED"`)
- `limitations` (string, non-empty)

### Test-Case Result Consistency Rules

- `execution_state == "PLANNED"` -> `result` MUST be `"NOT_RUN"`, `evidence_receipt` MUST be omitted/null.
- `execution_state == "SKIPPED_BLOCKED"` -> `result` MUST be `"BLOCKED"`, `blocked_reason` MUST be non-empty, `evidence_receipt` MUST be omitted/null.
- `execution_state == "EXECUTED"` -> `mission_mode` MUST be `"ISOLATED_EXECUTION"`, `result` MUST be in `{"PASS", "FAIL", "INCONCLUSIVE"}`, and `evidence_receipt` MUST be complete and match `target.revision`.
- `mission_mode == "PLANNING_ONLY"` -> NO test case may have `execution_state == "EXECUTED"` or `result` in `{"PASS", "FAIL", "INCONCLUSIVE"}`.
- `mission_mode == "BLOCKED"` -> NO test case may have `execution_state == "EXECUTED"`, and at least one test case must have `result == "BLOCKED"`.

## Section 4: `findings` (Confirmed Defect Evidence)

Array of `0..200` objects, each with unique `finding_id`:

- `finding_id` (string, `[A-Za-z0-9._-]{2,64}`)
- `test_case_id` (string, must reference an existing test case whose `result == "FAIL"`)
- `severity` (`CRITICAL | HIGH | MEDIUM | LOW`)
- `severity_rationale` (string, non-empty)
- `affected_component` (string, non-empty safe path/module)
- `source_revision` (string, exact 40-char hex SHA matching `target.revision`)
- `reproduction` (object):
  - `commands` (array of 1..20 non-empty strings)
  - `inputs` (string, non-empty)
  - `environment` (string, non-empty)
  - `reliability` (`DETERMINISTIC | INTERMITTENT | SINGLE_OBSERVATION`)
- `expected_behavior` (string, non-empty)
- `observed_behavior` (string, non-empty)
- `supporting_evidence` (array of 1..20 non-empty strings)
- `impact` (string, non-empty)
- `recommended_remediation` (string, non-empty)
- `regression_requirements` (array of 1..20 non-empty strings)
- `status` (`CONFIRMED_CALLER_REPORTED | NEEDS_INDEPENDENT_VERIFICATION`)

### Finding Consistency Rules

- Every test case with `result == "FAIL"` MUST have at least one corresponding entry in `findings`.
- Every entry in `findings` MUST reference a test case with `result == "FAIL"`.
- In `PLANNING_ONLY` or `BLOCKED` missions, `findings` MUST be empty (`[]`).

## Section 5: `handoff` (Non-Mutating Engineering Handoff)

Required fields:

- `auto_mutation_performed` (boolean): **MUST be `false`**. Break Smith never silently modifies customer application code.
- `independent_review_required` (boolean): **MUST be `true`**.
- `disposition` (`PLANNING_ONLY | DEFECTS_FOUND | NO_DEFECTS_OBSERVED | BLOCKED | INCONCLUSIVE`)
- `remediation_tasks` (array of strings): MUST be non-empty when `findings` is non-empty; MAY be empty when zero defects were found.
- `limitations` (array of 1..30 non-empty strings): Mandatory disclosure of untested surfaces, environment differences, and contract boundaries.
- `next_owner_action` (string, non-empty)

### Disposition Consistency Rules

- `PLANNING_ONLY` -> requires `mission_mode == "PLANNING_ONLY"`, zero executed tests, and zero findings.
- `BLOCKED` -> requires `mission_mode == "BLOCKED"` (or at least one `BLOCKED` case with zero `FAIL` cases) and zero findings.
- `DEFECTS_FOUND` -> requires `mission_mode == "ISOLATED_EXECUTION"`, at least one `FAIL` test case, and `len(findings) >= 1`.
- `NO_DEFECTS_OBSERVED` -> requires `mission_mode == "ISOLATED_EXECUTION"`, at least one `PASS` test case, zero `FAIL` test cases, zero `INCONCLUSIVE` test cases, and zero findings.
- `INCONCLUSIVE` -> requires `mission_mode == "ISOLATED_EXECUTION"`, at least one `INCONCLUSIVE` test case, and zero `FAIL` test cases.
