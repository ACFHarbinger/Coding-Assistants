# ComfyUI MCP

A local stdio server for custom-node authoring and build specs. It wraps
`comfy-cli` and uses the launcher in [the MCP example configuration](../mcp_servers.example.json).

| Tool | Purpose |
| --- | --- |
| `health` | Check the local CLI and list the server tools. |
| `init_node` | Generate `pyproject.toml` in an existing node project directory. |
| `validate_node` | Validate the node's metadata and run the CLI's lint checks. |
| `pack_node` | Write `node.zip` from Git-tracked files, respecting `.comfyignore`. |
| `init_build` | Scan a dedicated ComfyUI install and write `comfy-build.yaml`. Supply a build name and the installed ComfyUI version. |
| `validate_build` | Validate the local build spec. |

The default launcher uses the project environment's `comfy` executable. Set
`COMFY_BIN` to select another executable. The packer requires staged or
committed files and an empty `tool.comfy.includes` so untracked files stay
out of the archive.

For build tools, set `ROGUE_PLAY_COMFY_BUILD_ROOT` in the server environment
to a separate build install with its own `models/` directory and ComfyUI
Python environment. Copy only the models intended for the build. The builder
reads that directory and rejects symlink entries. Review the generated YAML
before using the separate Comfy CLI publishing and deployment commands.

```bash
uv run --directory mcp/comfyui python src/server.py
uv run --directory mcp/comfyui pytest
```
