#!/usr/bin/env python3
"""Heuristic candidate scanner; never a project security certification."""

import argparse
import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys
import tokenize

IGNORE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    ".idea", ".vscode", "dist", "build",
}
SOURCE_EXTENSIONS = {".py", ".js", ".ts", ".jsx", ".tsx", ".yml", ".yaml", ".json"}
HOST_PATTERN = re.compile(
    r'(?:host\s*[=:]\s*["\']0\.0\.0\.0(?::\d+)?["\']'
    r'|bind\s*:\s*["\']0\.0\.0\.0(?::\d+)?["\'])'
)


@dataclass
class ScanResult:
    findings: list[dict] = field(default_factory=list)
    files_discovered: int = 0
    files_scanned: int = 0
    errors: list[dict] = field(default_factory=list)


class ScanIncompleteError(RuntimeError):
    def __init__(self, result):
        super().__init__(f"Incomplete scan with {len(result.errors)} error(s)")
        self.result = result


def _finding(rule_id, severity, category, relative_path, line_number, description):
    return {
        "id": rule_id,
        "severity": severity,
        "category": category,
        "location": f"{relative_path}:{line_number}",
        "desc": description,
    }


def _read_text(path):
    if Path(path).suffix == ".py":
        with tokenize.open(path) as source_file:
            return source_file.read()
    return Path(path).read_text(encoding="utf-8")


def _is_candidate_file(name):
    if name == "Dockerfile" or name == ".env.example":
        return True
    if name.startswith(".env"):
        return False
    return Path(name).suffix in SOURCE_EXTENSIONS


def _python_findings(content, relative_path):
    tree = ast.parse(content, filename=relative_path)
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "eval":
            findings.append(_finding(
                "SEC-EVAL", "CRITICAL", "Code Injection", relative_path, node.lineno,
                "eval() used; trace expression input trust (candidate, not proven injection).",
            ))
    return findings


def _docker_findings(content, relative_path):
    has_user = any(line.strip().startswith("USER ") for line in content.splitlines())
    if has_user:
        return []
    return [_finding(
        "OPS-DOCKER-ROOT", "HIGH", "Docker Privilege", relative_path, 1,
        "Final-stage non-root USER was not established (candidate; inspect stage and base image).",
    )]


def scan(root_path):
    root = Path(root_path)
    result = ScanResult()
    try:
        if not root.exists():
            raise FileNotFoundError(f"Project root does not exist: {root}")
        if not root.is_dir():
            raise NotADirectoryError(f"Project root is not a directory: {root}")
    except OSError as error:
        result.errors.append({"path": ".", "error": str(error)})
        return result

    def walk_error(error):
        result.errors.append({"path": str(error.filename or root), "error": str(error)})

    for directory, dirnames, filenames in os.walk(root, onerror=walk_error):
        dirnames[:] = sorted(name for name in dirnames if name not in IGNORE_DIRS)
        for name in sorted(filenames):
            if not _is_candidate_file(name):
                continue
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            result.files_discovered += 1
            try:
                content = _read_text(path)
                if path.suffix == ".py":
                    result.findings.extend(_python_findings(content, relative))
                elif name == "Dockerfile":
                    result.findings.extend(_docker_findings(content, relative))
                else:
                    result.findings.extend(_javascript_findings(content, relative))
                for line_number, line in enumerate(content.splitlines(), 1):
                    if line.lstrip().startswith("#"):
                        continue
                    if path.suffix in {".py", ".js", ".ts", ".jsx", ".tsx", ".yml", ".yaml", ".json"} or name == ".env.example":
                        if HOST_PATTERN.search(line):
                            result.findings.append(_finding(
                                "SEC-BIND", "HIGH", "Network Exposure", relative, line_number,
                                "0.0.0.0 bind; verify intended exposure and controls, not inferred missing auth.",
                            ))
                    if path.suffix in {".yaml", ".yml"}:
                        action = re.search(r"uses:\s*([\w\-\.\/]+)@([^\s#]+)", line)
                        if action and action.group(2) in {"main", "master"}:
                            result.findings.append(_finding(
                                "OPS-ACTION-PIN", "MEDIUM", "Supply Chain Poisoning", relative, line_number,
                                "External GitHub Action uses a mutable branch (candidate).",
                            ))
                result.files_scanned += 1
            except (OSError, UnicodeError, SyntaxError) as error:
                result.errors.append({"path": relative, "error": str(error)})

    result.findings.sort(key=lambda finding: (finding["location"], finding["id"], finding["desc"]))
    return result


def _javascript_findings(content, relative_path):
    findings = []
    for line_number, line in enumerate(content.splitlines(), 1):
        if re.search(r"\beval\s*\(", line) and not line.lstrip().startswith("//"):
            findings.append(_finding(
                "SEC-EVAL", "CRITICAL", "Code Injection", relative_path, line_number,
                "eval() used; trace expression input trust (candidate, not proven injection).",
            ))
    return findings


def scan_project(root_path):
    result = scan(Path(root_path))
    if result.errors:
        raise ScanIncompleteError(result)
    return result.findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="existing directory to inspect read-only")
    args = parser.parse_args(argv)
    print(f"[*] Scanning candidates at: {Path(args.root).resolve()}")
    result = scan(args.root)
    if result.errors:
        print("INCOMPLETE — inspect every read, traversal, or parse error", file=sys.stderr)
        for error in result.errors:
            print(f"ERROR {error['path']}: {error['error']}", file=sys.stderr)
    for finding in result.findings:
        print(
            f"[{finding['severity']}] {finding['id']} ({finding['category']}) "
            f"-> {finding['location']}: {finding['desc']}"
        )
    print(
        f"[*] {'Incomplete' if result.errors else 'Complete'} scan: "
        f"{len(result.findings)} candidate(s); discovered={result.files_discovered} "
        f"scanned={result.files_scanned} errors={len(result.errors)}"
    )
    return 2 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
