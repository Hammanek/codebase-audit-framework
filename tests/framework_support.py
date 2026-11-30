import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath

SCHEMA_VERSION = 1
REVISION = "2.0.0"
SOURCE_SKILL = ".opencode/skills/codebase-audit"
ROOT_METADATA = {
    "AGENTS.md",
    "README.md",
    "opencode.json",
    "rules/00_global_rules.md",
    "rules/01_core_protocol.md",
    "rules/02_universal_rules.md",
}
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def repo_root():
    return Path(__file__).resolve().parents[1]


def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_manifest(root):
    return json.loads((Path(root) / "framework.json").read_text(encoding="utf-8"))


def _is_owned_path(relative):
    path = PurePosixPath(relative)
    return (
        not path.is_absolute()
        and ".." not in path.parts
        and relative == path.as_posix()
        and relative.startswith(SOURCE_SKILL + "/")
        and relative != SOURCE_SKILL + "/"
    )


def _source_hashes(root):
    root = Path(root)
    skill = root / SOURCE_SKILL
    if not skill.is_dir():
        raise ValueError(f"Missing source skill: {skill}")
    files = {}
    for path in sorted(skill.rglob("*")):
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            if not _is_owned_path(relative):
                raise ValueError(f"Unsafe source path: {relative}")
            files[relative] = hash_file(path)
    if not files:
        raise ValueError("Source skill has no files")
    metadata = {}
    for name in sorted(ROOT_METADATA):
        path = root / name
        if not path.is_file():
            raise ValueError(f"Missing root metadata file: {name}")
        metadata[name] = hash_file(path)
    return {"files": files, "repository_metadata": metadata}


def build_manifest(root):
    document = {
        "schema_version": SCHEMA_VERSION,
        "revision": REVISION,
        "source_skill": SOURCE_SKILL,
    }
    document.update(_source_hashes(root))
    return document


def write_manifest(root):
    document = build_manifest(root)
    target = Path(root) / "framework.json"
    encoded = (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if not target.exists() or target.read_bytes() != encoded:
        target.write_bytes(encoded)
    return len(document["files"]), len(document["repository_metadata"])


def check_manifest(root):
    root = Path(root)
    try:
        document = load_manifest(root)
        if not isinstance(document, dict):
            raise ValueError("Manifest must be a JSON object")
        expected_schema = document.get("schema_version")
        if expected_schema != SCHEMA_VERSION:
            raise ValueError("Unsupported manifest schema_version")
        if document.get("revision") != REVISION:
            raise ValueError("Unexpected manifest revision")
        if document.get("source_skill") != SOURCE_SKILL:
            raise ValueError("Unexpected source_skill")
        actual = _source_hashes(root)
        for field, prefix in (("files", "skill"), ("repository_metadata", "metadata")):
            entries = document.get(field)
            if not isinstance(entries, dict) or not entries:
                raise ValueError(f"Invalid {field} mapping")
            for relative, expected_hash in entries.items():
                if not isinstance(relative, str) or not isinstance(expected_hash, str):
                    raise ValueError(f"Invalid {field} entry")
                if not SHA256.fullmatch(expected_hash):
                    raise ValueError(f"Invalid SHA-256 in {field}: {relative}")
                if relative not in actual[field]:
                    if field == "files" and not _is_owned_path(relative):
                        raise ValueError(f"Unsafe source path: {relative}")
                    raise ValueError(f"Unexpected or missing source for {field}: {relative}")
                if actual[field][relative] != expected_hash:
                    raise ValueError(f"Hash mismatch: {relative}")
            missing = set(actual[field]) - set(entries)
            if missing:
                raise ValueError(f"Missing manifest {field} entries: {', '.join(sorted(missing))}")
        return []
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as error:
        return [str(error)]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=str(repo_root()))
    args = parser.parse_args(argv)
    errors = check_manifest(Path(args.root))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("Manifest OK: source skill and repository metadata match exact SHA-256 entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
