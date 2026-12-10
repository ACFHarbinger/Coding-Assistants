# Dashboard migration: registered Tauri commands that the React UI never names

This list is lane P0's check of the "59 uncalled commands" hint in [`dashboard-migration.md`](dashboard-migration.md) §5, made at base commit `034b57e8`. `src-tauri/src/invoke.rs` registers 267 commands in `tauri::generate_handler!`. 59 of them have a name that appears in quotes in no file under `src/`, and no file under `src/` names them as a bare word or builds a command name dynamically. Of the 59, one has a production caller outside the UI: the port-5555 TCP server calls `run_agent_task` in-process for an Android `StartTask`. Eleven are called only from Rust unit tests in `src-tauri`: ten roles commands and `hub_register_managed_harness_session`. For the other 47 no caller was found in the A2A server, `crates/cli`, `crates/tui`, `android/`, `tests/` or `tools/verify`. The `tools/verify` "ipc commands" stage cannot confirm this list. It checks the reverse direction: every literal `invoke("…")` name in `src/` must be a registered command. A registered command that nobody calls passes it. So "no caller found" means only that nothing in this repository calls the command through Tauri IPC or as a Rust function. It does not mean the behaviour is unused: many of these commands are thin wrappers over `HubStore` methods, and whether the `ca` CLI or the hub calls those methods was not checked. Same-named functions that are not the command, such as `HubStore::cancel_task` or the CLI's `schedule::cancel_task`, are not counted as callers.

## How the list was made

All commands run from the worktree root. Steps 1 and 2 were re-run exactly as written and printed `267` and `59`.

```sh
# 1. Registered commands, using the same parser as the "ipc commands" stage.
mkdir -p target
python3 -c 'import sys, pathlib; sys.path.insert(0, "tools/verify"); import ipc; print("\n".join(sorted(ipc.registered_commands(pathlib.Path("src-tauri/src/invoke.rs").read_text()))))' > target/p0-registered.txt
wc -l < target/p0-registered.txt   # 267

# 2. Registered names that appear in quotes ("…", '…' or `…`) in no file under src/.
while read -r n; do grep -rqE "[\"'\`]$n[\"'\`]" src/ || echo "$n"; done < target/p0-registered.txt > target/p0-uncalled.txt
wc -l < target/p0-uncalled.txt     # 59

# 3. No bare-word mention under src/ either (printed nothing), and the only
#    non-literal invoke() calls take names from literal lists (App.tsx capture
#    commands, BrowserPane.tsx browser_pane_open/place/close).
while read -r n; do grep -rqw "$n" src/ && echo "bare: $n"; done < target/p0-uncalled.txt
grep -rnE "invoke(<[^>]*>)?\(\s*[^\"' ]" src/ --include=*.ts --include=*.tsx

# 4. Every other mention outside src/, docs and the registration itself,
#    minus definitions and comment lines. Each hit was then read by hand.
while read -r n; do r=$(git grep -n -w "$n" -- . ':!src/' ':!docs/' ':!*.md' ':!src-tauri/src/invoke.rs' | grep -vE "fn $n\b|^[^:]+:[0-9]+:\s*//"); [ -n "$r" ] && printf '== %s\n%s\n' "$n" "$r"; done < target/p0-uncalled.txt

# 5. Per-area sweep (only crates/cli matched, on its own schedule::cancel_task).
for d in android tests crates/tui crates/cli tools; do echo "== $d"; while read -r n; do git grep -q -w "$n" -- "$d" && echo "  $n"; done < target/p0-uncalled.txt; done

# 6. The TCP server's CancelTask and SubmitInput only emit events; nothing listens.
git grep -n "android-" -- src src-tauri/src crates
```

## The 59 commands

"Test only" means a `#[cfg(test)]` module calls the command function directly. That proves the function works, not that anything uses it.

| Command | Defined at | Other caller | Note |
| --- | --- | --- | --- |
| `browser_pane_navigate` | `src-tauri/src/browser_pane.rs:187` | no caller found | The UI reopens the pane with `browser_pane_open` instead. |
| `cancel_task` | `src-tauri/src/lib.rs:135` | no caller found | TCP `CancelTask` emits `android-cancel-request`, which nothing listens for. Other `cancel_task` hits are `HubStore::cancel_task` (A2A server, hub tests, CLI) and the CLI's own `schedule::cancel_task`. |
| `get_server_ip` | `src-tauri/src/lib.rs:304` | no caller found | |
| `hub_advance_task` | `src-tauri/src/commands/hub/workflow.rs:45` | no caller found | |
| `hub_age_out_short_term` | `src-tauri/src/commands/messager/messaging.rs:400` | no caller found | |
| `hub_append_journal` | `src-tauri/src/commands/messager/messaging.rs:380` | no caller found | |
| `hub_apply_link_suggestions` | `src-tauri/src/commands/messager/memory.rs:253` | no caller found | |
| `hub_assign_agent_role` | `src-tauri/src/commands/settings/roles.rs:55` | test only: `roles.rs:180`, `:236` | |
| `hub_cancel_task` | `src-tauri/src/commands/hub/workflow.rs:56` | no caller found | |
| `hub_complete_parallel_member` | `src-tauri/src/commands/hub/workflow.rs:61` | no caller found | |
| `hub_consume_budget` | `src-tauri/src/commands/hub/workflow.rs:128` | no caller found | |
| `hub_create_task` | `src-tauri/src/commands/hub/workflow.rs:14` | no caller found | |
| `hub_data_dir` | `src-tauri/src/commands/messager/messaging.rs:388` | no caller found | |
| `hub_delete_role` | `src-tauri/src/commands/settings/roles.rs:50` | test only: `roles.rs:191` | |
| `hub_effective_agent_permissions` | `src-tauri/src/commands/settings/roles.rs:79` | test only: `roles.rs:186` | |
| `hub_export_markdown` | `src-tauri/src/commands/messager/messaging.rs:338` | no caller found | `commands/tests/mod.rs` tests the `hub_export_markdown_blocking` helper it wraps. |
| `hub_export_markdown_git` | `src-tauri/src/commands/messager/messaging.rs:359` | no caller found | `commands/tests/mod.rs` tests the `hub_export_markdown_git_blocking` helper it wraps. |
| `hub_gate_provider_call` | `src-tauri/src/commands/hub/workflow.rs:150` | no caller found | |
| `hub_gate_quota_used_today` | `src-tauri/src/commands/settings/roles.rs:92` | test only: `roles.rs:256` | |
| `hub_get_role` | `src-tauri/src/commands/settings/roles.rs:40` | test only: `roles.rs:192`, `:204` | |
| `hub_get_task` | `src-tauri/src/commands/hub/workflow.rs:37` | no caller found | |
| `hub_get_wake_policy` | `src-tauri/src/commands/messager/messaging.rs:484` | no caller found | Named only in the text of `scripts/comment_hub_memory_comm_20260811.sh`. |
| `hub_graduate_trial` | `src-tauri/src/commands/hub/oversight.rs:49` | no caller found | |
| `hub_grant_oversight_exception` | `src-tauri/src/commands/hub/oversight.rs:28` | no caller found | |
| `hub_init` | `src-tauri/src/commands/hub/store.rs:16` | no caller found | |
| `hub_list_agent_roles` | `src-tauri/src/commands/settings/roles.rs:69` | test only: `roles.rs:181` | |
| `hub_list_pending_gate_approvals` | `src-tauri/src/commands/settings/roles.rs:124` | test only: `roles.rs:254` | |
| `hub_list_role_provider_defaults` | `src-tauri/src/commands/settings/roles.rs:113` | test only: `roles.rs:199`, `:215` | |
| `hub_list_roles` | `src-tauri/src/commands/settings/roles.rs:45` | no caller found | |
| `hub_list_tagged_send_outcomes` | `src-tauri/src/commands/messager/messaging.rs:160` | no caller found | |
| `hub_list_team_members` | `src-tauri/src/commands/messager/messaging.rs:250` | no caller found | |
| `hub_pause_for_budget` | `src-tauri/src/commands/hub/workflow.rs:190` | no caller found | |
| `hub_poll_messages` | `src-tauri/src/commands/messager/messaging.rs:167` | no caller found | Mentioned in a comment in `crates/hub/src/bridge/channels/claude/events.rs`. |
| `hub_purge_stale_memories` | `src-tauri/src/commands/messager/messaging.rs:393` | no caller found | |
| `hub_record_agent_metrics` | `src-tauri/src/commands/hub/workflow.rs:102` | no caller found | |
| `hub_record_harness_capture` | `src-tauri/src/harness/commands/mod.rs:476` | no caller found | |
| `hub_record_shutdown` | `src-tauri/src/commands/hub/workflow.rs:213` | no caller found | |
| `hub_refresh_provider_health` | `src-tauri/src/commands/health/health.rs:209` | no caller found | |
| `hub_register_managed_harness_session` | `src-tauri/src/harness/commands/mod.rs:171` | test only: `harness/commands/mod.rs:384`, `:410` | Eight `crates/hub/src/bridge` error messages tell the user to call it. |
| `hub_related_memories` | `src-tauri/src/commands/messager/memory.rs:224` | no caller found | |
| `hub_relaunch_harness_in_terminal` | `src-tauri/src/harness/commands/relaunch.rs:51` | no caller found | |
| `hub_request_team_wakes` | `src-tauri/src/commands/messager/messaging.rs:294` | no caller found | |
| `hub_resolve_gate_approval` | `src-tauri/src/commands/settings/roles.rs:136` | test only: `roles.rs:258` | |
| `hub_resolve_wake` | `src-tauri/src/commands/messager/messaging.rs:447` | no caller found | |
| `hub_retry_task` | `src-tauri/src/commands/hub/workflow.rs:72` | no caller found | |
| `hub_revoke_oversight_exception` | `src-tauri/src/commands/hub/oversight.rs:38` | no caller found | |
| `hub_run_os_tool` | `src-tauri/src/commands/os_tool.rs:23` | no caller found | |
| `hub_set_message_status` | `src-tauri/src/commands/messager/messaging.rs:407` | no caller found | |
| `hub_set_oversight_exception_authority` | `src-tauri/src/commands/hub/oversight.rs:21` | no caller found | |
| `hub_set_oversight_role` | `src-tauri/src/commands/hub/oversight.rs:11` | no caller found | |
| `hub_set_wake_policy` | `src-tauri/src/commands/messager/messaging.rs:489` | no caller found | Named only in the text of `scripts/comment_hub_memory_comm_20260811.sh`. |
| `hub_start_harness` | `src-tauri/src/harness/commands/mod.rs:58` | no caller found | |
| `hub_stop_managed_harness` | `src-tauri/src/harness/stop.rs:13` | no caller found | |
| `hub_unassign_agent_role` | `src-tauri/src/commands/settings/roles.rs:62` | test only: `roles.rs:190` | |
| `hub_upsert_agent_card` | `src-tauri/src/commands/hub/store.rs:37` | no caller found | |
| `run_agent_task` | `src-tauri/src/lib.rs:52` | Rust TCP server: `src-tauri/src/server/tcp_server.rs:341` | Runs Android `StartTask` (Kotlin `TcpClient.kt`) in-process. |
| `start_a2a_server` | `src-tauri/src/lib.rs:270` | no caller found | |
| `stop_a2a_server` | `src-tauri/src/lib.rs:296` | no caller found | |
| `submit_user_input` | `src-tauri/src/lib.rs:118` | no caller found | TCP `SubmitInput` emits `android-input`, which nothing listens for. |

## Not checked

- Callers outside this repository: Rogue Play agents, scripts in other repositories, and anything that drives the app through the Tauri IPC bridge by hand.
- Whether the UI reaches the same behaviour through a different command. For example, the roles screen may use other role commands.
- Running the app. Every result above comes from grep and reading the code.
