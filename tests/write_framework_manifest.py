import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.framework_support import main as verify_manifest
from tests.framework_support import write_manifest


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return verify_manifest([args.root])
    try:
        skill_count, metadata_count = write_manifest(Path(args.root))
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"Manifest updated deterministically: {skill_count} skill, {metadata_count} metadata files")
    return verify_manifest([args.root])


if __name__ == "__main__":
    raise SystemExit(main())
