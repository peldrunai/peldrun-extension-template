#!/usr/bin/env python3
# scripts/validate_manifest.py
"""
Validate the extension manifest against PELDRUN's install-time rules.

Standard library only. Mirrors the checks performed by
McpBundleManager.install_bundle and the extensions-catalog schema, so a
manifest that passes here will install and import cleanly.

Usage:
    python scripts/validate_manifest.py            # extension/ or root manifest
    python scripts/validate_manifest.py path/to/manifest.json

Exit codes: 0 valid, 1 invalid (all errors printed in one pass).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
BRAND_COLOR_PATTERN = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")

TRANSPORTS = {"stdio", "http", "sse", "streamable-http"}
RUNTIMES = {"python", "node"}
AUTH_STRATEGIES = {"none", "env", "oauth"}
INSTALL_KINDS = {"bundle", "config"}
TRUST = {"verified", "community", "unverified"}
STABILITY = {"experimental", "beta", "stable", "deprecated"}
STRING_ARRAYS = ("tags", "tools_preview", "install_warnings")


def find_manifest() -> Path | None:
    candidate = REPO_ROOT / "extension" / "manifest.json"
    if candidate.is_file():
        return candidate
    candidate = REPO_ROOT / "manifest.json"
    if candidate.is_file():
        return candidate
    return None


def validate(manifest_path: Path) -> list[str]:
    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)

    try:
        m = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return [f"manifest.json is not valid JSON: {exc}"]
    if not isinstance(m, dict):
        return ["manifest.json root must be a JSON object"]

    src = manifest_path.parent

    mid = m.get("id")
    if not isinstance(mid, str) or not ID_PATTERN.match(mid):
        err(f"id must match {ID_PATTERN.pattern} (lowercase, catalog-compatible), got {mid!r}")
    if not isinstance(m.get("name"), str) or not m.get("name"):
        err("name must be a non-empty string")
    version = m.get("version")
    if not isinstance(version, str) or not VERSION_PATTERN.match(version):
        err(f"version must be semver (e.g. '1.0.0'), got {version!r}")
    if m.get("type") != "mcp_server":
        err('type must be "mcp_server"')

    transport = m.get("transport", "stdio")
    if transport not in TRANSPORTS:
        err(f"transport must be one of {sorted(TRANSPORTS)}, got {transport!r}")
    command = m.get("command")
    entrypoint = m.get("entrypoint")
    url = m.get("url")
    if transport == "stdio":
        if not command and not entrypoint:
            err("stdio transport requires 'command' or 'entrypoint'")
        if entrypoint and not (src / str(entrypoint)).is_file():
            err(f"entrypoint file not found: {entrypoint!r}")
        if isinstance(command, str):
            # If the command references a local script, it must exist.
            for token in command.split():
                if token.endswith((".py", ".js", ".mjs", ".cjs")) and not token.startswith("-"):
                    if not (src / token).is_file() and not token.startswith(("@", "http")):
                        err(f"command references missing local file: {token!r}")
                    break
    else:
        if not isinstance(url, str) or not url.startswith("https://"):
            err("http/sse transport requires an https:// 'url'")

    runtime = m.get("runtime")
    if runtime is not None and runtime not in RUNTIMES:
        err(f"runtime must be one of {sorted(RUNTIMES)} or omitted, got {runtime!r}")
    if runtime == "python" and (src / "server.py").exists() and not (src / "requirements.txt").is_file():
        err("python bundle with server code should declare requirements.txt (use an empty file if no deps)")

    auth = m.get("auth_strategy", "none")
    if auth not in AUTH_STRATEGIES:
        err(f"auth_strategy must be one of {sorted(AUTH_STRATEGIES)}, got {auth!r}")
    env_schema = m.get("env_schema")
    if auth == "env":
        if not isinstance(env_schema, dict) or not isinstance(env_schema.get("properties"), dict) or not env_schema["properties"]:
            err("auth_strategy 'env' requires env_schema with non-empty properties")
    if auth == "oauth" and transport == "stdio":
        err("auth_strategy 'oauth' requires an http/sse transport with a url")
    if env_schema is not None:
        if not isinstance(env_schema, dict):
            err("env_schema must be a JSON object")
        else:
            props = env_schema.get("properties", {})
            if not isinstance(props, dict):
                err("env_schema.properties must be an object")
            else:
                for key, spec in props.items():
                    if not isinstance(spec, dict) or "type" not in spec:
                        err(f"env_schema.properties[{key!r}] must be an object declaring 'type'")
                required = env_schema.get("required", [])
                if not isinstance(required, list) or any(not isinstance(r, str) for r in required):
                    err("env_schema.required must be an array of strings")
                elif isinstance(props, dict):
                    for r in required:
                        if r not in props:
                            err(f"env_schema.required key {r!r} is not declared in properties")

    settings_schema = m.get("settings_schema")
    if settings_schema is not None and not isinstance(settings_schema, dict):
        err("settings_schema must be a JSON object")

    kind = m.get("install_kind")
    if kind is not None and kind not in INSTALL_KINDS:
        err(f"install_kind must be one of {sorted(INSTALL_KINDS)}, got {kind!r}")
    trust = m.get("trust", "community")
    if trust not in TRUST:
        err(f"trust must be one of {sorted(TRUST)}, got {trust!r}")
    stability = m.get("stability", "stable")
    if stability not in STABILITY:
        err(f"stability must be one of {sorted(STABILITY)}, got {stability!r}")
    brand = m.get("brand_color")
    if brand is not None and (not isinstance(brand, str) or not BRAND_COLOR_PATTERN.match(brand)):
        err(f"brand_color must be a hex colour like '#6366F1', got {brand!r}")
    for field in STRING_ARRAYS:
        value = m.get(field)
        if value is not None and (not isinstance(value, list) or any(not isinstance(v, str) for v in value)):
            err(f"{field} must be an array of strings")
    author = m.get("author")
    if author is not None:
        if not isinstance(author, dict) or not isinstance(author.get("name"), str) or not author.get("name"):
            err("author must be an object with a non-empty 'name'")
    if m.get("is_builtin") is True:
        err("is_builtin must not be true in a community template")
    for url_field in ("homepage", "docs_url", "repository_url"):
        val = m.get(url_field)
        if val is not None and (not isinstance(val, str) or not val.startswith("https://")):
            err(f"{url_field} must be an https:// URL when present")

    return errors


def main() -> int:
    if len(sys.argv) > 1:
        manifest_path = Path(sys.argv[1]).resolve()
    else:
        manifest_path = find_manifest()
    if manifest_path is None or not manifest_path.is_file():
        print("ERROR: manifest.json not found (expected extension/manifest.json or ./manifest.json)")
        return 1
    print(f"Validating {manifest_path}")
    errors = validate(manifest_path)
    if errors:
        for e in errors:
            print(f"  x {e}")
        print(f"FAILED: {len(errors)} error(s).")
        return 1
    print("OK: manifest is valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())