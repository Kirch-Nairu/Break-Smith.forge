# Licensing & Third-Party Provenance Audit — Kirion Break Smith (`1.0.0-rc.1`)

- **Audited Candidate:** `Kirch-Nairu/Break-Smith.forge` @ `KIRCH-BREAK-SMITH-R1-COMMERCIALIZATION`
- **Audited Distribution Tree (`HEAD:break-smith`):** `3c6a6c1c731e25047eed85d13c035de61b5b9981`
- **Audited Package ZIP:** `dist/kirion-break-smith-1.0.0-rc.1.zip` (`41,600` bytes, SHA-256 `27cad3bf23d999622d619ac10fe7929737089a205d43f5eab9a375751a7e5d75`)
- **Audit Scope:** Full static AST import scan, file-by-file inventory, secret/internal leak scan, and commercial-asset toolchain review.

---

## 1. Customer Distribution Provenance (`break-smith/` — 12 Packaged Files)

| Component | Files | Authorship / Origin | Runtime Dependencies | Copyleft / External License Exposure |
|---|---|---|---|---|
| Skill & Docs | `SKILL.md`, `README.md`, `LICENSE.txt` | 100% original prose authored in this repository | None | **None** |
| References | `references/failure-taxonomy.md`, `execution-contract.md`, `demonstrations.md` | 100% original specifications & synthetic walkthroughs | None | **None** |
| Templates | `templates/adversarial-test-plan.md`, `defect-evidence.md`, `regression-handoff.md` | 100% original Markdown templates | None | **None** |
| Examples | `examples/sample-break-mission.json`, `sample-planning-only-mission.json` | 100% original synthetic JSON payloads | None | **None** |
| Validator CLI | `scripts/validate_break_mission.py` | 100% original Python 3.11+ source | Python stdlib only (`__future__`, `argparse`, `dataclasses`, `datetime`, `html`, `json`, `math`, `pathlib`, `re`, `sys`, `typing`, `unicodedata`, `urllib.parse`) | **None** (zero PyPI packages, zero bundled libraries, zero network calls) |

**Distribution Provenance Verdict:** **CLEAN.** Zero third-party packages, zero copied external code, zero copyleft/GPL/AGPL/LGPL dependencies, zero bundled fonts or binary media, and zero internal governance or secret tokens (`11/11` `verify_package.py` checks passed).

---

## 2. Development & Packaging Tooling (Outside Customer ZIP)

| Path | Dependencies | License / Provenance Notes |
|---|---|---|
| `tests/`, `qualification/`, `benchmark/` | Python 3.11+ stdlib only | 100% original synthetic fixtures & unit tests; excluded from customer ZIP. |
| `scripts/build_package.py`, `scripts/verify_package.py` | Python 3.11+ stdlib + local `git` CLI | 100% original packaging/verification tooling; excluded from customer ZIP. |
| `scripts/generate_commercial_assets.py` + `commercial/assets/*.png` | `Pillow` (`PIL`, HPND / MIT-CMU permissive license) + Windows host system font `consola.ttf` / `consolab.ttf` (Microsoft Consolas) | **Advisory Disclosure:** The 4 storefront PNGs are rasterized marketing images (NOT included in the customer ZIP and zero `.ttf` font files are redistributed). Standard licensed Windows desktop usage typically covers rasterized artwork, **however**, if Engineer Kirch requires 100% open-font provenance for commercial storefront graphics across all jurisdictions, re-render the 4 PNGs using an SIL Open Font License (OFL) monospace font (e.g., JetBrains Mono or IBM Plex Mono) before publication. |

---

## 3. Repository Visibility & Licensing Boundary Check

- **Current Repository Visibility:** `Kirch-Nairu/Break-Smith.forge` is **PUBLIC** (`isPrivate: false`).
  - **Commercial Risk Note:** Because the repository is currently public on GitHub while `break-smith/` contains the full paid-product skill files, anyone browsing the public repository can read `break-smith/` directly unless visibility or distribution boundaries are explicitly managed by the owner. (Per strict governance boundaries, repository visibility was **NOT** altered.)
- **Current License State:**
  - Repository root has **no** `LICENSE` file (default copyright: All Rights Reserved by Kirch Ivan Balite).
  - `break-smith/LICENSE.txt` explicitly states **All Rights Reserved — Commercial Licensing Status: Pending Owner Selection**.
  - Proposed proprietary commercial license terms have been drafted separately in [commercial/PROPOSED_COMMERCIAL_LICENSE.md](../../commercial/PROPOSED_COMMERCIAL_LICENSE.md) for Engineer Kirch's review and approval.

---

## 4. Exact License Activation Procedure (Upon Engineer Approval)

Once Engineer Kirch approves or edits the proposed commercial license terms:
1. Replace `break-smith/LICENSE.txt` with the owner-approved final license text (removing the `DRAFT` header).
2. Update the `license:` field in `break-smith/SKILL.md` YAML frontmatter to match the approved license identifier/title.
3. Commit the license update on a scoped commit, run `python scripts/build_package.py` and `python -O scripts/verify_package.py`, and record the newly generated ZIP SHA-256 checksum prior to commercial publication.
