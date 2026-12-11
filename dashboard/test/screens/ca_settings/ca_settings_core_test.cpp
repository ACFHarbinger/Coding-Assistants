// ca-settings core: parsers (on golden fixtures where the Rust tests recorded them, else on
// the shapes control answered), every request body with the Rust parameter names, the React
// checks and texts, the typed-confirmation rule, and that a credential value goes only into
// the body of the set request.

#include <iostream>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "screens/ca_settings/ca_settings_core.hpp"

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

void check_eq(const std::string& got, const std::string& want, const std::string& label) {
  ++g_checks;
  if (got != want) {
    std::cerr << "FAIL: " << label << "\n  got:  " << got << "\n  want: " << want << "\n";
    ++g_failures;
  }
}

// Effective settings as control answered them for a workspace with two overrides.
const char* kEffective = R"({"schema_version":1,"workspace":"/home/me/proj",
  "backup_retention":7,"backup_retention_status":"override",
  "default_workspace":"/home/me/proj","default_workspace_status":"inherited",
  "default_session":"s-1","default_session_status":"inherited",
  "profiles":[{"name":"work","provider":"claude","model":null,"base_url":null,"secret_source":"env_var",
               "secret_badge":"env: ANTHROPIC_API_KEY"}],
  "harnesses":[{"harness":"claude","executable":"claude","workdir":null,"capture_polling":true,
                "inject_permission":false,"default_profile":"work","default_profile_status":"override",
                "default_profile_badge":"work","selected_model":"opus","selected_model_status":"inherited",
                "selected_effort":"high","selected_effort_status":"override"}],
  "orchestration":{"confirm_new_enrollment":false,"confirm_new_enrollment_status":"override",
    "confirm_broadcast":true,"confirm_broadcast_status":"inherited","auto_enrollment_allowed":true,
    "auto_enrollment_allowed_status":"inherited","sandbox_strictness":"strict","sandbox_strictness_status":"override",
    "retention_days":30,"retention_days_status":"inherited","export_enabled":true,"export_enabled_status":"inherited",
    "memory_recall_enabled":true,"memory_recall_enabled_status":"inherited","memory_recall_limit":8,
    "memory_recall_limit_status":"inherited","allow_metered_quota_probes":false,"quota_auto_refresh_enabled":true,
    "quota_auto_refresh_interval_secs":600,"link_suggestion_mode":"off","link_suggestion_mode_status":"inherited"}})";

}  // namespace

int main() {
  using namespace rp::dashboard::ca_settings;
  using rp::dashboard::ca_overview_ops::CaReply;
  using rp::dashboard::ca_overview_ops::test::golden_outputs;
  using rp::dashboard::json_util::JsonValue;

  // ---- Tabs -------------------------------------------------------------------------------
  {
    const auto tabs = settings_tabs();
    check(tabs.size() == 11, "eleven tabs");
    check(tabs.front().id == "general" && tabs.back().id == "danger" && tabs.back().dangerous,
          "general first, danger last and marked dangerous");
    int dangerous = 0;
    for (const auto& t : tabs) dangerous += t.dangerous ? 1 : 0;
    check(dangerous == 1, "only the danger zone is dangerous");
  }

  // ---- Effective settings ---------------------------------------------------------------------
  {
    EffectiveSettings e;
    check(parse_effective(kEffective, e), "effective parses");
    check(e.backup_retention == 7 && e.backup_retention_status == "override", "backup retention + status");
    check(e.default_session == "s-1" && e.default_session_status == "inherited", "default session");
    check(e.profiles.size() == 1 && e.profiles[0].secret_badge == "env: ANTHROPIC_API_KEY", "profiles");
    check(e.harnesses.size() == 1 && e.harnesses[0].capture_polling && !e.harnesses[0].inject_permission &&
              e.harnesses[0].default_profile_status == "override" && e.harnesses[0].selected_effort == "high",
          "harness row");
    const auto& o = e.orchestration;
    check(!o.confirm_new_enrollment && o.is_override("confirm_new_enrollment"), "override flag");
    check(!o.is_override("confirm_broadcast"), "inherited flag");
    check(o.sandbox_strictness == "strict" && o.retention_days && *o.retention_days == 30, "sandbox, retention");
    check(o.memory_recall_limit == 8 && o.quota_auto_refresh_interval_secs == 600, "numbers");
    check(o.flag("quota_auto_refresh_enabled") && !o.flag("allow_metered_quota_probes") && !o.flag("bogus"),
          "flag() reads the toggles only");
    check_eq(status_pill_text("override"), "Workspace Override", "override pill");
    check_eq(status_pill_text("inherited"), "Inherited", "inherited pill");
    check(!parse_effective("[]", e), "a list is not effective settings");
  }
  {
    LoadStatus s;
    check(parse_load_status(R"({"status":"loaded"})", s) && !load_status_degraded(s) && load_status_banner(s).empty(),
          "loaded: no banner");
    check(parse_load_status(R"({"status":"invalid","reason":"bad toml"})", s) && load_status_degraded(s) &&
              load_status_banner(s).find("bad toml") != std::string::npos,
          "invalid: banner names the reason");
  }

  // ---- Requests: settings --------------------------------------------------------------------
  {
    check_eq(effective_path(""), "/ca/settings/effective", "global effective path");
    check_eq(effective_path("/a b"), "/ca/settings/effective?workspace=%2Fa%20b", "workspace effective path");
    auto r = update_backup_retention("", 4);
    check_eq(r.verb + " " + r.path, "PATCH /ca/settings", "retention verb");
    check_eq(r.body, R"({"patch":{"backup_retention":4},"workspace":null})", "retention body (global null)");
    r = reset_field("/w", "default_session");
    check_eq(r.body, R"({"field":"default_session","workspace":"/w"})", "reset-field body");
    r = set_default_workspace("");
    check_eq(r.verb + " " + r.path + " " + r.body, R"(PUT /ca/settings/default-workspace {"workspace":null})",
             "clearing the default workspace sends null");
    r = set_default_session("/w", "s-2");
    check_eq(r.body, R"({"session":"s-2","workspace":"/w"})", "default-session body");
    check(workspace_reset_fields().size() == 9, "nine reset fields");
  }

  // ---- Profiles ------------------------------------------------------------------------------
  {
    Request r;
    std::string error;
    ProfileDraft d;
    check(!upsert_profile(d, r, error) && error == "Profile name is required.", "profile name required");
    d.name = " work ";
    d.secret_param = " ";
    check(!upsert_profile(d, r, error) && error.find("Environment variable name is required") == 0,
          "env var required");
    d.secret_kind = "keychain";
    check(!upsert_profile(d, r, error) && error == "Keychain identifier is required.", "keychain id required");
    d.secret_kind = "provider_login";
    check(upsert_profile(d, r, error) && error.empty(), "provider login needs no parameter");
    check_eq(r.body,
             R"({"profile":{"base_url":null,"model":null,"name":"work","provider":"claude","secret":{"kind":"provider_login"}}})",
             "profile body");
    d.secret_kind = "env_var";
    d.secret_param = "ANTHROPIC_API_KEY";
    d.model = "opus";
    check(upsert_profile(d, r, error), "env profile");
    check(r.body.find(R"("secret":{"kind":"env_var","name":"ANTHROPIC_API_KEY"})") != std::string::npos,
          "env secret ref");
    r = rename_profile("a", "b");
    check_eq(r.verb + " " + r.path + " " + r.body, R"(POST /ca/settings/profiles/rename {"from":"a","to":"b"})",
             "rename");
    r = remove_profile("my work");
    check_eq(r.verb + " " + r.path, "DELETE /ca/settings/profiles?name=my%20work", "delete by query");
    check(r.body.empty(), "DELETE has no body");
    check_eq(default_secret_env("grok"), "XAI_API_KEY", "grok env");
    check(default_secret_env("custom").empty(), "custom keeps the last env");
  }

  // ---- Harnesses -----------------------------------------------------------------------------
  {
    HarnessRow row;
    row.harness = "claude";
    row.executable = "claude";
    row.capture_polling = true;
    auto r = toggle_harness_field(row, "inject_permission");
    check_eq(r.verb + " " + r.path, "PUT /ca/settings/harnesses", "harness verb");
    check_eq(r.body,
             R"({"settings":{"capture_polling":true,"executable":"claude","harness":"claude","inject_permission":true,"workdir":null}})",
             "toggle keeps the row and flips one field");
    r = select_workspace_profile("/w", "claude", "");
    check_eq(r.verb + " " + r.path, "DELETE /ca/settings/workspace-default-profile?workspace=%2Fw&harness=claude",
             "clearing the profile resets it");
    r = select_workspace_profile("/w", "claude", "work");
    check_eq(r.body, R"({"harness":"claude","profile":"work","workspace":"/w"})", "set profile body");
    r = select_harness_value("", "claude", "model", "");
    check_eq(r.path + " " + r.body, R"(/ca/settings/harness-models/model {"harness":"claude","model":null})",
             "global model none");
    r = select_harness_value("/w", "claude", "effort", "high");
    check_eq(r.path + " " + r.body,
             R"(/ca/settings/harness-models/workspace-effort {"effort":"high","harness":"claude","workspace":"/w"})",
             "workspace effort");
    r = reset_workspace_harness_value("/w", "grok", "model");
    check_eq(r.verb + " " + r.path, "DELETE /ca/settings/harness-models/workspace-model?workspace=%2Fw&harness=grok",
             "reset workspace model");
    std::map<std::string, HarnessCatalog> catalogs;
    check(parse_catalogs(R"({"claude":{"harness":"claude","models":["opus","sonnet"],"effort_options":["low","high"]}})",
                         catalogs) &&
              catalogs["claude"].models.size() == 2 && catalogs["claude"].effort_options[1] == "high",
          "catalogs");
    std::vector<ProfileSnapshot> profiles = {{"a", "claude", "", "", "", ""}, {"b", "grok", "", "", "", ""},
                                             {"c", "custom", "", "", "", ""}};
    const auto choices = profile_choices(profiles, "claude");
    check(choices.size() == 2 && choices[0] == "a" && choices[1] == "c", "own provider and custom profiles");
    check_eq(harness_title("chat"), "Codex / OpenAI", "chat title");
  }

  // ---- Orchestration -------------------------------------------------------------------------
  {
    check(orchestration_toggles().size() == 7 && orchestration_toggles().front().field == "memory_recall_enabled",
          "seven toggles, memory recall first");
    auto r = update_orchestration("", "sandbox_strictness", JsonValue(std::string("strict")));
    check_eq(r.verb + " " + r.path + " " + r.body,
             R"(PATCH /ca/settings/orchestration {"patch":{"sandbox_strictness":"strict"},"workspace":null})",
             "orchestration patch");
    check(clamp_memory_recall_limit(0) == 1 && clamp_memory_recall_limit(99) == 20 &&
              clamp_memory_recall_limit(7.9) == 7,
          "recall limit clamp");
    check(clamp_quota_interval(5) == 30 && clamp_quota_interval(10000) == 3600, "interval clamp");
    Request out;
    std::string error;
    check(set_retention_days("", "", out, error) && out.body == R"({"days":null,"workspace":null})",
          "global indefinite");
    check(!set_retention_days("/w", "", out, error) && error.find("concrete day count") != std::string::npos,
          "workspace needs a day count");
    check(!set_retention_days("", "1.5", out, error) && error.find("positive whole number") != std::string::npos,
          "no fractions");
    check(!set_retention_days("", "0", out, error), "no zero");
    check(set_retention_days("/w", " 14 ", out, error) && out.body == R"({"days":14,"workspace":"/w"})",
          "workspace days");
    check(!set_agent_budget("", "5", out, error) && error == "Budget needs an agent id and a limit greater than 0.",
          "budget needs an agent");
    check(!set_agent_budget("claude", "-1", out, error), "budget must be positive");
    check(!set_agent_budget("claude", "5x", out, error), "budget must be a number");
    check(set_agent_budget(" claude ", "2.5", out, error) && out.verb == "PUT" &&
              out.body == R"({"agent_id":"claude","limit_units":2.5})",
          "budget body");
    r = set_confirm_wakes(false);
    check_eq(r.path + " " + r.body, R"(/ca/settings/standing-policy/confirm-wakes {"value":false})", "confirm wakes");
    r = set_allow_auto_wake(true);
    check_eq(r.path, "/ca/settings/standing-policy/allow-auto-wake", "auto wake");
  }
  {
    const auto outputs = golden_outputs("store_work/settings_get_standing_policy.json");
    check(outputs.size() == 2, "standing policy golden cases");
    StandingPolicy p;
    if (outputs.size() == 2) {
      check(parse_standing_policy(outputs[0], p) && !p.confirm_wakes && p.allow_auto_wake, "golden policy 1");
      check(parse_standing_policy(outputs[1], p) && p.confirm_wakes && !p.allow_auto_wake, "golden policy 2");
    }
  }
  {
    const auto outputs = golden_outputs("store_work/settings_list_agent_budgets.json");
    check(outputs.size() == 2, "budget golden cases");
    std::vector<BudgetStatus> b;
    if (outputs.size() == 2) {
      check(parse_budgets(outputs[0], b) && b.empty(), "no budgets");
      check(parse_budgets(outputs[1], b) && b.size() == 2 && b[1].agent_id == "grok" && b[1].limit_units == 2.5,
            "golden budgets");
      if (b.size() == 2) check_eq(budget_text(b[1]), "0 / 2.5 units", "budget text");
    }
  }

  // ---- Roles and team ------------------------------------------------------------------------
  {
    const auto outputs = golden_outputs("store_work/hub_list_roles.json");
    check(!outputs.empty(), "roles golden");
    std::vector<PermissionRole> roles;
    if (!outputs.empty()) {
      check(parse_roles(outputs[0], roles) && roles.size() >= 2, "roles parse");
      if (roles.size() >= 2) {
        check(roles[0].id == "cto" && roles[0].is_builtin && !roles[0].daily_ungated_quota, "cto row");
        check_eq(role_permissions_text(roles[0]), "archive messages, update roles, allocate tasks", "cto may");
        check_eq(role_limits_text(roles[0]), "no daily cap, any broadcast size", "cto limits");
        check_eq(role_limits_text(roles[1]), "10/day ungated, 5 broadcast recipients", "co-lead limits");
        check_eq(role_permissions_text(roles[1]), "none", "co-lead may nothing");
        check(roles[1].responsibilities.size() == 1 && roles[1].responsibilities[0] == "reviewer",
              "responsibilities");
      }
    }
    auto r = assign_role("claude", "cto");
    check_eq(r.path + " " + r.body, R"(/ca/roles/assign {"agent_id":"claude","role_id":"cto"})", "assign");
    r = unassign_role("claude", "cto");
    check_eq(r.path, "/ca/roles/unassign", "unassign");
    check_eq(agent_roles_path("claude"), "/ca/roles/agent?agent_id=claude", "agent roles path");

    std::vector<AgentRow> agents;
    check(parse_agents(R"([{"id":"claude","display_name":"Claude","role":"lead","team_member":true},
                          {"id":"grok","display_name":"Grok","role":null}])",
                       agents) &&
              agents.size() == 2 && agents[0].role == "lead" && agents[1].role.empty(),
          "agents");
    check_eq(display_name_error(agents, "claude", "  "), "Display name cannot be empty.", "empty name");
    check_eq(display_name_error(agents, "claude", std::string(65, 'x')), "Display name cannot exceed 64 characters.",
             "long name");
    check_eq(display_name_error(agents, "claude", "grok"), "Display name \"grok\" is already in use by @grok.",
             "taken name (case-insensitive)");
    check(display_name_error(agents, "claude", "Claude").empty(), "own name is fine");
    r = set_display_name("claude", " Claude Code ");
    check_eq(r.verb + " " + r.path + " " + r.body,
             R"(PATCH /ca/agents/display-name {"agent_id":"claude","display_name":"Claude Code"})", "rename body");
    r = set_team_role("claude", "  ");
    check_eq(r.body, R"({"agent_id":"claude","role":null})", "blank role clears");
    check(!team_role_error(std::string(65, 'r')).empty() && team_role_error("lead").empty(), "role length");
    check(team_role_presets().size() == 4, "four presets");
  }

  // ---- Credentials ---------------------------------------------------------------------------
  {
    std::vector<CredentialField> fields;
    check(parse_credential_fields(
              R"([{"id":"provider.deepseek.api_key","displayName":"DeepSeek API key","ownerKind":"provider",
                   "ownerKey":"deepseek","envVar":"DEEPSEEK_API_KEY","secret":true,"scope":"global",
                   "docsUrl":"https://example.invalid/docs","notes":""},
                  {"id":"mcp.perplexity.api_key","displayName":"Perplexity","ownerKind":"mcp","ownerKey":"perplexity",
                   "envVar":"PERPLEXITY_API_KEY","secret":true,"scope":"global","docsUrl":"","notes":""},
                  {"id":"harness.grok.base","displayName":"Grok base URL","ownerKind":"harness","ownerKey":"grok",
                   "envVar":"","secret":false,"scope":"global","docsUrl":"","notes":""}])",
              fields) &&
              fields.size() == 3 && fields[0].env_var == "DEEPSEEK_API_KEY" && fields[0].secret,
          "credential fields (camelCase)");
    const auto groups = group_credential_fields(fields);
    check(groups.size() == 3 && groups[0].label == "Providers" && groups[1].label == "Harnesses" &&
              groups[2].label == "MCP Servers",
          "groups in React order");
    SecretStatus s;
    check(parse_secret_status(R"({"key":"provider.deepseek.api_key","source":"keychain","isSet":true,"updatedAt":1765411200})",
                              s) &&
              s.is_set && secret_source_label(s) == "Keychain" && secret_source_tone(s) == rp::dashboard::ca_overview_ops::Tone::kOk,
          "keychain status");
    check_eq(format_updated_at(s.updated_at), "Last saved 2025-12-11", "updated at (UTC)");
    check(parse_secret_status(R"({"key":"k","source":"env_var","isSet":true,"updatedAt":null})", s) &&
              secret_source_label(s) == "Env Var" && format_updated_at(s.updated_at).empty(),
          "env var status");
    check(parse_secret_status(R"({"key":"k","source":"none","isSet":false})", s) && secret_source_label(s) == "Not Set",
          "unset");
    // The value goes only into the set request's body.
    const std::string secret = "sk-test-NOT-A-REAL-KEY-0001";
    const Request set = credential_set("provider.deepseek.api_key", secret);
    check_eq(set.verb + " " + set.path, "POST /ca/settings/credentials/set", "set route");
    check_eq(set.body, R"({"field_id":"provider.deepseek.api_key","value":"sk-test-NOT-A-REAL-KEY-0001"})", "set body");
    check(set.path.find(secret) == std::string::npos, "the value is never in the path");
    const Request clear = credential_clear("provider.deepseek.api_key");
    check_eq(clear.body, R"({"field_id":"provider.deepseek.api_key"})", "clear body");
    check_eq(credential_status_path("provider.deepseek.api_key"),
             "/ca/settings/credentials/status?field_id=provider.deepseek.api_key", "status path");

    std::vector<LinkedAccount> accounts;
    check(parse_linked_accounts(R"([{"provider":"openai","externalLabel":null,"connectionKind":"vendor_cli_login",
                                     "isLinked":false,"linkedAt":null,"source":"none"}])",
                                accounts) &&
              accounts.size() == 1 && !accounts[0].is_linked,
          "accounts");
    check_eq(account_display_name("openai"), "ChatGPT / OpenAI", "account name");
    check_eq(link_account("openai", "  ").body, R"({"external_label":null,"provider":"openai"})", "blank label null");
    check_eq(unlink_account("openai").path, "/ca/settings/credentials/accounts/unlink", "unlink path");
  }

  // ---- MCP -----------------------------------------------------------------------------------
  {
    auto r = mcp_set_enabled("creative", "/w", "blender", true);
    check_eq(r.verb + " " + r.path + " " + r.body,
             R"(POST /ca/mcp/creative/set-enabled {"enabled":true,"key":"blender","workspace":"/w"})", "set-enabled");
    r = mcp_reapply("external", "/w");
    check_eq(r.path + " " + r.body, R"(/ca/mcp/external/reapply {"workspace":"/w"})", "reapply");
    check_eq(codex_snippet_path("/w"), "/ca/mcp/creative/codex-snippet?workspace=%2Fw", "snippet path");
    check_eq(written_configs_notice({}, true), "No MCP configs were modified.", "no configs");
    check(written_configs_notice({}, false).empty(), "silent when nothing was written by a toggle");
    std::string snippet;
    check(parse_json_string(R"("[mcp_servers.blender]\n")", snippet) && snippet == "[mcp_servers.blender]\n",
          "snippet string");
    check(!parse_json_string("{}", snippet), "an object is not a snippet");
  }

  // ---- Danger --------------------------------------------------------------------------------
  {
    const auto actions = danger_actions();
    check(actions.size() == 5 && !actions[0].red && actions[1].red, "reset is amber, purges red");
    check(!confirm_matches("", "proj"), "empty text never confirms");
    check(!confirm_matches("Proj", "proj"), "case matters");
    check(confirm_matches("  proj ", "proj"), "trimmed text confirms");
    check(!confirm_matches("anything", ""), "no target never confirms");
    check_eq(danger_prompt("purge_data", "proj"),
             "To confirm permanently deleting all data for proj, type the workspace name below:", "prompt");
    check_eq(danger_mismatch("purge_memories", "proj"), "Type \"proj\" to confirm memory purge.", "mismatch");
    auto r = purge_request("purge_transcript", "/home/me/proj");
    check_eq(r.verb + " " + r.path + " " + r.body,
             R"(POST /ca/settings/danger/purge-transcript {"workspace":"/home/me/proj"})", "purge transcript");
    check_eq(purge_request("purge_data", "/w").path, "/ca/settings/danger/purge-workspace", "purge workspace");
    check_eq(purge_success("purge_transcript", "1", "proj"), "Purged 1 transcript message for proj.", "singular");
    check_eq(purge_success("purge_memories", "3", "proj"), "Purged 3 memories for proj.", "plural");
    check_eq(purge_success("purge_data", R"({"messages":2,"memories":1})", "proj"),
             "Purged 2 transcript messages and 1 memory for proj.", "both counts");
    check(danger_description("purge_transcript", "proj").find("proj") != std::string::npos, "description label");
  }

  // ---- Diagnostics, audit, sync, header ------------------------------------------------------
  {
    EffectiveSettings e;
    parse_effective(kEffective, e);
    LoadStatus load{"loaded", ""};
    const std::string payload = diagnostics_payload(e, load, "/home/me/secret-place/proj", "debug", "T");
    check(payload.find("/home/me") == std::string::npos, "no absolute path in the payload");
    check(payload.find("\"proj\"") != std::string::npos, "workspace as its basename");
    check(payload.find("ANTHROPIC_API_KEY") == std::string::npos && payload.find("opus") == std::string::npos,
          "no secret names or model ids");
    check(payload.find("\"debug\"") != std::string::npos && payload.find("\"loaded\"") != std::string::npos,
          "log level and load status");

    std::vector<AuditRow> rows;
    check(parse_audit(R"([{"id":"a1","root_path":"settings","path":"backup_retention","operation":"update",
                           "observed_at":"2026-12-11T10:00:00Z","process_json":"{\"field\":\"backup_retention\",\"scope\":\"/w\"}"}])",
                      rows) &&
              rows.size() == 1 && rows[0].scope == "/w" && rows[0].operation == "update",
          "audit row with scope");

    SyncPlan plan;
    check(parse_sync_plan(R"({"plan":{"account_connected":false,"local_schema":"3","replica_schema":"",
                              "category_counts":{"hub_database":3,"secret_config":1},"lock_held":true,"errors":["x"]},
                              "lock":null})",
                          plan) &&
              !plan.account_connected && plan.lock_held && plan.errors.size() == 1,
          "sync status");
    check_eq(sync_counts_text(plan), "hub_database: 3 \xC2\xB7 secret_config: 1", "sync counts");
    check(sync_warnings(R"({"result":{"warnings":["w1"]}})").size() == 1, "sync warnings");
    check_eq(sync_start("up").body, R"({"action":"up"})", "sync start");

    std::vector<SavedWorkspace> saved;
    check(parse_workspaces(R"([{"id":"1","name":"Main","path":"/home/me/proj"},{"id":"2","name":"","path":"/x/y"},
                               {"id":"3","name":"none","path":""}])",
                           saved) &&
              saved.size() == 2 && saved[1].name == "y",
          "saved workspaces");

    check_eq(workspace_basename("/home/me/proj/"), "proj", "basename trims slashes");
    check_eq(workspace_basename(""), "workspace", "basename fallback");
    check_eq(shorten_path("/a/very/long/path/here", 10), "\xE2\x80\xA6path/here", "shorten");
    const CaReply forbidden{403, R"({"error": "overseer role required"})", {}};
    check(is_forbidden(forbidden), "403 is forbidden");
    check_eq(forbidden_banner(forbidden), "Settings need an overseer account. Control answered 403: overseer role required.",
             "banner carries the server's text");
  }

  std::cout << g_checks << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
