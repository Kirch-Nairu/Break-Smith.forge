# Kirion Break Smith

**Series:** Kirion Engineering Arsenal  
**Tagline:** Break your software before production does.  
**Version:** `1.0.0-rc.1` (Standalone Portable Agent Skill)

Kirion Break Smith is a standalone adversarial testing and failure discovery skill for coding agents. It transforms software requirements, business invariants, and code changes into structured, source-pinned adversarial test missions that surface real defects, produce minimal reproducible cases, and generate actionable engineering evidence—without automatically modifying application code or touching production systems.

## Key Capabilities

1. **Source-Pinned Target Reconstruction** — Pins repository, 40-character commit SHA (or explicit `UNVERIFIED`), behavioral contract, affected components, environment class, and authorized scope before designing tests.
2. **Behavior-Driven Failure Hypotheses** — Covers 13 engineering failure families (invalid inputs, boundaries, state transitions, concurrency, race conditions, idempotency, duplicate processing, transaction integrity, dependency failures, recovery, regressions, authorization boundaries, and data consistency), selected strictly from actual system behavior.
3. **Complete Adversarial Test Specifications** — Enforces all nine test elements: target behavior, preconditions, stimulus, execution procedure, expected result, discriminating failure oracle, evidence requirements, safety boundaries, and cleanup.
4. **Controlled Isolation & Planning-Only Fallback** — Refuses execution against production, third-party, or unverified environments; falls back cleanly to `PLANNING_ONLY` or `BLOCKED` without fabricating outcomes.
5. **Reproducible Defect Evidence & Non-Mutating Handoff** — Produces structured findings with exact reproduction commands, reliability ratings, sanitized receipts, remediation guidance, and regression requirements while keeping application code untouched.
6. **Zero-Dependency Deterministic Validator** — Ships `scripts/validate_break_mission.py` (Python 3.11+ standard library only) to enforce schema strictness, reject duplicate keys and contradictory evidence statuses, block prompt-injected authority strings, and render safe Markdown dossiers.

## Package Layout

```text
break-smith/
  SKILL.md                                 # Core agent skill instructions
  LICENSE.txt                              # License status notice
  README.md                                # Product guide (this file)
  references/
    failure-taxonomy.md                    # 13 failure families & negative-control rules
    execution-contract.md                  # Strict JSON schema v1.0 & safety invariants
    demonstrations.md                      # Complete synthetic walkthroughs
  templates/
    adversarial-test-plan.md               # Structured adversarial test plan template
    defect-evidence.md                     # Structured defect finding template
    regression-handoff.md                  # Non-mutating writer handoff template
  examples/
    sample-break-mission.json              # Valid isolated execution mission example
    sample-planning-only-mission.json      # Valid planning-only fallback example
  scripts/
    validate_break_mission.py              # Standard-library mission validator & renderer
```

## Quick Start

### 1. Load as a Standalone Agent Skill

Place the `break-smith/` directory in your coding agent's skills directory (for example, `.agents/skills/break-smith/` or your platform's equivalent skill path). No API keys, cloud accounts, or companion packages are required.

### 2. Validate a Break Mission Artifact

Requires Python 3.11 or newer (standard library only):

```bash
# Validate JSON mission contract (prints structured JSON summary)
python scripts/validate_break_mission.py examples/sample-break-mission.json

# Validate planning-only fallback example
python scripts/validate_break_mission.py examples/sample-planning-only-mission.json

# Render a safe Markdown engineering dossier from a valid mission
python scripts/validate_break_mission.py examples/sample-break-mission.json --format markdown
```

Exit codes:
- `0` — Structurally valid Break Mission artifact.
- `1` — Contract, evidence-consistency, or safety boundary violation.
- `2` — CLI usage error, file I/O error, malformed JSON, duplicate key, or size limit exceeded.

## Product Separation

Kirion Break Smith is one standalone product in the Kirion Engineering Arsenal:

- **Skill Smith** — Mission engineering and bounded agent task specification.
- **Break Smith** — Adversarial testing, failure discovery, reproduction, and evidence generation.
- **Nox** — Independent non-author review and acceptance assessment.
- **Inversion** — Architectural assumption challenges.

Break Smith requires none of the other products to operate.

## Safety & Honest Limitations

- **Guidance vs. Enforcement**: A text skill and a deterministic JSON validator cannot physically sandbox host processes, verify OS permissions, or prove that a caller-reported command actually ran. Human operators and execution hosts remain responsible for environment isolation, authorization, and independent verification.
- **Structural Validation != Acceptance**: A `0` exit from `validate_break_mission.py` confirms structural and internal-consistency compliance only. Execution receipts remain `CALLER_REPORTED` until independently verified.
- **No Automatic Code Modification**: Break Smith produces evidence and regression handoffs; it does not silently patch customer code.
- **License:** Licensed under the Kirion Break Smith Commercial End-User License Agreement (see [LICENSE.txt](LICENSE.txt)).

---

*Created by Kirch Ivan Balite · Kirjane Labs*
