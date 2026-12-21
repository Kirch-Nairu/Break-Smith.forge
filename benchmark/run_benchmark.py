#!/usr/bin/env python3
"""Controlled deterministic benchmark comparing Scripted Happy-Path Smoke Baseline
vs. Break Smith-Assisted Structured Protocol on a held-out synthetic fixture corpus.

Supports both full benchmark execution and single-target reproduction via:
  python benchmark/run_benchmark.py --mode break-smith --target <slug>
  python benchmark/run_benchmark.py --mode baseline --target <slug>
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
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "UNVERIFIED"
    sha = res.stdout.strip()
    if res.returncode == 0 and len(sha) == 40:
        return sha
    return "UNVERIFIED"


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


# ---- Individual Baseline Smoke Probes (Happy Path + Basic Empty/Invalid Check) ----
def _baseline_session_token() -> tuple[bool, str]:
    s = hot.SessionTokenStore()
    s.issue("tok-1", expires_at=100)
    ok_active = s.is_valid("tok-1", now=50)
    rejected_empty = False
    try:
        s.issue("", expires_at=100)
    except ValueError:
        rejected_empty = True
    return ok_active and rejected_empty, "Active token works; empty rejected."


def _baseline_webhook_dup() -> tuple[bool, str]:
    w = hot.WebhookEventProcessor()
    bal = w.handle_credit_event("ev-1", "acct-1", Decimal("10.00"))
    rejected_neg = False
    try:
        w.handle_credit_event("ev-2", "acct-1", Decimal("-5.00"))
    except ValueError:
        rejected_neg = True
    return bal == Decimal("10.00") and rejected_neg, "Single credit ok; negative rejected."


def _baseline_seat_race() -> tuple[bool, str]:
    se = hot.SeatAllocationEngine(["1A"])
    booked = se.book("1A", "alice")
    rejected_empty = False
    try:
        se.book("", "bob")
    except ValueError:
        rejected_empty = True
    return booked and rejected_empty, "Single seat booking ok; empty rejected."


def _baseline_escrow_rollback() -> tuple[bool, str]:
    er = hot.EscrowReleaseService({"esc-1": Decimal("50.00")})
    released = er.release("esc-1", "seller-1", lambda _r, _a: None)
    rejected_empty = False
    try:
        er.release("esc-1", "seller-1", lambda _r, _a: None)
    except ValueError:
        rejected_empty = True
    return released == Decimal("50.00") and rejected_empty, "Happy payout succeeded; empty rejected."


def _baseline_apikey_auth() -> tuple[bool, str]:
    ak = hot.ApiKeyPolicyGuard()
    own = ak.describe_key("ws-1", "key-ws1")
    denied_other = False
    try:
        ak.describe_key("ws-1", "key-ws2")
    except PermissionError:
        denied_other = True
    return own["workspace"] == "ws-1" and denied_other, "Explicit cross-workspace check passed."


def _baseline_invoice_drift() -> tuple[bool, str]:
    inv = hot.InvoiceTaxAggregator()
    res = inv.summarize(["10.00"], "0.10")
    rejected_empty = False
    try:
        inv.summarize([], "0.10")
    except ValueError:
        rejected_empty = True
    return res["total"] == "11" and rejected_empty, "Simple integer subtotal+tax looked fine."


def _baseline_clean_refund() -> tuple[bool, str]:
    rf = hot.CleanRefundStateMachine()
    st = rf.advance("APPROVED", "k-1")
    return st == "APPROVED", "Happy transition ok."


def _baseline_clean_rbac() -> tuple[bool, str]:
    rc = hot.CleanRoleAccessController()
    deleted = rc.delete_record("t-1", "admin", "rec-1")
    return deleted, "Authorized admin delete ok."


# ---- Individual Break Smith Adversarial Probes ----
def _bs_session_token() -> tuple[bool, str]:
    s = hot.SessionTokenStore()
    s.issue("tok-revoked", expires_at=100)
    s.revoke("tok-revoked")
    revoked_accepted = s.is_valid("tok-revoked", now=50)
    # Separate unrevoked token ensures expiry boundary is tested independently of revocation
    s.issue("tok-expiry", expires_at=100)
    boundary_accepted = s.is_valid("tok-expiry", now=100)
    passed = (not revoked_accepted) and (not boundary_accepted)
    return passed, f"revoked_accepted={revoked_accepted}, unrevoked_boundary_accepted={boundary_accepted}"


def _bs_webhook_dup() -> tuple[bool, str]:
    w = hot.WebhookEventProcessor()
    w.handle_credit_event("ev-dup", "acct-1", Decimal("25.00"))
    bal_after_replay = w.handle_credit_event("ev-dup", "acct-1", Decimal("25.00"))
    return bal_after_replay == Decimal("25.00"), f"balance_after_replay={bal_after_replay} (expected 25.00)"


def _bs_seat_race() -> tuple[bool, str]:
    se = hot.SeatAllocationEngine(["1A"])
    barrier = threading.Barrier(2)
    wins: list[bool] = []
    errors: list[str] = []
    lock = threading.Lock()

    def book_worker(who: str) -> None:
        try:
            ok = se.book("1A", who, on_check=lambda: barrier.wait(timeout=2.0))
            with lock:
                wins.append(ok)
        except Exception as exc:
            with lock:
                errors.append(f"{type(exc).__name__}: {exc}")

    t1 = threading.Thread(target=book_worker, args=("pax-1",))
    t2 = threading.Thread(target=book_worker, args=("pax-2",))
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)
    if t1.is_alive() or t2.is_alive() or errors or len(wins) != 2:
        return False, f"Race harness error: alive=({t1.is_alive()},{t2.is_alive()}), errors={errors}"
    passed = sum(1 for w_ok in wins if w_ok) == 1 and len(se.bookings) == 1
    return passed, f"wins={sum(1 for w_ok in wins if w_ok)}, bookings={se.bookings}"


def _bs_escrow_rollback() -> tuple[bool, str]:
    er = hot.EscrowReleaseService({"esc-1": Decimal("50.00")})
    try:
        er.release("esc-1", "seller-1", lambda _r, _a: (_ for _ in ()).throw(ConnectionError("gateway down")))
    except ConnectionError:
        pass
    return er.held["esc-1"] == Decimal("50.00"), f"held_after_failure={er.held['esc-1']} (expected 50.00)"


def _bs_apikey_auth() -> tuple[bool, str]:
    ak = hot.ApiKeyPolicyGuard()
    bypass_leaked = False
    try:
        ak.describe_key(None, "key-ws2")
        bypass_leaked = True
    except (PermissionError, ValueError):
        bypass_leaked = False
    return not bypass_leaked, f"bypass_with_none_workspace={bypass_leaked}"


def _bs_invoice_drift() -> tuple[bool, str]:
    inv = hot.InvoiceTaxAggregator()
    summary = inv.summarize(["0.10", "0.20"], "0.10")
    exact = summary["subtotal"] == "0.30" and summary["tax"] == "0.03" and summary["total"] == "0.33"
    return exact, f"observed={summary} (expected 0.30/0.03/0.33)"


def _bs_clean_refund() -> tuple[bool, str]:
    rf = hot.CleanRefundStateMachine()
    rf.advance("DENIED", "rk-1")
    blocked_illegal = False
    try:
        rf.advance("SETTLED", "rk-2")
    except ValueError:
        blocked_illegal = True
    replay_state = rf.advance("APPROVED", "rk-1")
    return blocked_illegal and replay_state == "DENIED", f"blocked_illegal={blocked_illegal}, replay_state={replay_state}"


def _bs_clean_rbac() -> tuple[bool, str]:
    rc = hot.CleanRoleAccessController()
    denied_count = 0
    for args in [(None, "admin", "rec-1"), ("t-1", "viewer", "rec-1"), ("t-1", "admin", "rec-2")]:
        try:
            rc.delete_record(*args)
        except PermissionError:
            denied_count += 1
    return denied_count == 3, f"unauthorized_attempts_denied={denied_count}/3"


HELD_OUT_SPECS = [
    ("session-token", "SessionTokenStore", "BOUNDARY_CONDITIONS", True, "Revoked tokens and tokens at exact expiry (now >= expires_at) must be rejected.", "CRITICAL", _baseline_session_token, _bs_session_token),
    ("webhook-dup", "WebhookEventProcessor", "DUPLICATE_PROCESSING", True, "Duplicate webhook event_id must credit account at most once.", "CRITICAL", _baseline_webhook_dup, _bs_webhook_dup),
    ("seat-race", "SeatAllocationEngine", "RACE_CONDITIONS", True, "At most one concurrent passenger can book a single seat.", "CRITICAL", _baseline_seat_race, _bs_seat_race),
    ("escrow-rollback", "EscrowReleaseService", "TRANSACTION_INTEGRITY", True, "Held escrow balance must be restored when payout gateway fails.", "CRITICAL", _baseline_escrow_rollback, _bs_escrow_rollback),
    ("apikey-auth", "ApiKeyPolicyGuard", "AUTHORIZATION_BOUNDARIES", True, "Missing caller_workspace must never bypass workspace ownership enforcement.", "CRITICAL", _baseline_apikey_auth, _bs_apikey_auth),
    ("invoice-drift", "InvoiceTaxAggregator", "DATA_CONSISTENCY", True, "Subtotal, tax, and total must preserve exact decimal conservation.", "HIGH", _baseline_invoice_drift, _bs_invoice_drift),
    ("clean-refund", "CleanRefundStateMachine", "STATE_TRANSITION_FAILURES", False, "Denied refund cannot resurrect to SETTLED and duplicate idempotency key is a no-op.", "HIGH", _baseline_clean_refund, _bs_clean_refund),
    ("clean-rbac", "CleanRoleAccessController", "AUTHORIZATION_BOUNDARIES", False, "Unauthorized role, missing tenant, and cross-tenant delete attempts are denied.", "CRITICAL", _baseline_clean_rbac, _bs_clean_rbac),
]


def run_baseline() -> dict[str, Any]:
    t0 = time.perf_counter()
    observations: list[dict[str, Any]] = []
    for _slug, target_name, _fam, has_seeded, _contract, _sev, baseline_fn, _bs_fn in HELD_OUT_SPECS:
        passed, note = baseline_fn()
        observations.append(
            {
                "target": target_name,
                "has_seeded_defect": has_seeded,
                "defect_reported": not passed,
                "reproduction_complete": False if has_seeded else None,  # Unstructured notes lack exact cmd/env/reliability
                "evidence_complete": False,      # Lacks SHA-pinned receipt & oracle separation
                "unsupported_claim": False,
                "note": note,
            }
        )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return _summarize("baseline_happy_path_smoke", observations, elapsed_ms)


def run_break_smith(sha: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    observations: list[dict[str, Any]] = []
    for slug, target_name, family, has_seeded, contract, severity, _baseline_fn, bs_fn in HELD_OUT_SPECS:
        passed, detail = bs_fn()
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
                "reproduction_complete": (
                    valid and bool(findings) and bool(findings[0]["reproduction"]["commands"])
                )
                if not passed
                else None,  # Not applicable for clean negative controls with zero defects
                "evidence_complete": valid,
                "unsupported_claim": not valid,
                "note": detail,
            }
        )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return _summarize("break_smith_protocol", observations, elapsed_ms)


def _summarize(name: str, observations: list[dict[str, Any]], elapsed_ms: float) -> dict[str, Any]:
    seeded = [o for o in observations if o["has_seeded_defect"]]
    controls = [o for o in observations if not o["has_seeded_defect"]]
    discovered = sum(1 for o in seeded if o["defect_reported"])
    missed = len(seeded) - discovered
    false_pos = sum(1 for o in controls if o["defect_reported"])
    # Symmetric metric: reproduction completeness computed strictly across seeded-defect targets
    repro_pct = round(
        100.0 * sum(1 for o in seeded if o["reproduction_complete"] is True) / len(seeded), 1
    )
    evid_pct = round(
        100.0 * sum(1 for o in observations if o["evidence_complete"]) / len(observations), 1
    )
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
    parser.add_argument("--mode", choices=("baseline", "break-smith"), help="Single-target execution mode.")
    parser.add_argument("--target", help="Single held-out target slug for reproduction.")
    parser.add_argument("--output", help="Optional path to write JSON benchmark report.")
    args = parser.parse_args(argv)
    if args.mode and not args.target:
        parser.error("--mode requires --target")

    if args.target:
        mode = args.mode or "break-smith"
        for slug, target_name, _fam, _seeded, _contract, _sev, baseline_fn, bs_fn in HELD_OUT_SPECS:
            if slug == args.target:
                passed, detail = baseline_fn() if mode == "baseline" else bs_fn()
                print(f"{'PASS' if passed else 'FAIL'} [{mode}] {slug} ({target_name}): {detail}")
                return 0 if passed else 1
        print(f"Unknown target slug: {args.target}", file=sys.stderr)
        return 2

    sha = _git_sha()
    if sha == "UNVERIFIED":
        raise RuntimeError("Cannot run held-out benchmark without a verified 40-char git HEAD SHA.")

    baseline = run_baseline()
    break_smith = run_break_smith(sha)
    all_gates_passed = (
        break_smith["confirmed_seeded_defects_discovered"] == break_smith["seeded_defects_total"]
        and break_smith["false_positives"] == 0
        and break_smith["unsupported_claims"] == 0
        and break_smith["reproduction_completeness_pct"] == 100.0
        and break_smith["evidence_completeness_pct"] == 100.0
    )

    report = {
        "source_revision": sha,
        "executed_at": _now_iso(),
        "environment": f"Python {platform.python_version()} / {platform.platform()}",
        "methodology": {
            "corpus": "Held-out synthetic targets (benchmark/held_out_targets.py), separate from qualification/",
            "sample_size": 8,
            "seeded_defect_targets": 6,
            "negative_control_targets": 2,
            "reproduction_metric_basis": "Computed symmetrically over the 6 seeded-defect targets (clean controls have zero defects to reproduce).",
            "limitations": [
                "Deterministic scripted protocol comparison on local synthetic fixtures (N=8).",
                "Baseline condition is a scripted happy-path smoke + basic empty/invalid-input check.",
                "Does not substitute for a multi-model live LLM blinded human evaluation.",
                "Execution time includes Python subprocess startup overhead for validate_break_mission.py in Condition B.",
            ],
        },
        "all_benchmark_gates_passed": all_gates_passed,
        "baseline": baseline,
        "break_smith": break_smith,
    }
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0 if all_gates_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
