"""List files with identical content under a folder."""

import argparse
import hashlib
from collections import defaultdict
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--min-size", type=int, default=1, help="skip files smaller than this many bytes")
    args = parser.parse_args()
    groups = defaultdict(list)
    for path in sorted(args.folder.rglob("*")):
        if path.is_file() and path.stat().st_size >= args.min_size:
            groups[hashlib.sha256(path.read_bytes()).hexdigest()].append(path)
    duplicates = [paths for paths in groups.values() if len(paths) > 1]
    for paths in duplicates:
        print(*paths, sep="\n", end="\n\n")
    return 1 if duplicates else 0


if __name__ == "__main__":
    raise SystemExit(main())
