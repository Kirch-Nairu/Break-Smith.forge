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
FORBIDDEN_LEAK_TOKENS = (
    "Operation-FORGE",
    "OperationForge",
    "CIQ-R1",
    "ciq-r1",
    "PIO_R1",
    "gho_",
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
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
        text = (DIST_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter.")
        parts = text.split("---\n", 2)
        self.assertEqual(len(parts), 3, "SKILL.md must close YAML frontmatter cleanly.")
        fm = parts[1]
        self.assertIn("name: break-smith", fm)
        self.assertIn("description:", fm)
        self.assertIn("version: 1.0.0-rc.1", fm)

    def test_all_relative_markdown_links_resolve_inside_distribution(self) -> None:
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
                    str(resolved).startswith(str(DIST_DIR.resolve())),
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

    def test_no_internal_governance_or_secret_leaks_in_distribution(self) -> None:
        for file_path in DIST_DIR.rglob("*"):
            if not file_path.is_file() or "__pycache__" in file_path.parts:
                continue
            text = file_path.read_text(encoding="utf-8")
            for token in FORBIDDEN_LEAK_TOKENS:
                self.assertNotIn(
                    token,
                    text,
                    f"Forbidden internal/secret token {token!r} found in {file_path.relative_to(REPO_ROOT)}",
                )


if __name__ == "__main__":
    unittest.main()
