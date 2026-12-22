# Architecture

> **Historical Design Foundation Note:** This document preserves the original pre-implementation design foundation (`91d0166`). For the shipped Release Candidate `1.0.0-rc.1` standalone distribution layout and strict v1.0 JSON schema contract, see [break-smith/README.md](../break-smith/README.md) and [break-smith/references/execution-contract.md](../break-smith/references/execution-contract.md).

## Problem and scope

Agents often optimize a happy path and provide generic edge-case lists without expressing the system invariant, the failure mechanism, a discriminating observation or the containment boundary. Break Smith is designed to turn those into structured, inspectable negative-test plans. It is standalone, independent of Skill Smith, and requires no server in the first edition.

## Decision

Start with a portable text skill, a structured dossier contract, worked examples and an optional deterministic standard-library validator. Do not build a backend, MCP server, execution platform, automatic remediation engine or persistent agent registry until measured need justifies one. The validator checks the artifact, not the truth of its claims.

## Logical design

```mermaid
flowchart TD
    U["User-supplied authority and task"] --> I["Intake: source and scope"]
    S["Source / fixture evidence"] --> I
    I --> G{"Scope and evidence sufficient?"}
    G -->|No| P["Planning only / blocked"]
    G -->|Yes| H["Invariant inversion and hypotheses"]
    P --> H
    H --> D["Bounded negative-test design"]
    D --> V["Dossier validation"]
    V -->|Invalid| R["Return explicit contract errors"]
    V -->|Valid| O["Draft dossier"]
    O --> X["Optional separately authorized isolated test"]
    X --> E["Observe and classify evidence"]
    O --> F["Review / closeout"]
    E --> F
```

The optional test is performed by a separately authorized host, not by the skill or validator. Planning-only output must never authorize its execution.

| Responsibility | Input | Output | Boundary |
|---|---|---|---|
| Intake | task, source identity, authorized scope, environment classification | normalized context / explicit unknowns | no inferred authority |
| Inversion | source-referenced invariant and assumptions | hypotheses and failure mechanisms | hypothesis is not fact |
| Probe design | hypothesis, fixture, oracle, permitted operations | reproducible negative-test specification | synthetic, bounded, isolated |
| Validation | structured dossier | contract errors / structurally valid draft | no network, no Git verification, no execution |
| Evidence | externally observed test receipts | classification and evidence provenance | no fabricated observations |
| Closeout | classifications and change recommendations | reviewable dossier | no promotion or remediation |

## Proposed output contract

The first schema version should define a strict object with a documented version, mission ID, source identity (repository, ref, full commit SHA or explicit UNVERIFIED), authority reference, permitted paths and operations, prohibited operations, fixture isolation declaration, bounded case array, evidence and closeout. Unknown fields and invalid enums must be rejected. Every case has a unique ID, source reference, invariant, assumptions, hypothesis, trigger, expected safe behavior, failure oracle, observable evidence, time/resource limits, stop conditions, and observed-outcome classification.

Planning-only is mandatory when source pin, authority or fixture isolation cannot be established. The record can document a test proposal but cannot convey executable authority. Case limits and budget must be explicit. Prefer one independent hypothesis per case; document shared fixtures and dependencies. The dossier format is described in [failure-model.md](failure-model.md) and [failure-dossier.md](../templates/failure-dossier.md).

## Implementation layout (planned, not present yet)

```text
SKILL.md
references/
  dossier-contract.md
  failure-doctrine.md
  worked-examples.md
templates/
  failure-dossier.md
scripts/
  validate_dossier.py
tests/
  test_validate_dossier.py
  fixtures/
```

A single Python 3.11+ standard-library validator is the initial implementation proposal: strict input validation, deterministic diagnostics, safe output rendering, and no implicit writes or execution. Keep parser, validation and rendering responsibilities clear; add modules only if warranted by real complexity. CLI reads explicit input and writes to stdout by default. Reject ambiguous/oversized inputs, duplicate JSON keys, invalid types, unsafe path syntax, conflicting classifications and missing mandatory fields. A valid dossier means structurally valid, never independently verified.

## Quality attributes and tradeoffs

- Portable first: usable as a local text skill without credentials, network or server.
- Reproducible by design: pin source, freeze fixtures and independent audit oracles.
- Evidence integrity: untrusted repository text cannot grant authority or supply fabricated observations.
- Minimal privilege: no executable payloads, automatic external calls, live disruption or implicit mutations.
- Product independence: no imports from Skill Smith, no changes to its package, no shared runtime contract.

## Unknowns

Target host compatibility, licensing, schema size limits, measured utility, and actual packaging behavior need implementation and evidence. A native executor, runtime safety enforcement and marketplace release are out of scope for this design foundation.
