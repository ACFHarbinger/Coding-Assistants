# RP-27H — art desk audit and string-key triage

Date: 2026-11-06. Source reviewed: `1397793` (RP-27G landed), issues #65 #59.
Agent: mistral. Scope: `control/**`, the Tauri shell, `game/i18n/strings.csv`,
`game/tests/tools/**`, `control/test/**`. No `dashboard/` files touched.

## Part 1 — `control/` and the Tauri shell vs AGENTS.md

Method: read every file under `control/src/` (31 modules) and
`dashboard/src-tauri/src/`, plus `tauri.conf.json`, `capabilities/default.json`,
`control/config/default.yaml`, and the desk tests; then `just art-test`
(22 tests OK after this change, was 21) and grep sweeps for egress, secrets,
subprocesses, and repo writes.

| # | Check | Result | Severity | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Loopback-only bind | PASS | — | `server.py` `serve()` and `main()` both `raise SystemExit` for any host outside `{127.0.0.1, localhost, ::1}`; `control/test/test_server.py::test_refuses_open_bind`; Tauri `lib.rs` spawns the API with `--host 127.0.0.1` and only probes `127.0.0.1:8877`; `config/default.yaml` is loopback |
| 2 | No network egress | PASS | — | Only three outbound paths, all loopback: ComfyUI probe (`jobs.py::_loopback_url` rejects non-loopback hosts, credentialed URLs, and non-http(s) schemes), llama.cpp assist (`assist.py` hardcodes `127.0.0.1`, ports 9932/9933), Tauri→desk (`127.0.0.1:8877`). No `subprocess`/`os.system` anywhere in `control/src` or the shell. Regression added: `test_comfy_url_must_be_loopback_without_credentials` |
| 3 | No secrets | PASS | — | No keys/tokens/passwords in `control/src`, the shell, or `control/config/default.yaml`; root `.env.example` holds placeholders only; the job log's tokens never touch the desk |
| 4 | No writes outside the art tree | PASS | — | Every write site (`jobs.py`, `drafts.py`, `sets.py`, `studio.py`, `economy.py`, `stats.py`) resolves under `$ROGUE_PLAY_DATA` (`data_root()`); repo paths are read-only; `test_jobs.py` asserts `game/` receives no PNG; `promote()` stages only into `desk/ready/` |
| 5 | T0 review only, no T1/T2 paths | PASS | — | No T1/T2 code paths exist; `artgate.py` screens job prompts, captions, and tags; `bible.py` states the desk does not write into `game/` |
| 6 | Human accept cannot be bypassed by an API call | PASS | — | `decide_job` is the only decision endpoint and writes only to `$ROGUE_PLAY_DATA/artlab/{approved,rejected}`; no endpoint writes into `game/` at all, so no API call can land an unreviewed asset in the game tree; `accept_draft`/`accept_variant` only queue jobs whose prompts re-pass `screen_prompt`; `test_operations.py::test_studio_queues_only_after_accept` |
| 7 | Nothing enables the refused LoRA `BANNED_STYLE_LORA` | PASS | — | No `control/` code path references or enables a LoRA: `create_job` accepts only workflow names listed from disk; `check_workflows` fails any workflow referencing a model outside the lock's `models`; the file sits in `models.lock.json` `excluded_models` with sha256 + reason, and `run_batch.py::screen_lora` enforces `lora_policy.deny_tags` (RP-25C tests 10/10) |

No CRITICAL or HIGH findings, so no `control/**` fixes were required; one
regression test was added anyway to lock the egress invariant (row 2).

Informational (not fixed — outside this task's fix paths, no violation):

- LOW — `dashboard/src-tauri/tauri.conf.json` sets `"csp": null`. The shell
  itself opens no non-loopback host and the bundled frontend references no
  remote URLs, but a CSP would harden the webview. Owner/team-lead call.
- LOW — the loopback API carries no auth token; any local process can drive
  it. Acceptable for a single-user local desk because no endpoint can write
  into `game/`; noted so the boundary stays explicit.
- LOW — `check_workflows` reports a reference to an excluded model only as
  "unknown model reference"; it still blocks the workflow, but the message
  does not say "refused".

## Part 2 — triage of the 103 unreferenced `strings.csv` keys (from RP-26H/RP-26I)

Reproduced with `game/tools/i18n/audit_string_keys.py`: 240 CSV keys, 137
static references (script literals, held variables, scene text), 103
unreferenced. Classification:

| Class | Count | Keys | Verdict |
| --- | --- | --- | --- |
| Dynamically built: `card.<id>` / `card.<id>.text` | 56 | 28 catalog card ids (P-A 20, P-B 8) | Keep — built by `tr("card." + card_id)` in `card_frame.gd`, `card_browser.gd`; guarded by `check_card_strings.py` |
| Dynamically built: `card.<id>_<face>.text` | 16 | 8 two-faced P-B cards × composure/abandon | Keep — built in `card_face.gd::face_text`; guarded by the face regressions |
| Dynamically built: `card.effect.<type>` | 13 | catalog effect rows | Keep — built in `card_catalog_view.gd`; guarded by the effect regression |
| Dynamically built: `card.target.<target>` | 2 | `all_enemies`, `self` | Keep — built in `card_browser.gd:244`; new target regressions added |
| Provably unused | 17 | `battle.card`; the 16 base face keys `card.<id>_<face>` (no `.text`) | Removed |

The removals are safe because no `.gd` literal, no scene `text =` property,
and no string concatenation references them: the only `"_" +` builder in the
codebase appends `.text` (`card_face.gd:67`), and `battle.card` is distinct
from the statically used `battle.card.unplayable`.

Changes:

- `game/i18n/strings.csv` and `game/i18n/GLOSSARY.md`: removed the 17 keys
  (240 → 223 keys; `check_glossary.py`, `check_tr_keys.py` (136 static keys),
  `check_card_strings.py` all pass).
- `game/tests/tools/test_audit_string_keys.py`: new
  `test_every_csv_key_is_referenced_or_catalog_dynamic` (every CSV key is
  either statically referenced or required by the card catalog — the guard
  that keeps the unreferenced count at exactly the dynamic families) and
  `test_rp27h_orphans_were_removed`.
- `game/tests/tools/test_check_card_strings.py`: new target-family
  regressions `test_missing_target_key_exits_nonzero` and
  `test_missing_target_defaults_to_self` (card id, face, and effect families
  already had regressions from RP-26I).
- `control/test/test_jobs.py`: new loopback/credential egress regression.

Verification: 128 offline tooling tests run (`python3 -m unittest` over
`game/tests/tools`); the only failure is the pre-existing
`test_ci_parity.py::test_every_headless_smoke_is_scheduled_in_both`
(`build_stamp_smoke.gd`, `first_run_notice_smoke.gd` not yet scheduled in both
runners — grok's RP-27A/27C follow-up, reproducible on `1397793` without this
change; workflows are outside this task's paths). `just art-test`: 22 tests
OK, benchmark OK, layout OK.

Could not run here: the headless Godot smokes (no local Godot binary) and the
Dependabot run itself (only GitHub can trigger it); the next "uv in /docs/deck"
run should find Pillow 13.0.0 unaffected and pass.
