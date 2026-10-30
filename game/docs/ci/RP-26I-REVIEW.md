# RP-26I independent review

Reviewer: Codex. Date: 2026-10-30. Reviewed once, against `.agent/AGENTS.md` §6.
No CRITICAL or HIGH findings remain open after the fixes below.

## Reviewed commits

| Task | Commit | Review result |
| --- | --- | --- |
| RP-26A | `86c881f` | Recorded P-A E1 replay parameters match G2-P-A; three hashes must equal the published hash, and every subprocess must succeed. Added offline failure-path coverage. Second machine still requires the owner. |
| RP-26B | `236c448` | Opt-in defaults off and persists with strict bool loading. Mid-run opt-out failed to gate existing writes; fixed and reproduced by smoke. About paths use CSV keys. Exported logging remains unverified on disk. |
| RP-26C | `1bf7005` | Source confinement/symlink handling and settings scrub reviewed; all eight bundle fixtures pass, including no telemetry and outside symlinks. Runtime build provenance remains a medium follow-up below. |
| RP-26D | `1bc87b7` | Additional Allure display assertion compares a separate bridge snapshot and visible rail text. Existing fight/browser smokes cover outcomes and filters. Manual cursor/window/art/audio checks remain manual; display settings persist only within a process. |
| RP-26G/H | `ecc0a77` | Parity and key-audit findings below fixed. Opt-in smoke was in neither runner; both now invoke it. No translation keys deleted. |

No rules_core, rp_sim behavior, card or enemy numbers changed by the reviewed
commits or review fixes. UI additions do not apply combat rules. No new Godot
dependency in rules_core or replay mutation was introduced. No tracked file
was deleted. Each implementation slice carries a changelog entry.

## Findings resolved

1. **HIGH — RP-26B opt-out ignored during active runs.** `_active()` was
   checked only at `begin_run`. Once open, `_emit` kept appending after consent
   was withdrawn. Added a writer-level consent gate that closes the active
   file. A stopped partial run is not resumed; a new run opens a fresh file.
   The opt-in smoke reproduced both unwanted writes before the fix and now
   checks unchanged bytes, a new file, parseable rows, and persisted opt-in.
   Fix: `d5e6c14`.
2. **HIGH — RP-26G missing consent regression in CI.** The new smoke had no
   invocation in either CI runner, so equal inventories alone concealed its
   absence. Scheduled it in both and added a test requiring all headless smoke
   files to be scheduled. Fix: `1f639a2`.
3. **MEDIUM — RP-26G false parity.** The test unconditionally inserted four
   checker names and omitted game/decision JSONL and policy-prefix checks.
   Its allow-list contained job/display names rather than checker identifiers.
   Shared lexical extraction now finds 24 checker/test identities in each
   source, including schema, shell and syntax checks; there are no exceptions.
   Tests remove each Python/shell/smoke path on each side and prove detection,
   reject missing source files, and require a reason per exception.
   This is a command inventory, not a shell control-flow/YAML interpreter.
   Fix: `1f639a2`.
4. **MEDIUM — RP-26H false usage/deletion/fallback claims.** The audit skipped
   card literals and scene keys, counted `str()` as `tr()`, and duplicated
   dynamic candidates. Its output was 102 static / 128 unreferenced, unlike
   its 126 / 104 report. Corrected lexer reuse and scene handling give 127
   statically referenced CSV keys and 103 unreferenced keys; dynamic line
   candidates are 34. `card.energy` is required by the actual Energy card;
   `card.card` is not a CSV key. No key was removed. Calling tr() does not
   prevent raw-key fallback. Corrected the report and documented existing
   catalog-family negative tests. Added audit regressions. Fix: `3e1ef1e`.
5. **Coverage — RP-26A failure reporting.** Added offline tests for three
   recorded hashes, a single mismatch, equal-but-unpublished hashes, and a
   nonzero process exit despite the recorded hash; verify all three results,
   recorded-cell arguments and JSON pass/fail. Fix: `4beca80`.

## Medium follow-up and limits

**MEDIUM, open: bundle build provenance.** `playtest_bundle.py:build_info`
uses the checkout HEAD and local Godot `--version`; neither is necessarily
what produced an exported playtest log. Before distribution, the build path
should carry the runtime baked stamp into user:// and bundle that evidence,
or explicitly label the fields as collection-environment metadata. That data
handoff is beyond a factual review fix. README now states this limitation.

Bundle documentation also now distinguishes current consent from retained
old JSONL files: opting out does not delete them or exclude them from the zip.
Settings identifiers are stripped; logs and telemetry remain verbatim and may
include paths. No export, template install, Windows build, owner playtest,
second-machine replay, training, or benchmark suite was run for this review.
The replay script's hard-coded Godot lookup may report `unknown` on another
host; hash equality does not depend on that metadata. Its fallback binary
lookup can use the main checkout when a worktree has no binary; it does not
build a fresh binary or prove source/binary identity. The existing docs state
that it does not build. These limits do not establish a two-machine result.

## Verification

At `4beca80`, using the existing native extension:

- `python3 -m unittest discover -s game/tests/tools -q`: **121 tests, OK**.
  This includes all eight bundle cases, four replay-check cases, five parity
  cases and three audit cases. Expected negative-fixture diagnostics do not
  indicate a suite failure.
- Live checks: glossary **230 keys**, static tr checker **126 keys**, card
  translation families and manifest ids all pass.
- Shared CI inventory: **24 local / 24 Actions**, no differences.
- gdtoolkit **4.5.0**: gdlint and gdformat pass on the six reviewed/changed
  telemetry, settings, crash-note, acceptance and opt-in scripts.
- Godot **4.7.2.stable.official.ed1daf0bf**: all nine headless smokes pass:
  rules_core, grey_box_fight, fight_outcome, screens, run, p_b_run, telemetry,
  telemetry_opt_in, packed_catalog. The telemetry smokes invoke the JSONL checker.
- `bash -n game/tools/ci/local_run.sh` and diff whitespace checks pass.

No native source changed, so no native rebuild or godot-cpp rebuild was needed.
Final clean-archive `just ci-local`, issue acceptance, and board sync belong to
Claude's RP-26J. This review made no GitHub comments/board updates and no push.
