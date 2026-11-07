# RP-29C bare-runner replay of `cmake-native-tests`

Record of two local runs on 2026-11-07. `game/tools/ci/ci_bare.sh` replays the
`cmake-native-tests` job of `.github/workflows/godot-game.yml` step by step in a
bare PATH that mirrors the GitHub runner: the ubuntu-latest base tools plus the
apt-installed `cmake`, `ninja-build`, `g++`, and `git`, with `python3`
preinstalled. `just`, `uv`, `uvx`, `godot`, and `godot4` are explicitly denied
and the script fails if any of them leaks into the bare PATH, because the job
never installs them. That is the environment in which the remote job failed
before RP-29A with `FileNotFoundError: 'just'`.

Usage: `./game/tools/ci/ci_bare.sh [ref]` (default `HEAD`). The run works on a
clean `git archive` of the ref in a temp dir, so the working tree is untouched.
It never configures or compiles godot-cpp: the existing
`game/build/bin/libgodot-cpp*.a` is reused through a CMake dependency provider,
and a stamp guard fails the run if the library changes. No downloads.
Logs: `RP_CI_BARE_LOG` (default `/tmp/rp-ci-bare.log`).

## Run 1 — reproduction of the red CI, ref `cb462fd` (before RP-29A)

- Commit: `cb462fdb922806aadc47a8231a02ee33f18a2953`, 2026-11-07T06:5xZ, `Linux 7.0.0-42-generic x86_64`, `JOBS=8`
- Log: `/tmp/rp-ci-bare-pre29a.log`
- Configure, build of the nine native test/sim targets, and the godot-cpp
  stamp guard all exit 0.
- Step `Offline tooling regressions` (`python3 -m unittest discover -s
  game/tests/tools -v`) fails: `Ran 150 tests ... FAILED (errors=2)` with exactly
  the remote failure — `FileNotFoundError: [Errno 2] No such file or directory:
  'just'` from `test_card_check.CardCheckTest.test_just_recipe`
  (`test_card_check.py:171`, argv `["just", "card-check", ...]`) and
  `test_card_new.CardNewTest.test_just_recipe` (`test_card_new.py:101`, argv
  `["just", "card-new", ...]`). The remaining steps are not reached.
- This matches the remote red at `db6e2e0` (job `cmake-native-tests`, 141 tests,
  2 errors, `FileNotFoundError: 'just'`; the local suite at `cb462fd` already had
  150 tests).

## Run 2 — after RP-29A landed (`871c2ce`), ref `HEAD`

- Commit: `5c72c74244e29f696527d25259f3f0da811897b8`, 2026-11-07T06:5xZ, `JOBS=8`
- Log: `/tmp/rp-ci-bare-head.log`
- All ten workflow steps in workflow order exit 0: Configure; Build native
  tests; godot-cpp was not rebuilt; Offline tooling regressions (`Ran 151 tests
  ... OK`); Live tree i18n and manifest checks; ctest (`100% tests passed, 0
  tests failed out of 6`); 2-game policy prefix cmp; 1-game JSONL schema check;
  Validate cards; Validate assets. Summary: `bare run passed`.
- Note: the `CONFIGURE_DEPENDS` glob fixture helper
  `game/tools/ci/settle_ninja_glob_fixture.py` runs ninja, but it is invoked as
  `python3` and lives outside the test-file scan; the runner provides ninja for
  the build steps, so this is consistent with the bare environment.
