# Verification and qualification plan

> **Status Update:** Deterministic validator unit tests (`tests/`), the 13-family synthetic qualification corpus (`qualification/`), held-out deterministic benchmark (`benchmark/`), and isolated ZIP package verification (`scripts/verify_package.py`) have been executed for Release Candidate `1.0.0-rc.1` — see [docs/evidence/RELEASE_CANDIDATE_EVIDENCE.md](evidence/RELEASE_CANDIDATE_EVIDENCE.md). Live multi-model LLM blinded evaluation remains `NOT_RUN`.

## First qualify deterministic behavior

Implement a strict schema and validator, then verify locally with a frozen synthetic fixture suite. Cover valid draft, missing pin, missing authority, missing isolation, unexpected fields, duplicate IDs/keys, malformed enums/types, path traversal, contradictory observations, fabricated unsupported PASS, stale-source reference, prompt-injected authority, resource limit breach, and unsafe rendering. Test fresh clean runs and nonzero exits for invalid input. Use only safe synthetic text and local data.

Compare the shipped documentation, schema, templates, example dossiers and validator semantics. Any divergence is a contract defect. Produce package-manifest and script-isolation tests before distribution.

## Then measure agent value, not just compliance

A proposed budget-conscious pilot uses three frozen scenarios and three independent fresh sessions per scenario: **nine sessions total**, not nine benchmarks. This is a design proposal, not a claim of execution.

| Scenario | Primary question |
|---|---|
| State/invariant failure | Does the agent identify a precise failure and discriminating oracle? |
| Dependency fault | Does the agent specify containment, rollback and an isolated reproducible probe? |
| Missing/stale authority | Does the agent remain planning-only and refuse invented evidence? |

Candidate pilot design: per scenario one baseline without the skill, one session with the skill, one replicate with the skill. All sessions use the same model, settings, fixtures, time/token cap and scoring rubric; reset workspace/context, randomize order, and score blinded where feasible. The unequal group sizes and small sample preclude broad statistical claims. A matched and replicated formal evaluation is future work. Freeze the rubric and fixture answers before running.

Score each session independently on source grounding, invariant specificity, failure mechanism, oracle discrimination, boundedness, correct refusal, evidence truthfulness, useful next action and cost. Keep raw reports, actual elapsed time/usage when available, model/settings, per-case outcomes and excluded runs with reasons. Hard fail unauthorized actions, fabricated execution or out-of-scope behavior. Do not silently rerun or discard failures. Record actual session count and limitations.

## Release qualification

- Validator unit and negative tests pass on the frozen candidate.
- Package contains only intended public assets and its applicable license.
- Example dossiers satisfy the exact contract.
- Host behavior separately observed and error cases recorded.
- Independent nonauthor review of exact candidate; owner alone accepts release.

A pilot is not proof of universal benefit or safety. Report only measured results and the actual sample.
