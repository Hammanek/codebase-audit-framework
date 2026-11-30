import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_repository_contract import ROOT


SCANNER_PATH = ROOT / ".opencode" / "skills" / "codebase-audit" / "scripts" / "audit_scan.py"
SPEC = importlib.util.spec_from_file_location("codebase_audit_scanner", SCANNER_PATH)
audit_scan = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit_scan
SPEC.loader.exec_module(audit_scan)


class ScannerTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return path

    def require_scan_api(self):
        self.assertTrue(hasattr(audit_scan, "scan"), "scan() public result API is missing")

    def ids(self, result):
        return [finding["id"] for finding in result.findings]

    def run_main(self, *arguments):
        stdout = io.StringIO()
        stderr = io.StringIO()
        self.assertTrue(hasattr(audit_scan, "main"), "CLI main() is missing")
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = audit_scan.main(list(arguments))
        return status, stdout.getvalue(), stderr.getvalue()


class ScannerContractTests(ScannerTestCase):
    def test_main_nonexistent_root_and_file_root_do_not_report_clean_scan(self):
        for target in (self.root / "does-not-exist", self.write("file.txt", "not a directory")):
            with self.subTest(target=target.name):
                status, stdout, stderr = self.run_main(str(target))
                self.assertEqual(status, 2)
                self.assertIn("INCOMPLETE", stderr)
                self.assertNotIn("0 potential items", stdout + stderr)

    def test_empty_valid_directory_is_complete_zero_matches(self):
        status, stdout, stderr = self.run_main(str(self.root))
        self.assertEqual(status, 0, stderr)
        self.assertIn("discovered=0 scanned=0 errors=0", stdout)
        self.assertNotIn("secure project", stdout.lower())

    def test_python_syntax_error_and_unicode_error_are_visible(self):
        self.require_scan_api()
        self.write("bad_syntax.py", "def unfinished(:\n")
        (self.root / "bad_encoding.py").write_bytes(b"# coding: utf-8\nmessage = '\xff'\n")
        self.write("valid.py", "eval(user_value)\n")
        result = audit_scan.scan(self.root)
        self.assertEqual(result.files_discovered, 3)
        self.assertEqual(result.files_scanned, 1)
        self.assertEqual(len(result.errors), 2, result.errors)
        self.assertIn("SEC-EVAL", self.ids(result))
        self.assertEqual({error["path"] for error in result.errors}, {"bad_syntax.py", "bad_encoding.py"})
        status, _, stderr = self.run_main(str(self.root))
        self.assertEqual(status, 2)
        self.assertIn("INCOMPLETE", stderr)

    def test_read_and_walk_errors_mark_incomplete(self):
        self.require_scan_api()
        self.write("good.py", "value = 1\n")
        with mock.patch.object(audit_scan, "_read_text", side_effect=PermissionError("fixture denied")):
            result = audit_scan.scan(self.root)
        self.assertEqual(result.files_discovered, 1)
        self.assertEqual(result.files_scanned, 0)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("fixture denied", result.errors[0]["error"])

        def broken_walk(root, onerror=None):
            onerror(PermissionError("directory denied"))
            return
            yield

        with mock.patch.object(audit_scan.os, "walk", side_effect=broken_walk):
            result = audit_scan.scan(self.root)
        self.assertEqual(result.files_discovered, 0)
        self.assertEqual(result.files_scanned, 0)
        self.assertEqual(len(result.errors), 1)

    def test_scan_project_compatibility_returns_legacy_dicts(self):
        self.write("actual.py", "user_value = 'constant'\neval(user_value)\n")
        findings = audit_scan.scan_project(self.root)
        self.assertIsInstance(findings, list)
        self.assertEqual(findings[0]["id"], "SEC-EVAL")
        self.assertEqual(
            set(findings[0]), {"id", "severity", "category", "location", "desc"}
        )
        self.assertEqual(findings[0]["location"], "actual.py:2")

    def test_legacy_failure_is_explicit_not_an_empty_list(self):
        self.write("broken.py", "def unfinished(:\n")
        self.assertTrue(hasattr(audit_scan, "ScanIncompleteError"))
        with self.assertRaises(audit_scan.ScanIncompleteError) as caught:
            audit_scan.scan_project(self.root)
        self.assertTrue(caught.exception.result.errors)

    def test_scanner_own_source_has_no_prose_eval_finding(self):
        self.require_scan_api()
        copied = self.write("audit_scan.py", SCANNER_PATH.read_text(encoding="utf-8"))
        self.assertTrue(copied.is_file())
        result = audit_scan.scan(self.root)
        prose_locations = [
            finding["location"] for finding in result.findings
            if finding["id"] == "SEC-EVAL" and "Use of eval()" in SCANNER_PATH.read_text(encoding="utf-8").splitlines()[int(finding["location"].rsplit(":", 1)[1]) - 1]
        ]
        self.assertEqual(prose_locations, [])

    def test_dotenv_is_never_discovered_or_read_and_example_is_normal(self):
        self.require_scan_api()
        self.write(".env", 'host = "0.0.0.0"\nTOKEN=not-a-real-secret\n')
        self.write(".env.production", 'host = "0.0.0.0"\n')
        example = self.write(".env.example", 'host = "0.0.0.0"\n')
        real_read = audit_scan._read_text
        reads = []

        def observing_read(path):
            reads.append(Path(path).name)
            return real_read(path)

        with mock.patch.object(audit_scan, "_read_text", side_effect=observing_read):
            result = audit_scan.scan(self.root)
        self.assertEqual(reads, [".env.example"])
        self.assertEqual(result.files_discovered, 1)
        self.assertEqual(result.files_scanned, 1)
        self.assertFalse(result.errors)

    def test_file_is_read_once_for_all_rules(self):
        self.require_scan_api()
        source = self.write("source.py", "host = '0.0.0.0'\neval(value)\n")
        real_read = audit_scan._read_text
        with mock.patch.object(audit_scan, "_read_text", wraps=real_read) as observed:
            result = audit_scan.scan(self.root)
        self.assertEqual(observed.call_count, 1)
        observed.assert_called_once_with(source)
        self.assertEqual(result.files_scanned, 1)
        self.assertLessEqual(len(result.errors), 1)

    def test_explicit_main_status_is_independent_of_findings(self):
        self.require_scan_api()
        self.write("actual.py", "eval(value)\n")
        status, stdout, stderr = self.run_main(str(self.root))
        self.assertEqual(status, 0, stderr)
        self.assertIn("errors=0", stdout)
        (self.root / "actual.py").write_text("def unfinished(:\n", encoding="utf-8")
        status, _, _ = self.run_main(str(self.root))
        self.assertEqual(status, 2)


if __name__ == "__main__":
    unittest.main()
