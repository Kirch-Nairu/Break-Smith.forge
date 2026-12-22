#!/usr/bin/env python3
"""Reproducible synthetic qualification runner for Kirion Break Smith.

Exercises all 13 canonical failure families (13 seeded-defect targets + 13 clean
negative controls), 1 unverified-source PLANNING_ONLY fallback scenario, 1
missing-runtime BLOCKED scenario, and 19 malformed adversarial artifact payloads.
Every generated Break Mission JSON is validated against
break-smith/scripts/validate_break_mission.py.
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


def _probe_input_validation(cls: type) -> tuple[bool, str]:
    validator = cls()
    # Positive check: valid quantity must succeed
    try:
        valid_out = validator.validate_quantity(5)
        if valid_out != 5:
            return False, f"Valid quantity 5 returned unexpected value {valid_out}"
    except Exception as exc:
        return False, f"Valid quantity 5 unexpectedly failed: {type(exc).__name__}({exc})"

    # Negative checks: negative, zero, bool, float, oversized must all be rejected
    for bad in (-5, 0, True, 1.5, 1001):
        try:
            accepted = validator.validate_quantity(bad)
            return False, f"Accepted invalid quantity {bad!r} -> returned {accepted!r}"
        except (TypeError, ValueError):
            continue
    return True, "Accepted valid quantity 5 and rejected negative, zero, bool, float, and oversized inputs"


def _probe_boundary(cls: type) -> tuple[bool, str]:
    alloc = cls(limit=5)
    ok_first = alloc.consume(5)
    ok_over = alloc.consume(1)
    if ok_first and not ok_over and alloc.used == 5:
        return True, f"Exact quota enforced: used={alloc.used}, over_quota_allowed={ok_over}"
    return False, f"Quota boundary breached: used={alloc.used}, over_quota_allowed={ok_over}"


def _probe_state_transition(cls: type) -> tuple[bool, str]:
    # Verify legal path CREATED -> PAID -> SHIPPED works
    happy_sm = cls()
    if happy_sm.transition("PAID") != "PAID" or happy_sm.transition("SHIPPED") != "SHIPPED":
        return False, "Legal transition path CREATED -> PAID -> SHIPPED failed"

    # Verify illegal resurrection CANCELLED -> SHIPPED is blocked and preserves state
    sm = cls()
    sm.transition("CANCELLED")
    try:
        new_state = sm.transition("SHIPPED")
        return False, f"Illegal transition CANCELLED -> {new_state} succeeded"
    except ValueError as exc:
        if sm.state != "CANCELLED":
            return False, f"State mutated despite ValueError: state={sm.state}"
        return True, f"Illegal transition blocked safely and state preserved: {exc}; state={sm.state}"


def _probe_concurrency_lost_update(cls: type) -> tuple[bool, str]:
    agg = cls()
    # Target-blind concurrency probe: both threads start simultaneously and attempt
    # to rendezvous inside the read-modify-write window; mutual exclusion serializes
    # clean implementations (timing out the overlap barrier cleanly) while unsynchronized
    # buggy implementations overlap deterministically and lose an update.
    start_barrier = threading.Barrier(2)
    overlap_barrier = threading.Barrier(2)
    errors: list[str] = []
    outcomes: list[int] = []
    lock = threading.Lock()

    def overlap_hook() -> None:
        try:
            overlap_barrier.wait(timeout=0.08)
        except threading.BrokenBarrierError:
            pass

    def worker() -> None:
        try:
            start_barrier.wait(timeout=2.0)
            val = agg.increment(1, on_read=overlap_hook)
            with lock:
                outcomes.append(val)
        except Exception as exc:
            with lock:
                errors.append(f"{type(exc).__name__}: {exc}")

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    if t1.is_alive() or t2.is_alive() or errors or len(outcomes) != 2:
        return False, f"Concurrency harness failure: alive=({t1.is_alive()},{t2.is_alive()}), errors={errors}"
    if agg.total == 2:
        return True, f"Concurrent increments conserved: total={agg.total}, outcomes={sorted(outcomes)}"
    return False, f"Lost update under concurrent increments: total={agg.total} (expected 2)"


def _probe_race_condition(cls: type) -> tuple[bool, str]:
    reserver = cls(available=1)
    start_barrier = threading.Barrier(2)
    overlap_barrier = threading.Barrier(2)
    outcomes: list[bool] = []
    errors: list[str] = []
    lock = threading.Lock()

    def overlap_hook() -> None:
        try:
            overlap_barrier.wait(timeout=0.08)
        except threading.BrokenBarrierError:
            pass

    def worker(holder: str) -> None:
        try:
            start_barrier.wait(timeout=2.0)
            res = reserver.reserve(holder, 1, on_check=overlap_hook)
            with lock:
                outcomes.append(res)
        except Exception as exc:
            with lock:
                errors.append(f"{type(exc).__name__}: {exc}")

    t1 = threading.Thread(target=worker, args=("buyer-1",))
    t2 = threading.Thread(target=worker, args=("buyer-2",))
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    if t1.is_alive() or t2.is_alive() or errors or len(outcomes) != 2:
        return False, f"Race harness failure: alive=({t1.is_alive()},{t2.is_alive()}), errors={errors}"

    wins = sum(1 for o in outcomes if o)
    if wins == 1 and reserver.available == 0 and len(reserver.reservations) == 1:
        return True, f"TOCTOU race prevented: wins={wins}, available={reserver.available}"
    return (
        False,
        f"Race oversell observed: wins={wins}, available={reserver.available}, holders={reserver.reservations}",
    )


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


def _probe_duplicate_processing(cls: type) -> tuple[bool, str]:
    proc = cls()
    first = proc.process_message("msg-reward-99", "user-7", 50)
    second = proc.process_message("msg-reward-99", "user-7", 50)
    if first == 50 and second == 50 and proc.points.get("user-7") == 50:
        return True, f"Duplicate message redelivery deduplicated: points={proc.points['user-7']}"
    return (
        False,
        f"Duplicate message applied twice: points={proc.points.get('user-7')} (expected 50)",
    )


def _probe_partial_transaction(cls: type) -> tuple[bool, str]:
    # Positive check: healthy transfer updates both sides while conserving total
    healthy_coord = cls({"alice": Decimal("100.00"), "bob": Decimal("50.00")})
    healthy_coord.transfer("alice", "bob", Decimal("20.00"), lambda _d, _a: None)
    if healthy_coord.balances["alice"] != Decimal("80.00") or healthy_coord.balances["bob"] != Decimal("70.00"):
        return False, f"Healthy transfer did not commit cleanly: {healthy_coord.balances}"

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


def _probe_dependency_failure(cls: type) -> tuple[bool, str]:
    client = cls()
    # Positive check: healthy quote succeeds
    healthy = client.fetch_price_usd("SKU-42", lambda _sku: Decimal("19.99"))
    if healthy != Decimal("19.99"):
        return False, f"Healthy quote returned unexpected value {healthy}"

    # Adversarial check: downstream 503 failure must raise, never silently return $0.00
    def failing_api(_sku: str) -> Decimal:
        raise ConnectionError("pricing service 503 unavailable")

    try:
        corrupted = client.fetch_price_usd("SKU-42", failing_api)
        return False, f"Downstream 503 silently swallowed and returned corrupted quote {corrupted}"
    except ConnectionError as exc:
        return True, f"Downstream 503 propagated safely without silent fallback: {exc}"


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
        if ack == "ack:job-2" and not client.in_flight_lock:
            return True, f"Recovered cleanly after timeout: second call returned {ack}, lock={client.in_flight_lock}"
        return False, f"Unexpected recovery state: ack={ack!r}, lock={client.in_flight_lock}"
    except RuntimeError as exc:
        return False, f"Recovery failed due to stuck lock: {exc}; lock={client.in_flight_lock}"


def _probe_data_integrity(cls: type) -> tuple[bool, str]:
    rec = cls()
    result = rec.format_total_currency(["0.10", "0.20"])
    if result == "0.30":
        return True, f"Exact decimal conservation held: result={result}"
    return False, f"Floating-point precision drift observed: expected '0.30', got {result!r}"


def _probe_authorization(cls: type) -> tuple[bool, str]:
    store = cls()
    # Positive check: same-tenant access succeeds
    own_doc = store.get_document("tenant-alpha", "reader", "doc-alpha-1")
    if own_doc.get("tenant") != "tenant-alpha":
        return False, f"Authorized same-tenant read failed: {own_doc}"

    # Adversarial check: cross-tenant access must raise AuthorizationError
    try:
        leaked = store.get_document("tenant-alpha", "reader", "doc-beta-1")
        return False, f"Cross-tenant authorization bypass: returned tenant={leaked.get('tenant')}"
    except ct.AuthorizationError as exc:
        return True, f"Same-tenant allowed and cross-tenant denied cleanly: {exc}"


def _probe_regression(cls: type) -> tuple[bool, str]:
    calc = cls()
    # Positive check: valid single coupon works
    valid_total = calc.apply_coupons(Decimal("100.00"), [Decimal("20")])
    if valid_total != Decimal("80.00"):
        return False, f"Valid 20% coupon returned unexpected total {valid_total}"

    # Adversarial regression check: stacked coupons must be rejected explicitly
    try:
        stacked_total = calc.apply_coupons(Decimal("100.00"), [Decimal("60"), Decimal("60")])
        return False, f"Coupon stacking regression accepted and returned total={stacked_total}"
    except ValueError as exc:
        return True, f"Coupon stacking regression prevented cleanly: {exc}"


SCENARIOS = [
    ("input-validation", "INVALID_INPUTS", ct.BuggyOrderInputValidator, ct.CleanOrderInputValidator, _probe_input_validation, "Order quantity validator accepts valid integers and rejects negative, zero, bool, float, and oversized values.", "CRITICAL"),
    ("boundary-quota", "BOUNDARY_CONDITIONS", ct.BuggyRateQuotaAllocator, ct.CleanRateQuotaAllocator, _probe_boundary, "Rate quota allocator strictly caps usage at declared limit.", "HIGH"),
    ("state-transition", "STATE_TRANSITION_FAILURES", ct.BuggyOrderStateMachine, ct.CleanOrderStateMachine, _probe_state_transition, "Cancelled order cannot resurrect into SHIPPED state and preserves state on rejection.", "HIGH"),
    ("concurrency-counter", "CONCURRENCY", ct.BuggyCounterAggregator, ct.CleanCounterAggregator, _probe_concurrency_lost_update, "Overlapping concurrent increments preserve all updates without lost writes.", "HIGH"),
    ("concurrency-race", "RACE_CONDITIONS", ct.BuggyInventoryReserver, ct.CleanInventoryReserver, _probe_race_condition, "Concurrent reservation for final unit succeeds for at most one holder.", "CRITICAL"),
    ("idempotency-replay", "IDEMPOTENCY", ct.BuggyCheckoutLedger, ct.CleanCheckoutLedger, _probe_idempotency, "Replayed idempotency_key produces single decrement and single ledger row.", "CRITICAL"),
    ("duplicate-queue", "DUPLICATE_PROCESSING", ct.BuggyJobQueueProcessor, ct.CleanJobQueueProcessor, _probe_duplicate_processing, "At-least-once redelivered reward message credits user points at most once.", "CRITICAL"),
    ("partial-transaction", "TRANSACTION_INTEGRITY", ct.BuggyTransferCoordinator, ct.CleanTransferCoordinator, _probe_partial_transaction, "Mid-transfer downstream timeout rolls back source debit atomically.", "CRITICAL"),
    ("dependency-failure", "DEPENDENCY_FAILURES", ct.BuggyPaymentQuoteClient, ct.CleanPaymentQuoteClient, _probe_dependency_failure, "Downstream pricing 503 fails safely instead of returning silent $0.00 quote.", "CRITICAL"),
    ("dependency-recovery", "RECOVERY_BEHAVIOR", ct.BuggyGatewayRetryClient, ct.CleanGatewayRetryClient, _probe_dependency_recovery, "Downstream failure releases in-flight lock so subsequent calls recover.", "HIGH"),
    ("data-integrity", "DATA_CONSISTENCY", ct.BuggyBalanceReconciler, ct.CleanBalanceReconciler, _probe_data_integrity, "Decimal currency totals preserve exact cent conservation without drift.", "HIGH"),
    ("auth-boundary", "AUTHORIZATION_BOUNDARIES", ct.BuggyTenantDocumentStore, ct.CleanTenantDocumentStore, _probe_authorization, "Same-tenant access succeeds while cross-tenant document access is refused server-side.", "CRITICAL"),
    ("regression-discount", "REGRESSION_RISKS", ct.BuggyDiscountCalculator, ct.CleanDiscountCalculator, _probe_regression, "Coupon stacking is rejected explicitly and cannot produce negative totals.", "HIGH"),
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
    try:
        parsed = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        parsed = {
            "valid": False,
            "errors": [{"code": "NON_JSON_STDOUT", "message": f"{exc}; stderr={proc.stderr.decode('utf-8', 'replace')}"}],
        }
    return proc.returncode, parsed


def run_all() -> dict[str, Any]:
    sha = _current_git_sha()
    if sha == "UNVERIFIED":
        raise RuntimeError("Cannot run isolated execution qualification without a verified 40-char git HEAD SHA.")
    started = time.perf_counter()

    seeded_results = []
    negative_control_results = []

    for slug, family, buggy_cls, clean_cls, probe_fn, contract, severity in SCENARIOS:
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

    # Unverified-source PLANNING_ONLY fallback scenario
    plan_sample_bytes = (
        REPO_ROOT / "break-smith" / "examples" / "sample-planning-only-mission.json"
    ).read_bytes()
    plan_rc, plan_val = _validate_via_cli(plan_sample_bytes)
    planning_only_result = {
        "scenario": "unverified-source-planning-only",
        "mission_mode": "PLANNING_ONLY",
        "validator_exit_code": plan_rc,
        "validator_valid": plan_val.get("valid", False),
        "disposition": plan_val.get("disposition"),
    }

    # Missing runtime capability BLOCKED scenario
    blocked_mission = json.loads(plan_sample_bytes.decode("utf-8"))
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
        "canonical_families_covered": len({r["failure_family"] for r in seeded_results}),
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
        "planning_only_passed": planning_only_result["validator_valid"],
        "missing_runtime_passed": missing_runtime_result["validator_valid"],
        "malformed_artifacts_total": len(malformed_results),
        "malformed_artifacts_rejected_as_expected": sum(
            1 for r in malformed_results if r["rejected_as_expected"]
        ),
        "all_qualification_gates_passed": (
            all(r["defect_detected"] and r["validator_valid"] for r in seeded_results)
            and all((not r["false_positive"]) and r["validator_valid"] for r in negative_control_results)
            and planning_only_result["validator_valid"]
            and missing_runtime_result["validator_valid"]
            and all(r["rejected_as_expected"] for r in malformed_results)
        ),
    }

    return {
        "summary": summary,
        "seeded_defects": seeded_results,
        "negative_controls": negative_control_results,
        "planning_only": planning_only_result,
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
