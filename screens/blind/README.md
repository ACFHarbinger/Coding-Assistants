# Blind screen (`dashboard/screens/blind/`) — #230

Native port of `dashboard/src/screens/Blind.tsx`: Qt-free `blind_core`
(route payloads/parsing/formatting) with ctest coverage, plus a Qt 6
`BlindWidget` + `BlindScreen` registration and an offscreen GUI smoke.
Builds standalone or via the top-level `dashboard/CMakeLists.txt`
(`just dashboard-build` / `just dashboard-test`).

## Best of 4 queue

Blind > Best of 4 steps through sheets built from images you T1-checked in Research > Runs
(an image needs a per-image score and at least three siblings with the same shot and seed).
`Add sheets from T1-checked runs` (or `just art::blind4-queue 200 [--dry-run]`) packs them
into sheets with shuffled slots; re-running only adds sets for newly checked images. The
tab shows only Candidate 1-4 and `Picked X / Y sheets`. Picks go to
`$ROGUE_PLAY_DATA/dashboard/best_of_four/picks.jsonl` (`rp-blind4-pick@1`, one line per sheet).
