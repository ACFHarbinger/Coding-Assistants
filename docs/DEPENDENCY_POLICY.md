# Dependency Policy

1. **Prefer the standard library** before adding a new dependency.
2. **Pin exact or compatible-release versions** in `package.json`/`Cargo.toml`/Gradle manifests; never depend on a floating `latest`.
3. **One dependency, one purpose.** Don't add a second library that overlaps an existing one's functionality without removing the old one.
4. **License check.** New dependencies must use a license compatible with this repository's [AGPL-3.0 license](../LICENSE) (GPL-compatible, MIT, Apache-2.0, BSD are fine; proprietary or source-available-only licenses are not).
5. **Security.** Dependabot and the [security workflow](../.github/workflows/security.yml) run `cargo audit`/`pip-audit`/`npm audit` automatically; high-severity findings block merge.
   - _Exception (owner-approved, 2026-09-04):_ the M1b memory-embedding stack (`sqlite-vec`, `fastembed`/`ort`) may merge with known high-severity advisories, provided each one is tracked with a remediation plan under issue #262. Scoped to those crates only.
   - _Re-eval (2026-09-19, #262):_ `cargo audit` reports no high-severity RUSTSEC on those crates. `rustls` 0.23.45 clears `RUSTSEC-2026-0285` (Medium) on the `ureq` / `hf-hub` path. Re-run at each `fastembed` / `sqlite-vec` / `ort` release.
6. **Major version bumps** get a dedicated PR with a changelog entry, reviewed separately from feature work.
7. **Frontend charts stay hand-rolled** (U26). The one approved exception is the D6 collaboration view ([#387](https://github.com/ACFHarbinger/Coding-Assistants/issues/387)): runtime `three` **0.187.0** (MIT), pinned exactly in `package.json`, with dev-only `@types/three` **0.187.0** (MIT) so the canvas host typechecks. `@react-three/fiber` is not a dependency. No other view may import `three`. `pixelRatio` stays capped at 1, and a failed or lost WebGL context falls back to the 2D constellation.
