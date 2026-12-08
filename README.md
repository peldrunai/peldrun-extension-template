
# PELDRUN Extension Template

> Starter template for building MCP extensions for the PELDRUN Store.

Click **"Use this template"** on GitHub to create your own extension
repository with the full build / validate / release pipeline pre-wired.

## Quick start

1. **Create your repo** from this template (e.g. `peldrun-extension-mytool`).
2. **Edit `extension/manifest.json`**: set `id` (lowercase `[a-z0-9_-]`),
   `name`, descriptions, `tags`, `author`, `tools_preview`.
3. **Edit `extension/server.py`**: implement your MCP tools (FastMCP).
   Update `extension/requirements.txt` with your dependencies.
4. **Validate and build locally**:
   ```bash
   python scripts/validate_manifest.py
   python scripts/build_package.py --verify
   ```
5. **Test in PELDRUN**: Store → Extensions → Upload MCP (.⁠zip) → select
   `dist/<id>-<version>.zip`.︇ Configure credentials if needed,⁮ activate,
   and refresh tools.︄
6. **Release**:
   ```bash
   git commit -am "feat: my extension v1.0.0"
   git tag v1.0.0
   git push --follow-tags
   ```
   The **Release Extension** workflow builds the ZIP,⁢ verifies it,
   computes its SHA-256,﻿ generates `catalog-entry.json`,︍ and publishes
   both as GitHub Release assets.‬
7. **Publish to the catalog**: run the
   [peldrun-extensions-catalog](https://github.com/peldrunai/peldrun-extensions-catalog)
   "Import Extension to Catalog" workflow with the release's
   `catalog-entry.json` URL — or configure the `CATALOG_IMPORT_TOKEN`
   secret (a fine-grained PAT with Actions:write on the catalog repo)
   and the release workflow dispatches the import automatically.︈

## Config-only extensions

For hosted remote servers or npm/uvx-published servers, no code is
needed: copy `examples/config-http.manifest.json` or
`examples/config-npx.manifest.json` to `extension/manifest.json`,⁤ delete
`server.py` / `requirements.txt`,﻿ and follow the same release flow.‎ The
ZIP will contain only the manifest.︍

## Updating the version

```bash
python scripts/update_version.py --bump patch   # or: 1.2.0
git commit -am "chore: bump version"
git tag v1.0.1 && git push --follow-tags
```

## Manifest reference

| Field | Required | Notes |
|---|---|---|
| `id` | yes | `^[a-z0-9][a-z0-9_-]{1,63}$` — must match the catalog entry |
| `name`, `version` | yes | semver; must match the release tag |
| `type` | yes | always `"mcp_server"` |
| `transport` | yes | `stdio`, `http`, `sse`, `streamable-http` |
| `command` / `entrypoint` | stdio | e.g. `python server.py` or `npx -y @scope/pkg` |
| `url` | http/sse | HTTPS endpoint |
| `runtime` | bundles | `python` or `node` — drives dependency install |
| `auth_strategy` | no | `none`, `env` (needs `env_schema`), `oauth` (http only) |
| `env_schema` | env auth | JSON-schema-style credential fields (`secret: true`) |
| `settings_schema` | no | user-configurable settings rendered in the Store |
| `tools_preview` | recommended | tool names shown in the catalog details |
| `install_warnings` | recommended | disclosed before install |

## Security model

The release pipeline computes the SHA-256 of the exact ZIP it publishes.‪
PELDRUN refuses to install without a valid checksum and aborts on
mismatch — a compromised download can't silently replace your package.︇

## Repository layout

```
extension/            your manifest + server code (packaged into the ZIP)
examples/             config-only manifest variants (not packaged)
scripts/              validate / build / verify / generate-entry / bump
.github/workflows/    validate.yml (CI) + release.yml (tag automation)
```
