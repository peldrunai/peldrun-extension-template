#!/usr/bin/env python3
# scripts/update_version.py
"""
Update the extension manifest version (semver).

Usage:
    python scripts/update_version.py 1.2.0
    python scripts/update_version.py --bump patch   # 1.0.0 -> 1.0.1
    python scripts/update_version.py --bump minor
    python scripts/update_version.py --bump major

Remember to commit the change and push a matching tag (v<version>) so
the release workflow builds and publishes the package.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def find_manifest() -> Path | None:
    for candidate in (REPO_ROOT / "extension" / "manifest.json", REPO_ROOT / "manifest.json"):
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Update the extension manifest version")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("version", nargs="?", help="Explicit semver, e.g. 1.2.0")
    group.add_argument("--bump", choices=["major", "minor", "patch"])
    args = parser.parse_args()

    path = find_manifest()
    if path is None:
        print("ERROR: manifest.json not found")
        return 1
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    current = str(manifest.get("version", "0.0.0"))
    match = SEMVER.match(current)
    if not match:
        print(f"ERROR: current version {current!r} is not semver")
        return 1

    if args.bump:
        major, minor, patch = (int(g) for g in match.groups())
        if args.bump == "major":
            major, minor, patch = major + 1, 0, 0
        elif args.bump == "minor":
            minor, patch = minor + 1, 0
        else:
            patch += 1
        new_version = f"{major}.{minor}.{patch}"
    else:
        new_version = args.version
        if not SEMVER.match(new_version):
            print(f"ERROR: {new_version!r} is not semver")
            return 1

    manifest["version"] = new_version
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"Version: {current} -> {new_version} ({path})")
    print(f"Next: git commit -am 'chore: bump version to {new_version}' "
          f"&& git tag v{new_version} && git push --follow-tags")
    return 0


if __name__ == "__main__":
    sys.exit(main())