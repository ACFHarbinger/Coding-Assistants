// ca-overview core: shared helpers, the parsers against the Rust golden fixtures, the
// overview model and the activity/timeline paths.

#include <clocale>
#include <iostream>
#include <string>

#include "screens/ca_overview/ca_common.hpp"
#include "screens/ca_overview/ca_overview_core.hpp"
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

}  // namespace

int main() {
  using namespace rp::dashboard::ca_overview_ops;
  using rp::dashboard::ca_overview_ops::test::golden_outputs;

  // ---- failures -----------------------------------------------------------------------------
  check(describe_failure({0, "", "Connection refused"}, "X") == "CA control is not reachable (Connection refused)",
        "no reply names the transport error");
  check(describe_failure({403, R"({"error": "overseer only"})", ""}, "The scorecard") ==
            "The scorecard needs the overseer role (overseer only)",
        "403 says the overseer role is needed");
  check(describe_failure({404, R"({"error": "not found"})", ""}, "Creative tools") ==
            "Creative tools is not available from control yet",
        "an unknown-route 404 says not available from control yet");
  check(describe_failure({404, "", ""}, "Creative tools") == "Creative tools is not available from control yet",
        "a 404 with no body is an unknown route too");
  // Domain 404s from routes that exist carry the server's text (control/src/agents/store:
  // budgets.py record_budget_usage and resume_agent, wakes.py resolve, activity.py timeline;
  // golden store_work/hub_get_task_timeline.json records "not found: task not found: ...").
  check(describe_failure({404, R"({"error": "not found: no budget set for chat"})", ""}, "The budget change") ==
            "The budget change failed: HTTP 404: not found: no budget set for chat",
        "no-budget 404 shows the server text");
  check(describe_failure({404, R"({"error": "not found: w9"})", ""}, "Resolving the wake") ==
            "Resolving the wake failed: HTTP 404: not found: w9",
        "unknown-wake 404 shows the server text");
  check(describe_failure({404, R"({"error": "not found: task not found: missing-task"})", ""}, "The task timeline") ==
            "The task timeline failed: HTTP 404: not found: task not found: missing-task",
        "missing-task 404 shows the server text");
  // A 501 is a route whose seam another lane has not installed (P10 mcp_config/seams.py:
  // JobError(f"not ported yet: {name}", 501)).
  check(describe_failure({501, R"({"error": "not ported yet: servers_dir"})", ""}, "Creative tools") ==
            "Creative tools is not ready in control yet (not ported yet: servers_dir)",
        "a 501 reads as not ready yet, with the server text");
  check(is_not_ported({501, "", ""}) && !is_not_ported({500, "", ""}) && is_not_available({501, "", ""}) &&
            is_not_available({404, R"({"error": "not found"})", ""}) &&
            !is_not_available({404, R"({"error": "not found: w9"})", ""}) && !is_not_available({405, "", ""}),
        "is_not_available: unknown route or 501 only");
  check(path_segment("abc-1:2.x_y") == "abc-1:2.x_y" && path_segment("a b/c%") == "a%20b%2Fc%25" &&
            path_segment(".x") == "%2Ex",
        "path_segment keeps the {id} characters and encodes the rest");
  check(is_unknown_route({404, R"({"error": "not found"})", ""}) &&
            !is_unknown_route({404, R"({"error": "not found: chat"})", ""}) &&
            !is_unknown_route({500, R"({"error": "not found"})", ""}) &&
            !is_unknown_route({0, "", "Connection refused"}),
        "is_unknown_route only for control's bare 404");
  check(describe_failure({400, R"({"error": "limit must be a non-negative integer"})", ""}, "Activity") ==
            "Activity failed: HTTP 400: limit must be a non-negative integer",
        "other statuses carry the server's error text");
  check(error_text("  plain text\n") == "plain text", "a non-JSON body is trimmed");
  check(error_text(std::string(300, 'x')).size() == 203, "long bodies are cut to 200 bytes plus dots");

  // ---- formatting ---------------------------------------------------------------------------
  check(group_digits(0) == "0" && group_digits(999) == "999" && group_digits(1000) == "1,000" &&
            group_digits(1234567) == "1,234,567" && group_digits(-1234) == "-1,234",
        "group_digits");
  check(group_digits(INT64_MIN) == "-9,223,372,036,854,775,808", "group_digits of INT64_MIN");
  check(format_number(2.0) == "2" && format_number(2.5) == "2.5" && format_number(1.005, 1) == "1" &&
            format_number(-0.0001) == "0",
        "format_number trims zeros");
  check(format_bytes(512) == "512 B" && format_bytes(1536) == "1.5 KiB" &&
            format_bytes(3.0 * 1024 * 1024 * 1024) == "3.0 GiB",
        "format_bytes uses binary units");
  check(format_percent(41.6) == "42%", "format_percent rounds");
  // QApplication adopts the user's LC_NUMERIC; numbers must still use a decimal point.
  for (const char* name : {"de_DE.UTF-8", "pt_PT.UTF-8", "fr_FR.UTF-8"}) {
    if (std::setlocale(LC_NUMERIC, name)) {
      check(format_number(2.5) == "2.5" && format_bytes(1536) == "1.5 KiB",
            std::string("a decimal point under ") + name);
      std::setlocale(LC_NUMERIC, "C");
      break;
    }
  }
  check(format_duration(12) == "12s" && format_duration(250) == "4m 10s" &&
            format_duration(3 * 3600 + 125) == "3h 02m 05s" && format_duration(-5) == "0s",
        "format_duration");
  check(rfc3339_utc(0) == "1970-01-01T00:00:00.000Z" && rfc3339_utc(1765450800) == "2025-12-11T11:00:00.000Z",
        "rfc3339_utc");

  // ---- parsers on the Rust golden outputs (fixtures/golden/store_work, store_memory) ----------
  const auto agents_out = golden_outputs("store_work/hub_list_agents.json");
  check(!agents_out.empty(), "hub_list_agents fixture found");
  bool claude_lead = false;  // claude is an implementer whose effective role is lead in one case
  for (const auto& body : agents_out) {
    std::vector<AgentRow> rows;
    check(parse_agents(body, rows) && rows.size() == 15, "hub_list_agents: 15 agents");
    for (const auto& a : rows) claude_lead = claude_lead || (a.id == "claude" && a.oversight_role == "lead");
  }
  check(claude_lead, "effective_oversight_role wins over oversight_role");

  const auto tasks_out = golden_outputs("store_work/hub_list_tasks.json");
  check(tasks_out.size() == 3, "hub_list_tasks fixture: three cases");
  if (tasks_out.size() == 3) {
    std::vector<TaskRow> rows;
    check(parse_tasks(tasks_out[0], rows) && rows.empty(), "the first task list is empty");
    check(parse_tasks(tasks_out[1], rows) && rows.size() == 2 && rows[0].title == "Golden parallel task" &&
              rows[0].step_count == 3 && rows[0].status == "pending",
          "tasks: title, steps and status");
  }

  const auto metrics_out = golden_outputs("store_work/hub_list_agent_metrics.json");
  check(!metrics_out.empty(), "hub_list_agent_metrics fixture found");
  {
    std::vector<MetricRow> rows;
    check(parse_metrics(metrics_out.back(), rows) && rows.size() == 1 && rows[0].agent_id == "claude" &&
              rows[0].lines_written == 15 && rows[0].tokens_used == 1050 && rows[0].tokens_cached == 200 &&
              rows[0].provider_calls == 2 && rows[0].output_chars == 5100,
          "metrics: every counter");
  }

  const auto counts_out = golden_outputs("store_memory/hub_tagged_send_counts.json");
  check(counts_out.size() >= 2, "hub_tagged_send_counts fixture found");
  if (counts_out.size() >= 2) {
    SendCounts sends;
    check(parse_send_counts(counts_out[1], sends) && sends.tasks == 3 && sends.wakes == 2 && sends.goals == 2,
          "send counts: tasks 3, wakes 2, goals 2");
  }

  const auto wakes_out = golden_outputs("store_memory/hub_list_wakes.json");
  check(wakes_out.size() >= 2 && count_array(wakes_out[0]) == 0 && count_array(wakes_out[1]) == 2,
        "count_array on the wake lists");
  check(count_array("{}") == -1 && count_array("nope") == -1, "count_array refuses non-arrays");

  const auto activity_out = golden_outputs("store_work/hub_get_activity_view.json");
  check(activity_out.size() == 3, "hub_get_activity_view fixture: three cases");
  for (const auto& body : activity_out) {
    std::vector<ActivityItem> items;
    check(parse_activity(body, items) && items.size() == 3, "activity: three items");
    size_t files = 0;
    for (const auto& item : items) files += item.files.size();
    check(files == 2, "activity: two file touches");
    check(!items.empty() && items[0].kind == "task" && !items[0].agents.empty(), "activity: kind and agents");
  }
  {
    std::vector<ActivityItem> items;
    check(parse_activity(R"([{"id":"t1","kind":"task","title":"T","status":"running","workspace_path":null,
        "started_at":"a","updated_at":"b","agents":["claude"],"message_count":2,"capture_count":1,
        "files":[],"commands":[{"cmdline":["git","status"],"raw":"","exe":null,"observed_at":"c",
        "attribution":"claude","source":"audit"}]}])",
                         items) &&
              items.size() == 1 && items[0].commands.size() == 1 && items[0].commands[0].raw == "git status" &&
              items[0].message_count == 2 && items[0].capture_count == 1,
          "activity: a command without raw is rebuilt from cmdline");
  }

  const auto timeline_out = golden_outputs("store_work/hub_get_task_timeline.json");
  check(timeline_out.size() == 1, "hub_get_task_timeline fixture: one output (the other case is an error)");
  if (!timeline_out.empty()) {
    TaskTimeline tl;
    check(parse_timeline(timeline_out[0], tl), "timeline parses");
    check(tl.title == "Golden linear task" && tl.status == "failed" &&
              tl.failure_reason == "Task terminated in failed status" && tl.involved_agents.size() == 4,
          "timeline: task, status, failure reason and agents");
    check(!tl.events.empty() && tl.events[0].event_type == "task_created" && tl.events[0].step_index &&
              *tl.events[0].step_index == 0,
          "timeline: the first event is task_created at step 0");
    bool handoff_without_step = false;
    for (const auto& e : tl.events) handoff_without_step = handoff_without_step || (e.event_type == "handoff" && !e.step_index);
    check(handoff_without_step, "timeline: a null step_index stays unset");
  }
  {
    TaskTimeline tl;
    check(!parse_timeline("[]", tl) && !parse_timeline("not json", tl), "timeline refuses non-objects");
  }

  // ---- overview model -----------------------------------------------------------------------
  {
    std::vector<AgentRow> agents = {{"human", "Human", "", "", false},
                                    {"claude", "Claude", "", "lead", true},
                                    {"grok", "Grok", "", "", false}};
    std::vector<MetricRow> metrics = {{"claude", 10, 1000, 100, 3, 0, "t"}, {"grok", 5, 2500, 0, 1, 0, "u"}};
    std::vector<TaskRow> tasks;
    for (int i = 0; i < 7; ++i) {
      TaskRow t;
      t.id = "t" + std::to_string(i);
      t.title = "Task " + std::to_string(i);
      t.status = i % 2 ? "completed" : "failed";
      tasks.push_back(t);
    }
    const auto model = build_overview(agents, metrics, tasks, SendCounts{4, 2, 1}, 3);
    check(model.kpis.size() == 4 && model.kpis[0].value == "4" && model.kpis[1].value == "15" &&
              model.kpis[2].value == "3,500" && model.kpis[3].value == "100",
          "KPIs total every agent's metrics");
    check(model.roster.size() == 2 && model.roster[0].agent_id == "claude" && model.roster[0].has_metrics &&
              model.roster[0].team_member,
          "the roster leaves out human and joins metrics");
    check(model.recent_tasks.size() == 5 && model.recent_tasks[0].id == "t0", "five recent tasks, in list order");
    check(model.collaboration.size() == 5 && model.collaboration.back().first == "Pending wakes" &&
              model.collaboration.back().second == 3,
          "collaboration counts end with pending wakes");
    check(model.task_statuses.size() == 2 && model.task_statuses[0] == std::make_pair(std::string("completed"), int64_t{3}) &&
              model.task_statuses[1].second == 4,
          "task statuses are counted and sorted");
    const auto no_wakes = build_overview(agents, metrics, tasks, SendCounts{}, -1);
    check(no_wakes.collaboration.size() == 4, "an unknown pending-wake count is left out");
  }
  check(task_status_tone("failed") == Tone::kError && task_status_tone("completed") == Tone::kOk &&
            task_status_tone("running") == Tone::kNormal,
        "task status tones");

  // ---- paths --------------------------------------------------------------------------------
  check(activity_path("", "all", "all", 1765450800) == "/ca/activity?limit=100", "no filters");
  check(activity_path("cross/claude", "task", "1h", 1765450800) ==
            "/ca/activity?limit=100&agent=cross%2Fclaude&kind=task&since=2025-12-11T10%3A00%3A00.000Z",
        "agent, kind and since are encoded");
  check(activity_path("", "all", "7d", 1765450800, 5).find("since=2025-12-04T11") != std::string::npos,
        "seven days back");
  check(!range_seconds("all") && range_seconds("30d") == 30 * 24 * 3600, "range seconds");
  check(timeline_path("a b/c") == "/ca/activity/timeline?task_id=a%20b%2Fc", "timeline path encodes the id");

  // ---- field readers ------------------------------------------------------------------------
  {
    rp::dashboard::json_util::JsonValue v;
    check(parse_json(R"({"s":"x","n":2.5,"i":7,"b":true,"z":null,"a":["p",1,"q"]})", v), "parse");
    check(str_at(v, "s") == "x" && str_at(v, "n", "d") == "d" && str_at(v, "z", "d") == "d", "str_at");
    check(num_at(v, "n") == 2.5 && int_at(v, "i") == 7 && int_at(v, "s", -1) == -1, "num_at/int_at");
    check(bool_at(v, "b") && !opt_bool_at(v, "z") && !opt_num_at(v, "missing") && opt_str_at(v, "s") == "x",
          "optional readers");
    check(strings_at(v, "a") == std::vector<std::string>{"p", "q"} && array_at(v, "s").empty(), "arrays");
  }

  std::cout << "ca_overview_core_tests: " << g_checks - g_failures << "/" << g_checks << " passed\n";
  return g_failures == 0 ? 0 : 1;
}
