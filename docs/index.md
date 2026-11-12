# Rogue Play Documentation

Welcome to the documentation portal for **Project Rogue Play** — an anime roguelike deckbuilder developed for desktop (Steam) first. The primary, deployed way to read this documentation is the interactive site under [`docs/website/`](https://github.com/ACFHarbinger/Project-Rogue-Play/tree/main/docs/website) (a documentation reader and design hub published to GitHub Pages); this MkDocs-built portal ([MkDocs Material](https://squidfunk.github.io/mkdocs-material/)) remains available for local browsing (`pip install . && mkdocs serve --config-file docs/mkdocs.yml`, using the root `pyproject.toml`).

See [`moon/ROADMAP.md`](moon/ROADMAP.md) for the complete game concept, architectural decisions, and phased delivery plan.

This repository holds a Godot 4.7.2 game client and C++20 `rules_core` under `game/`, alongside a dormant Kotlin Android module under `android/` (deferred until after desktop 1.0).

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

- [Art Bible](design/art_bible.md) — adult-by-design rules, content tiers, and concept locks
- [Art Pipeline v0](design/art_pipeline_v0.md) — pinned ComfyUI runner, model lock, and LoRA gate
- [Image Generation and HITL](design/image_generation_hitl_guide.md) — hosted and local generation, the human review loop, and provenance
- [Women's Clothing Design Guide](design/womens_clothing_design_guide.md) — wardrobe vocabulary and prompt phrasing
- [Poses and Romance Scenes](design/poses_and_romance_scenes_guide.md) — pose, scene, and romance staging vocabulary
