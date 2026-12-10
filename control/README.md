# control/

CA control: the Python service that replaces the Rust hub and the Tauri back
end (ADR 0004, `docs/planning/dashboard-migration.md`). Its server code uses
only the Python standard library.

```bash
cd control
PYTHONPATH=. python3 -m unittest discover -s test -v
```

| Path | Purpose |
| --- | --- |
| `src/agents/routes/` | One module per command family; `__init__.py` is the route contract. |
| `src/agents/paths.py` | Data root: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`. |
| `src/agents/events.py` | The event stream other modules publish to. |
| `src/shared/` | Request plumbing copied from Rogue Play (`UPSTREAM.md`). |
