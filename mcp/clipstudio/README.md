# clipstudio

MCP server for CLIP STUDIO PAINT. Port of `crates/mcp/clipstudio`, the unofficial 5.1.2 production profile (Windows, `zh-CN`, DPI 120). File tools stay inside three configured roots; window, capture and input tools fail closed because the bridge does not attest `CLIPStudioPaint.exe`. Input tools first need a single-use, 45-second token from `csp_preflight` for the exact parameters, and then still refuse.

## Run

```bash
uv sync --offline --directory mcp/clipstudio
uv run --offline --directory mcp/clipstudio python src/server.py [--config roots.json] [--workspace DIR]
```

- `--config FILE` or `CSP_MCP_CONFIG`: JSON with `input`, `working` and `exports` (absolute, existing, separate directories, no symlinks) and optional `commands` and `auto_actions` id lists.
- Paths are refused if they are relative, contain `..`, wildcards, a second `:`, a UNC prefix, a symlink inside a root, or a hard-linked file. Hashing reads through a handle opened with `O_NOFOLLOW` and is rechecked after.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `csp_health` | Server profile, and whether a CSP session is attested. No window input. |
| `csp_capabilities` | Each tool's availability and the reason it is closed. |
| `csp_get_activity` | User activity. Closed without an attested CSP session. |
| `csp_list_windows` | CSP main windows. Closed without an attested session. |
| `csp_get_state` | Foreground, window, and dialog identity. Closed without an attested session. |
| `csp_capture` | Screenshot of the CSP window. Closed without an attested session. |
| `csp_compare_captures` | Pixel delta of two captures. Closed without an attested session. |
| `csp_sample_pixel` | RGBA at a normalized capture point. Closed without an attested session. |
| `csp_inspect_ui` | Native dialog inspection. Closed without an attested session. |
| `csp_list_commands` | Command ids from the local config. Empty when unset. |
| `csp_list_auto_actions` | Auto Action ids from the local config. Empty when unset. |
| `csp_launch` | Does not start an unattested CLIPStudioPaint.exe. |
| `csp_focus` | Does not focus a window without an attested session. |
| `csp_window_action` | Restore, maximize, or minimize. Closed without an attested session. |
| `csp_wait_visual_change` | Wait for a screenshot delta. Closed without an attested session. |
| `csp_cancel` | Would send one Escape to the attested CSP window. Closed here. |
| `csp_move_pointer` | Normalized pointer move. Requires a fresh preflight token, then refuses without a session. |
| `csp_click` | Click or double-click. Requires a preflight token, then refuses without a session. |
| `csp_drag` | Drag between two normalized points. Requires a preflight token, then refuses without a session. |
| `csp_scroll` | Bounded scroll. Requires a preflight token, then refuses without a session. |
| `csp_type_text` | Unicode text without the clipboard. Requires a preflight token, then refuses without a session. |
| `csp_navigation_key` | One navigation key. Requires a preflight token, then refuses without a session. |
| `csp_run_command` | Registered shortcut command. Requires a preflight token, then refuses without a session. |
| `csp_run_auto_action` | Registered Auto Action. Requires a preflight token, then refuses without a session. |
| `csp_run_command_sequence` | Registered non-destructive command ids. Requires a preflight token, then refuses without a session. |
| `csp_preflight` | Issue a 45-second single-use token for one atomic input tool and its exact parameters. Does not focus CSP. |
| `csp_validate_path` | Check one absolute path against the three asset roots. |
| `csp_list_assets` | List files under one configured root. Symlinks are skipped. |
| `csp_file_info` | Size, mtime, and SHA-256 for a file inside a root. |
| `csp_scan_exports` | Files in the exports root modified at or after since_unix. |
| `csp_wait_for_file` | Wait until a working or exports file is non-empty and unchanged. timeout_ms is capped at 15000. |
| `csp_open_document` | Validate an input-root file. Does not launch CSP. |
| `csp_native_file_dialog` | Fill a verified native file dialog. Requires a preflight token, then refuses without a session. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane P5). |
| `recall` | Search this tool's memories. Store not wired in yet (lane P5). |

## Tests

```bash
uv run --offline --directory mcp/clipstudio pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (re-record with
`python3 mcp/_bridge/record_rust.py clipstudio`). See [../README.md](../README.md)
for what the comparison ignores.
