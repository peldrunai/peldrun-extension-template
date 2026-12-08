#!/usr/bin/env python3
# scripts/build_package.py
"""
Build the extension package (.zip) with manifest.json at its ROOT.

Matches McpBundleManager.install_bundle expectations. Deterministic
output (sorted entries) for reproducible builds and stable checksums.

Usage:
    python scripts/build_package.py            # build extension/ (or root manifest)
    python scripts/build_package.py --verify   # build, then run verify_package.py

Output: dist/<id>-<version>.zip
Exit codes: 0 ok, 1 build/verify failed, 2 manifest not found.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = REPO_ROOT / "dist"

EXCLUDE_DIRS = {
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".venv", "venv", "node_modules", ".git", ".svn", ".hg", "dist",
}
EXCLUDE_EXTENSIONS = {".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib"}
# Repo infrastructure excluded when packaging a root-manifest layout.
ROOT_EXCLUDE_TOP = {
    "scripts", "examples", ".github", "docs", "dist",
    "README.md", "CHANGELOG.md", "LICENSE", "manifest.schema.json",
    ".gitignore", ".gitattributes",
}


def find_source() -> Path | None:
    if (REPO_ROOT / "extension" / "manifest.json").is_file():
        return REPO_ROOT / "extension"
    if (REPO_ROOT / "manifest.json").is_file():
        return REPO_ROOT
    return None


def should_include(path: Path, src: Path) -> bool:
    rel = path.relative_to(src)
    for part in rel.parts:
        if part.startswith(".") or part in EXCLUDE_DIRS:
            return False
    if path.suffix.lower() in EXCLUDE_EXTENSIONS:
        return False
    if src == REPO_ROOT and rel.parts and rel.parts[0] in ROOT_EXCLUDE_TOP:
        return False
    return True


def build(src: Path) -> Path:
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8-sig"))
    ext_id, version = manifest["id"], manifest["version"]
    DIST_DIR.mkdir(exist_ok=True)
    zip_path = DIST_DIR / f"{ext_id}-{version}.zip"

    files = [
        (p, str(p.relative_to(src)).replace(os.sep, "/"))
        for p in src.rglob("*")
        if p.is_file() and should_include(p, src)
    ]
    if not files:
        print("ERROR: no files to package")
        sys.exit(1)
    if "manifest.json" not in {arc for _, arc in files}:
        print("ERROR: manifest.json must be at the package root")
        sys.exit(1)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p, arc in sorted(files, key=lambda x: x[1]):
            zf.write(p, arc)

    print(f"Built: {zip_path.name} ({zip_path.stat().st_size:,} bytes, {len(files)} files)")
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the PELDRUN extension package")
    parser.add_argument("--verify", action="store_true", help="Verify the built ZIP")
    args = parser.parse_args()

    src = find_source()
    if src is None:
        print("ERROR: manifest.json not found (extension/ or repo root)")
        return 2
    zip_path = build(src)
    if args.verify:
        result = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "verify_package.py"), str(zip_path)],
            cwd=REPO_ROOT,
        )
        return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())