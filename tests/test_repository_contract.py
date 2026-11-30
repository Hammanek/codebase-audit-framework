import hashlib
import json
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".opencode" / "skills" / "codebase-audit" / "SKILL.md"
EXPECTED_AUDIT_AREAS = [f"{number:02d}" for number in range(1, 12)]


class RepositoryContractTests(unittest.TestCase):
    def test_native_skill_layout_and_references_exist(self):
        # Catches accidental checkout-only layouts invisible to OpenCode V2.
        self.assertTrue(SKILL.is_file(), SKILL)
        self.assertFalse((ROOT / "skills" / "codebase-audit").exists())

        skill_text = SKILL.read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        frontmatter = skill_text.split("---", 2)[1]
        self.assertRegex(frontmatter, r"(?m)^name\s*:\s*codebase-audit\s*$")

        reference_dir = SKILL.parent / "references"
        for area in EXPECTED_AUDIT_AREAS:
            matches = list(reference_dir.glob(f"{area}_*.md"))
            self.assertEqual(len(matches), 1, (area, matches))
        self.assertTrue((reference_dir / "README.md").is_file())
        self.assertTrue((SKILL.parent / "scripts" / "audit_scan.py").is_file())

    def test_manifest_identifies_exact_hashable_payload(self):
        # Catches overwriting an unmanaged skill by an installer without known ownership.
        manifest_path = ROOT / "framework.json"
        self.assertTrue(manifest_path.is_file(), manifest_path)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["revision"], "2.0.0")
        self.assertEqual(manifest["source_skill"], ".opencode/skills/codebase-audit")
        self.assertTrue(manifest["files"])
        for relative_path, digest in manifest["files"].items():
            self.assertNotIn("\\", relative_path)
            self.assertRelativePathSafe(relative_path)
            self.assertRegex(digest, re.compile(r"^[0-9a-f]{64}$"))

        metadata = manifest["repository_metadata"]
        expected = {"AGENTS.md", "README.md", "opencode.json"} | {
            f"rules/{name}" for name in (
                "00_global_rules.md", "01_core_protocol.md", "02_universal_rules.md"
            )
        }
        self.assertEqual(set(metadata), expected)
        for digest in metadata.values():
            self.assertRegex(digest, re.compile(r"^[0-9a-f]{64}$"))

    def test_hashed_sources_have_lf_checkout_policy(self):
        # Catches platform-dependent checkout bytes invalidating source ownership hashes.
        manifest = json.loads((ROOT / "framework.json").read_text(encoding="utf-8"))
        sources = [*manifest["files"], *manifest["repository_metadata"]]
        result = subprocess.run(
            ["git", "check-attr", "eol", "--", *sources],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), len(sources))
        for line in result.stdout.splitlines():
            with self.subTest(attribute=line):
                self.assertTrue(line.endswith(": eol: lf"), line)

    def test_manifest_hashes_canonical_lf_sources(self):
        # Catches mixing CRLF and LF hashes in the release manifest.
        manifest = json.loads((ROOT / "framework.json").read_text(encoding="utf-8"))
        entries = {**manifest["files"], **manifest["repository_metadata"]}
        for relative_path, expected_digest in entries.items():
            with self.subTest(source=relative_path):
                source_bytes = (ROOT / relative_path).read_bytes().replace(b"\r\n", b"\n")
                actual_digest = hashlib.sha256(source_bytes).hexdigest()
                self.assertEqual(actual_digest, expected_digest)

    def test_project_configuration_and_revision_are_valid(self):
        config_path = ROOT / "opencode.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertEqual(config["$schema"], "https://opencode.ai/config.json")
        self.assertEqual(config["instructions"], [
            "rules/00_global_rules.md", "rules/01_core_protocol.md", "rules/02_universal_rules.md"
        ])
        for instruction in config["instructions"]:
            self.assertTrue((ROOT / instruction).is_file(), instruction)
        self.assertIn("Framework revision: 2.0.0", SKILL.read_text(encoding="utf-8"))
        self.assertIn("Framework revision: 2.0.0", (ROOT / "README.md").read_text(encoding="utf-8"))

    def assertRelativePathSafe(self, relative_path):
        parts = Path(relative_path).parts
        self.assertFalse(Path(relative_path).is_absolute())
        self.assertNotIn("..", parts)
        self.assertTrue(relative_path.startswith(".opencode/skills/codebase-audit/"))


if __name__ == "__main__":
    unittest.main()
