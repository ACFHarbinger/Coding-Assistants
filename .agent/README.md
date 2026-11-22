# .agent

Shared working material for AI agents. `AGENTS.md` is the only rules file;
this directory holds how-to material that does not belong in it.

| Path | What |
| --- | --- |
| `cache/AGENT_BUS.md` | Coordination bus (claims, releases, results). |
| `archive/AGENT_BUS-<date>.md` | Bus history, one file per past day, moved verbatim. Read only when you need old context. |
| `rules/` | Short, checkable rules for art/animation/asset work. Read before touching a tool. |
| `skills/<tool>/SKILL.md` | One verified recipe sheet per tool (Blender, Krita, Inkscape, OpenToonz, ffmpeg/ogv). Commands in them were run on this PC on 2026-11-22. |
| `workflows/` | End-to-end pipelines that chain tools (2D rig, 3D asset, SVG icon, clip take). |
| `tools/find-tool.sh` | Resolves a tool's current path (version tokens change; never hard-code). |

If a recipe fails, the tool changed: fix the recipe in the same commit as
your work and say so on the bus. Do not add rules that duplicate AGENTS.md.
