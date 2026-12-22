<div align="center">

# KIRION BREAK SMITH

**BREAK YOUR SOFTWARE BEFORE PRODUCTION DOES.**

*The inverse discipline of engineering — Kirion Engineering Arsenal.*

[Standalone Skill](break-smith/SKILL.md) · [Architecture](docs/architecture.md) · [Failure Doctrine](docs/failure-model.md) · [Safety Boundary](SECURITY.md) · [Qualification](docs/qualification.md) · [Commercial Listing](commercial/AGENSI_LISTING.md)

**RELEASE CANDIDATE `1.0.0-rc.1` — Writer-verified; independent review and owner acceptance pending**

</div>

---

> A system is not proven by the path it was built to follow. It is understood by the boundaries at which that path ceases to hold.

## The discipline

Most engineering begins with a question: **How do we make this work?**

Break Smith begins with its inverse: **Under what conditions does it stop working, how would we know, and what must remain true when it fails?**

**Kirion Break Smith** is a standalone, portable Agent Skill (`break-smith/SKILL.md`) paired with a zero-dependency Python 3.11+ deterministic mission validator (`break-smith/scripts/validate_break_mission.py`). It transforms software requirements and implementation changes into source-pinned failure hypotheses, isolated adversarial tests, minimal reproducible defect cases, and non-mutating engineering handoffs.

### Product separation

- **Skill Smith**: Mission engineering and bounded task authoring.
- **Break Smith** *(this repository)*: Adversarial testing, failure discovery, reproduction, and defect evidence generation.
- **Nox**: Independent review and acceptance assessment.
- **Inversion**: Architectural assumption challenges.

Break Smith requires no subscription, external API, hosted backend, or companion Kirion product.

## The six-stage forge

```mermaid
flowchart LR
    A["01 · Reconstruct target"] --> B["02 · Generate failure hypotheses"]
    B --> C["03 · Construct adversarial tests"]
    C --> D["04 · Execute in isolation (or plan-only)"]
    D --> E["05 · Reproduce & record evidence"]
    E --> F["06 · Validate & hand off (non-mutating)"]
```

## Quick start (standalone distribution)

```bash
# Validate a sample isolated-execution mission
python break-smith/scripts/validate_break_mission.py break-smith/examples/sample-break-mission.json

# Validate a planning-only safety fallback mission
python break-smith/scripts/validate_break_mission.py break-smith/examples/sample-planning-only-mission.json

# Render a safe Markdown engineering dossier
python break-smith/scripts/validate_break_mission.py break-smith/examples/sample-break-mission.json --format markdown
```

## Verification, qualification & packaging (development tooling)

Development tests, synthetic qualification fixtures, held-out benchmark fixtures, and packaging scripts live strictly outside the `break-smith/` customer distribution:

```bash
# 1. Unit & distribution-integrity regression tests
python -m unittest discover -s tests -v

# 2. Synthetic qualification corpus (13/13 failure families, 13 negative controls, PLANNING_ONLY + BLOCKED, 19 malformed artifacts)
python qualification/run_qualification.py

# 3. Held-out comparative benchmark (N=8 held-out targets: baseline vs. Break Smith protocol)
python benchmark/run_benchmark.py

# 4. Build Agensi-compatible ZIP & verify via isolated clean extraction
python scripts/build_package.py
python scripts/verify_package.py
```

## Repository map

| Path | Purpose |
|---|---|
| [break-smith/](break-smith/README.md) | Standalone Agensi-compatible customer distribution (`SKILL.md`, validator, references, templates, examples) |
| [docs/architecture.md](docs/architecture.md) | Design foundation and component boundaries |
| [docs/failure-model.md](docs/failure-model.md) | Failure doctrine and evidence semantics |
| [docs/qualification.md](docs/qualification.md) | Verification and evaluation methodology |
| [docs/worked-examples.md](docs/worked-examples.md) | Foundation worked scenarios |
| [docs/roadmap.md](docs/roadmap.md) | Staged implementation milestones |
| [docs/evidence/RELEASE_CANDIDATE_EVIDENCE.md](docs/evidence/RELEASE_CANDIDATE_EVIDENCE.md) | Consolidated writer-side verification, qualification, benchmark, and corrective-loop evidence |
| [docs/evidence/INDEPENDENT_REVIEW_HANDOFF.md](docs/evidence/INDEPENDENT_REVIEW_HANDOFF.md) | Non-author reviewer & Engineer acceptance handoff |
| [SECURITY.md](SECURITY.md) | Containment, refusal boundaries, and responsible use |
| [tests/](tests/test_validate_break_mission.py) | Deterministic validator & distribution-integrity unit tests |
| [qualification/](qualification/run_qualification.py) | Reproducible synthetic qualification corpus & malformed-artifact checks |
| [benchmark/](benchmark/run_benchmark.py) | Held-out comparative protocol benchmark (separate from qualification) |
| [commercial/AGENSI_LISTING.md](commercial/AGENSI_LISTING.md) | Prepared Agensi marketplace listing and visual identity assets (unpublished) |
| [scripts/build_package.py](scripts/build_package.py) | Reproducible ZIP packager & manifest generator |
| [scripts/verify_package.py](scripts/verify_package.py) | Isolated clean-extraction package verifier |

## Boundaries & release status

- **Non-Mutating:** Break Smith never automatically edits customer application source code (`auto_mutation_performed: false`).
- **Guidance vs. Enforcement:** A portable text skill and JSON validator verify structural contract integrity; they do not enforce OS sandboxing or confer independent acceptance.
- **Owner Authority:** Commercial EULA is activated in [break-smith/LICENSE.txt](break-smith/LICENSE.txt); independent acceptance, merge to `main`, and marketplace publication remain strictly reserved for Engineer Kirch Ivan Balite.

**Created by Kirch Ivan Balite · Kirjane Labs**

*Adapt. Automate. Evolve.*
