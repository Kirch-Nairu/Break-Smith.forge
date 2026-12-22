#!/usr/bin/env python3
"""Deterministic Agensi-compatible ZIP packager for Kirion Break Smith.

Packages ONLY the standalone customer distribution directory (break-smith/) with
normalized ZIP metadata, excluding caches and internal development artifacts.
Fails closed on symlinks, path escapes, allowlist mismatches, or dirty git state
under break-smith/ (unless --allow-dirty is explicitly passed).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "break-smith"
DIST_DIR = REPO_ROOT / "dist"
PACKAGE_NAME = "kirion-break-smith-1.0.0-rc.1.zip"
FIXED_ZIP_TIME = (2026, 12, 22, 0, 0, 0)

ALLOWED_REL_PATHS = [
    "SKILL.md",
    "LICENSE.txt",
    "README.md",
    "references/failure-taxonomy.md",
    "references/execution-contract.md",
    "references/demonstrations.md",
    "templates/adversarial-test-plan.md",
    "templates/defect-evidence.md",
    "templates/regression-handoff.md",
    "examples/sample-break-mission.json",
    "examples/sample-planning-only-mission.json",
    "scripts/validate_break_mission.py",
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None:
        return bool(isjunction(path))
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) != 0
    except OSError:
        return False


def _git_output(args: list[str]) -> tuple[bool, str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False, "UNVERIFIED"
    return (res.returncode == 0), (res.stdout.strip() if res.returncode == 0 else "UNVERIFIED")


def build_package(*, allow_dirty: bool = False) -> dict:
    if _is_link_or_junction(SOURCE_DIR) or not SOURCE_DIR.is_dir():
        raise RuntimeError(f"Distribution directory missing or is a prohibited symlink/junction: {SOURCE_DIR}")

    status_ok, dirty_status = _git_output(["status", "--porcelain", "--", "break-smith"])
    if not status_ok:
        if not allow_dirty:
            raise RuntimeError(
                "Refusing to package when git status under break-smith/ cannot be verified (fail-closed)."
            )
        working_tree_dirty: bool | str = "UNVERIFIED"
    else:
        working_tree_dirty = bool(dirty_status)
        if working_tree_dirty and not allow_dirty:
            raise RuntimeError(
                "Refusing to package dirty working tree under break-smith/. "
                f"Commit changes first or pass --allow-dirty.\n{dirty_status}"
            )

    source_root_resolved = SOURCE_DIR.resolve()
    discovered: list[str] = []
    for entry in SOURCE_DIR.rglob("*"):
        if "__pycache__" in entry.parts or entry.name.endswith(".pyc"):
            continue
        if _is_link_or_junction(entry):
            raise RuntimeError(f"Symlink or junction prohibited inside break-smith/: {entry}")
        if entry.is_file():
            resolved = entry.resolve()
            if not resolved.is_relative_to(source_root_resolved):
                raise RuntimeError(f"Path escapes break-smith/ root: {entry}")
            discovered.append(entry.relative_to(SOURCE_DIR).as_posix())

    discovered.sort()
    expected = sorted(ALLOWED_REL_PATHS)
    if discovered != expected:
        extra = sorted(set(discovered) - set(expected))
        missing = sorted(set(expected) - set(discovered))
        raise RuntimeError(
            f"Distribution allowlist mismatch. Missing={missing}, Unexpected={extra}"
        )

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = DIST_DIR / PACKAGE_NAME
    file_entries = []

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in expected:
            src = SOURCE_DIR / rel
            # Normalize CRLF -> LF deterministically so Windows and Linux emit identical archive bytes
            raw = src.read_bytes().replace(b"\r\n", b"\n")
            arcname = f"break-smith/{rel}"
            zinfo = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
            zinfo.create_system = 3  # Canonical POSIX/Unix header byte for Windows/Linux bit-for-bit parity
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = 0o100644 << 16
            zf.writestr(zinfo, raw)
            file_entries.append(
                {
                    "path": arcname,
                    "bytes": len(raw),
                    "sha256": _sha256_bytes(raw),
                }
            )

    pkg_bytes = zip_path.read_bytes()
    pkg_sha256 = _sha256_bytes(pkg_bytes)
    sha_file = DIST_DIR / f"{PACKAGE_NAME}.sha256"
    sha_file.write_text(f"{pkg_sha256}  {PACKAGE_NAME}\n", encoding="utf-8")

    ok_head, head_sha = _git_output(["rev-parse", "HEAD"])
    ok_branch, branch_name = _git_output(["rev-parse", "--abbrev-ref", "HEAD"])
    ok_tree, tree_sha = _git_output(["rev-parse", "HEAD:break-smith"])
    if not allow_dirty and not (ok_head and ok_branch and ok_tree):
        raise RuntimeError(
            "Refusing to package when git HEAD/branch/tree metadata cannot be verified (fail-closed)."
        )

    manifest = {
        "product": "Kirion Break Smith",
        "version": "1.0.0-rc.1",
        "package_file": PACKAGE_NAME,
        "package_bytes": len(pkg_bytes),
        "package_sha256": pkg_sha256,
        "source_commit_sha": head_sha,
        "source_branch": branch_name,
        "break_smith_tree_sha": tree_sha,
        "working_tree_dirty": working_tree_dirty,
        "file_count": len(file_entries),
        "files": file_entries,
    }
    manifest_path = DIST_DIR / "package-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build deterministic Kirion Break Smith ZIP package.")
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow packaging uncommitted working tree edits (recorded as working_tree_dirty=true).",
    )
    args = parser.parse_args(argv)
    manifest = build_package(allow_dirty=args.allow_dirty)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
