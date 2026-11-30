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
    r'\b(?:host|bind)\b["\']?\s*[=:]\s*["\']?'
    r'0\.0\.0\.0(?::\d+)?(?:["\']?)'
)
JAVASCRIPT_EXTENSIONS = {".js", ".ts", ".jsx", ".tsx"}
SUBPROCESS_FUNCTIONS = {"run", "Popen", "call", "check_call", "check_output"}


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


def _import_aliases(tree):
    aliases = {"eval": ("builtins", "eval")}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for imported in node.names:
                if imported.name in {"subprocess", "pickle", "builtins"}:
                    aliases[imported.asname or imported.name] = (imported.name, None)
        elif isinstance(node, ast.ImportFrom) and node.module in {"subprocess", "pickle", "builtins"}:
            for imported in node.names:
                if imported.name != "*":
                    aliases[imported.asname or imported.name] = (node.module, imported.name)
    return aliases


def _qualified_call(function, aliases):
    if isinstance(function, ast.Name):
        return aliases.get(function.id)
    if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
        imported = aliases.get(function.value.id)
        if imported and imported[1] is None:
            return imported[0], function.attr
    return None


def _host_value(node):
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and re.fullmatch(r"0\.0\.0\.0(?::\d+)?", node.value) is not None
    )


def _python_findings(content, relative_path):
    tree = ast.parse(content, filename=relative_path)
    aliases = _import_aliases(tree)
    findings = []

    def add(rule_id, severity, category, line, description):
        findings.append(_finding(rule_id, severity, category, relative_path, line, description))

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and any(
                (isinstance(target, ast.Name) and target.id in {"host", "bind"})
                or (isinstance(target, ast.Attribute) and target.attr in {"host", "bind"})
                for target in node.targets
            )
            and _host_value(node.value)
        ):
            add("SEC-BIND", "HIGH", "Network Exposure", node.lineno,
                "0.0.0.0 bind; verify intended exposure and controls, not inferred missing auth.")
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value in {"host", "bind"} and _host_value(value):
                    add("SEC-BIND", "HIGH", "Network Exposure", value.lineno,
                        "0.0.0.0 bind; verify intended exposure and controls, not inferred missing auth.")
        if not isinstance(node, ast.Call):
            continue
        qualified = _qualified_call(node.func, aliases)
        if qualified == ("builtins", "eval"):
            add("SEC-EVAL", "CRITICAL", "Code Injection", node.lineno,
                "eval() used; trace expression input trust (candidate, not proven injection).")
        for keyword in node.keywords:
            if keyword.arg in {"host", "bind"} and _host_value(keyword.value):
                add("SEC-BIND", "HIGH", "Network Exposure", keyword.value.lineno,
                    "0.0.0.0 bind; verify intended exposure and controls, not inferred missing auth.")
        if not qualified:
            continue
        module, function = qualified
        if module == "pickle" and function in {"load", "loads"}:
            add("SEC-PICKLE", "CRITICAL", "Insecure Deserialization", node.lineno,
                "pickle.load(s) used; require trusted input and review authenticity controls.")
        if module != "subprocess" or function not in SUBPROCESS_FUNCTIONS:
            continue
        keywords = {keyword.arg: keyword.value for keyword in node.keywords if keyword.arg is not None}
        shell = keywords.get("shell")
        if isinstance(shell, ast.Constant) and bool(shell.value):
            add("SEC-SHELL", "CRITICAL", "Command Injection", node.lineno,
                "truthy literal shell value used; trace input trust (candidate, not proven command injection).")
        expanded_options = any(keyword.arg is None for keyword in node.keywords)
        has_timeout = "timeout" in keywords
        none_timeout = isinstance(keywords.get("timeout"), ast.Constant) and keywords["timeout"].value is None
        if function == "Popen":
            add("SEC-TIMEOUT", "MEDIUM", "Subprocess Hang / DoS", node.lineno,
                "Popen used; verify bounded wait()/communicate(timeout=...), not a constructor timeout.")
        elif not expanded_options and (not has_timeout or none_timeout):
            add("SEC-TIMEOUT", "MEDIUM", "Subprocess Hang / DoS", node.lineno,
                "Subprocess call lacks an effective finite timeout candidate.")
    return findings


def _strip_javascript_non_code(content):
    characters = list(content)
    result = list(content)
    index = 0
    quote = None
    escaped = False
    while index < len(characters):
        character = characters[index]
        following = characters[index + 1] if index + 1 < len(characters) else ""
        if quote:
            if character == "\n":
                escaped = False
            elif character != "\r":
                result[index] = " "
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote and character != "\n":
                value = content[string_start + 1:index]
                if re.fullmatch(r"host|bind|0\.0\.0\.0(?::\d+)?", value):
                    for offset in range(string_start + 1, index):
                        result[offset] = content[offset]
                quote = None
            index += 1
            continue
        if character in {"'", '"', "`"}:
            quote = character
            string_start = index
            result[index] = " "
            index += 1
        elif character == "/" and following == "/":
            end = content.find("\n", index)
            end = len(content) if end < 0 else end
            for offset in range(index, end):
                if result[offset] != "\r":
                    result[offset] = " "
            index = end
        elif character == "/" and following == "*":
            end = content.find("*/", index + 2)
            end = len(content) if end < 0 else end + 2
            for offset in range(index, end):
                if result[offset] not in {"\n", "\r"}:
                    result[offset] = " "
            index = end
        else:
            index += 1
    return "".join(result)


def _text_findings(content, relative_path, suffix):
    if suffix in JAVASCRIPT_EXTENSIONS:
        content = _strip_javascript_non_code(content)
    findings = []
    for line_number, line in enumerate(content.splitlines(), 1):
        if suffix in JAVASCRIPT_EXTENSIONS and re.search(r"\beval\s*\(", line):
            findings.append(_finding(
                "SEC-EVAL", "CRITICAL", "Code Injection", relative_path, line_number,
                "eval() used; trace expression input trust (candidate, not proven injection).",
            ))
        if line.lstrip().startswith("#"):
            continue
        if HOST_PATTERN.search(line):
            findings.append(_finding(
                "SEC-BIND", "HIGH", "Network Exposure", relative_path, line_number,
                "0.0.0.0 bind; verify intended exposure and controls, not inferred missing auth.",
            ))
        if suffix in {".yaml", ".yml"}:
            action = re.search(
                r"\buses\s*:\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s#]+))", line
            )
            if action:
                target = next(group for group in action.groups() if group is not None)
                if not target.startswith("./") and not target.startswith("docker://"):
                    reference = target.rsplit("@", 1)[-1]
                    if "@" not in target or not re.fullmatch(r"[0-9a-fA-F]{40}", reference):
                        findings.append(_finding(
                            "OPS-ACTION-PIN", "MEDIUM", "Supply Chain Poisoning", relative_path, line_number,
                            "External GitHub Action is not pinned to a full 40-hex commit SHA (candidate).",
                        ))
    return findings


def _docker_instructions(content):
    instructions = []
    pending = ""
    start_line = 1
    for line_number, line in enumerate(content.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        continues = stripped.endswith("\\")
        fragment = stripped[:-1].rstrip() if continues else stripped
        if not pending:
            start_line = line_number
        pending = f"{pending} {fragment}".strip()
        if not continues:
            instruction = re.match(r"^([A-Za-z]+)\s+(.*)$", pending)
            if instruction:
                instructions.append((instruction.group(1).upper(), instruction.group(2), start_line))
            pending = ""
    return instructions


def _docker_findings(content, relative_path):
    stage_users = {}
    # Immutable (state, source line) values; an external base without a known alias
    # cannot prove its effective UID, so absence remains a root candidate.
    current = ("missing", 1)
    current_alias = None
    for instruction, arguments, line_number in _docker_instructions(content):
        if instruction == "FROM":
            alias_match = re.search(r"\s+AS\s+(\S+)\s*$", arguments, re.IGNORECASE)
            base = arguments[:alias_match.start() if alias_match else None].strip().split()
            if base and base[-1].lower() in stage_users:
                current = stage_users[base[-1].lower()]
            else:
                current = ("missing", line_number)
            current_alias = alias_match.group(1).lower() if alias_match else None
            if current_alias:
                stage_users[current_alias] = current
        elif instruction == "USER":
            value = arguments.strip().split(maxsplit=1)[0] if arguments.strip() else ""
            user = value.split(":", 1)[0].lower()
            numeric_user = re.fullmatch(r"\d+", user)
            if user == "root" or (numeric_user and int(user) == 0):
                current = ("root", line_number)
            elif not value or "$" in value:
                current = ("unknown", line_number)
            else:
                current = ("nonroot", line_number)
            if current_alias:
                stage_users[current_alias] = current
    state, line_number = current
    if state == "unknown":
        return [_finding(
            "OPS-DOCKER-USER-UNKNOWN", "MEDIUM", "Docker Privilege", relative_path, line_number,
            "Final-stage USER is unresolved; inspect the effective runtime UID before accepting it.",
        )]
    if state != "nonroot":
        return [_finding(
            "OPS-DOCKER-ROOT", "HIGH", "Docker Privilege", relative_path, line_number,
            "Dockerfile final stage resolves to root or lacks an established non-root USER; inspect the image and base image.",
        )]
    return []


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
                    result.findings.extend(_text_findings(content, relative, path.suffix))
                result.files_scanned += 1
            except (OSError, UnicodeError, SyntaxError) as error:
                result.errors.append({"path": relative, "error": str(error)})

    result.findings.sort(key=lambda finding: (finding["location"], finding["id"], finding["desc"]))
    return result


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
