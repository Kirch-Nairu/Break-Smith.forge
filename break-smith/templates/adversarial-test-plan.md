# Adversarial Test Plan

> **Governance Notice:** This plan defines bounded adversarial tests for an authorized isolated environment. A test plan does **not** grant execution permission, prove containment, or imply independent acceptance.

## 1. Target Reconstruction

- **Mission ID:** `<mission-id>`
- **Mission Mode:** `PLANNING_ONLY` | `ISOLATED_EXECUTION` | `BLOCKED`
- **Repository:** `<org/repo or module>`
- **Source Revision:** `<exact 40-char lowercase SHA or UNVERIFIED>`
- **Behavioral Contract:** `<summary of required invariants>`
- **Affected Components:**
  - `<path/to/component>`
- **Environment Classification:** `LOCAL_SYNTHETIC` | `ISOLATED_TEST` | `APPROVED_STAGING` | `PRODUCTION` | `EXTERNAL_THIRD_PARTY` | `UNKNOWN`

## 2. Authorized Scope & Safety Boundaries

- **Authority Reference:** `<explicit user request, issue, or approved handoff>`
- **Permitted Paths:** `<relative paths in scope>`
- **Permitted Operations:** `<allowed local test commands/actions>`
- **Prohibited Operations:** `<production access, external calls, application source mutations, destructive resets>`
- **Fixture Isolation Declared:** `true` | `false`
- **Fixture Isolation Evidence:** `<in-memory fixture, disposable temp dir, ephemeral local DB>`
- **Resource Caps:** `max_cases: <N>`, `max_duration_seconds: <S>`

## 3. Prioritized Failure Hypotheses

| Hypothesis ID | Failure Family | Source Reference | Invariant | Assumption Inverted | Mechanism | Rationale | Priority | Confidence | Confirmed? |
|---|---|---|---|---|---|---|---|---|---|
| `H-01` | `<FAMILY>` | `<file:symbol>` | `<invariant>` | `<inverted assumption>` | `<failure mechanism>` | `<why this matters>` | `HIGH` | `MEDIUM` | `false` |

## 4. Adversarial Test Specifications

### Case `<TC-01>` (Linked to `<H-01>`)

- **Target Behavior:** `<exact contract behavior under test>`
- **Preconditions:**
  - `<fixture seed / required state>`
- **Input or Controlled Stimulus:** `<exact payload, interleaving, or stubbed fault>`
- **Execution Procedure:**
  1. `<deterministic step 1>`
  2. `<deterministic step 2>`
- **Expected Result:** `<safe behavior or intentional refusal required by contract>`
- **Failure Condition (Oracle):** `<concrete observable state proving invariant violation>`
- **Evidence Requirements:**
  - `<exit code, sanitized stdout/stderr, state snapshot>`
- **Safety Boundaries:**
  - `<isolation boundary, time limit, abort triggers>`
- **Cleanup Requirements:**
  - `<exact teardown / fixture reset>`
- **Time Limit (s):** `<integer <= max_duration_seconds>`
- **Execution State:** `PLANNED` | `EXECUTED` | `SKIPPED_BLOCKED`
- **Result:** `NOT_RUN` | `PASS` | `FAIL` | `BLOCKED` | `INCONCLUSIVE`
- **Blocked Reason (required only if `BLOCKED`):** `<missing prerequisite>`
