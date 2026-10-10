# Dependency Policy

Minimum version requirements, pinning policies, upgrade cadence, and evaluation criteria across all technology stacks used in **Project Rogue Play**.

---

## Table of Contents

- [Version Requirements](#version-requirements)
- [Pinning Policy](#pinning-policy)
- [Upgrade Cadence](#upgrade-cadence)
- [Introducing a New Dependency](#introducing-a-new-dependency)
- [Removing a Dependency](#removing-a-dependency)
- [Security Vulnerabilities](#security-vulnerabilities)
- [Per-Stack Notes](#per-stack-notes)

---

## Version Requirements

| Stack | Runtime / Component | Minimum Version | Rationale |
| --- | --- | --- | --- |
| Game Engine | Godot Engine | 4.7.2 | Current pinned stable engine for the primary client (`docs/moon/ROADMAP.md` §1) |
| C++ Compiler | `rules_core` & `rp_sim` | C++20 | Required for modern standard algorithms, clean concepts, and standard data types |
| Build System | CMake | 3.22+ | Build system for GDExtension binaries and native test suites |
| GDExtension | `godot-cpp` | `godot-4.5-stable` | Stable GDExtension ABI target compatible with Godot 4.7.x runtimes |
| Python | Tooling & CI | 3.11+ | `gdtoolkit` (4.5.0) linting/formatting and local MkDocs documentation |
| Node.js | `docs/website` | 20 LTS | Matches `actions/setup-node@v4` in `.github/workflows/docs.yml` |
| npm | `docs/website` | 10+ | Root `package-lock.json` v3 workspace lockfile |
| Kotlin (Dormant) | Android Client | 2.0.20 | Baseline for dormant Android module |
| AGP / Gradle (Dormant) | Android Client | AGP 9.3.1 / Gradle 8.7 | Current pins are incompatible; Android tests are blocked until the toolchain is aligned |

---

## Pinning Policy

### Godot & C++ (`game/`)

- Godot version is pinned to **4.7.2** in CI (`.github/workflows/godot-game.yml`).
- `godot-cpp` is fetched via CMake at tag `godot-4.5-stable` with `compatibility_minimum = "4.5"` in `rogue_play_core.gdextension`.
- `rules_core` remains dependency-free: standard library only, with zero third-party dependencies in the core simulation loop.

### Python Tooling

- `gdtoolkit` is pinned to `4.5.0` for GDScript linting and formatting (`gdlint`, `gdformat`).
- Documentation dependencies are pinned via the root `pyproject.toml`.

### Node / npm (`docs/website`, root `package-lock.json`)

- Root `package.json` declares `docs/website` under `"workspaces"`.
- `package-lock.json` is committed at the repository root and is authoritative for `npm ci` in CI.

### Android (`android/`, Dormant)

- Dependencies live in `gradle/libs.versions.toml`, with the Gradle wrapper pinned in `gradle/wrapper/gradle-wrapper.properties`.

---

## Upgrade Cadence

| Category | Response Time | Process |
| --- | --- | --- |
| **Security vulnerability** (High/Critical) | Within 7 days | Direct PR, expedited review, verify via CI |
| **Security vulnerability** (Low/Moderate) | Within 30 days | Batched with routine dependency updates |
| **Engine patch** (e.g. Godot 4.7.x) | As evaluated | Tested against headless smoke and CTest suites before bumping |
| **Minor dependency bumps** | Bi-weekly / Monthly | Automated Dependabot PRs or routine maintenance passes |
| **Major breaking bumps** | Planned milestone | Dedicated PR, full test verification, noted in `docs/moon/CHANGELOG.md` |

---

## Introducing a New Dependency

Before introducing any new third-party dependency, verify:

1. **Necessity:** Can the required behavior be accomplished using standard C++20, standard Godot features, or existing tooling?
2. **Determinism:** For simulation dependencies, does the library guarantee deterministic, platform-independent behavior? Never introduce unseeded or platform-dependent components to `rules_core`.
3. **Footprint & Licensing:** Permitted licenses include MIT, Apache-2.0, BSD-2/3, and ISC. Avoid GPL/AGPL in libraries linked statically into proprietary or commercial game distributions.
4. **Maintenance:** Has the package had active maintenance in the past 12 months?

---

## Removing a Dependency

1. Verify that no active code paths reference the dependency (`grep -rn`).
2. Remove references from `CMakeLists.txt`, `package.json`, or the relevant manifest.
3. Verify that native CTests, Godot smoke tests, and CI workflows pass cleanly.
4. Record the removal in [`docs/moon/CHANGELOG.md`](moon/CHANGELOG.md).

---

## Security Vulnerabilities

- Dependabot monitors GitHub Actions and npm workspaces.
- Run `npm audit` on `docs/website` before documentation releases.
- In the event of an unpatchable vulnerability in an external dependency, document the CVE and mitigation in code comments and `docs/moon/CHANGELOG.md`.

---

## Per-Stack Notes

### C++ `rules_core`
The simulation core is strictly dependency-free. No external math, serialization, or container libraries may be added to `rules_core` without an explicit architectural decision.

### Godot Engine
GDExtension shared libraries must be compiled against stable ABI headers and verified in both headless and GUI environments.
