#!/usr/bin/env python3
# scripts/verify_package.py
"""
Verify a built extension ZIP against PELDRUN's install-time checks.

Mirrors McpBundleManager guards (Zip-Slip, manifest discovery) and adds
conservative archive caps so a package that passes here is safe to
publish to the catalog.

Usage: python scripts/verify_package.py dist/<id>-<version>.zip
Exit codes: 0 ok, 1 verification failed.
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path, PurePosixPath

MAX_ZIP_BYTES = 100 * 1024 * 1024        # matches the catalog download cap
MAX_FILE_COUNT = 2000
MAX_UNCOMPRESSED_BYTES = 500 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
FORBIDDEN_EXTENSIONS = {".exe", ".dll", ".so", ".dylib", ".pyc", ".pyo", ".pyd"}


def verify(zip_path: Path) -> list[str]:
    errors: list[str] = []
    if not zip_path.is_file():
        return [f"ZIP not found: {zip_path}"]
    if zip_path.stat().st_size > MAX_ZIP_BYTES:
        errors.append(f"ZIP exceeds {MAX_ZIP_BYTES} bytes")
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except Exception as exc:
        return errors + [f"ZIP is not readable: {exc}"]

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_FILE_COUNT:
            errors.append(f"too many entries: {len(infos)} > {MAX_FILE_COUNT}")
        total_uncompressed = sum(i.file_size for i in infos)
        if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
            errors.append(f"uncompressed size exceeds {MAX_UNCOMPRESSED_BYTES} bytes")
        compressed = max(zip_path.stat().st_size, 1)
        if total_uncompressed / compressed > MAX_COMPRESSION_RATIO:
            errors.append("compression ratio exceeds 100:1 (possible zip bomb)")

        seen: set[str] = set()
        manifest_name = None
        for info in infos:
            name = info.filename
            parts = PurePosixPath(name).parts
            if name in seen:
                errors.append(f"duplicate entry: {name}")
            seen.add(name)
            if PurePosixPath(name).is_absolute() or ".." in parts:
                errors.append(f"unsafe path (Zip-Slip): {name}")
            if any(p.startswith(".") or p in ("__pycache__", "node_modules", ".git") for p in parts):
                errors.append(f"forbidden hidden/cache path: {name}")
            if PurePosixPath(name).suffix.lower() in FORBIDDEN_EXTENSIONS:
                errors.append(f"forbidden file type: {name}")
            if not info.is_dir():
                if parts == ("manifest.json",):
                    manifest_name = name
                elif len(parts) == 2 and parts[1] == "manifest.json" and manifest_name is None:
                    manifest_name = name

        if manifest_name is None:
            errors.append("manifest.json not found at root (or single top-level folder)")
        else:
            try:
                manifest = json.loads(zf.read(manifest_name).decode("utf-8-sig"))
                for field in ("id", "name", "version"):
                    if not manifest.get(field):
                        errors.append(f"manifest missing required field: {field}")
                if manifest.get("type") != "mcp_server":
                    errors.append('manifest type must be "mcp_server"')
            except Exception as exc:
                errors.append(f"manifest.json is not valid JSON: {exc}")
    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/verify_package.py <zip_path>")
        return 1
    zip_path = Path(sys.argv[1]).resolve()
    print(f"Verifying {zip_path}")
    errors = verify(zip_path)
    if errors:
        for e in errors:
            print(f"  x {e}")
        print(f"FAILED: {len(errors)} error(s).")
        return 1
    print("OK: package passes install-time verification.")
    return 0


if __name__ == "__main__":
    sys.exit(main())