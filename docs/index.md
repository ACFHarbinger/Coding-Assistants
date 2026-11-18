# Rogue Play Documentation

Welcome to the documentation portal for **Project Rogue Play** — an anime roguelike deckbuilder developed for desktop (Steam) first. The primary, deployed way to read this documentation is the interactive site under [`docs/website/`](website/README.md) (a documentation reader and design hub published to GitHub Pages); this MkDocs-built portal ([MkDocs Material](https://squidfunk.github.io/mkdocs-material/)) remains available for local browsing (`pip install . && mkdocs serve --config-file docs/mkdocs.yml`, using the root `pyproject.toml`).

See [`moon/ROADMAP.md`](moon/ROADMAP.md) for the complete game concept, architectural decisions, and phased delivery plan.

This repository holds a Godot 4.7.2 game client and C++20 `rules_core` under `game/`.

## Where to start

- [Architecture](ARCHITECTURE.md) — system design, module boundaries, and C++ rules core GDExtension bridge
- [Development](DEVELOPMENT.md) — local setup for Godot, CMake, C++ build, and testing
- [Testing](TESTING.md) — native CTest suite, headless Godot smoke tests, and the `rp_sim` simulation harness
- [Glossary](GLOSSARY.md) — project-specific terms, hooks, and content tier definitions
- [Troubleshooting](TROUBLESHOOTING.md) — common build and simulation failure patterns and fixes
- [Dependency Policy](DEPENDENCY_POLICY.md) — version requirements, pinning, and upgrade cadence per stack
- [Documentation Standards](DOCUMENTATION_STANDARDS.md) — code documentation conventions and information placement
- [Benchmarks](BENCHMARKS.md) — target performance budgets, simulation throughput, and determinism metrics
- [`moon/ROADMAP.md`](moon/ROADMAP.md) — authoritative month-one roadmap and look-ahead
- [`moon/CHANGELOG.md`](moon/CHANGELOG.md) — what shipped across versions
- [Architecture Decision Records](adr/0001-record-architecture-decisions.md) — significant, hard-to-reverse technical decisions

## Design references

- [Game Design Document](design/game_design_document.md) — pillars, content tiers, and the duo-boss note
- [Lore Bible](design/bibles/lore_bible.md) — world, people, and open questions (draft, 2026-11-13)
- [Enemy Bible](design/bibles/enemy_bible.md) — roster, fight rules, and stage entries (v1.11)
- [Run Structure](design/run_structure.md) — stages, map nodes, rest, rewards, and the Thalassa field note (draft, 2026-11-13)
- [Boss Voice Lines](design/boss_voice_lines.md) — draft barks, changeable
- [Character 1 Brief](design/characters/character_1_brief.md) — Charlotte
- [Character 2 Brief](design/characters/character_2_brief.md) — Scarlett
- [Character 3 Brief](design/characters/character_3_brief.md) — Sabine
- [Boss 1 Brief](design/characters/boss_1_brief.md) — Thalassa
- [Boss 2 Brief](design/characters/boss_2_brief.md) — Aster Kensington
- [Boss 3 Brief](design/characters/boss_3_brief.md) — Vaelen and Nyxara
- [Boss 4 Brief](design/characters/boss_4_brief.md) — The Circlet Guard
- [Elite 1 Brief](design/characters/elite_1_brief.md) — Rose Halo, the Rose-Halo Prelate
- [Elite 2 Brief](design/characters/elite_2_brief.md) — Dr. Verity Nightshade
- [Elite 3 Brief](design/characters/elite_3_brief.md) — Empress Michiko Kawashima, the Necromancer
- [Art Bible](design/bibles/art_bible.md) — content tiers and concept locks
- [Art Pipeline v0](design/art_pipeline_v0.md) — pinned ComfyUI runner, model lock, and LoRA gate
- [Production Roadmap](design/production_roadmap.md) — month-one gates and the months 2–12 look-ahead
- [Image Generation and HITL Art Pipeline Guide](design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md) — models, reference edits, and the review loop
- [AI-Assisted Game Asset Creation Guide](design/guides/image_gen/ai_game_asset_creation_guide.md) — sprites, sheets, card art, UI, backgrounds, icons, and VFX
- [Short AI Animations Guide](design/guides/image_gen/short_ai_animations_guide.md) — short scene clips from locked key art
- [AI Game Development Guide](design/guides/ai_game_development_guide.md) — directing coding and generation tools, to be updated as we go

## Planning

- [Steam adult DLC research](planning/steam-adult-dlc-research.md) — findings on a T1 Steam base, a separate T2 DLC, and an off-Steam backup (guideline, 2026-11-18)
