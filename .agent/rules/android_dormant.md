# Android Client — Dormant

The Android client in `android/` is **dormant** until after the desktop 1.0 (roadmap §1: mobile is ignored until then; the Swift iOS client was removed on 2026-10-10).

- Do not change `android/` as part of normal game work.
- Its package is `com.acfharbinger.rogueplay` (renamed 2026-10-10); its old Mobile Fortress lifecycle, `SurfaceView` and Compose rules were removed with this rewrite. If Android work is revived, write a new rule file for the Rogue Play client first, and check the roadmap and an ADR.
- Its CI (`ci.yml`) and `release.yml` are not part of the game gates.
