#pragma once

// Qt-free core of the "ca-settings" screen (lane S3): the React Settings window
// (src/components/settings) over CA control's settings routes. It parses the replies, builds
// every request (verb, path and a body with the Rust parameter names), and ports the React
// tabs' checks and texts. The transport seam and failure texts are the S2 ones
// (screens/ca_overview/ca_common.hpp); the MCP status parsers are ca-ops' (ca_ops_core.hpp).
//
// Credential values are write-only: credential_set() puts the value in the request body and
// nowhere else. Nothing here keeps, prints or returns it.

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::CaReply;
using ca_overview_ops::CaTransport;
using ca_overview_ops::Tone;

inline constexpr const char* kSettingsScreenId = "ca-settings";

// ---- Tabs (tabsConfig.ts) ------------------------------------------------------------------

struct SettingsTab {
  std::string id;
  std::string label;
  std::string summary;
  bool dangerous = false;
};

// The 11 tabs in React's order: general, workspace, agents, creative, external_mcp,
// credentials, sync, orchestration, memory, diagnostics, danger.
std::vector<SettingsTab> settings_tabs();

// ---- One request -----------------------------------------------------------------------------

struct Request {
  std::string verb;
  std::string path;
  std::string body;  // JSON; empty for GET and DELETE
};

// A query string from key/value pairs ("?a=1&b=2"; values percent-encoded, empty for none).
std::string query(const std::vector<std::pair<std::string, std::string>>& params);

// ---- Effective settings (types.ts EffectiveSettings) ----------------------------------------

struct ProfileSnapshot {
  std::string name;
  std::string provider;
  std::string model;     // "" for null
  std::string base_url;  // "" for null
  std::string secret_source;
  std::string secret_badge;
};

struct HarnessRow {  // EffectiveHarnessSettings
  std::string harness;
  std::string executable;
  std::optional<std::string> workdir;
  bool capture_polling = false;
  bool inject_permission = false;
  std::string default_profile;  // "" for null
  std::string default_profile_status = "inherited";
  std::string default_profile_badge;
  std::string selected_model;
  std::string selected_model_status;   // "" when the field is absent
  std::string selected_effort;
  std::string selected_effort_status;
};

struct Orchestration {  // EffectiveOrchestrationPolicy
  bool confirm_new_enrollment = true;
  bool confirm_broadcast = true;
  bool auto_enrollment_allowed = true;
  bool export_enabled = true;
  bool memory_recall_enabled = true;
  bool allow_metered_quota_probes = true;
  bool quota_auto_refresh_enabled = false;
  std::string sandbox_strictness = "standard";
  std::optional<int64_t> retention_days;
  int64_t memory_recall_limit = 5;
  int64_t quota_auto_refresh_interval_secs = 300;
  std::map<std::string, std::string> status;  // "<field>" -> "inherited" | "override"

  bool is_override(const std::string& field) const;
  // The boolean field `field` (one of orchestration_toggles()); false for anything else.
  bool flag(const std::string& field) const;
};

struct EffectiveSettings {
  int64_t schema_version = 0;
  std::string workspace;  // "" for the global scope
  int64_t backup_retention = 3;
  std::string backup_retention_status = "inherited";
  std::string default_workspace;
  std::string default_workspace_status = "inherited";
  std::string default_session;
  std::string default_session_status = "inherited";
  std::vector<ProfileSnapshot> profiles;
  std::vector<HarnessRow> harnesses;
  Orchestration orchestration;
};

bool parse_effective(const std::string& body, EffectiveSettings& out);
bool parse_profiles(const std::string& body, std::vector<ProfileSnapshot>& out);
bool parse_harnesses(const std::string& body, std::vector<HarnessRow>& out);
bool parse_harness(const std::string& body, HarnessRow& out);  // one EffectiveHarnessSettings

// "Workspace Override" or "Inherited" (StatusPill).
std::string status_pill_text(const std::string& status);

// ---- Load status (SettingsLoadStatus) -------------------------------------------------------

struct LoadStatus {
  std::string status;  // missing, loaded, invalid, unreadable
  std::string reason;
};
bool parse_load_status(const std::string& body, LoadStatus& out);
bool load_status_degraded(const LoadStatus& status);  // invalid or unreadable
// The red banner of SettingsApp.tsx for a degraded load, else "".
std::string load_status_banner(const LoadStatus& status);

// ---- Settings routes ------------------------------------------------------------------------

std::string effective_path(const std::string& workspace);  // GET /ca/settings/effective[?workspace=]
std::string harnesses_path(const std::string& workspace);  // GET /ca/settings/harnesses[?workspace=]
inline constexpr const char* kLoadStatusPath = "/ca/settings/load-status";
inline constexpr const char* kProfilesPath = "/ca/settings/profiles";
inline constexpr const char* kAuditEventsPath = "/ca/settings/audit-events";
inline constexpr const char* kDataDirPath = "/ca/agents/data-dir";
inline constexpr const char* kWorkspacesPath = "/ca/workspaces";
inline constexpr const char* kAgentsPath = "/ca/agents";

// `workspace` "" means the global scope (null in the body).
Request update_backup_retention(const std::string& workspace, int64_t retention);
Request reset_field(const std::string& workspace, const std::string& field);
Request set_default_workspace(const std::string& path);  // "" clears it
Request set_default_session(const std::string& workspace, const std::string& session);  // "" clears

// The fields "Reset Workspace Overrides" resets, in SettingsApp.tsx order.
std::vector<std::string> workspace_reset_fields();

// ---- Profiles (ProfileSection.tsx) -----------------------------------------------------------

struct ProviderOption {
  std::string id;
  std::string label;
};
std::vector<ProviderOption> provider_options();
// The env var ProfileSection.tsx fills in for a provider ("" when it keeps the last one).
std::string default_secret_env(const std::string& provider);

struct ProfileDraft {
  std::string name;
  std::string provider = "claude";
  std::string model;
  std::string base_url;
  std::string secret_kind = "env_var";  // env_var, keychain, provider_login
  std::string secret_param = "ANTHROPIC_API_KEY";
};
// POST /ca/settings/profiles {profile}; false and ProfileSection's text in `error` when the
// draft is incomplete.
bool upsert_profile(const ProfileDraft& draft, Request& out, std::string& error);
Request rename_profile(const std::string& from, const std::string& to);
Request remove_profile(const std::string& name);

// ---- Harnesses (HarnessCard.tsx, harness models) --------------------------------------------

// "Codex / OpenAI" for chat, "Muse Code" for muse, "Cursor Agent" for cursor, else the id.
std::string harness_title(const std::string& harness);
// The profiles a harness may use: its own provider's and custom ones.
std::vector<std::string> profile_choices(const std::vector<ProfileSnapshot>& profiles,
                                         const std::string& harness);

struct HarnessCatalog {
  std::vector<std::string> models;
  std::vector<std::string> effort_options;
};
// GET /ca/settings/harness-models: {harness: {harness, models, effort_options}}.
bool parse_catalogs(const std::string& body, std::map<std::string, HarnessCatalog>& out);
inline constexpr const char* kHarnessCatalogsPath = "/ca/settings/harness-models";

// PUT /ca/settings/harnesses {settings} with `field` (capture_polling or inject_permission)
// flipped and the rest of the row kept.
Request toggle_harness_field(const HarnessRow& row, const std::string& field);
// "" profile resets the workspace default (DELETE), else sets it (PUT).
Request select_workspace_profile(const std::string& workspace, const std::string& harness,
                                 const std::string& profile);
// Global scope: PUT .../model {harness, model|null}; workspace: PUT .../workspace-model.
// `key` is "model" or "effort".
Request select_harness_value(const std::string& workspace, const std::string& harness,
                             const std::string& key, const std::string& value);
Request reset_workspace_harness_value(const std::string& workspace, const std::string& harness,
                                      const std::string& key);

// ---- Orchestration (OrchestrationTab.tsx) ---------------------------------------------------

struct ToggleSpec {
  std::string field;
  std::string label;
  std::string hint;
  bool scoped = true;  // has a workspace override (and so a status pill and a reset)
};
// The policy toggles in the tab's order (memory recall first).
std::vector<ToggleSpec> orchestration_toggles();
std::vector<std::string> sandbox_levels();  // strict, standard, permissive

// PATCH /ca/settings/orchestration {workspace, patch: {field: value}}.
Request update_orchestration(const std::string& workspace, const std::string& field,
                             const json_util::JsonValue& value);
// 1..20 and 30..3600, whole numbers, as the React saves clamp.
int64_t clamp_memory_recall_limit(double value);
int64_t clamp_quota_interval(double value);
// PUT /ca/settings/retention-days {workspace, days}. "" is indefinite (global only). False and
// the React text in `error` for anything else that is not a positive whole number.
bool set_retention_days(const std::string& workspace, const std::string& text, Request& out,
                        std::string& error);

struct StandingPolicy {
  bool confirm_wakes = true;
  bool allow_auto_wake = true;
};
bool parse_standing_policy(const std::string& body, StandingPolicy& out);
inline constexpr const char* kStandingPolicyPath = "/ca/settings/standing-policy";
Request set_confirm_wakes(bool value);
Request set_allow_auto_wake(bool value);

struct BudgetStatus {
  std::string agent_id;
  double limit_units = 0;
  double spent_units = 0;
  bool paused = false;
  std::string updated_at;
};
bool parse_budgets(const std::string& body, std::vector<BudgetStatus>& out);
inline constexpr const char* kAgentBudgetsPath = "/ca/settings/agent-budgets";
// PUT /ca/settings/agent-budgets {agent_id, limit_units}; false and React's text otherwise.
bool set_agent_budget(const std::string& agent_id, const std::string& limit_text, Request& out,
                      std::string& error);
// "7 / 10 units" as React prints the two numbers.
std::string budget_text(const BudgetStatus& budget);

// ---- Credentials (CredentialsTab.tsx, ConnectedAccountsSection.tsx) -------------------------

struct CredentialField {  // FieldSpec (camelCase)
  std::string id;
  std::string display_name;
  std::string owner_kind;
  std::string owner_key;
  std::string env_var;
  bool secret = false;
  std::string scope;
  std::string docs_url;
  std::string notes;
};
bool parse_credential_fields(const std::string& body, std::vector<CredentialField>& out);
inline constexpr const char* kCredentialFieldsPath = "/ca/settings/credentials/fields";

struct SecretStatus {  // never a value
  std::string key;
  std::string source;  // keychain, file, env_var, none
  bool is_set = false;
  std::optional<int64_t> updated_at;
};
bool parse_secret_status(const std::string& body, SecretStatus& out);
std::string credential_status_path(const std::string& field_id);
// POST /ca/settings/credentials/set {field_id, value}. The only place the value goes.
Request credential_set(const std::string& field_id, const std::string& value);
Request credential_clear(const std::string& field_id);
// "Keychain", "File", "Env Var"; "Not Set" when unset.
std::string secret_source_label(const SecretStatus& status);
Tone secret_source_tone(const SecretStatus& status);
// "Last saved 2026-12-11" (UTC), "" for none.
std::string format_updated_at(std::optional<int64_t> epoch_seconds);

struct CredentialGroup {
  std::string kind;
  std::string label;
  std::vector<CredentialField> fields;
};
// Grouped by owner kind in React's order (provider, harness, tool, mcp); empty groups dropped.
std::vector<CredentialGroup> group_credential_fields(const std::vector<CredentialField>& fields);

struct LinkedAccount {  // LinkedAccountStatus
  std::string provider;
  std::string external_label;
  std::string connection_kind;
  bool is_linked = false;
  std::optional<int64_t> linked_at;
  std::string source;
};
bool parse_linked_accounts(const std::string& body, std::vector<LinkedAccount>& out);
inline constexpr const char* kAccountsPath = "/ca/settings/credentials/accounts";
std::string account_display_name(const std::string& provider);  // PROVIDER_METAS, else the id
Request link_account(const std::string& provider, const std::string& label);  // "" label: null
Request unlink_account(const std::string& provider);

// ---- Team profiles and roles (TeamProfilesSection.tsx, /ca/roles) ---------------------------

struct AgentRow {  // HubAgent
  std::string id;
  std::string display_name;
  std::string role;  // team role; "" for null
  bool team_member = false;
};
bool parse_agents(const std::string& body, std::vector<AgentRow>& out);
// TeamProfilesSection.tsx's rename checks; "" when the name may be saved.
std::string display_name_error(const std::vector<AgentRow>& agents, const std::string& agent_id,
                               const std::string& name);
Request set_display_name(const std::string& agent_id, const std::string& name);
// PATCH /ca/agents/role {agent_id, role}; a blank role clears it. "" error when it may be saved.
std::string team_role_error(const std::string& role);
Request set_team_role(const std::string& agent_id, const std::string& role);
std::vector<ProviderOption> team_role_presets();  // ROLE_PRESETS

struct PermissionRole {  // hub role row
  std::string id;
  std::string display_name;
  bool is_builtin = false;
  std::optional<int64_t> daily_ungated_quota;
  std::optional<int64_t> max_broadcast_recipients;
  bool can_archive_messages = false;
  bool can_update_agent_roles = false;
  bool can_allocate_tasks = false;
  std::vector<std::string> responsibilities;
};
bool parse_roles(const std::string& body, std::vector<PermissionRole>& out);
inline constexpr const char* kRolesPath = "/ca/roles";
std::string agent_roles_path(const std::string& agent_id);  // GET /ca/roles/agent?agent_id=
// "archive, roles, tasks" for the three permission flags; "none" when all are off.
std::string role_permissions_text(const PermissionRole& role);
// "10/day, 5 recipients"; "unlimited" for nulls.
std::string role_limits_text(const PermissionRole& role);
Request assign_role(const std::string& agent_id, const std::string& role_id);
Request unassign_role(const std::string& agent_id, const std::string& role_id);

// ---- MCP tabs (CreativeToolsTab.tsx, ExternalMcpTab.tsx) ------------------------------------

Request mcp_set_enabled(const std::string& family, const std::string& workspace,
                        const std::string& key, bool enabled);  // family: creative | external
Request mcp_reapply(const std::string& family, const std::string& workspace);
std::string codex_snippet_path(const std::string& workspace);
// "Updated MCP configs: a, b" / "Re-applied MCP configs: ..." / "No MCP configs were modified."
// ("" for a toggle that wrote nothing).
std::string written_configs_notice(const std::vector<std::string>& written, bool reapply);
// A JSON string reply (the codex snippet); false when it is not one.
bool parse_json_string(const std::string& body, std::string& out);

// ---- Danger (DangerTab.tsx) -----------------------------------------------------------------

struct DangerAction {
  std::string id;  // reset_workspace, purge_transcript, purge_memories, purge_data, delete_profile
  std::string title;
  std::string action_label;
  std::string confirm_label;
  std::string cancel_label;
  bool red = true;  // red is irreversible, amber recoverable
};
std::vector<DangerAction> danger_actions();
// "Permanently deletes every message recorded against <label> ..." with the workspace label.
std::string danger_description(const std::string& action_id, const std::string& workspace_label);
// What the user must type: the workspace basename, or the profile name.
std::string danger_prompt(const std::string& action_id, const std::string& target);
std::string danger_mismatch(const std::string& action_id, const std::string& target);
// DangerConfirmBox: the trimmed text equals the target.
bool confirm_matches(const std::string& typed, const std::string& target);
Request purge_request(const std::string& action_id, const std::string& workspace);
// React's success lines, singular and plural ("Purged 1 transcript message for ws.").
std::string purge_success(const std::string& action_id, const std::string& reply_body,
                          const std::string& basename);

// ---- Diagnostics (DiagnosticsTab.tsx) -------------------------------------------------------

// The redacted snapshot: never a raw path or a secret; the workspace as its last segment.
std::string diagnostics_payload(const EffectiveSettings& effective, const LoadStatus& load,
                                const std::string& workspace, const std::string& log_level,
                                const std::string& timestamp);

// ---- Audit (SettingsAuditDrawer.tsx) --------------------------------------------------------

struct AuditRow {
  std::string id;
  std::string path;
  std::string operation;
  std::string observed_at;
  std::string scope;  // from process_json; "" when absent
};
bool parse_audit(const std::string& body, std::vector<AuditRow>& out);

// ---- Sync (SyncTab.tsx) ---------------------------------------------------------------------

struct SyncPlan {
  bool account_connected = false;
  std::string provider;
  std::string local_schema;
  std::string replica_schema;
  std::string schema_warning;
  std::string last_verified_base;
  std::vector<std::pair<std::string, int64_t>> category_counts;
  bool lock_held = false;
  std::vector<std::string> errors;
};
// GET /ca/sync/status ({plan, lock}), the preview ({...plan}) and a session ({plan, result}).
bool parse_sync_plan(const std::string& body, SyncPlan& out);
std::vector<std::string> sync_warnings(const std::string& session_body);  // result.warnings
std::string sync_counts_text(const SyncPlan& plan);  // "hub_database: 3 · secret_config: 1"
inline constexpr const char* kSyncStatusPath = "/ca/sync/status";
inline constexpr const char* kSyncPreviewPath = "/ca/sync/preview";
Request sync_start(const std::string& action);  // up, down, sync
Request sync_retry();
Request sync_cancel();

// ---- Header (SettingsApp.tsx) ---------------------------------------------------------------

struct SavedWorkspace {
  std::string name;
  std::string path;
};
// GET /ca/workspaces: the saved workspaces (rows without a path dropped).
bool parse_workspaces(const std::string& body, std::vector<SavedWorkspace>& out);

// ---- Paths and failures ---------------------------------------------------------------------

// The last path segment ("workspace" when there is none), as DangerTab and Diagnostics use.
std::string workspace_basename(const std::string& path);
// "…" + the last max-1 characters when longer (shared.tsx shortenPath).
std::string shorten_path(const std::string& path, size_t max = 42);
// True for a 403: the screen then says the account is not an overseer, with the server's text.
bool is_forbidden(const CaReply& reply);
// "Settings need an overseer account: <server text>" for the header banner.
std::string forbidden_banner(const CaReply& reply);

}  // namespace rp::dashboard::ca_settings
