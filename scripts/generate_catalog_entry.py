#!/usr/bin/env python3
# scripts/generate_catalog_entry.py
"""
Generate a catalog-entry document for a PELDRUN extension package.

The output is a valid PELDRUN extensions-catalog document
(schema_version + items[] with exactly one item), matching
peldrun-extensions-catalog/schema/catalog.schema.json. It can be:
  - imported via the catalog's "Import Extension to Catalog" workflow;
  - used directly as a local catalog (PELDRUN_EXTENSION_CATALOG_PATH).

Usage:
    python scripts/generate_catalog_entry.py \
        --zip dist/<id>-<version>.zip \
        --download-url https://github.com/OWNER/REPO/releases/download/v1.0.0/<id>-1.0.0.zip \
        --repo https://github.com/OWNER/REPO

    # Auto-compute the release download URL:
    python scripts/generate_catalog_entry.py \
        --github-owner OWNER --github-repo REPO

Output: dist/<id>-catalog-entry.json
Exit codes: 0 ok, 1 generation failed, 2 manifest/ZIP not found.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = REPO_ROOT / "dist"


def find_source() -> Path | None:
    if (REPO_ROOT / "extension" / "manifest.json").is_file():
        return REPO_ROOT / "extension"
    if (REPO_ROOT / "manifest.json").is_file():
        return REPO_ROOT
    return None


def compute_sha256(path: Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(64 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def build_catalog_item(m: dict[str, Any], src: Path, zip_path: Path,
                       download_url: str, repo_url: str) -> dict[str, Any]:
    """Map manifest fields to the extensions-catalog item schema.

    Only fields allowed by the catalog schema are emitted; runtime-only
    fields (env_schema, settings_schema, capabilities, command internals)
    are intentionally NOT copied.
    """
    item: dict[str, Any] = {
        "id": m["id"],
        "name": m.get("name", m["id"]),
        "version": m["version"],
        "description": m.get("short_description") or m.get("description", ""),
        "download_url": download_url,
        "checksum_sha256": compute_sha256(zip_path),
        "transport": m.get("transport", "stdio"),
        "auth_strategy": m.get("auth_strategy", "none"),
        "trust": m.get("trust", "community"),
        "stability": m.get("stability", "stable"),
        "release_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }

    # install_kind: explicit declaration wins; otherwise infer from the
    # presence of dependency manifests in the package source.
    kind = m.get("install_kind")
    if kind not in ("bundle", "config"):
        kind = "bundle" if (src / "requirements.txt").is_file() or (src / "package.json").is_file() else "config"
    item["install_kind"] = kind

    if m.get("display_name"):
        item["display_name"] = m["display_name"]
    if m.get("runtime") in ("python", "node"):
        item["runtime"] = m["runtime"]
    if m.get("url"):
        item["server_url"] = m["url"]
    if m.get("command"):
        item["command_preview"] = m["command"]

    env_schema = m.get("env_schema") or {}
    required = env_schema.get("required") if isinstance(env_schema, dict) else None
    if isinstance(required, list) and required:
        item["required_env_keys"] = [str(k) for k in required]

    for field in ("tools_preview", "tags", "install_warnings"):
        value = m.get(field)
        if isinstance(value, list) and value:
            item[field] = [str(v) for v in value]

    if m.get("icon_svg"):
        item["icon"] = m["icon_svg"]
        item["icon_type"] = "svg"
    elif m.get("icon"):
        item["icon"] = m["icon"]
        item["icon_type"] = "name"
    if m.get("brand_color"):
        item["brand_color"] = m["brand_color"]

    author = m.get("author")
    if isinstance(author, dict) and author.get("name"):
        item["author"] = author["name"]
        developer: dict[str, Any] = {"name": author["name"]}
        if author.get("url"):
            item["author_url"] = author["url"]
            developer["url"] = author["url"]
        if author.get("email"):
            developer["email"] = author["email"]
        item["developer"] = developer

    if repo_url:
        item["repository_url"] = repo_url
    if m.get("homepage"):
        item["homepage"] = m["homepage"]
    elif repo_url:
        item["homepage"] = repo_url
    if m.get("docs_url"):
        item["docs_url"] = m["docs_url"]
    if m.get("license"):
        item["license"] = m["license"]

    if m.get("stability") == "deprecated" and m.get("deprecation_message"):
        item["deprecation_message"] = m["deprecation_message"]

    return item


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a PELDRUN extension catalog entry")
    parser.add_argument("--zip", type=Path, help="Built ZIP (default: dist/<id>-<version>.zip)")
    parser.add_argument("--download-url", help="HTTPS release-asset URL of the ZIP")
    parser.add_argument("--github-owner", help="GitHub owner (auto-computes the release URL)")
    parser.add_argument("--github-repo", help="GitHub repo (auto-computes the release URL)")
    parser.add_argument("--tag", help="Release tag (default: v<version>)")
    parser.add_argument("--repo", default="", help="repository_url field value")
    parser.add_argument("--output", type=Path, help="Output path (default: dist/<id>-catalog-entry.json)")
    args = parser.parse_args()

    src = find_source()
    if src is None:
        print("ERROR: manifest.json not found (extension/ or repo root)")
        return 2
    m = json.loads((src / "manifest.json").read_text(encoding="utf-8-sig"))
    ext_id, version = m["id"], m["version"]

    zip_path = args.zip or (DIST_DIR / f"{ext_id}-{version}.zip")
    if not zip_path.is_file():
        print(f"ERROR: ZIP not found at {zip_path}. Run scripts/build_package.py first.")
        return 2

    if args.github_owner and args.github_repo:
        tag = args.tag or f"v{version}"
        download_url = (f"https://github.com/{args.github_owner}/{args.github_repo}"
                        f"/releases/download/{tag}/{zip_path.name}")
        repo_url = args.repo or f"https://github.com/{args.github_owner}/{args.github_repo}"
    elif args.download_url:
        download_url = args.download_url
        repo_url = args.repo
    else:
        print("ERROR: provide --download-url or --github-owner/--github-repo")
        return 1

    if not download_url.startswith("https://"):
        print("ERROR: download_url must use https://")
        return 1

    item = build_catalog_item(m, src, zip_path, download_url, repo_url)
    document = {
        "schema_version": 1,
        "description": f"Catalog entry for extension '{ext_id}'.",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": [item],
    }

    DIST_DIR.mkdir(exist_ok=True)
    output = args.output or (DIST_DIR / f"{ext_id}-catalog-entry.json")
    output.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8", newline="\n")

    print(f"Generated: {output}")
    print(f"SHA-256:   {item['checksum_sha256']}")
    print(f"URL:       {download_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())