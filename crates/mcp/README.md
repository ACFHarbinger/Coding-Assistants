# Held Rust MCP servers

`blender`, `krita`, `godot` and `opentoonz` have no Python port in `mcp/`, so
lane R2 kept their source (with `core` and `bundle`) instead of deleting it.
Settings > Creative Tools still lists them; they resolve only when a
`coding-assistants-mcp` binary built from an older checkout is on `PATH`.

These crates are excluded from the Cargo workspace and do not build from
this tree: `core` uses the deleted `hub` crate and `bundle` links the
ported servers that were deleted. Build them from commit `fd1d01ee` if you
need the binary. Whether to port them, take Rogue Play's Python servers of
the same names, or drop them is an open question for Cross.
