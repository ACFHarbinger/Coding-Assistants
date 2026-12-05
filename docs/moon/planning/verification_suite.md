# Verification suite

Offline checks for the contracts and pure logic that CI does not cover.
`just verify` runs them. It does not replace `.github/workflows/ci.yml`, and
it does not try to make that workflow green.

## What CI already runs

| Workflow | What it runs | Gap |
| --- | --- | --- |
| CI, frontend | Source-length check, `npm ci`, lint, production build | Does not run `npm test`. `just verify` does. |
| CI, Rust | `cargo fmt --all --check`, `cargo clippy -D warnings` and `cargo test` in `src-tauri/` | Crates outside `src-tauri/` are not tested here. |
| CI, Android | `./gradlew ktlintCheck test` | Covered by CI. |
| Docs | Website `npm test` and `npm run build` when `docs/**` changes | Does not check relative links in the rest of the repo. |
| Pre-commit | eslint, clippy, ktlint, lychee on changed Markdown | Lychee is not a CI job. |

Hub, the CLI, the TUI, and the desktop already have large unit suites. The
holes are the gates around them, and a few pure functions those suites never
called.

## What `just verify` runs

| Check | Catches |
| --- | --- |
| IPC commands | A `invoke("name")` in `src/` whose name is not in `tauri::generate_handler!` in `src-tauri/src/invoke.rs`. |
| Tauri schema | `tauri.conf.json` missing `productName`, `identifier`, `build.frontendDist`, or an icon file; a capability file with an empty `windows` or `permissions` list. |
| Doc links | A relative link in `docs/`, `README.md`, `AGENTS.md`, `.agent/AGENTS.md`, or `git/CONTRIBUTING.md` whose target is not on disk. |

Known IPC misses are listed in `tools/verify/ipc_baseline.txt`. The check
fails when a new miss appears, and it fails when a listed name is no longer
a miss, so the list cannot go stale quietly. A type argument that spans
lines (`invoke<{ ... }>\\n("name")`) is still a call: the checker reads
through that argument, and its self-test fails if an unregistered name
written that way is ignored.

`just verify` also runs `npm test`. The Verify workflow installs Node and
runs `npm ci` first, so a failing Vitest suite fails that job.

When `tools/verify/units.sh` is in the tree, `just verify` runs it too.
That script is the pure unit set: turn-marker precedence, the memory prompt
budget, and `cargo test -p hub --lib`. `rustc --test` covers the first two,
so they do not need GTK or a compiling Tauri crate. Hub's keyring
secret-service backend does need `pkg-config` and `libdbus-1-dev`. The
Verify workflow and the Verify units workflow both install those packages
before the script. The Verify units workflow runs the same script.

## Left open

| Id | Work |
| --- | --- |
| VS-04 ([#428](https://github.com/ACFHarbinger/Coding-Assistants/issues/428)) | Retire the six names in `ipc_baseline.txt`. The Channels tab calls `hub_*_channel_workspace`; the registered commands are `claude_channel_connect`, `claude_channel_is_connected`, `claude_channel_rename_workspace` (`name`, not `displayName`), and `claude_channel_delete_workspace`. Journal audit calls `hub_approve_audit_event` / `hub_quarantine_audit_event`; the registered commands are `hub_approve_audit` / `hub_quarantine_audit` and take `id`. |
| VS-06 ([#430](https://github.com/ACFHarbinger/Coding-Assistants/issues/430)) | Drive `AgentSystem::interactive_completion` with a fake model client: `[[ASK_USER]]` waits, `[[ASK_AGENT]]` requires `APPROVED`, a malformed ask-agent is a system note, and the write bridge stops at its step cap. |
| VS-07 ([#431](https://github.com/ACFHarbinger/Coding-Assistants/issues/431)) | Check capability permission names against Tauri's generated schema. `src-tauri/capabilities/default.json` points at `../gen/schemas/desktop-schema.json`, which is not in git. |

Recorded from `main` at `e90f07a5`. CI run
[47564311057](https://github.com/ACFHarbinger/Coding-Assistants/actions/runs/47564311057)
failed all three jobs: `npm ci` reported no `package-lock.json` even though
that file is tracked; `cargo clippy` failed on unresolved `async_openai`
imports (`Client` gated by the `_api` feature, chat-completion types, and
`CompletionUsage`); Android failed because Android Gradle Plugin 8.2.0 is
older than 8.5.2. Those three failures were fixed in #436. The table above
describes `main` after that fix.
