#!/usr/bin/env python3
"""Deterministic Agensi-compatible ZIP packager for Kirion Break Smith.

Packages ONLY the standalone customer distribution directory (break-smith/) with
normalized ZIP metadata, excluding caches and internal development artifacts.
Emits:
- dist/kirion-break-smith-1.0.0-rc.1.zip
- dist/kirion-break-smith-1.0.0-rc.1.zip.sha256
- dist/package-manifest.json
"""

from __future__ import annotations

import hashlib
import json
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


def _git_output(args: list[str]) -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else "UNVERIFIED"


def build_package() -> dict:
    if not SOURCE_DIR.is_dir():
        raise FileNotFoundError(f"Distribution directory missing: {SOURCE_DIR}")

    # Ensure no stray unexpected files exist inside break-smith/ (ignoring __pycache__)
    discovered = sorted(
        p.relative_to(SOURCE_DIR).as_posix()
        for p in SOURCE_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")
    )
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
            raw = src.read_bytes()
            arcname = f"break-smith/{rel}"
            zinfo = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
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

    manifest = {
        "product": "Kirion Break Smith",
        "version": "1.0.0-rc.1",
        "package_file": PACKAGE_NAME,
        "package_bytes": len(pkg_bytes),
        "package_sha256": pkg_sha256,
        "source_commit_sha": _git_output(["rev-parse", "HEAD"]),
        "source_branch": _git_output(["rev-parse", "--abbrev-ref", "HEAD"]),
        "break_smith_tree_sha": _git_output(["rev-parse", "HEAD:break-smith"]),
        "file_count": len(file_entries),
        "files": file_entries,
    }
    manifest_path = DIST_DIR / "package-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    manifest = build_package()
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
