# Kirion Break Smith (`1.0.0-rc.1`) — Final Commercial Closeout & Release-Readiness Dossier

- **Repository:** `Kirch-Nairu/Break-Smith.forge` (public; visibility untouched)
- **Pull Request:** `#2` (`KIRCH-BREAK-SMITH-R1-COMMERCIALIZATION` → `main`, **OPEN / UNMERGED**) — https://github.com/Kirch-Nairu/Break-Smith.forge/pull/2
- **Foundation Base Commit:** `91d01669eb4f29d6c763cdf98fab75fa84682eb7` (`KIRCH-BREAK-SMITH-FOUNDATION`, PR #1 DRAFT — verified ancestor of PR #2)
- **Prior Pre-License Parent:** `5ec47b8e0b0a6e2ce501fcd1103d662ac1ee4052`
- **Licensed Source Commit SHA:** `a234392c12c2127c99784927f1fafed9686aca41`
- **Distribution Tree SHA (`HEAD:break-smith`):** `716e640224eeb0c2b13c03c920a2f3b76f7a8fb0`
- **Governance Mode:** `GLOBAL_SUPERVISED` / `L1_SUPERVISED` | OperationForge Pin `86238cd6eb86aafa9477535014fab3e46a5573c7`
- **Overall Release-Readiness Disposition:** **`WRITER-VERIFIED COMMERCIAL CANDIDATE — READY FOR KIRION-NOX INDEPENDENT ACCEPTANCE`** *(Engineer-approved commercial EULA activated in `break-smith/LICENSE.txt`, final ZIP rebuilt & verified across Windows/Linux Python 3.11–3.13 CI; awaiting Kirion-Nox independent acceptance, Engineer PR #2 merge, visibility decision, and manual Agensi publication)*

---

## 1. Cross-Platform GitHub Actions CI & Reproducibility Results (VERIFIED GREEN)

- **Workflow:** [.github/workflows/qualification.yml](../../.github/workflows/qualification.yml)
- **Verified Green Run (`5864279b91b48a825ef3e6210e61a10aadb89f74`):**
  - PR Run: https://github.com/Kirch-Nairu/Break-Smith.forge/actions/runs/50968763591 (**7 / 7 jobs PASSED**)
  - Push Run: https://github.com/Kirch-Nairu/Break-Smith.forge/actions/runs/50968757611
- **Initial CI Corrective Catch (Unconcealed):** First run (`50968491805`) passed all 6 OS × Python matrix legs (`ubuntu-latest`/`windows-latest` × `3.11`/`3.12`/`3.13`), while `Cross-Platform Archive Reproducibility Gate` caught a 1-byte ZIP header mismatch (`ZipInfo.create_system` defaulted to `0` on Windows vs. `3` on Linux). Pinned `zinfo.create_system = 3` in `scripts/build_package.py` (`c89c292`), rebuilt `dist/` (`5864279`), and verified all 6 legs + committed `dist/` produced **identical 41,600-byte archives** with SHA-256 `c037390449b9564212a0af19f9abf8367e43ac818591ace1b30aeda0e224129a`.
- **Retained CI Artifacts:** `kirion-break-smith-1.0.0-rc.1-package` (90-day retention: ZIP, `.sha256`, `package-manifest.json`) plus 6 per-leg diagnostic artifacts (30-day retention).

---

## 2. Implementation, Qualification, Benchmark & Packaging Summary

| Report / Artifact | Path | Verified Results |
|---|---|---|
| Standalone Customer Distribution | `break-smith/` (`12` files) | Portable `SKILL.md` (`name: break-smith`), 13 failure families, 9-field test spec, 10-field finding schema, 5 result statuses, non-mutating handoff (`auto_mutation_performed: false`), zero-dependency Python 3.11+ stdlib validator & safe Markdown renderer. |
| Unit, Red-Team & Integrity Suite | `tests/` | **`34 / 34` PASSED** on both standard `python` and `python -O` across Windows & Linux on Python 3.11, 3.12, and 3.13. |
| Synthetic Qualification Corpus | `qualification/qualification_report.json` | **`13/13` canonical families detected**, **`0/13` false positives** on target-blind clean controls, **`PLANNING_ONLY` + `BLOCKED`** valid, **`19/19` malformed artifacts rejected** across all 6 CI legs. |
| Held-Out Synthetic Benchmark (`N=8`) | `benchmark/benchmark_report.json` | Separate held-out corpus (`6` seeded + `2` clean controls): Baseline `0/6` (`0.0%` repro/evidence); Break Smith Protocol `6/6`, `0/2` FPs, `100.0%` symmetric repro/evidence across all 6 CI legs. *(Deterministic fixture comparison only—no live AI-agent superiority claimed.)* |
| 3-Round OperationForge Council Ledger | `docs/evidence/COUNCIL_AUDIT_AND_REBUILD_REPORT.md` | Full unconcealed Round 1 → Rebuild 1 → Round 2 → Rebuild 2 → Round 3 → Final Seal history (`0` open P0/P1/P2 defects). |

---

## 3. Agensi Package Compatibility & Reproducible Checksum

- **ZIP Package:** `dist/kirion-break-smith-1.0.0-rc.1.zip` (`45,082` bytes, `12` allowlisted files under `break-smith/`)
- **Bit-for-Bit Reproducible SHA-256 (Windows + Linux × Python 3.11/3.12/3.13):**
  `30034c6f89c4561997d4aa2ed2c242577b477a9a1b1131000da1adc56175252a`
- **Manifest & Sidecar:** `dist/package-manifest.json` (`working_tree_dirty: false`) · `dist/kirion-break-smith-1.0.0-rc.1.zip.sha256`
- **Clean Isolated Verification (`python -O scripts/verify_package.py`):** **`11 / 11` PASSED** on all 6 OS × Python legs and locally.

---

## 4. Commercial Licensing, Positioning & Visual Assets

- **Approved & Activated Proprietary Commercial License:** Installed verbatim (plain text) in `break-smith/LICENSE.txt` (`8,582` bytes, SHA-256 `b66d3c02aac639754d474b3f28043098958b835aea88ae4d9eb4e1eeeda32f23`) and synchronized in `break-smith/SKILL.md` (`license: Proprietary — Kirion Break Smith Commercial EULA (see LICENSE.txt)`) and [commercial/PROPOSED_COMMERCIAL_LICENSE.md](../../commercial/PROPOSED_COMMERCIAL_LICENSE.md), incorporating all three Engineer legal clarifications (Ownership of Licensee Outputs, Authorized Third-Party Processing, Preservation of Mandatory Rights).
- **Licensing Provenance Audit:** [docs/evidence/LICENSING_PROVENANCE_AUDIT.md](LICENSING_PROVENANCE_AUDIT.md) (`break-smith/` = 100% original code/prose, Python 3.11+ stdlib only, zero third-party packages/copyleft).
- **Agensi Marketplace Listing (Proposed \$24.99 One-Time, Leading with "Break your software before production does."):** [commercial/AGENSI_LISTING.md](../../commercial/AGENSI_LISTING.md)
- **Preserved Visual Identity Assets (`commercial/assets/`, zero defects found):**
  - `break-smith-logo-512x512.png` (`512×512`, `15,220` bytes)
  - `break-smith-cover-1920x1080.png` (`1920×1080`, `270,914` bytes)
  - `break-smith-failure-discovery-1920x1080.png` (`1920×1080`, `217,469` bytes)
  - `break-smith-evidence-reproduction-1920x1080.png` (`1920×1080`, `220,987` bytes)

---

## 5. Remaining Limitations & Release Blockers

### Unresolved Limitations
1. **macOS CI Runner:** Verified on `ubuntu-latest` and `windows-latest` across Python `3.11`, `3.12`, and `3.13`; macOS runner execution is `NOT_RUN`.
2. **Live Multi-Model AI Evaluation:** Deterministic synthetic qualification and held-out fixtures are verified; live multi-model blinded AI-agent trials are `NOT_RUN` (no live AI-agent superiority claimed).
3. **Guidance vs. OS Enforcement:** Standalone `SKILL.md` and `validate_break_mission.py` cannot enforce host OS sandboxing or independently prove external test execution.
4. **Storefront PNG Font Provenance:** Storefront PNGs (outside buyer ZIP) were rendered on Windows using Microsoft Consolas via Pillow; zero font files are redistributed (optional OFL-font re-render available if desired).

### Remaining Owner-Only Actions (Zero Technical Blockers)
1. **Kirion-Nox Independent Acceptance & PR #2 Merge:** Complete independent acceptance via [INDEPENDENT_REVIEW_HANDOFF.md](INDEPENDENT_REVIEW_HANDOFF.md) and merge PR #2 (which already incorporates foundation PR #1 commit `91d01669`; do not merge PR #1 separately).
2. **Repository Visibility Strategy:** Decide public vs. private visibility for `Kirch-Nairu/Break-Smith.forge` prior to paid Agensi sales.
3. **Agensi Storefront Publication:** Confirm live Agensi seller dashboard agreement and manually publish `dist/kirion-break-smith-1.0.0-rc.1.zip` (`30034c6f...`) at **\$24.99 one-time**.
