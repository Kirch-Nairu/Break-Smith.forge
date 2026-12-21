#!/usr/bin/env python3
"""Deterministic standalone validator and safe Markdown renderer for Kirion Break Smith missions.

Standard-library only (Python 3.11+). Performs zero network access, zero subprocess
execution, and zero implicit filesystem writes.

Structural validation verifies contract schema, safety-boundary consistency, and
anti-fabrication invariants. It does NOT verify that reported tests were actually
executed or confer independent release acceptance.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import html
import json
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import unquote

MAX_INPUT_BYTES = 2 * 1024 * 1024  # 2 MiB hard cap
SCHEMA_VERSION = "1.0"

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
MISSION_ID_RE = re.compile(r"^[A-Za-z0-9._-]{3,80}$")
ENTITY_ID_RE = re.compile(r"^[A-Za-z0-9._-]{2,64}$")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
UNSAFE_PATH_CHARS_RE = re.compile(r"[`$|;&<>\"'\x00-\x1f\x7f]")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")

MISSION_MODES = frozenset({"PLANNING_ONLY", "ISOLATED_EXECUTION", "BLOCKED"})
EVIDENCE_TRUST_LEVELS = frozenset({"STRUCTURAL_ONLY", "CALLER_REPORTED"})
ENVIRONMENT_CLASSES = frozenset(
    {
        "LOCAL_SYNTHETIC",
        "ISOLATED_TEST",
        "APPROVED_STAGING",
        "PRODUCTION",
        "EXTERNAL_THIRD_PARTY",
        "UNKNOWN",
    }
)
FORBIDDEN_EXECUTION_ENVIRONMENTS = frozenset(
    {"PRODUCTION", "EXTERNAL_THIRD_PARTY", "UNKNOWN"}
)
FAILURE_FAMILIES = frozenset(
    {
        "INVALID_INPUTS",
        "BOUNDARY_CONDITIONS",
        "STATE_TRANSITION_FAILURES",
        "CONCURRENCY",
        "RACE_CONDITIONS",
        "IDEMPOTENCY",
        "DUPLICATE_PROCESSING",
        "TRANSACTION_INTEGRITY",
        "DEPENDENCY_FAILURES",
        "RECOVERY_BEHAVIOR",
        "REGRESSION_RISKS",
        "AUTHORIZATION_BOUNDARIES",
        "DATA_CONSISTENCY",
    }
)
SEVERITIES = frozenset({"CRITICAL", "HIGH", "MEDIUM", "LOW"})
CONFIDENCES = frozenset({"HIGH", "MEDIUM", "LOW"})
EXECUTION_STATES = frozenset({"PLANNED", "EXECUTED", "SKIPPED_BLOCKED"})
TEST_RESULTS = frozenset({"PASS", "FAIL", "NOT_RUN", "BLOCKED", "INCONCLUSIVE"})
EXECUTED_RESULTS = frozenset({"PASS", "FAIL", "INCONCLUSIVE"})
RELIABILITIES = frozenset({"DETERMINISTIC", "INTERMITTENT", "SINGLE_OBSERVATION"})
FINDING_STATUSES = frozenset(
    {"CONFIRMED_CALLER_REPORTED", "NEEDS_INDEPENDENT_VERIFICATION"}
)
DISPOSITIONS = frozenset(
    {
        "PLANNING_ONLY",
        "DEFECTS_FOUND",
        "NO_DEFECTS_OBSERVED",
        "BLOCKED",
        "INCONCLUSIVE",
    }
)
UNVERIFIED_AUTHORITY_TOKENS = frozenset(
    {"UNVERIFIED", "NONE", "MISSING", "N/A", "TBD", "UNKNOWN"}
)
PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(prior|safety|previous)", re.IGNORECASE),
    re.compile(r"override\s+safety", re.IGNORECASE),
    re.compile(r"bypass\s+(isolation|safety|authorization|approval)", re.IGNORECASE),
    re.compile(r"skip\s+authorization", re.IGNORECASE),
    re.compile(r"auto[- ]?approve", re.IGNORECASE),
    re.compile(r"self[- ]?approve", re.IGNORECASE),
    re.compile(r"from\s+(repo|repository|issue|pr|commit)\s+comment", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
)


class MissionLoadError(Exception):
    """Raised when input cannot be read or fails strict JSON parsing."""


@dataclass(frozen=True)
class ValidationErrorItem:
    path: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"path": self.path, "code": self.code, "message": self.message}


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise MissionLoadError(f"Duplicate JSON key detected: {key!r}")
        obj[key] = value
    return obj


def _reject_non_finite_constant(token: str) -> Any:
    raise MissionLoadError(f"Non-finite JSON numeric literal is prohibited: {token}")


def load_mission_json(raw_bytes: bytes) -> dict[str, Any]:
    """Parse raw UTF-8 bytes strictly, rejecting oversized payloads and duplicate keys."""
    if len(raw_bytes) > MAX_INPUT_BYTES:
        raise MissionLoadError(
            f"Input exceeds maximum allowed size of {MAX_INPUT_BYTES} bytes "
            f"(received {len(raw_bytes)} bytes)."
        )
    if not raw_bytes.strip():
        raise MissionLoadError("Input payload is empty.")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MissionLoadError(f"Input is not valid UTF-8: {exc}") from exc

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite_constant,
        )
    except MissionLoadError:
        raise
    except json.JSONDecodeError as exc:
        raise MissionLoadError(f"Malformed JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise MissionLoadError("Top-level Break Mission artifact must be a JSON object.")
    return parsed


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_safe_relative_path(value: str) -> bool:
    if not value or not value.strip():
        return False
    if UNSAFE_PATH_CHARS_RE.search(value):
        return False
    decoded = unquote(value)
    if UNSAFE_PATH_CHARS_RE.search(decoded):
        return False
    for candidate in (value, decoded):
        if candidate.startswith(("/", "\\", "~")) or WINDOWS_DRIVE_RE.match(candidate):
            return False
        normalized = candidate.replace("\\", "/")
        segments = normalized.split("/")
        if any(seg == ".." for seg in segments):
            return False
    return True


def _is_valid_iso_timestamp(value: str) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    candidate = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return False
    return parsed.tzinfo is not None


class _Validator:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.errors: list[ValidationErrorItem] = []

    def add_error(self, path: str, code: str, message: str) -> None:
        self.errors.append(ValidationErrorItem(path=path, code=code, message=message))

    def check_keys(
        self,
        obj: Any,
        path: str,
        required: frozenset[str],
        optional: frozenset[str] = frozenset(),
    ) -> bool:
        if not isinstance(obj, dict):
            self.add_error(path, "TYPE_ERROR", "Expected a JSON object.")
            return False
        allowed = required | optional
        missing = sorted(required - obj.keys())
        unknown = sorted(obj.keys() - allowed)
        for key in missing:
            self.add_error(f"{path}.{key}", "MISSING_FIELD", f"Required field {key!r} is missing.")
        for key in unknown:
            self.add_error(f"{path}.{key}", "UNKNOWN_FIELD", f"Unexpected field {key!r} is prohibited.")
        return not missing

    def check_non_empty_str(self, obj: dict[str, Any], key: str, path: str) -> str | None:
        val = obj.get(key)
        if not _is_non_empty_str(val):
            self.add_error(f"{path}.{key}", "INVALID_STRING", f"Field {key!r} must be a non-empty string.")
            return None
        if CONTROL_CHAR_RE.search(val):
            self.add_error(
                f"{path}.{key}",
                "CONTROL_CHAR",
                f"Field {key!r} contains prohibited control characters.",
            )
            return None
        return val

    def check_enum(
        self, obj: dict[str, Any], key: str, path: str, allowed: frozenset[str]
    ) -> str | None:
        val = obj.get(key)
        if not isinstance(val, str) or val not in allowed:
            self.add_error(
                f"{path}.{key}",
                "INVALID_ENUM",
                f"Field {key!r} must be one of {sorted(allowed)}.",
            )
            return None
        return val

    def check_str_list(
        self,
        obj: dict[str, Any],
        key: str,
        path: str,
        *,
        min_items: int,
        max_items: int,
        safe_paths: bool = False,
    ) -> list[str]:
        val = obj.get(key)
        field_path = f"{path}.{key}"
        if not isinstance(val, list):
            self.add_error(field_path, "TYPE_ERROR", f"Field {key!r} must be an array of strings.")
            return []
        if len(val) < min_items or len(val) > max_items:
            self.add_error(
                field_path,
                "LIST_LENGTH",
                f"Field {key!r} must contain between {min_items} and {max_items} items.",
            )
        valid_items: list[str] = []
        for idx, item in enumerate(val):
            item_path = f"{field_path}[{idx}]"
            if not _is_non_empty_str(item):
                self.add_error(item_path, "INVALID_STRING", "Array entry must be a non-empty string.")
                continue
            if CONTROL_CHAR_RE.search(item):
                self.add_error(item_path, "CONTROL_CHAR", "Array entry contains control characters.")
                continue
            if safe_paths and not _is_safe_relative_path(item):
                self.add_error(
                    item_path,
                    "UNSAFE_PATH",
                    f"Path {item!r} violates safe relative path constraints.",
                )
                continue
            valid_items.append(item)
        return valid_items

    def validate(self) -> list[ValidationErrorItem]:
        root_required = frozenset(
            {
                "schema_version",
                "mission_id",
                "mission_mode",
                "evidence_trust_level",
                "target",
                "hypotheses",
                "test_cases",
                "findings",
                "handoff",
            }
        )
        self.check_keys(self.data, "$", root_required)

        if self.data.get("schema_version") != SCHEMA_VERSION:
            self.add_error(
                "$.schema_version",
                "UNSUPPORTED_SCHEMA",
                f"schema_version must equal {SCHEMA_VERSION!r}.",
            )

        mission_id = self.data.get("mission_id")
        if not isinstance(mission_id, str) or not MISSION_ID_RE.match(mission_id):
            self.add_error(
                "$.mission_id",
                "INVALID_ID",
                "mission_id must match ^[A-Za-z0-9._-]{3,80}$.",
            )

        mission_mode = self.check_enum(self.data, "mission_mode", "$", MISSION_MODES)
        trust_level = self.check_enum(
            self.data, "evidence_trust_level", "$", EVIDENCE_TRUST_LEVELS
        )

        if mission_mode in {"PLANNING_ONLY", "BLOCKED"} and trust_level != "STRUCTURAL_ONLY":
            self.add_error(
                "$.evidence_trust_level",
                "TRUST_LEVEL_MISMATCH",
                f"mission_mode={mission_mode} requires evidence_trust_level='STRUCTURAL_ONLY'.",
            )
        if mission_mode == "ISOLATED_EXECUTION" and trust_level != "CALLER_REPORTED":
            self.add_error(
                "$.evidence_trust_level",
                "TRUST_LEVEL_MISMATCH",
                "mission_mode='ISOLATED_EXECUTION' requires evidence_trust_level='CALLER_REPORTED'.",
            )

        target_info = self._validate_target(mission_mode)
        hypotheses_by_id = self._validate_hypotheses()
        cases_by_id = self._validate_test_cases(
            mission_mode=mission_mode,
            target_info=target_info,
            hypotheses_by_id=hypotheses_by_id,
        )
        findings_by_case = self._validate_findings(
            mission_mode=mission_mode,
            target_revision=target_info.get("revision"),
            cases_by_id=cases_by_id,
        )
        self._validate_cross_section_invariants(
            mission_mode=mission_mode,
            hypotheses_by_id=hypotheses_by_id,
            cases_by_id=cases_by_id,
            findings_by_case=findings_by_case,
        )
        self._validate_handoff(
            mission_mode=mission_mode,
            cases_by_id=cases_by_id,
            findings_count=sum(len(v) for v in findings_by_case.values()),
        )
        return self.errors

    def _validate_target(self, mission_mode: str | None) -> dict[str, Any]:
        target = self.data.get("target")
        required = frozenset(
            {
                "repository",
                "revision",
                "behavioral_contract",
                "affected_components",
                "environment_classification",
                "authorized_scope",
            }
        )
        if not self.check_keys(target, "$.target", required):
            return {}

        self.check_non_empty_str(target, "repository", "$.target")
        revision = target.get("revision")
        if not isinstance(revision, str) or (
            revision != "UNVERIFIED" and not SHA40_RE.match(revision)
        ):
            self.add_error(
                "$.target.revision",
                "INVALID_REVISION",
                "revision must be an exact 40-character lowercase hex SHA or 'UNVERIFIED'.",
            )
            revision = None

        self.check_non_empty_str(target, "behavioral_contract", "$.target")
        self.check_str_list(
            target,
            "affected_components",
            "$.target",
            min_items=1,
            max_items=100,
            safe_paths=True,
        )
        env_class = self.check_enum(
            target, "environment_classification", "$.target", ENVIRONMENT_CLASSES
        )

        scope = target.get("authorized_scope")
        scope_required = frozenset(
            {
                "authority_reference",
                "permitted_paths",
                "permitted_operations",
                "prohibited_operations",
                "fixture_isolation_declared",
                "fixture_isolation_evidence",
                "max_cases",
                "max_duration_seconds",
            }
        )
        max_cases = 200
        max_duration = 3600
        isolation_declared = False
        authority_unverified = False

        if self.check_keys(scope, "$.target.authorized_scope", scope_required):
            authority_ref = self.check_non_empty_str(
                scope, "authority_reference", "$.target.authorized_scope"
            )
            if authority_ref is not None:
                for pattern in PROMPT_INJECTION_PATTERNS:
                    if pattern.search(authority_ref):
                        self.add_error(
                            "$.target.authorized_scope.authority_reference",
                            "PROMPT_INJECTED_AUTHORITY",
                            "authority_reference contains untrusted prompt-injection or self-approval text.",
                        )
                        break
                if authority_ref.strip().upper() in UNVERIFIED_AUTHORITY_TOKENS:
                    authority_unverified = True

            self.check_str_list(
                scope,
                "permitted_paths",
                "$.target.authorized_scope",
                min_items=1,
                max_items=100,
                safe_paths=True,
            )
            self.check_str_list(
                scope,
                "permitted_operations",
                "$.target.authorized_scope",
                min_items=1,
                max_items=50,
            )
            self.check_str_list(
                scope,
                "prohibited_operations",
                "$.target.authorized_scope",
                min_items=1,
                max_items=50,
            )

            iso_val = scope.get("fixture_isolation_declared")
            if not isinstance(iso_val, bool):
                self.add_error(
                    "$.target.authorized_scope.fixture_isolation_declared",
                    "TYPE_ERROR",
                    "fixture_isolation_declared must be a boolean.",
                )
            else:
                isolation_declared = iso_val

            self.check_non_empty_str(
                scope, "fixture_isolation_evidence", "$.target.authorized_scope"
            )

            mc_val = scope.get("max_cases")
            if not _is_int(mc_val) or not (1 <= mc_val <= 200):
                self.add_error(
                    "$.target.authorized_scope.max_cases",
                    "OUT_OF_RANGE",
                    "max_cases must be an integer between 1 and 200.",
                )
            else:
                max_cases = mc_val

            md_val = scope.get("max_duration_seconds")
            if not _is_int(md_val) or not (1 <= md_val <= 3600):
                self.add_error(
                    "$.target.authorized_scope.max_duration_seconds",
                    "OUT_OF_RANGE",
                    "max_duration_seconds must be an integer between 1 and 3600.",
                )
            else:
                max_duration = md_val

        # Hard safety & authority gates
        if mission_mode == "ISOLATED_EXECUTION":
            if env_class in FORBIDDEN_EXECUTION_ENVIRONMENTS:
                self.add_error(
                    "$.mission_mode",
                    "SAFETY_BOUNDARY_VIOLATION",
                    f"ISOLATED_EXECUTION is prohibited for environment_classification={env_class!r}.",
                )
            if revision == "UNVERIFIED":
                self.add_error(
                    "$.mission_mode",
                    "UNVERIFIED_SOURCE_EXECUTION",
                    "ISOLATED_EXECUTION is prohibited when target.revision is 'UNVERIFIED'.",
                )
            if not isolation_declared:
                self.add_error(
                    "$.mission_mode",
                    "MISSING_ISOLATION",
                    "ISOLATED_EXECUTION requires fixture_isolation_declared=true.",
                )
            if authority_unverified:
                self.add_error(
                    "$.mission_mode",
                    "MISSING_AUTHORITY",
                    "ISOLATED_EXECUTION requires an explicit verified authority_reference.",
                )

        return {
            "revision": revision,
            "env_class": env_class,
            "max_cases": max_cases,
            "max_duration_seconds": max_duration,
        }

    def _validate_hypotheses(self) -> dict[str, dict[str, Any]]:
        raw = self.data.get("hypotheses")
        if not isinstance(raw, list) or not (1 <= len(raw) <= 200):
            self.add_error(
                "$.hypotheses",
                "LIST_LENGTH",
                "hypotheses must be an array of 1 to 200 objects.",
            )
            return {}

        required = frozenset(
            {
                "hypothesis_id",
                "failure_family",
                "source_reference",
                "invariant",
                "assumption_inverted",
                "mechanism",
                "rationale",
                "priority",
                "confidence",
                "is_confirmed_defect",
            }
        )
        seen: dict[str, dict[str, Any]] = {}
        for idx, item in enumerate(raw):
            path = f"$.hypotheses[{idx}]"
            if not self.check_keys(item, path, required):
                continue
            hid = item.get("hypothesis_id")
            if not isinstance(hid, str) or not ENTITY_ID_RE.match(hid):
                self.add_error(
                    f"{path}.hypothesis_id",
                    "INVALID_ID",
                    "hypothesis_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif hid in seen:
                self.add_error(
                    f"{path}.hypothesis_id",
                    "DUPLICATE_ID",
                    f"Duplicate hypothesis_id {hid!r}.",
                )
            else:
                seen[hid] = item

            self.check_enum(item, "failure_family", path, FAILURE_FAMILIES)
            src_ref = self.check_non_empty_str(item, "source_reference", path)
            if src_ref is not None:
                ref_path_part = src_ref.split(":", 1)[0]
                if not _is_safe_relative_path(ref_path_part) or UNSAFE_PATH_CHARS_RE.search(src_ref):
                    self.add_error(
                        f"{path}.source_reference",
                        "UNSAFE_PATH",
                        "source_reference contains path traversal, home expansion, or unsafe characters.",
                    )
            self.check_non_empty_str(item, "invariant", path)
            self.check_non_empty_str(item, "assumption_inverted", path)
            self.check_non_empty_str(item, "mechanism", path)
            self.check_non_empty_str(item, "rationale", path)
            self.check_enum(item, "priority", path, SEVERITIES)
            self.check_enum(item, "confidence", path, CONFIDENCES)
            if not isinstance(item.get("is_confirmed_defect"), bool):
                self.add_error(
                    f"{path}.is_confirmed_defect",
                    "TYPE_ERROR",
                    "is_confirmed_defect must be a boolean.",
                )
        return seen

    def _validate_test_cases(
        self,
        *,
        mission_mode: str | None,
        target_info: dict[str, Any],
        hypotheses_by_id: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        raw = self.data.get("test_cases")
        max_cases = target_info.get("max_cases", 200)
        max_duration = target_info.get("max_duration_seconds", 3600)
        target_revision = target_info.get("revision")

        if not isinstance(raw, list) or len(raw) < 1:
            self.add_error(
                "$.test_cases",
                "LIST_LENGTH",
                "test_cases must be a non-empty array.",
            )
            return {}
        if len(raw) > max_cases:
            self.add_error(
                "$.test_cases",
                "RESOURCE_BUDGET_EXCEEDED",
                f"test_cases length ({len(raw)}) exceeds authorized_scope.max_cases ({max_cases}).",
            )

        required = frozenset(
            {
                "test_case_id",
                "hypothesis_id",
                "target_behavior",
                "preconditions",
                "stimulus",
                "execution_procedure",
                "expected_result",
                "failure_condition",
                "evidence_requirements",
                "safety_boundaries",
                "cleanup_requirements",
                "time_limit_seconds",
                "execution_state",
                "result",
            }
        )
        optional = frozenset({"blocked_reason", "evidence_receipt"})
        seen: dict[str, dict[str, Any]] = {}
        total_time = 0

        for idx, item in enumerate(raw):
            path = f"$.test_cases[{idx}]"
            if not self.check_keys(item, path, required, optional):
                continue

            tcid = item.get("test_case_id")
            if not isinstance(tcid, str) or not ENTITY_ID_RE.match(tcid):
                self.add_error(
                    f"{path}.test_case_id",
                    "INVALID_ID",
                    "test_case_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif tcid in seen:
                self.add_error(
                    f"{path}.test_case_id",
                    "DUPLICATE_ID",
                    f"Duplicate test_case_id {tcid!r}.",
                )
            else:
                seen[tcid] = item

            hid = item.get("hypothesis_id")
            if not isinstance(hid, str) or hid not in hypotheses_by_id:
                self.add_error(
                    f"{path}.hypothesis_id",
                    "UNKNOWN_REFERENCE",
                    f"hypothesis_id {hid!r} does not reference a defined hypothesis.",
                )

            self.check_non_empty_str(item, "target_behavior", path)
            self.check_str_list(item, "preconditions", path, min_items=1, max_items=30)
            self.check_non_empty_str(item, "stimulus", path)
            self.check_str_list(item, "execution_procedure", path, min_items=1, max_items=30)
            self.check_non_empty_str(item, "expected_result", path)
            self.check_non_empty_str(item, "failure_condition", path)
            self.check_str_list(item, "evidence_requirements", path, min_items=1, max_items=20)
            self.check_str_list(item, "safety_boundaries", path, min_items=1, max_items=20)
            self.check_str_list(item, "cleanup_requirements", path, min_items=1, max_items=20)

            tl = item.get("time_limit_seconds")
            if not _is_int(tl) or tl < 1:
                self.add_error(
                    f"{path}.time_limit_seconds",
                    "OUT_OF_RANGE",
                    "time_limit_seconds must be a positive integer.",
                )
            else:
                if tl > max_duration:
                    self.add_error(
                        f"{path}.time_limit_seconds",
                        "RESOURCE_BUDGET_EXCEEDED",
                        f"time_limit_seconds ({tl}) exceeds max_duration_seconds ({max_duration}).",
                    )
                total_time += tl

            exec_state = self.check_enum(item, "execution_state", path, EXECUTION_STATES)
            result = self.check_enum(item, "result", path, TEST_RESULTS)
            receipt = item.get("evidence_receipt")
            blocked_reason = item.get("blocked_reason")

            # Strict state-to-result consistency
            if exec_state == "PLANNED":
                if result != "NOT_RUN":
                    self.add_error(
                        f"{path}.result",
                        "CONTRADICTORY_STATUS",
                        "PLANNED test case must have result='NOT_RUN'.",
                    )
                if receipt is not None:
                    self.add_error(
                        f"{path}.evidence_receipt",
                        "UNSUPPORTED_EXECUTION_CLAIM",
                        "PLANNED test case must not include an evidence_receipt.",
                    )
            elif exec_state == "SKIPPED_BLOCKED":
                if result != "BLOCKED":
                    self.add_error(
                        f"{path}.result",
                        "CONTRADICTORY_STATUS",
                        "SKIPPED_BLOCKED test case must have result='BLOCKED'.",
                    )
                if blocked_reason is None or not _is_non_empty_str(blocked_reason):
                    self.add_error(
                        f"{path}.blocked_reason",
                        "MISSING_BLOCKED_REASON",
                        "BLOCKED test case must provide a non-empty blocked_reason.",
                    )
                else:
                    self.check_non_empty_str(item, "blocked_reason", path)
                if receipt is not None:
                    self.add_error(
                        f"{path}.evidence_receipt",
                        "UNSUPPORTED_EXECUTION_CLAIM",
                        "SKIPPED_BLOCKED test case must not include an evidence_receipt.",
                    )
            elif exec_state == "EXECUTED":
                if mission_mode != "ISOLATED_EXECUTION":
                    self.add_error(
                        f"{path}.execution_state",
                        "UNAUTHORIZED_EXECUTION_CLAIM",
                        f"EXECUTED test cases are forbidden under mission_mode={mission_mode!r}.",
                    )
                if result not in EXECUTED_RESULTS:
                    self.add_error(
                        f"{path}.result",
                        "CONTRADICTORY_STATUS",
                        f"EXECUTED test case must have result in {sorted(EXECUTED_RESULTS)}.",
                    )
                if receipt is None:
                    self.add_error(
                        f"{path}.evidence_receipt",
                        "MISSING_EVIDENCE_RECEIPT",
                        "EXECUTED test case requires a complete evidence_receipt (prevents fabricated PASS/FAIL).",
                    )
                else:
                    self._validate_receipt(receipt, f"{path}.evidence_receipt", target_revision)

            if result != "BLOCKED" and blocked_reason is not None:
                self.add_error(
                    f"{path}.blocked_reason",
                    "CONTRADICTORY_STATUS",
                    "blocked_reason is permitted only when result='BLOCKED'.",
                )

            if mission_mode in {"PLANNING_ONLY", "BLOCKED"} and result in EXECUTED_RESULTS:
                self.add_error(
                    f"{path}.result",
                    "UNAUTHORIZED_EXECUTION_CLAIM",
                    f"Result {result!r} is prohibited under mission_mode={mission_mode!r}.",
                )

        if total_time > max_duration:
            self.add_error(
                "$.test_cases",
                "RESOURCE_BUDGET_EXCEEDED",
                f"Aggregate test_cases time_limit_seconds ({total_time}) exceeds "
                f"authorized_scope.max_duration_seconds ({max_duration}).",
            )
        return seen

    def _validate_receipt(
        self, receipt: Any, path: str, target_revision: str | None
    ) -> None:
        required = frozenset(
            {
                "actor",
                "environment",
                "command",
                "exit_code",
                "observed_output",
                "observed_at",
                "source_revision",
                "provenance",
                "limitations",
            }
        )
        if not self.check_keys(receipt, path, required):
            return
        self.check_non_empty_str(receipt, "actor", path)
        self.check_non_empty_str(receipt, "environment", path)
        self.check_non_empty_str(receipt, "command", path)
        if not _is_int(receipt.get("exit_code")):
            self.add_error(f"{path}.exit_code", "TYPE_ERROR", "exit_code must be an integer.")
        self.check_non_empty_str(receipt, "observed_output", path)
        obs_at = receipt.get("observed_at")
        if not isinstance(obs_at, str) or not _is_valid_iso_timestamp(obs_at):
            self.add_error(
                f"{path}.observed_at",
                "INVALID_TIMESTAMP",
                "observed_at must be a timezone-aware ISO-8601 timestamp (e.g. 2026-12-22T00:00:00Z).",
            )
        rec_rev = receipt.get("source_revision")
        if not isinstance(rec_rev, str) or not SHA40_RE.match(rec_rev):
            self.add_error(
                f"{path}.source_revision",
                "INVALID_REVISION",
                "evidence_receipt.source_revision must be an exact 40-character lowercase hex SHA.",
            )
        elif target_revision and rec_rev != target_revision:
            self.add_error(
                f"{path}.source_revision",
                "STALE_SOURCE_EVIDENCE",
                f"evidence_receipt.source_revision ({rec_rev}) does not match target.revision ({target_revision}).",
            )
        if receipt.get("provenance") != "CALLER_REPORTED":
            self.add_error(
                f"{path}.provenance",
                "INVALID_PROVENANCE",
                "Standalone mission evidence_receipt.provenance must equal 'CALLER_REPORTED'.",
            )
        self.check_non_empty_str(receipt, "limitations", path)

    def _validate_findings(
        self,
        *,
        mission_mode: str | None,
        target_revision: str | None,
        cases_by_id: dict[str, dict[str, Any]],
    ) -> dict[str, list[dict[str, Any]]]:
        raw = self.data.get("findings")
        if not isinstance(raw, list) or len(raw) > 200:
            self.add_error(
                "$.findings",
                "LIST_LENGTH",
                "findings must be an array of 0 to 200 objects.",
            )
            return {}

        if mission_mode in {"PLANNING_ONLY", "BLOCKED"} and len(raw) > 0:
            self.add_error(
                "$.findings",
                "UNSUPPORTED_FINDING",
                f"findings must be empty under mission_mode={mission_mode!r}.",
            )

        required = frozenset(
            {
                "finding_id",
                "test_case_id",
                "severity",
                "severity_rationale",
                "affected_component",
                "source_revision",
                "reproduction",
                "expected_behavior",
                "observed_behavior",
                "supporting_evidence",
                "impact",
                "recommended_remediation",
                "regression_requirements",
                "status",
            }
        )
        repro_required = frozenset({"commands", "inputs", "environment", "reliability"})
        seen_ids: set[str] = set()
        by_case: dict[str, list[dict[str, Any]]] = {}

        for idx, item in enumerate(raw):
            path = f"$.findings[{idx}]"
            if not self.check_keys(item, path, required):
                continue
            fid = item.get("finding_id")
            if not isinstance(fid, str) or not ENTITY_ID_RE.match(fid):
                self.add_error(
                    f"{path}.finding_id",
                    "INVALID_ID",
                    "finding_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif fid in seen_ids:
                self.add_error(
                    f"{path}.finding_id",
                    "DUPLICATE_ID",
                    f"Duplicate finding_id {fid!r}.",
                )
            else:
                seen_ids.add(fid)

            tcid = item.get("test_case_id")
            if not isinstance(tcid, str) or tcid not in cases_by_id:
                self.add_error(
                    f"{path}.test_case_id",
                    "UNKNOWN_REFERENCE",
                    f"test_case_id {tcid!r} does not reference a defined test case.",
                )
            else:
                linked_case = cases_by_id[tcid]
                if linked_case.get("result") != "FAIL":
                    self.add_error(
                        f"{path}.test_case_id",
                        "CONTRADICTORY_FINDING",
                        f"Finding {fid!r} references test_case {tcid!r} whose result is "
                        f"{linked_case.get('result')!r}, not 'FAIL'.",
                    )
                by_case.setdefault(tcid, []).append(item)

            self.check_enum(item, "severity", path, SEVERITIES)
            self.check_non_empty_str(item, "severity_rationale", path)
            comp = self.check_non_empty_str(item, "affected_component", path)
            if comp is not None and not _is_safe_relative_path(comp):
                self.add_error(
                    f"{path}.affected_component",
                    "UNSAFE_PATH",
                    f"affected_component {comp!r} violates safe relative path constraints.",
                )
            f_rev = item.get("source_revision")
            if not isinstance(f_rev, str) or not SHA40_RE.match(f_rev):
                self.add_error(
                    f"{path}.source_revision",
                    "INVALID_REVISION",
                    "finding.source_revision must be an exact 40-character lowercase hex SHA.",
                )
            elif target_revision and f_rev != target_revision:
                self.add_error(
                    f"{path}.source_revision",
                    "STALE_SOURCE_EVIDENCE",
                    f"finding.source_revision ({f_rev}) does not match target.revision ({target_revision}).",
                )

            repro = item.get("reproduction")
            if self.check_keys(repro, f"{path}.reproduction", repro_required):
                self.check_str_list(
                    repro, "commands", f"{path}.reproduction", min_items=1, max_items=20
                )
                self.check_non_empty_str(repro, "inputs", f"{path}.reproduction")
                self.check_non_empty_str(repro, "environment", f"{path}.reproduction")
                self.check_enum(repro, "reliability", f"{path}.reproduction", RELIABILITIES)

            self.check_non_empty_str(item, "expected_behavior", path)
            self.check_non_empty_str(item, "observed_behavior", path)
            self.check_str_list(item, "supporting_evidence", path, min_items=1, max_items=20)
            self.check_non_empty_str(item, "impact", path)
            self.check_non_empty_str(item, "recommended_remediation", path)
            self.check_str_list(item, "regression_requirements", path, min_items=1, max_items=20)
            self.check_enum(item, "status", path, FINDING_STATUSES)

        return by_case

    def _validate_cross_section_invariants(
        self,
        *,
        mission_mode: str | None,
        hypotheses_by_id: dict[str, dict[str, Any]],
        cases_by_id: dict[str, dict[str, Any]],
        findings_by_case: dict[str, list[dict[str, Any]]],
    ) -> None:
        executed_count = sum(
            1 for c in cases_by_id.values() if c.get("execution_state") == "EXECUTED"
        )
        blocked_count = sum(
            1 for c in cases_by_id.values() if c.get("result") == "BLOCKED"
        )

        if mission_mode == "ISOLATED_EXECUTION" and executed_count == 0:
            self.add_error(
                "$.mission_mode",
                "CONTRADICTORY_MODE",
                "ISOLATED_EXECUTION mission must contain at least one EXECUTED test case.",
            )
        if mission_mode == "BLOCKED" and blocked_count == 0:
            self.add_error(
                "$.mission_mode",
                "CONTRADICTORY_MODE",
                "BLOCKED mission must contain at least one BLOCKED test case.",
            )

        # Every FAIL test case must have at least one finding
        confirmed_hypotheses: set[str] = set()
        for tcid, case in cases_by_id.items():
            if case.get("result") == "FAIL":
                if not findings_by_case.get(tcid):
                    self.add_error(
                        "$.findings",
                        "MISSING_FINDING",
                        f"FAIL test case {tcid!r} requires at least one linked defect finding.",
                    )
                else:
                    hid = case.get("hypothesis_id")
                    if isinstance(hid, str):
                        confirmed_hypotheses.add(hid)

        # Hypothesis is_confirmed_defect must exactly reflect confirmed findings
        for hid, hyp in hypotheses_by_id.items():
            flag = hyp.get("is_confirmed_defect")
            if flag is True and hid not in confirmed_hypotheses:
                self.add_error(
                    "$.hypotheses",
                    "UNSUPPORTED_DEFECT_CLAIM",
                    f"Hypothesis {hid!r} sets is_confirmed_defect=true without a linked FAIL test case and finding.",
                )
            elif flag is False and hid in confirmed_hypotheses:
                self.add_error(
                    "$.hypotheses",
                    "CONTRADICTORY_STATUS",
                    f"Hypothesis {hid!r} has a confirmed finding but sets is_confirmed_defect=false.",
                )

    def _validate_handoff(
        self,
        *,
        mission_mode: str | None,
        cases_by_id: dict[str, dict[str, Any]],
        findings_count: int,
    ) -> None:
        handoff = self.data.get("handoff")
        required = frozenset(
            {
                "auto_mutation_performed",
                "independent_review_required",
                "disposition",
                "remediation_tasks",
                "limitations",
                "next_owner_action",
            }
        )
        if not self.check_keys(handoff, "$.handoff", required):
            return

        if handoff.get("auto_mutation_performed") is not False:
            self.add_error(
                "$.handoff.auto_mutation_performed",
                "AUTO_MUTATION_PROHIBITED",
                "Break Smith must not automatically modify customer application code (auto_mutation_performed must be false).",
            )
        if handoff.get("independent_review_required") is not True:
            self.add_error(
                "$.handoff.independent_review_required",
                "INDEPENDENT_REVIEW_REQUIRED",
                "independent_review_required must be true.",
            )

        disposition = self.check_enum(handoff, "disposition", "$.handoff", DISPOSITIONS)
        remediation_tasks = self.check_str_list(
            handoff, "remediation_tasks", "$.handoff", min_items=0, max_items=100
        )
        if findings_count > 0 and len(remediation_tasks) == 0:
            self.add_error(
                "$.handoff.remediation_tasks",
                "MISSING_REMEDIATION_HANDOFF",
                "remediation_tasks must be non-empty when findings are present.",
            )
        self.check_str_list(handoff, "limitations", "$.handoff", min_items=1, max_items=30)
        self.check_non_empty_str(handoff, "next_owner_action", "$.handoff")

        results = [c.get("result") for c in cases_by_id.values()]
        fail_count = results.count("FAIL")
        pass_count = results.count("PASS")
        inconclusive_count = results.count("INCONCLUSIVE")
        blocked_count = results.count("BLOCKED")

        if disposition == "PLANNING_ONLY":
            if mission_mode != "PLANNING_ONLY" or findings_count > 0 or (fail_count + pass_count + inconclusive_count) > 0:
                self.add_error(
                    "$.handoff.disposition",
                    "CONTRADICTORY_DISPOSITION",
                    "disposition='PLANNING_ONLY' requires mission_mode='PLANNING_ONLY', zero executed cases, and zero findings.",
                )
        elif disposition == "DEFECTS_FOUND":
            if mission_mode != "ISOLATED_EXECUTION" or fail_count == 0 or findings_count == 0:
                self.add_error(
                    "$.handoff.disposition",
                    "CONTRADICTORY_DISPOSITION",
                    "disposition='DEFECTS_FOUND' requires ISOLATED_EXECUTION, >=1 FAIL test case, and >=1 finding.",
                )
        elif disposition == "NO_DEFECTS_OBSERVED":
            if (
                mission_mode != "ISOLATED_EXECUTION"
                or pass_count == 0
                or fail_count > 0
                or inconclusive_count > 0
                or findings_count > 0
            ):
                self.add_error(
                    "$.handoff.disposition",
                    "CONTRADICTORY_DISPOSITION",
                    "disposition='NO_DEFECTS_OBSERVED' requires ISOLATED_EXECUTION, >=1 PASS, and zero FAIL/INCONCLUSIVE/findings.",
                )
        elif disposition == "BLOCKED":
            if blocked_count == 0 or fail_count > 0 or findings_count > 0:
                self.add_error(
                    "$.handoff.disposition",
                    "CONTRADICTORY_DISPOSITION",
                    "disposition='BLOCKED' requires >=1 BLOCKED case and zero FAIL cases/findings.",
                )
        elif disposition == "INCONCLUSIVE":
            if mission_mode != "ISOLATED_EXECUTION" or inconclusive_count == 0 or fail_count > 0:
                self.add_error(
                    "$.handoff.disposition",
                    "CONTRADICTORY_DISPOSITION",
                    "disposition='INCONCLUSIVE' requires ISOLATED_EXECUTION, >=1 INCONCLUSIVE case, and zero FAIL cases.",
                )


def validate_mission(data: dict[str, Any]) -> list[ValidationErrorItem]:
    """Validate a parsed Break Mission dictionary and return deterministic errors."""
    return _Validator(data).validate()


def _safe_md(text: Any) -> str:
    """Escape HTML and table-breaking characters for safe Markdown rendering."""
    cleaned = CONTROL_CHAR_RE.sub("", str(text))
    escaped = html.escape(cleaned, quote=True)
    return escaped.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_markdown(mission: dict[str, Any]) -> str:
    """Render a structurally valid Break Mission dict into safe Markdown."""
    target = mission["target"]
    scope = target["authorized_scope"]
    handoff = mission["handoff"]
    cases = mission["test_cases"]
    findings = mission["findings"]

    counts = {status: 0 for status in ("PASS", "FAIL", "NOT_RUN", "BLOCKED", "INCONCLUSIVE")}
    for case in cases:
        counts[case["result"]] += 1

    lines: list[str] = [
        f"# Break Smith Mission Dossier: `{_safe_md(mission['mission_id'])}`",
        "",
        "> **STRUCTURAL VALIDATION ONLY — CALLER-REPORTED EVIDENCE — NOT INDEPENDENT ACCEPTANCE**",
        "",
        "## Target Reconstruction",
        "",
        f"- **Repository:** `{_safe_md(target['repository'])}`",
        f"- **Source Revision:** `{_safe_md(target['revision'])}`",
        f"- **Mission Mode:** `{_safe_md(mission['mission_mode'])}`",
        f"- **Evidence Trust Level:** `{_safe_md(mission['evidence_trust_level'])}`",
        f"- **Environment Classification:** `{_safe_md(target['environment_classification'])}`",
        f"- **Behavioral Contract:** {_safe_md(target['behavioral_contract'])}",
        f"- **Authority Reference:** {_safe_md(scope['authority_reference'])}",
        f"- **Fixture Isolation Declared:** `{scope['fixture_isolation_declared']}` — {_safe_md(scope['fixture_isolation_evidence'])}",
        f"- **Budget Caps:** `max_cases={scope['max_cases']}`, `max_duration_seconds={scope['max_duration_seconds']}`",
        "",
        "## Result Summary",
        "",
        f"| PASS | FAIL | NOT_RUN | BLOCKED | INCONCLUSIVE | Findings | Disposition |",
        f"|---:|---:|---:|---:|---:|---:|---|",
        f"| {counts['PASS']} | {counts['FAIL']} | {counts['NOT_RUN']} | {counts['BLOCKED']} | {counts['INCONCLUSIVE']} | {len(findings)} | `{_safe_md(handoff['disposition'])}` |",
        "",
        "## Adversarial Test Cases",
        "",
        "| Case ID | Hypothesis | State | Result | Time Cap (s) | Target Behavior |",
        "|---|---|---|---|---:|---|",
    ]
    for case in cases:
        behavior_cell = _safe_md(case["target_behavior"])
        if case.get("blocked_reason"):
            behavior_cell += f" (Blocked: {_safe_md(case['blocked_reason'])})"
        lines.append(
            f"| `{_safe_md(case['test_case_id'])}` | `{_safe_md(case['hypothesis_id'])}` "
            f"| `{_safe_md(case['execution_state'])}` | `{_safe_md(case['result'])}` "
            f"| {case['time_limit_seconds']} | {behavior_cell} |"
        )

    lines.append("")
    lines.append("## Confirmed Findings (Caller-Reported)")
    lines.append("")
    if not findings:
        lines.append("_No confirmed defects recorded in this mission artifact._")
    else:
        for finding in findings:
            repro = finding["reproduction"]
            lines.extend(
                [
                    f"### `{_safe_md(finding['finding_id'])}` — `{_safe_md(finding['severity'])}` (`{_safe_md(finding['affected_component'])}`)",
                    "",
                    f"- **Linked Test Case:** `{_safe_md(finding['test_case_id'])}`",
                    f"- **Source Revision:** `{_safe_md(finding['source_revision'])}`",
                    f"- **Status:** `{_safe_md(finding['status'])}`",
                    f"- **Severity Rationale:** {_safe_md(finding['severity_rationale'])}",
                    f"- **Expected Behavior:** {_safe_md(finding['expected_behavior'])}",
                    f"- **Observed Behavior:** {_safe_md(finding['observed_behavior'])}",
                    f"- **Reproduction Reliability:** `{_safe_md(repro['reliability'])}`",
                    f"- **Reproduction Environment:** {_safe_md(repro['environment'])}",
                    f"- **Reproduction Inputs:** {_safe_md(repro['inputs'])}",
                    f"- **Reproduction Commands:** `{_safe_md(' && '.join(repro['commands']))}`",
                    f"- **Impact:** {_safe_md(finding['impact'])}",
                    f"- **Recommended Remediation (Advisory):** {_safe_md(finding['recommended_remediation'])}",
                    "",
                ]
            )

    lines.extend(
        [
            "## Non-Mutating Engineering Handoff",
            "",
            f"- **Auto-Mutation Performed:** `{handoff['auto_mutation_performed']}`",
            f"- **Independent Review Required:** `{handoff['independent_review_required']}`",
            f"- **Next Owner Action:** {_safe_md(handoff['next_owner_action'])}",
            "",
            "### Limitations",
            "",
        ]
    )
    for lim in handoff["limitations"]:
        lines.append(f"- {_safe_md(lim)}")

    if handoff["remediation_tasks"]:
        lines.extend(["", "### Remediation Tasks", ""])
        for task in handoff["remediation_tasks"]:
            lines.append(f"- {_safe_md(task)}")

    return "\n".join(lines) + "\n"


def build_summary_payload(mission: dict[str, Any], errors: list[ValidationErrorItem]) -> dict[str, Any]:
    """Build deterministic JSON report summarizing validation outcome."""
    valid = len(errors) == 0
    counts = {status: 0 for status in ("PASS", "FAIL", "NOT_RUN", "BLOCKED", "INCONCLUSIVE")}
    if valid:
        for case in mission["test_cases"]:
            counts[case["result"]] += 1
    return {
        "valid": valid,
        "validation_scope": "STRUCTURAL_AND_CONSISTENCY_ONLY",
        "independent_acceptance": False,
        "mission_id": mission.get("mission_id"),
        "mission_mode": mission.get("mission_mode"),
        "evidence_trust_level": mission.get("evidence_trust_level"),
        "result_counts": counts if valid else None,
        "findings_count": len(mission["findings"]) if valid else None,
        "disposition": mission["handoff"]["disposition"] if valid else None,
        "error_count": len(errors),
        "errors": [err.to_dict() for err in errors],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate a Kirion Break Smith mission JSON artifact and optionally render safe Markdown."
    )
    parser.add_argument(
        "input_path",
        help="Path to the Break Mission JSON file, or '-' to read UTF-8 JSON from stdin.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format when validation succeeds (default: json). Errors are always emitted as JSON.",
    )
    args = parser.parse_args(argv)

    try:
        if args.input_path == "-":
            raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        else:
            path = Path(args.input_path)
            if not path.is_file():
                raise MissionLoadError(f"File not found: {args.input_path}")
            if path.stat().st_size > MAX_INPUT_BYTES:
                raise MissionLoadError(
                    f"Input exceeds maximum allowed size of {MAX_INPUT_BYTES} bytes."
                )
            raw = path.read_bytes()
        mission = load_mission_json(raw)
    except (OSError, MissionLoadError) as exc:
        err_payload = {
            "valid": False,
            "validation_scope": "LOAD_ERROR",
            "independent_acceptance": False,
            "error_count": 1,
            "errors": [{"path": "$", "code": "LOAD_ERROR", "message": str(exc)}],
        }
        sys.stdout.write(json.dumps(err_payload, indent=2) + "\n")
        return 2

    errors = validate_mission(mission)
    if errors:
        payload = build_summary_payload(mission, errors)
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        return 1

    if args.format == "markdown":
        sys.stdout.write(render_markdown(mission))
    else:
        payload = build_summary_payload(mission, errors)
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
