#include "ca_settings_core.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <ctime>

namespace rp::dashboard::ca_settings {

using ca_overview_ops::array_at;
using ca_overview_ops::bool_at;
using ca_overview_ops::error_text;
using ca_overview_ops::format_number;
using ca_overview_ops::int_at;
using ca_overview_ops::num_at;
using ca_overview_ops::opt_bool_at;
using ca_overview_ops::opt_num_at;
using ca_overview_ops::opt_str_at;
using ca_overview_ops::parse_json;
using ca_overview_ops::query_value;
using ca_overview_ops::str_at;
using ca_overview_ops::strings_at;
using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;

namespace {

std::string trim(const std::string& text) {
  const auto first = text.find_first_not_of(" \t\r\n");
  if (first == std::string::npos) return {};
  const auto last = text.find_last_not_of(" \t\r\n");
  return text.substr(first, last - first + 1);
}

std::string lower(std::string text) {
  for (auto& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return text;
}

std::string dump(const JsonObject& object) { return json_util::json_stringify(JsonValue(object)); }

// null for "", else the text.
JsonValue text_or_null(const std::string& text) {
  return text.empty() ? JsonValue(nullptr) : JsonValue(text);
}

std::optional<int64_t> opt_int_at(const JsonValue& obj, const std::string& key) {
  const auto value = opt_num_at(obj, key);
  if (!value) return std::nullopt;
  return static_cast<int64_t>(std::llround(*value));
}

const JsonArray* root_array(const std::string& body, JsonValue& root) {
  if (!parse_json(body, root)) return nullptr;
  return root.as_array();
}

// A positive whole number in `text` (digits only, as Number.isInteger(Number(text)) && > 0 for
// the inputs a number box allows); std::nullopt otherwise.
std::optional<int64_t> positive_whole(const std::string& text) {
  const std::string t = trim(text);
  if (t.empty() || t.size() > 18) return std::nullopt;
  int64_t value = 0;
  for (char c : t) {
    if (c < '0' || c > '9') return std::nullopt;
    value = value * 10 + (c - '0');
  }
  if (value <= 0) return std::nullopt;
  return value;
}

std::string plural(int64_t n, const std::string& one, const std::string& many) {
  return std::to_string(n) + " " + (n == 1 ? one : many);
}

}  // namespace

// ---- Tabs ------------------------------------------------------------------------------------

std::vector<SettingsTab> settings_tabs() {
  return {
      {"general", "General", "App-wide defaults, such as which workspace opens on launch.", false},
      {"workspace", "Workspace & sessions", "Global default vs. this workspace's default chat session.", false},
      {"agents", "Agents & harnesses", "Team profiles, named provider profiles, and per-harness settings.", false},
      {"creative", "Creative Tools",
       "Expose local creative app MCP bridges (Blender, Krita, Godot, etc.) to coding agents.", false},
      {"external_mcp", "External MCP",
       "External MCP server registry (Perplexity API, Perplexity Web) with launcher status and auth hints.", false},
      {"credentials", "Credentials",
       "Store API keys and tokens in the system keychain. Values are write-only and never displayed.", false},
      {"sync", "Sync", "Owner-started cloud Drive preview and lock. Snapshot transfer is S5.", false},
      {"orchestration", "Orchestration", "Task/wake confirmation, auto-enrollment, budgets, tool/sandbox policy.", false},
      {"memory", "Memory & storage", "Retention, export, and settings-backup policy.", false},
      {"diagnostics", "Diagnostics", "Log level, configuration health, redacted diagnostics export.", false},
      {"danger", "Danger zone", "Confirmed reset, removal, and purge operations.", true},
  };
}

std::string query(const std::vector<std::pair<std::string, std::string>>& params) {
  std::string out;
  for (const auto& [key, value] : params) {
    out += out.empty() ? "?" : "&";
    out += key + "=" + query_value(value);
  }
  return out;
}

// ---- Effective settings ------------------------------------------------------------------------

bool Orchestration::is_override(const std::string& field) const {
  const auto it = status.find(field);
  return it != status.end() && it->second == "override";
}

bool Orchestration::flag(const std::string& field) const {
  if (field == "confirm_new_enrollment") return confirm_new_enrollment;
  if (field == "confirm_broadcast") return confirm_broadcast;
  if (field == "auto_enrollment_allowed") return auto_enrollment_allowed;
  if (field == "export_enabled") return export_enabled;
  if (field == "memory_recall_enabled") return memory_recall_enabled;
  if (field == "allow_metered_quota_probes") return allow_metered_quota_probes;
  if (field == "quota_auto_refresh_enabled") return quota_auto_refresh_enabled;
  return false;
}

namespace {

ProfileSnapshot profile_from(const JsonValue& p) {
  return {str_at(p, "name"), str_at(p, "provider"), str_at(p, "model"), str_at(p, "base_url"),
          str_at(p, "secret_source"), str_at(p, "secret_badge")};
}

HarnessRow harness_from(const JsonValue& h) {
  HarnessRow row;
  row.harness = str_at(h, "harness");
  row.executable = str_at(h, "executable");
  row.workdir = opt_str_at(h, "workdir");
  row.capture_polling = bool_at(h, "capture_polling");
  row.inject_permission = bool_at(h, "inject_permission");
  row.default_profile = str_at(h, "default_profile");
  row.default_profile_status = str_at(h, "default_profile_status", "inherited");
  row.default_profile_badge = str_at(h, "default_profile_badge");
  row.selected_model = str_at(h, "selected_model");
  row.selected_model_status = str_at(h, "selected_model_status");
  row.selected_effort = str_at(h, "selected_effort");
  row.selected_effort_status = str_at(h, "selected_effort_status");
  return row;
}

Orchestration orchestration_from(const JsonValue& o) {
  Orchestration out;
  out.confirm_new_enrollment = bool_at(o, "confirm_new_enrollment", true);
  out.confirm_broadcast = bool_at(o, "confirm_broadcast", true);
  out.auto_enrollment_allowed = bool_at(o, "auto_enrollment_allowed", true);
  out.export_enabled = bool_at(o, "export_enabled", true);
  out.memory_recall_enabled = bool_at(o, "memory_recall_enabled", true);
  out.allow_metered_quota_probes = bool_at(o, "allow_metered_quota_probes", true);
  out.quota_auto_refresh_enabled = bool_at(o, "quota_auto_refresh_enabled", false);
  out.sandbox_strictness = str_at(o, "sandbox_strictness", "standard");
  out.retention_days = opt_int_at(o, "retention_days");
  out.memory_recall_limit = int_at(o, "memory_recall_limit", 5);
  out.quota_auto_refresh_interval_secs = int_at(o, "quota_auto_refresh_interval_secs", 300);
  if (const auto* object = o.as_object()) {
    for (const auto& [key, value] : *object) {
      const std::string suffix = "_status";
      if (key.size() > suffix.size() && key.compare(key.size() - suffix.size(), suffix.size(), suffix) == 0 &&
          value.is_string()) {
        out.status[key.substr(0, key.size() - suffix.size())] = value.as_string();
      }
    }
  }
  return out;
}

}  // namespace

bool parse_effective(const std::string& body, EffectiveSettings& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.schema_version = int_at(root, "schema_version");
  out.workspace = str_at(root, "workspace");
  out.backup_retention = int_at(root, "backup_retention", 3);
  out.backup_retention_status = str_at(root, "backup_retention_status", "inherited");
  out.default_workspace = str_at(root, "default_workspace");
  out.default_workspace_status = str_at(root, "default_workspace_status", "inherited");
  out.default_session = str_at(root, "default_session");
  out.default_session_status = str_at(root, "default_session_status", "inherited");
  for (const auto& p : array_at(root, "profiles")) {
    if (p.is_object()) out.profiles.push_back(profile_from(p));
  }
  for (const auto& h : array_at(root, "harnesses")) {
    if (h.is_object()) out.harnesses.push_back(harness_from(h));
  }
  if (const auto* o = root.find("orchestration"); o && o->is_object()) {
    out.orchestration = orchestration_from(*o);
  }
  return true;
}

bool parse_profiles(const std::string& body, std::vector<ProfileSnapshot>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& p : *rows) {
    if (p.is_object()) out.push_back(profile_from(p));
  }
  return true;
}

bool parse_harnesses(const std::string& body, std::vector<HarnessRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& h : *rows) {
    if (h.is_object()) out.push_back(harness_from(h));
  }
  return true;
}

bool parse_harness(const std::string& body, HarnessRow& out) {
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out = harness_from(root);
  return true;
}

std::string status_pill_text(const std::string& status) {
  return status == "override" ? "Workspace Override" : "Inherited";
}

// ---- Load status -----------------------------------------------------------------------------

bool parse_load_status(const std::string& body, LoadStatus& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.status = str_at(root, "status");
  out.reason = str_at(root, "reason");
  return !out.status.empty();
}

bool load_status_degraded(const LoadStatus& status) {
  return status.status == "invalid" || status.status == "unreadable";
}

std::string load_status_banner(const LoadStatus& status) {
  if (!load_status_degraded(status)) return {};
  return "Settings file could not be read, so control is using safe defaults. " + status.reason;
}

// ---- Settings routes ---------------------------------------------------------------------------

std::string effective_path(const std::string& workspace) {
  return "/ca/settings/effective" + (workspace.empty() ? std::string() : query({{"workspace", workspace}}));
}

std::string harnesses_path(const std::string& workspace) {
  return "/ca/settings/harnesses" + (workspace.empty() ? std::string() : query({{"workspace", workspace}}));
}

Request update_backup_retention(const std::string& workspace, int64_t retention) {
  return {"PATCH", "/ca/settings",
          dump({{"workspace", text_or_null(workspace)},
                {"patch", JsonValue(JsonObject{{"backup_retention", JsonValue(retention)}})}})};
}

Request reset_field(const std::string& workspace, const std::string& field) {
  return {"POST", "/ca/settings/reset-field",
          dump({{"workspace", JsonValue(workspace)}, {"field", JsonValue(field)}})};
}

Request set_default_workspace(const std::string& path) {
  return {"PUT", "/ca/settings/default-workspace", dump({{"workspace", text_or_null(path)}})};
}

Request set_default_session(const std::string& workspace, const std::string& session) {
  return {"PUT", "/ca/settings/default-session",
          dump({{"workspace", text_or_null(workspace)}, {"session", text_or_null(session)}})};
}

std::vector<std::string> workspace_reset_fields() {
  return {"backup_retention", "default_session",   "confirm_new_enrollment",
          "confirm_broadcast", "auto_enrollment_allowed", "sandbox_strictness",
          "retention_days",    "export_enabled",    "link_suggestion_mode"};
}

// ---- Profiles ----------------------------------------------------------------------------------

std::vector<ProviderOption> provider_options() {
  return {{"claude", "Claude Code"},  {"codex", "Codex / OpenAI"}, {"gemini", "Gemini / Antigravity"},
          {"grok", "Grok"},           {"opencode", "OpenCode"},    {"deepseek", "DeepSeek"},
          {"vibe", "Mistral Vibe"},   {"qwen", "Qwen Code"},       {"kimi", "Kimi"},
          {"custom", "Custom Provider"}};
}

std::string default_secret_env(const std::string& provider) {
  static const std::map<std::string, std::string> kEnv = {
      {"claude", "ANTHROPIC_API_KEY"}, {"codex", "OPENAI_API_KEY"},     {"gemini", "GEMINI_API_KEY"},
      {"grok", "XAI_API_KEY"},         {"opencode", "OPENCODE_API_KEY"}, {"deepseek", "DEEPSEEK_API_KEY"}};
  const auto it = kEnv.find(provider);
  return it == kEnv.end() ? std::string() : it->second;
}

bool upsert_profile(const ProfileDraft& draft, Request& out, std::string& error) {
  const std::string name = trim(draft.name);
  if (name.empty()) {
    error = "Profile name is required.";
    return false;
  }
  JsonObject secret;
  if (draft.secret_kind == "env_var") {
    const std::string var = trim(draft.secret_param);
    if (var.empty()) {
      error = "Environment variable name is required (e.g. ANTHROPIC_API_KEY).";
      return false;
    }
    secret = {{"kind", JsonValue("env_var")}, {"name", JsonValue(var)}};
  } else if (draft.secret_kind == "keychain") {
    const std::string id = trim(draft.secret_param);
    if (id.empty()) {
      error = "Keychain identifier is required.";
      return false;
    }
    secret = {{"kind", JsonValue("keychain")}, {"id", JsonValue(id)}};
  } else {
    secret = {{"kind", JsonValue("provider_login")}};
  }
  const JsonObject profile = {{"name", JsonValue(name)},
                              {"provider", JsonValue(draft.provider)},
                              {"model", text_or_null(trim(draft.model))},
                              {"base_url", text_or_null(trim(draft.base_url))},
                              {"secret", JsonValue(secret)}};
  out = {"POST", kProfilesPath, dump({{"profile", JsonValue(profile)}})};
  error.clear();
  return true;
}

Request rename_profile(const std::string& from, const std::string& to) {
  return {"POST", "/ca/settings/profiles/rename", dump({{"from", JsonValue(from)}, {"to", JsonValue(to)}})};
}

Request remove_profile(const std::string& name) {
  return {"DELETE", std::string(kProfilesPath) + query({{"name", name}}), {}};
}

// ---- Harnesses ---------------------------------------------------------------------------------

std::string harness_title(const std::string& harness) {
  if (harness == "chat") return "Codex / OpenAI";
  if (harness == "muse") return "Muse Code";
  if (harness == "cursor") return "Cursor Agent";
  return harness;
}

std::vector<std::string> profile_choices(const std::vector<ProfileSnapshot>& profiles,
                                         const std::string& harness) {
  std::vector<std::string> out;
  for (const auto& p : profiles) {
    if (p.provider == harness || p.provider == "custom") out.push_back(p.name);
  }
  return out;
}

bool parse_catalogs(const std::string& body, std::map<std::string, HarnessCatalog>& out) {
  out.clear();
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  for (const auto& [key, value] : *root.as_object()) {
    if (!value.is_object()) continue;
    out[key] = {strings_at(value, "models"), strings_at(value, "effort_options")};
  }
  return true;
}

Request toggle_harness_field(const HarnessRow& row, const std::string& field) {
  const bool capture = field == "capture_polling" ? !row.capture_polling : row.capture_polling;
  const bool inject = field == "inject_permission" ? !row.inject_permission : row.inject_permission;
  const JsonObject settings = {{"harness", JsonValue(row.harness)},
                               {"executable", JsonValue(row.executable)},
                               {"workdir", row.workdir ? JsonValue(*row.workdir) : JsonValue(nullptr)},
                               {"capture_polling", JsonValue(capture)},
                               {"inject_permission", JsonValue(inject)}};
  return {"PUT", "/ca/settings/harnesses", dump({{"settings", JsonValue(settings)}})};
}

Request select_workspace_profile(const std::string& workspace, const std::string& harness,
                                 const std::string& profile) {
  if (profile.empty()) {
    return {"DELETE", "/ca/settings/workspace-default-profile" +
                          query({{"workspace", workspace}, {"harness", harness}}),
            {}};
  }
  return {"PUT", "/ca/settings/workspace-default-profile",
          dump({{"workspace", JsonValue(workspace)}, {"harness", JsonValue(harness)},
                {"profile", JsonValue(profile)}})};
}

Request select_harness_value(const std::string& workspace, const std::string& harness,
                             const std::string& key, const std::string& value) {
  if (workspace.empty()) {
    return {"PUT", "/ca/settings/harness-models/" + key,
            dump({{"harness", JsonValue(harness)}, {key, text_or_null(value)}})};
  }
  return {"PUT", "/ca/settings/harness-models/workspace-" + key,
          dump({{"workspace", JsonValue(workspace)}, {"harness", JsonValue(harness)}, {key, JsonValue(value)}})};
}

Request reset_workspace_harness_value(const std::string& workspace, const std::string& harness,
                                      const std::string& key) {
  return {"DELETE", "/ca/settings/harness-models/workspace-" + key +
                        query({{"workspace", workspace}, {"harness", harness}}),
          {}};
}

// ---- Orchestration -----------------------------------------------------------------------------

std::vector<ToggleSpec> orchestration_toggles() {
  return {
      {"memory_recall_enabled", "Memory auto-recall (RAG injection)",
       "Hybrid-search the hub store on task prompt text and inject top-K scored memories into the "
       "model system prompt.",
       true},
      {"confirm_new_enrollment", "Confirm new enrollment",
       "Confirm before a wake enrolls a not-yet-team-member identity.", true},
      {"confirm_broadcast", "Confirm broadcasts", "Confirm before an all/team broadcast send.", true},
      {"auto_enrollment_allowed", "Allow auto-enrollment",
       "Whether a wake may enroll a brand-new harness identity at all. When off, a wake to an "
       "unknown identity is refused rather than silently enrolling it.",
       true},
      {"export_enabled", "Allow non-destructive export", "Whether Markdown export actions are available.", true},
      {"allow_metered_quota_probes", "Allow metered usage probes",
       "A few harnesses (Antigravity CLI, OpenCode Go, Muse) expose no free usage endpoint, so checking "
       "their quota costs a model turn. Off shows those as unavailable instead of spending tokens. "
       "Global only.",
       false},
      {"quota_auto_refresh_enabled", "Background usage auto-refresh",
       "Periodically refresh provider usage meters in the background. Off by default to avoid "
       "spending tokens on metered providers unattended. Global only.",
       false},
  };
}

std::vector<std::string> sandbox_levels() { return {"strict", "standard", "permissive"}; }

Request update_orchestration(const std::string& workspace, const std::string& field, const JsonValue& value) {
  return {"PATCH", "/ca/settings/orchestration",
          dump({{"workspace", text_or_null(workspace)}, {"patch", JsonValue(JsonObject{{field, value}})}})};
}

int64_t clamp_memory_recall_limit(double value) {
  if (!std::isfinite(value)) return 1;
  return std::clamp<int64_t>(static_cast<int64_t>(std::floor(value)), 1, 20);
}

int64_t clamp_quota_interval(double value) {
  if (!std::isfinite(value)) return 30;
  return std::clamp<int64_t>(static_cast<int64_t>(std::floor(value)), 30, 3600);
}

bool set_retention_days(const std::string& workspace, const std::string& text, Request& out,
                        std::string& error) {
  const std::string trimmed = trim(text);
  std::optional<int64_t> days;
  if (!trimmed.empty()) {
    days = positive_whole(trimmed);
    if (!days) {
      error = "Retention days must be empty (indefinite) or a positive whole number.";
      return false;
    }
  }
  if (!workspace.empty() && !days) {
    error = "A workspace override needs a concrete day count. Use Reset to Global to clear it.";
    return false;
  }
  out = {"PUT", "/ca/settings/retention-days",
         dump({{"workspace", text_or_null(workspace)}, {"days", days ? JsonValue(*days) : JsonValue(nullptr)}})};
  error.clear();
  return true;
}

bool parse_standing_policy(const std::string& body, StandingPolicy& out) {
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.confirm_wakes = bool_at(root, "confirm_wakes", true);
  out.allow_auto_wake = bool_at(root, "allow_auto_wake", true);
  return true;
}

Request set_confirm_wakes(bool value) {
  return {"PUT", "/ca/settings/standing-policy/confirm-wakes", dump({{"value", JsonValue(value)}})};
}

Request set_allow_auto_wake(bool value) {
  return {"PUT", "/ca/settings/standing-policy/allow-auto-wake", dump({{"value", JsonValue(value)}})};
}

bool parse_budgets(const std::string& body, std::vector<BudgetStatus>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& b : *rows) {
    if (!b.is_object()) continue;
    out.push_back({str_at(b, "agent_id"), num_at(b, "limit_units"), num_at(b, "spent_units"),
                   bool_at(b, "paused"), str_at(b, "updated_at")});
  }
  return true;
}

bool set_agent_budget(const std::string& agent_id, const std::string& limit_text, Request& out,
                      std::string& error) {
  const std::string agent = trim(agent_id);
  const std::string text = trim(limit_text);
  double limit = 0;
  bool ok = !agent.empty() && !text.empty();
  if (ok) {
    size_t used = 0;
    try {
      limit = std::stod(text, &used);
    } catch (...) {
      ok = false;
    }
    ok = ok && used == text.size() && std::isfinite(limit) && limit > 0;
  }
  if (!ok) {
    error = "Budget needs an agent id and a limit greater than 0.";
    return false;
  }
  out = {"PUT", kAgentBudgetsPath, dump({{"agent_id", JsonValue(agent)}, {"limit_units", JsonValue(limit)}})};
  error.clear();
  return true;
}

std::string budget_text(const BudgetStatus& budget) {
  return format_number(budget.spent_units, 6) + " / " + format_number(budget.limit_units, 6) + " units";
}

// ---- Credentials -------------------------------------------------------------------------------

bool parse_credential_fields(const std::string& body, std::vector<CredentialField>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& f : *rows) {
    if (!f.is_object()) continue;
    out.push_back({str_at(f, "id"), str_at(f, "displayName"), str_at(f, "ownerKind"), str_at(f, "ownerKey"),
                   str_at(f, "envVar"), bool_at(f, "secret"), str_at(f, "scope"), str_at(f, "docsUrl"),
                   str_at(f, "notes")});
  }
  return true;
}

bool parse_secret_status(const std::string& body, SecretStatus& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.key = str_at(root, "key");
  out.source = str_at(root, "source", "none");
  out.is_set = bool_at(root, "isSet");
  out.updated_at = opt_int_at(root, "updatedAt");
  return true;
}

std::string credential_status_path(const std::string& field_id) {
  return "/ca/settings/credentials/status" + query({{"field_id", field_id}});
}

Request credential_set(const std::string& field_id, const std::string& value) {
  return {"POST", "/ca/settings/credentials/set",
          dump({{"field_id", JsonValue(field_id)}, {"value", JsonValue(value)}})};
}

Request credential_clear(const std::string& field_id) {
  return {"POST", "/ca/settings/credentials/clear", dump({{"field_id", JsonValue(field_id)}})};
}

std::string secret_source_label(const SecretStatus& status) {
  if (!status.is_set) return "Not Set";
  if (status.source == "keychain") return "Keychain";
  if (status.source == "file") return "File";
  if (status.source == "env_var") return "Env Var";
  return "Not Set";
}

Tone secret_source_tone(const SecretStatus& status) {
  if (!status.is_set) return Tone::kMuted;
  return status.source == "env_var" ? Tone::kWarn : Tone::kOk;
}

std::string format_updated_at(std::optional<int64_t> epoch_seconds) {
  if (!epoch_seconds || *epoch_seconds <= 0) return {};
  const std::time_t t = static_cast<std::time_t>(*epoch_seconds);
  std::tm tm{};
  if (!gmtime_r(&t, &tm)) return {};
  char buf[32];
  std::strftime(buf, sizeof(buf), "%Y-%m-%d", &tm);
  return std::string("Last saved ") + buf;
}

std::vector<CredentialGroup> group_credential_fields(const std::vector<CredentialField>& fields) {
  const std::vector<std::pair<std::string, std::string>> order = {
      {"provider", "Providers"}, {"harness", "Harnesses"}, {"tool", "Tools"}, {"mcp", "MCP Servers"}};
  std::vector<CredentialGroup> out;
  for (const auto& [kind, label] : order) {
    CredentialGroup group{kind, label, {}};
    for (const auto& f : fields) {
      if (f.owner_kind == kind) group.fields.push_back(f);
    }
    if (!group.fields.empty()) out.push_back(std::move(group));
  }
  return out;
}

bool parse_linked_accounts(const std::string& body, std::vector<LinkedAccount>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& a : *rows) {
    if (!a.is_object()) continue;
    out.push_back({str_at(a, "provider"), str_at(a, "externalLabel"), str_at(a, "connectionKind"),
                   bool_at(a, "isLinked"), opt_int_at(a, "linkedAt"), str_at(a, "source")});
  }
  return true;
}

std::string account_display_name(const std::string& provider) {
  static const std::map<std::string, std::string> kNames = {{"openai", "ChatGPT / OpenAI"},
                                                            {"anthropic", "Claude (Anthropic)"},
                                                            {"google", "Google / Gemini"},
                                                            {"deepseek", "DeepSeek"}};
  const auto it = kNames.find(provider);
  return it == kNames.end() ? provider : it->second;
}

Request link_account(const std::string& provider, const std::string& label) {
  return {"POST", "/ca/settings/credentials/accounts/link-cli",
          dump({{"provider", JsonValue(provider)}, {"external_label", text_or_null(trim(label))}})};
}

Request unlink_account(const std::string& provider) {
  return {"POST", "/ca/settings/credentials/accounts/unlink", dump({{"provider", JsonValue(provider)}})};
}

// ---- Team profiles and roles -------------------------------------------------------------------

bool parse_agents(const std::string& body, std::vector<AgentRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& a : *rows) {
    if (!a.is_object()) continue;
    out.push_back({str_at(a, "id"), str_at(a, "display_name"), str_at(a, "role"), bool_at(a, "team_member")});
  }
  return true;
}

std::string display_name_error(const std::vector<AgentRow>& agents, const std::string& agent_id,
                               const std::string& name) {
  const std::string trimmed = trim(name);
  if (trimmed.empty()) return "Display name cannot be empty.";
  if (trimmed.size() > 64) return "Display name cannot exceed 64 characters.";
  for (const auto& a : agents) {
    if (a.id != agent_id && lower(a.display_name) == lower(trimmed)) {
      return "Display name \"" + trimmed + "\" is already in use by @" + a.id + ".";
    }
  }
  return {};
}

Request set_display_name(const std::string& agent_id, const std::string& name) {
  return {"PATCH", "/ca/agents/display-name",
          dump({{"agent_id", JsonValue(agent_id)}, {"display_name", JsonValue(trim(name))}})};
}

std::string team_role_error(const std::string& role) {
  return trim(role).size() > 64 ? "Role cannot exceed 64 characters" : std::string();
}

Request set_team_role(const std::string& agent_id, const std::string& role) {
  return {"PATCH", "/ca/agents/role", dump({{"agent_id", JsonValue(agent_id)}, {"role", text_or_null(trim(role))}})};
}

std::vector<ProviderOption> team_role_presets() {
  return {{"lead", "Team Lead"}, {"reviewer", "Reviewer"}, {"implementer", "Implementer"}, {"observer", "Observer"}};
}

bool parse_roles(const std::string& body, std::vector<PermissionRole>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& r : *rows) {
    if (!r.is_object()) continue;
    PermissionRole role;
    role.id = str_at(r, "id");
    role.display_name = str_at(r, "display_name");
    role.is_builtin = bool_at(r, "is_builtin");
    role.daily_ungated_quota = opt_int_at(r, "daily_ungated_quota");
    role.max_broadcast_recipients = opt_int_at(r, "max_broadcast_recipients");
    role.can_archive_messages = bool_at(r, "can_archive_messages");
    role.can_update_agent_roles = bool_at(r, "can_update_agent_roles");
    role.can_allocate_tasks = bool_at(r, "can_allocate_tasks");
    role.responsibilities = strings_at(r, "responsibilities");
    out.push_back(std::move(role));
  }
  return true;
}

std::string agent_roles_path(const std::string& agent_id) {
  return "/ca/roles/agent" + query({{"agent_id", agent_id}});
}

std::string role_permissions_text(const PermissionRole& role) {
  std::vector<std::string> parts;
  if (role.can_archive_messages) parts.push_back("archive messages");
  if (role.can_update_agent_roles) parts.push_back("update roles");
  if (role.can_allocate_tasks) parts.push_back("allocate tasks");
  if (parts.empty()) return "none";
  std::string out;
  for (const auto& p : parts) out += (out.empty() ? "" : ", ") + p;
  return out;
}

std::string role_limits_text(const PermissionRole& role) {
  const std::string quota =
      role.daily_ungated_quota ? std::to_string(*role.daily_ungated_quota) + "/day ungated" : "no daily cap";
  const std::string broadcast = role.max_broadcast_recipients
                                    ? std::to_string(*role.max_broadcast_recipients) + " broadcast recipients"
                                    : "any broadcast size";
  return quota + ", " + broadcast;
}

Request assign_role(const std::string& agent_id, const std::string& role_id) {
  return {"POST", "/ca/roles/assign", dump({{"agent_id", JsonValue(agent_id)}, {"role_id", JsonValue(role_id)}})};
}

Request unassign_role(const std::string& agent_id, const std::string& role_id) {
  return {"POST", "/ca/roles/unassign", dump({{"agent_id", JsonValue(agent_id)}, {"role_id", JsonValue(role_id)}})};
}

// ---- MCP tabs ----------------------------------------------------------------------------------

Request mcp_set_enabled(const std::string& family, const std::string& workspace, const std::string& key,
                        bool enabled) {
  return {"POST", "/ca/mcp/" + family + "/set-enabled",
          dump({{"workspace", JsonValue(workspace)}, {"key", JsonValue(key)}, {"enabled", JsonValue(enabled)}})};
}

Request mcp_reapply(const std::string& family, const std::string& workspace) {
  return {"POST", "/ca/mcp/" + family + "/reapply", dump({{"workspace", JsonValue(workspace)}})};
}

std::string codex_snippet_path(const std::string& workspace) {
  return "/ca/mcp/creative/codex-snippet" + query({{"workspace", workspace}});
}

std::string written_configs_notice(const std::vector<std::string>& written, bool reapply) {
  if (written.empty()) return reapply ? "No MCP configs were modified." : std::string();
  std::string list;
  for (const auto& path : written) list += (list.empty() ? "" : ", ") + shorten_path(path, 30);
  return (reapply ? "Re-applied MCP configs: " : "Updated MCP configs: ") + list;
}

bool parse_json_string(const std::string& body, std::string& out) {
  JsonValue root;
  if (!parse_json(body, root) || !root.is_string()) return false;
  out = root.as_string();
  return true;
}

// ---- Danger ------------------------------------------------------------------------------------

std::vector<DangerAction> danger_actions() {
  return {
      {"reset_workspace", "Reset Workspace Overrides", "Reset Overrides", "Confirm Reset",
       "Cancel (Keep Overrides)", false},
      {"purge_transcript", "Purge Workspace Transcript", "Purge Transcript", "Confirm Purge",
       "Cancel (Keep Transcript)", true},
      {"purge_memories", "Purge Workspace Memories", "Purge Memories", "Confirm Purge", "Cancel (Keep Memories)",
       true},
      {"purge_data", "Purge All Workspace Data", "Purge Workspace Data", "Confirm Purge", "Cancel (Keep Data)",
       true},
      {"delete_profile", "Delete Provider Profile", "Delete Profile", "Confirm Delete", "Cancel (Keep Profile)",
       true},
  };
}

std::string danger_description(const std::string& action_id, const std::string& workspace_label) {
  if (action_id == "reset_workspace") {
    return "Clears configuration-policy, retention, export/linking, default-session, and harness-profile "
           "overrides for the active workspace (" + workspace_label +
           "), reverting them to global defaults. This is recoverable: no profiles, transcripts, messages, "
           "or memories are deleted.";
  }
  if (action_id == "purge_transcript") {
    return "Permanently deletes every message recorded against " + workspace_label +
           " (all kinds and statuses). Irreversible: rows are hard-deleted, not cancelled. Memories, "
           "profiles, wakes, and other workspaces are untouched.";
  }
  if (action_id == "purge_memories") {
    return "Permanently deletes every memory recorded against " + workspace_label +
           " (all tiers, including non-stale ones, unlike retention purge, which only takes stale rows). "
           "Irreversible. Transcripts, profiles, wakes, and other workspaces are untouched.";
  }
  if (action_id == "purge_data") {
    return "Permanently deletes the transcript and memories for " + workspace_label +
           " in one action, with a single audit event naming both counts. Irreversible. Profiles, wakes, "
           "harness registrations, and other workspaces are untouched.";
  }
  return "Permanently deletes a global named provider profile. Workspaces using it fall back to no "
         "workspace default. Irreversible, though an identical profile can be re-created afterwards. An "
         "audit event records the removal.";
}

std::string danger_prompt(const std::string& action_id, const std::string& target) {
  if (action_id == "reset_workspace") {
    return "To confirm resetting overrides for " + target + ", type the workspace name below:";
  }
  if (action_id == "purge_transcript") {
    return "To confirm permanently deleting the transcript for " + target + ", type the workspace name below:";
  }
  if (action_id == "purge_memories") {
    return "To confirm permanently deleting memories for " + target + ", type the workspace name below:";
  }
  if (action_id == "purge_data") {
    return "To confirm permanently deleting all data for " + target + ", type the workspace name below:";
  }
  return "To confirm permanently deleting profile " + target + ", type the profile name below:";
}

std::string danger_mismatch(const std::string& action_id, const std::string& target) {
  const std::string what = action_id == "reset_workspace"    ? "workspace override reset"
                           : action_id == "purge_transcript" ? "transcript purge"
                           : action_id == "purge_memories"   ? "memory purge"
                           : action_id == "purge_data"       ? "workspace data purge"
                                                             : "profile deletion";
  return "Type \"" + target + "\" to confirm " + what + ".";
}

bool confirm_matches(const std::string& typed, const std::string& target) {
  return !target.empty() && trim(typed) == target;
}

Request purge_request(const std::string& action_id, const std::string& workspace) {
  const std::string verb = action_id == "purge_transcript" ? "purge-transcript"
                           : action_id == "purge_memories" ? "purge-memories"
                                                           : "purge-workspace";
  return {"POST", "/ca/settings/danger/" + verb, dump({{"workspace", JsonValue(workspace)}})};
}

std::string purge_success(const std::string& action_id, const std::string& reply_body,
                          const std::string& basename) {
  JsonValue root;
  parse_json(reply_body, root);
  if (action_id == "purge_data") {
    const int64_t messages = int_at(root, "messages");
    const int64_t memories = int_at(root, "memories");
    return "Purged " + plural(messages, "transcript message", "transcript messages") + " and " +
           plural(memories, "memory", "memories") + " for " + basename + ".";
  }
  const int64_t n = root.is_number() ? root.as_int() : 0;
  if (action_id == "purge_memories") return "Purged " + plural(n, "memory", "memories") + " for " + basename + ".";
  return "Purged " + plural(n, "transcript message", "transcript messages") + " for " + basename + ".";
}

// ---- Diagnostics -------------------------------------------------------------------------------

std::string diagnostics_payload(const EffectiveSettings& effective, const LoadStatus& load,
                                const std::string& workspace, const std::string& log_level,
                                const std::string& timestamp) {
  JsonArray harnesses;
  for (const auto& h : effective.harnesses) {
    harnesses.push_back(JsonValue(JsonObject{{"harness", JsonValue(h.harness)},
                                             {"capture_polling", JsonValue(h.capture_polling)},
                                             {"inject_permission", JsonValue(h.inject_permission)},
                                             {"has_default_profile", JsonValue(!h.default_profile.empty())}}));
  }
  const auto& o = effective.orchestration;
  const JsonObject payload = {
      {"timestamp", JsonValue(timestamp)},
      {"schema_version", JsonValue(effective.schema_version)},
      {"load_status", JsonValue(load.status.empty() ? std::string("unknown") : load.status)},
      {"active_workspace_label", workspace.empty() ? JsonValue(nullptr) : JsonValue(workspace_basename(workspace))},
      {"diagnostic_log_level", JsonValue(log_level)},
      {"profiles_count", JsonValue(static_cast<int64_t>(effective.profiles.size()))},
      {"harnesses", JsonValue(harnesses)},
      {"orchestration_policy",
       JsonValue(JsonObject{{"confirm_new_enrollment", JsonValue(o.confirm_new_enrollment)},
                            {"confirm_broadcast", JsonValue(o.confirm_broadcast)},
                            {"auto_enrollment_allowed", JsonValue(o.auto_enrollment_allowed)},
                            {"sandbox_strictness", JsonValue(o.sandbox_strictness)},
                            {"export_enabled", JsonValue(o.export_enabled)}})},
      {"storage", JsonValue(JsonObject{{"backup_retention", JsonValue(effective.backup_retention)},
                                       {"retention_days", o.retention_days ? JsonValue(*o.retention_days)
                                                                           : JsonValue(nullptr)}})},
  };
  return json_util::json_stringify(JsonValue(payload), true);
}

// ---- Audit -------------------------------------------------------------------------------------

bool parse_audit(const std::string& body, std::vector<AuditRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = root_array(body, root);
  if (!rows) return false;
  for (const auto& e : *rows) {
    if (!e.is_object()) continue;
    AuditRow row{str_at(e, "id"), str_at(e, "path"), str_at(e, "operation"), str_at(e, "observed_at"), {}};
    JsonValue process;
    if (parse_json(str_at(e, "process_json"), process)) row.scope = str_at(process, "scope");
    out.push_back(std::move(row));
  }
  return true;
}

// ---- Sync --------------------------------------------------------------------------------------

bool parse_sync_plan(const std::string& body, SyncPlan& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  const JsonValue* plan = &root;
  if (const auto* inner = root.find("plan"); inner && inner->is_object()) plan = inner;
  out.account_connected = bool_at(*plan, "account_connected");
  out.provider = str_at(*plan, "provider");
  out.local_schema = str_at(*plan, "local_schema");
  out.replica_schema = str_at(*plan, "replica_schema");
  out.schema_warning = str_at(*plan, "schema_warning");
  out.last_verified_base = str_at(*plan, "last_verified_base");
  if (const auto* counts = plan->find("category_counts"); counts && counts->is_object()) {
    for (const auto& [name, value] : *counts->as_object()) out.category_counts.emplace_back(name, value.as_int());
  }
  out.lock_held = bool_at(*plan, "lock_held");
  out.errors = strings_at(*plan, "errors");
  return true;
}

std::vector<std::string> sync_warnings(const std::string& session_body) {
  JsonValue root;
  if (!parse_json(session_body, root)) return {};
  const auto* result = root.find("result");
  return result ? strings_at(*result, "warnings") : std::vector<std::string>{};
}

std::string sync_counts_text(const SyncPlan& plan) {
  if (plan.category_counts.empty()) return "-";
  std::string out;
  for (const auto& [name, count] : plan.category_counts) {
    out += (out.empty() ? "" : " \xC2\xB7 ") + name + ": " + std::to_string(count);
  }
  return out;
}

Request sync_start(const std::string& action) {
  return {"POST", "/ca/sync/start", dump({{"action", JsonValue(action)}})};
}

Request sync_retry() { return {"POST", "/ca/sync/retry", "{}"}; }

Request sync_cancel() { return {"POST", "/ca/sync/cancel", "{}"}; }

// ---- Header ------------------------------------------------------------------------------------

bool parse_workspaces(const std::string& body, std::vector<SavedWorkspace>& out) {
  out.clear();
  JsonValue root;
  if (!parse_json(body, root) || !root.is_array()) return false;
  for (const auto& row : *root.as_array()) {
    SavedWorkspace ws{str_at(row, "name"), str_at(row, "path")};
    if (ws.path.empty()) continue;
    if (ws.name.empty()) ws.name = workspace_basename(ws.path);
    out.push_back(std::move(ws));
  }
  return true;
}

// ---- Paths and failures ------------------------------------------------------------------------

std::string workspace_basename(const std::string& path) {
  std::string trimmed = path;
  while (!trimmed.empty() && (trimmed.back() == '/' || trimmed.back() == '\\')) trimmed.pop_back();
  const auto slash = trimmed.find_last_of("/\\");
  const std::string last = slash == std::string::npos ? trimmed : trimmed.substr(slash + 1);
  return last.empty() ? "workspace" : last;
}

std::string shorten_path(const std::string& path, size_t max) {
  if (path.size() <= max || max < 2) return path;
  return "\xE2\x80\xA6" + path.substr(path.size() - (max - 1));
}

bool is_forbidden(const CaReply& reply) { return reply.status == 403; }

std::string forbidden_banner(const CaReply& reply) {
  const std::string server = error_text(reply.body);
  return "Settings need an overseer account. Control answered 403" + (server.empty() ? "." : ": " + server + ".");
}

}  // namespace rp::dashboard::ca_settings
