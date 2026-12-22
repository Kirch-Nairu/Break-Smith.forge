# Agensi Marketplace Listing — Kirion Break Smith

> **Publication Status:** PREPARED — NOT PUBLISHED. Commercial EULA is activated in `break-smith/LICENSE.txt`; independent acceptance, PR #2 merge, and Agensi publication require explicit approval by Engineer Kirch Ivan Balite.

---

## 1. Product Name

**Kirion Break Smith**  
*Kirion Engineering Arsenal*

## 2. Summary

**Break your software before production does.** A standalone, portable Agent Skill (`SKILL.md`) with a zero-dependency Python validator that turns software requirements and code changes into source-pinned failure hypotheses, isolated adversarial tests, minimal reproducible defect cases, and actionable, non-mutating engineering evidence.

## 3. Full Description

**Break your software before production does.**

Most coding agents are great at getting the happy path to pass—and unreliable at finding the exact conditions under which a change fails under real-world pressure. Ask a generic agent to "test edge cases" and you typically get repetitive checklists, unverified `PASS` assertions, or unrequested edits to your source code.

**Kirion Break Smith** applies an adversarial testing and failure-discovery workflow to your codebase. Starting from your actual behavioral contract and pinned source revision, Break Smith inverts hidden invariants, constructs bounded negative tests for isolated fixtures, reproduces real defects with exact commands and reliability ratings, and hands off actionable engineering evidence—without automatically modifying your application code or targeting production systems.

Break Smith ships as a self-contained, portable `SKILL.md` package (`break-smith/`) with zero mandatory subscriptions, external APIs, hosted backends, or companion frameworks. It bundles a deterministic, standard-library-only Python 3.11+ validator (`scripts/validate_break_mission.py`) that enforces contract completeness, rejects duplicate JSON keys and parser-abuse payloads, blocks production execution claims, catches stale commit SHAs and fabricated `PASS` statuses, and renders safe Markdown engineering dossiers.

Part of the **Kirion Engineering Arsenal**—cleanly separated from **Skill Smith** (mission engineering), **Nox** (independent review and acceptance), and **Inversion** (architectural assumption challenges). Use Break Smith completely on its own.

## 4. Six Concrete Capabilities

1. **Source-Pinned Target Reconstruction** — Pins repository identity, exact 40-character commit SHA (or explicit `UNVERIFIED`), behavioral contract, affected components, environment class, and authorized testing budget before designing a single test.
2. **Behavior-Driven Failure Discovery** — Covers 13 canonical failure families (`INVALID_INPUTS`, `BOUNDARY_CONDITIONS`, `STATE_TRANSITION_FAILURES`, `CONCURRENCY`, `RACE_CONDITIONS`, `IDEMPOTENCY`, `DUPLICATE_PROCESSING`, `TRANSACTION_INTEGRITY`, `DEPENDENCY_FAILURES`, `RECOVERY_BEHAVIOR`, `REGRESSION_RISKS`, `AUTHORIZATION_BOUNDARIES`, and `DATA_CONSISTENCY`), selecting hypotheses strictly from actual system behavior rather than generic checklists.
3. **Complete 9-Field Adversarial Test Construction** — Every test defines target behavior, preconditions, controlled stimulus, execution procedure, expected result, discriminating failure oracle, evidence requirements, safety boundaries, and cleanup steps.
4. **Controlled Isolation & Automatic Planning-Only Fallback** — Refuses execution against `PRODUCTION`, `EXTERNAL_THIRD_PARTY`, or `UNKNOWN` targets, unverified revisions, or undeclared isolation; falls back cleanly to `PLANNING_ONLY` or `BLOCKED` with zero fabricated execution claims.
5. **Reproducible Defects & Actionable Engineering Evidence** — Every confirmed finding includes unique ID, severity and rationale, affected component, matching source SHA, minimal reproduction commands/inputs/environment/reliability, expected vs. observed delta, sanitized evidence, impact, advisory remediation, and regression requirements—with `auto_mutation_performed: false` strictly enforced.
6. **Zero-Dependency Deterministic Validator & Safe Renderer** — Python 3.11+ stdlib CLI (`validate_break_mission.py`) rejects duplicate keys, deep nesting, oversized payloads, unpaired UTF-16 surrogates, path traversal (`../`, `~/`, `%252e%252e`, NTFS ADS), prompt-injected authority strings, stale SHA receipts, and contradictory test/finding dispositions while rendering safely escaped Markdown dossiers.

## 5. Target Customer Profiles

- **Backend & Full-Stack Engineers** shipping payment, ledger, inventory, auth, and workflow code who want structured adversarial testing to surface race conditions, duplicate-processing flaws, and partial-write bugs before pull request review.
- **Tech Leads & Engineering Managers** standardizing minimal reproducible defect cases and honest evidence semantics across AI-assisted development without adopting a hosted testing platform.
- **QA & Reliability Engineers** converting requirements and diffs into isolated negative-test plans and actionable regression handoffs.
- **Indie SaaS Builders & Solo Developers** using coding agents who want a disciplined, repeatable adversarial pass before shipping critical changes.

## 6. Realistic Buyer Requests

- *"Before I open this PR for our checkout idempotency refactor, run Break Smith against `src/checkout_ledger.py` at the current commit in a local synthetic fixture and give me a validated defect dossier if anything breaks."*
- *"Inspect our tenant document API and construct an isolated adversarial test plan targeting cross-tenant authorization boundaries, illegal state transitions, and partial rollback failures."*
- *"We don't have a staging database provisioned yet—run Break Smith in planning-only mode to map the highest-risk failure hypotheses and negative-test specs for our settlement worker without executing anything."*
- *"Validate this Break Mission JSON to confirm every `FAIL` has deterministic reproduction steps, no `PASS` lacks a receipt, and no application files were modified automatically."*

## 7. Complete Illustrative Demonstration

### Prompt to Your Coding Agent
> "Use Break Smith against our local synthetic checkout fixture (`src/checkout_ledger.py` at pinned commit `1111111111111111111111111111111111111111`). Verify idempotency on repeated keys and negative-quantity rejection. Do not modify application code."

### What Break Smith Produces
1. **Reconstructs Target & Scope:** Pins `LOCAL_SYNTHETIC`, `fixture_isolation_declared: true`, `max_cases: 10`, `max_duration_seconds: 60`, and prohibits modifying `src/checkout_ledger.py`.
2. **Generates Source-Grounded Hypotheses:**
   - `H-IDEMP-01` (`IDEMPOTENCY`, `CRITICAL`): Replaying the same `idempotency_key` causes a second inventory decrement.
   - `H-INPUT-01` (`INVALID_INPUTS`, `HIGH`): Negative quantity submission must be rejected without mutating state (negative-control containment check).
   - `H-CONC-01` (`RACE_CONDITIONS`, `HIGH`): Concurrent checkout race on final unit (kept `PLANNED` / `NOT_RUN` for follow-up).
3. **Executes Isolated Probes & Records Exact Receipts:**
   - `TC-IDEMP-01` → **`FAIL`**: Replaying `req-9001` produced `stock=4, ledger_count=2` (expected `stock=7, ledger_count=1`).
   - `TC-INPUT-01` → **`PASS`**: Submitting `qty=-5` raised `ValueError('quantity must be positive')` with `stock=10, ledger_count=0` (clean containment—zero false positive).
   - `TC-CONC-01` → **`NOT_RUN`**: Deferred cleanly with no fabricated receipt.
4. **Generates Finding `F-IDEMP-01` & Non-Mutating Handoff:** Exact reproduction command, deterministic reliability rating, expected vs. observed delta, sanitized supporting evidence, advisory remediation (atomic idempotency-key index returning prior receipt), and regression requirements with `auto_mutation_performed: false`.
5. **Validates Contract Deterministically:**
   ```bash
   python break-smith/scripts/validate_break_mission.py break-smith/examples/sample-break-mission.json --format markdown
   ```
   Exits `0` with explicit banner: `STRUCTURAL VALIDATION ONLY — CALLER-REPORTED EVIDENCE — NOT INDEPENDENT ACCEPTANCE`.

## 8. Technical Requirements

- **Skill Usage (Guidance Mode):** Any AI coding agent or editor supporting the `SKILL.md` standard (e.g., Claude Code, Cursor, Codex CLI, Gemini CLI, Antigravity). Zero runtime dependencies.
- **Mission Validator CLI (`scripts/validate_break_mission.py`):** Python 3.11, 3.12, or 3.13 using the Python standard library only. Zero `pip` packages, zero network access, tested on both Linux and Windows via CI.

## 9. Compatibility Information

- Compatible with Agensi (`agensi.io`) and the open `SKILL.md` Agent Skills standard (`name: break-smith` matching package root directory).
- Verified via GitHub Actions matrix across **Ubuntu Linux** and **Windows** on **Python 3.11, 3.12, and 3.13** (both standard and `python -O` optimized execution), with bit-for-bit reproducible archive checksum verification.
- Standalone: requires no external services, API keys, MCP servers, or companion skills.

## 10. Permissions Declaration

- **Network Access:** None required (validator makes zero network calls).
- **Credentials / Secrets:** None required; Break Smith explicitly forbids using production credentials or retaining secrets/PII in evidence receipts.
- **Filesystem Writes:** Validator writes strictly to `stdout`/`stderr` and performs zero implicit filesystem writes. Break Smith guidance strictly prohibits automatic modification of customer application source files (`auto_mutation_performed: false`).
- **Execution Scope:** Any adversarial test execution is strictly opt-in, caller-authorized, and confined to isolated local/synthetic/approved test environments.

## 11. Known Limitations

- **Guidance vs. OS Enforcement:** A portable text skill and JSON validator cannot physically sandbox host processes, enforce OS/network firewalls, or independently prove that a caller-reported command actually ran. Operators and host environments remain responsible for isolation and authorization.
- **Structural Validation != Independent Acceptance:** A `0` exit from `validate_break_mission.py` verifies contract schema, safety gates, and internal consistency only; execution receipts remain `CALLER_REPORTED` until independently verified.
- **Verification Scope (No Live AI-Agent Superiority Claim):** Development repository verification (maintained outside the 12-file customer ZIP distribution) consists of deterministic unit/red-team tests (`34` tests), a synthetic 13-family qualification corpus with paired clean negative controls (`0` false positives), and a deterministic synthetic protocol comparison (`N=8`). These deterministic fixtures verify contract behavior and regression coverage only; they do **not** constitute a live multi-model AI-agent benchmark and no live AI-agent superiority is claimed.
- **macOS Testing:** Designed with portable Python 3.11+ standard library, with CI verification executed on Linux (`ubuntu-latest`) and Windows (`windows-latest`); macOS runner execution is `NOT_RUN`.
- **Licensing:** Proprietary **Kirion Break Smith Commercial End-User License Agreement** (activated in `break-smith/LICENSE.txt`; \$24.99 one-time Individual Seat license; IP ownership retained by Kirch Ivan Balite / Kirjane Labs).

## 12. FAQ

**Q: Does Break Smith automatically edit or fix my codebase when it finds a bug?**  
No. Break Smith enforces `auto_mutation_performed: false`. It produces minimal reproducible defect evidence and a regression handoff so you or your implementation writer apply the fix deliberately on a clean branch.

**Q: Do I need Kirion Skill Smith or any hosted subscription to use Break Smith?**  
No. Break Smith is a one-time purchase, 100% standalone, offline-capable, and zero-dependency.

**Q: Will Break Smith run destructive tests against my production API?**  
Break Smith's workflow and validator both prohibit `ISOLATED_EXECUTION` against `PRODUCTION`, `EXTERNAL_THIRD_PARTY`, or `UNKNOWN` environments, unverified commit revisions, or undeclared isolation—forcing `PLANNING_ONLY` or `BLOCKED` fallback. Always enforce real environment isolation in your host as well.

**Q: Does a valid mission JSON prove my software has no bugs?**  
No. Passing probes only confirm containment for the specific hypotheses tested inside the isolated fixture. Break Smith explicitly prohibits claims of universal bug absence or self-claimed independent acceptance.

## 13. Recommended Tags

`adversarial-testing`, `failure-discovery`, `bug-reproduction`, `negative-testing`, `qa-engineering`, `software-reliability`, `engineering-evidence`, `agent-skill`, `zero-dependency`, `python-stdlib`

## 14. Pricing Recommendation (For Engineer Approval)

- **Proposed Launch Price:** **\$24.99 one-time purchase** (Individual Seat License for Kirion Break Smith `1.x`, direct card checkout on Agensi; Agensi standard 70% creator / 30% platform split yields ~\$17.49 net per sale before payment fees).
- **Multi-Seat / Team Option:** Available via multiple individual seats or a separate organization seat agreement with Kirjane Labs.
- **License Positioning:** Purchased usage rights for the individual engineer across their coding-agent workflows; Kirjane Labs retains full intellectual property ownership (no redistribution, resale, or model training).

## Visual Assets Included (Preserved & Verified)

- [break-smith-logo-512x512.png](assets/break-smith-logo-512x512.png) — 512 × 512 product logo (`15,220` bytes)
- [break-smith-cover-1920x1080.png](assets/break-smith-cover-1920x1080.png) — 1920 × 1080 primary cover (`270,914` bytes)
- [break-smith-failure-discovery-1920x1080.png](assets/break-smith-failure-discovery-1920x1080.png) — 1920 × 1080 failure-discovery showcase (`217,469` bytes)
- [break-smith-evidence-reproduction-1920x1080.png](assets/break-smith-evidence-reproduction-1920x1080.png) — 1920 × 1080 evidence & reproduction showcase (`220,987` bytes)
