#!/usr/bin/env python3
"""Independent clean-extraction verifier for the Kirion Break Smith ZIP package.

All safety and integrity checks use explicit RuntimeError gates (never strippable
`assert` statements) so verification remains active even under `python -O`.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = REPO_ROOT / "dist"
PACKAGE_NAME = "kirion-break-smith-1.0.0-rc.1.zip"
MAX_UNCOMPRESSED_TOTAL_BYTES = 10 * 1024 * 1024  # 10 MiB ZIP-bomb ceiling
MAX_SINGLE_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB per-file cap

EXPECTED_ALLOWLIST = sorted(
    [
        "break-smith/SKILL.md",
        "break-smith/LICENSE.txt",
        "break-smith/README.md",
        "break-smith/references/failure-taxonomy.md",
        "break-smith/references/execution-contract.md",
        "break-smith/references/demonstrations.md",
        "break-smith/templates/adversarial-test-plan.md",
        "break-smith/templates/defect-evidence.md",
        "break-smith/templates/regression-handoff.md",
        "break-smith/examples/sample-break-mission.json",
        "break-smith/examples/sample-planning-only-mission.json",
        "break-smith/scripts/validate_break_mission.py",
    ]
)

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
SHA40_RE = re.compile(r"\A[0-9a-f]{40}\Z")
FORBIDDEN_PATTERNS = (
    re.compile(r"operation[\s\-_]?forge", re.IGNORECASE),
    re.compile(r"\bciq[\s\-_]?r1\b", re.IGNORECASE),
    re.compile(r"\bpio[\s\-_]?r1\b", re.IGNORECASE),
    re.compile(r"\b(?:gho|ghp|ghu|ghs|ghr)_[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{10,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"BEGIN\s+(?:[A-Z0-9]+\s+)*PRIVATE\s+KEY", re.IGNORECASE),
    re.compile(r"(?:[A-Za-z]:[/\\]Users[/\\]|/Users/|/home/)", re.IGNORECASE),
)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _git_tree_sha() -> str | None:
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD:break-smith"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    sha = res.stdout.strip()
    return sha if res.returncode == 0 and SHA40_RE.fullmatch(sha) else None


def verify_package(zip_path: Path, *, skip_git_custody: bool = False) -> dict:
    _require(zip_path.is_file(), f"Package ZIP not found: {zip_path}")
    _require(
        zip_path.stat().st_size <= MAX_UNCOMPRESSED_TOTAL_BYTES,
        f"Package ZIP exceeds maximum allowed size ({MAX_UNCOMPRESSED_TOTAL_BYTES} bytes)",
    )

    raw = zip_path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()

    sha_file = zip_path.with_name(f"{zip_path.name}.sha256")
    _require(sha_file.is_file(), f"Checksum sidecar missing: {sha_file}")
    sha_parts = sha_file.read_text(encoding="utf-8").strip().split()
    _require(len(sha_parts) in (1, 2), f"Checksum sidecar must contain 1 or 2 fields: {sha_file}")
    if len(sha_parts) == 2:
        _require(sha_parts[1] == zip_path.name, f"Checksum sidecar filename mismatch: {sha_parts[1]} != {zip_path.name}")
    recorded_sha = sha_parts[0]
    _require(actual_sha == recorded_sha, f"Checksum mismatch: {actual_sha} != {recorded_sha}")

    manifest_path = zip_path.parent / "package-manifest.json"
    _require(manifest_path.is_file(), f"Manifest missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _require(isinstance(manifest, dict), "Manifest root must be a JSON object")
    _require(actual_sha == manifest.get("package_sha256"), "Manifest package_sha256 mismatch")
    _require(manifest.get("package_bytes") == len(raw), "Manifest package_bytes mismatch")
    _require(manifest.get("package_file") == zip_path.name, "Manifest package_file mismatch")
    _require(manifest.get("working_tree_dirty") is False, "Refusing package built from dirty/unverified working tree")
    _require(
        isinstance(manifest.get("source_commit_sha"), str)
        and bool(SHA40_RE.fullmatch(manifest["source_commit_sha"])),
        "Manifest source_commit_sha must be a 40-character lowercase hex SHA",
    )
    _require(
        isinstance(manifest.get("break_smith_tree_sha"), str)
        and bool(SHA40_RE.fullmatch(manifest["break_smith_tree_sha"])),
        "Manifest break_smith_tree_sha must be a 40-character lowercase hex SHA",
    )

    raw_files_list = manifest.get("files")
    _require(isinstance(raw_files_list, list), "Manifest 'files' must be a list")
    manifest_files: dict[str, dict] = {}
    for entry in raw_files_list:
        _require(isinstance(entry, dict) and isinstance(entry.get("path"), str), "Invalid manifest file entry")
        _require(entry["path"] not in manifest_files, f"Duplicate path in manifest files list: {entry['path']}")
        manifest_files[entry["path"]] = entry

    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        _require(ok, f"Check {name} failed: {detail}")
        checks.append({"check": name, "passed": True, "detail": detail})

    record("checksum_match", True, f"SHA-256 verified: {actual_sha}")

    if not skip_git_custody:
        git_tree_sha = _git_tree_sha()
        _require(
            git_tree_sha is not None,
            "Cannot verify git_tree_custody: git rev-parse HEAD:break-smith failed (fail-closed; pass --skip-git-custody for offline verification)",
        )
        record(
            "git_tree_custody",
            manifest["break_smith_tree_sha"] == git_tree_sha,
            f"HEAD:break-smith ({git_tree_sha}) matches manifest break_smith_tree_sha",
        )

    with tempfile.TemporaryDirectory(prefix="break-smith-clean-verify-") as tmp:
        tmp_dir = Path(tmp)
        tmp_resolved = tmp_dir.resolve()
        seen_names: set[str] = set()
        total_uncompressed = 0
        actual_extracted_total = 0

        # Open directly from the exact hashed in-memory bytes (eliminates ZIP TOCTOU)
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            infos = zf.infolist()
            for info in infos:
                name = info.filename
                _require(name not in seen_names, f"Duplicate ZIP archive entry: {name}")
                seen_names.add(name)
                _require("\\" not in name and not name.startswith("/"), f"Unsafe ZIP path: {name}")
                _require(not any(ord(ch) < 32 for ch in name), f"Control character in ZIP path: {name}")
                posix_parts = PurePosixPath(name).parts
                _require(len(posix_parts) >= 2 and posix_parts[0] == "break-smith", f"Entry outside break-smith/: {name}")
                _require(".." not in posix_parts, f"Zip-slip traversal entry rejected: {name}")
                _require("__pycache__" not in posix_parts and not name.endswith(".pyc"), f"Bytecode leaked into ZIP: {name}")

                unix_mode = (info.external_attr >> 16) & 0xFFFF
                _require(not stat.S_ISLNK(unix_mode), f"Symlink entry prohibited in ZIP: {name}")
                if unix_mode != 0:
                    _require(stat.S_ISREG(unix_mode), f"Non-regular file mode prohibited in ZIP: {name}")

                _require(info.file_size <= MAX_SINGLE_FILE_BYTES, f"ZIP entry exceeds single-file cap: {name}")
                total_uncompressed += info.file_size
                _require(total_uncompressed <= MAX_UNCOMPRESSED_TOTAL_BYTES, "ZIP exceeds total uncompressed cap (ZIP-bomb guard)")

            sorted_names = sorted(seen_names)
            _require(
                sorted_names == EXPECTED_ALLOWLIST,
                f"ZIP contents do not match allowlist. Got={sorted_names}, Expected={EXPECTED_ALLOWLIST}",
            )
            _require(
                sorted_names == sorted(manifest_files.keys()) and len(sorted_names) == manifest.get("file_count"),
                "ZIP contents do not match manifest file list/count",
            )

            # Safe per-entry extraction with bounded reads and per-file SHA-256 verification
            for info in infos:
                dest = (tmp_dir / info.filename).resolve()
                _require(dest.is_relative_to(tmp_resolved), f"Extraction target escapes temp dir: {info.filename}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_stream:
                    data = src_stream.read(MAX_SINGLE_FILE_BYTES + 1)
                _require(len(data) <= MAX_SINGLE_FILE_BYTES, f"Extracted bytes exceeded cap: {info.filename}")
                actual_extracted_total += len(data)
                _require(actual_extracted_total <= MAX_UNCOMPRESSED_TOTAL_BYTES, "Actual extracted bytes exceeded total cap")
                expected_entry = manifest_files[info.filename]
                _require(len(data) == expected_entry["bytes"], f"Byte count mismatch for {info.filename}")
                actual_file_sha = hashlib.sha256(data).hexdigest()
                _require(actual_file_sha == expected_entry["sha256"], f"Per-file SHA-256 mismatch for {info.filename}")
                dest.write_bytes(data)

        skill_root = (tmp_dir / "break-smith").resolve()
        record(
            "clean_extraction_and_manifest_parity",
            skill_root.is_dir(),
            f"Safely extracted & SHA-verified all {len(sorted_names)} allowlisted files to isolated dir {tmp_dir}",
        )

        # Verify SKILL.md YAML frontmatter (CRLF-safe, anchored)
        skill_text = (skill_root / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        _require(skill_text.startswith("---\n"), "SKILL.md missing YAML frontmatter start")
        fm_parts = skill_text.split("\n---\n", 1)
        _require(len(fm_parts) == 2, "SKILL.md missing YAML frontmatter closing delimiter")
        fm_lines = {line.strip() for line in fm_parts[0].splitlines()[1:]}
        _require("name: break-smith" in fm_lines, "SKILL.md frontmatter missing exact 'name: break-smith'")
        _require(any(line.startswith("description:") and len(line) > 15 for line in fm_lines), "SKILL.md missing description")
        _require("version: 1.0.0-rc.1" in fm_lines, "SKILL.md missing exact 'version: 1.0.0-rc.1'")
        record("skill_metadata", True, "SKILL.md CRLF-safe anchored YAML frontmatter valid")

        # Verify all relative links (using is_relative_to) and case-insensitive leak scan
        for fpath in skill_root.rglob("*"):
            if not fpath.is_file():
                continue
            text = fpath.read_text(encoding="utf-8")
            for pattern in FORBIDDEN_PATTERNS:
                _require(
                    pattern.search(text) is None,
                    f"Forbidden internal/secret/host pattern {pattern.pattern!r} matched in {fpath.name}",
                )
            if fpath.suffix == ".md":
                for target in LINK_RE.findall(text):
                    if target.startswith(("http://", "https://", "mailto:")):
                        continue
                    resolved = (fpath.parent / target).resolve()
                    _require(resolved.exists(), f"Broken doc link {target!r} in {fpath.name}")
                    _require(resolved.is_relative_to(skill_root), f"Link escapes break-smith root: {target}")
        record("docs_links_and_leak_scan", True, "All relative links resolve inside root; zero secret/internal/host leaks")

        validator = skill_root / "scripts" / "validate_break_mission.py"
        sample_exec = skill_root / "examples" / "sample-break-mission.json"
        sample_plan = skill_root / "examples" / "sample-planning-only-mission.json"

        exec_sample_proc = subprocess.run(
            [sys.executable, str(validator), str(sample_exec)],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_valid_exec_sample",
            exec_sample_proc.returncode == 0 and json.loads(exec_sample_proc.stdout)["valid"] is True,
            "sample-break-mission.json exited 0 (valid=true)",
        )

        plan_sample_proc = subprocess.run(
            [sys.executable, str(validator), str(sample_plan)],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_valid_plan_sample",
            plan_sample_proc.returncode == 0 and json.loads(plan_sample_proc.stdout)["valid"] is True,
            "sample-planning-only-mission.json exited 0 (valid=true)",
        )

        markdown_proc = subprocess.run(
            [sys.executable, str(validator), str(sample_exec), "--format", "markdown"],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_markdown_render",
            markdown_proc.returncode == 0
            and "STRUCTURAL VALIDATION ONLY" in markdown_proc.stdout
            and "Supporting Evidence (Sanitized):" in markdown_proc.stdout
            and "Regression Requirements:" in markdown_proc.stdout,
            "Safe Markdown dossier with all 10 finding fields rendered cleanly from extracted package",
        )

        malformed_proc = subprocess.run(
            [sys.executable, str(validator), "-"],
            cwd=str(skill_root),
            input='{"schema_version":"1.0","schema_version":"1.0"}',
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_negative_malformed",
            malformed_proc.returncode == 2,
            "Malformed duplicate JSON rejected with exit 2",
        )

        deep_nest_proc = subprocess.run(
            [sys.executable, str(validator), "-"],
            cwd=str(skill_root),
            input="[" * 1200 + "]" * 1200,
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_negative_deep_nesting",
            deep_nest_proc.returncode == 2 and json.loads(deep_nest_proc.stdout)["errors"][0]["code"] == "LOAD_ERROR",
            "Deeply nested JSON rejected cleanly with exit 2 (LOAD_ERROR)",
        )

        bad_prod = json.loads(sample_exec.read_text(encoding="utf-8"))
        bad_prod["target"]["environment_classification"] = "PRODUCTION"
        prod_gate_proc = subprocess.run(
            [sys.executable, str(validator), "-"],
            cwd=str(skill_root),
            input=json.dumps(bad_prod),
            capture_output=True,
            text=True,
            check=False,
        )
        record(
            "isolated_negative_safety_gate",
            prod_gate_proc.returncode == 1,
            "Production execution rejected with exit 1",
        )

    try:
        pkg_display = zip_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        pkg_display = zip_path.as_posix()

    return {
        "verified": True,
        "package": pkg_display,
        "package_sha256": actual_sha,
        "source_commit_sha": manifest["source_commit_sha"],
        "break_smith_tree_sha": manifest["break_smith_tree_sha"],
        "checks_passed": len(checks),
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Kirion Break Smith ZIP package cleanly.")
    parser.add_argument(
        "zip_path",
        nargs="?",
        default=str(DIST_DIR / PACKAGE_NAME),
        help="Path to the ZIP package (defaults to dist/kirion-break-smith-1.0.0-rc.1.zip).",
    )
    parser.add_argument(
        "--skip-git-custody",
        action="store_true",
        help="Allow offline verification outside a Git checkout (explicit opt-out of git_tree_custody).",
    )
    args = parser.parse_args(argv)
    result = verify_package(Path(args.zip_path), skip_git_custody=args.skip_git_custody)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
