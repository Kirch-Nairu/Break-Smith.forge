# Agensi Marketplace Listing — Kirion Break Smith

> **Publication Status:** PREPARED — NOT PUBLISHED. Final pricing, licensing, and publication require explicit approval by Engineer Kirch Ivan Balite.

---

## 1. Product Name

**Kirion Break Smith**  
*Kirion Engineering Arsenal*

## 2. Summary

**Break your software before production does.** A standalone, portable Agent Skill (`SKILL.md`) with a zero-dependency Python validator that turns software requirements and code changes into source-pinned failure hypotheses, isolated adversarial tests, minimal reproducible defect cases, and non-mutating engineering handoffs.

## 3. Full Description

Coding agents are good at making the happy path pass—and notoriously weak at proving where a system breaks under pressure. Ask a generic agent to "test edge cases" and you usually get vague checklists, unverified `PASS` claims, or silent edits to your application code.

**Kirion Break Smith** flips the engineering workflow around. Instead of rationalizing why an implementation works, Break Smith inspects your actual behavioral contract and source code, inverts the hidden assumptions behind critical invariants, constructs bounded negative tests for isolated fixtures, reproduces defects with exact commands and reliability ratings, and hands off actionable remediation evidence—without automatically mutating your application code or touching production systems.

Break Smith ships as a self-contained, portable Agent Skill (`break-smith/`) with zero required subscriptions, API keys, hosted backends, or companion frameworks. It includes a strict, standard-library-only Python 3.11+ mission validator (`scripts/validate_break_mission.py`) that enforces contract completeness, rejects duplicate JSON keys, blocks production execution claims, catches stale commit SHAs and fabricated `PASS` statuses, and renders safe Markdown engineering dossiers.

Part of the **Kirion Engineering Arsenal**—strictly separated from **Skill Smith** (mission engineering), **Nox** (independent review and acceptance), and **Inversion** (architectural assumption challenges). Use Break Smith completely on its own.

## 4. Six Concrete Capabilities

1. **Source-Pinned Target Reconstruction** — Pins repository identity, exact 40-character commit SHA (or explicit `UNVERIFIED`), behavioral contract, affected components, environment class, and authorized testing budget before designing a single test.
2. **Behavior-Driven Failure Hypothesis Generation** — Covers 13 engineering failure families (`INVALID_INPUTS`, `BOUNDARY_CONDITIONS`, `STATE_TRANSITION_FAILURES`, `CONCURRENCY`, `RACE_CONDITIONS`, `IDEMPOTENCY`, `DUPLICATE_PROCESSING`, `TRANSACTION_INTEGRITY`, `DEPENDENCY_FAILURES`, `RECOVERY_BEHAVIOR`, `REGRESSION_RISKS`, `AUTHORIZATION_BOUNDARIES`, and `DATA_CONSISTENCY`), selecting only families grounded in the target's actual behavior.
3. **Complete 9-Field Adversarial Test Specifications** — Every test defines target behavior, preconditions, controlled stimulus, execution procedure, expected result, discriminating failure oracle, evidence requirements, safety boundaries, and cleanup steps.
4. **Controlled Isolation & Automatic Planning-Only Fallback** — Refuses execution against `PRODUCTION`, `EXTERNAL_THIRD_PARTY`, or `UNKNOWN` targets, unverified revisions, or undeclared isolation; automatically falls back to `PLANNING_ONLY` or `BLOCKED` with zero fabricated execution claims.
5. **Reproducible Defect Evidence & Non-Mutating Writer Handoff** — Every confirmed finding includes unique ID, severity and rationale, affected component, matching source SHA, minimal reproduction commands/inputs/environment/reliability, expected vs. observed delta, sanitized evidence, impact, advisory remediation, and regression requirements—with `auto_mutation_performed: false` strictly enforced.
6. **Zero-Dependency Deterministic Validator & Safe Renderer** — Python 3.11+ stdlib CLI (`validate_break_mission.py`) rejects duplicate keys, oversized payloads, path traversal (`../`, `~/`, `%2e%2e`), prompt-injected authority strings, stale SHA receipts, and contradictory test/finding dispositions while rendering HTML-escaped Markdown dossiers.

## 5. Target Customer Profiles

- **Senior Backend & Full-Stack Engineers** shipping payment, ledger, inventory, auth, and workflow code who want coding agents to uncover race conditions, duplicate-processing flaws, and partial-write bugs before code review.
- **Tech Leads & Engineering Managers** standardizing reproducible defect reports and evidence discipline across AI-assisted pull requests without adopting a heavyweight hosted testing platform.
- **QA & Reliability Engineers** turning PR diffs and feature contracts into structured negative-test plans and regression handoffs for isolated test environments.
- **Indie SaaS Builders & Solo Developers** using coding agents who need a disciplined adversarial second pass before shipping high-impact changes.

## 6. Realistic Buyer Requests

- *"Before I open this PR for our checkout idempotency refactor, run Break Smith against `src/checkout_ledger.py` at the current commit in a local synthetic fixture and give me a validated defect dossier if anything breaks."*
- *"Review our tenant document API and construct an isolated adversarial test plan targeting cross-tenant authorization boundaries, state transitions, and partial rollback failures."*
- *"We don't have a staging database provisioned yet—use Break Smith in planning-only mode to map out the highest-risk failure hypotheses and negative-test specs for our settlement worker without running anything."*
- *"Validate this agent-generated Break Mission JSON to confirm every `FAIL` has deterministic reproduction steps, no `PASS` lacks a receipt, and no application files were auto-mutated."*

## 7. Complete Illustrative Demonstration

### Prompt to Your Coding Agent
> "Use Break Smith against our local synthetic checkout fixture (`src/checkout_ledger.py` at pinned commit `1111111111111111111111111111111111111111`). Verify idempotency on repeated keys and negative-quantity rejection. Do not modify application code."

### What Break Smith Produces
1. **Reconstructs Target & Scope**: Pins `LOCAL_SYNTHETIC`, `fixture_isolation_declared: true`, `max_cases: 10`, `max_duration_seconds: 60`, and prohibits modifying `src/checkout_ledger.py`.
2. **Generates Grounded Hypotheses**:
   - `H-IDEMP-01` (`IDEMPOTENCY`, `CRITICAL`): Replaying the same `idempotency_key` causes a second inventory decrement.
   - `H-INPUT-01` (`INVALID_INPUTS`, `HIGH`): Negative quantity submission must be rejected without mutating state (containment negative control).
   - `H-CONC-01` (`RACE_CONDITIONS`, `HIGH`): Concurrent checkout race on final unit (kept `PLANNED` / `NOT_RUN` for follow-up).
3. **Executes Isolated Probes & Records Exact Receipts**:
   - `TC-IDEMP-01` -> **`FAIL`**: Replaying `req-9001` produced `stock=4, ledger_count=2` (expected `stock=7, ledger_count=1`).
   - `TC-INPUT-01` -> **`PASS`**: Submitting `qty=-5` raised `ValueError('quantity must be positive')` with `stock=10, ledger_count=0` (clean containment—zero false positive).
   - `TC-CONC-01` -> **`NOT_RUN`**: Deferred cleanly with no fabricated receipt.
4. **Generates Finding `F-IDEMP-01` & Non-Mutating Handoff**: Includes deterministic reproduction command, exact impact, advisory remediation (atomic idempotency-key index returning prior receipt), and regression test assertions with `auto_mutation_performed: false`.
5. **Validates Contract deterministically**:
   ```bash
   python break-smith/scripts/validate_break_mission.py break-smith/examples/sample-break-mission.json --format markdown
   ```
   Exits `0` with explicit header: `STRUCTURAL VALIDATION ONLY — CALLER-REPORTED EVIDENCE — NOT INDEPENDENT ACCEPTANCE`.

## 8. Technical Requirements

- **Skill Usage (Guidance Mode):** Any AI coding agent or editor capable of loading standard `SKILL.md` Agent Skills. Zero runtime dependencies.
- **Mission Validator CLI (`scripts/validate_break_mission.py`):** Designed for cross-platform Python 3.11+ standard-library execution (Windows, macOS, Linux; verified on Python 3.13.5 / Windows 11). Zero `pip` packages, zero network access.

## 9. Compatibility Information

- Compatible with Agensi and standard Agent Skills (`SKILL.md` with YAML frontmatter matching directory name `break-smith`).
- Tested on Python 3.13.5 (Windows 11); written cleanly with Python 3.11+ standard-library typing (`from __future__ import annotations`, `pathlib`, `json`, `re`, `html`, `urllib.parse`, `datetime`).
- Standalone: requires no external services, API keys, MCP servers, or companion skills.

## 10. Permissions Declaration

- **Network Access:** None required (validator makes zero network calls).
- **Credentials / Secrets:** None required; Break Smith explicitly forbids using production credentials or retaining secrets/PII in evidence receipts.
- **Filesystem Writes:** Validator writes strictly to `stdout`/`stderr` and performs zero implicit filesystem writes. Break Smith guidance strictly prohibits automatic modification of customer application source files (`auto_mutation_performed: false`).
- **Execution Scope:** Any adversarial test execution is strictly opt-in, caller-authorized, and confined to isolated local/synthetic/approved test environments.

## 11. Known Limitations

- **Guidance vs. OS Enforcement:** A portable text skill and JSON validator cannot physically sandbox host processes, enforce OS/network firewalls, or independently prove that a caller-reported command actually ran. Operators and host environments remain responsible for isolation and authorization.
- **Structural Validation != Independent Acceptance:** A `0` exit from `validate_break_mission.py` verifies contract schema, safety gates, and internal consistency only; execution receipts remain `CALLER_REPORTED` until independently verified.
- **Benchmark Scope:** Development repository evaluation evidence (maintained outside the 12-file standalone buyer ZIP distribution) comes from deterministic synthetic qualification (`13/13` canonical failure families with paired seeded defects and clean negative controls, `PLANNING_ONLY` + `BLOCKED` safety fallbacks, and `19` malformed adversarial artifacts) plus a separate held-out synthetic protocol harness (`N=8`), not a live multi-model blinded human trial.
- **Licensing Status:** Commercial license terms remain pending final owner selection prior to publication (see `break-smith/LICENSE.txt`).

## 12. FAQ

**Q: Does Break Smith automatically edit or fix my codebase when it finds a bug?**  
No. Break Smith enforces `auto_mutation_performed: false`. It delivers minimal reproducible evidence and a regression handoff so your implementation writer (or you) applies the fix deliberately on a clean branch.

**Q: Do I need Kirion Skill Smith or any hosted subscription to use Break Smith?**  
No. Break Smith is 100% standalone, offline-capable, and zero-dependency.

**Q: Will Break Smith run destructive tests against my production API?**  
Break Smith's instructions and validator both prohibit `ISOLATED_EXECUTION` against `PRODUCTION`, `EXTERNAL_THIRD_PARTY`, or `UNKNOWN` environments, as well as unverified commit revisions or undeclared isolation—forcing `PLANNING_ONLY` or `BLOCKED` fallback. Always enforce real environment isolation in your host as well.

**Q: Does a valid mission JSON prove my software has no bugs?**  
No. Passing probes only confirm containment for the specific hypotheses tested inside the isolated fixture. Break Smith explicitly prohibits claims of universal bug absence or self-claimed independent acceptance.

## 13. Recommended Tags

`adversarial-testing`, `qa-engineering`, `bug-reproduction`, `failure-discovery`, `negative-testing`, `software-reliability`, `agent-skill`, `zero-dependency`, `python-stdlib`, `kirion-arsenal`

## 14. Suggested Pricing (For Engineer Consideration Only)

*Decision retained exclusively by Engineer Kirch Ivan Balite:*

| Tier Option | Suggested Price (USD) | Rationale |
|---|---:|---|
| **Individual / Solo Developer (Recommended Launch)** | **\$19 – \$29** one-time | Accessible impulse tier for standalone portable Agent Skills with deterministic stdlib validator and templates; aligns cleanly with Kirion Engineering Arsenal single-tool positioning. |
| **Team / Commercial Seat Pack (Optional Bundle Tier)** | **\$79 – \$119** one-time | For multi-developer teams standardizing Break Smith across repositories under a commercial team license. |
| **Kirion Arsenal Bundle (Future Cross-Product Option)** | Priced separately upon multi-product release | Pair independently with Skill Smith / Nox / Inversion once all products are owner-accepted and licensed. |

## Visual Assets Included

- [break-smith-logo-512x512.png](assets/break-smith-logo-512x512.png) — 512 × 512 product logo
- [break-smith-cover-1920x1080.png](assets/break-smith-cover-1920x1080.png) — 1920 × 1080 primary cover
- [break-smith-failure-discovery-1920x1080.png](assets/break-smith-failure-discovery-1920x1080.png) — 1920 × 1080 failure-discovery showcase
- [break-smith-evidence-reproduction-1920x1080.png](assets/break-smith-evidence-reproduction-1920x1080.png) — 1920 × 1080 evidence & reproduction showcase
