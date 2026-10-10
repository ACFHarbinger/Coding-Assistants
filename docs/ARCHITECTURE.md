# Architecture

> **TODO:** Expand with Mobile Fortress' actual fortress-defense/multiplayer architecture as it's implemented beyond the current inherited client skeletons — see [`moon/ROADMAP.md`](moon/ROADMAP.md) and the archived Mobile Fortress `shared_core` roadmap (in git history). This page should stay in sync with the actual `android/app/` module.

## Overview

Mobile Fortress ships one native client — an Android application module (`android/app/`, standard `com.android.application` + `kotlin-android` Gradle setup) — plus the Godot project and shared-assets/spec module (`game/`, see `game/README.md`). The iOS client was removed on 2026-10-10. The Android client renders its game surface on a dedicated per-frame update loop (`SurfaceView` + a fixed-timestep thread) decoupled from its UI chrome; menus/HUD/settings around that surface use Jetpack Compose. An **optional** lightweight backend (`infra/`) can be added later for leaderboards or cloud save — the app runs fully offline without it.

## Android Module Boundaries (`android/app/`)

| Module | Responsibility |
| --- | --- |
| `MainActivity.kt` | Hosts `GameView`, wires Android lifecycle callbacks to the game loop, handles save/restore. |
| `GameView.kt` | `SurfaceView` + `SurfaceHolder.Callback`; owns the `GameLoop` thread's lifecycle. |
| `GameLoop.kt` | Fixed-timestep update/render thread, independent of Activity/View lifecycle beyond the `SurfaceHolder` reference it's given. |
| `engine/GameEngine.kt` | Orchestrates entity update/render each tick; owns the entity collection. |
| `engine/GameState.kt` | Serializable snapshot of game progress; save/restore boundary. |
| `engine/entities/` | Individual game objects (e.g. `Ball.kt`), each implementing `update()`/`render()`. |
| `ui/` | Jetpack Compose screens (main menu, pause, settings) — never part of the render loop. |

## Shared (`game/`)

Raw assets (`game/assets/`) and a documented-but-not-compiled spec (`game/src/`) for the level-data shape and the state-machine shape the client implements. See `game/README.md` and the archived Mobile Fortress `shared_core` roadmap (in git history) for what's real today vs. a future KMP/C++ option.

## Data Flow

**Android:**

```
Activity lifecycle ──▶ GameView (SurfaceView) ──▶ GameLoop thread
                                                        │
                                          ┌─────────────┴─────────────┐
                                          ▼                           ▼
                                   GameEngine.update()         GameEngine.render()
                                          │                           │
                                   engine/entities/*            Canvas draw calls
                                          │
                                   GameState (save/restore, on pause)
```

## Rendering Approach

See [ADR 0002](adr/0002-rendering-approach.md) for the Android rationale (`SurfaceView` + `Canvas` over Compose Canvas or a full game engine) ([ADR 0003](adr/0003-ios-rendering-approach.md), the iOS counterpart, is superseded), plus [`.agent/AGENTS.md`](https://github.com/ACFHarbinger/Project-Mobile-Fortress/blob/main/.agent/AGENTS.md) §1.1 for when to swap it out.

## Optional Backend

If leaderboards or cloud save are added, the app talks to the backend only through a documented REST API (add the schema here once it exists) — never by reaching into backend internals. See `infra/global/docker/README.md`, `infra/global/k8s/README.md` for the optional deployment scaffolding.

## Architecture Decision Records

Significant, hard-to-reverse decisions are recorded under [`docs/adr/`](adr/0001-record-architecture-decisions.md) using the [Michael Nygard ADR format](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions).
