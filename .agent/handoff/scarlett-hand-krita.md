# Scarlett's right hand in 5a-b-a

Resume in `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/art-lab` on `agent/art-lab`. All paths below are relative to that worktree. Read AGENTS.md and coordinate on the main checkout's agent bus before editing.

## Goal

Use Krita or another local editor to correct Scarlett's bare right hand where it rests on Charlotte's blue sleeve. Scarlett's black gloved hand is outside this edit. The four fingers should angle toward Charlotte, with a distinct shorter thumb and a middle finger longer than the index. Keep the wrist and forearm connection natural and preserve the sleeve's gold trim, chain, and folds.

## Start here

From a terminal inside the local graphical session, launch:

```sh
krita .agent/cache/hand-workflows/runtime/output/seed23-hand-edit-layers.ora
```

If the executable is missing but Krita is installed as a Flatpak, use `flatpak run org.kde.krita` with the same file path. Launching Krita opens the document. Agent-driven painting also requires desktop input access or a Krita integration. If neither is available, use an available local editing tool or coordinate an interactive handoff.

- The ORA is a 768 × 768 crop with seed 23 baseline, two full denoise redraws (ControlNet 0.55 and 0.95), and a hidden mask overlay. The 0.95 redraw is visible by default. The archive structure was checked, and Krita import is still unverified.
- Compare `.agent/cache/hand-workflows/runtime/output/seed23-hand-edit-layer-comparison.jpg`. Both redraws give the thumb a distinct shape but leave the fingers pointing in almost the same direction.
- Full scene reference and suggested compositing base for the visible 0.95 layer: `.agent/cache/hand-workflows/runtime/output/redraw-d100-c95_00001_-scene.png`. Original scene: `game/art/concepts/romance/charlotte-scarlett/codex/hand-correction/5a-b-a-hand-oriented.png`.
- The working crop was enlarged 2× from the 384 × 384 scene rectangle at (330, 280). Confirm registration before compositing. Composite only the painted area so resampling does not soften surrounding artwork.
- Prior model experiments and references are in `.agent/cache/hand-workflows/README.md`. Repeated prompt, seed, and control variations mostly retained the old geometry. The earlier flipped cutout left a visible wrist seam.

## First editing pass

Save a separate KRA, sketch the four fingertips and thumb on a new layer, and check the silhouette against the sleeve before painting. Restore the blue sleeve where the old fingers were, then paint the revised silhouette and blend the wrist on separate layers. Export a close crop and a full scene preview for review. At 100%, inspect digit lengths, the thumb base, wrist continuity, and the transition along the cuff. Keep the source files and previous candidates available. The user asked to try direct editing. Confirm any new generator prompts and batch before running them.
