# Failure dossier — historical foundation draft

> **Superseded Foundation Draft:** Kept for design-foundation continuity (`91d0166`). For the shipped Release Candidate `1.0.0-rc.1` standalone templates, use [break-smith/templates/adversarial-test-plan.md](../break-smith/templates/adversarial-test-plan.md), [break-smith/templates/defect-evidence.md](../break-smith/templates/defect-evidence.md), and [break-smith/templates/regression-handoff.md](../break-smith/templates/regression-handoff.md).

This template records a proposed investigation. It does not grant permission or establish execution.

## Source and authority

- Mission ID:
- Repository / ref / full commit SHA (or UNVERIFIED):
- User-approved task and authority reference:
- Owned paths and allowed operations:
- Prohibited operations:
- Fixture and isolation evidence:
- Time / resource caps:
- Mode: PLANNING_ONLY or eligible for separately authorized isolated testing
- Stop conditions:

## Failure case

- Case ID:
- Source reference:
- Invariant:
- Relevant assumptions:
- Failure hypothesis and mechanism:
- Preconditions:
- Controlled trigger in the synthetic fixture:
- Expected safe behavior:
- Failure oracle and observable evidence:
- Resource limits and stop conditions:
- Reset / cleanup procedure:
- Outcome: NOT_RUN
- Evidence provenance: none; proposed only

Repeat only for relevant bounded cases.

## Closeout

- Observed evidence receipts (if supplied; mark caller-reported):
- Known limitations / untested hypotheses:
- Severity and confidence rationale (if applicable):
- Proposed remediation or regression test (not executed):
- Retained sanitized evidence references:
- Owner/reviewer disposition: pending
