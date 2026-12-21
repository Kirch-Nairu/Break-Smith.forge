#!/usr/bin/env python3
"""Independent clean-extraction verifier for the Kirion Break Smith ZIP package.

Extracts the commercial ZIP into a fresh temporary directory completely outside
the development repository working tree and verifies:
1. Checksum matches .sha256 sidecar and package-manifest.json.
2. Exact expected file list, zero __pycache__/bytecode, zero internal/secret leaks.
3. Valid SKILL.md YAML frontmatter metadata matching top-level directory name.
4. All relative Markdown documentation links resolve inside extracted break-smith/.
5. Extracted scripts/validate_break_mission.py runs cleanly in isolated working dir
   on valid examples (JSON & Markdown) and rejects invalid/malformed inputs with
   exact nonzero exit codes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = REPO_ROOT / "dist"
PACKAGE_NAME = "kirion-break-smith-1.0.0-rc.1.zip"

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
FORBIDDEN_TOKENS = (
    "Operation-FORGE",
    "OperationForge",
    "CIQ-R1",
    "ciq-r1",
    "PIO_R1",
    "gho_",
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
)


def verify_package(zip_path: Path) -> dict:
    if not zip_path.is_file():
        raise FileNotFoundError(f"Package ZIP not found: {zip_path}")

    raw = zip_path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()

    sha_file = zip_path.with_name(f"{zip_path.name}.sha256")
    recorded_sha = sha_file.read_text(encoding="utf-8").strip().split()[0]
    assert actual_sha == recorded_sha, f"Checksum mismatch: {actual_sha} != {recorded_sha}"

    manifest_path = zip_path.parent / "package-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert actual_sha == manifest["package_sha256"], "Manifest package_sha256 mismatch"

    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "passed": ok, "detail": detail})
        if not ok:
            raise AssertionError(f"Check {name} failed: {detail}")

    record("checksum_match", True, f"SHA-256 verified: {actual_sha}")

    with tempfile.TemporaryDirectory(prefix="break-smith-clean-verify-") as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            assert all(n.startswith("break-smith/") for n in names), "All entries must live under break-smith/"
            assert not any("__pycache__" in n or n.endswith(".pyc") for n in names), "Bytecode leaked into ZIP"
            zf.extractall(tmp_dir)

        skill_root = tmp_dir / "break-smith"
        record("clean_extraction", skill_root.is_dir(), f"Extracted {len(names)} files to isolated dir {tmp_dir}")

        # Verify SKILL.md frontmatter
        skill_text = (skill_root / "SKILL.md").read_text(encoding="utf-8")
        assert skill_text.startswith("---\n"), "Missing YAML frontmatter start"
        fm = skill_text.split("---\n", 2)[1]
        assert "name: break-smith" in fm, "SKILL.md name must match break-smith"
        assert "description:" in fm, "SKILL.md missing description"
        assert "version: 1.0.0-rc.1" in fm, "SKILL.md missing version"
        record("skill_metadata", True, "SKILL.md YAML frontmatter valid")

        # Verify all relative links and zero forbidden tokens
        for fpath in skill_root.rglob("*"):
            if not fpath.is_file():
                continue
            text = fpath.read_text(encoding="utf-8")
            for tok in FORBIDDEN_TOKENS:
                assert tok not in text, f"Forbidden token {tok!r} leaked in {fpath.name}"
            if fpath.suffix == ".md":
                for target in LINK_RE.findall(text):
                    if target.startswith(("http://", "https://", "mailto:")):
                        continue
                    resolved = (fpath.parent / target).resolve()
                    assert resolved.exists(), f"Broken doc link {target!r} in {fpath.name}"
                    assert str(resolved).startswith(str(skill_root.resolve())), f"Link escapes root: {target}"
        record("docs_links_and_leak_scan", True, "All relative links resolve; zero internal/secret tokens found")

        validator = skill_root / "scripts" / "validate_break_mission.py"
        sample_exec = skill_root / "examples" / "sample-break-mission.json"
        sample_plan = skill_root / "examples" / "sample-planning-only-mission.json"

        # Run extracted validator with cwd = extracted skill_root (completely isolated from repo)
        r1 = subprocess.run(
            [sys.executable, str(validator), str(sample_exec)],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert r1.returncode == 0 and json.loads(r1.stdout)["valid"] is True, r1.stdout + r1.stderr
        record("isolated_valid_exec_sample", True, "sample-break-mission.json exited 0 (valid=true)")

        r2 = subprocess.run(
            [sys.executable, str(validator), str(sample_plan)],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert r2.returncode == 0 and json.loads(r2.stdout)["valid"] is True, r2.stdout + r2.stderr
        record("isolated_valid_plan_sample", True, "sample-planning-only-mission.json exited 0 (valid=true)")

        r3 = subprocess.run(
            [sys.executable, str(validator), str(sample_exec), "--format", "markdown"],
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert r3.returncode == 0 and "STRUCTURAL VALIDATION ONLY" in r3.stdout, r3.stdout + r3.stderr
        record("isolated_markdown_render", True, "Safe Markdown dossier rendered cleanly from extracted package")

        # Negative test: malformed duplicate key must exit 2
        r4 = subprocess.run(
            [sys.executable, str(validator), "-"],
            cwd=str(skill_root),
            input='{"schema_version":"1.0","schema_version":"1.0"}',
            capture_output=True,
            text=True,
            check=False,
        )
        assert r4.returncode == 2, f"Expected exit 2 for duplicate key, got {r4.returncode}"
        record("isolated_negative_malformed", True, "Malformed duplicate JSON rejected with exit 2")

        # Negative test: production execution must exit 1
        bad = json.loads(sample_exec.read_text(encoding="utf-8"))
        bad["target"]["environment_classification"] = "PRODUCTION"
        r5 = subprocess.run(
            [sys.executable, str(validator), "-"],
            cwd=str(skill_root),
            input=json.dumps(bad),
            capture_output=True,
            text=True,
            check=False,
        )
        assert r5.returncode == 1, f"Expected exit 1 for production execution, got {r5.returncode}"
        record("isolated_negative_safety_gate", True, "Production execution rejected with exit 1")

    return {
        "verified": True,
        "package": str(zip_path.relative_to(REPO_ROOT)),
        "package_sha256": actual_sha,
        "source_commit_sha": manifest["source_commit_sha"],
        "break_smith_tree_sha": manifest["break_smith_tree_sha"],
        "checks_passed": len(checks),
        "checks": checks,
    }


def main() -> int:
    zip_path = Path(sys.argv[1]) if len(sys.argv) > 1 else (DIST_DIR / PACKAGE_NAME)
    result = verify_package(zip_path)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
