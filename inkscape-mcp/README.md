# inkscape-mcp

Stdio MCP server wrapping the Inkscape CLI for SVG inspection, headless export, multi-size game/UI icon batching, exact object bounding-box queries, and plain SVG optimization.

## Requirements

- Python `>=3.11` and `uv`
- Inkscape installed on `PATH` (typically `/usr/bin/inkscape`), or set `INKSCAPE_BIN=/path/to/inkscape`

## Running

```bash
uv run --directory mcp/inkscape-mcp python server.py
```

## Testing

```bash
uv run --directory mcp/inkscape-mcp pytest
```

## Tools

| Tool | Description |
| --- | --- |
| `health` | Server health, located Inkscape binary, version, capabilities, and supported export formats. |
| `inkscape_info` | Alias for `health` returning binary discovery, version, and supported export formats. |
| `inspect_svg` | Pure-Python XML inspection of an SVG (width, height, viewBox, Inkscape layers/`inkscape:label`, named object IDs, text elements, embedded images, element counts) without spawning Inkscape GUI. |
| `export_svg` | Export page, drawing, custom area (`x0:y0:x1:y1`), or a specific `--export-id` object to PNG (custom width/height/DPI/background), PDF, plain SVG, EPS, or PS. Reports actual PNG pixel dimensions from IHDR. |
| `batch_export_icons` | Export an SVG, specific object IDs, or all visible Inkscape layers at multiple pixel sizes (default `[16, 32, 64, 128, 256, 512]`, transparent background). |
| `query_bounds` | Run `inkscape --query-all` and return exact `(id, x, y, width, height)` bounding boxes, optionally filtered by `object_ids`. |
| `optimize_plain_svg` | Strip Inkscape/Sodipodi metadata via `--export-plain-svg`, with optional `--export-text-to-path` and `--vacuum-defs`, reporting byte savings. |

## MCP Client Configuration Example

```json
{
  "mcpServers": {
    "inkscape-mcp": {
      "command": "uv",
      "args": ["run", "--directory", "mcp/inkscape-mcp", "python", "server.py"]
    }
  }
}
```
