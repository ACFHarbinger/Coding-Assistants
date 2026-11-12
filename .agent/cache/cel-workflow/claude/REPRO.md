# claude repro pass

Workflow: game/tools/art/comfyui/workflows/cel_repro_claude.json (copy of template)
Setting changed from template: IP-Adapter weight 0.65 -> 0.9. Nothing else in the file changed.
positive_block left empty. Sampler euler_ancestral/normal, cfg 5.5, 30 steps, 1024x1344.
Stages: ipadapter + line on, pointed at the matching original. One image per example, no retries.

Outputs:
- temp/renders/compete/claude/ex02_neon_seed2026111334.png
- temp/renders/compete/claude/ex03_armor_seed2026111335.png
- temp/renders/compete/claude/ex05_explosion_seed2026111336.png
- temp/renders/compete/claude/ex08_beach_seed2026111337.png

Job files: /tmp/compete-jobs/claude-<name>.json (I created them; they did not exist).
Not reviewed visually.
