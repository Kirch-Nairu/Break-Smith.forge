# Kirion Break Smith (`1.0.0-rc.1`) — Final Commercial Closeout & Release-Readiness Dossier

- **Repository:** `Kirch-Nairu/Break-Smith.forge` (public; visibility untouched)
- **Implementation Branch:** `KIRCH-BREAK-SMITH-R1-COMMERCIALIZATION`
- **Foundation Base Commit:** `91d01669eb4f29d6c763cdf98fab75fa84682eb7` (`KIRCH-BREAK-SMITH-FOUNDATION`, PR #1 DRAFT untouched)
- **Packaged Source Commit SHA:** `dc8345fcd4c50407e027ebb7188e87cb24062545`
- **Distribution Tree SHA (`HEAD:break-smith`):** `3c6a6c1c731e25047eed85d13c035de61b5b9981`
- **Prior Candidate SHA Resumed:** `abcc8fcfdc3df25d36f5a423ebe60595ed84ce09`
- **Governance Mode:** `GLOBAL_SUPERVISED` / `L1_SUPERVISED` | OperationForge Pin `86238cd6eb86aafa9477535014fab3e46a5573c7`
- **Overall Release-Readiness Disposition:** **`RELEASE CANDIDATE WITH LIMITATIONS`** *(writer-verified & 3-round OperationForge Council hardened; blocked from immediate commercial release solely on Engineer-owned release decisions listed in Section 7 below)*

---

## 1. Implementation, Qualification, Benchmark & Packaging Reports

| Report / Artifact | Path | Key Verified Results |
|---|---|---|
| Standalone Customer Distribution | `break-smith/` (`12` allowlisted files) | Portable `SKILL.md` (`name: break-smith`), 13 canonical failure families, 9-field test spec, 10-field finding schema, 5 explicit result statuses (`PASS`/`FAIL`/`NOT_RUN`/`BLOCKED`/`INCONCLUSIVE`), non-mutating handoff (`auto_mutation_performed: false`), zero-dependency Python 3.11+ stdlib validator & safe Markdown renderer. |
| Unit, Red-Team & Integrity Suite | `tests/test_validate_break_mission.py`, `tests/test_distribution_integrity.py` | **`34 / 34` PASSED** (`2.592s`, exit `0`) — covers parser DoS (`RecursionError`, `1e309`, 5000-digit ints, surrogates), error-amplification cap, path/NTFS/double-encoding/reserved-device bypasses, ZWSP/BiDi/newline prompt-injection, wrapping-punctuation placeholders, Markdown escaping, and live benchmark/qualification CLI reproduction execution. |
| Synthetic Qualification Corpus | `qualification/qualification_report.json` | **`13 / 13` canonical failure families detected**, **`0 / 13` false positives** on target-blind clean controls, **`1 / 1` `PLANNING_ONLY` + `1 / 1` `BLOCKED`** valid, **`19 / 19` malformed adversarial artifacts rejected** (`7533.31 ms`, exit `0`). |
| Held-Out Comparative Benchmark (`N=8`) | `benchmark/benchmark_report.json` | Separate held-out corpus (`6` seeded defects + `2` clean controls): Baseline (`baseline_happy_path_smoke`) discovered `0/6`, `0.0%` repro/evidence (`0.22 ms`); Break Smith Protocol discovered `6/6`, `0/2` FPs, `100.0%` symmetric repro & evidence (`1731.09 ms`, exit `0`). |
| 3-Round OperationForge Council Audit | `docs/evidence/COUNCIL_AUDIT_AND_REBUILD_REPORT.md` | Full unconcealed ledger of Round 1 (3 seats), Rebuild 1, Round 2 (3 seats — QA `PASS_WITH_NO_BLOCKERS`, Nox/Security fixes), Rebuild 2, Round 3 (2 seats — Nox `PASS_WITH_NO_BLOCKERS`, Security 1 P1 + 2 P2), and Final Seal (`dc8345fc`). |
| Consolidated Verification Evidence | `docs/evidence/RELEASE_CANDIDATE_EVIDENCE.md` | Full command matrix, SHA custody, and corrective-loop history. |

---

## 2. Agensi Package Compatibility & Distribution Verification

- **Package File:** `dist/kirion-break-smith-1.0.0-rc.1.zip` (`41,600` bytes)
- **Package SHA-256:** `27cad3bf23d999622d619ac10fe7929737089a205d43f5eab9a375751a7e5d75`
- **Checksum Sidecar:** `dist/kirion-break-smith-1.0.0-rc.1.zip.sha256`
- **Package Manifest:** `dist/package-manifest.json` (`working_tree_dirty: false`, `file_count: 12`)
- **Clean Isolated Verification (`python -O scripts/verify_package.py`):** **`11 / 11` checks PASSED** (exit `0`):
  1. `checksum_match` — SHA-256 matches `.sha256` sidecar and `package-manifest.json`.
  2. `git_tree_custody` — fail-closed `HEAD:break-smith` (`3c6a6c1c731e25047eed85d13c035de61b5b9981`) matches manifest `break_smith_tree_sha` (strict 40-char lowercase hex SHA).
  3. `clean_extraction_and_manifest_parity` — extracted from in-memory `io.BytesIO(raw)` with ZIP-slip, duplicate-entry, symlink/non-regular mode, single-file & actual total-byte ZIP-bomb guards, verifying per-file byte count & SHA-256 across all 12 allowlisted files.
  4. `skill_metadata` — CRLF-safe anchored YAML frontmatter valid (`name: break-smith` matches top-level folder, `description` present, `version: 1.0.0-rc.1`).
  5. `docs_links_and_leak_scan` — every relative Markdown link resolves inside `break-smith/` (`is_relative_to`); zero internal governance names, secrets, tokens, private keys, or host user paths.
  6. `isolated_valid_exec_sample` — `sample-break-mission.json` exits `0` (`valid: true`).
  7. `isolated_valid_plan_sample` — `sample-planning-only-mission.json` exits `0` (`valid: true`).
  8. `isolated_markdown_render` — safe Markdown dossier with all 10 finding fields renders cleanly.
  9. `isolated_negative_malformed` — duplicate JSON key exits `2`.
  10. `isolated_negative_deep_nesting` — 1200-deep JSON exits `2` (`LOAD_ERROR`).
  11. `isolated_negative_safety_gate` — `PRODUCTION` execution exits `1`.

---

## 3. Licensing Provenance & Proposed Commercial Terms

- **Full Audit:** [docs/evidence/LICENSING_PROVENANCE_AUDIT.md](LICENSING_PROVENANCE_AUDIT.md)
  - Customer ZIP (`break-smith/`, 12 files): **100% original code/prose**, Python 3.11+ standard library only (`13` stdlib modules), **zero** third-party packages, **zero** copyleft exposure, **zero** bundled fonts/binaries.
  - Storefront PNGs (`commercial/assets/*.png`, outside customer ZIP): rendered via Pillow (`PIL`, HPND/MIT-CMU) using Windows system font Consolas (`consola.ttf`/`consolab.ttf`); zero font files redistributed. Optional OFL-font re-render noted for 100% open-font artwork provenance.
- **Proposed Commercial License (DRAFT for Engineer Approval):** [commercial/PROPOSED_COMMERCIAL_LICENSE.md](../../commercial/PROPOSED_COMMERCIAL_LICENSE.md)
  - Covers Solo Developer (1 seat) and Team/Organization Seat Pack tiers, permitted internal use, anti-redistribution/resale restrictions, safety/non-warranty disclaimer, liability cap, IP reservation, and `[INSERT JURISDICTION]` placeholder for Engineer Kirch.
  - `break-smith/LICENSE.txt` remains honestly held at `Pending Owner Selection` until Engineer approval.

---

## 4. Commercial Listing, Pricing Recommendation & Visual Assets (Unpublished)

- **Agensi Marketplace Listing (All 14 Sections):** [commercial/AGENSI_LISTING.md](../../commercial/AGENSI_LISTING.md)
- **Suggested Pricing (For Engineer Decision):**
  - Individual / Solo Developer Launch: **\$19 – \$29** one-time
  - Team / Commercial Seat Pack: **\$79 – \$119** one-time
  - Kirion Arsenal Multi-Product Bundle: future option once sibling products are owner-accepted
- **Verified Visual Identity Assets (`commercial/assets/`, obsidian terminal + ASCII + metallic + electric violet):**
  - `break-smith-logo-512x512.png` — `512 × 512` PNG (`15,220` bytes)
  - `break-smith-cover-1920x1080.png` — `1920 × 1080` PNG (`270,914` bytes)
  - `break-smith-failure-discovery-1920x1080.png` — `1920 × 1080` PNG (`217,469` bytes)
  - `break-smith-evidence-reproduction-1920x1080.png` — `1920 × 1080` PNG (`220,987` bytes)

---

## 5. CI Results, Outstanding Defects & Limitations

- **GitHub Actions / CI Results:** **`NOT_CONFIGURED / NOT_RUN`** (verified via `gh api repos/Kirch-Nairu/Break-Smith.forge/actions/workflows` returning `0` workflows and zero runs). All automated verification reported here was executed locally on `Python 3.13.5 / Windows-11-10.0.26300-SP0`.
- **Outstanding Code Defects:** **`0` open P0/P1/P2 defects** against the shipped `break-smith/` distribution and tooling.
- **Disclosed Non-Code Limitations:**
  1. **Cross-Platform Runtime Testing:** Validator uses pure Python 3.11+ stdlib designed for Windows/macOS/Linux, but live execution was verified on Windows 11 / Python 3.13.5 only (`macOS`, `Linux`, `Python 3.11/3.12`: `NOT_RUN`).
  2. **Live Multi-Model LLM Evaluation:** Deterministic synthetic qualification (`13/13` families) and held-out benchmark (`N=8`) passed, but a live multi-model blinded LLM evaluation remains `NOT_RUN`.
  3. **Guidance vs. OS Enforcement:** `SKILL.md` and `validate_break_mission.py` enforce structural/consistency rules only; host environments and human operators remain responsible for OS sandboxing, authorization, and verifying `CALLER_REPORTED` receipts.
  4. **Public Repo Visibility:** `Kirch-Nairu/Break-Smith.forge` is currently public (`isPrivate: false`), making `break-smith/` publicly readable prior to commercial launch unless the owner changes visibility or separates public docs from paid distribution.

---

## 6. Exact-SHA Independent Reviewer Handoff

Full verification commands and checklist are frozen in [docs/evidence/INDEPENDENT_REVIEW_HANDOFF.md](INDEPENDENT_REVIEW_HANDOFF.md). The candidate PR against `main` links directly to this dossier and remains unmerged pending Engineer review.

---

## 7. Explicit Release Blockers (Owner-Only Decisions Required Before Commercial Launch)

| # | Blocker | Owner Action Required |
|---|---|---|
| **B1** | **Commercial License Unapproved** | Review/approve [commercial/PROPOSED_COMMERCIAL_LICENSE.md](../../commercial/PROPOSED_COMMERCIAL_LICENSE.md) (fill jurisdiction), copy approved terms into `break-smith/LICENSE.txt`, update `break-smith/SKILL.md` `license:` header, rebuild ZIP (`scripts/build_package.py`), and re-verify (`python -O scripts/verify_package.py`). |
| **B2** | **Final Human Acceptance & PR Merge** | Complete independent review / Engineer acceptance of the candidate PR on `Kirch-Nairu/Break-Smith.forge` and decide merge sequencing with DRAFT PR #1 (`KIRCH-BREAK-SMITH-FOUNDATION`). |
| **B3** | **Repository Visibility / Paid Distribution Strategy** | Decide whether `Kirch-Nairu/Break-Smith.forge` remains public or moves private (or separates public showcase from commercial distribution) before paid Agensi sales. |
| **B4** | **Commercial Pricing & Agensi Publication** | Finalize pricing tier(s), optionally re-render storefront PNGs with an OFL monospace font, and publish the Agensi listing manually. |
