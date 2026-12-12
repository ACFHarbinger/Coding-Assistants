// ca-ops core: the five tabs' parsers (on golden fixtures where the Rust tests recorded
// them, else on the serde shapes of the Rust structs), tones, bodies and paths.

#include <cmath>
#include <iostream>
#include <optional>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_ops/ca_ops_core.hpp"
#include "screens/ca_overview/ca_test_support.hpp"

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

rp::dashboard::json_util::JsonValue parsed(const std::string& text) {
  rp::dashboard::json_util::JsonValue v;
  rp::dashboard::json_util::json_parse(text, v);
  return v;
}

// The shape control/src/agents/system.py system_snapshot() returns (Rust SystemSnapshot).
const char* kSnapshot = R"({"fetched_at":1000,"cpu_total_percent":37.5,
  "cpus":[{"name":"cpu0","usage_percent":50.0,"freq_mhz":3200},{"name":"cpu1","usage_percent":25.0,"freq_mhz":0}],
  "memory":{"total_bytes":17179869184,"used_bytes":8589934592,"available_bytes":8589934592},
  "swap":{"total_bytes":0,"used_bytes":0},
  "disks":[{"name":"/dev/nvme0n1p2","mount_point":"/","file_system":"ext4","total_bytes":1000,
            "available_bytes":250,"read_bytes_total":5000,"written_bytes_total":9000}],
  "gpu":{"available":false,"detail":"nvidia-smi not found","gpus":[]},
  "processes":[{"pid":42,"name":"claude","cpu_percent":12.5,"mem_bytes":1048576,"harness":"claude","workspace":"/w"},
               {"pid":7,"name":"Xorg","cpu_percent":1.0,"mem_bytes":2048,"harness":null,"workspace":null}]})";

// Every object under `v` that has all of `keys` (a ProviderQuota or a ProviderHealth inside
// a recorded parser output), in document order.
void collect(const rp::dashboard::json_util::JsonValue& v, const std::vector<std::string>& keys,
             std::vector<const rp::dashboard::json_util::JsonValue*>& out) {
  if (const auto* obj = v.as_object()) {
    bool all = true;
    for (const auto& k : keys) all = all && obj->count(k) > 0;
    if (all) out.push_back(&v);
    for (const auto& [k, child] : *obj) collect(child, keys, out);
  } else if (const auto* arr = v.as_array()) {
    for (const auto& child : *arr) collect(child, keys, out);
  }
}

}  // namespace

int main() {
  using namespace rp::dashboard::ca_overview_ops;
  using rp::dashboard::ca_overview_ops::test::golden_outputs;

  check(ops_tabs().size() == 6 && ops_tabs()[0].first == "system" && ops_tabs()[4].first == "scorecard" &&
            ops_tabs().back().first == "rp-credit",
        "Rogue Play credit follows the CA operations tabs");

  // ---- System -------------------------------------------------------------------------------
  SystemSnapshot snap;
  check(parse_system_snapshot(kSnapshot, snap), "snapshot parses");
  check(snap.cpus.size() == 2 && snap.cpus[0].freq_mhz == 3200 && snap.cpu_total_percent == 37.5, "cpus");
  check(snap.mem_total == 17179869184.0 && ratio_percent(snap.mem_used, snap.mem_total) == 50.0, "memory");
  check(snap.swap_total == 0 && ratio_percent(snap.swap_used, snap.swap_total) == 0.0, "no swap is 0%");
  check(snap.disks.size() == 1 && snap.disks[0].mount_point == "/" && snap.disks[0].file_system == "ext4", "disks");
  check(!snap.gpu_available && snap.gpu_detail == "nvidia-smi not found" && snap.gpus.empty(), "gpu down");
  check(snap.processes.size() == 2 && snap.processes[0].harness == "claude" && snap.processes[1].harness.empty(),
        "a null harness is a host process");
  SystemSnapshot later = snap;
  later.fetched_at = 1004;
  later.disks[0].read_bytes_total = 9000;
  later.disks[0].written_bytes_total = 1000;  // a counter that went down (device reset)
  const auto rates = disk_rates(snap, later, "/");
  check(rates.first == 1000.0 && rates.second == 0.0, "disk rates per second, never negative");
  later.fetched_at = 1000;
  check(disk_rates(snap, later, "/").first == 4000.0, "the time step is at least one second");
  check(disk_rates(snap, later, "/missing") == std::make_pair(0.0, 0.0), "unknown mount: no rate");
  check(!parse_system_snapshot("[]", snap), "snapshot must be an object");
  check(load_tone(95) == Tone::kError && load_tone(80) == Tone::kWarn && load_tone(10) == Tone::kNormal, "load tones");

  // ---- Usage: quotas (control/src/agents/providers/model.py, Rust ProviderQuota) -------------
  std::vector<QuotaRow> quotas;
  check(parse_quotas(R"([
      {"agent_id":"chat","provider":"openai","harness_title":"Codex","status":"ok","detail":null,
       "windows":[{"label":"5h","family":null,"used_percent":80,"remaining_percent":20,"resets_at":1765450800,"window_minutes":300},
                  {"label":"7d","family":null,"used_percent":10,"remaining_percent":90,"resets_at":null,"window_minutes":null}],
       "fetched_at":1765450000},
      {"agent_id":"deepseek","provider":"deepseek","harness_title":"DeepSeek","status":"ok","detail":null,"windows":[],
       "fetched_at":1765450000,"balance":"$4.20","balance_info":{"currency":"USD","total":4.2}},
      {"agent_id":"grok","provider":"xai","harness_title":"Grok","status":"unavailable","detail":"no key","windows":[],"fetched_at":0}])",
                     quotas),
        "quotas parse");
  check(quotas.size() == 3 && quotas[0].windows.size() == 2 && quotas[0].windows[0].resets_at &&
            !quotas[0].windows[1].resets_at,
        "quota windows and optional resets_at");
  check(quota_windows_text(quotas[0]) == "5h 80% used, 7d 10% used" && quota_windows_text(quotas[2]) == "-",
        "windows text");
  check(quota_peak_used(quotas[0]) == 80 && quota_peak_used(quotas[1]) == -1, "peak used");
  check(quota_tone(quotas[0]) == Tone::kWarn && quota_tone(quotas[1]) == Tone::kOk &&
            quota_tone(quotas[2]) == Tone::kMuted,
        "quota tones");
  check(quotas[1].balance == "$4.20" && quotas[1].balance_info == "4.2 USD", "balances");
  QuotaRow one;
  check(parse_quota(R"({"agent_id":"chat","provider":"openai","harness_title":"Codex","status":"ok","detail":null,"windows":[],"fetched_at":1})", one) &&
            one.agent_id == "chat",
        "one quota from the refresh route");
  check(parsed(quota_refresh_body("cross/claude")).find("agent_id")->as_string() == "cross/claude",
        "refresh body names agent_id");

  // ---- Usage: health (control/src/agents/providers/health.py, camelCase) --------------------
  std::vector<HealthRow> health;
  check(parse_health(R"([
      {"agentId":"claude","provider":"anthropic","harnessTitle":"Claude Code","installed":true,"authenticated":true,"detail":"ok","checkedAt":"t"},
      {"agentId":"qwen","provider":"qwen","harnessTitle":"Qwen","installed":true,"authenticated":null,"detail":"?","checkedAt":"t","authExpiresAt":"x"},
      {"agentId":"kimi","provider":"moonshot","harnessTitle":"Kimi","installed":true,"authenticated":false,"detail":"login","checkedAt":"t"},
      {"agentId":"muse","provider":"muse","harnessTitle":"Muse","installed":false,"authenticated":false,"detail":"`muse` was not found on PATH","checkedAt":"t"}])",
                     health),
        "health parses");
  check(health.size() == 4 && health[1].auth_expires_at == "x" && !health[1].authenticated, "health fields");
  check(health_state(health[0]) == "ready" && health_state(health[1]) == "sign-in unknown" &&
            health_state(health[2]) == "not signed in" && health_state(health[3]) == "not installed",
        "health states");
  check(health_tone(health[0]) == Tone::kOk && health_tone(health[2]) == Tone::kError &&
            health_tone(health[3]) == Tone::kMuted,
        "health tones");

  // ---- Usage: quotas and health on the Rust parser goldens (fixtures/golden/parsers) ----------
  {
    namespace ju = rp::dashboard::json_util;
    size_t quota_seen = 0;
    for (const char* file : {"quota_cursor.json", "quota_gemini.json", "quota_grok.json", "quota_hermes.json",
                             "quota_kimi.json", "quota_kimi_usage.json", "quota_mistral.json", "quota_muse.json",
                             "quota_opencode.json", "quota_qwen.json", "quota_vibe_usage.json"}) {
      for (const auto& output : golden_outputs(std::string("parsers/") + file)) {
        const auto root = parsed(output);
        std::vector<const ju::JsonValue*> found;
        collect(root, {"agent_id", "windows", "status"}, found);
        for (const auto* q : found) {
          ++quota_seen;
          QuotaRow row;
          const bool ok = parse_quota(ju::json_stringify(*q), row);
          const auto* windows = q->find("windows")->as_array();
          bool same = ok && row.agent_id == q->find("agent_id")->as_string() &&
                      row.status == q->find("status")->as_string() && windows &&
                      row.windows.size() == windows->size();
          for (size_t i = 0; same && i < windows->size(); ++i) {
            same = row.windows[i].label == (*windows)[i].find("label")->as_string() &&
                   row.windows[i].used_percent == (*windows)[i].find("used_percent")->as_int(-1);
          }
          check(same, std::string("golden ProviderQuota parses: ") + file + " " + row.agent_id);
        }
      }
    }
    check(quota_seen == 32, "32 ProviderQuota objects in the quota goldens, saw " + std::to_string(quota_seen));
    size_t health_seen = 0;
    for (const auto& output : golden_outputs("parsers/health.json")) {
      const auto root = parsed(output);
      std::vector<const ju::JsonValue*> found;
      collect(root, {"agentId", "harnessTitle"}, found);
      for (const auto* h : found) {
        ++health_seen;
        std::vector<HealthRow> rows;
        const bool ok = parse_health("[" + ju::json_stringify(*h) + "]", rows);
        const auto* auth = h->find("authenticated");
        check(ok && rows.size() == 1 && rows[0].agent_id == h->find("agentId")->as_string() &&
                  rows[0].harness_title == h->find("harnessTitle")->as_string() &&
                  rows[0].installed == h->find("installed")->as_bool(!rows[0].installed) &&
                  rows[0].authenticated == ((auth && auth->is_bool()) ? std::optional<bool>(auth->as_bool())
                                                                      : std::nullopt),
              "golden ProviderHealth parses: " + (rows.empty() ? std::string("?") : rows[0].agent_id));
      }
    }
    check(health_seen == 65, "65 ProviderHealth objects in health.json, saw " + std::to_string(health_seen));
  }

  // ---- Usage: budgets (golden hub_get_budget) -----------------------------------------------
  const auto budget_out = golden_outputs("store_work/hub_get_budget.json");
  check(budget_out.size() == 2, "hub_get_budget fixture: null and a budget");
  if (budget_out.size() == 2) {
    BudgetRow b;
    bool has = true;
    check(parse_budget(budget_out[0], b, has) && !has, "null: no budget");
    check(parse_budget(budget_out[1], b, has) && has && b.agent_id == "claude" && b.limit_units == 10.0 &&
              b.spent_units == 7.0 && b.paused,
          "a paused budget");
    check(budget_ratio(b) == 70.0 && budget_tone(b) == Tone::kError, "paused is an error tone");
    b.paused = false;
    check(budget_tone(b) == Tone::kOk, "70% is ok");
    b.spent_units = 8;
    check(budget_tone(b) == Tone::kWarn, "80% warns");
    b.limit_units = 0;
    // UsagePanel.tsx:134 `budget.limit_units > 0 ? spent / limit * 100 : 0`, with the tone
    // from that ratio: a zero limit with spending is 0% and ok there too. (The Math.min(100, ...)
    // form is DashboardPanel.tsx's roster bar, which this tab does not port.)
    check(budget_ratio(b) == 0.0 && b.spent_units > 0 && budget_tone(b) == Tone::kOk,
          "a zero limit is 0% and ok, as UsagePanel.tsx");
  }
  {
    BudgetRow b;
    bool has = false;
    check(!parse_budget("[1]", b, has) && !has, "a list is not a budget");
  }
  check(budget_path("cross/claude") == "/ca/budget?agent=cross%2Fclaude", "budget path");
  {
    const auto set = parsed(set_budget_body("claude", 100));
    check(set.find("agent")->as_string() == "claude" && set.find("limit")->as_double() == 100.0, "set body");
    const auto use = parsed(record_usage_body("claude", 2.5));
    check(use.find("amount")->as_double() == 2.5, "usage body");
    check(parsed(resume_body("claude")).find("agent")->as_string() == "claude", "resume body");
  }
  {
    std::vector<BudgetRow> budgets(3);
    budgets[1].paused = true;
    const auto k = usage_kpis(budgets, quotas);
    check(k.active_budgets == 2 && k.paused_agents == 1 && k.total_budgets == 3 && k.live_quotas == 2 &&
              k.total_quotas == 3,
          "usage KPIs");
  }

  // ---- Tools (Rust CreativeToolsStatus / ExternalMcpStatus / McpInvokeServer, camelCase) ----
  // Lane P10's rows (control/src/agents/routes/mcp.py ROUTES).
  check(creative_tools_path("/home/me/ws a") == "/ca/mcp/creative?workspace=%2Fhome%2Fme%2Fws%20a",
        "creative tools path");
  check(external_mcp_path("/w") == "/ca/mcp/external?workspace=%2Fw", "external path");
  check(mcp_servers_path("/w") == "/ca/mcp/client/servers?workspace=%2Fw", "servers path");
  check(mcp_tools_path("/home/me/ws a", "coding-assistants-mcp-blender") ==
            "/ca/mcp/client/tools?workspace=%2Fhome%2Fme%2Fws%20a&key=coding-assistants-mcp-blender",
        "tools/list is a GET with ?workspace=&key= (plan section 5: reads use GET)");
  check(mcp_tools_path("/w", "a&b=c") == "/ca/mcp/client/tools?workspace=%2Fw&key=a%26b%3Dc",
        "the key is query-encoded");
  CreativeToolsStatus creative;
  check(parse_creative_tools(R"({"workspace":"/w","writtenConfigs":[],"tools":[
      {"key":"blender","displayName":"Blender","transport":"stdio","port":null,"gatedFlag":"--allow-python",
       "binaryFound":true,"binaryPath":"/usr/bin/blender-mcp","appRunning":false,"enabled":true},
      {"key":"ableton","displayName":"Ableton Live","transport":"tcp","port":9877,"gatedFlag":null,
       "binaryFound":false,"binaryPath":null,"appRunning":false,"enabled":false}]})",
                             creative),
        "creative tools parse");
  check(creative.tools.size() == 2 && creative.tools[0].gated_flag == "--allow-python" && !creative.tools[0].port &&
            creative.tools[1].port == 9877 && !creative.tools[1].binary_found && creative.tools[0].enabled,
        "creative tool fields");
  ExternalMcpStatus external;
  check(parse_external_mcp(R"({"workspace":"/w","writtenConfigs":["/w/.mcp.json"],"servers":[
      {"key":"github","displayName":"GitHub","docsUrl":"https://example.invalid","auth":{"kind":"api_key","env_var":"GITHUB_TOKEN"},
       "authConfigured":false,"notes":"needs a token","launcherFound":true,"launcherPath":"/usr/bin/npx","enabled":true},
      {"key":"fetch","displayName":"Fetch","docsUrl":"","auth":{"kind":"none"},"authConfigured":null,"notes":"",
       "launcherFound":false,"launcherPath":null,"enabled":false}]})",
                           external),
        "external MCP parse");
  check(external.servers.size() == 2 && external.written_configs.size() == 1 &&
            external_auth_text(external.servers[0]) == "API key (not found)" &&
            external_auth_text(external.servers[1]) == "none",
        "external server auth text");
  // Rust AuthKind serialises env_var (api_key) and setup_cmd (session_login); P10 external.py
  // AuthKind.to_json the same. ExternalMcpTab.tsx renderAuthHint shows them.
  check(external.servers[0].auth_env_var == "GITHUB_TOKEN" &&
            external_auth_hint(external.servers[0]) == "export GITHUB_TOKEN in the shell you start the agent CLI from" &&
            external_auth_hint(external.servers[1]).empty(),
        "api_key sign-in hint names env_var");
  ExternalMcpStatus session_status;
  check(parse_external_mcp(R"({"workspace":"/w","writtenConfigs":[],"servers":[{"key":"perplexity-web",
      "displayName":"Perplexity web","auth":{"kind":"session_login","setup_cmd":"pwm login"},"authConfigured":true}]})",
                           session_status) &&
            session_status.servers.size() == 1,
        "session login parse");
  const ExternalServer& session = session_status.servers[0];
  check(external_auth_text(session) == "session login (set)", "session login");
  check(external_auth_hint(session) == "run pwm login in a terminal", "session login hint names setup_cmd");
  ExternalMcpStatus remote_status;
  check(parse_external_mcp(R"json({"workspace":"/w","writtenConfigs":[],"servers":[{"key":"tripo",
      "displayName":"Tripo Studio (hosted 3D)","auth":{"kind":"oauth","setup_cmd":"claude mcp login tripo"},
      "authConfigured":null,"launcherFound":true,"launcherPath":null,"enabled":false,
      "url":"https://msapi.tripo3d.ai/mcp"}]})json",
                           remote_status) &&
            remote_status.servers.size() == 1,
        "remote oauth server parse");
  const ExternalServer& remote = remote_status.servers[0];
  check(remote.remote_url == "https://msapi.tripo3d.ai/mcp" && external_auth_text(remote) == "OAuth sign-in" &&
            external_auth_hint(remote).find("claude mcp login tripo") != std::string::npos &&
            !remote.auth_configured.has_value() && external.servers[0].remote_url.empty(),
        "remote oauth server: url, unknown sign-in state, hint names the command; local rows have no url");
  std::vector<McpServer> servers;
  check(parse_mcp_servers(R"([{"key":"blender","displayName":"Blender","kind":"creative","command":"blender-mcp","args":["--stdio"]}])",
                          servers) &&
            servers.size() == 1 && servers[0].args.size() == 1 && servers[0].kind == "creative",
        "client servers parse");
  std::vector<McpTool> tools;
  check(parse_mcp_tools(R"([{"name":"render","description":"Render a frame","inputSchema":{"type":"object",
        "properties":{"frame":{"type":"integer"},"path":{"type":"string"},"fast":{"type":"boolean","default":true},
        "tags":{"type":"array"},"opts":{"type":["object","null"]},"any":{}}}},
        {"name":"ping","description":null,"inputSchema":null}])",
                        tools) &&
            tools.size() == 2 && tools[1].input_schema_json == "{}",
        "client tools parse");
  {
    const auto args = parsed(arguments_template(tools[0].input_schema_json));
    check(args.find("frame")->as_int(-1) == 0 && args.find("path")->as_string("x").empty() &&
              args.find("fast")->as_bool(false) && args.find("tags")->is_array() &&
              args.find("opts")->is_object() && args.find("any")->is_null(),
          "arguments template from the schema");
    check(arguments_template("{}") == "{}" || parsed(arguments_template("{}")).is_object(),
          "an empty schema gives an empty object");
  }
  {
    std::string body, error;
    check(mcp_call_body("/w", "blender", "render", R"({"frame": 3})", body, error), "call body");
    const auto b = parsed(body);
    check(b.find("workspace")->as_string() == "/w" && b.find("key")->as_string() == "blender" &&
              b.find("tool")->as_string() == "render" && b.find("arguments")->find("frame")->as_int() == 3,
          "call body fields");
    check(mcp_call_body("/w", "k", "t", "   ", body, error) && parsed(body).find("arguments")->is_object(),
          "blank arguments are {}");
    check(!mcp_call_body("/w", "k", "t", "[1]", body, error) && error == "arguments must be a JSON object",
          "arguments must be an object");
    check(!mcp_call_body("/w", "k", "t", "{oops", body, error) && error.rfind("arguments are not valid JSON", 0) == 0,
          "invalid arguments");
  }
  McpCallResult call;
  check(parse_mcp_call(R"({"is_error":true,"text":"boom"})", call) && call.is_error && call.text == "boom",
        "call result");

  // ---- Wakes (golden hub_list_wakes, hub_get_wake_policy) -----------------------------------
  const auto wakes_out = golden_outputs("store_memory/hub_list_wakes.json");
  check(wakes_out.size() >= 2, "hub_list_wakes fixture found");
  if (wakes_out.size() >= 2) {
    std::vector<WakeRow> wakes;
    check(parse_wakes(wakes_out[1], wakes) && wakes.size() == 2 && wakes[0].target_agent == "grok" &&
              wakes[0].status == "pending" && wakes[0].requires_human_gate && wakes[0].message_id.empty(),
          "wake rows");
  }
  const auto policy_out = golden_outputs("store_work/hub_get_wake_policy.json");
  check(policy_out.size() == 2, "hub_get_wake_policy fixture found");
  if (policy_out.size() == 2) {
    WakePolicy p;
    check(parse_wake_policy(policy_out[1], p) && !p.default_requires_human_gate && p.allow_auto_wake,
          "the stored policy");
  }
  check(wake_tone("pending") == Tone::kWarn && wake_tone("delivered") == Tone::kOk &&
            wake_tone("cancelled") == Tone::kMuted,
        "wake tones");
  {
    const auto req = parsed(request_wake_body("claude", ""));
    check(req.find("target")->as_string() == "claude" && req.find("reason")->is_null() &&
              req.find("message_id")->is_null() && req.find("human_gate")->as_bool(),
          "an empty reason is null; the human gate is asked for");
    // React sends `wakeReason || null`: spaces are not empty, so they go as typed.
    check(parsed(request_wake_body("claude", "  ")).find("reason")->as_string() == "  ",
          "a whitespace reason is sent as typed, as React does");
    check(parsed(request_wake_body("claude", "look")).find("reason")->as_string() == "look", "reason kept");
    check(resolve_wake_path("abc-1") == "/ca/wakes/abc-1/resolve", "resolve path");
    // Control matches the raw path against {id} = [A-Za-z0-9_][A-Za-z0-9_.:-]{0,127} and does
    // not decode it (control/src/agents/routes/__init__.py PARAMS, server/routes.py), so ':'
    // and '.' must stay as they are.
    check(resolve_wake_path("wake:1.a_b") == "/ca/wakes/wake:1.a_b/resolve", "':' and '.' stay in the wake id");
    check(resolve_wake_path("a/b c") == "/ca/wakes/a%2Fb%20c/resolve" && resolve_wake_path("..") == "/ca/wakes/%2E./resolve",
          "other characters and a leading dot are encoded");
    check(parsed(resolve_wake_body("delivered")).find("status")->as_string() == "delivered", "resolve body");
    const auto pol = parsed(wake_policy_body({false, true}));
    check(!pol.find("policy")->find("default_requires_human_gate")->as_bool(true) &&
              pol.find("policy")->find("allow_auto_wake")->as_bool(false),
          "policy body");
  }

  // ---- Scorecard (golden hub_get_scorecard) -------------------------------------------------
  const auto score_out = golden_outputs("store_work/hub_get_scorecard.json");
  check(score_out.size() == 4, "hub_get_scorecard fixture: four cases");
  if (!score_out.empty()) {
    Scorecard card;
    check(parse_scorecard(score_out[0], card), "owner scorecard parses");
    check(card.agents.size() == 15 && card.probes.size() == 4 && card.harnesses.size() == 12, "agents, probes, harnesses");
    check(card.aggregation_version == 1 && card.has_digest && card.digest_pending == 1 &&
              card.digest_unresolved_findings == 1 && card.digest_window_days == 7,
          "digest summary");
    const ScorecardAgent& grok = card.agents[0];
    check(grok.agent_id == "grok" && grok.budget_limit == 2.0 && grok.budget_spent == 1.0 &&
              grok.open_security_events == 1 && !grok.tokens.value && grok.cost.value == 1.0,
          "grok's card");
    check(figure_text(grok.cost) == "1 units (estimated)", "an estimated figure");
    check(figure_text(grok.tokens) == "unknown", "an unknown figure");
    check(scorecard_budget_text(grok) == "1 / 2 units", "budget text");
    check(scorecard_budget_text(card.agents[1]) == "-", "no budget");
    bool claimant = false;
    for (const auto& p : card.probes) claimant = claimant || (p.probe == "claimant_consistency" && !p.linked_agents.empty());
    check(claimant, "probe linked agents");
  }
  {
    Figure f;
    f.value = 1050;
    f.unit = "tokens";
    f.provenance = "measured";
    f.measured_requests = 2;
    f.total_requests = 3;
    check(figure_text(f) == "1,050 tokens (measured, 2/3 requests)", "coverage in the figure text");
    check(coverage_text(f) == "Partial: 2/3 requests fully measured", "partial coverage (renderCoverage)");
    f.measured_requests = 3;
    check(coverage_text(f).empty(), "full coverage says nothing");
    f.measured_requests = -1;
    f.total_requests = -1;
    check(coverage_text(f).empty(), "no coverage says nothing");
  }
  // toLocaleString grouping and the currency cost of ScorecardTab.tsx:231.
  check(grouped_number(1234567) == "1,234,567" && grouped_number(999) == "999" &&
            grouped_number(1000) == "1,000" && grouped_number(0) == "0",
        "thousands are grouped like toLocaleString");
  check(grouped_number(-1234.5) == "-1,234.5" && grouped_number(0.125, 2) == "0.13" &&
            grouped_number(1234567.891, 0) == "1,234,568" && grouped_number(100000.10) == "100,000.1",
        "sign, rounding and trailing zeros");
  check(grouped_number(std::nan("")) == "-", "not finite");
  check(grouped_number(2.5, 0) == "3" && grouped_number(-2.5, 0) == "-3" && grouped_number(0.5, 0) == "1" &&
            grouped_number(999.5, 0) == "1,000" && grouped_number(1.005, 2) == "1.01" && grouped_number(-0.001) == "0",
        "ties round away from zero on the shortest decimal, as toLocaleString does (never -0)");
  {
    Figure cost;
    cost.unit = "currency";
    cost.provenance = "measured";
    cost.value = 0.0034;
    check(figure_value_text(cost) == "$0.0034", "a currency cost is $ + toFixed(4)");
    check(figure_text(cost) == "$0.0034 (measured)", "no \"currency\" word in the figure text");
    cost.value = 12.5;
    check(figure_text(cost) == "$12.5000 (measured)", "toFixed(4) keeps the zeros");
    cost.value = 0;
    check(figure_value_text(cost) == "$0.0000", "a zero cost");
    // toFixed works on the exact binary value: 0.00005 is a little above the tie, 2.00045 a
    // little below it, 1.03125 is an exact tie (node: 0.0001, 2.0004, 1.0313).
    cost.value = 0.00005;
    check(figure_value_text(cost) == "$0.0001", "toFixed above a tie");
    cost.value = 2.00045;
    check(figure_value_text(cost) == "$2.0004", "toFixed below a tie");
    cost.value = 1.03125;
    check(figure_value_text(cost) == "$1.0313", "an exact tie rounds up as toFixed(4) does");
    cost.value.reset();
    check(figure_text(cost) == "unknown", "an unmeasured cost");
    Figure tokens;
    tokens.unit = "tokens";
    tokens.provenance = "measured";
    tokens.value = 1234567;
    check(figure_value_text(tokens) == "1,234,567" && figure_text(tokens) == "1,234,567 tokens (measured)",
          "token counts grouped");
  }
  // Providers and reviewers (Rust ProviderScorecardRow / ReviewerSignatureRow serde shapes; the
  // golden hub_get_scorecard cases record both as empty lists).
  {
    Scorecard card;
    check(parse_scorecard(R"({"agents":[],"harnesses":[],"probes":[],"digest":null,"aggregation_version":1,
        "generated_at":"g",
        "providers":[{"provider":"openai","via_gateway":"openrouter",
            "tokens":{"value":1234567.0,"provenance":"measured","unit":"tokens","coverage":{"measured_requests":3,"total_requests":4}},
            "cost":{"value":0.0034,"provenance":"measured","unit":"currency","coverage":{"measured_requests":3,"total_requests":4}},
            "request_count":{"value":4.0,"provenance":"measured","unit":"requests","coverage":null}},
          {"provider":"anthropic","via_gateway":null,
            "tokens":{"value":null,"provenance":"unknown","unit":"tokens","coverage":null},
            "cost":{"value":null,"provenance":"unknown","unit":"currency","coverage":null},
            "request_count":{"value":2.0,"provenance":"measured","unit":"requests","coverage":null}}],
        "reviewers":[{"reviewer_id":"gemini","display_name":"Gemini",
            "findings_recorded":{"value":3.0,"provenance":"measured","unit":"findings","coverage":null},
            "findings_corrected_by_owner":{"value":1.0,"provenance":"measured","unit":"findings","coverage":null},
            "findings_per_task":{"value":1.5,"provenance":"measured","unit":"findings/task","coverage":null},
            "owner_override_reversal_rate":{"value":0.3333333,"provenance":"measured","unit":"ratio","coverage":null},
            "zero_evidence_approvals":{"value":null,"provenance":"unknown","unit":"approvals","coverage":null},
            "review_dwell":{"value":null,"provenance":"unknown","unit":"seconds","coverage":null}}]})",
                          card),
          "providers and reviewers parse");
    check(card.providers.size() == 2 && card.reviewers.size() == 1, "two providers, one reviewer");
    if (card.providers.size() == 2 && card.reviewers.size() == 1) {
      const auto& openai = card.providers[0];
      check(openai.provider == "openai" && openai.via_gateway == "openrouter" &&
                provider_title(openai) == "openai via openrouter",
            "provider and gateway");
      check(figure_text(openai.tokens) == "1,234,567 tokens (measured, 3/4 requests)", "provider tokens");
      check(figure_text(openai.cost) == "$0.0034 (measured, 3/4 requests)", "provider cost");
      check(openai.request_count.value == 4.0 && coverage_text(openai.tokens) == "Partial: 3/4 requests fully measured",
            "provider requests and coverage");
      check(card.providers[1].via_gateway.empty() && provider_title(card.providers[1]) == "anthropic" &&
                figure_text(card.providers[1].cost) == "unknown",
            "a direct provider without measurements");
      const auto& gemini = card.reviewers[0];
      check(gemini.reviewer_id == "gemini" && gemini.display_name == "Gemini" &&
                figure_text(gemini.findings_recorded) == "3 findings (measured)" &&
                figure_text(gemini.owner_override_reversal_rate) == "0.33 ratio (measured)" &&
                figure_text(gemini.review_dwell) == "unknown",
            "reviewer signature figures");
    }
  }
  check(probe_tone("disagreement") == Tone::kError && probe_tone("ok") == Tone::kOk &&
            probe_tone("unknown") == Tone::kMuted,
        "probe tones");
  {
    Scorecard card;
    check(!parse_scorecard("null", card), "scorecard must be an object");
  }

  std::cout << "ca_ops_core_tests: " << g_checks - g_failures << "/" << g_checks << " passed\n";
  return g_failures == 0 ? 0 : 1;
}
