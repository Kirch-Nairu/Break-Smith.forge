# PROPOSED PROPRIETARY COMMERCIAL LICENSE — KIRION BREAK SMITH

> **STATUS: DRAFT PROPOSAL FOR ENGINEER APPROVAL ONLY — NOT YET IN EFFECT.**  
> This draft confers **zero** license grant until formally approved, finalized (with legal review as desired by the owner), and placed into `break-smith/LICENSE.txt` by Engineer Kirch Ivan Balite.

---

## KIRION BREAK SMITH — COMMERCIAL END-USER LICENSE AGREEMENT (PROPOSED DRAFT)

**Copyright (c) 2026 Kirch Ivan Balite / Kirjane Labs. All rights reserved.**

This Commercial End-User License Agreement ("Agreement") governs your use of **Kirion Break Smith** (including `SKILL.md`, reference documentation, Markdown templates, example artifacts, and the bundled `validate_break_mission.py` utility, collectively the "Software"), distributed by Kirch Ivan Balite / Kirjane Labs ("Licensor") through Agensi or another authorized storefront.

By downloading, installing, or using the Software after purchasing a valid license, you ("Licensee") agree to the terms below.

### 1. License Tiers & Grant of Rights

Subject to full payment of applicable fees and compliance with this Agreement, Licensor grants Licensee a non-exclusive, non-transferable, non-sublicensable, perpetual license for the purchased major release (`1.x`) strictly according to the purchased tier:

- **Individual / Solo Developer License (1 Seat):** Permits one (1) named individual to install and use the Software across their personal or work coding-agent environments on any number of their own machines for personal, freelance, or commercial software development projects.
- **Team / Organization Seat Pack (Up to 10 Seats, or Seat Count Specified at Purchase):** Permits the purchasing legal entity to deploy and use the Software across internal repositories and coding-agent environments for up to the licensed number of individual engineers within the same organization.

### 2. Permitted Uses

Licensee may:
- Load `break-smith/` into local or CI coding-agent environments operated by licensed seat holders.
- Run `scripts/validate_break_mission.py` in local development or private CI pipelines to validate Break Mission artifacts.
- Customize templates or examples strictly for Licensee's own internal engineering workflows.
- Retain and share generated test plans, defect dossiers, and regression handoffs produced while using the Software.

### 3. Restrictions & Prohibited Uses

Licensee may **NOT**:
- Redistribute, resell, sublicense, rent, lease, lend, publish, or publicly host the Software (in whole or in part, modified or unmodified) in public repositories, public skill directories, competing marketplaces, or commercial SaaS wrappers.
- Remove, alter, or obscure copyright notices, product attribution, or license notices in the Software.
- Use the Software to conduct unauthorized testing, intrusion attempts, denial-of-service attacks, credential abuse, or destructive operations against production systems, third-party services, or targets without explicit legal authorization.
- Misrepresent structural validation output (`validate_break_mission.py`) as independent security certification, compliance attestation, or Licensor warranty.

### 4. Safety, Isolation & Non-Warranty Disclaimer

THE SOFTWARE IS PROVIDED **"AS IS"**, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, OR ABSENCE OF SOFTWARE DEFECTS.

Licensee acknowledges and agrees that:
- Kirion Break Smith is a portable guidance skill and deterministic structural schema validator; it does **not** enforce operating-system sandboxing, network isolation, identity verification, or runtime supervision.
- Licensee bears sole responsibility for verifying authorization, isolating test fixtures, protecting secrets/personal data, and independently reviewing all agent-generated findings and code changes prior to release.
- Passing validation or adversarial probes does not guarantee that Licensee's software is defect-free or production-safe.

### 5. Limitation of Liability

TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW, IN NO EVENT SHALL LICENSOR BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL, EXEMPLARY, OR PUNITIVE DAMAGES, OR ANY LOSS OF DATA, REVENUE, PROFITS, OR BUSINESS INTERRUPTION ARISING OUT OF OR RELATED TO USE OF THE SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGES. LICENSOR'S AGGREGATE LIABILITY UNDER THIS AGREEMENT SHALL NOT EXCEED THE TOTAL LICENSE FEE ACTUALLY PAID BY LICENSEE FOR THE SOFTWARE IN THE TWELVE (12) MONTHS PRECEDING THE CLAIM.

### 6. Intellectual Property & Reservation of Rights

Licensor retains all right, title, and interest in and to the Software, including the **Kirion** and **Break Smith** names, visual assets, documentation, and code. All rights not expressly granted herein are reserved.

### 7. Termination

This Agreement terminates automatically without notice if Licensee materially breaches Section 3 (Restrictions). Upon termination, Licensee must cease using and destroy all copies of the Software (generated engineering dossiers for Licensee's own software remain Licensee's property).

### 8. Governing Law

This Agreement shall be governed by and construed in accordance with the laws of `[INSERT JURISDICTION — e.g., Republic of the Philippines / owner-designated jurisdiction]`, without regard to conflict-of-law principles.

---

*Note to Engineer Kirch Ivan Balite: Before adopting this draft for live commercial sales, fill in Section 8 (Governing Law jurisdiction), confirm seat count limits for the Team tier, and optionally have legal counsel review jurisdiction-specific consumer/refund clauses alongside Agensi's marketplace terms.*
