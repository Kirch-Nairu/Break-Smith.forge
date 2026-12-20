<div align="center">

# KIRION BREAK SMITH

**FORGE THE FAILURE. TEMPER THE SYSTEM.**

*The inverse discipline of engineering.*

[Architecture](docs/architecture.md) · [Failure doctrine](docs/failure-model.md) · [Safety boundary](SECURITY.md) · [Roadmap](docs/roadmap.md)

**DESIGN FOUNDATION — implementation and qualification pending**

</div>

---

> A system is not proven by the path it was built to follow. It is understood by the boundaries at which that path ceases to hold.

## The discipline

Most engineering begins with a question: **How do we make this work?**

Break Smith begins with its inverse: **Under what conditions does it stop working, how would we know, and what must remain true when it fails?**

Kirion Break Smith is a proposed failure-first engineering skill for coding agents. It turns source-grounded assumptions and invariants into bounded negative-test plans, explicit failure oracles, containment rules and evidence dossiers. Its purpose is to make failure actionable before release, rather than celebrate breakage for its own sake.

It is a separate product from [Kirion Skill Smith](https://github.com/Kirch-Nairu/Skill-Smith.forge). Skill Smith focuses on authoring bounded mission guidance; Break Smith focuses on investigating failure boundaries. Neither will be a required dependency of the other.

## The forge

```mermaid
flowchart LR
    A["01 · Observe the system"] --> B["02 · Invert the invariant"]
    B --> C["03 · Forge a failure hypothesis"]
    C --> D["04 · Specify the controlled probe"]
    D --> E["05 · Observe and classify"]
    E --> F["06 · Preserve evidence and retire"]
```

Each stage must answer a real engineering question:

| Stage | Question |
|---|---|
| Observe | What behavior and source are actually in scope? |
| Invert | Which assumption would have to be false for the invariant to fail? |
| Forge | What condition could expose that weakness, and what evidence would distinguish it? |
| Temper | Can the condition be reproduced safely in an authorized isolated fixture? |
| Judge | Did we observe the hypothesized failure, expected containment, or an inconclusive result? |
| Record | What is known, what is untested, and what should be investigated next? |

## What the first edition is intended to produce

- A precise, source-pinned failure hypothesis rather than generic advice.
- A prioritized failure map covering boundaries, invalid state, dependency faults, retries, stale data and violated assumptions.
- An isolated negative-test specification with expected behavior, oracle, stop conditions and resource budget.
- A failure dossier distinguishing observed behavior from proposed experiments.
- An actionable remediation hypothesis and regression-test recommendation, without automatically modifying the target.

## Example: a duplicate checkout

**Invariant:** the same accepted transaction identifier must not decrement inventory twice.

**Inversion:** a retry after an ambiguous response causes the same logical operation to be applied again.

**Controlled probe:** exercise a synthetic local transaction fixture twice with the same identifier, simulating a replay. Observe the persisted transaction count and stock delta.

**Oracle:** one logical transaction and exactly one decrement. A second decrement would violate the invariant; a rejected or deduplicated retry may demonstrate containment.

**Status:** illustrative only. No experiment was executed.

More scenarios: [Worked examples](docs/worked-examples.md).

## Boundaries

Break Smith's planned standalone edition is guidance-first. It will not claim to enforce sandboxing, verify live authority, execute experiments, or guarantee correctness merely because an agent reads the skill. Testing is limited to explicitly authorized, isolated, disposable fixtures. No production disruption, real account abuse, external targeting or automatic fixes.

## Repository map

| Path | Purpose |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Design and component boundaries |
| [docs/failure-model.md](docs/failure-model.md) | Hypotheses, classification and evidence semantics |
| [docs/worked-examples.md](docs/worked-examples.md) | Synthetic negative-test illustrations |
| [docs/qualification.md](docs/qualification.md) | Verification and benchmark design |
| [docs/roadmap.md](docs/roadmap.md) | Staged implementation plan |
| [templates/failure-dossier.md](templates/failure-dossier.md) | Proposed output format |
| [SECURITY.md](SECURITY.md) | Containment and responsible use |

## State of the forge

This repository currently documents the intended product. There is no runnable Break Smith skill, validator, service, benchmark result or published package yet. Implementation and qualification are separate milestones; licensing and distribution terms remain to be decided by the owner.

**Created by Kirch Ivan Balite · Kirjane Labs**

*Adapt. Automate. Evolve.*
