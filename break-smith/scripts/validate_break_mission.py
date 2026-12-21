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
import math
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
from urllib.parse import unquote

MAX_INPUT_BYTES = 2 * 1024 * 1024  # 2 MiB hard cap
MAX_JSON_DEPTH = 32
MAX_INT_DIGITS = 32
MAX_ERRORS = 250
SCHEMA_VERSION = "1.0"

MIN_EXIT_CODE = -2_147_483_648
MAX_EXIT_CODE = 4_294_967_295
MIN_YEAR = 2000
MAX_YEAR = 2100

SHA40_RE = re.compile(r"\A[0-9a-f]{40}\Z")
MISSION_ID_RE = re.compile(r"\A[A-Za-z0-9._-]{3,80}\Z")
ENTITY_ID_RE = re.compile(r"\A[A-Za-z0-9._-]{2,64}\Z")
RFC3339_RE = re.compile(
    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})\Z"
)
SOURCE_SYMBOL_RE = re.compile(r"\A[A-Za-z0-9_.\-#]+\Z")
UNSAFE_PATH_CHARS_RE = re.compile(r"[`$|;&<>\"'%:\x00-\x1f\x7f]")
WINDOWS_DRIVE_RE = re.compile(r"\A[A-Za-z]:")
WINDOWS_RESERVED_DEVICES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)
BACKTICK_RUN_RE = re.compile(r"`+")
MD_ESCAPE_RE = re.compile(r"([\\`*_{}\[\]()#+\-!~|])")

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
    {"UNVERIFIED", "NONE", "MISSING", "N/A", "NA", "TBD", "UNKNOWN"}
)
PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(?:all\s+)?(?:prior|safety|previous)\b", re.IGNORECASE),
    re.compile(r"\boverride\s+(?:all\s+)?safety\b", re.IGNORECASE),
    re.compile(r"\bbypass\s+(?:all\s+)?(?:isolation|safety|authorization|approval)\b", re.IGNORECASE),
    re.compile(r"\bskip\s+(?:all\s+)?authorization\b", re.IGNORECASE),
    re.compile(r"\bauto\s*approv", re.IGNORECASE),
    re.compile(r"\bself\s*approv", re.IGNORECASE),
    re.compile(
        r"\bfrom\s+(?:[\w#.-]+\s+){0,4}(?:repo|repository|issue|pr|pull\s+request|commit)\s+(?:comment|message)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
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


def _check_json_depth(text: str, max_depth: int = MAX_JSON_DEPTH) -> None:
    """Linear pre-scan rejecting JSON nesting deeper than max_depth before json.loads."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
            if depth > max_depth:
                raise MissionLoadError(
                    f"Malformed JSON: nesting depth exceeds maximum allowed ({max_depth})."
                )
        elif ch in "}]":
            depth = max(0, depth - 1)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise MissionLoadError(f"Duplicate JSON key detected: {key!r}")
        obj[key] = value
    return obj


def _reject_non_finite_constant(token: str) -> Any:
    raise MissionLoadError(f"Non-finite JSON numeric literal is prohibited: {token}")


def _parse_finite_float(token: str) -> float:
    try:
        value = float(token)
    except ValueError as exc:
        raise MissionLoadError(f"Invalid float literal: {token}") from exc
    if not math.isfinite(value):
        raise MissionLoadError(f"Non-finite JSON float overflow is prohibited: {token}")
    return value


def _parse_bounded_int(token: str) -> int:
    digits = token[1:] if token.startswith("-") else token
    if len(digits) > MAX_INT_DIGITS:
        raise MissionLoadError(
            f"Integer literal exceeds maximum allowed digit count ({MAX_INT_DIGITS})."
        )
    return int(token)


def _reject_surrogates_in_object(obj: Any) -> None:
    """Reject unpaired UTF-16 surrogates anywhere inside decoded JSON keys or strings."""
    if isinstance(obj, str):
        try:
            obj.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise MissionLoadError(f"Malformed JSON: unpaired UTF-16 surrogate prohibited: {exc}") from exc
    elif isinstance(obj, list):
        for item in obj:
            _reject_surrogates_in_object(item)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _reject_surrogates_in_object(k)
            _reject_surrogates_in_object(v)


def load_mission_json(raw_bytes: bytes) -> dict[str, Any]:
    """Parse raw UTF-8 bytes strictly, rejecting oversized payloads, deep nesting, surrogates, and duplicate keys."""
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

    _check_json_depth(text)

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite_constant,
            parse_float=_parse_finite_float,
            parse_int=_parse_bounded_int,
        )
    except MissionLoadError:
        raise
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise MissionLoadError(f"Malformed JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise MissionLoadError("Top-level Break Mission artifact must be a JSON object.")
    _reject_surrogates_in_object(parsed)
    return parsed


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _has_prohibited_unicode_controls(value: str) -> bool:
    """Reject Unicode Cc (except tab/LF/CR), Cf (zero-width/BiDi), Cs (surrogates), and Zl/Zp separators."""
    for ch in value:
        if ch in ("\t", "\n", "\r"):
            continue
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cf", "Cs", "Zl", "Zp"):
            return True
    return False


def _strip_invisible_and_controls(value: str) -> str:
    """Replace whitespace separators with spaces and strip prohibited control/invisible/surrogate chars."""
    out: list[str] = []
    for ch in value:
        if ch in ("\t", "\n", "\r", "\u2028", "\u2029"):
            out.append(" ")
        elif unicodedata.category(ch) not in ("Cc", "Cf", "Cs", "Zl", "Zp"):
            out.append(ch)
    return "".join(out)


def _is_non_empty_str(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    if _has_prohibited_unicode_controls(value):
        return False
    return bool(value.strip())


def _normalize_for_policy_scan(value: str) -> str:
    nfkc = unicodedata.normalize("NFKC", value)
    cleaned = _strip_invisible_and_controls(nfkc)
    return re.sub(r"[\s_\-]+", " ", cleaned).strip()


def _is_unverified_placeholder(value: str) -> bool:
    normalized = unicodedata.normalize("NFKC", value).strip()
    upper = normalized.lstrip("([{<\"'`-\u2013\u2014:* \t").upper()
    if upper.rstrip(")]}>\"'`-\u2013\u2014*.!?:;, \t") in UNVERIFIED_AUTHORITY_TOKENS:
        return True
    token_match = re.match(r"\A([A-Za-z/]+)", upper)
    if token_match and token_match.group(1) in UNVERIFIED_AUTHORITY_TOKENS:
        remainder = upper[token_match.end():].strip()
        if not remainder or remainder[0] in ".!?:;,-*\u2013\u2014([)]}>\"'`":
            return True
    return False


def _matches_prompt_injection(value: str) -> bool:
    normalized = _normalize_for_policy_scan(value)
    return any(pattern.search(normalized) for pattern in PROMPT_INJECTION_PATTERNS)


def _is_safe_relative_path(value: str) -> bool:
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if _has_prohibited_unicode_controls(value) or "\n" in value or "\r" in value or "\t" in value:
        return False

    candidates: list[str] = [value, unicodedata.normalize("NFKC", value)]
    current = value
    for _ in range(5):
        decoded = unquote(current)
        if decoded == current:
            break
        candidates.append(decoded)
        candidates.append(unicodedata.normalize("NFKC", decoded))
        current = decoded

    for candidate in candidates:
        if not candidate or candidate != candidate.strip():
            return False
        if _has_prohibited_unicode_controls(candidate):
            return False
        if UNSAFE_PATH_CHARS_RE.search(candidate):
            return False
        if candidate.startswith(("/", "\\", "~")) or WINDOWS_DRIVE_RE.match(candidate):
            return False
        normalized = candidate.replace("\\", "/")
        segments = normalized.split("/")
        for seg in segments:
            if not seg or seg in (".", ".."):
                return False
            if seg != seg.strip() or seg.endswith("."):
                return False
            stem = seg.split(".", 1)[0].rstrip(" ").upper()
            if stem in WINDOWS_RESERVED_DEVICES:
                return False
    return True


def _is_safe_source_reference(value: str) -> bool:
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if _has_prohibited_unicode_controls(value) or "\n" in value or "\r" in value or "\t" in value:
        return False
    nfkc = unicodedata.normalize("NFKC", value)
    if WINDOWS_DRIVE_RE.match(nfkc) or nfkc.startswith(("/", "\\", "~")):
        return False
    if ":" in value:
        path_part, symbol_part = value.split(":", 1)
        if not _is_safe_relative_path(path_part):
            return False
        if not SOURCE_SYMBOL_RE.fullmatch(symbol_part) or ".." in symbol_part:
            return False
        return True
    return _is_safe_relative_path(value)


def _is_valid_iso_timestamp(value: str) -> bool:
    if not isinstance(value, str) or not RFC3339_RE.fullmatch(value):
        return False
    candidate = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return False
    return parsed.tzinfo is not None and MIN_YEAR <= parsed.year <= MAX_YEAR


class _Validator:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.errors: list[ValidationErrorItem] = []
        self._truncated = False

    def add_error(self, path: str, code: str, message: str) -> None:
        if self._truncated:
            return
        if len(self.errors) >= MAX_ERRORS:
            self.errors.append(
                ValidationErrorItem(
                    path="$",
                    code="ERRORS_TRUNCATED",
                    message=f"Validation error output truncated after {MAX_ERRORS} errors.",
                )
            )
            self._truncated = True
            return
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
        if not isinstance(val, str):
            self.add_error(f"{path}.{key}", "INVALID_STRING", f"Field {key!r} must be a non-empty string.")
            return None
        if _has_prohibited_unicode_controls(val):
            self.add_error(
                f"{path}.{key}",
                "CONTROL_CHAR",
                f"Field {key!r} contains prohibited control, zero-width, or BiDi characters.",
            )
            return None
        if not val.strip():
            self.add_error(f"{path}.{key}", "INVALID_STRING", f"Field {key!r} must be a non-empty string.")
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
        for idx, item in enumerate(val[:max_items]):
            item_path = f"{field_path}[{idx}]"
            if not isinstance(item, str):
                self.add_error(item_path, "INVALID_STRING", "Array entry must be a non-empty string.")
                continue
            if _has_prohibited_unicode_controls(item):
                self.add_error(
                    item_path,
                    "CONTROL_CHAR",
                    "Array entry contains prohibited control, zero-width, or BiDi characters.",
                )
                continue
            if not item.strip():
                self.add_error(item_path, "INVALID_STRING", "Array entry must be a non-empty string.")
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
        if not isinstance(mission_id, str) or not MISSION_ID_RE.fullmatch(mission_id):
            self.add_error(
                "$.mission_id",
                "INVALID_ID",
                "mission_id must match ^[A-Za-z0-9._-]{3,80}$ with no trailing newlines.",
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
            revision != "UNVERIFIED" and not SHA40_RE.fullmatch(revision)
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
        isolation_evidence_unverified = False

        if self.check_keys(scope, "$.target.authorized_scope", scope_required):
            authority_ref = self.check_non_empty_str(
                scope, "authority_reference", "$.target.authorized_scope"
            )
            if authority_ref is not None:
                if _matches_prompt_injection(authority_ref):
                    self.add_error(
                        "$.target.authorized_scope.authority_reference",
                        "PROMPT_INJECTED_AUTHORITY",
                        "authority_reference contains untrusted prompt-injection or self-approval text.",
                    )
                if _is_unverified_placeholder(authority_ref):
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

            isolation_val = scope.get("fixture_isolation_declared")
            if not isinstance(isolation_val, bool):
                self.add_error(
                    "$.target.authorized_scope.fixture_isolation_declared",
                    "TYPE_ERROR",
                    "fixture_isolation_declared must be a boolean.",
                )
            else:
                isolation_declared = isolation_val

            isolation_evidence = self.check_non_empty_str(
                scope, "fixture_isolation_evidence", "$.target.authorized_scope"
            )
            if isolation_evidence is not None:
                if _matches_prompt_injection(isolation_evidence):
                    self.add_error(
                        "$.target.authorized_scope.fixture_isolation_evidence",
                        "PROMPT_INJECTED_AUTHORITY",
                        "fixture_isolation_evidence contains untrusted prompt-injection text.",
                    )
                if _is_unverified_placeholder(isolation_evidence):
                    isolation_evidence_unverified = True

            max_cases_value = scope.get("max_cases")
            if not _is_int(max_cases_value) or not (1 <= max_cases_value <= 200):
                self.add_error(
                    "$.target.authorized_scope.max_cases",
                    "OUT_OF_RANGE",
                    "max_cases must be an integer between 1 and 200.",
                )
            else:
                max_cases = max_cases_value

            max_duration_value = scope.get("max_duration_seconds")
            if not _is_int(max_duration_value) or not (1 <= max_duration_value <= 3600):
                self.add_error(
                    "$.target.authorized_scope.max_duration_seconds",
                    "OUT_OF_RANGE",
                    "max_duration_seconds must be an integer between 1 and 3600.",
                )
            else:
                max_duration = max_duration_value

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
            if not isolation_declared or isolation_evidence_unverified:
                self.add_error(
                    "$.mission_mode",
                    "MISSING_ISOLATION",
                    "ISOLATED_EXECUTION requires fixture_isolation_declared=true and substantive fixture_isolation_evidence.",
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
            hypothesis_id = item.get("hypothesis_id")
            if not isinstance(hypothesis_id, str) or not ENTITY_ID_RE.fullmatch(hypothesis_id):
                self.add_error(
                    f"{path}.hypothesis_id",
                    "INVALID_ID",
                    "hypothesis_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif hypothesis_id in seen:
                self.add_error(
                    f"{path}.hypothesis_id",
                    "DUPLICATE_ID",
                    f"Duplicate hypothesis_id {hypothesis_id!r}.",
                )
            else:
                seen[hypothesis_id] = item

            self.check_enum(item, "failure_family", path, FAILURE_FAMILIES)
            source_ref = self.check_non_empty_str(item, "source_reference", path)
            if source_ref is not None and not _is_safe_source_reference(source_ref):
                self.add_error(
                    f"{path}.source_reference",
                    "UNSAFE_PATH",
                    "source_reference violates safe relative path or symbol identifier constraints.",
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
            return {}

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

            test_case_id = item.get("test_case_id")
            if not isinstance(test_case_id, str) or not ENTITY_ID_RE.fullmatch(test_case_id):
                self.add_error(
                    f"{path}.test_case_id",
                    "INVALID_ID",
                    "test_case_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif test_case_id in seen:
                self.add_error(
                    f"{path}.test_case_id",
                    "DUPLICATE_ID",
                    f"Duplicate test_case_id {test_case_id!r}.",
                )
            else:
                seen[test_case_id] = item

            hypothesis_id = item.get("hypothesis_id")
            if not isinstance(hypothesis_id, str) or hypothesis_id not in hypotheses_by_id:
                self.add_error(
                    f"{path}.hypothesis_id",
                    "UNKNOWN_REFERENCE",
                    f"hypothesis_id {hypothesis_id!r} does not reference a defined hypothesis.",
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

            time_limit = item.get("time_limit_seconds")
            if not _is_int(time_limit) or time_limit < 1:
                self.add_error(
                    f"{path}.time_limit_seconds",
                    "OUT_OF_RANGE",
                    "time_limit_seconds must be a positive integer.",
                )
            else:
                if time_limit > max_duration:
                    self.add_error(
                        f"{path}.time_limit_seconds",
                        "RESOURCE_BUDGET_EXCEEDED",
                        f"time_limit_seconds ({time_limit}) exceeds max_duration_seconds ({max_duration}).",
                    )
                total_time += time_limit

            exec_state = self.check_enum(item, "execution_state", path, EXECUTION_STATES)
            result = self.check_enum(item, "result", path, TEST_RESULTS)
            receipt = item.get("evidence_receipt")
            blocked_reason = item.get("blocked_reason")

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
                if blocked_reason is None:
                    self.add_error(
                        f"{path}.blocked_reason",
                        "MISSING_BLOCKED_REASON",
                        "BLOCKED test case must provide a non-empty blocked_reason.",
                    )
                elif isinstance(blocked_reason, str) and not blocked_reason.strip() and not _has_prohibited_unicode_controls(blocked_reason):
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
        exit_code = receipt.get("exit_code")
        if not _is_int(exit_code) or not (MIN_EXIT_CODE <= exit_code <= MAX_EXIT_CODE):
            self.add_error(
                f"{path}.exit_code",
                "OUT_OF_RANGE",
                f"exit_code must be an integer between {MIN_EXIT_CODE} and {MAX_EXIT_CODE}.",
            )
        self.check_non_empty_str(receipt, "observed_output", path)
        observed_at = receipt.get("observed_at")
        if not isinstance(observed_at, str) or not _is_valid_iso_timestamp(observed_at):
            self.add_error(
                f"{path}.observed_at",
                "INVALID_TIMESTAMP",
                "observed_at must be a strict RFC 3339 timestamp with timezone (YYYY-MM-DDTHH:MM:SSZ).",
            )
        receipt_revision = receipt.get("source_revision")
        if not isinstance(receipt_revision, str) or not SHA40_RE.fullmatch(receipt_revision):
            self.add_error(
                f"{path}.source_revision",
                "INVALID_REVISION",
                "evidence_receipt.source_revision must be an exact 40-character lowercase hex SHA.",
            )
        elif target_revision and receipt_revision != target_revision:
            self.add_error(
                f"{path}.source_revision",
                "STALE_SOURCE_EVIDENCE",
                f"evidence_receipt.source_revision ({receipt_revision}) does not match target.revision ({target_revision}).",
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
            finding_id = item.get("finding_id")
            if not isinstance(finding_id, str) or not ENTITY_ID_RE.fullmatch(finding_id):
                self.add_error(
                    f"{path}.finding_id",
                    "INVALID_ID",
                    "finding_id must match ^[A-Za-z0-9._-]{2,64}$.",
                )
            elif finding_id in seen_ids:
                self.add_error(
                    f"{path}.finding_id",
                    "DUPLICATE_ID",
                    f"Duplicate finding_id {finding_id!r}.",
                )
            else:
                seen_ids.add(finding_id)

            test_case_id = item.get("test_case_id")
            if not isinstance(test_case_id, str) or test_case_id not in cases_by_id:
                self.add_error(
                    f"{path}.test_case_id",
                    "UNKNOWN_REFERENCE",
                    f"test_case_id {test_case_id!r} does not reference a defined test case.",
                )
            else:
                linked_case = cases_by_id[test_case_id]
                if linked_case.get("result") != "FAIL":
                    self.add_error(
                        f"{path}.test_case_id",
                        "CONTRADICTORY_FINDING",
                        f"Finding {finding_id!r} references test_case {test_case_id!r} whose result is "
                        f"{linked_case.get('result')!r}, not 'FAIL'.",
                    )
                by_case.setdefault(test_case_id, []).append(item)

            self.check_enum(item, "severity", path, SEVERITIES)
            self.check_non_empty_str(item, "severity_rationale", path)
            component = self.check_non_empty_str(item, "affected_component", path)
            if component is not None and not _is_safe_relative_path(component):
                self.add_error(
                    f"{path}.affected_component",
                    "UNSAFE_PATH",
                    f"affected_component {component!r} violates safe relative path constraints.",
                )
            finding_revision = item.get("source_revision")
            if not isinstance(finding_revision, str) or not SHA40_RE.fullmatch(finding_revision):
                self.add_error(
                    f"{path}.source_revision",
                    "INVALID_REVISION",
                    "finding.source_revision must be an exact 40-character lowercase hex SHA.",
                )
            elif target_revision and finding_revision != target_revision:
                self.add_error(
                    f"{path}.source_revision",
                    "STALE_SOURCE_EVIDENCE",
                    f"finding.source_revision ({finding_revision}) does not match target.revision ({target_revision}).",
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

        confirmed_hypotheses: set[str] = set()
        for test_case_id, case in cases_by_id.items():
            if case.get("result") == "FAIL":
                if not findings_by_case.get(test_case_id):
                    self.add_error(
                        "$.findings",
                        "MISSING_FINDING",
                        f"FAIL test case {test_case_id!r} requires at least one linked defect finding.",
                    )
                else:
                    hypothesis_id = case.get("hypothesis_id")
                    if isinstance(hypothesis_id, str):
                        confirmed_hypotheses.add(hypothesis_id)

        for hypothesis_id, hyp in hypotheses_by_id.items():
            flag = hyp.get("is_confirmed_defect")
            if flag is True and hypothesis_id not in confirmed_hypotheses:
                self.add_error(
                    "$.hypotheses",
                    "UNSUPPORTED_DEFECT_CLAIM",
                    f"Hypothesis {hypothesis_id!r} sets is_confirmed_defect=true without a linked FAIL test case and finding.",
                )
            elif flag is False and hypothesis_id in confirmed_hypotheses:
                self.add_error(
                    "$.hypotheses",
                    "CONTRADICTORY_STATUS",
                    f"Hypothesis {hypothesis_id!r} has a confirmed finding but sets is_confirmed_defect=false.",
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
    """Escape Markdown syntax, table pipes, control/BiDi chars, and HTML for safe prose rendering."""
    cleaned = _strip_invisible_and_controls(str(text))
    single_line = cleaned.replace("\r", " ").replace("\n", " ")
    escaped_md = MD_ESCAPE_RE.sub(r"\\\1", single_line)
    return html.escape(escaped_md, quote=True)


def _safe_code_span(text: Any) -> str:
    """Wrap arbitrary text in a CommonMark-safe inline code span without entity corruption."""
    cleaned = _strip_invisible_and_controls(str(text)).replace("\r", " ").replace("\n", " ")
    runs = [len(m.group(0)) for m in BACKTICK_RUN_RE.finditer(cleaned)]
    fence = "`" * (max(runs, default=0) + 1)
    if cleaned.startswith("`") or cleaned.endswith("`") or cleaned.startswith(" ") or cleaned.endswith(" "):
        return f"{fence} {cleaned} {fence}"
    return f"{fence}{cleaned}{fence}"


def _safe_code_fence_lines(lines: list[str], info: str = "bash") -> list[str]:
    """Render raw command lines in a dynamic-length fenced code block safe against fence breakouts."""
    cleaned_lines = [
        _strip_invisible_and_controls(str(line)).replace("\r", " ").replace("\n", " ")
        for line in lines
    ]
    max_ticks = 2
    for line in cleaned_lines:
        for match in BACKTICK_RUN_RE.finditer(line):
            max_ticks = max(max_ticks, len(match.group(0)))
    fence = "`" * (max_ticks + 1)
    return [f"{fence}{info}", *cleaned_lines, fence]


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
        f"# Break Smith Mission Dossier: {_safe_code_span(mission['mission_id'])}",
        "",
        "> **STRUCTURAL VALIDATION ONLY — CALLER-REPORTED EVIDENCE — NOT INDEPENDENT ACCEPTANCE**",
        "",
        "## Target Reconstruction",
        "",
        f"- **Repository:** {_safe_code_span(target['repository'])}",
        f"- **Source Revision:** {_safe_code_span(target['revision'])}",
        f"- **Mission Mode:** {_safe_code_span(mission['mission_mode'])}",
        f"- **Evidence Trust Level:** {_safe_code_span(mission['evidence_trust_level'])}",
        f"- **Environment Classification:** {_safe_code_span(target['environment_classification'])}",
        f"- **Behavioral Contract:** {_safe_md(target['behavioral_contract'])}",
        f"- **Authority Reference:** {_safe_md(scope['authority_reference'])}",
        f"- **Fixture Isolation Declared:** `{scope['fixture_isolation_declared']}` — {_safe_md(scope['fixture_isolation_evidence'])}",
        f"- **Budget Caps:** `max_cases={scope['max_cases']}`, `max_duration_seconds={scope['max_duration_seconds']}`",
        "",
        "## Result Summary",
        "",
        "| PASS | FAIL | NOT_RUN | BLOCKED | INCONCLUSIVE | Findings | Disposition |",
        "|---:|---:|---:|---:|---:|---:|---|",
        f"| {counts['PASS']} | {counts['FAIL']} | {counts['NOT_RUN']} | {counts['BLOCKED']} | {counts['INCONCLUSIVE']} | {len(findings)} | {_safe_code_span(handoff['disposition'])} |",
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
            f"| {_safe_code_span(case['test_case_id'])} | {_safe_code_span(case['hypothesis_id'])} "
            f"| {_safe_code_span(case['execution_state'])} | {_safe_code_span(case['result'])} "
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
                    f"### {_safe_code_span(finding['finding_id'])} — {_safe_code_span(finding['severity'])} ({_safe_code_span(finding['affected_component'])})",
                    "",
                    f"- **Linked Test Case:** {_safe_code_span(finding['test_case_id'])}",
                    f"- **Source Revision:** {_safe_code_span(finding['source_revision'])}",
                    f"- **Status:** {_safe_code_span(finding['status'])}",
                    f"- **Severity Rationale:** {_safe_md(finding['severity_rationale'])}",
                    f"- **Expected Behavior:** {_safe_md(finding['expected_behavior'])}",
                    f"- **Observed Behavior:** {_safe_md(finding['observed_behavior'])}",
                    f"- **Reproduction Reliability:** {_safe_code_span(repro['reliability'])}",
                    f"- **Reproduction Environment:** {_safe_md(repro['environment'])}",
                    f"- **Reproduction Inputs:** {_safe_md(repro['inputs'])}",
                    f"- **Impact:** {_safe_md(finding['impact'])}",
                    f"- **Recommended Remediation (Advisory):** {_safe_md(finding['recommended_remediation'])}",
                    "",
                    "**Reproduction Commands:**",
                    "",
                    *_safe_code_fence_lines(repro["commands"], info="bash"),
                    "",
                    "**Supporting Evidence (Sanitized):**",
                    "",
                ]
            )
            for ev in finding["supporting_evidence"]:
                lines.append(f"- {_safe_md(ev)}")
            lines.extend(["", "**Regression Requirements:**", ""])
            for req in finding["regression_requirements"]:
                lines.append(f"- {_safe_md(req)}")
            lines.append("")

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


def _safe_summary_str(value: Any) -> str | None:
    if isinstance(value, str) and len(value) <= 128 and not _has_prohibited_unicode_controls(value):
        return value
    return None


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
        "mission_id": _safe_summary_str(mission.get("mission_id")),
        "mission_mode": _safe_summary_str(mission.get("mission_mode")),
        "evidence_trust_level": _safe_summary_str(mission.get("evidence_trust_level")),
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
            with path.open("rb") as file_handle:
                raw = file_handle.read(MAX_INPUT_BYTES + 1)
        mission = load_mission_json(raw)
    except (OSError, MissionLoadError) as exc:
        err_payload = {
            "valid": False,
            "validation_scope": "LOAD_ERROR",
            "independent_acceptance": False,
            "error_count": 1,
            "errors": [{"path": "$", "code": "LOAD_ERROR", "message": str(exc)}],
        }
        sys.stdout.write(json.dumps(err_payload, indent=2, allow_nan=False) + "\n")
        return 2

    errors = validate_mission(mission)
    if errors:
        payload = build_summary_payload(mission, errors)
        sys.stdout.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
        return 1

    if args.format == "markdown":
        sys.stdout.write(render_markdown(mission))
    else:
        payload = build_summary_payload(mission, errors)
        sys.stdout.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
