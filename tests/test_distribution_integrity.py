"""Contract synchronization and cleanliness tests for the standalone break-smith distribution."""

from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = REPO_ROOT / "break-smith"
sys.path.insert(0, str(DIST_DIR / "scripts"))
import validate_break_mission as vbm  # noqa: E402

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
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


class DistributionIntegrityTests(unittest.TestCase):
    def test_required_distribution_files_exist(self) -> None:
        required = [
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
        for rel in required:
            self.assertTrue((DIST_DIR / rel).is_file(), f"Missing distribution file: {rel}")

    def test_skill_frontmatter_metadata_valid(self) -> None:
        text = (DIST_DIR / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter.")
        parts = text.split("\n---\n", 1)
        self.assertEqual(len(parts), 2, "SKILL.md must close YAML frontmatter cleanly.")
        fm_lines = {line.strip() for line in parts[0].splitlines()[1:]}
        self.assertIn("name: break-smith", fm_lines)
        self.assertTrue(any(line.startswith("description:") for line in fm_lines))
        self.assertIn("version: 1.0.0-rc.1", fm_lines)

    def test_all_relative_markdown_links_resolve_inside_distribution(self) -> None:
        dist_resolved = DIST_DIR.resolve()
        for md_file in DIST_DIR.rglob("*.md"):
            content = md_file.read_text(encoding="utf-8")
            for target in LINK_RE.findall(content):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = (md_file.parent / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken link {target!r} in {md_file.relative_to(REPO_ROOT)}",
                )
                self.assertTrue(
                    resolved.is_relative_to(dist_resolved),
                    f"Link {target!r} escapes break-smith/ distribution directory",
                )

    def test_docs_and_validator_enums_synchronized(self) -> None:
        skill_text = (DIST_DIR / "SKILL.md").read_text(encoding="utf-8")
        tax_text = (DIST_DIR / "references" / "failure-taxonomy.md").read_text(encoding="utf-8")
        contract_text = (DIST_DIR / "references" / "execution-contract.md").read_text(
            encoding="utf-8"
        )

        for family in vbm.FAILURE_FAMILIES:
            self.assertIn(family, skill_text, f"Failure family {family} missing from SKILL.md")
            self.assertIn(family, tax_text, f"Failure family {family} missing from failure-taxonomy.md")

        for result_code in vbm.TEST_RESULTS:
            self.assertIn(result_code, skill_text, f"Result {result_code} missing from SKILL.md")
            self.assertIn(
                result_code, contract_text, f"Result {result_code} missing from execution-contract.md"
            )

    def test_no_internal_governance_secret_or_host_leaks_in_distribution(self) -> None:
        for file_path in DIST_DIR.rglob("*"):
            if not file_path.is_file() or "__pycache__" in file_path.parts:
                continue
            text = file_path.read_text(encoding="utf-8")
            for pattern in FORBIDDEN_PATTERNS:
                self.assertIsNone(
                    pattern.search(text),
                    f"Forbidden token {pattern.pattern!r} found in {file_path.relative_to(REPO_ROOT)}",
                )


if __name__ == "__main__":
    unittest.main()
