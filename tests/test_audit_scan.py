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


class AstAndConfigurationTests(ScannerTestCase):
    def test_python_literals_and_comments_are_not_executable_calls(self):
        self.require_scan_api()
        self.write("data.py", '''\
"""eval(user_value) and pickle.loads(data)"""
# subprocess.run(command, shell=True)
message = "subprocess.run(command, shell=True)"
script = "eval(user_value)"
real = object()
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), [])
        self.assertEqual(result.files_scanned, 1)

    def test_subprocess_nested_multiline_shell_and_timeout(self):
        self.require_scan_api()
        self.write("commands.py", '''\
import subprocess as process
process.run(
    ["tool", str(value)],
    shell=True,
)
process.run(["tool", str(value)], timeout=5)
process.Popen("example", shell="yes", timeout=2)
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result).count("SEC-SHELL"), 2, result.findings)
        self.assertEqual(self.ids(result).count("SEC-TIMEOUT"), 2, result.findings)
        missing = next(item for item in result.findings if item["id"] == "SEC-TIMEOUT")
        self.assertEqual(missing["location"], "commands.py:2")
        self.assertNotIn("proven injection", missing["desc"])
        shell = next(item for item in result.findings if item["id"] == "SEC-SHELL")
        self.assertIn("truthy literal", shell["desc"])
        self.assertIn("trace input trust", shell["desc"])

    def test_subprocess_aliases_supported_calls_and_expanded_options(self):
        self.require_scan_api()
        self.write("aliases.py", '''\
from subprocess import run as launch, check_call
from subprocess import check_output
launch(["tool"], timeout=0)
check_call(["tool"], timeout=1)
check_output(["tool"], timeout=1)
launch(["tool"], **options)
launch(["tool"], shell=False, timeout=1)
launch(["tool"], shell=dynamic, timeout=1)
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), [])

    def test_timeout_none_and_other_supported_calls_missing_timeout(self):
        self.require_scan_api()
        self.write("timeouts.py", '''\
from subprocess import call, check_call
import subprocess as process
call("tool", timeout=None)
check_call("tool")
process.Popen("tool")
process.check_output("tool", timeout=2)
''')
        result = audit_scan.scan(self.root)
        missing = [item for item in result.findings if item["id"] == "SEC-TIMEOUT"]
        self.assertEqual(len(missing), 3, missing)

    def test_pickle_import_aliases_and_builtin_eval_aliases(self):
        self.require_scan_api()
        self.write("aliases.py", '''\
import pickle as serializer
from pickle import load as deserialize
from builtins import eval as calculate
serializer.load(stream)
deserialize(payload)
calculate(expression)
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result).count("SEC-PICKLE"), 2)
        self.assertIn("SEC-EVAL", self.ids(result))
        pickle_finding = next(item for item in result.findings if item["id"] == "SEC-PICKLE")
        self.assertIn("trusted input", pickle_finding["desc"])

    def test_javascript_eval_ignores_comments_and_string_literals(self):
        self.require_scan_api()
        self.write("script.js", '''\
// eval(input)
/* eval(input) */
const example = "eval(input)";
const template = `eval(input)`;
eval(input);
''')
        result = audit_scan.scan(self.root)
        evals = [item for item in result.findings if item["id"] == "SEC-EVAL"]
        self.assertEqual(len(evals), 1)
        self.assertEqual(evals[0]["location"], "script.js:5")

    def test_host_yaml_json_python_port_and_comments(self):
        self.require_scan_api()
        for relative, content in {
            "config.yaml": 'host: 0.0.0.0\nother: value\n',
            "quoted.yaml": 'host: "0.0.0.0"\n',
            "config.json": '{"host": "0.0.0.0:8000"}\n',
            "config.py": 'host = "0.0.0.0:8000"\n',
            "config.js": 'const host = "0.0.0.0:8080";\n',
            ".env.example": 'host="0.0.0.0"\n',
        }.items():
            self.write(relative, content)
        self.write("comments.py", '# host = "0.0.0.0"\ntext = "host = \'0.0.0.0\'"\nhost = "127.0.0.1"\n')
        self.write("comments.yaml", '# host: "0.0.0.0"\nhost: "127.0.0.1"\n')
        self.write("comments.js", '// host = "0.0.0.0"\n/* host = "0.0.0.0" */\ntext = "host = \'0.0.0.0\'"\n')
        result = audit_scan.scan(self.root)
        bindings = [item for item in result.findings if item["id"] == "SEC-BIND"]
        self.assertEqual(len(bindings), 6, bindings)
        self.assertEqual(
            {item["location"].split(":", 1)[0] for item in bindings},
            {"config.yaml", "quoted.yaml", "config.json", "config.py", "config.js", ".env.example"},
        )
        self.assertNotIn("without explicit auth", bindings[0]["desc"])

    def test_actions_require_full_hex_commit_not_just_known_branch_names(self):
        self.require_scan_api()
        lower_sha = "0123456789abcdef0123456789abcdef01234567"
        upper_sha = lower_sha.upper()
        self.write("actions.yml", f'''\
# uses: actions/checkout@v4
uses: example/action@release
uses: example/action@develop
uses: example/action@v4
uses: actions/checkout@{lower_sha}
uses: actions/another@{upper_sha}
uses: ./.github/actions/local
uses: docker://image@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
''')
        result = audit_scan.scan(self.root)
        pins = [item for item in result.findings if item["id"] == "OPS-ACTION-PIN"]
        self.assertEqual([item["location"] for item in pins], ["actions.yml:2", "actions.yml:3", "actions.yml:4"])


class DockerTests(ScannerTestCase):
    def test_explicit_root_and_uid_zero_final_stage(self):
        for value in ("root", "0", "0:0", "root:root"):
            with self.subTest(value=value):
                self.write("Dockerfile", f"FROM python:3\nUSER {value}\n")
                result = audit_scan.scan(self.root)
                self.assertEqual(self.ids(result), ["OPS-DOCKER-ROOT"])

    def test_builder_nonroot_does_not_make_missing_final_user_safe(self):
        self.write("Dockerfile", "FROM python:3 AS builder\nUSER app\nFROM python:3\n")
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), ["OPS-DOCKER-ROOT"])
        self.assertIn("final stage", result.findings[0]["desc"])

    def test_final_nonroot_overrides_builder_root(self):
        self.write("Dockerfile", "FROM python:3 AS builder\nUSER root\nFROM python:3\nUSER app\n")
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), [])

    def test_case_tabs_comments_and_line_continuations(self):
        self.write("Dockerfile", "FROM python:3\n# USER root\nfrom python:3\nuser\tapp\nUSER \\\n other\n")
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), [])

    def test_known_stage_alias_preserves_user(self):
        self.write("Dockerfile", '''\
FROM python:3 AS safe
USER 1000:1000
FROM safe
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), [])
        self.write("Dockerfile", '''\
FROM python:3 AS unsafe
USER root
FROM unsafe
''')
        result = audit_scan.scan(self.root)
        self.assertEqual(self.ids(result), ["OPS-DOCKER-ROOT"])

    def test_multi_stage_aliases_retain_inherited_user_state(self):
        for user, expected_id in (("app", None), ("1000:1000", None), ("root", "OPS-DOCKER-ROOT"), ("${APP_USER}", "OPS-DOCKER-USER-UNKNOWN")):
            with self.subTest(user=user):
                self.write("Dockerfile", f'''\
FROM example AS first
USER {user}
FROM first AS second
FROM second
''')
                result = audit_scan.scan(self.root)
                expected = [] if expected_id is None else [expected_id]
                self.assertEqual(self.ids(result), expected)

    def test_variable_user_is_unknown_not_pass_or_proven_root(self):
        for value in ("${APP_USER}", "$APP_USER"):
            with self.subTest(value=value):
                self.write("Dockerfile", f"FROM python:3\nUSER {value}\n")
                result = audit_scan.scan(self.root)
                self.assertEqual(self.ids(result), ["OPS-DOCKER-USER-UNKNOWN"])
                self.assertIn("unresolved", result.findings[0]["desc"])


if __name__ == "__main__":
    unittest.main()
