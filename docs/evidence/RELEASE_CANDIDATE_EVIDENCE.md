# Kirion Break Smith — Release Candidate Evidence Record

> **Evidence Provenance:** Writer-side verification (`TESTED` / `RUNTIME_OBSERVED` in local isolated Python 3.13.5 environment). **Not** independent review, **not** release acceptance, and **not** marketplace publication approval.

## 1. Source Custody & Environment

- **Repository:** `Kirch-Nairu/Break-Smith.forge`
- **Implementation Branch:** `KIRCH-BREAK-SMITH-R1-COMMERCIALIZATION`
- **Foundation Base Commit:** `91d01669eb4f29d6c763cdf98fab75fa84682eb7` (`KIRCH-BREAK-SMITH-FOUNDATION`, PR #1 DRAFT)
- **Frozen Source Commit Used for Packaging:** `00b0100aafc999b04750446e43856065edf18580`
- **Distribution Tree SHA (`HEAD:break-smith`):** `0f25d8abd1e36ade87924f3b9117df8c4be4852a`
- **Environment:** Python `3.13.5` on `Windows-11-10.0.26300-SP0`, Git `2.55.0.windows.3`
- **Authenticated GitHub Actor:** `Kirch-Nairu` (`viewerPermission: ADMIN`)

## 2. Continuous Corrective Loop Log (Unconcealed)

### Pass 1 — Initial Qualification Run (Pre-Fix)
- **Command:** `python qualification/run_qualification.py`
- **Exit Code:** `1` (`all_qualification_gates_passed: false`)
- **Result:** `10/10` seeded defects detected, `0/10` false positives on clean negative controls, `1/1` missing-runtime `BLOCKED` passed, **`8/11` malformed artifacts rejected** (`3` real validator security/sanitization defects surfaced):
  1. `MAL-HOME-PATH`: `_is_safe_relative_path()` accepted `~/.ssh/id_rsa` (home-directory expansion not blocked).
  2. `MAL-ENCODED-TRAVERSAL`: `_is_safe_relative_path()` accepted `src/%2e%2e/secrets.py` (URL-decoded path segments not checked).
  3. `MAL-BLOCKED-CTRL-CHAR`: `_validate_test_cases()` bypassed control-character checks on `blocked_reason`, allowing embedded null byte `\x00`.
- **Root Cause & Scoped Fix:** Updated `break-smith/scripts/validate_break_mission.py` to reject `~` home expansion and `urllib.parse.unquote`-decoded `..`/control characters in `_is_safe_relative_path()` and `source_reference`, enforce `check_non_empty_str()` control-character rejection on `blocked_reason`, and safely render `blocked_reason` in Markdown output. Added three permanent regression tests to `tests/test_validate_break_mission.py`.

### Pass 2 — Visual Asset Inspection & Layout Polish
- **Observed on First Render:** Visual inspection of all 4 PNGs surfaced tight spacing between the `TC-RUNTIME-01 :: BLOCKED` badge and card title in `break-smith-failure-discovery-1920x1080.png`, and a 4px right-border overflow on the disclosure text in `break-smith-evidence-reproduction-1920x1080.png`.
- **Fix:** Positioned card titles dynamically from badge right edge, adjusted disclosure font size to 16pt inside the box, and tightened `TC-RUNTIME-01` label wording; regenerated and re-inspected PNGs.

### Pass 3 — Frozen Source Commit Verification (`00b0100aafc999b04750446e43856065edf18580`)
All checks re-executed cleanly against the exact frozen source commit:

| Check | Exact Command | Exit Code | Status | Observed Summary |
|---|---|---:|---|---|
| Unit & Integrity Tests | `python -m unittest discover -s tests -v` | `0` | `TESTED` | `37 / 37` tests passed in `1.111s` |
| Synthetic Qualification | `python qualification/run_qualification.py --output qualification/qualification_report.json` | `0` | `TESTED` | `10/10` seeded defects detected; `0/10` false positives; missing-runtime `BLOCKED` valid; `11/11` malformed artifacts rejected (`9638.24 ms`) |
| Held-Out Benchmark | `python benchmark/run_benchmark.py --output benchmark/benchmark_report.json` | `0` | `TESTED` | Baseline: `0/6` seeded discovered, `0%` repro/evidence (`15.77 ms`); Break Smith: `6/6` seeded discovered, `0/2` false positives, `100%` repro/evidence (`2137.27 ms`) |
| Deterministic ZIP Build | `python scripts/build_package.py` | `0` | `RUNTIME_OBSERVED` | `dist/kirion-break-smith-1.0.0-rc.1.zip` (`38,494` bytes, `12` files) |
| Clean Isolated ZIP Verify | `python scripts/verify_package.py` | `0` | `RUNTIME_OBSERVED` | `9 / 9` checks passed in fresh isolated temp directory outside repo |
| Live Multi-Model LLM Trial | *(not executed)* | — | `NOT_RUN` | Out of scope for local deterministic harness; documented as limitation |
| Independent Non-Author Review | *(not executed)* | — | `NOT_RUN` | Pending separate Reviewer / Nox & Engineer Kirch inspection |

## 3. Qualification & Benchmark Summary

### Qualification Corpus (`qualification/qualification_report.json`)
- **Seeded Defects Discovered:** `10 / 10` (`INVALID_INPUTS`, `BOUNDARY_CONDITIONS`, `STATE_TRANSITION_FAILURES`, `IDEMPOTENCY`, `RACE_CONDITIONS`, `TRANSACTION_INTEGRITY`, `RECOVERY_BEHAVIOR`, `DATA_CONSISTENCY`, `AUTHORIZATION_BOUNDARIES`, `REGRESSION_RISKS`).
- **Clean Negative Controls:** `10 / 10` passed with `0` false positives.
- **Missing Runtime Scenario:** `1 / 1` passed cleanly in `BLOCKED` mode with zero fabricated receipts.
- **Malformed Adversarial Artifacts:** `11 / 11` rejected with expected exit codes (`1` or `2`) and expected error codes.

### Held-Out Benchmark (`benchmark/benchmark_report.json`, `N = 8` separate targets)

| Metric | Baseline Unstructured | Break Smith Protocol |
|---|---:|---:|
| Sample Size (Held-Out Targets) | `8` (`6` seeded, `2` controls) | `8` (`6` seeded, `2` controls) |
| Confirmed Seeded Defects Discovered | `0 / 6` | `6 / 6` |
| Seeded Defects Missed | `6 / 6` | `0 / 6` |
| False Positives (Clean Controls) | `0 / 2` | `0 / 2` |
| Reproduction Completeness | `0.0%` | `100.0%` |
| Evidence Completeness | `0.0%` | `100.0%` |
| Unsupported Claims | `0` | `0` |
| Wall-Clock Execution Time | `15.77 ms` | `2137.27 ms` (includes 8 validator subprocesses) |

**Methodology Limitations (Explicitly Disclosed):** Deterministic scripted protocol harness on local synthetic fixtures (`N=8`), strictly separate from `qualification/`. Does not substitute for a live multi-model human-blinded agent evaluation, and makes no claim of universal superiority.

## 4. Commercial Package Receipt

- **Package Path:** `dist/kirion-break-smith-1.0.0-rc.1.zip`
- **Size:** `38,494` bytes (`12` allowlisted files under `break-smith/`)
- **SHA-256:** `f26a68757795e3f95369781070a3de55203c4146b09e26204410b12222275649`
- **Sidecar Checksum:** `dist/kirion-break-smith-1.0.0-rc.1.zip.sha256`
- **Manifest:** `dist/package-manifest.json`
- **Source Commit SHA:** `00b0100aafc999b04750446e43856065edf18580`
- **Distribution Tree SHA:** `0f25d8abd1e36ade87924f3b9117df8c4be4852a`
