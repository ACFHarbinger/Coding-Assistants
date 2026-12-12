#pragma once

// Qt-free core of the "ca-ops" screen (lane S2), which replaces the React Operations view
// (OperationsPanel.tsx) and its five tabs:
//   System     GET /ca/system/snapshot (overseer)
//   Usage      GET /ca/providers/quotas (overseer), POST /ca/providers/quotas/refresh,
//              GET /ca/providers/health, GET /ca/budget?agent=, POST /ca/budget,
//              POST /ca/budget/usage, POST /ca/budget/resume
//   Tools      GET /ca/mcp/creative?workspace=, GET /ca/mcp/external?workspace=,
//              GET /ca/mcp/client/servers?workspace=, GET /ca/mcp/client/tools?workspace=&key=,
//              POST /ca/mcp/client/call (lane P10, control/src/agents/routes/mcp.py; all
//              overseer). A control without them answers 404, one without the Claude
//              Channel registry 501; both read as "not available yet".
//   Wakes      GET /ca/wakes, POST /ca/wakes, POST /ca/wakes/{id}/resolve,
//              GET and PUT /ca/wakes/policy
//   Scorecard  GET /ca/scorecard (overseer)
//   RP credit  Optional separate RP control target, using its own overseer token.
// Field names are the Rust serde names (health and the Tools shapes are camelCase there).

#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_overview_ops {

inline constexpr const char* kOpsScreenId = "ca-ops";

// The tab ids, in order.
std::vector<std::pair<std::string, std::string>> ops_tabs();  // id, label

// ---- System (SystemTab.tsx) ---------------------------------------------------------------

struct CpuCore {
  std::string name;
  double usage_percent = 0;
  int64_t freq_mhz = 0;
};

struct DiskRow {
  std::string name;
  std::string mount_point;
  std::string file_system;
  double total_bytes = 0;
  double available_bytes = 0;
  double read_bytes_total = 0;
  double written_bytes_total = 0;
};

struct GpuRow {
  int64_t index = 0;
  std::string name;
  double usage_percent = 0;
  double mem_used_bytes = 0;
  double mem_total_bytes = 0;
};

struct ProcessRow {
  int64_t pid = 0;
  std::string name;
  double cpu_percent = 0;
  double mem_bytes = 0;
  std::string harness;    // "" for a host process
  std::string workspace;
};

struct SystemSnapshot {
  int64_t fetched_at = 0;
  double cpu_total_percent = 0;
  std::vector<CpuCore> cpus;
  double mem_total = 0, mem_used = 0, mem_available = 0;
  double swap_total = 0, swap_used = 0;
  std::vector<DiskRow> disks;
  bool gpu_available = false;
  std::string gpu_detail;
  std::vector<GpuRow> gpus;
  std::vector<ProcessRow> processes;
};

bool parse_system_snapshot(const std::string& body, SystemSnapshot& out);
// used / total as a percent, 0 when total is 0.
double ratio_percent(double used, double total);
// Disk read and write rates in bytes per second between two snapshots of the same mount,
// as SystemTab.tsx: the time step is at least one second, and a counter that went down
// gives 0.
std::pair<double, double> disk_rates(const SystemSnapshot& previous, const SystemSnapshot& next,
                                     const std::string& mount_point);
// Load colour: >= 90 error, >= 75 warn, else normal.
Tone load_tone(double percent);

// ---- Usage (UsagePanel.tsx) ----------------------------------------------------------------

struct QuotaWindow {
  std::string label;
  int64_t used_percent = 0;
  int64_t remaining_percent = 0;
  std::optional<int64_t> resets_at;
};

struct QuotaRow {  // ProviderQuota
  std::string agent_id;
  std::string provider;
  std::string harness_title;
  std::string status;  // ok, unavailable, ...
  std::string detail;
  std::vector<QuotaWindow> windows;
  std::string balance;       // the display string, when the provider has one
  std::string balance_info;  // "<total> <currency>" from balance_info
  int64_t fetched_at = 0;
};

bool parse_quotas(const std::string& body, std::vector<QuotaRow>& out);
bool parse_quota(const std::string& body, QuotaRow& out);  // one, from the refresh route
// "5h 42% used, 7d 10% used" (the highest-used window first is not reordered).
std::string quota_windows_text(const QuotaRow& quota);
// The highest used percent of a quota's windows; -1 without windows.
int64_t quota_peak_used(const QuotaRow& quota);
Tone quota_tone(const QuotaRow& quota);
std::string quota_refresh_body(const std::string& agent_id);  // {"agent_id": ...}

struct HealthRow {  // ProviderHealth (camelCase)
  std::string agent_id;
  std::string provider;
  std::string harness_title;
  bool installed = false;
  std::optional<bool> authenticated;
  std::string detail;
  std::string checked_at;
  std::string auth_expires_at;
};

bool parse_health(const std::string& body, std::vector<HealthRow>& out);
// "ready", "not signed in", "sign-in unknown", "not installed".
std::string health_state(const HealthRow& row);
Tone health_tone(const HealthRow& row);

struct BudgetRow {  // BudgetStatus
  std::string agent_id;
  double limit_units = 0;
  double spent_units = 0;
  bool paused = false;
  std::string updated_at;
};

// GET /ca/budget?agent= answers null for an agent without a budget: `has` is then false.
bool parse_budget(const std::string& body, BudgetRow& out, bool& has);
std::string budget_path(const std::string& agent_id);
double budget_ratio(const BudgetRow& row);  // percent; 0 when the limit is 0
// Paused or >= 90% error, >= 75% warn, else ok (UsagePanel.tsx).
Tone budget_tone(const BudgetRow& row);
std::string set_budget_body(const std::string& agent, double limit);      // {"agent","limit"}
std::string record_usage_body(const std::string& agent, double amount);   // {"agent","amount"}
std::string resume_body(const std::string& agent);                        // {"agent"}

struct UsageKpis {
  int64_t active_budgets = 0;
  int64_t paused_agents = 0;
  int64_t total_budgets = 0;
  int64_t live_quotas = 0;  // status "ok"
  int64_t total_quotas = 0;
};
UsageKpis usage_kpis(const std::vector<BudgetRow>& budgets, const std::vector<QuotaRow>& quotas);

// ---- Tools (McpToolsPanel.tsx; settings creative_tools.rs, external_mcp.rs; mcp_invoke.rs) --

// Lane P10's routes (control/src/agents/routes/mcp.py ROUTES).
inline constexpr const char* kCreativeToolsPath = "/ca/mcp/creative";
inline constexpr const char* kExternalMcpPath = "/ca/mcp/external";
inline constexpr const char* kMcpClientServersPath = "/ca/mcp/client/servers";
inline constexpr const char* kMcpClientToolsPath = "/ca/mcp/client/tools";
inline constexpr const char* kMcpClientCallPath = "/ca/mcp/client/call";

std::string creative_tools_path(const std::string& workspace);   // ?workspace=
std::string external_mcp_path(const std::string& workspace);     // ?workspace=
std::string mcp_servers_path(const std::string& workspace);      // ?workspace=
// tools/list is a read, so a GET (plan section 5): ?workspace=&key=. It starts the server,
// so it is overseer.
std::string mcp_tools_path(const std::string& workspace, const std::string& key);
// {"workspace","key","tool","arguments"}; false (and `error`) when `arguments_json` is not
// a JSON object.
bool mcp_call_body(const std::string& workspace, const std::string& key, const std::string& tool,
                   const std::string& arguments_json, std::string& body, std::string& error);

struct CreativeTool {  // CreativeToolStatus
  std::string key;
  std::string display_name;
  std::string transport;
  std::optional<int64_t> port;
  std::string gated_flag;
  bool binary_found = false;
  std::string binary_path;
  bool app_running = false;
  bool enabled = false;
};

struct CreativeToolsStatus {
  std::string workspace;
  std::vector<CreativeTool> tools;
  std::vector<std::string> written_configs;
};

struct ExternalServer {  // ExternalServerStatus
  std::string key;
  std::string display_name;
  std::string docs_url;
  std::string auth_kind;  // none, api_key, session_login, oauth (a remote server the agent CLI signs in to)
  std::string auth_env_var;    // auth.env_var of api_key
  std::string auth_setup_cmd;  // auth.setup_cmd of session_login and oauth
  std::optional<bool> auth_configured;
  std::string notes;
  bool launcher_found = false;
  std::string launcher_path;
  std::string remote_url;  // set for a remote (hosted) server: nothing is launched, the agent CLI connects
  bool enabled = false;
};

struct ExternalMcpStatus {
  std::string workspace;
  std::vector<ExternalServer> servers;
  std::vector<std::string> written_configs;
};

struct McpServer {  // McpInvokeServer
  std::string key;
  std::string display_name;
  std::string kind;
  std::string command;
  std::vector<std::string> args;
};

struct McpTool {  // hub::mcp::client::McpTool
  std::string name;
  std::string description;
  std::string input_schema_json;  // compact JSON, "{}" when absent
};

struct McpCallResult {
  bool is_error = false;
  std::string text;
};

bool parse_creative_tools(const std::string& body, CreativeToolsStatus& out);
bool parse_external_mcp(const std::string& body, ExternalMcpStatus& out);
bool parse_mcp_servers(const std::string& body, std::vector<McpServer>& out);
bool parse_mcp_tools(const std::string& body, std::vector<McpTool>& out);
bool parse_mcp_call(const std::string& body, McpCallResult& out);
// A starting arguments object from a tool's input schema: every property, with its default
// when it has one, else an empty value of its type ("", 0, false, [], {}, null). Pretty JSON.
std::string arguments_template(const std::string& input_schema_json);
// "none", "API key (set)", "session login (not found)", ...
std::string external_auth_text(const ExternalServer& server);
// How to sign in, from auth.env_var / auth.setup_cmd (ExternalMcpTab.tsx renderAuthHint);
// "" for none or when the field is missing.
std::string external_auth_hint(const ExternalServer& server);

// ---- Wakes (WakesPanel.tsx) ----------------------------------------------------------------

struct WakeRow {  // WakeRecord
  std::string id;
  std::string target_agent;
  std::string message_id;
  std::string reason;
  std::string status;  // pending, delivered, cancelled
  bool requires_human_gate = false;
  std::string created_at;
};

struct WakePolicy {
  bool default_requires_human_gate = true;
  bool allow_auto_wake = true;
};

bool parse_wakes(const std::string& body, std::vector<WakeRow>& out);
bool parse_wake_policy(const std::string& body, WakePolicy& out);
Tone wake_tone(const std::string& status);
// {"target","reason"(null when empty, else as typed),"message_id":null,"human_gate":true},
// as the React form sends (OperationsPanel.tsx requestWake).
std::string request_wake_body(const std::string& target, const std::string& reason);
std::string resolve_wake_path(const std::string& wake_id);
std::string resolve_wake_body(const std::string& status);  // delivered or cancelled
std::string wake_policy_body(const WakePolicy& policy);     // {"policy": {...}}

// ---- Scorecard (ScorecardTab.tsx) -----------------------------------------------------------

// A measured/estimated/unknown figure: {value, provenance, unit, coverage}.
struct Figure {
  std::optional<double> value;
  std::string provenance;
  std::string unit;
  int64_t measured_requests = -1;  // coverage, when present
  int64_t total_requests = -1;
};

struct ScorecardAgent {
  std::string agent_id;
  std::string display_name;
  std::string oversight_role;
  Figure tokens;
  Figure cost;
  Figure task_count;
  std::optional<double> budget_spent;
  std::optional<double> budget_limit;
  bool budget_paused = false;
  std::string provenance;
  int64_t open_security_events = 0;
  int64_t unresolved_disagreements = 0;
  std::string oldest_pending_human_decision;
};

struct ScorecardProbe {
  std::string probe;
  std::string subject;
  std::string state;  // ok, unknown, disagreement
  std::string reason;
  std::vector<std::string> linked_agents;
};

struct ScorecardProvider {  // ProviderScorecardRow
  std::string provider;
  std::string via_gateway;  // "" when direct
  Figure tokens;
  Figure cost;
  Figure request_count;
};

struct ScorecardReviewer {  // ReviewerSignatureRow
  std::string reviewer_id;
  std::string display_name;
  Figure findings_recorded;
  Figure findings_corrected_by_owner;
  Figure findings_per_task;
  Figure owner_override_reversal_rate;
  Figure zero_evidence_approvals;
  Figure review_dwell;
};

struct ScorecardHarness {
  std::string harness;
  std::string workspace;
  std::string coverage;
  std::string state;
  std::string linked_agent_id;
  Figure session_count;
};

struct Scorecard {
  std::string generated_at;
  int64_t aggregation_version = 0;
  std::vector<ScorecardAgent> agents;
  std::vector<ScorecardProbe> probes;
  std::vector<ScorecardHarness> harnesses;
  std::vector<ScorecardProvider> providers;
  std::vector<ScorecardReviewer> reviewers;
  bool has_digest = false;
  int64_t digest_pending = 0;
  int64_t digest_unresolved_findings = 0;
  int64_t digest_window_days = 0;
  std::string digest_oldest_pending_at;
};

bool parse_scorecard(const std::string& body, Scorecard& out);
// A number as toLocaleString("en-US", {maximumFractionDigits}) writes it: thousands
// grouped with commas, at most `max_fraction` decimals, trailing zeros dropped
// ("1,234,567", "0.5", "-1,000.25"); "-" when not finite.
std::string grouped_number(double value, int max_fraction = 2);
// A figure's value as ScorecardTab.tsx shows it: unit "currency" as "$" + toFixed(4)
// ("$0.0034"), any other unit grouped ("1,234,567"); "unknown" without a value.
std::string figure_value_text(const Figure& figure);
// "1,050 tokens (measured, 2/3 requests)", "$0.0034 (measured)", "unknown",
// "1 units (estimated)": the value, the unit unless it is currency, then the provenance
// and the coverage when the figure has one.
std::string figure_text(const Figure& figure);
// "Partial: 2/3 requests fully measured" when fewer requests were measured than made
// (ScorecardTab.tsx renderCoverage), else "".
std::string coverage_text(const Figure& figure);
// "openai" or "openai via openrouter".
std::string provider_title(const ScorecardProvider& provider);
// "7 / 10 units (paused)", "-" without a budget.
std::string scorecard_budget_text(const ScorecardAgent& agent);
Tone probe_tone(const std::string& state);  // disagreement error, unknown muted, ok ok

}  // namespace rp::dashboard::ca_overview_ops
