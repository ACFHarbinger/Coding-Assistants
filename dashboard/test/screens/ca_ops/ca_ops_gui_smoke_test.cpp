// Offscreen smoke test for the ca-ops screen, against a scripted CaTransport: every tab
// fills from its routes, the Tools tab says "not available from control yet" while control
// has no /ca/mcp routes (404), "not ready in control yet" while lane P10's rows answer 501,
// and works against P10's route table (verb and path), overseer refusals show in place, and
// actions send the Rust parameter names.

#include <QApplication>

#include <iostream>
#include <string>

#include "core/json/json_util.hpp"
#include "screens/ca_ops/ca_ops_screen.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string field(const std::string& body, const std::string& key) {
  rp::dashboard::json_util::JsonValue v;
  if (!rp::dashboard::json_util::json_parse(body, v)) return "<bad json>";
  const auto* f = v.find(key);
  if (!f) return "<missing>";
  return f->is_string() ? f->as_string() : rp::dashboard::json_util::json_stringify(*f);
}

const char* kSnapshot = R"({"fetched_at":1000,"cpu_total_percent":92.0,
  "cpus":[{"name":"cpu0","usage_percent":95.0,"freq_mhz":3200}],
  "memory":{"total_bytes":1000,"used_bytes":500,"available_bytes":500},"swap":{"total_bytes":0,"used_bytes":0},
  "disks":[{"name":"/dev/sda1","mount_point":"/","file_system":"ext4","total_bytes":1000,"available_bytes":400,
            "read_bytes_total":0,"written_bytes_total":0}],
  "gpu":{"available":false,"detail":"nvidia-smi not found","gpus":[]},
  "processes":[{"pid":42,"name":"claude","cpu_percent":3.0,"mem_bytes":2048,"harness":"claude","workspace":"/w"}]})";
const char* kAgents = R"([{"id":"claude","display_name":"Claude"},{"id":"grok","display_name":"Grok"},{"id":"human","display_name":"Human"}])";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_overview_ops;
  using rp::dashboard::ca_overview_ops::test::FakeTransport;

  FakeTransport fake;
  fake.reply("GET", "/ca/system/snapshot", 200, kSnapshot);
  fake.reply("GET", "/ca/agents", 200, kAgents);
  fake.reply("GET", "/ca/budget?agent=claude", 200,
             R"({"agent_id":"claude","limit_units":10.0,"spent_units":7.0,"paused":true,"updated_at":"t"})");
  fake.reply("GET", "/ca/budget?agent=grok", 200, "null");
  fake.reply("GET", "/ca/providers/quotas", 403, R"({"error": "overseer role required"})");
  fake.reply("GET", "/ca/providers/health", 200,
             R"([{"agentId":"claude","provider":"anthropic","harnessTitle":"Claude Code","installed":true,
                 "authenticated":true,"detail":"ok","checkedAt":"t"}])");
  fake.reply("GET", "/ca/workspaces", 200, R"([{"id":"w1","name":"Main","path":"/home/me/ws"}])");
  fake.reply("GET", "/ca/wakes", 200,
             R"([{"id":"w1","target_agent":"grok","message_id":null,"reason":"two","status":"pending",
                  "requires_human_gate":true,"created_at":"t2"},
                 {"id":"w0","target_agent":"claude","message_id":null,"reason":"one","status":"delivered",
                  "requires_human_gate":true,"created_at":"t1"}])");
  fake.reply("GET", "/ca/wakes/policy", 200, R"({"default_requires_human_gate":false,"allow_auto_wake":true})");
  fake.reply("POST", "/ca/wakes", 200, R"({"id":"w2"})");
  fake.reply("POST", "/ca/wakes/w1/resolve", 200, "null");
  fake.reply("PUT", "/ca/wakes/policy", 200, R"({"default_requires_human_gate":true,"allow_auto_wake":true})");
  fake.reply("POST", "/ca/budget", 200, "{}");
  fake.reply("POST", "/ca/budget/resume", 403, R"({"error": "overseer role required"})");
  fake.reply("GET", "/ca/scorecard", 200, R"({"agents":[{"agent_id":"grok","display_name":"Grok","oversight_role":null,
      "tokens":{"value":null,"provenance":"unknown","unit":"tokens","coverage":null},
      "cost":{"value":1.0,"provenance":"estimated","unit":"units","coverage":null},
      "budget_spent":1.0,"budget_limit":2.0,"budget_paused":false,"open_security_events":[{"id":"e"}],
      "unresolved_disagreements":1,"oldest_pending_human_decision":null,"provenance":"estimated"}],
      "probes":[{"probe":"claimant_consistency","subject":"global","state":"disagreement","reason":"r","linked_agents":["grok"],"source_event_ids":[]}],
      "harnesses":[],"providers":[],"reviewers":[],"aggregation_version":1,"generated_at":"g",
      "digest":{"groups":[],"summary":{"pending_count":2,"oldest_pending_at":"o","unresolved_findings":0},"window_days":7}})");

  CaOpsScreen screen(nullptr, &fake);
  check(screen.descriptor().id == "ca-ops" && screen.descriptor().group == "Agents", "ca-ops in the Agents group");
  CaOpsWidget* w = screen.ops_widget();
  w->resize(1280, 900);
  w->show();
  check(w->tabs()->count() == 5 && w->tabs()->tabText(2) == "Tools", "five tabs");
  check(fake.sent.empty(), "nothing is sent before activation");

  // System: loads on activation and polls only while active on that tab.
  screen.on_activated({"ca-ops", {}});
  app.processEvents();
  check(fake.count("GET", "/ca/system/snapshot") == 1, "system snapshot on activation");
  check(w->system_tab()->cpu_value()->text() == "92%", "CPU total");
  check(w->system_tab()->memory_bar()->value() == 50, "memory bar");
  check(w->system_tab()->cores_table()->rowCount() == 1 && w->system_tab()->disks_table()->rowCount() == 1,
        "cores and disks");
  check(w->system_tab()->disks_table()->item(0, 5)->text() == "60%", "disk use");
  check(w->system_tab()->gpu_label()->text().contains("nvidia-smi"), "GPU detail when down");
  check(w->system_tab()->gpus_card()->isHidden(), "no empty GPUs card without GPUs");
  check(w->system_tab()->processes_table()->item(0, 4)->text() == "claude", "harness process");
  check(w->system_tab()->poll_timer()->isActive(), "System polls while shown");
  w->system_tab()->refresh();
  app.processEvents();
  check(w->system_tab()->disks_table()->item(0, 6)->text() == "0 B", "second snapshot gives disk rates");
  screen.on_deactivated();
  check(!w->system_tab()->poll_timer()->isActive(), "polling stops when the screen is left");
  screen.on_activated({"ca-ops", {}});
  fake.reply("GET", "/ca/system/snapshot", 403, R"({"error": "overseer role required"})");
  w->system_tab()->refresh();
  app.processEvents();
  check(w->system_tab()->notice()->text().contains("needs the overseer role"), "System refusal shown");

  // Usage.
  w->select_tab("usage");
  app.processEvents();
  check(!w->system_tab()->poll_timer()->isActive(), "polling stops on another tab");
  check(fake.count("GET", "/ca/budget?agent=") == 2, "one budget GET per agent, human left out");
  check(w->usage_tab()->budgets_table()->rowCount() == 1, "the null budget is not listed");
  check(w->usage_tab()->budgets_table()->item(0, 3)->text() == "paused", "paused budget");
  check(w->usage_tab()->kpi_values()[1]->text() == "1", "one paused agent");
  check(w->usage_tab()->health_table()->rowCount() == 1 &&
            w->usage_tab()->health_table()->item(0, 2)->text() == "ready",
        "health row");
  check(w->usage_tab()->quota_notice()->text().contains("needs the overseer role"), "quota refusal shown");
  check(w->usage_tab()->agent_box()->count() == 2, "budget agent picker");
  w->usage_tab()->limit_spin()->setValue(50);
  w->usage_tab()->agent_box()->setCurrentIndex(1);
  w->usage_tab()->set_budget();
  app.processEvents();
  const auto* set = fake.last("POST", "/ca/budget");
  check(set && set->path == "/ca/budget" && field(set->body, "agent") == "grok" && field(set->body, "limit") == "50",
        "set budget sends agent and limit");
  check(w->usage_tab()->notice()->text().contains("Budget saved"), "set budget confirmed");
  w->usage_tab()->resume_selected();
  app.processEvents();
  check(w->usage_tab()->notice()->text().contains("needs the overseer role"), "resume refusal shown");
  // Domain 404s (control/src/agents/store/budgets.py): the server's text, not "not available".
  fake.reply("POST", "/ca/budget/usage", 404, R"({"error": "not found: no budget set for grok"})");
  w->usage_tab()->record_usage();
  app.processEvents();
  check(w->usage_tab()->notice()->text() ==
            "The budget change failed: HTTP 404: not found: no budget set for grok",
        "record usage without a budget: " + w->usage_tab()->notice()->text().toStdString());
  fake.reply("POST", "/ca/budget/resume", 404, R"({"error": "not found: grok"})");
  w->usage_tab()->resume_selected();
  app.processEvents();
  check(w->usage_tab()->notice()->text() == "The budget change failed: HTTP 404: not found: grok",
        "resume without a budget: " + w->usage_tab()->notice()->text().toStdString());
  fake.reply("GET", "/ca/providers/quotas", 200,
             R"([{"agent_id":"chat","provider":"openai","harness_title":"Codex","status":"ok","detail":null,
                  "windows":[{"label":"5h","used_percent":95,"remaining_percent":5}],"fetched_at":0}])");
  w->usage_tab()->refresh_quotas();
  app.processEvents();
  check(w->usage_tab()->quotas_table()->rowCount() == 1 &&
            w->usage_tab()->quotas_table()->item(0, 3)->text() == "5h 95% used",
        "quota windows");
  fake.reply("POST", "/ca/providers/quotas/refresh", 200,
             R"({"agent_id":"chat","provider":"openai","harness_title":"Codex","status":"ok","detail":null,
                 "windows":[{"label":"5h","used_percent":10,"remaining_percent":90}],"fetched_at":0})");
  w->usage_tab()->quotas_table()->selectRow(0);
  w->usage_tab()->refresh_selected_quota();
  app.processEvents();
  check(field(fake.last("POST", "/ca/providers/quotas/refresh")->body, "agent_id") == "chat",
        "per-quota refresh names agent_id");
  check(w->usage_tab()->quotas_table()->item(0, 3)->text() == "5h 10% used", "the refreshed row replaces the old");

  // Tools before lane P10 part 2 merges: control has no /ca/mcp routes (404).
  w->select_tab("tools");
  app.processEvents();
  check(w->tools_tab()->workspace_edit()->text() == "/home/me/ws", "workspace from /ca/workspaces");
  check(w->tools_tab()->creative_notice()->text().contains("not available from control yet"),
        "creative tools: not available yet");
  check(w->tools_tab()->external_notice()->text().contains("not available from control yet"),
        "external MCP: not available yet");
  check(w->tools_tab()->client_notice()->text().contains("not available from control yet"),
        "MCP client: not available yet");
  check(!w->tools_tab()->run_button()->isEnabled(), "nothing to run");

  // Tools once lane P10 part 2 merges: its route table (control/src/agents/routes/mcp.py
  // ROUTES on agent/claude-ca-p10-secrets, commit eb87c46b). Until its Claude Channel seams
  // are installed every row answers 501 "not ported yet: servers_dir".
  const std::pair<const char*, const char*> p10_routes[] = {
      {"GET", "/ca/mcp/creative"},           {"POST", "/ca/mcp/creative/set-enabled"},
      {"POST", "/ca/mcp/creative/reapply"},  {"GET", "/ca/mcp/creative/codex-snippet"},
      {"GET", "/ca/mcp/external"},           {"POST", "/ca/mcp/external/set-enabled"},
      {"POST", "/ca/mcp/external/reapply"},  {"GET", "/ca/mcp/client/servers"},
      {"POST", "/ca/mcp/client/tools"},      {"POST", "/ca/mcp/client/call"},
  };
  for (const auto& [verb, path] : p10_routes) fake.route(verb, path);
  w->tools_tab()->load();
  app.processEvents();
  for (QLabel* notice : {w->tools_tab()->creative_notice(), w->tools_tab()->external_notice(),
                         w->tools_tab()->client_notice()}) {
    check(notice->text().contains("is not ready in control yet (not ported yet: servers_dir)"),
          "501 reads as not ready yet: " + notice->text().toStdString());
    check(notice->styleSheet().contains(tone_color(notice, Tone::kMuted).name()) &&
              !notice->styleSheet().contains(tone_color(notice, Tone::kError).name()),
          "a 501 is muted, not an error");
  }
  check(w->tools_tab()->creative_table()->rowCount() == 0 && w->tools_tab()->external_table()->rowCount() == 0 &&
            !w->tools_tab()->run_button()->isEnabled(),
        "501: empty tables, nothing to run");

  // The P10 shapes, each on P10's verb and path: a wrong path is a 404 and a wrong verb a 405,
  // so a section that asks the wrong row stays empty.
  fake.reply("GET", "/ca/mcp/creative", 200, R"({"workspace":"/home/me/ws","writtenConfigs":[],"tools":[
      {"key":"blender","displayName":"Blender","transport":"stdio","port":null,"gatedFlag":"--allow-python",
       "binaryFound":true,"binaryPath":"/usr/bin/blender-mcp","appRunning":false,"enabled":true}]})");
  fake.reply("GET", "/ca/mcp/external", 200, R"({"workspace":"/home/me/ws","writtenConfigs":[],"servers":[
      {"key":"perplexity","displayName":"Perplexity","docsUrl":"","auth":{"kind":"api_key","env_var":"PERPLEXITY_API_KEY"},
       "authConfigured":true,"notes":"","launcherFound":true,"launcherPath":"/usr/bin/npx","enabled":true}]})");
  fake.reply("GET", "/ca/mcp/client/servers", 200,
             R"([{"key":"blender","displayName":"Blender","kind":"creative","command":"blender-mcp","args":[]}])");
  fake.reply("POST", "/ca/mcp/client/tools", 200,
             R"([{"name":"render","description":"Render a frame","inputSchema":{"type":"object","properties":{"frame":{"type":"integer"}}}}])");
  fake.reply("POST", "/ca/mcp/client/call", 200, R"({"is_error":false,"text":"rendered frame 3"})");
  w->tools_tab()->load();
  app.processEvents();
  check(w->tools_tab()->creative_table()->rowCount() == 1 && w->tools_tab()->external_table()->rowCount() == 1,
        "creative and external tables from P10's rows: " + w->tools_tab()->creative_notice()->text().toStdString() +
            " / " + w->tools_tab()->external_notice()->text().toStdString());
  check(w->tools_tab()->external_table()->item(0, 1)->text() == "API key (set)", "auth state");
  check(w->tools_tab()->external_table()->item(0, 2)->text().contains("PERPLEXITY_API_KEY"),
        "the sign-in hint names auth.env_var");
  const auto* list = fake.last("POST", "/ca/mcp/client/tools");
  check(list && list->path == "/ca/mcp/client/tools" && field(list->body, "workspace") == "/home/me/ws" &&
            field(list->body, "key") == "blender",
        "tools/list is a POST with {workspace, key}");
  check(fake.count("GET", "/ca/mcp/client/tools") == 0, "tools/list is never a GET");
  check(w->tools_tab()->tool_box()->count() == 1 && w->tools_tab()->run_button()->isEnabled(),
        "a tool to run: " + w->tools_tab()->client_notice()->text().toStdString());
  check(w->tools_tab()->arguments_edit()->toPlainText().contains("\"frame\""), "arguments template");
  w->tools_tab()->arguments_edit()->setPlainText(QStringLiteral("[1]"));
  w->tools_tab()->run_tool();
  check(w->tools_tab()->client_notice()->text() == "arguments must be a JSON object", "bad arguments refused");
  w->tools_tab()->arguments_edit()->setPlainText(QStringLiteral(R"({"frame": 3})"));
  w->tools_tab()->run_tool();
  app.processEvents();
  const auto* call = fake.last("POST", "/ca/mcp/client/call");
  check(call && field(call->body, "tool") == "render" && field(call->body, "key") == "blender" &&
            field(call->body, "workspace") == "/home/me/ws" && field(call->body, "arguments") == R"({"frame":3})",
        "tools/call body");
  check(w->tools_tab()->result_view()->toPlainText() == "rendered frame 3", "call result shown");
  // A domain 404 from a /ca/mcp route that exists (P10 invoke.py NOT_ENABLED): the server's
  // text, in the error tone.
  fake.reply("POST", "/ca/mcp/client/tools", 404,
             R"json({"error": "MCP server `blender` is not enabled for this workspace (Settings → External MCP / Creative Tools)"})json");
  w->tools_tab()->load();
  app.processEvents();
  check(w->tools_tab()->client_notice()->text().contains("HTTP 404: MCP server `blender` is not enabled") &&
            !w->tools_tab()->client_notice()->text().contains("not available"),
        "an MCP domain 404 shows the server text: " + w->tools_tab()->client_notice()->text().toStdString());
  check(w->tools_tab()->client_notice()->styleSheet().contains(
            tone_color(w->tools_tab()->client_notice(), Tone::kError).name()),
        "an MCP domain 404 is in the error tone, not muted");

  // A slow reply for an older workspace never overwrites the newer one.
  fake.reply("GET", "/ca/mcp/creative?workspace=%2Fold", 200, R"({"workspace":"/old","writtenConfigs":[],"tools":[
      {"key":"a","displayName":"Old A","transport":"stdio","enabled":false},
      {"key":"b","displayName":"Old B","transport":"stdio","enabled":false}]})");
  fake.reply("GET", "/ca/mcp/external?workspace=%2Fold", 200,
             R"({"workspace":"/old","writtenConfigs":[],"servers":[{"key":"x","displayName":"Old X","auth":{"kind":"none"}},
                 {"key":"y","displayName":"Old Y","auth":{"kind":"none"}}]})");
  fake.reply("GET", "/ca/mcp/client/servers?workspace=%2Fold", 200,
             R"([{"key":"old","displayName":"Old","kind":"external","command":"x","args":[]},
                 {"key":"old2","displayName":"Old 2","kind":"external","command":"y","args":[]}])");
  fake.deferred = true;
  w->tools_tab()->workspace_edit()->setText(QStringLiteral("/old"));
  w->tools_tab()->load();
  w->tools_tab()->workspace_edit()->setText(QStringLiteral("/home/me/ws"));
  w->tools_tab()->load();
  fake.flush_newest_first();
  fake.deferred = false;
  app.processEvents();
  check(w->tools_tab()->creative_table()->rowCount() == 1 &&
            w->tools_tab()->creative_table()->item(0, 0)->text() == "Blender" &&
            w->tools_tab()->creative_notice()->text().contains("/home/me/ws"),
        "creative tools keep the newer workspace: " + w->tools_tab()->creative_notice()->text().toStdString());
  check(w->tools_tab()->external_table()->rowCount() == 1 &&
            w->tools_tab()->external_table()->item(0, 0)->text() == "Perplexity",
        "external MCP keeps the newer workspace");
  check(w->tools_tab()->server_box()->count() == 1 && w->tools_tab()->server_box()->itemData(0).toString() == "blender",
        "client servers keep the newer workspace");

  // A tools/list in flight when load() starts again is dropped, even when the new workspace
  // has no server (so no newer tools/list follows it).
  fake.reply("POST", "/ca/mcp/client/tools", 200, R"([{"name":"stale","description":"old","inputSchema":{}}])");
  fake.reply("GET", "/ca/mcp/client/servers?workspace=%2Fempty", 200, "[]");
  fake.deferred = true;
  w->tools_tab()->load_tools();
  w->tools_tab()->workspace_edit()->setText(QStringLiteral("/empty"));
  w->tools_tab()->load();
  fake.flush_newest_first();
  fake.deferred = false;
  app.processEvents();
  check(w->tools_tab()->server_box()->count() == 0 && w->tools_tab()->tool_box()->count() == 0 &&
            !w->tools_tab()->run_button()->isEnabled(),
        "a tools/list from before load() never fills the tool list");

  // A tools/call in flight when load() starts again does not write its result.
  fake.reply("POST", "/ca/mcp/client/tools", 200,
             R"([{"name":"render","description":"Render a frame","inputSchema":{"type":"object","properties":{}}}])");
  w->tools_tab()->workspace_edit()->setText(QStringLiteral("/home/me/ws"));
  w->tools_tab()->load();
  app.processEvents();
  check(w->tools_tab()->run_button()->isEnabled(), "render is ready to run again");
  fake.reply("POST", "/ca/mcp/client/call", 200, R"({"is_error":false,"text":"late result"})");
  w->tools_tab()->result_view()->clear();
  fake.deferred = true;
  w->tools_tab()->run_tool();
  w->tools_tab()->workspace_edit()->setText(QStringLiteral("/empty"));  // no server: nothing reloads
  w->tools_tab()->load();
  fake.flush();
  fake.deferred = false;
  app.processEvents();
  check(!w->tools_tab()->result_view()->toPlainText().contains("late result") &&
            !w->tools_tab()->run_button()->isEnabled() &&
            w->tools_tab()->client_notice()->text().contains("No MCP server is enabled"),
        "a tools/call from before load() is dropped: " + w->tools_tab()->client_notice()->text().toStdString());

  // Wakes.
  w->select_tab("wakes");
  app.processEvents();
  check(w->wakes_tab()->wakes_table()->rowCount() == 2, "two wakes");
  check(!w->wakes_tab()->gate_box()->isChecked() && w->wakes_tab()->auto_wake_box()->isChecked(), "policy loaded");
  check(w->wakes_tab()->target_box()->count() == 2, "wake targets without human");
  w->wakes_tab()->reason_edit()->setText(QStringLiteral("check the build"));
  w->wakes_tab()->request_wake();
  app.processEvents();
  const auto* req = fake.last("POST", "/ca/wakes");
  check(req && req->path == "/ca/wakes" && field(req->body, "target") == "claude" &&
            field(req->body, "reason") == "check the build" && field(req->body, "human_gate") == "true",
        "wake request body");
  w->wakes_tab()->wakes_table()->selectRow(0);
  w->wakes_tab()->resolve_selected("delivered");
  app.processEvents();
  check(field(fake.last("POST", "/ca/wakes/w1/resolve")->body, "status") == "delivered", "resolve body");
  // An unknown wake id (control/src/agents/store/wakes.py resolve): the server's text.
  fake.reply("POST", "/ca/wakes/w1/resolve", 404, R"({"error": "not found: w1"})");
  w->wakes_tab()->wakes_table()->selectRow(0);
  w->wakes_tab()->resolve_selected("cancelled");
  app.processEvents();
  check(w->wakes_tab()->notice()->text() == "Resolving the wake failed: HTTP 404: not found: w1",
        "resolving an unknown wake: " + w->wakes_tab()->notice()->text().toStdString());
  w->wakes_tab()->wakes_table()->selectRow(1);
  const size_t before = fake.sent.size();
  w->wakes_tab()->resolve_selected("cancelled");
  check(fake.sent.size() == before && w->wakes_tab()->notice()->text().contains("Only a pending wake"),
        "a delivered wake is not resolved again");
  w->wakes_tab()->gate_box()->setChecked(true);
  w->wakes_tab()->save_policy();
  app.processEvents();
  check(fake.last("PUT", "/ca/wakes/policy")->body.find("\"default_requires_human_gate\":true") != std::string::npos,
        "policy saved");
  w->wakes_tab()->pending_only_box()->setChecked(true);
  app.processEvents();
  check(fake.last("GET", "/ca/wakes?pending_only=true") != nullptr, "pending-only filter");

  // Scorecard.
  w->select_tab("scorecard");
  app.processEvents();
  check(w->scorecard_tab()->agents_table()->rowCount() == 1 && w->scorecard_tab()->probes_table()->rowCount() == 1,
        "scorecard tables");
  check(w->scorecard_tab()->agents_table()->item(0, 3)->text() == "1 units (estimated)",
        "cost figure: " + w->scorecard_tab()->agents_table()->item(0, 3)->text().toStdString());
  check(w->scorecard_tab()->summary_label()->text().contains("Human decisions pending: 2"), "digest summary");
  fake.reply("GET", "/ca/scorecard", 403, R"({"error": "overseer role required"})");
  w->refresh();
  app.processEvents();
  check(w->scorecard_tab()->notice()->text().contains("needs the overseer role"), "scorecard refusal");

  // A tab param on activation, and the palette commands.
  screen.on_activated({"ca-ops", {{"tab", "wakes"}}});
  check(w->current_tab() == "wakes", "tab deep link");
  const auto cmds = screen.commands();
  check(cmds.size() == 6 && cmds[0].id == "ca-ops.refresh", "palette commands");
  screen.on_deactivated();

  if (g_failures == 0) {
    std::cout << "ca_ops_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_ops_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
