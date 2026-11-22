# Workflow: 2D character idle (split from #100, owner accepted)

- **Transparent character idles** -> Skeleton2D rig in Godot: cut the locked still into layers in Krita (`skills/krita`), one layer per part (head, torso, each arm, hair, props), keep a `.kra` source, export per-part PNGs with transparency, assemble and animate in Godot. First candidates: `character-1/teasing-locked.jpg` and `elite-2/nightshade-draft.jpg` (try both).
- **Opaque full-frame loops** -> single looping `.ogv` (`workflows/clip-take.md`, `skills/video-ogv`).
- Hand-drawn frame animation (smears, expression changes) -> OpenToonz (`skills/opentoonz`), rendered to PNG sequence then `.ogv`.
Cut-outs must keep the locked identity; do not repaint faces. Owner reviews every part export.
