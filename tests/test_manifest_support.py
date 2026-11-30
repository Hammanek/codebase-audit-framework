import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_repository_contract import ROOT


WRITER = ROOT / "tests" / "write_framework_manifest.py"
VERIFIER = ROOT / "tests" / "framework_support.py"
METADATA = [
    "AGENTS.md",
    "README.md",
    "opencode.json",
    "rules/00_global_rules.md",
    "rules/01_core_protocol.md",
    "rules/02_universal_rules.md",
]


class ManifestSupportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        skill = self.root / ".opencode" / "skills" / "codebase-audit"
        (skill / "references").mkdir(parents=True)
        (skill / "SKILL.md").write_text("# Minimal fixture\n", encoding="utf-8", newline="\n")
        (skill / "references" / "README.md").write_text("# References\n", encoding="utf-8")
        for name in METADATA:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture: {name}\n", encoding="utf-8", newline="\n")

    def tearDown(self):
        self.temporary.cleanup()

    def run_tool(self, script, root):
        self.assertTrue(script.is_file(), script)
        return subprocess.run(
            [sys.executable, "-B", str(script), str(root)],
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )

    def test_generator_produces_deterministic_exact_owned_hashes(self):
        # Catches missing, extra and incorrectly attributed installation payloads.
        first = self.run_tool(WRITER, self.root)
        self.assertEqual(first.returncode, 0, first.stderr)
        manifest = json.loads((self.root / "framework.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["files"]), {
            ".opencode/skills/codebase-audit/SKILL.md",
            ".opencode/skills/codebase-audit/references/README.md",
        })
        expected = hashlib.sha256(b"# Minimal fixture\n").hexdigest()
        self.assertEqual(
            manifest["files"][".opencode/skills/codebase-audit/SKILL.md"], expected
        )
        self.assertEqual(set(manifest["repository_metadata"]), set(METADATA))
        before = (self.root / "framework.json").read_bytes()
        second = self.run_tool(WRITER, self.root)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual((self.root / "framework.json").read_bytes(), before)
        checked = self.run_tool(VERIFIER, self.root)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_verifier_rejects_modified_and_extra_files(self):
        # Catches silently overwritten user changes or removed upstream exemptions.
        self.assertEqual(self.run_tool(WRITER, self.root).returncode, 0)
        source = self.root / ".opencode/skills/codebase-audit/SKILL.md"
        source.write_text("changed after manifest", encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SKILL.md", result.stdout + result.stderr)
        self.assertEqual(self.run_tool(WRITER, self.root).returncode, 0)
        (source.parent / "stale.md").write_text("no longer shipped", encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stale.md", result.stdout + result.stderr)

    def test_verifier_requires_exact_root_metadata_set(self):
        # Catches malformed state/hash proof before any target is modified.
        self.assertEqual(self.run_tool(WRITER, self.root).returncode, 0)
        manifest_path = self.root / "framework.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        del manifest["repository_metadata"]["README.md"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("metadata", (result.stdout + result.stderr).lower())
        self.assertEqual(self.run_tool(WRITER, self.root).returncode, 0)
        (self.root / "AGENTS.md").write_text("user drift\n", encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("AGENTS.md", result.stdout + result.stderr)

    def test_verifier_rejects_unexpected_metadata_and_path_escape(self):
        self.assertEqual(self.run_tool(WRITER, self.root).returncode, 0)
        manifest_path = self.root / "framework.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["repository_metadata"]["new-unmanaged-rule.md"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("metadata", (result.stdout + result.stderr).lower())
        manifest["files"]["../outside.py"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside.py", result.stdout + result.stderr)

    def test_verifier_fails_closed_for_missing_or_invalid_manifest(self):
        # No source proof means no ability to certify managed ownership.
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)
        (self.root / "framework.json").write_text("{not-json", encoding="utf-8")
        result = self.run_tool(VERIFIER, self.root)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
