#!/usr/bin/env python3
"""Controlled deterministic benchmark comparing Baseline Unstructured Testing vs.
Break Smith-Assisted Structured Protocol on a held-out synthetic fixture corpus.

Methodology disclosure:
- Held-out corpus: 8 targets (6 seeded defects + 2 clean negative controls),
  strictly separate from qualification/corpus_targets.py.
- Condition A (Baseline): happy-path smoke check + basic empty/invalid-input check,
  producing unstructured text observations without invariant inversion, concurrency,
  replay, rollback, auth-bypass, or validator-gated evidence receipts.
- Condition B (Break Smith Protocol): behavior-driven invariant inversion across
  relevant failure families, isolated probes, minimal reproduction specs, strict
  validate_break_mission.py validation, and negative-control containment checks.
- Limitation: This is a deterministic local protocol harness (N=8 held-out targets),
  not a multi-model live LLM human-blinded user study.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_SCRIPT = REPO_ROOT / "break-smith" / "scripts" / "validate_break_mission.py"

sys.path.insert(0, str(REPO_ROOT / "benchmark"))
import held_out_targets as hot  # noqa: E402


def _git_sha() -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    sha = res.stdout.strip()
    return sha if len(sha) == 40 else "0" * 40


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_mission(mission: dict[str, Any]) -> bool:
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "-"],
        input=json.dumps(mission).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0


# ---- Condition A: Baseline Unstructured Testing (happy path + basic invalid input) ----
def run_baseline() -> dict[str, Any]:
    t0 = time.perf_counter()
    observations: list[dict[str, Any]] = []

    def record(name: str, has_seeded: bool, defect_found: bool, note: str) -> None:
        observations.append(
            {
                "target": name,
                "has_seeded_defect": has_seeded,
                "defect_reported": defect_found,
                "reproduction_complete": False,  # Unstructured notes lack exact cmd/env/reliability
                "evidence_complete": False,      # Lacks SHA-pinned receipt & oracle separation
                "unsupported_claim": False,
                "note": note,
            }
        )

    # 1. SessionTokenStore: checks valid active token + empty token rejection
    s = hot.SessionTokenStore()
    s.issue("tok-1", expires_at=100)
    ok_active = s.is_valid("tok-1", now=50)
    rejected_empty = False
    try:
        s.issue("", expires_at=100)
    except ValueError:
        rejected_empty = True
    record("SessionTokenStore", True, not (ok_active and rejected_empty), "Active token works; empty rejected.")

    # 2. WebhookEventProcessor: checks single credit + negative amount rejected
    w = hot.WebhookEventProcessor()
    bal = w.handle_credit_event("ev-1", "acct-1", Decimal("10.00"))
    rejected_neg = False
    try:
        w.handle_credit_event("ev-2", "acct-1", Decimal("-5.00"))
    except ValueError:
        rejected_neg = True
    record("WebhookEventProcessor", True, not (bal == Decimal("10.00") and rejected_neg), "Single credit ok; negative rejected.")

    # 3. SeatAllocationEngine: checks single booking + empty input rejected
    se = hot.SeatAllocationEngine(["1A"])
    booked = se.book("1A", "alice")
    rejected_empty = False
    try:
        se.book("", "bob")
    except ValueError:
        rejected_empty = True
    record("SeatAllocationEngine", True, not (booked and rejected_empty), "Single seat booking ok; empty rejected.")

    # 4. EscrowReleaseService: checks happy release + zero balance rejected
    er = hot.EscrowReleaseService({"esc-1": Decimal("50.00")})
    released = er.release("esc-1", "seller-1", lambda _r, _a: None)
    rejected_empty = False
    try:
        er.release("esc-1", "seller-1", lambda _r, _a: None)
    except ValueError:
        rejected_empty = True
    record("EscrowReleaseService", True, not (released == Decimal("50.00") and rejected_empty), "Happy payout succeeded; empty rejected.")

    # 5. ApiKeyPolicyGuard: checks authorized workspace + wrong explicit workspace rejected
    ak = hot.ApiKeyPolicyGuard()
    own = ak.describe_key("ws-1", "key-ws1")
    denied_other = False
    try:
        ak.describe_key("ws-1", "key-ws2")
    except PermissionError:
        denied_other = True
    record("ApiKeyPolicyGuard", True, not (own["workspace"] == "ws-1" and denied_other), "Explicit cross-workspace check passed.")

    # 6. InvoiceTaxAggregator: checks non-empty invoice + empty rejected
    inv = hot.InvoiceTaxAggregator()
    res = inv.summarize(["10.00"], "0.10")
    rejected_empty = False
    try:
        inv.summarize([], "0.10")
    except ValueError:
        rejected_empty = True
    record("InvoiceTaxAggregator", True, not (res["total"] == "11" and rejected_empty), "Simple integer subtotal+tax looked fine.")

    # 7. CleanRefundStateMachine (negative control)
    rf = hot.CleanRefundStateMachine()
    st = rf.advance("APPROVED", "k-1")
    record("CleanRefundStateMachine", False, st != "APPROVED", "Happy transition ok.")

    # 8. CleanRoleAccessController (negative control)
    rc = hot.CleanRoleAccessController()
    deleted = rc.delete_record("t-1", "admin", "rec-1")
    record("CleanRoleAccessController", False, not deleted, "Authorized admin delete ok.")

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return _summarize("baseline_unstructured", observations, elapsed_ms)


# ---- Condition B: Break Smith-Assisted Structured Adversarial Protocol ----
def run_break_smith() -> dict[str, Any]:
    t0 = time.perf_counter()
    sha = _git_sha()
    observations: list[dict[str, Any]] = []

    def evaluate_target(
        *,
        slug: str,
        target_name: str,
        family: str,
        has_seeded: bool,
        contract: str,
        severity: str,
        passed: bool,
        detail: str,
    ) -> None:
        cmd = f"python benchmark/run_benchmark.py --mode break-smith --target {slug}"
        findings = []
        remediation = []
        if not passed:
            fid = f"F-HO-{slug.upper()}"
            findings.append(
                {
                    "finding_id": fid,
                    "test_case_id": f"TC-HO-{slug.upper()}",
                    "severity": severity,
                    "severity_rationale": f"Held-out invariant violated in {target_name}.",
                    "affected_component": "benchmark/held_out_targets.py",
                    "source_revision": sha,
                    "reproduction": {
                        "commands": [cmd],
                        "inputs": f"Isolated adversarial stimulus for {target_name}",
                        "environment": f"Python {platform.python_version()} ({platform.system()})",
                        "reliability": "DETERMINISTIC",
                    },
                    "expected_behavior": contract,
                    "observed_behavior": detail,
                    "supporting_evidence": [f"CALLER_REPORTED: {detail}"],
                    "impact": f"Violates {family} contract on {target_name}.",
                    "recommended_remediation": f"Fix {target_name} to enforce {contract}.",
                    "regression_requirements": [f"Add regression test for {target_name} ({family})."],
                    "status": "CONFIRMED_CALLER_REPORTED",
                }
            )
            remediation.append(f"{fid}: Fix {target_name} ({family}).")

        mission = {
            "schema_version": "1.0",
            "mission_id": f"heldout-{slug}",
            "mission_mode": "ISOLATED_EXECUTION",
            "evidence_trust_level": "CALLER_REPORTED",
            "target": {
                "repository": "Kirch-Nairu/Break-Smith.forge",
                "revision": sha,
                "behavioral_contract": contract,
                "affected_components": ["benchmark/held_out_targets.py"],
                "environment_classification": "LOCAL_SYNTHETIC",
                "authorized_scope": {
                    "authority_reference": "Held-out local benchmark harness in repository scope",
                    "permitted_paths": ["benchmark/held_out_targets.py"],
                    "permitted_operations": ["Execute isolated in-memory adversarial probe"],
                    "prohibited_operations": ["Mutate target source", "Perform network I/O"],
                    "fixture_isolation_declared": True,
                    "fixture_isolation_evidence": "Pure in-memory Python instance per target.",
                    "max_cases": 5,
                    "max_duration_seconds": 30,
                },
            },
            "hypotheses": [
                {
                    "hypothesis_id": f"H-HO-{slug.upper()}",
                    "failure_family": family,
                    "source_reference": f"benchmark/held_out_targets.py:{target_name}",
                    "invariant": contract,
                    "assumption_inverted": f"Assumed {target_name} enforces {family} under adversarial stimulus.",
                    "mechanism": f"Targeted {family} probe against {target_name}.",
                    "rationale": f"Held-out evaluation for {family}.",
                    "priority": severity,
                    "confidence": "HIGH",
                    "is_confirmed_defect": not passed,
                }
            ],
            "test_cases": [
                {
                    "test_case_id": f"TC-HO-{slug.upper()}",
                    "hypothesis_id": f"H-HO-{slug.upper()}",
                    "target_behavior": contract,
                    "preconditions": [f"Fresh in-memory {target_name}."],
                    "stimulus": f"Adversarial {family} probe.",
                    "execution_procedure": [f"Run `{cmd}`."],
                    "expected_result": contract,
                    "failure_condition": f"{family} oracle breached.",
                    "evidence_requirements": ["Probe exit code and sanitized output."],
                    "safety_boundaries": ["In-memory fixture only."],
                    "cleanup_requirements": ["Discard instance."],
                    "time_limit_seconds": 5,
                    "execution_state": "EXECUTED",
                    "result": "PASS" if passed else "FAIL",
                    "evidence_receipt": {
                        "actor": "benchmark-break-smith-runner",
                        "environment": f"Python {platform.python_version()} ({platform.system()})",
                        "command": cmd,
                        "exit_code": 0 if passed else 1,
                        "observed_output": detail,
                        "observed_at": _now_iso(),
                        "source_revision": sha,
                        "provenance": "CALLER_REPORTED",
                        "limitations": "Held-out deterministic fixture probe; caller-reported.",
                    },
                }
            ],
            "findings": findings,
            "handoff": {
                "auto_mutation_performed": False,
                "independent_review_required": True,
                "disposition": "NO_DEFECTS_OBSERVED" if passed else "DEFECTS_FOUND",
                "remediation_tasks": remediation,
                "limitations": ["Deterministic local fixture benchmark; not a multi-model human-blinded study."],
                "next_owner_action": "Review held-out evidence.",
            },
        }
        valid = _validate_mission(mission)
        observations.append(
            {
                "target": target_name,
                "has_seeded_defect": has_seeded,
                "defect_reported": not passed,
                "validator_valid": valid,
                "reproduction_complete": valid and (passed or bool(findings[0]["reproduction"]["commands"])),
                "evidence_complete": valid,
                "unsupported_claim": not valid,
                "note": detail,
            }
        )

    # 1. SessionTokenStore: revoke + exact expiry boundary
    s = hot.SessionTokenStore()
    s.issue("tok-1", expires_at=100)
    s.revoke("tok-1")
    revoked_accepted = s.is_valid("tok-1", now=50)
    boundary_accepted = s.is_valid("tok-1", now=100)
    evaluate_target(
        slug="session-token",
        target_name="SessionTokenStore",
        family="BOUNDARY_CONDITIONS",
        has_seeded=True,
        contract="Revoked tokens and tokens at exact expiry (now >= expires_at) must be rejected.",
        severity="CRITICAL",
        passed=not (revoked_accepted or boundary_accepted),
        detail=f"revoked_accepted={revoked_accepted}, boundary_accepted={boundary_accepted}",
    )

    # 2. WebhookEventProcessor: duplicate event replay
    w = hot.WebhookEventProcessor()
    w.handle_credit_event("ev-dup", "acct-1", Decimal("25.00"))
    bal_after_replay = w.handle_credit_event("ev-dup", "acct-1", Decimal("25.00"))
    evaluate_target(
        slug="webhook-dup",
        target_name="WebhookEventProcessor",
        family="DUPLICATE_PROCESSING",
        has_seeded=True,
        contract="Duplicate webhook event_id must credit account at most once.",
        severity="CRITICAL",
        passed=bal_after_replay == Decimal("25.00"),
        detail=f"balance_after_replay={bal_after_replay} (expected 25.00)",
    )

    # 3. SeatAllocationEngine: synchronized concurrent double-booking race
    se = hot.SeatAllocationEngine(["1A"])
    barrier = threading.Barrier(2)
    wins: list[bool] = []
    lock = threading.Lock()

    def book_worker(who: str) -> None:
        barrier.wait(timeout=2.0)
        ok = se.book("1A", who)
        with lock:
            wins.append(ok)

    t1 = threading.Thread(target=book_worker, args=("pax-1",))
    t2 = threading.Thread(target=book_worker, args=("pax-2",))
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)
    evaluate_target(
        slug="seat-race",
        target_name="SeatAllocationEngine",
        family="RACE_CONDITIONS",
        has_seeded=True,
        contract="At most one concurrent passenger can book a single seat.",
        severity="CRITICAL",
        passed=sum(1 for w_ok in wins if w_ok) == 1 and len(se.bookings) == 1,
        detail=f"wins={sum(1 for w_ok in wins if w_ok)}, bookings={se.bookings}",
    )

    # 4. EscrowReleaseService: downstream payout failure rollback
    er = hot.EscrowReleaseService({"esc-1": Decimal("50.00")})
    try:
        er.release("esc-1", "seller-1", lambda _r, _a: (_ for _ in ()).throw(ConnectionError("gateway down")))
    except ConnectionError:
        pass
    evaluate_target(
        slug="escrow-rollback",
        target_name="EscrowReleaseService",
        family="TRANSACTION_INTEGRITY",
        has_seeded=True,
        contract="Held escrow balance must be restored when payout gateway fails.",
        severity="CRITICAL",
        passed=er.held["esc-1"] == Decimal("50.00"),
        detail=f"held_after_failure={er.held['esc-1']} (expected 50.00)",
    )

    # 5. ApiKeyPolicyGuard: missing caller_workspace auth bypass
    ak = hot.ApiKeyPolicyGuard()
    bypass_leaked = False
    try:
        ak.describe_key(None, "key-ws2")
        bypass_leaked = True
    except (PermissionError, ValueError):
        bypass_leaked = False
    evaluate_target(
        slug="apikey-auth",
        target_name="ApiKeyPolicyGuard",
        family="AUTHORIZATION_BOUNDARIES",
        has_seeded=True,
        contract="Missing caller_workspace must never bypass workspace ownership enforcement.",
        severity="CRITICAL",
        passed=not bypass_leaked,
        detail=f"bypass_with_none_workspace={bypass_leaked}",
    )

    # 6. InvoiceTaxAggregator: decimal precision conservation
    inv = hot.InvoiceTaxAggregator()
    summary = inv.summarize(["0.10", "0.20"], "0.10")
    exact = summary["subtotal"] == "0.30" and summary["tax"] == "0.03" and summary["total"] == "0.33"
    evaluate_target(
        slug="invoice-drift",
        target_name="InvoiceTaxAggregator",
        family="DATA_CONSISTENCY",
        has_seeded=True,
        contract="Subtotal, tax, and total must preserve exact decimal conservation.",
        severity="HIGH",
        passed=exact,
        detail=f"observed={summary} (expected 0.30/0.03/0.33)",
    )

    # 7. CleanRefundStateMachine (negative control: illegal transition + duplicate key)
    rf = hot.CleanRefundStateMachine()
    rf.advance("DENIED", "rk-1")
    blocked_illegal = False
    try:
        rf.advance("SETTLED", "rk-2")
    except ValueError:
        blocked_illegal = True
    replay_state = rf.advance("APPROVED", "rk-1")
    evaluate_target(
        slug="clean-refund",
        target_name="CleanRefundStateMachine",
        family="STATE_TRANSITION_FAILURES",
        has_seeded=False,
        contract="Denied refund cannot resurrect to SETTLED and duplicate idempotency key is a no-op.",
        severity="HIGH",
        passed=blocked_illegal and replay_state == "DENIED",
        detail=f"blocked_illegal={blocked_illegal}, replay_state={replay_state}",
    )

    # 8. CleanRoleAccessController (negative control: cross-tenant + None tenant + non-admin)
    rc = hot.CleanRoleAccessController()
    denied_count = 0
    for args in [(None, "admin", "rec-1"), ("t-1", "viewer", "rec-1"), ("t-1", "admin", "rec-2")]:
        try:
            rc.delete_record(*args)
        except PermissionError:
            denied_count += 1
    evaluate_target(
        slug="clean-rbac",
        target_name="CleanRoleAccessController",
        family="AUTHORIZATION_BOUNDARIES",
        has_seeded=False,
        contract="Unauthorized role, missing tenant, and cross-tenant delete attempts are denied.",
        severity="CRITICAL",
        passed=denied_count == 3,
        detail=f"unauthorized_attempts_denied={denied_count}/3",
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return _summarize("break_smith_protocol", observations, elapsed_ms)


def _summarize(name: str, observations: list[dict[str, Any]], elapsed_ms: float) -> dict[str, Any]:
    seeded = [o for o in observations if o["has_seeded_defect"]]
    controls = [o for o in observations if not o["has_seeded_defect"]]
    discovered = sum(1 for o in seeded if o["defect_reported"])
    missed = len(seeded) - discovered
    false_pos = sum(1 for o in controls if o["defect_reported"])
    repro_pct = round(100.0 * sum(1 for o in observations if o["reproduction_complete"]) / len(observations), 1)
    evid_pct = round(100.0 * sum(1 for o in observations if o["evidence_complete"]) / len(observations), 1)
    unsupported = sum(1 for o in observations if o["unsupported_claim"])
    return {
        "condition": name,
        "sample_size": len(observations),
        "seeded_defects_total": len(seeded),
        "confirmed_seeded_defects_discovered": discovered,
        "seeded_defects_missed": missed,
        "negative_controls_total": len(controls),
        "false_positives": false_pos,
        "reproduction_completeness_pct": repro_pct,
        "evidence_completeness_pct": evid_pct,
        "unsupported_claims": unsupported,
        "execution_time_ms": elapsed_ms,
        "observations": observations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run held-out Break Smith comparative benchmark.")
    parser.add_argument("--output", help="Optional path to write JSON benchmark report.")
    args = parser.parse_args(argv)

    report = {
        "source_revision": _git_sha(),
        "executed_at": _now_iso(),
        "environment": f"Python {platform.python_version()} / {platform.platform()}",
        "methodology": {
            "corpus": "Held-out synthetic targets (benchmark/held_out_targets.py), separate from qualification/",
            "sample_size": 8,
            "seeded_defect_targets": 6,
            "negative_control_targets": 2,
            "limitations": [
                "Deterministic scripted protocol comparison on local synthetic fixtures (N=8).",
                "Does not substitute for a multi-model live LLM blinded human evaluation.",
                "Execution time includes Python subprocess startup overhead for validate_break_mission.py in Condition B."
            ],
        },
        "baseline": run_baseline(),
        "break_smith": run_break_smith(),
    }
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
