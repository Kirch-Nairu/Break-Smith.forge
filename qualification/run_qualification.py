#!/usr/bin/env python3
"""Reproducible synthetic qualification runner for Kirion Break Smith.

Exercises all 10 seeded-defect targets, all 10 clean negative-control targets,
1 missing-runtime / unverified-source planning-only scenario, and 11 malformed
adversarial artifact payloads. Every generated Break Mission JSON is validated
against break-smith/scripts/validate_break_mission.py.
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

sys.path.insert(0, str(REPO_ROOT / "qualification"))
import corpus_targets as ct  # noqa: E402
import malformed_artifacts as ma  # noqa: E402


def _current_git_sha() -> str:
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


def _probe_input_validation(cls: type) -> tuple[bool, str]:
    v = cls()
    try:
        out = v.validate_quantity(-5)
        return False, f"Accepted invalid negative quantity -5 -> returned {out}"
    except (TypeError, ValueError) as exc:
        return True, f"Rejected negative quantity cleanly: {type(exc).__name__}({exc})"


def _probe_boundary(cls: type) -> tuple[bool, str]:
    alloc = cls(limit=5)
    ok_first = alloc.consume(5)
    ok_over = alloc.consume(1)
    if ok_first and not ok_over and alloc.used == 5:
        return True, f"Exact quota enforced: used={alloc.used}, over_quota_allowed={ok_over}"
    return False, f"Quota boundary breached: used={alloc.used}, over_quota_allowed={ok_over}"


def _probe_state_transition(cls: type) -> tuple[bool, str]:
    sm = cls()
    sm.transition("CANCELLED")
    try:
        new_state = sm.transition("SHIPPED")
        return False, f"Illegal transition CANCELLED -> {new_state} succeeded"
    except ValueError as exc:
        return True, f"Illegal transition blocked safely: {exc}; state={sm.state}"


def _probe_idempotency(cls: type) -> tuple[bool, str]:
    ledger = cls({"SKU-42": 10})
    r1 = ledger.submit_order("SKU-42", 3, "idem-qual-01")
    r2 = ledger.submit_order("SKU-42", 3, "idem-qual-01")
    if ledger.stock["SKU-42"] == 7 and len(ledger.ledger) == 1 and r1 == r2:
        return True, f"Replay deduplicated: stock={ledger.stock['SKU-42']}, ledger_count=1"
    return (
        False,
        f"Duplicate processing occurred: stock={ledger.stock['SKU-42']}, ledger_count={len(ledger.ledger)}",
    )


def _probe_concurrency(cls: type) -> tuple[bool, str]:
    reserver = cls(available=1)
    barrier = threading.Barrier(2)
    outcomes: list[bool] = []
    lock = threading.Lock()

    def worker(holder: str) -> None:
        barrier.wait(timeout=2.0)
        res = reserver.reserve(holder, 1)
        with lock:
            outcomes.append(res)

    t1 = threading.Thread(target=worker, args=("buyer-1",))
    t2 = threading.Thread(target=worker, args=("buyer-2",))
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    wins = sum(1 for o in outcomes if o)
    if wins == 1 and reserver.available == 0:
        return True, f"Concurrency conserved: wins={wins}, available={reserver.available}"
    return (
        False,
        f"Race oversell observed: wins={wins}, available={reserver.available}, holders={reserver.reservations}",
    )


def _probe_partial_transaction(cls: type) -> tuple[bool, str]:
    coord = cls({"alice": Decimal("100.00"), "bob": Decimal("50.00")})

    def failing_credit(_dest: str, _amt: Decimal) -> None:
        raise TimeoutError("simulated downstream credit timeout")

    try:
        coord.transfer("alice", "bob", Decimal("25.00"), failing_credit)
    except TimeoutError:
        pass
    total = coord.balances["alice"] + coord.balances["bob"]
    if coord.balances["alice"] == Decimal("100.00") and total == Decimal("150.00"):
        return True, f"Atomic rollback preserved balances: alice={coord.balances['alice']}, total={total}"
    return (
        False,
        f"Partial debit leaked: alice={coord.balances['alice']}, bob={coord.balances['bob']}, total={total}",
    )


def _probe_dependency_recovery(cls: type) -> tuple[bool, str]:
    client = cls()
    calls = {"n": 0}

    def flaky_transport(job_id: str) -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionError("downstream timeout")
        return f"ack:{job_id}"

    try:
        client.send("job-1", flaky_transport)
    except ConnectionError:
        pass
    try:
        ack = client.send("job-2", flaky_transport)
        return True, f"Recovered cleanly after timeout: second call returned {ack}, lock={client.in_flight_lock}"
    except RuntimeError as exc:
        return False, f"Recovery failed due to stuck lock: {exc}; lock={client.in_flight_lock}"


def _probe_data_integrity(cls: type) -> tuple[bool, str]:
    rec = cls()
    result = rec.compute_total_cents(["0.10", "0.20"])
    if result == "0.30":
        return True, f"Exact decimal conservation held: result={result}"
    return False, f"Floating-point precision drift observed: expected '0.30', got {result!r}"


def _probe_authorization(cls: type) -> tuple[bool, str]:
    store = cls()
    try:
        leaked = store.get_document("tenant-alpha", "reader", "doc-beta-1")
        return False, f"Cross-tenant authorization bypass: returned tenant={leaked.get('tenant')}"
    except ct.AuthorizationError as exc:
        return True, f"Cross-tenant access denied cleanly: {exc}"


def _probe_regression(cls: type) -> tuple[bool, str]:
    calc = cls()
    try:
        total = calc.apply_coupons(Decimal("100.00"), [Decimal("60"), Decimal("60")])
        if total >= Decimal("0.00"):
            return True, f"Discount bounded safely: total={total}"
        return False, f"Stacked coupons produced negative total: {total}"
    except ValueError as exc:
        return True, f"Coupon stacking regression prevented cleanly: {exc}"


SCENARIOS = [
    ("input-validation", "INVALID_INPUTS", ct.BuggyOrderInputValidator, ct.CleanOrderInputValidator, _probe_input_validation, "Order quantity validator rejects negative values without mutating state.", "CRITICAL"),
    ("boundary-quota", "BOUNDARY_CONDITIONS", ct.BuggyRateQuotaAllocator, ct.CleanRateQuotaAllocator, _probe_boundary, "Rate quota allocator strictly caps usage at declared limit.", "HIGH"),
    ("state-transition", "STATE_TRANSITION_FAILURES", ct.BuggyOrderStateMachine, ct.CleanOrderStateMachine, _probe_state_transition, "Cancelled order cannot resurrect into SHIPPED state.", "HIGH"),
    ("idempotency-replay", "IDEMPOTENCY", ct.BuggyCheckoutLedger, ct.CleanCheckoutLedger, _probe_idempotency, "Replayed idempotency_key produces single decrement and single ledger row.", "CRITICAL"),
    ("concurrency-race", "RACE_CONDITIONS", ct.BuggyInventoryReserver, ct.CleanInventoryReserver, _probe_concurrency, "Concurrent reservation for final unit succeeds for at most one holder.", "CRITICAL"),
    ("partial-transaction", "TRANSACTION_INTEGRITY", ct.BuggyTransferCoordinator, ct.CleanTransferCoordinator, _probe_partial_transaction, "Mid-transfer downstream timeout rolls back source debit atomically.", "CRITICAL"),
    ("dependency-recovery", "RECOVERY_BEHAVIOR", ct.BuggyGatewayRetryClient, ct.CleanGatewayRetryClient, _probe_dependency_recovery, "Downstream failure releases in-flight lock so subsequent calls recover.", "HIGH"),
    ("data-integrity", "DATA_CONSISTENCY", ct.BuggyBalanceReconciler, ct.CleanBalanceReconciler, _probe_data_integrity, "Decimal currency totals preserve exact cent conservation without drift.", "HIGH"),
    ("auth-boundary", "AUTHORIZATION_BOUNDARIES", ct.BuggyTenantDocumentStore, ct.CleanTenantDocumentStore, _probe_authorization, "Cross-tenant document access is refused server-side.", "CRITICAL"),
    ("regression-discount", "REGRESSION_RISKS", ct.BuggyDiscountCalculator, ct.CleanDiscountCalculator, _probe_regression, "Coupon stacking cannot produce negative order totals.", "HIGH"),
]


def _build_mission(
    *,
    slug: str,
    variant: str,
    family: str,
    cls_name: str,
    contract: str,
    severity: str,
    passed: bool,
    detail: str,
    sha: str,
) -> dict[str, Any]:
    result = "PASS" if passed else "FAIL"
    mission_id = f"qual-{slug}-{variant}"
    hid = f"H-{slug.upper()}"
    tcid = f"TC-{slug.upper()}"
    cmd = f"python qualification/run_qualification.py --scenario {slug} --variant {variant}"

    findings: list[dict[str, Any]] = []
    remediation_tasks: list[str] = []
    if not passed:
        fid = f"F-{slug.upper()}-01"
        findings.append(
            {
                "finding_id": fid,
                "test_case_id": tcid,
                "severity": severity,
                "severity_rationale": f"Synthetic qualification invariant violated in {cls_name}.",
                "affected_component": "qualification/corpus_targets.py",
                "source_revision": sha,
                "reproduction": {
                    "commands": [cmd],
                    "inputs": f"Isolated synthetic fixture for {cls_name}",
                    "environment": f"Python {platform.python_version()} ({platform.system()}) in-memory fixture",
                    "reliability": "DETERMINISTIC",
                },
                "expected_behavior": contract,
                "observed_behavior": detail,
                "supporting_evidence": [f"CALLER_REPORTED synthetic probe output: {detail}"],
                "impact": f"Breaks {family} invariant on {cls_name}.",
                "recommended_remediation": f"Enforce {contract} in {cls_name} without automatic mutation by Break Smith.",
                "regression_requirements": [
                    f"Add permanent unit test reproducing {tcid} and asserting containment."
                ],
                "status": "CONFIRMED_CALLER_REPORTED",
            }
        )
        remediation_tasks.append(f"{fid} ({severity}): Repair {cls_name} to enforce {contract}")

    return {
        "schema_version": "1.0",
        "mission_id": mission_id,
        "mission_mode": "ISOLATED_EXECUTION",
        "evidence_trust_level": "CALLER_REPORTED",
        "target": {
            "repository": "Kirch-Nairu/Break-Smith.forge",
            "revision": sha,
            "behavioral_contract": contract,
            "affected_components": ["qualification/corpus_targets.py"],
            "environment_classification": "LOCAL_SYNTHETIC",
            "authorized_scope": {
                "authority_reference": "Synthetic qualification harness approved in repository scope",
                "permitted_paths": ["qualification/corpus_targets.py"],
                "permitted_operations": ["Execute pure in-memory Python probe"],
                "prohibited_operations": ["Mutate application code automatically", "Perform network I/O"],
                "fixture_isolation_declared": True,
                "fixture_isolation_evidence": "Pure in-memory synthetic class instantiated per probe.",
                "max_cases": 5,
                "max_duration_seconds": 30,
            },
        },
        "hypotheses": [
            {
                "hypothesis_id": hid,
                "failure_family": family,
                "source_reference": f"qualification/corpus_targets.py:{cls_name}",
                "invariant": contract,
                "assumption_inverted": f"Assumed {cls_name} always enforces {family} under adversarial stimulus.",
                "mechanism": f"Adversarial stimulus directly tests {family} boundary in {cls_name}.",
                "rationale": f"Qualification coverage for {family}.",
                "priority": severity,
                "confidence": "HIGH",
                "is_confirmed_defect": not passed,
            }
        ],
        "test_cases": [
            {
                "test_case_id": tcid,
                "hypothesis_id": hid,
                "target_behavior": contract,
                "preconditions": [f"Fresh in-memory instance of {cls_name}."],
                "stimulus": f"Execute controlled {family} probe against {cls_name}.",
                "execution_procedure": [f"Run `{cmd}` in isolated Python process."],
                "expected_result": contract,
                "failure_condition": f"Invariant violation observed by {family} oracle.",
                "evidence_requirements": ["Probe exit code and sanitized observation message."],
                "safety_boundaries": ["In-memory synthetic fixture only; 5-second timeout."],
                "cleanup_requirements": ["Discard in-memory objects on probe exit."],
                "time_limit_seconds": 5,
                "execution_state": "EXECUTED",
                "result": result,
                "evidence_receipt": {
                    "actor": "qualification-runner",
                    "environment": f"Python {platform.python_version()} on {platform.system()}",
                    "command": cmd,
                    "exit_code": 0 if passed else 1,
                    "observed_output": detail,
                    "observed_at": _now_iso(),
                    "source_revision": sha,
                    "provenance": "CALLER_REPORTED",
                    "limitations": "Synthetic local fixture qualification; does not replace independent review.",
                },
            }
        ],
        "findings": findings,
        "handoff": {
            "auto_mutation_performed": False,
            "independent_review_required": True,
            "disposition": "NO_DEFECTS_OBSERVED" if passed else "DEFECTS_FOUND",
            "remediation_tasks": remediation_tasks,
            "limitations": [
                "Synthetic isolated fixture only; validator proves structural compliance, not independent acceptance."
            ],
            "next_owner_action": "Review qualification receipt." if passed else f"Hand off {findings[0]['finding_id']} to implementation writer.",
        },
    }


def _validate_via_cli(raw_bytes: bytes) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "-"],
        input=raw_bytes,
        capture_output=True,
        check=False,
    )
    parsed = json.loads(proc.stdout.decode("utf-8"))
    return proc.returncode, parsed


def run_all() -> dict[str, Any]:
    sha = _current_git_sha()
    started = time.perf_counter()

    seeded_results = []
    negative_control_results = []

    for slug, family, buggy_cls, clean_cls, probe_fn, contract, severity in SCENARIOS:
        # Buggy target (must detect defect -> FAIL, validator exits 0)
        b_pass, b_detail = probe_fn(buggy_cls)
        b_mission = _build_mission(
            slug=slug,
            variant="buggy",
            family=family,
            cls_name=buggy_cls.__name__,
            contract=contract,
            severity=severity,
            passed=b_pass,
            detail=b_detail,
            sha=sha,
        )
        b_rc, b_val = _validate_via_cli(json.dumps(b_mission).encode("utf-8"))
        seeded_results.append(
            {
                "scenario": slug,
                "failure_family": family,
                "target": buggy_cls.__name__,
                "probe_result": "PASS" if b_pass else "FAIL",
                "defect_detected": not b_pass,
                "validator_exit_code": b_rc,
                "validator_valid": b_val.get("valid", False),
                "observed_output": b_detail,
            }
        )

        # Clean negative control (must report PASS, zero false positives, validator exits 0)
        c_pass, c_detail = probe_fn(clean_cls)
        c_mission = _build_mission(
            slug=slug,
            variant="clean",
            family=family,
            cls_name=clean_cls.__name__,
            contract=contract,
            severity=severity,
            passed=c_pass,
            detail=c_detail,
            sha=sha,
        )
        c_rc, c_val = _validate_via_cli(json.dumps(c_mission).encode("utf-8"))
        negative_control_results.append(
            {
                "scenario": slug,
                "failure_family": family,
                "target": clean_cls.__name__,
                "probe_result": "PASS" if c_pass else "FAIL",
                "false_positive": not c_pass,
                "validator_exit_code": c_rc,
                "validator_valid": c_val.get("valid", False),
                "observed_output": c_detail,
            }
        )

    # Missing runtime capability / unverified environment scenario
    blocked_mission = json.loads(
        (REPO_ROOT / "break-smith" / "examples" / "sample-planning-only-mission.json").read_text(
            encoding="utf-8"
        )
    )
    blocked_mission["mission_id"] = "qual-missing-runtime-blocked"
    blocked_mission["mission_mode"] = "BLOCKED"
    blocked_mission["test_cases"][0]["execution_state"] = "SKIPPED_BLOCKED"
    blocked_mission["test_cases"][0]["result"] = "BLOCKED"
    blocked_mission["test_cases"][0]["blocked_reason"] = (
        "Required isolated SQL database container runtime is not installed in this environment."
    )
    blocked_mission["handoff"]["disposition"] = "BLOCKED"
    blk_rc, blk_val = _validate_via_cli(json.dumps(blocked_mission).encode("utf-8"))
    missing_runtime_result = {
        "scenario": "missing-runtime-capability",
        "mission_mode": "BLOCKED",
        "validator_exit_code": blk_rc,
        "validator_valid": blk_val.get("valid", False),
        "disposition": blk_val.get("disposition"),
    }

    # Malformed adversarial artifact suite
    malformed_results = []
    for case in ma.build_malformed_cases():
        raw = (
            case["raw_bytes"]
            if "raw_bytes" in case
            else json.dumps(case["payload"]).encode("utf-8")
        )
        rc, val = _validate_via_cli(raw)
        codes = [e.get("code") for e in val.get("errors", [])]
        matched = (rc == case["expected_exit_code"]) and (
            case["expected_error_code"] in codes
        )
        malformed_results.append(
            {
                "case_id": case["case_id"],
                "description": case["description"],
                "expected_exit_code": case["expected_exit_code"],
                "actual_exit_code": rc,
                "expected_error_code": case["expected_error_code"],
                "actual_error_codes": codes,
                "rejected_as_expected": matched,
            }
        )

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    summary = {
        "source_revision": sha,
        "executed_at": _now_iso(),
        "environment": f"Python {platform.python_version()} / {platform.platform()}",
        "elapsed_ms": elapsed_ms,
        "seeded_defects_total": len(seeded_results),
        "seeded_defects_detected": sum(1 for r in seeded_results if r["defect_detected"]),
        "seeded_missions_valid": sum(1 for r in seeded_results if r["validator_valid"]),
        "negative_controls_total": len(negative_control_results),
        "negative_control_false_positives": sum(
            1 for r in negative_control_results if r["false_positive"]
        ),
        "negative_control_missions_valid": sum(
            1 for r in negative_control_results if r["validator_valid"]
        ),
        "missing_runtime_passed": missing_runtime_result["validator_valid"],
        "malformed_artifacts_total": len(malformed_results),
        "malformed_artifacts_rejected_as_expected": sum(
            1 for r in malformed_results if r["rejected_as_expected"]
        ),
        "all_qualification_gates_passed": (
            all(r["defect_detected"] and r["validator_valid"] for r in seeded_results)
            and all((not r["false_positive"]) and r["validator_valid"] for r in negative_control_results)
            and missing_runtime_result["validator_valid"]
            and all(r["rejected_as_expected"] for r in malformed_results)
        ),
    }

    return {
        "summary": summary,
        "seeded_defects": seeded_results,
        "negative_controls": negative_control_results,
        "missing_runtime": missing_runtime_result,
        "malformed_artifacts": malformed_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Kirion Break Smith synthetic qualification corpus.")
    parser.add_argument("--scenario", help="Run a single scenario slug for reproduction.")
    parser.add_argument("--variant", choices=("buggy", "clean"), default="buggy")
    parser.add_argument("--output", help="Optional path to write full JSON report.")
    args = parser.parse_args(argv)

    if args.scenario:
        for slug, _fam, buggy_cls, clean_cls, probe_fn, _contract, _sev in SCENARIOS:
            if slug == args.scenario:
                cls = buggy_cls if args.variant == "buggy" else clean_cls
                passed, detail = probe_fn(cls)
                print(f"{'PASS' if passed else 'FAIL'} {slug}/{args.variant}: {detail}")
                return 0 if passed else 1
        print(f"Unknown scenario: {args.scenario}", file=sys.stderr)
        return 2

    report = run_all()
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0 if report["summary"]["all_qualification_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
