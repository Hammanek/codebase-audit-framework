import re
import unittest
from pathlib import Path

from tests.test_repository_contract import ROOT


REFERENCES = ROOT / ".opencode" / "skills" / "codebase-audit" / "references"
AREA_NAMES = [
    "01_bezpecnost.md", "02_databaze.md", "03_testovani.md", "04_vykon.md",
    "05_kvalita_kodu.md", "06_ux_ui.md", "07_pristupnost.md", "08_dokumentace.md",
    "09_devops_cicd.md", "10_compliance_privacy.md", "11_profilovani_sql_dotazu.md",
]
EVIDENCE = [
    "observed", "measured", "calculated", "inferred",
    "NOT VERIFIABLE FROM REPOSITORY", "settings/policy", "N/A",
]


class DocumentationContractTests(unittest.TestCase):
    def text(self, name):
        path = REFERENCES / name
        self.assertTrue(path.is_file(), path)
        return path.read_text(encoding="utf-8")

    def expect(self, text, *terms):
        for term in terms:
            self.assertIn(term, text)

    def section(self, text, heading):
        marker = f"## {heading}"
        self.assertIn(marker, text, heading)
        return text.split(marker, 1)[1].split("\n## ", 1)[0]

    def test_all_areas_have_shared_reporting_and_scope_contract(self):
        for name in AREA_NAMES:
            with self.subTest(area=name):
                text = self.text(name)
                for heading in ("Cíl", "Předpoklady", "Oblasti auditu", "Struktura reportu"):
                    self.assertIn(f"## {heading}", text)
                self.expect(text, "READ-ONLY", *EVIDENCE)

    def test_native_reference_is_scoped_to_windows_cleanup_and_safe_evidence(self):
        expected = REFERENCES / "12_nativni_windows_vykon.md"
        self.assertTrue(expected.is_file(), expected)
        text = self.text("12_nativni_windows_vykon.md")
        self.expect(
            text, "performance-profiling 1.1.2", "Windows", "operation-stage",
            "permanent ordinary-file capture", "final mutation authorization",
            "reparse", "read-only", "drain", "Shell", "per-path",
            "full content reads", "stat", "Temp", "DISM", "fake",
            "warm", "N/A", "NOT VERIFIABLE FROM REPOSITORY",
        )
        index = self.text("README.md")
        for name in AREA_NAMES + ["12_nativni_windows_vykon.md"]:
            self.assertIn(name, index)
        self.assertIn("11", index)
        self.assertIn("voliteln", index.lower())

    def test_visual_audit_is_discoverable_and_runtime_scoped(self):
        skill = (ROOT / ".opencode" / "skills" / "codebase-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.expect(skill, "vizuální audit webu", "visual website/full-site browser audit", "13_visualni_audit.md")

        text = self.text("13_visualni_audit.md")
        self.expect(
            text,
            "rendered-reviewed",
            "source-only",
            "blocked",
            "not run",
            "route × role × viewport",
            "headless",
            "background: true",
            "isolatedContext",
            "OS focus",
            "finally",
            "vlastní taby/processy",
            "Stop-Process -Name chrome",
            "Report → schválení → oddělená implementace",
            "test-driven-development",
            "not verified/not run",
        )
        self.expect(self.text("README.md"), "13_visualni_audit.md")

    def test_local_markdown_links_and_skill_frontmatter_resolve(self):
        skill = ROOT / ".opencode" / "skills" / "codebase-audit" / "SKILL.md"
        skill_text = skill.read_text(encoding="utf-8")
        lines = skill_text.splitlines()
        self.assertTrue(lines and lines[0] == "---")
        self.assertIn("---", lines[1:])
        frontmatter_end = lines[1:].index("---") + 1
        frontmatter = "\n".join(lines[1:frontmatter_end])
        self.assertRegex(frontmatter, r"(?m)^name\s*:\s*codebase-audit\s*$")
        documents = [ROOT / "README.md", ROOT / "AGENTS.md", skill]
        documents += [REFERENCES / name for name in AREA_NAMES + ["12_nativni_windows_vykon.md", "13_visualni_audit.md", "README.md"]]
        link_pattern = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
        for document in documents:
            self.assertTrue(document.is_file(), document)
            text = re.sub(r"```.*?```", "", document.read_text(encoding="utf-8"), flags=re.S)
            for target in link_pattern.findall(text):
                target = target.strip().split()[0].strip("<>")
                if "://" in target or target.startswith(("#", "mailto:")):
                    continue
                if "<" in target or ">" in target:
                    continue
                target = target.split("#", 1)[0]
                if target:
                    self.assertTrue((document.parent / target).exists(), f"{document.name}: {target}")

    def test_sql_audit_is_fail_closed_and_engine_specific(self):
        text = self.text("11_profilovani_sql_dotazu.md")
        safe = self.section(text, "Výchozí povolené operace")
        self.expect(safe, "EXPLAIN QUERY PLAN", "EXPLAIN", "read-only", "SQLite", "disposable", "non-production")
        self.assertNotIn("EXPLAIN ANALYZE", safe)
        self.assertNotRegex(safe, r"PRAGMA\s+(?:journal_mode|mmap_size|cache_size|temp_store|synchronous)\s*=")
        self.expect(
            text, "EXPLAIN ANALYZE", "spouští příkaz", "vedlejší", "samostatného schválení",
            "PRAGMA journal_mode;", "PRAGMA mmap_size;", "PRAGMA cache_size;",
            "PRAGMA temp_store;", "PRAGMA synchronous;", "durability", "OOM",
            "SLO", "P95", "P99", "warm", "cold", "sample", "snapshot",
            "collation", "keyset", "trigram", "missing-data deadline",
            "not measured",
        )

    def test_database_and_test_target_rules_avoid_universal_migration_claims(self):
        database = self.text("02_databaze.md")
        self.expect(
            database, "Alembic", "duplicate revisions", "divergent history", "tool-specific",
            "upgrades", "same-disk copy", "independent", "restore", "PRAGMA journal_mode;",
        )
        testing = self.text("03_testovani.md")
        self.expect(
            testing, "explicitly approved disposable", "allowlist", "non-production credentials",
            "before test discovery", "down migration", "only where supported",
            "relevant", "manual", "not measured",
        )
        self.assertNotIn("kompletně eliminuje", testing)
        self.assertNotIn("Každý test po sobě uklidí", testing)

    def test_external_dependency_claims_require_verification_beyond_mocks(self):
        testing = self.text("03_testovani.md")
        self.expect(
            testing,
            "Verified Beyond Mocks",
            "A. Static review",
            "B. In-memory/dependency contract test",
            "C. Real integration smoke",
            "D. Live external verification",
            "installed implementation",
            "authoritative documentation",
            "synchronous",
            "asynchronous",
            "cancellation",
            "timeout",
            "close",
            "retry",
            "concurrency",
            "shared state",
            "data variants",
            "real dependency contract",
            "minimal executable",
            "setup",
            "cleanup",
            "NOT VERIFIED",
            "irreversible",
            "paid",
            "credentials",
            "not verified / not run",
        )
        skill = (ROOT / ".opencode" / "skills" / "codebase-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.expect(
            skill,
            "source/static only",
            "mock/unit verified",
            "real dependency contract verified",
            "integration smoke verified",
            "live verified",
            "not verified / not run",
            "ZERO FINDINGS",
            "scope",
        )
        self.expect(testing, "explicitly approved disposable", "before test discovery", "READ-ONLY")

    def test_accessibility_normative_controls_are_not_wcag_guarantees(self):
        text = self.text("07_pristupnost.md")
        self.expect(
            text, "24×24 CSS px", "44×44 CSS px", "AAA", "2.5.8", "2.5.5",
            "200%", "320 CSS px", "256 CSS px", "2.4.11", "2.5.7", "3.2.6",
            "3.3.7", "3.3.8", 'alt=""', "arrows", "NVDA", "VoiceOver",
            "not a complete WCAG", "4.5:1", "visual information",
        )

    def test_performance_ux_quality_and_documentation_stay_contextual(self):
        self.expect(self.text("04_vykon.md"), "LCP", "below-the-fold", "intrinsic dimensions", "potential user impact", "12_nativni_windows_vykon.md")
        quality = self.text("05_kvalita_kodu.md")
        self.expect(quality, "isolated high-impact", "signal", "estimate", "verification")
        self.assertNotIn("bez rizika regrese", quality)
        ux = self.text("06_ux_ui.md")
        self.expect(ux, "IME", "blur", "out-of-order", "rollback", "roving", "Irreversible")
        self.expect(self.text("08_dokumentace.md"), "applicability", "without a database", "searched entry points", "role", "task")

    def test_security_devops_and_privacy_preserve_domain_context(self):
        self.expect(self.text("01_bezpecnost.md"), "ambient", "Bearer", "MD5", "SHA1", "data flow")
        devops = self.text("09_devops_cicd.md")
        self.expect(devops, "contents: read", "read-all", "0123456789abcdef0123456789abcdef01234567", "Compose", "Kubernetes")
        privacy = self.text("10_compliance_privacy.md")
        self.expect(privacy.lower(), "technical privacy-gap", "legal basis", "jurisdiction", "article 17", "article 20", "restore", "rotation", "IP".lower())
        self.expect(privacy, "not a legal certification")


if __name__ == "__main__":
    unittest.main()
