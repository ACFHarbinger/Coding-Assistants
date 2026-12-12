#include "ca_ops_core.hpp"

#include <algorithm>
#include <charconv>
#include <cmath>

namespace rp::dashboard::ca_overview_ops {

using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;

namespace {

const JsonArray* body_array(const std::string& body, JsonValue& holder) {
  if (!parse_json(body, holder)) return nullptr;
  return holder.as_array();
}

std::string with_workspace(const char* path, const std::string& workspace) {
  return std::string(path) + "?workspace=" + query_value(workspace);
}

JsonValue text_or_null(const std::string& text) {
  return text.empty() ? JsonValue(nullptr) : JsonValue(text);
}

Figure parse_figure(const JsonValue& parent, const std::string& key) {
  Figure f;
  const JsonValue* value = parent.find(key);
  if (!value || !value->is_object()) {
    f.provenance = "unknown";
    return f;
  }
  f.value = opt_num_at(*value, "value");
  f.provenance = str_at(*value, "provenance", "unknown");
  f.unit = str_at(*value, "unit");
  if (const JsonValue* cov = value->find("coverage"); cov && cov->is_object()) {
    f.measured_requests = int_at(*cov, "measured_requests", -1);
    f.total_requests = int_at(*cov, "total_requests", -1);
  }
  return f;
}

// A schema property's empty value, for arguments_template.
JsonValue empty_for(const JsonValue& schema) {
  if (const JsonValue* def = schema.find("default")) return *def;
  std::string type = str_at(schema, "type");
  if (type.empty()) {
    // "type": ["string", "null"] -> the first non-null entry.
    for (const auto& t : array_at(schema, "type")) {
      if (t.is_string() && t.as_string() != "null") {
        type = t.as_string();
        break;
      }
    }
  }
  if (type == "string") return JsonValue(std::string());
  if (type == "integer" || type == "number") return JsonValue(0);
  if (type == "boolean") return JsonValue(false);
  if (type == "array") return JsonValue(JsonArray{});
  if (type == "object") return JsonValue(JsonObject{});
  return JsonValue(nullptr);
}

std::string chars_fixed(double value, int decimals) {
  char buf[512];
  const auto res = std::to_chars(buf, buf + sizeof(buf), value, std::chars_format::fixed, decimals);
  return res.ec == std::errc() ? std::string(buf, res.ptr) : std::string();
}

// Cuts the decimal string `digits` ("1234.5678", no sign) to `decimals` decimals, rounding
// half away from zero on the digits as written.
std::string round_decimal(const std::string& digits, int decimals) {
  const size_t dot = digits.find('.');
  const size_t keep = static_cast<size_t>(decimals);
  if (dot == std::string::npos || digits.size() - dot - 1 <= keep) return digits;
  std::string out = digits.substr(0, keep == 0 ? dot : dot + 1 + keep);
  if (digits[dot + 1 + keep] >= '5') {
    for (size_t i = out.size(); i-- > 0;) {  // add one unit in the last kept place
      if (out[i] == '.') continue;
      if (out[i] != '9') {
        ++out[i];
        break;
      }
      out[i] = '0';
      if (i == 0) out.insert(out.begin(), '1');
    }
  }
  return out;
}

std::string with_sign(double value, const std::string& magnitude) {
  const bool zero = magnitude.find_first_not_of("0.") == std::string::npos;
  return (value < 0 && !zero ? "-" : "") + magnitude;  // never "-0"
}

// JavaScript's Number.prototype.toFixed: the exact binary value, rounded to nearest with an
// exact tie away from zero (std::to_chars alone breaks ties to even).
std::string js_to_fixed(double value, int decimals) {
  if (!std::isfinite(value)) return "-";
  // 60 more decimals hold the exact expansion of any tie at `decimals` (a tie is k / 2*10^d).
  return with_sign(value, round_decimal(chars_fixed(std::fabs(value), decimals + 60), decimals));
}

// Intl / toLocaleString: the shortest decimal that reads back as `value`, rounded half away
// from zero at `decimals` (so 1.005 gives 1.01, where toFixed(2) gives 1.00).
std::string js_locale_fixed(double value, int decimals) {
  if (!std::isfinite(value)) return "-";
  char buf[512];
  const auto res = std::to_chars(buf, buf + sizeof(buf), std::fabs(value), std::chars_format::fixed);
  if (res.ec != std::errc()) return "-";
  return with_sign(value, round_decimal(std::string(buf, res.ptr), decimals));
}

}  // namespace

std::vector<std::pair<std::string, std::string>> ops_tabs() {
  return {{"system", "System"}, {"usage", "Usage"}, {"tools", "Tools"},
          {"wakes", "Wakes"}, {"scorecard", "Scorecard"}, {"rp-credit", "Rogue Play credit"}};
}

// ---- System --------------------------------------------------------------------------------

bool parse_system_snapshot(const std::string& body, SystemSnapshot& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.fetched_at = int_at(root, "fetched_at");
  out.cpu_total_percent = num_at(root, "cpu_total_percent");
  for (const auto& c : array_at(root, "cpus")) {
    if (c.is_object()) out.cpus.push_back({str_at(c, "name"), num_at(c, "usage_percent"), int_at(c, "freq_mhz")});
  }
  if (const JsonValue* mem = root.find("memory"); mem && mem->is_object()) {
    out.mem_total = num_at(*mem, "total_bytes");
    out.mem_used = num_at(*mem, "used_bytes");
    out.mem_available = num_at(*mem, "available_bytes");
  }
  if (const JsonValue* swap = root.find("swap"); swap && swap->is_object()) {
    out.swap_total = num_at(*swap, "total_bytes");
    out.swap_used = num_at(*swap, "used_bytes");
  }
  for (const auto& d : array_at(root, "disks")) {
    if (!d.is_object()) continue;
    out.disks.push_back({str_at(d, "name"), str_at(d, "mount_point"), str_at(d, "file_system"),
                         num_at(d, "total_bytes"), num_at(d, "available_bytes"),
                         num_at(d, "read_bytes_total"), num_at(d, "written_bytes_total")});
  }
  if (const JsonValue* gpu = root.find("gpu"); gpu && gpu->is_object()) {
    out.gpu_available = bool_at(*gpu, "available");
    out.gpu_detail = str_at(*gpu, "detail");
    for (const auto& g : array_at(*gpu, "gpus")) {
      if (!g.is_object()) continue;
      out.gpus.push_back({int_at(g, "index"), str_at(g, "name"), num_at(g, "usage_percent"),
                          num_at(g, "mem_used_bytes"), num_at(g, "mem_total_bytes")});
    }
  }
  for (const auto& p : array_at(root, "processes")) {
    if (!p.is_object()) continue;
    out.processes.push_back({int_at(p, "pid"), str_at(p, "name"), num_at(p, "cpu_percent"),
                             num_at(p, "mem_bytes"), str_at(p, "harness"), str_at(p, "workspace")});
  }
  return true;
}

double ratio_percent(double used, double total) { return total > 0 ? used / total * 100.0 : 0.0; }

std::pair<double, double> disk_rates(const SystemSnapshot& previous, const SystemSnapshot& next,
                                     const std::string& mount_point) {
  const auto find = [&](const SystemSnapshot& snap) -> const DiskRow* {
    for (const auto& d : snap.disks) {
      if (d.mount_point == mount_point) return &d;
    }
    return nullptr;
  };
  const DiskRow* before = find(previous);
  const DiskRow* after = find(next);
  if (!before || !after) return {0.0, 0.0};
  const double dt = static_cast<double>(std::max<int64_t>(1, next.fetched_at - previous.fetched_at));
  return {std::max(0.0, (after->read_bytes_total - before->read_bytes_total) / dt),
          std::max(0.0, (after->written_bytes_total - before->written_bytes_total) / dt)};
}

Tone load_tone(double percent) {
  if (percent >= 90) return Tone::kError;
  if (percent >= 75) return Tone::kWarn;
  return Tone::kNormal;
}

// ---- Usage ---------------------------------------------------------------------------------

namespace {

QuotaRow quota_from(const JsonValue& q) {
  QuotaRow row;
  row.agent_id = str_at(q, "agent_id");
  row.provider = str_at(q, "provider");
  row.harness_title = str_at(q, "harness_title", row.agent_id);
  row.status = str_at(q, "status");
  row.detail = str_at(q, "detail");
  row.fetched_at = int_at(q, "fetched_at");
  row.balance = str_at(q, "balance");
  if (const JsonValue* info = q.find("balance_info"); info && info->is_object()) {
    row.balance_info = format_number(num_at(*info, "total"), 2) + " " + str_at(*info, "currency");
  }
  for (const auto& w : array_at(q, "windows")) {
    if (!w.is_object()) continue;
    QuotaWindow window;
    window.label = str_at(w, "label");
    window.used_percent = int_at(w, "used_percent");
    window.remaining_percent = int_at(w, "remaining_percent");
    if (const auto at = opt_num_at(w, "resets_at")) window.resets_at = static_cast<int64_t>(*at);
    row.windows.push_back(std::move(window));
  }
  return row;
}

}  // namespace

bool parse_quotas(const std::string& body, std::vector<QuotaRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& q : *rows) {
    if (q.is_object()) out.push_back(quota_from(q));
  }
  return true;
}

bool parse_quota(const std::string& body, QuotaRow& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out = quota_from(root);
  return true;
}

std::string quota_windows_text(const QuotaRow& quota) {
  std::string text;
  for (const auto& w : quota.windows) {
    if (!text.empty()) text += ", ";
    text += (w.label.empty() ? std::string("window") : w.label) + " " + std::to_string(w.used_percent) +
            "% used";
  }
  return text.empty() ? "-" : text;
}

int64_t quota_peak_used(const QuotaRow& quota) {
  int64_t peak = -1;
  for (const auto& w : quota.windows) peak = std::max(peak, w.used_percent);
  return peak;
}

Tone quota_tone(const QuotaRow& quota) {
  if (quota.status != "ok") return Tone::kMuted;
  const int64_t peak = quota_peak_used(quota);
  if (peak >= 90) return Tone::kError;
  if (peak >= 75) return Tone::kWarn;
  return Tone::kOk;
}

std::string quota_refresh_body(const std::string& agent_id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"agent_id", agent_id}}));
}

bool parse_health(const std::string& body, std::vector<HealthRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& h : *rows) {
    if (!h.is_object()) continue;
    HealthRow row;
    row.agent_id = str_at(h, "agentId");
    row.provider = str_at(h, "provider");
    row.harness_title = str_at(h, "harnessTitle", row.agent_id);
    row.installed = bool_at(h, "installed");
    row.authenticated = opt_bool_at(h, "authenticated");
    row.detail = str_at(h, "detail");
    row.checked_at = str_at(h, "checkedAt");
    row.auth_expires_at = str_at(h, "authExpiresAt");
    out.push_back(std::move(row));
  }
  return true;
}

std::string health_state(const HealthRow& row) {
  if (!row.installed) return "not installed";
  if (!row.authenticated) return "sign-in unknown";
  return *row.authenticated ? "ready" : "not signed in";
}

Tone health_tone(const HealthRow& row) {
  if (!row.installed) return Tone::kMuted;
  if (!row.authenticated) return Tone::kWarn;
  return *row.authenticated ? Tone::kOk : Tone::kError;
}

bool parse_budget(const std::string& body, BudgetRow& out, bool& has) {
  out = {};
  has = false;
  JsonValue root;
  if (!parse_json(body, root)) return false;
  if (root.is_null()) return true;
  if (!root.is_object()) return false;
  out.agent_id = str_at(root, "agent_id");
  out.limit_units = num_at(root, "limit_units");
  out.spent_units = num_at(root, "spent_units");
  out.paused = bool_at(root, "paused");
  out.updated_at = str_at(root, "updated_at");
  has = true;
  return true;
}

std::string budget_path(const std::string& agent_id) { return "/ca/budget?agent=" + query_value(agent_id); }

double budget_ratio(const BudgetRow& row) {
  return row.limit_units > 0 ? row.spent_units / row.limit_units * 100.0 : 0.0;
}

Tone budget_tone(const BudgetRow& row) {
  const double ratio = budget_ratio(row);
  if (row.paused || ratio >= 90) return Tone::kError;
  if (ratio >= 75) return Tone::kWarn;
  return Tone::kOk;
}

std::string set_budget_body(const std::string& agent, double limit) {
  return json_util::json_stringify(JsonValue(JsonObject{{"agent", agent}, {"limit", limit}}));
}

std::string record_usage_body(const std::string& agent, double amount) {
  return json_util::json_stringify(JsonValue(JsonObject{{"agent", agent}, {"amount", amount}}));
}

std::string resume_body(const std::string& agent) {
  return json_util::json_stringify(JsonValue(JsonObject{{"agent", agent}}));
}

UsageKpis usage_kpis(const std::vector<BudgetRow>& budgets, const std::vector<QuotaRow>& quotas) {
  UsageKpis k;
  k.total_budgets = static_cast<int64_t>(budgets.size());
  for (const auto& b : budgets) (b.paused ? k.paused_agents : k.active_budgets) += 1;
  k.total_quotas = static_cast<int64_t>(quotas.size());
  for (const auto& q : quotas) {
    if (q.status == "ok") ++k.live_quotas;
  }
  return k;
}

// ---- Tools ---------------------------------------------------------------------------------

std::string creative_tools_path(const std::string& workspace) {
  return with_workspace(kCreativeToolsPath, workspace);
}
std::string external_mcp_path(const std::string& workspace) {
  return with_workspace(kExternalMcpPath, workspace);
}
std::string mcp_servers_path(const std::string& workspace) {
  return with_workspace(kMcpClientServersPath, workspace);
}
std::string mcp_tools_path(const std::string& workspace, const std::string& key) {
  return with_workspace(kMcpClientToolsPath, workspace) + "&key=" + query_value(key);
}

bool mcp_call_body(const std::string& workspace, const std::string& key, const std::string& tool,
                   const std::string& arguments_json, std::string& body, std::string& error) {
  JsonValue args;
  std::string parse_error;
  const std::string text = arguments_json.find_first_not_of(" \t\r\n") == std::string::npos
                               ? std::string("{}")
                               : arguments_json;
  if (!json_util::json_parse(text, args, &parse_error)) {
    error = "arguments are not valid JSON" + (parse_error.empty() ? "" : ": " + parse_error);
    return false;
  }
  if (!args.is_object()) {
    error = "arguments must be a JSON object";
    return false;
  }
  body = json_util::json_stringify(JsonValue(JsonObject{
      {"workspace", workspace}, {"key", key}, {"tool", tool}, {"arguments", args}}));
  return true;
}

bool parse_creative_tools(const std::string& body, CreativeToolsStatus& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.workspace = str_at(root, "workspace");
  out.written_configs = strings_at(root, "writtenConfigs");
  for (const auto& t : array_at(root, "tools")) {
    if (!t.is_object()) continue;
    CreativeTool tool;
    tool.key = str_at(t, "key");
    tool.display_name = str_at(t, "displayName", tool.key);
    tool.transport = str_at(t, "transport");
    if (const auto port = opt_num_at(t, "port")) tool.port = static_cast<int64_t>(*port);
    tool.gated_flag = str_at(t, "gatedFlag");
    tool.binary_found = bool_at(t, "binaryFound");
    tool.binary_path = str_at(t, "binaryPath");
    tool.app_running = bool_at(t, "appRunning");
    tool.enabled = bool_at(t, "enabled");
    out.tools.push_back(std::move(tool));
  }
  return true;
}

bool parse_external_mcp(const std::string& body, ExternalMcpStatus& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.workspace = str_at(root, "workspace");
  out.written_configs = strings_at(root, "writtenConfigs");
  for (const auto& s : array_at(root, "servers")) {
    if (!s.is_object()) continue;
    ExternalServer server;
    server.key = str_at(s, "key");
    server.display_name = str_at(s, "displayName", server.key);
    server.docs_url = str_at(s, "docsUrl");
    if (const JsonValue* auth = s.find("auth"); auth && auth->is_object()) {
      server.auth_kind = str_at(*auth, "kind");
      server.auth_env_var = str_at(*auth, "env_var");
      server.auth_setup_cmd = str_at(*auth, "setup_cmd");
    }
    server.auth_configured = opt_bool_at(s, "authConfigured");
    server.notes = str_at(s, "notes");
    server.launcher_found = bool_at(s, "launcherFound");
    server.launcher_path = str_at(s, "launcherPath");
    server.remote_url = str_at(s, "url");
    server.enabled = bool_at(s, "enabled");
    out.servers.push_back(std::move(server));
  }
  return true;
}

bool parse_mcp_servers(const std::string& body, std::vector<McpServer>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& s : *rows) {
    if (!s.is_object()) continue;
    out.push_back({str_at(s, "key"), str_at(s, "displayName", str_at(s, "key")), str_at(s, "kind"),
                   str_at(s, "command"), strings_at(s, "args")});
  }
  return true;
}

bool parse_mcp_tools(const std::string& body, std::vector<McpTool>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& t : *rows) {
    if (!t.is_object()) continue;
    McpTool tool;
    tool.name = str_at(t, "name");
    tool.description = str_at(t, "description");
    const JsonValue* schema = t.find("inputSchema");
    tool.input_schema_json = schema && !schema->is_null() ? json_util::json_stringify(*schema) : "{}";
    out.push_back(std::move(tool));
  }
  return true;
}

bool parse_mcp_call(const std::string& body, McpCallResult& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.is_error = bool_at(root, "is_error");
  out.text = str_at(root, "text");
  return true;
}

std::string arguments_template(const std::string& input_schema_json) {
  JsonValue schema;
  JsonObject args;
  if (json_util::json_parse(input_schema_json, schema) && schema.is_object()) {
    if (const JsonValue* props = schema.find("properties"); props && props->is_object()) {
      for (const auto& [name, prop] : *props->as_object()) args[name] = empty_for(prop);
    }
  }
  return json_util::json_stringify(JsonValue(args), true);
}

std::string external_auth_text(const ExternalServer& server) {
  if (server.auth_kind.empty() || server.auth_kind == "none") return "none";
  const std::string kind = server.auth_kind == "api_key"         ? "API key"
                           : server.auth_kind == "session_login" ? "session login"
                           : server.auth_kind == "oauth"         ? "OAuth sign-in"
                                                                 : server.auth_kind;
  if (!server.auth_configured) return kind;
  return kind + (*server.auth_configured ? " (set)" : " (not found)");
}

std::string external_auth_hint(const ExternalServer& server) {
  if (server.auth_kind == "api_key" && !server.auth_env_var.empty()) {
    return "export " + server.auth_env_var + " in the shell you start the agent CLI from";
  }
  if (server.auth_kind == "session_login" && !server.auth_setup_cmd.empty()) {
    return "run " + server.auth_setup_cmd + " in a terminal";
  }
  if (server.auth_kind == "oauth" && !server.auth_setup_cmd.empty()) {
    return "sign in once per agent CLI: run " + server.auth_setup_cmd + " in a terminal (or /mcp in the CLI)";
  }
  return {};
}

// ---- Wakes ---------------------------------------------------------------------------------

bool parse_wakes(const std::string& body, std::vector<WakeRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& w : *rows) {
    if (!w.is_object()) continue;
    out.push_back({str_at(w, "id"), str_at(w, "target_agent"), str_at(w, "message_id"),
                   str_at(w, "reason"), str_at(w, "status"), bool_at(w, "requires_human_gate"),
                   str_at(w, "created_at")});
  }
  return true;
}

bool parse_wake_policy(const std::string& body, WakePolicy& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.default_requires_human_gate = bool_at(root, "default_requires_human_gate", true);
  out.allow_auto_wake = bool_at(root, "allow_auto_wake", true);
  return true;
}

Tone wake_tone(const std::string& status) {
  if (status == "pending") return Tone::kWarn;
  if (status == "delivered") return Tone::kOk;
  return Tone::kMuted;
}

std::string request_wake_body(const std::string& target, const std::string& reason) {
  // React sends `wakeReason || null`: only an empty reason becomes null.
  return json_util::json_stringify(JsonValue(JsonObject{{"target", target},
                                                        {"reason", text_or_null(reason)},
                                                        {"message_id", nullptr},
                                                        {"human_gate", true}}));
}

std::string resolve_wake_path(const std::string& wake_id) {
  return "/ca/wakes/" + path_segment(wake_id) + "/resolve";
}

std::string resolve_wake_body(const std::string& status) {
  return json_util::json_stringify(JsonValue(JsonObject{{"status", status}}));
}

std::string wake_policy_body(const WakePolicy& policy) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"policy", JsonValue(JsonObject{{"default_requires_human_gate", policy.default_requires_human_gate},
                                      {"allow_auto_wake", policy.allow_auto_wake}})}}));
}

// ---- Scorecard -----------------------------------------------------------------------------

bool parse_scorecard(const std::string& body, Scorecard& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.generated_at = str_at(root, "generated_at");
  out.aggregation_version = int_at(root, "aggregation_version");
  for (const auto& a : array_at(root, "agents")) {
    if (!a.is_object()) continue;
    ScorecardAgent agent;
    agent.agent_id = str_at(a, "agent_id");
    agent.display_name = str_at(a, "display_name", agent.agent_id);
    agent.oversight_role = str_at(a, "oversight_role");
    agent.tokens = parse_figure(a, "tokens");
    agent.cost = parse_figure(a, "cost");
    agent.task_count = parse_figure(a, "task_count");
    agent.budget_spent = opt_num_at(a, "budget_spent");
    agent.budget_limit = opt_num_at(a, "budget_limit");
    agent.budget_paused = bool_at(a, "budget_paused");
    agent.provenance = str_at(a, "provenance");
    agent.open_security_events = static_cast<int64_t>(array_at(a, "open_security_events").size());
    agent.unresolved_disagreements = int_at(a, "unresolved_disagreements");
    if (const JsonValue* pending = a.find("oldest_pending_human_decision"); pending) {
      if (pending->is_string()) {
        agent.oldest_pending_human_decision = pending->as_string();
      } else if (pending->is_object()) {
        agent.oldest_pending_human_decision =
            str_at(*pending, "created_at", str_at(*pending, "subject", "pending"));
      }
    }
    out.agents.push_back(std::move(agent));
  }
  for (const auto& p : array_at(root, "probes")) {
    if (!p.is_object()) continue;
    out.probes.push_back({str_at(p, "probe"), str_at(p, "subject"), str_at(p, "state"),
                          str_at(p, "reason"), strings_at(p, "linked_agents")});
  }
  for (const auto& h : array_at(root, "harnesses")) {
    if (!h.is_object()) continue;
    out.harnesses.push_back({str_at(h, "harness"), str_at(h, "workspace"), str_at(h, "coverage"),
                             str_at(h, "state"), str_at(h, "linked_agent_id"),
                             parse_figure(h, "session_count")});
  }
  for (const auto& p : array_at(root, "providers")) {
    if (!p.is_object()) continue;
    out.providers.push_back({str_at(p, "provider"), str_at(p, "via_gateway"), parse_figure(p, "tokens"),
                             parse_figure(p, "cost"), parse_figure(p, "request_count")});
  }
  for (const auto& r : array_at(root, "reviewers")) {
    if (!r.is_object()) continue;
    ScorecardReviewer reviewer;
    reviewer.reviewer_id = str_at(r, "reviewer_id");
    reviewer.display_name = str_at(r, "display_name", reviewer.reviewer_id);
    reviewer.findings_recorded = parse_figure(r, "findings_recorded");
    reviewer.findings_corrected_by_owner = parse_figure(r, "findings_corrected_by_owner");
    reviewer.findings_per_task = parse_figure(r, "findings_per_task");
    reviewer.owner_override_reversal_rate = parse_figure(r, "owner_override_reversal_rate");
    reviewer.zero_evidence_approvals = parse_figure(r, "zero_evidence_approvals");
    reviewer.review_dwell = parse_figure(r, "review_dwell");
    out.reviewers.push_back(std::move(reviewer));
  }
  if (const JsonValue* digest = root.find("digest"); digest && digest->is_object()) {
    out.has_digest = true;
    out.digest_window_days = int_at(*digest, "window_days");
    if (const JsonValue* summary = digest->find("summary"); summary && summary->is_object()) {
      out.digest_pending = int_at(*summary, "pending_count");
      out.digest_unresolved_findings = int_at(*summary, "unresolved_findings");
      out.digest_oldest_pending_at = str_at(*summary, "oldest_pending_at");
    }
  }
  return true;
}

std::string grouped_number(double value, int max_fraction) {
  std::string text = js_locale_fixed(value, std::max(0, max_fraction));
  if (text == "-") return text;
  if (text.find('.') != std::string::npos) {
    while (text.back() == '0') text.pop_back();
    if (text.back() == '.') text.pop_back();
  }
  if (text == "-0") text = "0";
  const size_t sign = text[0] == '-' ? 1 : 0;
  const size_t dot = std::min(text.find('.'), text.size());
  std::string out = text.substr(0, sign);
  for (size_t i = sign; i < dot; ++i) {
    if (i > sign && (dot - i) % 3 == 0) out.push_back(',');
    out.push_back(text[i]);
  }
  return out + text.substr(dot);
}

std::string figure_value_text(const Figure& figure) {
  if (!figure.value) return "unknown";
  if (figure.unit == "currency") {
    const std::string text = js_to_fixed(*figure.value, 4);
    return text == "-" ? text : "$" + text;
  }
  return grouped_number(*figure.value, 2);
}

std::string figure_text(const Figure& figure) {
  if (!figure.value) return "unknown";
  std::string text = figure_value_text(figure);
  if (!figure.unit.empty() && figure.unit != "currency") text += " " + figure.unit;
  std::string meta = figure.provenance;
  if (figure.total_requests > 0) {
    meta += (meta.empty() ? "" : ", ") + std::to_string(std::max<int64_t>(0, figure.measured_requests)) +
            "/" + std::to_string(figure.total_requests) + " requests";
  }
  if (!meta.empty()) text += " (" + meta + ")";
  return text;
}

std::string coverage_text(const Figure& figure) {
  if (figure.total_requests < 0 || figure.measured_requests < 0 ||
      figure.measured_requests >= figure.total_requests) {
    return {};
  }
  return "Partial: " + std::to_string(figure.measured_requests) + "/" + std::to_string(figure.total_requests) +
         " requests fully measured";
}

std::string provider_title(const ScorecardProvider& provider) {
  return provider.via_gateway.empty() ? provider.provider : provider.provider + " via " + provider.via_gateway;
}

std::string scorecard_budget_text(const ScorecardAgent& agent) {
  if (!agent.budget_limit && !agent.budget_spent) return "-";
  std::string text = format_number(agent.budget_spent.value_or(0), 2) + " / " +
                     (agent.budget_limit ? format_number(*agent.budget_limit, 2) : std::string("?")) +
                     " units";
  if (agent.budget_paused) text += " (paused)";
  return text;
}

Tone probe_tone(const std::string& state) {
  if (state == "disagreement") return Tone::kError;
  if (state == "ok") return Tone::kOk;
  return Tone::kMuted;
}

}  // namespace rp::dashboard::ca_overview_ops
