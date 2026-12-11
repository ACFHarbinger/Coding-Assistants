# store_work golden fixtures

Recorded from the Rust hub by `crates/hub/src/golden_rec/store_work.rs` (lane P1, unit `store_work`):

- To record, run `CA_GOLDEN_RECORD=1 cargo test -p hub golden_rec::store_work`.
- To check, run the same command without the variable.

They cover the remaining store families:

- Workflow tasks, budgets and metrics.
- Activity view, task timeline and scorecard.
- Oversight, roles and scheduled goals.
- Schedule trigger status, which uses a fake `systemctl` and never touches a real trigger.
- Agents store, avatar metadata and workspaces.
- Attachments.
- The GitHub internal board, overlays and branch-issue links, with no network.
- Wake policy, standing policy and agent budgets.
- OS tool approval records. No command is ever executed.

## Files

`_script.json` is the hand-written input. Every other `<command>.json` is output, named after the Tauri command. It holds `{"command", "cases": [{"family", "step", "input", "output" | "error"}]}`.

- **`family` and `step`:** these say where the case sits in the script.
- **`error`:** the command's `Err(String)`, normalized.

## Replaying the script

Each family runs on a fresh hub in its own temp directory `T`, with the hub data directory at `T/hub`. Steps run in order, and one step's state carries into the next.

- **Placeholders:** in a step's `input`, `@tmp` is `T`, `@hub` is `T/hub`, and a whole string `"$name"` is a value bound by an earlier step.
- **`bind`:** maps names to JSON pointers into that step's output. A pointer of the form `/outer#/inner` reads `inner` from the JSON text found at `/outer`. For example, `/process_json#/grant_id` reads the grant id out of an audit row.
- **`expect: "error"`:** marks steps that must fail. Every other step must succeed.
- **`setup.*` steps:** these seed state and are not commands. They are not written to any fixture and are not normalized.

| Setup step | Hub call |
| --- | --- |
| `setup.upsert_agent` | `upsert_agent(id, display_name)` |
| `setup.set_team_member` | `set_team_member(id, enrolled)` |
| `setup.send_tagged_message_gated` | `send_tagged_message_gated(from, to, is_task, is_wake, body, None, None, None, None)` |
| `setup.save_github_board_cache` | `save_github_board_cache(board)` |
| `setup.set_audit_status` | `set_audit_status(id, status)` |
| `setup.write_file` | creates parent directories, then writes `contents` to `path` (inside `T`) |

## Input shape

- **Top-level keys:** these are the Rust parameter names of the Tauri command. Tauri's IPC sends them camelCased.
- **Struct arguments:** these keep their serde shape: `args` for `CreateTaskArgs`, `card`, `request`, `policy`, `filter` and `stamp`. For example, `hub_upsert_role.args` and `hub_save_attachment.args` are camelCase.

A few keys are fixture-only stand-ins for things the command reads from the machine:

| Command | Fixture-only input | What the command does instead |
| --- | --- | --- |
| `hub_schedule_tick` | `now` | Uses the wall clock, and probes live quota only for `stop_on_quota_exhausted` tasks. The script has none, so the result is `tick_scheduled_tasks(now)`. |
| `hub_get_scorecard` | `visibility` (optional) | Reads `orchestration.scorecard_visibility` from `settings.toml`. Without the key, the recorder reads it the same way; the value is the default `owner_only`. |
| `hub_list_project_board` | `github_error` | Calls `gh`. The fixture is the "GitHub project unavailable (...)" branch: cached board or Hub-only cards, plus overlays and internal cards. |
| `settings_schedule_trigger_status` | `unit_dir`, `systemd_available` | Uses the real systemd user unit directory and `systemctl --user`. The fake runner answers `enabled` and `active` when available, and "Failed to connect to bus" when not. |
| `hub_set_branch_issue` | none | Its output here is only the store half, `list_branch_issue_links(workspace)`. The real command then lists git branches and asks `gh` for issue titles. |

## Normalization

Each family has one `hub::golden::Normalizer`, seeded with three path labels: `$HOME` → `<home>`, `T` → `<tmp>` and `T/hub` → `<hub>`. The longest prefix wins.

Cases are normalized in step order. Within a case, the input is normalized first, then the output or error. Objects are walked in sorted key order, and each key string is normalized before its value.

**Input strings:**

- A string that is a whole RFC 3339 timestamp stays literal.
- Every other string goes through `normalize_str`, which handles paths and UUIDs.

**Output and error strings:**

1. Every RFC 3339 timestamp inside the string becomes the Normalizer's `<ts:N>` for that exact text. This also applies to a timestamp inside JSON text such as `process_json`.
2. The handoff file-name stamp is mapped back to its timestamp first, so it shares that timestamp's `<ts:N>`. The stamp is the timestamp with `:` and `.` replaced by `-`, as in `markdown/handoffs/<stamp>-<agent>.md`.
3. The result then goes through `normalize_str`.

**Two field-level rules:**

| Field | Rule | Reason |
| --- | --- | --- |
| `age_seconds`, `duration_seconds` | A number becomes `0`. | They depend on wall-clock spacing. |
| `content_hash`, `event_hash`, `previous_hash` | A 64-character string becomes `<sha256>`. | The hashes run over random ids and clock readings. The byte-exact chain belongs to the `audit` unit. |

Steps run at least 3 ms apart. The schedule store stamps milliseconds, so this keeps the `<ts:N>` numbering stable between runs.

## Not recorded here

These commands are not recorded because their logic lives only in `src-tauri`, or they need the network, git or a process spawn:

- The six terminal grid layout commands (save, load, list, delete, export and import).
- `hub_read_avatar_preview`.
- The quota-probe half of `hub_schedule_tick`.
- `settings_schedule_trigger_install` and `settings_schedule_trigger_remove`.
- `hub_list_git_branches`.
- The GitHub halves of `hub_list_project_board` and `hub_move_board_card`.
- Approving a pending OS tool proposal.
