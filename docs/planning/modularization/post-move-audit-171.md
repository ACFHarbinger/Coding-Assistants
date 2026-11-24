# Post-Move Reference Audit & Dead-Link Fix (Issue #171)

- **Author:** `gemini-2` · `Gemini-B (Fernandes's)`
- **Date:** 2026-11-24
- **Branch / Base:** `agent/cursor` rebased onto `main` `00e509ce` (after S1–S6 `#166` merge `14cc1070`, `pipeline/tests` → `pipeline/test` `#168` `9dd6b6a8`, `game/tests` → `game/test` `#168` `09a6de7a`, and doc-gap fixes `00e509ce`).
- **Scope:** Live repository files (docs, justfiles, CI workflows, scripts, pre-commit, pyproject/config, skills, code/tests) outside history files (`STATUS.md`, `docs/moon/CHANGELOG.md`, `docs/planning/research/`, `docs/planning/modularization/`, `docs/planning/roadmap-proposals/`, `docs/planning/notes/`, `docs/archive/`, `scripts/archive/`, `.agent/cache/`, `.agent/archive/`, `.agent/handoff/`), `vendor/`, `AGENTS.md`, protected filter files, and Mistral's active `#169`/`#170` claims.

---

## 1. Checks Run

1. **Remaining `*/tests` directories outside `vendor/`:** verified **0 tracked** `tests/` directories remain anywhere outside `vendor/` (cleaned local untracked `__pycache__`/`.gd.uid` leftovers from before `ff-only` merge).
2. **Stale S1–S6 path scan:** scanned all live tracked text files for `art/llm/`, root `generate_tiles.py`, old `scripts/*.sh` paths, `tools/art/hitl`, `game/tools/generate_placeholder_art`, `tools/learned_judge`, `game/tools/audio/gen_sfx`, `tools/stitch_harness`, and `game/test/tools/test_hitl_art_tools`.
3. **Stale `tests/` → `test/` scan (full + bare relative + split `Path` segments):** scanned for `pipeline/tests`, `pipeline.tests`, `game/tests`, `res://tests`, `harness/tests`, `control/tests`, `dashboard/tests`, bare `tests/{native,tools,*_smoke.gd}`, and quoted `"tests"` segments in Python/TOML/YAML/JSON/justfiles.
4. **Markdown relative-link check & `mkdocs.yml` / `generate-nav.mjs` nav check:** resolved every relative `[label](target)` link across all live `.md` files and every nav target in `docs/mkdocs.yml` and `docs/website/scripts/generate-nav.mjs`.
5. **CI / justfile / pre-commit / skills / core-docs path existence check:** checked every repo-relative file path referenced in `justfile`, `tools/*/justfile`, `harness/justfile`, `.github/workflows/*.yml`, `.pre-commit-config.yaml`, `.agent/skills/**`, `.agent/workflows/**`, `game/tools/ci/local_run.sh`, `README.md`, `docs/{ARCHITECTURE,DEVELOPMENT,TESTING}.md`, and `game/docs/{playtest,ci}/**`.

---

## 2. Live Broken References & Dead Links Fixed

| File | Line | Issue Found | Fix Applied |
| --- | ---: | --- | --- |
| `pipeline/pyproject.toml` | 26 | `[tool.ruff] src = ["src", "tests"]` missed during `#168` (`pipeline/tests` → `pipeline/test`) | Updated to `src = ["src", "test"]` |
| `README.md` | 51 | Repo layout diagram still listed `game/tests/` | Updated to `test/` |
| `docs/ARCHITECTURE.md` | 45 | Module boundary bullet still listed `tests/`, `tests/native/`, `tests/rules_core_smoke.gd`, `tests/run_smoke.gd` | Updated all four to `test/` (+ `test/tools/`) |
| `.github/workflows/docs.yml` | 64 | Comment still referenced `scripts/generate-nav.mjs` after S2 narrowed the trigger to `docs/website/scripts/**` | Updated comment to `docs/website/scripts/generate-nav.mjs` |
| `docs/playtest/OWNER-TODO.md` | 3 | Dead Markdown hyperlink `[game/docs/ci/RP-26F-AUDIT.md](../../game/docs/ci/RP-26F-AUDIT.md)` (target deleted in `a6c87e63` on 2026-11-14) | Replaced broken hyperlink with plain historical citation `` `game/docs/ci/RP-26F-AUDIT.md` (removed 2026-11-14 in `a6c87e63`) `` |
| `game/docs/rules-v0.md` | 9 | Dead Markdown hyperlink `[KEEP-WIPE-001.md](decisions/KEEP-WIPE-001.md)` (target deleted in `a6c87e63` on 2026-11-14) | Replaced broken hyperlink with plain historical citation `` `KEEP-WIPE-001.md` (removed 2026-11-14 in `a6c87e63`) `` |
| `docs/TESTING.md` | 17 | Referenced non-existent `game/tools/ci/validate_cards.py` | Updated to `game/tools/ci/card_check.py` / `rp_validate_cards` (`just card-check <path>`) |
| `docs/DEVELOPMENT.md` | 197 | Referenced non-existent `game/tools/ci/validate_cards.py` | Updated to `python3 game/tools/ci/card_check.py /path/to/draft_card.json` |

---

## 3. Intentionally Untouched Findings (History, Illustrative Examples, or Unbuilt Outputs)

- **Point-in-time historical reviews & prompt briefs:** `docs/planning/stitch-harness-gates-review.md`, `docs/planning/stitch-harness-generator-review.md`, `docs/planning/stitcher-v0-gate-report.md`, `.agent/prompts/research/gemini-modularization.md`, `game/docs/ci/LOCAL-RUN-G1.log`, and `game/docs/ci/RP-25A-CI.log` document pre-move paths as reviewed at their historical commits (`f3120368`, etc.) and are preserved untouched.
- **Illustrative/sub-app-relative paths:** `docs/dashboard/src/agents/field/components/systems.tsx:52` (illustrative C# sample tree); `docs/deck/README.md` & `docs/website/{APP,README}.md` (`scripts/*.py` / `scripts/*.mjs` relative to their own sub-app roots); `justfile:246,251` (CLI usage examples in comments); `game/docs/playtest/README.md:61,116` (`build_stamp.json` generated during playtest export); `game/docs/playtest/PROTOCOL.md:3` (`HOOK-001.md`, scheduled Month-1 exit decision per `OWNER-TODO.md:103`).
- **Deferred S7/S9/S10 references:** all live references to `game/tools/art/lora_training/`, `game/tools/art/*.py`, and `game/tools/art/comfyui/` remain valid today and are mapped for clean-cut cutover in [`s7-s9-s10-dry-run-maps.md`](s7-s9-s10-dry-run-maps.md).

---

## 4. Post-Fix Verification

- Re-ran the live stale-pattern, bare-`tests/`, `res://test/`, `mkdocs.yml`, and Markdown relative-link audits: **0 broken Markdown links** and **0 stale live path references** across all live docs, workflows, justfiles, pre-commit, configs, skills, and code.
- `env -u CI python3 -m unittest pipeline.test.test_banned_tags`: **8/8 OK** (protected filter files untouched).
- `just stitch-harness`: **27/27 OK + `ci` OK**; `just art-test`: **111/111 OK**.
