# RP-25A review and governance record

Date: 2026-10-30. Reviewer: Codex, assigned RP-25A by the owner.

## Scope and severity review

Reviewed the RP-13 through RP-24 commit range `0384e2f..ddb233c`
against `.agent/AGENTS.md` §6, plus the subsequent RP-25 changes through
`469f2ee` that contribute to this gate check. The inventory below records
every commit in the requested range, including the bus/submodule commit.

No new CRITICAL determinism, Godot dependency in rules_core, secret, or
unapproved deletion finding was identified in that range. `rules_core` itself
is unchanged in the range. Beam search is confined to rp_sim, has an explicit
path tie-break, and has a repeat-output native test; allocations in its search
frontier are not allocations introduced into step(). Existing policies remain
on their separate path. UI target marks, HP input guards, cost colors, and
card filter categories use snapshot/catalog data for presentation; combat
transitions remain in the bridge. Localization checkers cover their documented
literal/key scope, not every possible runtime string. The UI changes carry
smoke assertions, and tooling changes carry offline cases. Feature changes
carry changelog entries; the bus-only commit is administrative.

## Findings and fixes

- **HIGH, fixed:** RP-25I `9a07a8e` used instance `tr()` in three static
  helper calls and an executable `tr()` expression in a scene property.
  Godot 4.7.2 reported static-call and resource parse failures. `91bf9ef`
  uses TranslationServer in static helpers and a Control translation key
  in the scene. Lint alone did not catch these failures.
- **MEDIUM, fixed:** the same RP-25I commit omitted six glossary keys.
  The clean-archive tooling suite failed (100 tests, one failure).
  `026faa6` synchronizes the glossary, preserves significant English value
  spaces in the glossary parser, and tests both matching spaces and drift.
- **MEDIUM, fixed:** RP-25E `cfd29e1` claimed production-ready Linux exports
  from extension CI evidence. `026faa6` corrects the audit: no export or
  distribution was proven; default 4.7.2 templates are absent on this host,
  and the release archive is absent (the script allows a debug fallback).
  Windows and playtester collection acceptance remain unverified.

## Validation

**PASS**, exit 0, clean archive of `91bf9ef543050922222ac969914567058e0a5d7b`.

```bash
PATH=/tmp/rp-25a-tools/bin:$PATH \
GODOT=/home/pkhunter/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64 \
RP_CI_LOG=/tmp/rp-25a-ci-verified.log just ci-local
```

- UTC start: 2026-10-30T15:31:05Z.
- Machine: Linux 7.0.0-42-generic x86_64.
- Godot: 4.7.2.stable.official.ed1daf0bf.
- Archive directory: `/tmp/rp-local-ci-HIyI`.
- 101 offline tooling tests, 6/6 native suites, live i18n/manifest checks,
  card/asset validators, five-policy two-game repeat comparisons, one-game
  JSONL schema checks, extension build, lint/format/import/syntax all pass.
- All eight headless smokes pass: rules core, grey-box fight, fight outcome,
  screens, P-A run, P-B run, telemetry, and packed catalog. Emitted telemetry
  also passes its Python checker. No SCRIPT ERROR or ERROR lines in final log.
- godot-cpp guard passes after native and extension builds: existing debug
  archive mtime/size `1793363124 89336264` unchanged.
- Full output: [RP-25A-CI.log](RP-25A-CI.log).
- Log SHA-256: `6736bd85d63159de39732ce396b87004988bde8df34aece83e66899db5b94024`.
- Listed dependency-install/cache/checkout steps are documented prerequisites,
  not reproduced GitHub Actions operations; this is local fallback evidence.

The literal bus command first failed because Downloads/Applications no longer
exists (exit 127). Godot 4.7.2 was found under Downloads/Apps. The next attempt
stopped on missing Ninja. Ninja 1.13.2 and gdtoolkit 4.5.0 were installed through
uv into `/tmp/rp-25a-tools`; no project dependency or system install changed.
Subsequent archived runs exposed the findings above before the final rerun.
Builds use nice 19, two jobs, and the existing godot-cpp archive, never rebuild it.

## Governance constraints

#37 remains open: local hashes and throughput do not satisfy three replay runs
on two owner desktops. #45 remains open: no Linux/Windows distribution or
playtester crash/telemetry collection is evidenced. #32 still includes owner-only
paper/editor acceptance. #43's technical criteria and its dependency on #37
must be reported separately. Nothing is pushed by this task. Project 34 cannot
be updated with the current gh OAuth token (repo/workflow/read:org/gist scopes;
read:project is absent), as anticipated in the bus task.

GitHub updates completed: evidence comments on #32, #35, #37, #38, #39, #40,
#43 and #45; closed #35, #39 and #40. #38 remains open for its explicit owner
editor-play criterion. #43 technical clauses pass locally, but its #37 dependency
remains open. `gh project view 34 --owner ACFHarbinger --format json` failed:
`authentication token is missing required scopes [read:project]`. Board changes
are BLOCKED on that scope; no authentication refresh was attempted.

## RP-13 through RP-24 inventory

| Commit | Change reviewed |
| --- | --- |
| `653dfaf` | docs(art): use the shared Comfy Desktop model store (#65) |
| `7c4384a` | docs(game): blank playtest protocol packet for both prototypes (#44) |
| `a58e742` | docs(game): design EXP-002 seed checker without running it (#54) |
| `0b381ff` | feat(art): character 1 concept references logged in the AI register (#42) |
| `d145201` | docs(i18n): English glossary of existing translation keys (#59) |
| `de4c54e` | docs(art): record the second no-LoRA style sample (#65) |
| `91a29de` | feat(game): beam-search seed checker mode for EXP-002 (#54) |
| `b4c638b` | feat(game): script the G2 cross-machine replay check (#37) |
| `4215d28` | feat(i18n): pseudo-localization check over the English CSV (#59) |
| `9391323` | feat(game): JSONL win-rate diff for EXP-003 (#57) |
| `05aaa5d` | feat(i18n): check glossary keys against strings.csv (#59) |
| `82c8e76` | feat(game): played-vs-unplayed card win-rate diff for EXP-003 (#57) |
| `f18adb9` | feat(game): check UI manifest ids for cards and enemies (#63) |
| `0f728fe` | feat(i18n): check card ids against strings.csv (#59) |
| `c507509` | feat(game): print end-HP percentiles in the EXP-003 diff (#57) |
| `bd2840b` | feat(i18n): check static tr literals against strings.csv (#59) |
| `8357453` | feat(game): cmp a short policy prefix on the P-A run (#54) |
| `9df6167` | feat(game): add the EXP-002 beam runner without the 10k grid (#54) |
| `015b323` | feat(i18n): check variable-held translation keys (#59) |
| `84299e0` | docs(game): check the rp_sim decisions JSONL schema (#40) |
| `f274b31` | ci(game): run the 2-game policy prefix cmp (#54) |
| `6d33b49` | fix(game): prefer the local rp_sim in the cross-machine replay (#37) |
| `eabc213` | fix(game): show the manifest tier in the card inspector (#64) |
| `f4b637c` | fix(game): name the fight from the snapshot encounter id (#64) |
| `4c8466f` | feat(game): check rp_sim game JSONL rows (#37) |
| `12a4ca2` | fix(game): number enemy cards from 1 (#64) |
| `20eaf0d` | fix(game): format card conditions in the inspector (#64) |
| `32f6075` | docs(art): keep the character-1 provenance log (#42) |
| `9100cc9` | ci(game): run the live i18n and manifest checks (#59) |
| `3a75302` | fix(game): mark an unplayable card cost (#64) |
| `95bdf9e` | fix(game): name the encounter on the result panel (#64) |
| `fdc053a` | ci(game): check one greedy game JSONL schema (#37) |
| `c8181f1` | fix(game): lift hovered and armed hand cards (#64) |
| `b2a3f2b` | fix(game): mark armed targets on enemy cards (#64) |
| `baf3db6` | fix(game): reject a dead enemy target (#64) |
| `6759780` | fix(i18n): key the settings resolution and scale labels (#59) |
| `64cae7e` | fix(game): dim the hand while a card is armed (#64) |
| `ddb233c` | docs: record the agent bus through RP-24 |
