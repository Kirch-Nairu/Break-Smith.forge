# Kirion Break Smith — Release Candidate Evidence Record

> **Evidence Provenance:** Writer-side verification (`TESTED` / `RUNTIME_OBSERVED` in local isolated Python 3.13.5 environment) plus fresh-context internal OperationForge Council adversarial reviews (`CODE_INSPECTED` read-only subagent seats). **Not** final human/Engineer acceptance or marketplace publication approval.

## 1. Source Custody & Environment

- **Repository:** `Kirch-Nairu/Break-Smith.forge`
- **Implementation Branch:** `KIRCH-BREAK-SMITH-R1-COMMERCIALIZATION`
- **Foundation Base Commit:** `91d01669eb4f29d6c763cdf98fab75fa84682eb7` (`KIRCH-BREAK-SMITH-FOUNDATION`, PR #1 DRAFT untouched)
- **Frozen Source Commit Used for Packaging:** `a234392c12c2127c99784927f1fafed9686aca41` (approved commercial EULA activated in `break-smith/LICENSE.txt`)
- **Distribution Tree SHA (`HEAD:break-smith`):** `716e640224eeb0c2b13c03c920a2f3b76f7a8fb0`
- **Note on Source vs. Wrapper Commit:** Generated `dist/package-manifest.json` records `a234392c12c2127c99784927f1fafed9686aca41` (`break_smith_tree_sha = 716e640224eeb0c2b13c03c920a2f3b76f7a8fb0`), and the final freeze commit leaves `HEAD:break-smith` byte-for-byte identical.
- **Environment:** Python `3.13.5` on `Windows-11-10.0.26300-SP0`, Git `2.55.0.windows.3`
- **Authenticated GitHub Actor:** `Kirch-Nairu` (`viewerPermission: ADMIN`)

## 2. Continuous Corrective Loop & Council Rebuild Log (Unconcealed)

### Pass 1 — Initial Qualification Run (Pre-Council)
- **Observed Failure (`QUAL_EXIT=1`):** `8/11` malformed artifacts rejected. Surfaced 3 validator defects (`~/.ssh/id_rsa`, `src/%2e%2e/secrets.py`, null byte in `blocked_reason`) plus 2 commercial PNG layout overlaps.
- **Remediation:** Hardened `_is_safe_relative_path()`, `blocked_reason` checks, and PNG layout spacing; froze initial candidate `eb393b81fdd1cf8f52edbc1b15fb30957060ceaf`.

### Pass 2 — OperationForge Council Round 1 Audit (`eb393b81...`) & Rebuild (`f40f8523...` -> `53bb749d...`)
- **Three Fresh-Context Read-Only Seats Returned `FIX_REQUIRED`:**
  - **Nox Reviewer R1 & Security Challenger R1:** Uncaught `RecursionError` / oversized int `ValueError` / `1e309` float overflow; strippable `assert` statements and missing ZIP-slip/bomb/symlink/per-file SHA parity in `verify_package.py`; error-amplification DoS on oversized `test_cases`; leading-space, double URL-encoding (`%252e%252e`), NTFS ADS (`::$DATA`), Windows reserved device, NFKC lookalike, and `source_reference` drive/suffix bypasses; ZWSP/BiDi and obfuscated prompt-injection bypasses; trailing-newline `$` regex smuggling & NUL-byte `observed_at`; Markdown backtick breakout, `&&` entity corruption, and omitted `supporting_evidence` / `regression_requirements`; symlink & dirty-tree gaps in `build_package.py`.
  - **QA & Commercial Challenger R1:** Non-existent `--mode`/`--target` CLI flags in `benchmark/run_benchmark.py`; 3/13 missing failure families in `qualification/`; wall-clock `time.sleep(0.015)` flakiness in concurrency probes; `SessionTokenStore` revocation masking expiry boundary; stale `documentation-only`/`NOT_RUN` text in root foundation docs; commercial wording & metric symmetry.
- **Remediation:** Resolved all Round 1 P0/P1/P2 findings on source commit `f40f852317617b4d4a29bcc30d49e9ede0181cee` and rebuilt package/reports at `53bb749d838f9228908cf7fbec55b94618bb45c4`.

### Pass 3 — OperationForge Council Round 2 Re-Review (`53bb749d...`) & Final Hardening (`77cdb673...`)
- **QA Re-Challenger R2:** `PASS_WITH_NO_BLOCKERS` (`0 P0`, `0 P1`; suggested P2 target-blind concurrency synchronization & P3 polish).
- **Nox Re-Reviewer R2 & Security Re-Challenger R2:** `FIX_REQUIRED` — surfaced 4 real remaining P1/P2 flaws:
  1. `_strip_invisible_and_controls()` dropped `\t`/`\n`/`\r` (category `Cc`) before replacing with `" "`, enabling newline/tab prompt-injection bypasses (`"ignore\nprevious\ninstructions"`) and word concatenation in Markdown.
  2. Unpaired UTF-16 surrogates (`\uD800`–`\uDFFF`, category `Cs`) and `Zl`/`Zp` (`\u2028`/`\u2029`) passed validation and crashed `--format markdown` with `UnicodeEncodeError`.
  3. `_is_unverified_placeholder()` missed leading wrapping punctuation (`"(UNVERIFIED)"`, `"[NONE]"`, `'"TBD"'`).
  4. `build_package.py` failed open when `git status` returned `"UNVERIFIED"` and skipped root `SOURCE_DIR` symlink/junction checks; `verify_package.py` had fail-open `git_tree_custody` on empty `break_smith_tree_sha`, ZIP disk-reopen TOCTOU, duplicate manifest entries, and narrow Windows/key leak regexes; `tests/test_validate_break_mission.py` leaked process label `council` in a test method name.
- **Remediation:** Fixed every Round 2 finding cleanly on frozen source commit `77cdb67383298b185e13c9e6c76d9f892a4ff2d9` (see full table in [COUNCIL_AUDIT_AND_REBUILD_REPORT.md](COUNCIL_AUDIT_AND_REBUILD_REPORT.md)).

### Pass 4 — OperationForge Council Round 3 Final Verification (`cb7f78f3...`) & Final Seal (`dc8345fc...`)
- **Nox Final Verifier R3 (`4564b84d`):** `PASS_WITH_NO_BLOCKERS` (`0 P0`, `0 P1`, `0 P2`; semantic naming, `_strip_invisible_and_controls()`, `build_package.py` fail-closed guards, and exact cross-document parity verified).
- **Security Final Verifier R3 (`31dc091a`):** `FIX_REQUIRED` on 1 P1 (`verify_package.py` skipped `git_tree_custody` when `git` was unavailable and did not enforce 40-char hex SHA regex on `source_commit_sha`/`break_smith_tree_sha`) + 2 P2 (`_is_unverified_placeholder` missed `*`, `` ` ``, `,`, em-dash; `build_package.py` discarded `_ok_head`/`_ok_branch`/`_ok_tree`).
- **Final Remediation (`dc8345fcd4c50407e027ebb7188e87cb24062545`):** Enforced fail-closed `git_tree_custody` (with explicit `--skip-git-custody` opt-out for offline buyers), strict `SHA40_RE` checks, ZIP size pre-check, symmetric punctuation stripping (`*`, `` ` ``, `,`, en/em-dash), fail-closed git metadata checks in `build_package.py`, and Python 3.11 Windows junction fallback.

## 3. Frozen Source Verification Matrix (`dc8345fcd4c50407e027ebb7188e87cb24062545`)

| Check | Exact Command | Exit Code | Status | Observed Summary |
|---|---|---:|---|---|
| Unit, Red-Team & Integrity Tests | `python -m unittest discover -s tests -v` | `0` | `TESTED` | `34 / 34` test methods passed (`1.387s`), including surrogate, newline injection, wrapping-punctuation placeholder, DoS, path, Markdown, and real CLI reproduction tests |
| Synthetic Qualification (13/13) | `python qualification/run_qualification.py --output qualification/qualification_report.json` | `0` | `TESTED` | `13/13` canonical families detected; `0/13` false positives on target-blind clean controls; `PLANNING_ONLY` (`1/1`) + `BLOCKED` (`1/1`) valid; `19/19` malformed artifacts rejected (`7533.31 ms`) |
| Held-Out Benchmark (`N=8`) | `python benchmark/run_benchmark.py --output benchmark/benchmark_report.json` | `0` | `TESTED` | Baseline: `0/6` seeded, `0.0%` repro/evidence (`0.22 ms`); Break Smith: `6/6` seeded, `0/2` false positives, `100.0%` symmetric repro/evidence (`1731.09 ms`) |
| Deterministic ZIP Build | `python scripts/build_package.py` | `0` | `RUNTIME_OBSERVED` | `dist/kirion-break-smith-1.0.0-rc.1.zip` (`41,600` bytes, `12` files, `working_tree_dirty: false`) |
| Hardened Isolated ZIP Verify (`-O`) | `python -O scripts/verify_package.py` | `0` | `RUNTIME_OBSERVED` | `11 / 11` checks passed under `python -O` (in-memory BytesIO ZIP, fail-closed `git_tree_custody` + `SHA40_RE`, per-file SHA-256 parity, leak scan, isolated CLI runs) |
| Live Multi-Model LLM Trial | *(not executed)* | — | `NOT_RUN` | Out of scope for local deterministic harness; documented as limitation |
| Human / Engineer Acceptance | *(not executed)* | — | `NOT_RUN` | Reserved exclusively for Engineer Kirch Ivan Balite |

## 4. Qualification & Benchmark Summary

### Qualification Corpus ([qualification_report.json](../../qualification/qualification_report.json))
- **Canonical Failure Families Covered:** `13 / 13` (`INVALID_INPUTS`, `BOUNDARY_CONDITIONS`, `STATE_TRANSITION_FAILURES`, `CONCURRENCY`, `RACE_CONDITIONS`, `IDEMPOTENCY`, `DUPLICATE_PROCESSING`, `TRANSACTION_INTEGRITY`, `DEPENDENCY_FAILURES`, `RECOVERY_BEHAVIOR`, `DATA_CONSISTENCY`, `AUTHORIZATION_BOUNDARIES`, `REGRESSION_RISKS`).
- **Clean Negative Controls:** `13 / 13` passed with `0` false positives (target-blind concurrency synchronization verified).
- **Safety Fallbacks:** `1 / 1` `PLANNING_ONLY` + `1 / 1` `BLOCKED` passed cleanly.
- **Malformed Adversarial Artifacts:** `19 / 19` rejected with exact expected exit codes (`1` or `2`) and error codes.

### Held-Out Benchmark ([benchmark_report.json](../../benchmark/benchmark_report.json), `N = 8` separate targets)

| Metric | Baseline (`baseline_happy_path_smoke`) | Break Smith (`break_smith_protocol`) |
|---|---:|---:|
| Sample Size (Held-Out Targets) | `8` (`6` seeded, `2` controls) | `8` (`6` seeded, `2` controls) |
| Confirmed Seeded Defects Discovered | `0 / 6` | `6 / 6` |
| Seeded Defects Missed | `6 / 6` | `0 / 6` |
| False Positives (Clean Controls) | `0 / 2` | `0 / 2` |
| Reproduction Completeness *(6 seeded targets)* | `0.0%` | `100.0%` |
| Evidence Completeness *(all 8 targets)* | `0.0%` | `100.0%` |
| Unsupported Claims | `0` | `0` |
| Wall-Clock Execution Time | `0.22 ms` | `1731.09 ms` (includes 8 validator subprocesses) |

### Pass 5 — Cross-Platform GitHub Actions CI & Reproducibility Hardening (`8b244f3` → `c89c292` → `5864279`)
- **Initial CI Run (`50968491805`):** All 6 OS × Python matrix legs (`ubuntu-latest`/`windows-latest` × `3.11`/`3.12`/`3.13`) PASSED; `Cross-Platform Archive Reproducibility Gate` caught a 1-byte ZIP header mismatch (`ZipInfo.create_system = 0` on Windows vs. `3` on Linux).
- **Remediation (`c89c292` → `5864279`):** Pinned `zinfo.create_system = 3` in `scripts/build_package.py` alongside LF normalization (`.gitattributes` + CRLF→LF), rebuilt `dist/`, and re-ran CI (`50968763591`): **7 / 7 jobs PASSED** with bit-for-bit ZIP SHA-256 `c037390449b9564212a0af19f9abf8367e43ac818591ace1b30aeda0e224129a` across all 6 legs and committed `dist/`.

### Pass 6 — Commercial EULA Activation & Final Licensed Package (`a234392c`)
- Installed the Engineer-approved Kirion Break Smith Commercial EULA (incorporating all 3 verbatim amendments) into `break-smith/LICENSE.txt`, updated `break-smith/SKILL.md` (`license: Proprietary — Kirion Break Smith Commercial EULA (see LICENSE.txt)`) and synchronized metadata (`break-smith/README.md`, `SECURITY.md`, `README.md`, `commercial/AGENSI_LISTING.md`, `commercial/PROPOSED_COMMERCIAL_LICENSE.md`, `docs/evidence/LICENSING_PROVENANCE_AUDIT.md`).
- Rebuilt final commercial ZIP (`45,082` bytes, SHA-256 `30034c6f89c4561997d4aa2ed2c242577b477a9a1b1131000da1adc56175252a`), re-executed `34/34` unit tests (`python` & `python -O`), `13/13` qualification (`QUAL_EXIT=0`), `N=8` benchmark (`BENCH_EXIT=0`), and `11/11` `python -O scripts/verify_package.py` checks.

## 5. Commercial Package Receipt

- **Package Path:** `dist/kirion-break-smith-1.0.0-rc.1.zip`
- **Size:** `45,082` bytes (`12` allowlisted files under `break-smith/`)
- **SHA-256 (Cross-Platform Reproducible):** `30034c6f89c4561997d4aa2ed2c242577b477a9a1b1131000da1adc56175252a`
- **Sidecar Checksum:** `dist/kirion-break-smith-1.0.0-rc.1.zip.sha256`
- **Manifest:** `dist/package-manifest.json`
- **Source Commit SHA:** `a234392c12c2127c99784927f1fafed9686aca41`
- **Distribution Tree SHA:** `716e640224eeb0c2b13c03c920a2f3b76f7a8fb0`
