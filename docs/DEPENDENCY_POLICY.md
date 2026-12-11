# Dependency Policy

1. **Prefer the standard library** before adding a new dependency.
2. **Pin exact or compatible-release versions** in `pyproject.toml`/`Cargo.toml`/Gradle manifests; never depend on a floating `latest`.
3. **One dependency, one purpose.** Don't add a second library that overlaps an existing one's functionality without removing the old one.
4. **License check.** New dependencies must use a license compatible with this repository's [AGPL-3.0 license](../LICENSE) (GPL-compatible, MIT, Apache-2.0, BSD are fine; proprietary or source-available-only licenses are not).
5. **Security.** Dependabot and the [security workflow](../.github/workflows/security.yml) run `cargo audit` and `pip-audit` automatically; high-severity findings block merge.
   - _Exception (owner-approved, 2026-09-04):_ the M1b memory-embedding stack (`sqlite-vec`, `fastembed`/`ort`) may merge with known high-severity advisories, provided each one is tracked with a remediation plan under issue #262. Scoped to those crates only.
   - _Re-eval (2026-09-19, #262):_ `cargo audit` reports no high-severity RUSTSEC on those crates. `rustls` 0.23.45 clears `RUSTSEC-2026-0285` (Medium) on the `ureq` / `hf-hub` path. Re-run at each `fastembed` / `sqlite-vec` / `ort` release. (These crates left with `crates/hub` in lane R2.)
6. **Major version bumps** get a dedicated PR with a changelog entry, reviewed separately from feature work.
7. **Dashboard charts stay hand-rolled** (U26). The D6 `three` exception ([#387](https://github.com/ACFHarbinger/Coding-Assistants/issues/387)) left with the React UI in lane R2.
