# krita-mcp

Stdio MCP server for headless Krita CLI exports and pure-Python `.kra` archive workflows (concept art, AI base + paint-over layer assembly, inspection, and batch export).

## Binary Discovery

Follows `AGENTS.md §6` (never hardcodes version numbers):
1. `KRITA_BIN` environment variable (if set and executable)
2. Latest version matching `~/Downloads/Apps/krita-*-x86_64.appimage` (natural version sort)
3. `krita` on `PATH`

User resources (for `list_krita_presets`) are discovered from `KRITA_RESOURCE_DIR`, `$XDG_DATA_HOME/krita`, or `~/.local/share/krita`.

## Layout

- `src/krita_mcp/server.py` — FastMCP entry point and tool registrations
- `src/krita_mcp/constants.py` — server constants, export formats, and composite ops
- `src/krita_mcp/discovery.py` — Krita binary/resource discovery, locked-file guard, health payload
- `src/krita_mcp/kra_xml.py` — `.kra` XML parsing and template rendering
- `src/krita_mcp/kra_builder.py` — Krita VERSION 2 tile encoder, `.kra` assembler, and merged PNG extractor
- `src/krita_mcp/export.py` — headless CLI export and directory batch export
- `src/krita_mcp/presets.py` — filesystem + SQLite preset discovery
- `src/krita_mcp/templates/` — `maindoc.xml`, `layer.xml`, `documentinfo.xml`
- `src/krita_mcp/queries/` — `list_resources.sql`

## Tools

| Tool | Description | Needs Krita Binary? |
| --- | --- | --- |
| `health` / `krita_info` | Locate Krita binary, report version, resource dir, supported formats, and capabilities. | Optional |
| `inspect_kra` | Parse `.kra` zip archive (`maindoc.xml`, `documentinfo.xml`, recursive layer tree, visibility, opacity, blend modes, animation metadata). | No |
| `extract_kra_merged` | Extract `mergedimage.png` directly from a `.kra` archive (instant) or export via Krita CLI (`prefer_cli=True`). | Optional |
| `export_image` | Headless Krita CLI conversion (`--nosplash --export --export-filename`) across `.kra`, `.png`, `.jpg`, `.psd`, `.webp`, `.tif`, `.bmp`, `.ora`, `.exr`, `.pdf`. | Yes |
| `create_kra_from_layers` | Assemble a Krita-loadable multi-layer `.kra` file (VERSION 2 BGRA tiles + `mergedimage.png` + `preview.png`) from PNG layers and/or blank paint-over layers. | No |
| `list_krita_presets` | List brush presets, brushes, palettes, templates, and bundles from Krita's resource dir and `resourcecache.sqlite`. | No |
| `batch_export` | Batch export `.kra` (or glob-matched) files in a directory to PNG/JPG/WebP/PSD, with optional `suffix` (e.g. `-end`) and fast `prefer_zip_merged=True`. | Optional |

### Safety Guard
Per `.agent/skills/krita/SKILL.md`, write tools (`create_kra_from_layers`, `extract_kra_merged`, `export_image`, `batch_export`) refuse to overwrite `*-locked.*` files unless `allow_overwrite_locked=True` is explicitly passed.

## Running

```bash
uv run --directory mcp/krita-mcp python src/krita_mcp/server.py
```

## Testing

```bash
uv run --directory mcp/krita-mcp pytest
```
