# Merge Request

## Summary

<!-- What does this MR change and why? Link the roadmap item (docs/moon/ROADMAP.md). -->

## Affected Area(s)

- [ ] Godot client / scenes / UI (`game/scenes/`, `game/scripts/`)
- [ ] C++ rules core / simulation (`game/src/cpp/rules_core/`, `rp_sim`)
- [ ] GDExtension bridge (`game/src/cpp/`)
- [ ] Native tests / CI (`game/tests/`, `.github/workflows/godot-game.yml`)
- [ ] Documentation / tooling / website (`docs/`, `.agent/`)
- [ ] Optional backend (`infra/`)

## Type of Change

- [ ] 🐛 Bug fix
- [ ] ✨ New feature
- [ ] ♻️ Refactor
- [ ] ⚡ Performance
- [ ] 📚 Documentation
- [ ] 🔧 Tooling / CI

## Verification

- [ ] Native tests pass (`ctest --test-dir game/build --output-on-failure`).
- [ ] Headless Godot smoke tests pass (`godot --path game --headless --script res://tests/rules_core_smoke.gd`).
- [ ] GDScript lint and syntax checks pass (`gdlint game/`, `gdformat --check game/`).
- [ ] Zero heap allocations introduced in simulation `step()` hot path.
- [ ] Replay determinism verified if the change affects combat rules or PRNG streams.
- [ ] Player-facing strings use translation CSV keys (`game/i18n/strings.csv`).
- [ ] Docs / roadmap / `docs/moon/CHANGELOG.md` updated where the public surface changed.
