# Application Release Checklist

A manual pass for cutting an Android (`android/` RemoteLauncher) release from
this repository. The Tauri desktop bundles (`.deb`, AppImage, `.msi`, NSIS)
went with the Tauri app in lane R2; the dashboard has no packaged release
yet. It pairs with the automated `.github/workflows/release.yml` job; this checklist covers the steps that need
a human decision or a real machine. The docs website has its own checklist in
[`website/RELEASE_CHECKLIST.md`](website/RELEASE_CHECKLIST.md).

## 1. Pre-release

- [ ] **Version bump.** `just release::bump <semver>` writes
      `android/app/build.gradle.kts` (`versionName` + derived `versionCode`) and
      `control/src/agents/a2a/server.py` (`VERSION`, which the A2A card reports and
      `test_a2a_server.py` ties to the Android version). It does **not** commit — review
      the diff before committing.
- [ ] **Changelog freeze.** Move the `## [1.0.0]` marker from
      `- Unreleased` to a dated `[X.Y.Z] - YYYY-MM-DD` heading in
      `docs/moon/CHANGELOG.md`. Do not delete history.
- [ ] **CI green on `main`.** Confirm `ci.yml` passes before tagging.

## 2. Tag convention

- Cut a `vX.Y.Z` **annotated** tag on `main`, e.g. `git tag -a v1.0.0 -m "v1.0.0"`.
- Push the tag: `git push origin vX.Y.Z`. Pushing it triggers
  `.github/workflows/release.yml`.

## 3. Dry run

- Dispatch `.github/workflows/release.yml` manually with `dry_run: true`
  (GitHub Actions → Workflow → Run workflow). This builds the APK and AAB and
  uploads the artifacts but **skips publishing** the GitHub Release — equivalent
  to `workflow_dispatch` with the publish step gated off.
- Confirm both artifacts build and the job goes green before a real tag push.

## 4. Artifact review

The `release.yml` job publishes a **draft** GitHub Release. Confirm both
artifacts are attached:

- [ ] `.apk`
- [ ] `.aab`

Artifacts are written under `android/app/build/outputs/**`.

## 5. Smoke-test matrix

Test each artifact on a real machine before publishing the draft:

- [ ] **APK** sideload (a real device with USB debugging / `adb install`).
- [ ] **AAB** via
      `bundletool build-apks --bundle <app>.aab --output <app>.apks --ks <release.jks> --ks-key-alias <alias> --ks-pass pass:<pass> --key-pass pass:<pass>`.

## 6. Publish and post-publish

- [ ] Promote the draft GitHub Release to public (or keep as a pre-release).
- [ ] Announce the release.
- [ ] Close the GitHub milestone associated with `v1.0.0`.

## 7. Known v1.0 caveats

- **Android signing requires secrets.** The release build reads a signed
  `assembleRelease`/`bundleRelease` from CI secrets
  (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`,
  `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`). A local unsigned
  `assembleRelease` will not produce a store-signed artifact — set
  `keystore.properties` (git-ignored) locally or rely on CI.
