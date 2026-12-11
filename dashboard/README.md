# dashboard/

The Coding-Assistants dashboard: a Qt 6 Widgets shell over CA control
(`control/`, ADR 0004, `docs/planning/dashboard-migration.md` lane P3). It is
copied from Rogue Play's dashboard at a pinned commit; `UPSTREAM.md` lists every
file and how it differs from RP. C++ keeps RP's `rp::dashboard` namespace so the
two trees merge back cleanly.

Today it has the shell, the Server screen and one Agents screen, `ca-home`, which
shows CA control's `/health` and the Agents screens still to come (lanes S1-S5).

## Build and test

Needs CMake 3.22+, Ninja and `qt6-base-dev` (Widgets, Network). No libmpv, Qt
Multimedia, WebEngine or Quick.

```bash
cd dashboard
cmake --preset debug && cmake --build --preset debug
QT_QPA_PLATFORM=offscreen ctest --preset debug

# Qt-free core only
cmake --preset core-only && cmake --build --preset core-only
ctest --preset core-only
```

The tests start fake servers on free loopback ports only, never 8877 or 8878.

## Run

```bash
build/debug/ca_dashboard --no-autostart
build/debug/ca_dashboard --screen server
QT_QPA_PLATFORM=offscreen build/debug/ca_dashboard --new-instance --no-autostart \
  --screenshot /path/to/shot.png
```

- Data: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca` (as `control/src/agents/paths.py`).
  Settings, layout and the server PID file live in `<root>/dashboard/`, apart from RP's.
- Control: the Server screen runs `python3 -m src.main serve --host H --port P` in
  `<repo>/control` with `PYTHONPATH=.` and `CA_HOME=<root>`. The port defaults to
  8878; 8877 (RP's control server) is refused. The dashboard attaches only to a server
  whose `/health` returns `"service": "ca-control"`.
- Auth: once CA control has accounts (`<root>/control/accounts.json`, mode 0600), the
  dashboard sends the first enabled overseer's token, or `CA_DASHBOARD_TOKEN` when set.
  It never reads RP's store or `ROGUE_PLAY_DASHBOARD_TOKEN`.
- Environment: `CA_CONTROL_URL` pins the polled URL (loopback only, not port 8877); `CA_REPO` names
  the repo; without it the dashboard looks for `control/src/agents/` above the working
  directory, then above the executable.
- QSettings and the single-instance socket use CA names, so CA and RP dashboards can
  run side by side.

## Re-pin

See `UPSTREAM.md`. `python3 tools/check_upstream_drift.py` (ctest `upstream_drift`)
checks that verbatim files still match RP at the pin; it prints `skipped` and passes
when the RP repo (`RP_REPO`) or the pinned commit is not available.
