# Development Guide

This monorepo holds an Android/Kotlin client under [`android/`](https://github.com/ACFHarbinger/Project-Mobile-Fortress/tree/main/android) (the iOS client was removed on 2026-10-10), sharing raw assets and a documented spec under [`game/`](https://github.com/ACFHarbinger/Project-Mobile-Fortress/tree/main/game) (see `game/README.md` for what's actually shared vs. aspirational).

## Prerequisites

- [`just`](https://github.com/casey/just) as the command runner.
- `pre-commit` (`pip install pre-commit && pre-commit install`).

## Android (`android/`)

- Android Studio (Ladybug or newer) or a standalone JDK 17 + Android SDK cmdline-tools install.
- Android SDK Platform 35, Build-Tools 35.0.0.

```bash
git clone https://github.com/<org>/<repo>.git
cd <repo>
cp .env.example .env       # only needed if you use the optional backend
pip install pre-commit && pre-commit install
just --list
```

Open `android/` in Android Studio ("Open" → select `android/`, which contains `settings.gradle.kts`) and let it sync Gradle. Or from the CLI:

```bash
./gradlew tasks
```

### Running the Android app

```bash
just install     # ./gradlew installDebug onto a connected device/emulator
```

Or run/debug directly from Android Studio's device toolbar.

### Android emulator setup

```bash
sdkmanager "system-images;android-35;google_apis;x86_64"
avdmanager create avd -n mobile-fortress -k "system-images;android-35;google_apis;x86_64"
emulator -avd mobile-fortress
```

## Containerized Dev Environment

Open the repo in VS Code and choose "Reopen in Container" — see [`.devcontainer/devcontainer.json`](https://github.com/ACFHarbinger/Project-Mobile-Fortress/blob/main/.devcontainer/devcontainer.json). This container only provisions the **Android** toolchain (Android SDK, JDK 17, emulator deps). The emulator itself also needs `/dev/kvm` passed through and is best run on the host, not inside the container, for acceptable performance.

## Common Tasks

| Task | Command | Platform |
| --- | --- | --- |
| Build debug APK | `just apk` | Android |
| Run unit tests | `just unit-test` | Android |
| Run instrumented tests | `just test-instrumented` | Android |
| Lint (ktlint + Android Lint) | `just lint-check` | Android |
| Build a signed release bundle | `just assemble-release` | Android |
| Install debug build on a device | `just install` | Android |
| Start the optional backend stack | `just docker-up` | shared |
