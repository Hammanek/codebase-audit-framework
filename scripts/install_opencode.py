#!/usr/bin/env python3
"""Transactional core for install-opencode.ps1; no third-party dependencies."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field

SCHEMA_VERSION = 1
REVISION = "2.0.0"
SOURCE_SKILL = ".opencode/skills/codebase-audit"
SOURCE_RULES = (
    "rules/00_global_rules.md",
    "rules/01_core_protocol.md",
    "rules/02_universal_rules.md",
)
ROOT_METADATA = {"AGENTS.md", "README.md", "opencode.json", *SOURCE_RULES}
SOURCE_EXTENSIONS = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)
BEGIN_PREFIX = b"<!-- codebase-audit-framework:begin revision="
END_MARKER = b"<!-- codebase-audit-framework:end -->"
TERMINAL_JOURNAL_STATES = {"COMMITTED", "ROLLED_BACK"}
REPARSE_ATTRIBUTE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_bytes(path):
    return Path(path).read_bytes()


def file_hash(path):
    return sha256(file_bytes(path))


def is_reparse(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if path.is_symlink():
        return True
    return bool(getattr(info, "st_file_attributes", 0) & REPARSE_ATTRIBUTE)


def assert_no_reparse(path):
    """Check the entire existing lexical ancestor chain, unsafely never following it."""
    path = Path(os.path.abspath(os.fspath(path)))
    stack = [path]
    current = path
    while current.parent != current:
        current = current.parent
        stack.append(current)
    for candidate in reversed(stack):
        if is_reparse(candidate):
            raise RuntimeError(f"Reparse point is not allowed in target path: {candidate}")
    if path.is_symlink():
        raise RuntimeError(f"Source or target must not be a symlink: {path}")


def canonical(path):
    path = Path(path)
    assert_no_reparse(path)
    resolved = path.resolve(strict=False)
    assert_no_reparse(resolved)
    return resolved


def contained(root, target, allow_root=False):
    root = Path(os.path.abspath(os.fspath(root)))
    target = Path(os.path.abspath(os.fspath(target)))
    if allow_root and target == root:
        return target
    if not target.is_relative_to(root) or target == root:
        raise RuntimeError(f"Managed path escapes approved root: {target}")
    assert_no_reparse(target)
    return target


def canonical_root(path):
    root = canonical(path)
    if root == root.parent or not root.name:
        raise RuntimeError("ConfigRoot must be a nonempty configuration directory, not a drive root")
    return root


def relative(root, path):
    return Path(path).relative_to(Path(root)).as_posix()


def source_path(root, relative_path):
    if not isinstance(relative_path, str) or any(char in relative_path for char in ("\\", ":", "\0")):
        raise RuntimeError(f"Unsafe manifest source path: {relative_path}")
    path = PurePosixPath(relative_path)
    if path.is_absolute() or ".." in path.parts or relative_path != path.as_posix():
        raise RuntimeError(f"Unsafe manifest source path: {relative_path}")
    return contained(root, root.joinpath(*path.parts))


def read_json(path, label):
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Invalid {label}: {path}: {error}") from error
    if not isinstance(document, dict):
        raise RuntimeError(f"{label} must be a JSON object: {path}")
    return document


def validate_manifest(source_root):
    source_root = canonical(source_root)
    manifest = read_json(source_root / "framework.json", "source manifest")
    if (manifest.get("schema_version"), manifest.get("revision"), manifest.get("source_skill")) != (
        SCHEMA_VERSION, REVISION, SOURCE_SKILL
    ):
        raise RuntimeError("Source manifest schema, revision, or source_skill is unexpected")
    entries = manifest.get("files")
    metadata = manifest.get("repository_metadata")
    if not isinstance(entries, dict) or not entries or not isinstance(metadata, dict):
        raise RuntimeError("Source manifest payload mappings are malformed")
    if set(metadata) != ROOT_METADATA:
        raise RuntimeError("Source manifest root metadata set is unexpected")

    skill_root = canonical(source_root / SOURCE_SKILL)
    remaining = {}
    for name, digest in get_tree_files(skill_root).items():
        remaining[f"{SOURCE_SKILL}/{name}"] = digest
    for rel, expected_hash in entries.items():
        if not isinstance(rel, str) or not rel.startswith(SOURCE_SKILL + "/"):
            raise RuntimeError(f"Manifest file is outside canonical skill: {rel}")
        source_path(source_root, rel)
        if not isinstance(expected_hash, str) or not SOURCE_EXTENSIONS.fullmatch(expected_hash):
            raise RuntimeError(f"Invalid payload SHA-256: {rel}")
        actual_hash = remaining.pop(rel, None)
        if actual_hash is None:
            raise RuntimeError(f"Expected source file is missing or not canonical: {rel}")
        if actual_hash.lower() != expected_hash.lower():
            raise RuntimeError(f"Source payload hash mismatch: {rel}")
    if remaining:
        raise RuntimeError("Unmanifested source files: " + ", ".join(sorted(remaining)))
    for rel, expected_hash in metadata.items():
        path = source_path(source_root, rel)
        if not isinstance(expected_hash, str) or file_hash(path).lower() != expected_hash.lower():
            raise RuntimeError(f"Source metadata hash mismatch: {rel}")
    return source_root, manifest, skill_root


def get_tree_entries(root):
    """Read only names/hashes after rejecting links before descent."""
    files = {}
    directories = set()
    root = Path(root)
    if not root.exists():
        return files, directories
    if not root.is_dir():
        raise RuntimeError(f"Expected a directory: {root}")
    assert_no_reparse(root)

    def visit(directory):
        for entry in sorted(directory.iterdir(), key=lambda item: item.name):
            assert_no_reparse(entry)
            if entry.is_dir():
                directories.add(relative(root, entry))
                visit(entry)
            elif entry.is_file():
                files[relative(root, entry)] = file_hash(entry)
            else:
                raise RuntimeError(f"Unsupported filesystem entry: {entry}")

    visit(root)
    return files, directories


def get_tree_files(root):
    return get_tree_entries(root)[0]


def expected_directories(file_names):
    result = set()
    for name in file_names:
        parent = PurePosixPath(name).parent
        while parent != PurePosixPath("."):
            result.add(parent.as_posix())
            parent = parent.parent
    return result


def byte_indices(data, needle):
    result = []
    offset = 0
    while True:
        found = data.find(needle, offset)
        if found < 0:
            return result
        result.append(found)
        offset = found + len(needle)


def agent_snapshot(agents_path):
    if not agents_path.exists():
        return {
            "exists": False, "raw": None, "marked": False,
            "prefix": b"", "suffix": b"", "span": None, "revision": None,
        }
    assert_no_reparse(agents_path)
    raw = file_bytes(agents_path)
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise RuntimeError("UTF-16 AGENTS is preserved but not editable by this UTF-8 installer")
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise RuntimeError(f"AGENTS is not valid UTF-8; refusing to rewrite it: {error}") from error

    begins = byte_indices(raw, BEGIN_PREFIX)
    ends = byte_indices(raw, END_MARKER)
    if not begins and not ends:
        return {
            "exists": True, "raw": raw, "marked": False,
            "prefix": raw, "suffix": b"", "span": None, "revision": None,
        }
    if len(begins) != 1 or len(ends) != 1 or ends[0] <= begins[0]:
        raise RuntimeError("AGENTS contains malformed or duplicated managed markers")
    begin = begins[0]
    end_line = raw.find(b"\n", begin)
    begin_line_end = len(raw) if end_line < 0 else end_line
    header = raw[begin:begin_line_end].rstrip(b"\r")
    match = re.fullmatch(
        rb"<!-- codebase-audit-framework:begin revision=([A-Za-z0-9._-]+) -->", header
    )
    if not match:
        raise RuntimeError("AGENTS managed header is malformed")
    end_start = ends[0]
    span_end = end_start + len(END_MARKER)
    if raw[span_end:span_end + 2] == b"\r\n":
        span_end += 2
    elif raw[span_end:span_end + 1] in {b"\n", b"\r"}:
        span_end += 1

    span_start = begin
    if begin == 0:
        pass
    elif raw[begin - 1:begin] in {b"\n", b"\r"}:
        # The preceding newline already terminates the baseline and is not ours.
        pass
    elif raw[begin - 2:begin] == b"\r\n":
        span_start = begin - 2
    else:
        raise RuntimeError("AGENTS managed marker has no own newline boundary")
    return {
        "exists": True, "raw": raw, "marked": True,
        "prefix": raw[:span_start], "suffix": raw[span_end:],
        "span": raw[span_start:span_end], "revision": match.group(1).decode("ascii"),
    }


def read_state(config_root, manifest):
    state_path = config_root / ".codebase-audit-framework" / "state.json"
    if not state_path.is_file():
        return None
    state = read_json(state_path, "installer state")
    if state.get("schema_version") != SCHEMA_VERSION or state.get("revision") != REVISION:
        raise RuntimeError("Installer state schema or revision is unexpected")
    if state.get("status") not in {"INSTALLED", "UNINSTALLED"}:
        raise RuntimeError("Installer state has unknown status")
    if state.get("status") == "INSTALLED":
        installed = state.get("installed_manifest")
        baseline_existed = state.get("agents_existing_before")
        if not isinstance(installed, dict) or not installed or not isinstance(baseline_existed, bool):
            raise RuntimeError("Installed state is missing ownership metadata")
        seen_targets = set()
        skill_root = config_root / "skills" / "codebase-audit"
        for rel, value in installed.items():
            if not isinstance(rel, str) or not isinstance(value, str) or not SOURCE_EXTENSIONS.fullmatch(value):
                raise RuntimeError("Installed ownership hash/path is invalid")
            target = source_path(skill_root, rel)
            target_key = os.path.normcase(os.path.abspath(target))
            if target_key in seen_targets:
                raise RuntimeError(f"Installed ownership contains a canonical path alias: {rel}")
            seen_targets.add(target_key)
        for name in ("agents_prefix_hash", "agents_suffix_hash", "agents_span_hash", "agents_current_hash"):
            if not isinstance(state.get(name), str) or not SOURCE_EXTENSIONS.fullmatch(state[name]):
                raise RuntimeError(f"AGENTS ownership field is invalid: {name}")
    state["raw"] = file_bytes(state_path)
    return state


def check_unfinished_transactions(config_root):
    state_root = config_root / ".codebase-audit-framework"
    if not state_root.exists():
        return
    assert_no_reparse(state_root)
    transactions = state_root / "transactions"
    if not transactions.exists():
        return
    for path in sorted(transactions.iterdir()):
        assert_no_reparse(path)
        if path.suffix != ".json":
            continue
        journal = read_json(path, "transaction journal")
        if journal.get("status") not in TERMINAL_JOURNAL_STATES:
            raise RuntimeError(f"Unfinished transaction requires manual reconciliation: {path}")


def rule_block(source_root, revision, prefix, suffix):
    lines = [
        f"<!-- codebase-audit-framework:begin revision={revision} -->",
        "## Codebase Audit Framework - managed global instructions",
        "",
        "Invoke `@codebase-audit` for read-only audit, scoped evidence and report-first remediation.",
        "",
        f"Framework revision: {revision}",
        "",
    ]
    for rule_path in SOURCE_RULES:
        text = (source_root / rule_path).read_text(encoding="utf-8")
        if text.endswith("\r\n"):
            text = text[:-2]
        elif text.endswith(("\n", "\r")):
            text = text[:-1]
        lines.extend([f"## Managed source: {rule_path}", "", text, ""])
    lines.append(END_MARKER.decode("ascii"))
    prefix_ending = "\r\n" if b"\r\n" in prefix + suffix else "\n"
    separator = "" if not prefix or prefix.endswith((b"\n", b"\r")) else prefix_ending
    return (separator + prefix_ending.join(lines) + prefix_ending).encode("utf-8")


def validate_pending_config(config_root):
    config_root = canonical_root(config_root)
    if config_root.exists() and not config_root.is_dir():
        raise RuntimeError(f"ConfigRoot is not a directory: {config_root}")
    for target in (
        config_root / "AGENTS.md", config_root / "skills" / "codebase-audit",
        config_root / ".codebase-audit-framework",
    ):
        contained(config_root, target)
    return config_root


def agent_baseline_paths(config_root):
    base = contained(config_root, config_root / ".codebase-audit-framework" / "agents-base")
    return base / "prefix.bin", base / "suffix.bin"


def load_state_baseline(config_root, state):
    prefix_path, suffix_path = agent_baseline_paths(config_root)
    try:
        prefix = file_bytes(prefix_path)
        suffix = file_bytes(suffix_path)
    except OSError as error:
        raise RuntimeError("Cannot safely recover AGENTS baseline: saved baseline is unavailable") from error
    if sha256(prefix).lower() != state["agents_prefix_hash"].lower() or sha256(suffix).lower() != state["agents_suffix_hash"].lower():
        raise RuntimeError("Saved AGENTS baseline does not match ownership metadata")
    return prefix, suffix


def state_agent_parts(config_root, state):
    prefix, suffix = load_state_baseline(config_root, state)
    snapshot = agent_snapshot(config_root / "AGENTS.md")
    if not snapshot["marked"]:
        return prefix, suffix, None
    raw = snapshot["raw"]
    if not raw.startswith(prefix) or (suffix and not raw.endswith(suffix)):
        raise RuntimeError("Unrelated AGENTS prefix or suffix changed after installation")
    span = raw[len(prefix):len(raw) - len(suffix) if suffix else len(raw)]
    return prefix, suffix, span


@dataclass
class FileOperation:
    path: Path
    source: Path | None
    before: bytes | None
    after: bytes | None
    action: str


@dataclass
class Plan:
    config_root: Path
    source_root: Path
    manifest: dict
    state: dict | None
    operations: list = field(default_factory=list)
    agents_path: Path | None = None
    agents_before: bytes | None = None
    agents_after: bytes | None = None
    baseline_prefix: bytes = b""
    baseline_suffix: bytes = b""
    baseline_existing: bool = False
    uninstall: bool = False
    skill_root_existed: bool = False
    state_before: bytes | None = None
    baseline_before: tuple = (None, None)
    skill_directories: set = field(default_factory=set)

    @property
    def noop(self):
        return not self.operations and self.agents_before == self.agents_after


def complete_install_plan(source_root, config_root, manifest, state):
    skill_root = config_root / "skills" / "codebase-audit"
    actual, actual_directories = get_tree_entries(skill_root) if skill_root.exists() else ({}, set())
    if skill_root.exists() and state is None:
        raise RuntimeError("Refusing to adopt an unmanaged skill directory")
    if skill_root.exists() and state is not None and state["status"] == "UNINSTALLED":
        raise RuntimeError("UNINSTALLED state has residual managed skill artifacts")
    installed = state if state and state["status"] == "INSTALLED" else None
    old = installed.get("installed_manifest", {}) if installed else {}
    expected_new = {
        name: {"path": source_path(source_root, name), "declared": manifest["files"][name]}
        for name in manifest["files"]
    }
    new_by_relative = {
        PurePosixPath(name).relative_to(SOURCE_SKILL).as_posix(): info
        for name, info in expected_new.items()
    }
    allowed_directories = expected_directories(set(old) | set(new_by_relative))
    for name in actual_directories - allowed_directories:
        raise RuntimeError(f"Unexpected extra directory in managed skill: {name}")
    for name in actual:
        if name not in old:
            raise RuntimeError(f"Unexpected extra file in managed skill: {name}")
        if actual[name].lower() != old[name].lower():
            raise RuntimeError(f"Modified or modified-stale file in managed skill: {name}")

    plan = Plan(config_root, source_root, manifest, state)
    plan.skill_directories = allowed_directories
    plan.baseline_existing = installed["agents_existing_before"] if installed else False
    for name, info in old.items():
        if name not in new_by_relative:
            target = contained(config_root, skill_root.joinpath(*PurePosixPath(name).parts))
            before = file_bytes(target) if target.exists() else None
            if before is not None and sha256(before).lower() != info.lower():
                raise RuntimeError(f"Modified stale managed file: {name}")
            if before is not None:
                plan.operations.append(FileOperation(target, None, before, None, "delete-expected-stale"))

    for name, info in new_by_relative.items():
        target = contained(config_root, skill_root.joinpath(*PurePosixPath(name).parts))
        before = file_bytes(target) if target.exists() else None
        expected_bytes = file_bytes(info["path"])
        if before is not None and sha256(before).lower() != old[name].lower():
            raise RuntimeError(f"Managed file changed since installation: {name}")
        if before == expected_bytes:
            continue
        action = "repair-managed-file" if installed and before is None else "install-or-update-skill-file"
        plan.operations.append(FileOperation(target, info["path"], before, expected_bytes, action))

    agents_path = config_root / "AGENTS.md"
    snapshot = agent_snapshot(agents_path)
    if snapshot["marked"] and state is None:
        raise RuntimeError("Managed AGENTS block exists without matching installed state")
    if snapshot["marked"] and state is not None and state["status"] == "UNINSTALLED":
        raise RuntimeError("UNINSTALLED state still has a managed AGENTS block")

    if installed:
        if snapshot["marked"]:
            prefix, suffix, span = state_agent_parts(config_root, installed)
            if sha256(prefix).lower() != installed["agents_prefix_hash"].lower() or sha256(suffix).lower() != installed["agents_suffix_hash"].lower():
                raise RuntimeError("Unrelated AGENTS prefix or suffix changed after installation")
            if sha256(span).lower() != installed["agents_span_hash"].lower():
                raise RuntimeError("Managed AGENTS block was modified")
            if sha256(snapshot["raw"]).lower() != installed["agents_current_hash"].lower():
                raise RuntimeError("AGENTS file differs from installed ownership evidence")
        else:
            prefix, suffix = load_state_baseline(config_root, installed)
            if snapshot["exists"]:
                if snapshot["raw"] != prefix + suffix:
                    raise RuntimeError("AGENTS without managed block differs from saved baseline")
                if not installed["agents_existing_before"]:
                    raise RuntimeError("AGENTS existence changed after managed installation")
    else:
        prefix, suffix = snapshot["prefix"], snapshot["suffix"]
        plan.baseline_existing = snapshot["exists"]

    plan.agents_path = agents_path
    plan.agents_before = snapshot["raw"]
    plan.baseline_prefix, plan.baseline_suffix = prefix, suffix
    span = rule_block(source_root, REVISION, prefix, suffix)
    plan.agents_after = prefix + span + suffix
    plan.skill_root_existed = skill_root.exists()
    return plan


def uninstall_plan(config_root, manifest, state):
    skill_root = config_root / "skills" / "codebase-audit"
    snapshot = agent_snapshot(config_root / "AGENTS.md")
    if state is None:
        if skill_root.exists() or snapshot["marked"]:
            raise RuntimeError("Managed-looking artifacts remain without valid installed state")
        return Plan(config_root, config_root, manifest, None, uninstall=True)
    if state["status"] == "UNINSTALLED":
        if skill_root.exists() or snapshot["marked"]:
            raise RuntimeError("UNINSTALLED state has residual artifacts or block")
        return Plan(config_root, config_root, manifest, state, uninstall=True)

    actual, actual_directories = get_tree_entries(skill_root) if skill_root.exists() else ({}, set())
    old = state["installed_manifest"]
    for name in actual_directories - expected_directories(old):
        raise RuntimeError(f"Extra skill directory blocks uninstall: {name}")
    for name in actual:
        if name not in old:
            raise RuntimeError(f"Extra skill file blocks uninstall: {name}")
        if actual[name].lower() != old[name].lower():
            raise RuntimeError(f"Modified skill file blocks uninstall: {name}")
    for name in old:
        target = contained(config_root, skill_root.joinpath(*PurePosixPath(name).parts))
        if not target.is_file():
            raise RuntimeError(f"Missing skill file blocks uninstall: {name}")
    if not snapshot["marked"]:
        raise RuntimeError("Missing managed AGENTS block blocks uninstall")
    prefix, suffix, span = state_agent_parts(config_root, state)
    if sha256(prefix).lower() != state["agents_prefix_hash"].lower() or sha256(suffix).lower() != state["agents_suffix_hash"].lower():
        raise RuntimeError("Unrelated AGENTS changed; refusing partial uninstall")
    if sha256(span).lower() != state["agents_span_hash"].lower() or sha256(snapshot["raw"]).lower() != state["agents_current_hash"].lower():
        raise RuntimeError("Managed AGENTS changed; refusing partial uninstall")

    plan = Plan(config_root, config_root, manifest, state, uninstall=True)
    plan.skill_directories = expected_directories(old)
    plan.agents_path = config_root / "AGENTS.md"
    plan.agents_before = snapshot["raw"]
    plan.agents_after = prefix + suffix if state["agents_existing_before"] else None
    plan.baseline_prefix, plan.baseline_suffix = prefix, suffix
    for name in old:
        target = contained(config_root, skill_root.joinpath(*PurePosixPath(name).parts))
        plan.operations.append(FileOperation(target, None, file_bytes(target), None, "uninstall-owned-file"))
    plan.skill_root_existed = skill_root.exists()
    return plan


def build_plan(source_root, config_root, uninstall):
    source_root, manifest, _ = validate_manifest(source_root)
    config_root = validate_pending_config(config_root)
    check_unfinished_transactions(config_root)
    state = read_state(config_root, manifest)
    if uninstall:
        plan = uninstall_plan(config_root, manifest, state)
    else:
        plan = complete_install_plan(source_root, config_root, manifest, state)
    plan.state_before = state["raw"] if state is not None else None
    plan.baseline_before = tuple(
        file_bytes(contained(config_root, path)) if path.exists() else None
        for path in agent_baseline_paths(config_root)
    )
    return plan


def show_preview(plan):
    print("PREVIEW ONLY - no files will be modified (pass -Apply for Apply phase)")
    print("Mode: " + ("uninstall" if plan.uninstall else "install/update"))
    if plan.noop:
        print("No managed payload or AGENTS changes are necessary")
        return
    for operation in plan.operations:
        print(f"{operation.action}: {relative(plan.config_root, operation.path)}")
    if plan.agents_before != plan.agents_after:
        print("managed-block: AGENTS.md (unmanaged bytes preserved)")


def json_bytes(document):
    return (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


class Transaction:
    def __init__(self, plan, args):
        self.plan = plan
        self.args = args
        self.config_root = plan.config_root
        self.state_root = self.config_root / ".codebase-audit-framework"
        self.transaction_id = uuid.uuid4().hex + "-" + uuid.uuid4().hex[:8]
        self.journal_path = self.state_root / "transactions" / f"{self.transaction_id}.json"
        self.backup_root = self.state_root / "backups" / self.transaction_id
        self.staging_root = self.state_root / "staging" / self.transaction_id
        self.created_directories = []
        self.stage_counter = 0
        self.write_count = 0
        self.entries = []
        self.current_journal = None
        self.rollback_hook_used = False
        self.rollback_delete_hook_used = False

    def stage(self, data):
        self.stage_counter += 1
        path = self.staging_root / f"{self.stage_counter}.bin"
        contained(self.config_root, path)
        self._directories(self.staging_root)
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if sha256(file_bytes(path)) != sha256(data) or is_reparse(path):
            raise RuntimeError(f"Staged payload failed integrity verification: {path}")
        return path

    def _directories(self, directory):
        contained(self.config_root, directory, allow_root=True)
        directory = Path(directory)
        missing = []
        current = directory
        while not current.exists():
            if current == current.parent or not current.is_relative_to(self.config_root):
                raise RuntimeError(f"Refusing to create directory outside managed root: {current}")
            missing.append(current)
            current = current.parent
        assert_no_reparse(directory)
        for item in reversed(missing):
            contained(self.config_root, item, allow_root=True)
            assert_no_reparse(item)
            item.mkdir()
            self.created_directories.append(item)
        if not directory.is_dir():
            raise RuntimeError(f"Directory could not be created: {directory}")

    def prepare(self):
        for directory in (
            self.state_root, self.backup_root, self.staging_root, self.journal_path.parent
        ):
            self._directories(directory)
        self.current_journal = {
            "schema_version": SCHEMA_VERSION,
            "revision": REVISION,
            "transaction": self.transaction_id,
            "status": "PREPARED",
            "operations": [],
        }
        self._write(self.journal_path, None, json_bytes(self.current_journal), "journal", record=True)

    def _source_cell(self):
        return self.current_journal.get("operations", [])

    def _record(self, target, before, after, action):
        backup = self.backup_root / f"{len(self.entries)}.bin"
        self._directories(backup.parent)
        if before is not None:
            with backup.open("xb") as handle:
                handle.write(before)
                handle.flush()
                os.fsync(handle.fileno())
            if sha256(file_bytes(backup)) != sha256(before) or is_reparse(backup):
                raise RuntimeError(f"Backup failed integrity verification: {target}")
        entry = {
            "target": target, "before": before, "after": after,
            "backup": backup if before is not None else None,
            "index": len(self.entries),
        }
        self.entries.append(entry)
        self.current_journal["operations"] = self._source_cell() + [{
            "path": relative(self.config_root, target),
            "action": action,
            "before_hash": sha256(before) if before is not None else None,
            "after_hash": sha256(after) if after is not None else None,
            "backup": relative(self.config_root, backup) if before is not None else None,
        }]
        return entry

    def _read_expected(self, path, before):
        contained(self.config_root, path)
        if before is None:
            if path.exists():
                raise RuntimeError(f"Target appeared after approval; refusing to overwrite it: {path}")
            return
        if not path.is_file():
            raise RuntimeError(f"Expected managed target is unavailable: {path}")
        if file_bytes(path) != before:
            raise RuntimeError(f"Target changed after plan verification; refusing to overwrite: {path}")

    def _open_guarded_target(self, target):
        if os.name != "nt":
            return target.open("rb")
        import ctypes
        from ctypes import wintypes
        import msvcrt

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create_file = kernel32.CreateFileW
        create_file.argtypes = (
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        )
        create_file.restype = wintypes.HANDLE
        raw_handle = create_file(
            os.fspath(target), 0x80000000, 0x00000001 | 0x00000004,
            None, 3, 0x80, None,
        )
        if raw_handle == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            descriptor = msvcrt.open_osfhandle(raw_handle, os.O_RDONLY)
        except BaseException:
            kernel32.CloseHandle(raw_handle)
            raise
        try:
            return os.fdopen(descriptor, "rb")
        except BaseException:
            os.close(descriptor)
            raise

    def _verify_open_target(self, handle, target, expected):
        target = contained(self.config_root, target)
        if not target.is_file() or not os.path.samestat(os.fstat(handle.fileno()), target.stat()):
            raise RuntimeError(f"Target identity changed after locking: {target}")
        handle.seek(0)
        if handle.read() != expected:
            raise RuntimeError(f"Locked target changed before replace; preserving current content: {target}")

    @contextmanager
    def _locked_target(self, target, expected):
        target = contained(self.config_root, target)
        handle = self._open_guarded_target(target)
        locked = False
        platform_lock = None
        lock_length = max(len(expected), 1)
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, lock_length)
                platform_lock = "msvcrt"
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                platform_lock = "fcntl"
            locked = True
            self._verify_open_target(handle, target, expected)
            yield handle
        finally:
            primary_failure = sys.exc_info()[0] is not None
            cleanup_error = None
            if locked:
                try:
                    handle.seek(0)
                    if platform_lock == "msvcrt":
                        import msvcrt
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, lock_length)
                    else:
                        import fcntl
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                except Exception as error:
                    cleanup_error = error
            try:
                handle.close()
            except Exception as error:
                if cleanup_error is None:
                    cleanup_error = error
            if cleanup_error is not None and not primary_failure:
                raise cleanup_error

    def _test_locked_agents_write(self, target):
        if not self.args.test_modify_agents_during_locked_read or target != self.plan.agents_path:
            return
        try:
            with target.open("ab") as later:
                later.write(b"\nLATER-WRITE-AFTER-EXPECTED-READ\n")
        except OSError as error:
            print(f"TEST-HOOK: after-expected-read blocked concurrent writer: {type(error).__name__}")
            raise RuntimeError("Concurrent writer was blocked during locked verification") from error
        print("TEST-HOOK: after-expected-read concurrent writer changed target")
        if not self.args.test_continue_after_locked_read_write:
            raise RuntimeError("Concurrent writer changed target during locked verification")

    def _replace_staged(self, target, staged):
        if os.name != "nt":
            os.replace(staged, target)
            return
        import ctypes
        from ctypes import wintypes

        replace_file = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
        replace_file.argtypes = (
            wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
            wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID,
        )
        replace_file.restype = wintypes.BOOL
        if not replace_file(os.fspath(target), os.fspath(staged), None, 0, None, None):
            raise ctypes.WinError(ctypes.get_last_error())

    def _atomic_replace(self, target, expected, staged):
        with self._locked_target(target, expected) as handle:
            self._test_locked_agents_write(target)
            self._verify_open_target(handle, target, expected)
            self._replace_staged(target, staged)
            assert_no_reparse(target)

    def _write(self, target, before, data, action, record=True):
        self._read_expected(target, before)
        entry = self._record(target, before, data, action) if record else None
        staged = self.stage(data)
        # Revalidate path+ancestor and expected bytes after staging, not just once during planning.
        self._read_expected(target, before)
        self._directories(target.parent)
        if before is None:
            # Exclusive create-new: never replace a newly appeared user file.
            with staged.open("rb") as source, target.open("xb") as destination:
                destination.write(source.read())
                destination.flush()
                os.fsync(destination.fileno())
        else:
            self._atomic_replace(target, before, staged)
        if not target.is_file() or file_bytes(target) != data:
            raise RuntimeError(f"Committed file failed hash verification: {target}")
        if record and action not in {"journal", "final-journal"}:
            self.write_count += 1
        return entry

    def _delete(self, target, before, action):
        if before is None:
            raise RuntimeError("Delete operation lacks an expected previous identity")
        self._read_expected(target, before)
        self._record(target, before, None, action)
        self._read_expected(target, before)
        with self._locked_target(target, before) as handle:
            if self.args.test_modify_payload_during_delete and target.name == "SKILL.md":
                try:
                    with target.open("ab") as later:
                        later.write(b"\nLATER-WRITE-BEFORE-DELETE\n")
                except OSError as error:
                    print(f"TEST-HOOK: blocked concurrent delete writer: {type(error).__name__}")
                    raise RuntimeError("Concurrent writer was blocked during locked delete verification") from error
                print("TEST-HOOK: payload changed immediately before delete")
            self._verify_open_target(handle, target, before)
            target.unlink()
        if target.exists():
            raise RuntimeError(f"Could not delete verified managed file: {target}")
        self.write_count += 1

    def _journal(self, status):
        self.current_journal["status"] = status
        self._write(
            self.journal_path, file_bytes(self.journal_path), json_bytes(self.current_journal),
            "journal", record=True,
        )

    def inject(self, phase):
        expected = self.args.test_failure_after_writes
        applies = (
            (phase == "FileCommit" and self.args.test_failure_phase == "FileCommit" and self.write_count == expected)
            or (phase != "FileCommit" and self.args.test_failure_phase == phase)
        )
        if expected >= 0 and applies:
            print(f"TEST-HOOK: phase={phase}, writes={self.write_count}")
            raise RuntimeError(f"Injected failure at {phase}")

    def state_document(self):
        base_prefix, base_suffix = self.plan.baseline_prefix, self.plan.baseline_suffix
        installed = {
            PurePosixPath(name).relative_to(SOURCE_SKILL).as_posix(): expected_hash
            for name, expected_hash in self.plan.manifest["files"].items()
        }
        if self.plan.uninstall:
            agent_hash = sha256(base_prefix + base_suffix) if self.plan.agents_after is not None else None
            status = "UNINSTALLED"
            span_hash = None
        else:
            agent_hash = sha256(self.plan.agents_after)
            status = "INSTALLED"
            span = self.plan.agents_after[len(base_prefix):len(self.plan.agents_after) - len(base_suffix) if base_suffix else len(self.plan.agents_after)]
            span_hash = sha256(span)
        return {
            "schema_version": SCHEMA_VERSION,
            "revision": REVISION,
            "status": status,
            "installed_manifest": installed,
            "agents_prefix_hash": sha256(base_prefix),
            "agents_suffix_hash": sha256(base_suffix),
            "agents_existing_before": self.plan.baseline_existing,
            "agents_span_hash": span_hash,
            "agents_current_hash": agent_hash,
            "last_transaction": self.transaction_id,
        }

    def create_backup_reparse_if_requested(self):
        if not self.args.test_create_reparse_after_plan:
            return
        if os.name != "nt":
            raise RuntimeError("REPARSE_FIXTURE_UNSUPPORTED: local junction fixtures require Windows")
        backup_link = self.state_root / "backups"
        outside = Path(self.args.test_root) / "outside-sentinel"
        outside.mkdir(exist_ok=True)
        entries = list(backup_link.iterdir())
        if entries != [self.backup_root] or list(self.backup_root.iterdir()):
            raise RuntimeError("Reparse fixture requires a fresh unique backup transaction")
        self.backup_root.rmdir()
        backup_link.rmdir()
        completed = subprocess.run(
            ["cmd.exe", "/d", "/s", "/c", "mklink", "/J", str(backup_link), str(outside)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10,
        )
        if completed.returncode != 0:
            raise RuntimeError("REPARSE_FIXTURE_UNSUPPORTED: " + (completed.stderr or completed.stdout).strip())
        print("TEST-HOOK: reparse created between plan and commit")
        self._directories(backup_link)

    def commit_files(self):
        self.create_backup_reparse_if_requested()
        if self.args.test_modify_state_after_plan:
            with (self.state_root / "state.json").open("ab") as handle:
                handle.write(b"\nLATE-STATE-CHANGE\n")
            print("TEST-HOOK: modified state between plan and commit")
        if self.args.test_modify_baseline_after_plan:
            with agent_baseline_paths(self.config_root)[0].open("ab") as handle:
                handle.write(b"\nLATE-BASELINE-CHANGE\n")
            print("TEST-HOOK: modified baseline between plan and commit")
        if self.args.test_create_unexpected_directory_after_plan:
            late = self.config_root / "skills" / "codebase-audit" / "references" / "late-empty"
            late.mkdir(parents=True, exist_ok=True)
            print("TEST-HOOK: unexpected empty directory created between plan and prune")
        for operation in self.plan.operations:
            if operation.source is not None:
                source_rel = relative(self.plan.source_root, operation.source)
                if file_hash(operation.source).lower() != self.plan.manifest["files"][source_rel].lower():
                    raise RuntimeError(f"Source changed after planning: {source_rel}")
            self._read_expected(operation.path, operation.before)
            if operation.after is None:
                self._delete(operation.path, operation.before, operation.action)
            else:
                self._write(operation.path, operation.before, operation.after, operation.action)
            self.inject("FileCommit")

        if self.args.test_modify_agents_after_plan and self.plan.agents_path is not None:
            with self.plan.agents_path.open("ab") as handle:
                handle.write(b"\nTEST-SENTINEL-AFTER-PLAN\n")
            print("TEST-HOOK: modified AGENTS between plan and commit")

        if self.plan.agents_path is not None and self.plan.agents_after is not None:
            root = contained(self.config_root, self.plan.agents_path)
            self._write(root, self.plan.agents_before, self.plan.agents_after, "managed-agents-block")
        elif self.plan.uninstall and self.plan.agents_before is not None:
            self._delete(self.plan.agents_path, self.plan.agents_before, "remove-generated-agents")

        if not self.plan.uninstall:
            for path, previous, contents in zip(
                agent_baseline_paths(self.config_root), self.plan.baseline_before,
                (self.plan.baseline_prefix, self.plan.baseline_suffix),
            ):
                self._write(path, previous, contents, "preserved-unmanaged-agents-baseline")
            self._prune(self.plan.skill_directories, self.config_root / "skills" / "codebase-audit")
        else:
            self._prune(self.plan.skill_directories, self.config_root / "skills" / "codebase-audit", remove_root=True)
        self._journal("FILES_COMMITTED")
        self.inject("AfterFiles")

        state_path = self.state_root / "state.json"
        self._write(state_path, self.plan.state_before, json_bytes(self.state_document()), "state-commit")
        self.inject("StateCommit")
        self.current_journal["last_transaction"] = self.transaction_id
        self._journal("COMMITTED")

    def _prune(self, allowed_directories, root, remove_root=False):
        root = Path(root)
        if not root.exists():
            return
        contained(self.config_root, root)
        for directory, _, _ in os.walk(root, topdown=False, followlinks=False):
            path = Path(directory)
            assert_no_reparse(path)
            if path != root and path.relative_to(root).as_posix() not in allowed_directories:
                raise RuntimeError(f"Unexpected directory appeared during transaction; preserving it: {path}")
            if path == root and not remove_root:
                continue
            try:
                path.rmdir()
            except OSError as error:
                if getattr(error, "winerror", None) not in {145, 1392} and getattr(error, "errno", None) not in {39, 66}:
                    raise

    def _test_rollback_created_write(self, target):
        if not self.args.test_modify_rollback_create_during_delete or self.rollback_delete_hook_used:
            return
        self.rollback_delete_hook_used = True
        print(f"TEST-HOOK: rollback-created-delete target={target.name}")
        try:
            with target.open("ab") as later:
                later.write(b"\nLATER-WRITE-DURING-ROLLBACK-DELETE\n")
        except OSError as error:
            print(f"TEST-HOOK: blocked rollback-created-file writer: {type(error).__name__}")
            raise RuntimeError("Concurrent writer was blocked during rollback delete verification") from error
        print("TEST-HOOK: rollback-created file changed after verification")

    def _restore(self, entry):
        target, before, after = entry["target"], entry["before"], entry["after"]
        if before is None and not target.exists():
            return
        if before is not None and target.is_file() and file_bytes(target) == before:
            return
        if self.args.test_fail_rollback and not self.rollback_hook_used:
            self.rollback_hook_used = True
            if target.exists():
                with target.open("ab") as handle:
                    handle.write(b"LATER-USER-CONTENT")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"LATER-USER-CONTENT")
            print("TEST-HOOK: rollback conflict sentinel written")
        current = file_bytes(target) if target.is_file() else None
        allowed_original = before is None and current is None or before is not None and current == before
        allowed_new = after is None and current is None or after is not None and current == after
        if not (allowed_original or allowed_new):
            raise RuntimeError(f"Rollback conflict, later content preserved: {target}")
        if before is None:
            if target.exists():
                with self._locked_target(target, after) as handle:
                    self._test_rollback_created_write(target)
                    self._verify_open_target(handle, target, after)
                    target.unlink()
            return
        self._directories(target.parent)
        if target.exists():
            self._atomic_replace(target, after, self.stage(before))
        else:
            with target.open("xb") as handle:
                handle.write(before)
                handle.flush()
                os.fsync(handle.fileno())
        if file_bytes(target) != before:
            raise RuntimeError(f"Restored file failed verification: {target}")

    def finish_failed_history(self, status, error):
        document = dict(self.current_journal)
        document["status"] = status
        document["error"] = str(error)
        expected = file_bytes(self.journal_path) if self.journal_path.exists() else None
        self._write(self.journal_path, expected, json_bytes(document), "rollback-journal", record=False)

    def rollback(self, error):
        conflicts = []
        for entry in reversed(self.entries):
            try:
                self._restore(entry)
            except (OSError, RuntimeError) as restore_error:
                conflicts.append(f"{entry['target']}: {restore_error}")
        if not self.plan.skill_root_existed:
            try:
                self._prune(self.plan.skill_directories, self.config_root / "skills" / "codebase-audit", remove_root=True)
            except (OSError, RuntimeError) as cleanup_error:
                conflicts.append(str(cleanup_error))
        preserved_audit = {
            self.state_root, self.state_root / "backups", self.state_root / "transactions"
        }
        for directory in sorted(self.created_directories, key=lambda item: len(item.parts), reverse=True):
            if directory in preserved_audit:
                continue
            try:
                if directory.exists() and not any(directory.iterdir()):
                    directory.rmdir()
            except OSError as error:
                conflicts.append(str(error))
        if conflicts:
            conflict_error = RuntimeError("; ".join(conflicts))
            try:
                self.finish_failed_history("ROLLBACK_CONFLICT", conflict_error)
            except (OSError, RuntimeError):
                # Original incomplete journal remains fail-closed evidence.
                pass
            raise RuntimeError(str(error) + "; rollback conflicts: " + str(conflict_error)) from error
        self.finish_failed_history("ROLLED_BACK", error)
        raise error


def apply_plan(plan, args):
    if plan.noop:
        print("No managed payload, AGENTS or state changes are necessary; no new transaction")
        return
    transaction = None
    try:
        transaction = Transaction(plan, args)
        transaction.prepare()
        transaction.commit_files()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as error:
        if transaction is None or not transaction.journal_path.exists():
            raise
        transaction.rollback(error)
    for operation in plan.operations:
        print(f"{operation.action}: {relative(plan.config_root, operation.path)}")
    if plan.agents_before != plan.agents_after:
        print("managed-block: AGENTS.md (unmanaged bytes preserved)")
    print(
        "[OK] " + ("Uninstalled" if plan.uninstall else "Installed")
        + f" revision {REVISION}; transaction {transaction.transaction_id} committed"
    )


def test_hooks_allowed(args, config_root):
    requested = (
        args.test_failure_after_writes >= 0
        or args.test_failure_phase != "FileCommit"
        or args.test_modify_agents_after_plan
        or args.test_modify_agents_during_locked_read
        or args.test_continue_after_locked_read_write
        or args.test_modify_payload_during_delete
        or args.test_modify_state_after_plan
        or args.test_modify_baseline_after_plan
        or args.test_modify_rollback_create_during_delete
        or args.test_create_unexpected_directory_after_plan
        or args.test_fail_rollback or args.test_create_reparse_after_plan
    )
    if not requested:
        return
    if not args.test_root:
        raise RuntimeError("Test hooks require an explicit guarded TestRoot")
    test_root = canonical_root(args.test_root)
    test_parent = canonical_root(tempfile.gettempdir())
    if not test_root.is_relative_to(test_parent) or test_root == test_parent:
        raise RuntimeError("TestRoot must be under the system temporary directory")
    if not test_root.name.startswith("caf-installer-test-"):
        raise RuntimeError("TestRoot must start with caf-installer-test-")
    if not config_root.is_relative_to(test_root) or config_root == test_root:
        raise RuntimeError("ConfigRoot must be strictly inside the guarded TestRoot")


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-root", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--what-if", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--test-failure-after-writes", type=int, default=-1)
    parser.add_argument("--test-failure-phase", choices=("FileCommit", "AfterFiles", "StateCommit"), default="FileCommit")
    parser.add_argument("--test-modify-agents-after-plan", action="store_true")
    parser.add_argument("--test-modify-agents-during-locked-read", action="store_true")
    parser.add_argument("--test-continue-after-locked-read-write", action="store_true")
    parser.add_argument("--test-modify-payload-during-delete", action="store_true")
    parser.add_argument("--test-modify-state-after-plan", action="store_true")
    parser.add_argument("--test-modify-baseline-after-plan", action="store_true")
    parser.add_argument("--test-modify-rollback-create-during-delete", action="store_true")
    parser.add_argument("--test-create-unexpected-directory-after-plan", action="store_true")
    parser.add_argument("--test-fail-rollback", action="store_true")
    parser.add_argument("--test-create-reparse-after-plan", action="store_true")
    parser.add_argument("--test-root", default="")
    args = parser.parse_args(argv)
    if args.apply and args.what_if:
        parser.error("--apply and --what-if cannot be combined; uninstall also requires explicit Apply")
    if args.test_failure_after_writes < -1:
        parser.error("--test-failure-after-writes must be -1 or nonnegative")
    return args


def main(argv=None):
    args = parse_arguments(argv)
    try:
        config_root = canonical_root(args.config_root)
        test_hooks_allowed(args, config_root)
        source_root = Path(__file__).resolve().parent.parent
        plan = build_plan(source_root, config_root, args.uninstall)
        if not args.apply or args.what_if:
            show_preview(plan)
            return 0
        apply_plan(plan, args)
        return 0
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
