# Defect Evidence Record

> **Evidence Provenance:** `CALLER_REPORTED` (unless independently reproduced and signed off by a separate reviewer). Structural completeness does not constitute release acceptance.

## Finding `<F-01>`

- **Linked Test Case:** `<TC-01>` (Result: `FAIL`)
- **Status:** `CONFIRMED_CALLER_REPORTED` | `NEEDS_INDEPENDENT_VERIFICATION`
- **Severity:** `CRITICAL` | `HIGH` | `MEDIUM` | `LOW`
- **Severity Rationale:** `<blast radius, reversibility, and affected invariant>`
- **Affected Component:** `<path/to/component>`
- **Source Revision:** `<exact 40-char lowercase SHA matching target>`

## Minimal Reproduction Procedure

- **Environment:** `<OS, runtime version, isolated fixture description>`
- **Inputs / Stimulus:** `<exact minimal payload or sequence>`
- **Reliability:** `DETERMINISTIC` | `INTERMITTENT` | `SINGLE_OBSERVATION`
- **Exact Commands:**
  ```bash
  <exact reproducible command>
  ```

## Expected vs. Observed Behavior

- **Expected Behavior:** `<contract-compliant result or containment>`
- **Observed Behavior:** `<actual violating state/output>`

## Supporting Evidence (Sanitized)

- `<exit code, sanitized output excerpt, or persisted state delta — zero secrets or PII>`

## Impact

- `<concrete operational, financial, security, or data-integrity consequence>`

## Recommended Remediation (Advisory Only)

- `<root-cause fix guidance; do NOT apply automatically from Break Smith>`

## Regression Requirements

- `<specific positive, negative, and replay/edge assertions required after repair>`
