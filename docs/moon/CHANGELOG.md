# Changelog

All notable changes to Project Rogue Play are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Catalog directory loading goes through an in-memory `assemble_catalog` in `rules_core`. The filesystem loader and the Godot bridge both call it; the bridge lists and reads `res://` with `DirAccess`/`FileAccess` so a packed catalog loads. `packed_catalog_smoke.gd` mounts a `.pck` and loads P-A and P-B from it (#45).
- Linux playtest export builds a release `rogue_play_core` only in `game/build/export-release`, importing a prebuilt `libgodot-cpp.linux.template_release.x86_64.a`. Without that archive it copies the existing debug extension and does not call CMake. The export restores `scripts/build_stamp.json` on every exit. No release archive is present on this machine, so that build was not run (#45).
- RP-11 review: return EXP-001 acceptance to provisional because the strict probe retains numeric Allure and Climax; withdraw inferred P-B stance shares and stop the benchmark on missing authoritative stance instead of inferring measurements; generate report summaries from results. Include runtime JSON in Linux exports and require a release export template. Document unresolved packed-catalog and extension-build blockers.

- RP-10 review: correct paired experiment win rates and qualify its baseline; propagate local CI failures; separate shared file loaders into `rules_io` and resolve run resource paths; repair ComfyUI graph links, conditioning, resize inputs, URL selection and model checks. Added offline tooling and run-loader regressions.

- Gate G1 local CI fallback recorded on Godot 4.7.2 (`4.7.2.stable.official.ed1daf0bf`) for commit `43cba39`: ctest 6/6 and seven headless smokes passed. `game/docs/ci/LOCAL-RUN-G1.md` marks it provisional until a green Actions run (#32).
- Local CI replay runs the P-B headless smoke in the same place as `.github/workflows/godot-game.yml`. `game/docs/ci/LOCAL-RUN-G1.md` records the replay of `0568e4b` on Godot 4.7.1; that record is still not valid for gate G1 (#32).
- RP-9 review: isolate card previews from live run state; preserve queued card faces across stance flips and enumerate P-B targets; log exact fight seeds without overwriting repeated runs; bind encounter artwork correctly; import Godot global classes before CI syntax checks. Added native and full-run telemetry regressions.

- rules-v0 Q20 resolved (2026-10-13): the seven remaining shared primitives are Feint, Parry, Advance, Withdraw, Focus, Pressure and Recover, as drafted in `docs/prototypes/PAPER-PROTOTYPE-CARDS.md`. Added a printable cut sheet for the paper prototypes (`docs/design/print/`, 24 cards per prototype plus 4 enemies).
- UI layout brief v0 approved by the owner (2026-10-14): 1:1.6 card frame in a curved fan, click and drag targeting, enemy sprite with a character art card below, switchable P-B face presentation, Allure rail, browser from the menu and combat, Master/BGM/SFX audio.
- Art pipeline install documented with uv (`uv venv --python 3.12` and `uv pip install`) inside `vendor/ComfyUI`; every workflow graph checked against a running ComfyUI's node interfaces (#65).
- Art rule change (owner, 2026-10-14): anime LoRAs trained on adult NSFW art are allowed (ROADMAP §7, art bible §3.3). `run_batch.py` refuses a LoRA whose embedded training tags include minors or minor-coded tags. Asset manifest entries gain `production_blocker` (plus `lora`, `lora_licence`, `lora_source`); `rp_validate_assets` requires a blocker when a licence is unknown and rejects one on a production-ready asset. Model lock: six more checksums replaced with the published Hugging Face values (the RP-10E ones were wrong); sprite background removal moves to ComfyUI's built-in BiRefNet nodes, because no pinned pack provided `RembgForImage`; Impact Subpack is pinned for the face and hand detector (#65).
- Art pipeline: corrected the Illustrious XL v2.0 checksum in `models.lock.json` to the published Hugging Face value (the recorded one was wrong). Workflows gain an optional LoRA stage (off by default; the LoRA must be pinned in the lock), and sampling now runs after the LoRA, IP-Adapter and ControlNet stages so they steer the base image. The `BANNED_STYLE_LORA` LoRA is held pending the owner's decision and is not referenced (#65).
- rules-v0 §9 (run structure: HP carries between fights, everything else resets, no rewards or healing) accepted by the owner as the prototype default (2026-10-14). AI-assisted art (#65) will use Illustrious XL v2.0 through a ComfyUI workflow.
- RP-8 check: game CI lint and syntax steps skip `game/build/` (godot-cpp ships test scripts there that fail `gdlint`), matching the local `just lint-check`. Godot import sidecars (`*.import`) for the placeholder art are now tracked, so every checkout gets the same resource UIDs.
- RP-7 review: keep fight and result controls within the 720p viewport, separate card titles from art, show multi-hit and compound enemy intents, and reject asset symlinks outside the game directory. Added layout/intent smoke assertions and a native path regression test.

- RP-6 review: standalone deck validation now checks supplied combat settings through the shared catalog parser, with CLI regression coverage. Game CI builds `catalog_parts_tests`, validates P-A cards/decks, and runs the outcome/restart smoke.

- Grey-box fight uses the P-A paper deck: it loads `game/data/cards/p_a/` plus the 24-card `p_a_full` deck (combat numbers 5 draw / 3 energy / bands 3-6, the prototype defaults) through the bridge and fights encounter E1 (Sparring Partner); hand cards display their `card.<id>` translation key from `game/i18n/strings.csv`. Both outcome and grey-box smokes drive the P-A fight (#38).

### Added

- EXP-001 FINAL (#41): the strict probe is now genuinely meter-blind. `greedy_blind_strict` scores each action on a fixed-neutral copy — numeric Allure pinned to `kStrictProbeAllure = 0` (the deck's starting Allure), Climax/Break history cleared (`climax_fired`, per-enemy `skip_next_intent`), band edges widened to Neutral — so no score can depend on the real meter; an invariant regression (`test_exp001_strict_fixed_neutral`) covers Allure-scaled amounts, Neutral-band conditions, a probe-fired Climax and `afterglow`. `greedy_meter` beats it by +6.33 pp run win rate (95% CI [+5.61, +7.05]) with 30.3% of decisions differing (10,000 paired seeds; Elite ceiling-capped at +0.60 pp, 30.7% divergence). Verdict FINAL in `game/docs/experiments/EXP-001.md`.
- Linux x86_64 playtest export (`just export-linux`): version and commit on the main menu, telemetry folder path and open-folder button in Settings, a best-effort crash note next to telemetry, and `game/docs/playtest/README.md`. Template downloads are manual; RP-11 review found the no-godot-cpp-build guarantee and packed catalog loading still need fixes (#45).
- Procedural placeholder art for the eight P-B cards (360×576, `status: placeholder`, `origin: human`, tier T0) and one T0 ComfyUI `card_art` prompt each. The P-B smoke asserts `weave_strike` art is non-null. The LoRA stage stays off (#39, #65).
- P-B Stance simulation benchmark recorded in `game/docs/ci/G2-P-B.md` (10,000 games per cell across all single encounters and 3-fight runs for random and greedy, seed 1, core 0, nice 19, 3-run byte-determinism verified); greedy achieves 100% win rate on the P-B run (29.15 mean HP) vs 87.9% on P-A, stance shares withdrawn by RP-11 review pending core instrumentation. Rerun script added at `game/tools/bench/run_p_b_bench.py` (#39, #43).

- EXP-001 RP-11A measurement (#41), subsequently marked provisional by review: New `rp_sim` policy `greedy_blind_strict` probes actions on a copy with Allure pinned to the Neutral band (Composure/Abandon conditions are suppressed, but numeric Allure and Climax remain visible); `greedy_meter` beats it by +5.89 pp run win rate (95% CI [+5.18, +6.60]) with 28.2% of decisions differing on the 3-fight run (10,000 paired seeds; Elite stays ceiling-capped at +0.43 pp with 27.2% divergence). `game/tools/experiments/run_exp001.sh` now runs both blind baselines; write-up in `game/docs/experiments/EXP-001.md`.
- EXP-001 result (#41): the Allure meter is a real decision. Meter-aware greedy beats meter-blind greedy by +5.39 pp run win rate (95% CI [+4.69, +6.09]) with 27.5% of decisions differing on the 3-fight run; the Elite fight shows the same 26% divergence but a ceiling-capped +0.43 pp. New `rp_sim` policies `greedy_blind` and `greedy_meter` with a same-state blind-choice audit in the decisions stream; `game/tools/experiments/run_exp001.sh` reruns it; write-up in `game/docs/experiments/EXP-001.md`.
- ComfyUI pipeline for AI-assisted art with Illustrious XL v2.0 (#65): every model pinned by file, SHA-256, size and licence in `game/tools/art/comfyui/models.lock.json`; custom node packs pinned by commit; four staged, bypassable workflows (card art, character card, enemy sprite, background); 30 prompt files under `prompts/` with a shared T0 style block; a standard-library `run_batch.py` that validates (`--dry-run`), submits one job at a time, and writes provenance. Documented in `docs/design/art_pipeline_v0.md` with art-bible prompt/style rules. No assets generated: no ComfyUI server answered, and generation is the owner's run.
- Shared catalog directory loader in `rules_core` (`load_catalog_dir` supporting sorted card JSONs, deck files, and sibling primitive resolution) replacing duplicate copies in the bridge and simulator; whole-run simulation in `rp_sim --run <run.json>` with carried player HP, derived fight seeds, per-fight turns, and optional decision stream logging via `--decisions <path>` (#34, #43).
- Playable P-B Stance 3-fight run on the existing fight scene: main-menu prototype choice, `p_b_run.json` (E1–E3 with `p_b_full`), two-faced cards with both faces visible and a non-colour active-face mark, a stance rail that replaces the Allure rail, browser listing for the selected prototype, and `stance_changed` telemetry from bridge event 13. `p_b_run_smoke.gd` drives a P-B run to victory (#39).
- Local replay of the game CI workflow (`just ci-local`, `game/tools/ci/local_run.sh`): a clean archive of HEAD, the same steps as `.github/workflows/godot-game.yml`, reusing the existing godot-cpp library. The first record is `game/docs/ci/LOCAL-RUN-G1.md` and is not valid for gate G1 until it is rerun on Godot 4.7.2 (#32).
- Versioned local JSONL telemetry for runs and fights (`user://telemetry/<run_id>.jsonl`, schema 1): `run_start`, `fight_start`, `card_played`, `meter_changed`, `fight_end`, and `run_end`, copied from the bridge snapshot and `step` result. Logging is off under `--headless` unless the smoke enables it. `telemetry_smoke.gd` plays one fight and `check_telemetry.py` checks the file. Field tables are in `game/docs/telemetry-v1.md` (#40).
- P-A 3-fight run through `rules_core` and the bridge (`load_run`, `run_state`, `next_fight`): E1–E3 from one run seed, HP carries between fights, other combat pools reset, grey-box HUD shows Fight n / 3, and the result modal offers Next fight until the last win. Native `run_tests` and headless `run_smoke.gd` (#38, #43).
- G2 measurement on the real P-A deck: `rp_sim --deck` loads a card directory plus a standalone deck file (missing shared primitives resolve from a sibling `p_a` directory), JSONL rows gain `allure_end`, and `run_g2.sh` takes `CARDS_DIR`/`DECK`/`ENCOUNTER` overrides defaulting to the P-A deck and E1. 10,000 games per policy and encounter (E1-E3, Elite), 3-run byte-identical hashes, ~200k-500k games/min: `game/docs/ci/G2-P-A.md` (#37).
- P-B Stance deck as data: 8 two-faced hook cards under `game/data/cards/p_b/` (Weave Strike, Weave Guard, Pivot, Measured Cut, Lunge, Anchor, Tempo, Cross), full (24) and starting (10) deck JSONs under `game/data/decks/`, rules core C++ support for two-faced cards (`faces.composure` and `faces.abandon`), active face selection by Stance, target-stance flips, face-specific retain, stance passives in `apply_deck_json`, snapshot exposure of active face and both faces in hand rows, validator and native ctest coverage, and translation strings (#39).

- Card browser inspector and filters (All / Shared Primitives / Allure / cost), session-only settings (display, Master/BGM/SFX), a modal result panel, curved-fan hand, click-then-target and drag-to-aim, a central Allure rail, and combat access to the browser. `screens_smoke.gd` covers the inspector, a filter, a settings change and the result modal (#64).
- Placeholder art wired into card frame, enemy card (sprite + character card), fight arena backdrop, and main menu backdrop via AssetManifest, with ColorRect fallbacks and non-null texture smoke assertion (#63).
- Placeholder card art regenerated at 1:1.6 (360×576), enemy standing arena sprites and character art cards added to the manifest and assets directory (#63).

- Placeholder art for all 26 prototype assets: 20 distinct P-A card illustrations, four enemy portraits (E1 Sparring Partner, E2 Street Duelist, E3 Twin Blades, Elite Rival Adept), and two backgrounds (fight arena, main menu) as deterministic PNGs from `game/tools/generate_placeholder_art.py`, palette per RP-7A; every asset is recorded in the assets manifest (status placeholder, origin human, tier T0) and `rp_validate_assets` passes.
- Fight-screen theme (`game/themes/rogue_play.tres`) using the RP-7A palette roles, plus reusable card frame, enemy card, HUD strip, result panel, and themed main menu / card browser / settings screens. Grey-box fight uses the components; bridge calls are unchanged.
- Assets manifest (`game/data/assets/manifest.json`) and `rp_validate_assets`: each entry records placeholder or production-ready status, human or AI origin, and AI provenance when the origin is AI. A human placeholder SVG proves the schema. A T2 asset fails unless `depot` is `dlc`. CI runs the validator.
- UI layout brief v0 (`docs/design/ui_layout_v0.md`): anime visual direction, proposed palette roles, wireframes and bridge data bindings for all five prototype screens (main menu, fight, result modal, card browser, settings), interaction states, and accessibility standards.
- Bridge directory loading: `RulesCore.load_catalog_dir(cards_dir, deck_path)` builds a catalog from one card JSON per file plus a standalone deck file that carries the combat numbers (`draw_per_turn`, `energy_per_turn`, Allure band edges) and the `deck` id array; pile rows in snapshots now include the card `id`. New `catalog_parts_tests` cover `load_card` and `apply_deck_json` (#38).
- P-A paper deck as card JSON (20 distinct cards under `game/data/cards/p_a/`), 24-card full deck and 10-card starting deck lists (`game/data/decks/`), four encounters (E1, E2, E3, Elite Rival Adept under `game/data/encounters/p_a/`), and validator deck checks (#38).
- Prototype grammar for the P-A paper deck: heal capped at the encounter's starting HP, deterministic discard of the last n cards, exhaust, focus-next-attack, remove block, energy next turn, Climax/Break (living enemies skip the next intent and Allure drops to 5), a fight-level climax flag, a no-hit-last-enemy-phase flag, Weak as a timed percent damage mod, and looping enemy intent cycles (#38).
- Grey-box fight reports win/loss from the bridge snapshot, shows a result panel with Restart, and displays the Allure value plus its band. Headless `fight_outcome_smoke.gd` covers both outcomes and restart (#38).
- Gate G2 benchmark script (`game/tools/bench/run_g2.sh`) verifying 3-run replay determinism and single-core simulation throughput for `rp_sim` (≥1,000 games/min gate passed) (#34).
- Headless `rp_sim` CLI (`--seed --games --policy random|greedy`) writes one JSONL row per game (outcome, FNV-1a of the replay log). Catalog and encounter JSON load once per process. `rp_sim_tests` checks 20-game determinism for both policies (#34).
- Grey-box fight scene through the GDExtension: hand, energy, enemy intent, play card, and end turn all call `RulesCore.step`; headless `grey_box_fight_smoke.gd` (#35).
- Card JSON validator executable (`rp_validate_cards`), sample generic cards in `game/data/cards/` (valid and unknown-effect), native tests (`rp_validate_cards_tests`), and CI validation step; unknown effect fails (#36).
- rules_core v0: cards from JSON, per-subsystem PRNG, pure step with replay log, Allure meter and stance (#33).
- rules-v0 approved by the owner on 2026-10-12 (`game/docs/rules-v0.md` §7); the loadout, the seven remaining shared primitives and energy-banking items remain open.
- rules-v0 draft for owner review (#25); not approved.
- Week-1 rules-core skeleton: C++20 `rules_core` stub (`step`, combat and reward PRNG streams), ctest `rules_core_tests`, GDExtension `RulesCore`, `res://scenes/main.tscn`, `game/i18n/strings.csv`, and headless `rules_core_smoke.gd`. godot-cpp is pinned to `godot-4.5-stable` so the extension loads on Godot 4.7. CI builds `rules_core_tests` and runs that smoke.
- KEEP-WIPE-001 proposal written (`game/docs/decisions/KEEP-WIPE-001.md`).
- Month-one roadmap for Rogue Play (`ROADMAP.md`).
- Provenance README for the Kimi swarm research (`research/kimi-swarm/README.md`).

### Changed

- ROADMAP.md v1.5 (2026-10-13): the playable prototype moves into week 1. P-A's 20-card deck, Allure meter and T1 presentation (#38) plus a new win/lose state and restart in the grey-box fight join week 1; G1 now requires a playable P-A fight. The 3-fight run, P-B, telemetry, EXP-001, builds and art stay where they were.
- ROADMAP.md v1.4 (2026-10-13): O2 answered (P2 starts later, date TBD). Week 1–2 P2 tasks re-owned to U (mostly already done); P2's local Godot install and GUT moved to a new "P2 onboarding" block; G1/G2 may pass provisionally on a recorded local run of the CI steps while GitHub Actions is blocked; weeks 3–4 re-plan decided at G2 if the date is still TBD.
- RP-5 review: bound simulator action cycles with `--max-actions` (default 10,000 per game, outcome `timeout`), reject negative/overflowed seeds, include threshold-listener targeting in legal action search, and build simulator tests in CI. Added regressions and clarified that G2 measurements cover the local two-card sample; cross-machine replay verification remains pending.

- Fight setup is `rules_core` `make_encounter`: player HP and enemies come from `game/data/encounters/sample_encounter.json`, and the catalog deck is shuffled with the combat stream. `RulesCore.load_encounter` returns that snapshot. The grey-box scene no longer builds encounter state in GDScript (#34).
- Grey-box review fixes: End turn requests the next player turn through the bridge; hand refresh defers deletion of emitting buttons. The fight smoke exercises button signals and a second turn, and now runs in game CI.

- Card validator review fixes: preserve supplied partial-catalog values when filling defaults, reject unknown condition keys in the shared catalog loader, and cover both failures with CLI regression tests.

- Enemy block lasts until the start of that enemy's next turn (rules-v0 §7 item 21). It is no longer cleared on the player's StartTurn. Player block still clears then. Block marked retain is kept through the clear.
- rules_core keeps the play's selected enemy on every queued threshold effect, so a cascade `single_enemy` effect hits that enemy. A target that dies during resolution fizzles each later effect that still selects it (`TargetDefeated`) and the play is not rolled back: energy and the card stay spent, and earlier damage stands. Selection is still checked once, before energy, the hand, or RNG change; an already-dead or missing enemy still rejects the play (#33).
- rules_core dry-runs PlayCard, including threshold cascades, and rejects the play when a selected enemy is missing or dead. Hand, energy, stance, Allure, and enemy HP stay unchanged (#33).
- rules_core rejects combat snapshots outside documented ranges before step (Allure outside 0–10, block and hp pools outside [0, INT_MAX], a turn increment at INT_MAX), projects Allure as well as stance when checking on-play targets, and rejects negative energy_per_turn, unordered Allure bands, and non-object stance passives at catalog load. The bridge returns an error dictionary for out-of-range state integers (#33).
- rules_core rejects card costs outside [0, INT_MAX] and draw counts outside [0, INT_MAX - 8] at catalog load, spends energy by wide subtraction instead of negating the cost, and checks each on-play enemy target against the stance earlier effects on that card would produce, before energy is spent or the card leaves the hand (#33).
- rules_core v0 review fixes: catalog amounts reject scales that overflow, threshold cascades stop after 16, enemies apply attack and block intents, the bridge keeps the combat snapshot and loads the catalog once, and block, tick, and targets follow the card (#33).
- Moved the Godot bridge (`RulesCore` class) out of `game/src/cpp/rules_core/` into `game/src/cpp/bridge/rules_core_bridge.*`, so `rules_core` has no godot-cpp includes. The GDExtension still loads and the Godot smoke passes.
- Build and lint tooling for the game: `just` build recipes cap compile jobs at `JOBS` (default 2) because unbounded parallel builds of godot-cpp exhausted memory on the dev machine; the pre-commit config runs `gdformat --check` and `gdlint` on `game/` in place of the removed Android hooks.
- Codex RP-2 review: repaired deleted-document navigation and regenerated the website index, fixed JSX test extension, aligned workspace lock metadata and Android identity/version docs, and made native Just recipes reuse the CMake generator and copy the extension before smoke tests.

- Rewrote the root `justfile` and its `tools/` submodules for Rogue Play: native build and ctest (`native-build`, `native-test`), the GDExtension (`extension`), the headless Godot smoke (`smoke`), GDScript lint and format (`lint-check`, `format`), the PR gate (`check`), and `clean` for `game/build`. Android recipes are removed with the dormant client; the optional backend, docs and agent loop recipes are kept.
- Rewrote the agent instructions (`.agent/`) for Rogue Play: `AGENTS.md` v3.0 (product, Godot/C++ stack, commands, review protocol, round-RP-2 multi-agent roles), prompts, rules and workflows for `rules_core` and GDScript (Android rules marked dormant), skills for card effects, build and test, replay divergence and playtest builds, delegation notes with verified CLI forms, and the cache roster.
- Deleted the generated TypeScript API docs (`docs/api/typescript/`): they documented the old Mobile Fortress simulation API, whose source modules were removed from `docs/website/`; the typedoc generator config and `gen:api` pipeline are removed with them.
- Rewrote the docs website (`docs/website/`) for Rogue Play: product rename, `HomeView` rebuilt from `ROADMAP.md` v1.3, all Mobile-Fortress-only modules removed (old TS simulation API and its typedoc pipeline, Apollo/Aurelia/Astro islands, unit/lore/convergence content, old banner asset), dashboard routes kept as marked `TBD (owner)` placeholders with empty placeholder data files, and tests/cypress specs updated to match.
- Renamed the merged plan dashboard (`docs/dashboard/`) to Rogue Play: page title, meta description, and overview header (its data already described the Rogue Play planning round).
- Aligned pull request and issue templates (`.github/`) with the Rogue Play Godot/C++ architecture and removed legacy state machine and level schema references.
- Rewrote design documents (GDD, art bible, audio design, pitch deck, production roadmap, QA test plan, technical design) for Project Rogue Play derived strictly from `ROADMAP.md`.
- Updated top-level architecture, glossary, development, testing, troubleshooting, benchmarks, dependency policy, documentation standards, and mkdocs configuration for Rogue Play.
- Rewrote repository root `README.md` for Project Rogue Play: anime roguelike deckbuilder overview, month-one status, Godot 4.7.2 + C++20 rules_core architecture, dormant Android client, build pointers, and contribution guidance.
- Android client identity renamed to Rogue Play: package/namespace/applicationId `com.acfharbinger.rogueplay`, theme `Theme.RoguePlay`, `app_name` "Rogue Play", and the Play Store `package_name` comment in `release.yml`.
- Mobile Fortress identifiers in `game/` and the godot-game CI job renamed to Rogue Play (gdextension file, entry symbol, library names, CMake project and target, project name, vcpkg name, CI cache prefix).
- Godot pin 4.7.1 → 4.7.2 in CI, plus the gdlint/gdformat and check-only steps added; local Godot installs still need the owner to upgrade.
- KEEP-WIPE-001 applied: removed the Mobile Fortress tower-defense content from `game/` (58 files:
  scenes, scripts, sim C++, schemas, levels, assets, smoke tests, and `export_presets.cfg`). The
  build skeleton (CMake, `.gdextension`, `project.godot`, vcpkg files) is kept; the rebuild and the
  rename to Rogue Play follow. Old content stays in git history at `0673cbf` and earlier. Main's
  `godot-game` CI job and Godot project will not pass until the rebuild lands.
- `ROADMAP.md` v1.1: all work stays in `game/` (no `rogue/` project; keep/wipe review and
  Godot 4.7.1 → 4.7.2 pin bump added to week 1); Illustrious XL allowed and O3 closed after the
  user's licence review on 2026-10-10; D1, D3–D5 and the AO-DLC approach marked accepted.
- `ROADMAP.md` v1.2: folded in the Kimi swarm research (`08904cd`) where it agrees with the
  accepted decisions: Steam's Early Access refusal for "mature themes" (verified) and other store
  constraints, i18n and GDScript test/lint tooling in week 1, a 1,000 games/s stretch target,
  EXP-003 (balance regression suite), GBM run coach, MAP-Elites/NSGA-II and CP-SAT backlog items,
  a slower evidence-based art schedule, "draw first, AI second", funnel benchmarks, six new risks,
  and open items O9–O15 for the points that conflict. Swarm figures not re-checked are marked [K].
- `ROADMAP.md` v1.3: the user's decisions on O5 and O9–O15. Adult-content model kept, with a
  partial-nudity fallback and named triggers; ML/optimisation added as hook (h) in pair 4; O9
  became decision task EA-001 (full launch vs. an EA build without the mechanic); the swarm's
  wishlist gates adopted (7,000 variant rejected); no commissioned art until an evaluation fails;
  English-only demo with an MT-plus-review pipeline for zh-Hans/KO/JA at launch; Animagine XL 4.0
  allowed; mobile plan kept for review after 1.0.
- The Kimi report's eight chart images added under `reports/images/`, and its image paths fixed.

### Removed

- Mobile Fortress template roadmaps (`ROADMAP.md`, `roadmaps/*.md`), the VS10
  playtest protocol and the inherited Mobile Fortress changelog history. They
  remain in git history.
- The native iOS client (`ios/`) and its tooling. Mobile work resumes after the desktop 1.0.
