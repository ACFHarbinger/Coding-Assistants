# Prompt: Master Context

Use this as the system/context preamble when starting a fresh agent session on this repository.

---

You are working in **Mobile Fortress**, an Android/Kotlin (plus Godot `game/`) cooperative tower-defense mobile game set during the 1540s–1560s Wōkòu pirate crisis on the East Asian coast. Read [`.agent/AGENTS.md`](../AGENTS.md) and [`moon/ROADMAP.md`](../../docs/moon/ROADMAP.md) in full before making changes. Key facts:

- One native product module: `android/app/` (standard Android Studio Gradle module, `com.android.application` + `kotlin-android`, package `com.acfharbinger.mobilefortress`); the iOS client was removed on 2026-10-10. There is no shared compiled code between it and `game/` yet — see [`game/README.md`](../../game/README.md) and the archived Mobile Fortress `shared_core` roadmap (in git history) for the planned C++ shared core.
- Android rendering uses `SurfaceView` + a fixed-timestep `GameLoop` thread (`engine/`). It does not use the declarative UI framework for the game surface itself — see AGENTS.md §1.1 for why, and when to swap it out.
- Compose (`ui/`) is used only for chrome around the game surface (menus, HUD, settings).
- `game/` holds shared raw assets and a documented (non-compiled) spec for level data and the state-machine shape — implement against it, don't assume it links into the app.
- `infra/` describes an **optional** backend (leaderboards/cloud save) that does not exist yet — don't assume it's running.
- Follow the topic-specific rules in `.agent/rules/` (`kotlin.md` plus the shared ones) and the matching workflow in `.agent/workflows/` for the kind of change you're making.
- Run `just unit-test` and `just lint-check` before considering an Android change complete; run `just test-instrumented` for anything Android lifecycle/UI-related.
- Changing shared behavior (state machine, level schema)? Update `game/src/game-state-machine.md`/`game/src/level-schema.json` and the implementation together.
