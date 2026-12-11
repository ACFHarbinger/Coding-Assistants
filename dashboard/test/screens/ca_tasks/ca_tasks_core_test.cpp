// ca-tasks core: parsing the Rust-recorded task and timeline shapes (fixtures/golden/
// store_work), stage grouping, the actions the store allows, request bodies, and how a
// failed reply is described (shared ca_reply).

#include <iostream>
#include <string>

#include "screens/ca_tasks/golden_output.hpp"
#include "screens/ca_tasks/ca_reply.hpp"
#include "screens/ca_tasks/ca_tasks_core.hpp"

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

std::string golden_output(const std::string& command, size_t index) {
  return rp::dashboard::test::golden_output("store_work", command, index);
}

}  // namespace

int main() {
  using namespace rp::dashboard::ca_tasks;
  using namespace rp::dashboard::ca_work;

  // --- hub_list_tasks (step 5): a parallel task and a linear one --------------------
  std::vector<TaskRecord> tasks;
  std::string error;
  check(parse_task_list(golden_output("hub_list_tasks", 1), tasks, &error), "list parses: " + error);
  check(tasks.size() == 2, "two golden tasks");
  if (tasks.size() == 2) {
    const TaskRecord& parallel = tasks[0];
    check(parallel.title == "Golden parallel task", "first is the parallel task");
    check(parallel.steps.size() == 3, "three steps");
    check(stage_of_steps(parallel.steps) == std::vector<int>({0, 0, 1}), "g1 steps share stage 0");
    check(stage_count(parallel.steps) == 2, "two stages");
    check(stage_text(parallel) == "Stage 1 of 2", "stage text");
    check(stage_fraction(parallel) == "1/2", "stage fraction");
    check(parallel.max_parallel == 2, "max_parallel");
    check(tasks[1].workspace_path == "<tmp>/ws", "workspace path read");
    check(tasks[1].steps[0].max_retries == 1, "max_retries read");
    const Actions a = actions_for(parallel);  // pending, nothing open
    check(a.advance && !a.retry && a.cancel && !a.complete_member, "pending task: advance, cancel");
    const auto views = step_views(parallel);
    check(views.size() == 3 && views[0].state == "Not started" && views[2].state == "Upcoming",
          "pending task's stages");
  }
  std::vector<TaskRecord> none;
  check(parse_task_list(golden_output("hub_list_tasks", 0), none) && none.empty(), "empty list");
  check(!parse_task_list("{\"error\":\"x\"}", none, &error), "an object is not a list");

  // --- hub_advance_task: running parallel stage with two open members ---------------
  TaskRecord open;
  check(parse_task_body(golden_output("hub_advance_task", 3), open, &error), "advance reply parses");
  check(open.status == "running" && open.open_agents.size() == 2, "claude and grok open");
  {
    const Actions a = actions_for(open);
    check(!a.advance, "advance blocked while members are open");
    check(a.why_not_advance == "parallel stage still open for agents: claude, grok",
          "advance refusal matches the store's text");
    check(a.retry && a.cancel && a.complete_member, "retry, cancel, complete member offered");
    const auto views = step_views(open);
    check(views.size() == 3 && views[0].state == "Open" && views[1].state == "Open" &&
              views[2].state == "Upcoming",
          "open members and the next stage");
  }
  TaskRecord gated;
  check(parse_task_body(golden_output("hub_advance_task", 4), gated), "input_required reply");
  {
    const Actions a = actions_for(gated);
    check(gated.status == "input_required", "gated status");
    check(!a.advance && a.why_not_advance == "approval gates are still unresolved",
          "advance blocked by the gate");
    check(a.retry && !a.complete_member, "retry offered on an interrupted task");
    check(status_tone(gated.status) == "warn", "gated tone");
  }
  TaskRecord done = open;
  done.status = "done";
  check(!actions_for(done).cancel && !actions_for(done).retry, "terminal task: no actions");
  check(actions_for(done).why_not_advance == "task is already done", "terminal refusal");
  check(step_views(done)[2].state == "Done", "done task: every stage done");

  // --- hub_get_task_timeline --------------------------------------------------------
  Timeline timeline;
  check(parse_timeline(golden_output("hub_get_task_timeline", 0), timeline, &error),
        "timeline parses: " + error);
  check(timeline.status == "failed", "timeline status");
  check(timeline.failure_reason == "Task terminated in failed status", "failure reason");
  check(timeline.events.size() == 14, "14 events");
  check(timeline.involved_agents.size() == 4, "four agents involved");
  if (!timeline.events.empty()) {
    check(timeline.events[0].event_type == "task_created", "first event is the creation");
    check(timeline.events[0].summary == "Task created: Golden linear task", "creation summary");
  }

  // --- Counts and labels ------------------------------------------------------------
  std::vector<TaskRecord> mix(5);
  mix[0].status = "done";
  mix[1].status = "failed";
  mix[2].status = "input_required";
  mix[3].status = "running";
  mix[4].status = "cancelled";
  const Counts c = count_tasks(mix);
  check(c.total == 5 && c.active == 2 && c.waiting == 1 && c.done == 1 && c.failed == 1 &&
            c.cancelled == 1,
        "counts");
  check(status_label("input_required") == "Input required", "label");
  check(status_label("") == "All", "empty filter label");
  check(status_filters().size() == 8 && status_filters()[0].empty(), "filters start with all");

  // --- Stage grouping: blank is Rust's str::trim (HubStore::workflow_stages) --------
  auto steps_of = [](const std::vector<std::string>& groups) {
    std::vector<TaskStep> steps;
    for (const auto& g : groups) steps.push_back({"a", "x", g, "", 0});
    return steps;
  };
  // Vertical tab and space are both blank: four single-step stages, as control's
  // workflow_stages gives [[0],[1],[2],[3]].
  check(stage_of_steps(steps_of({"\v", "\v", " ", " "})) == std::vector<int>({0, 1, 2, 3}),
        "\\v and space groups are blank");
  check(stage_of_steps(steps_of({"\xC2\xA0", "\xC2\xA0", "\xE3\x80\x80", "\xE2\x80\xA8"})) ==
            std::vector<int>({0, 1, 2, 3}),
        "U+00A0, U+3000 and U+2028 are blank");
  // U+001C (Python isspace only), U+200B and U+FEFF are not White_Space: real groups.
  check(stage_of_steps(steps_of({"\x1C", "\x1C", "\xE2\x80\x8B", "\xE2\x80\x8B", "\xEF\xBB\xBF",
                                 "\xEF\xBB\xBF"})) == std::vector<int>({0, 0, 1, 1, 2, 2}),
        "U+001C, U+200B and U+FEFF group");
  // Groups match exactly (x == g), so " g" and "g" differ; "" is no group.
  check(stage_of_steps(steps_of({"g", "g", " g", "", ""})) == std::vector<int>({0, 0, 1, 2, 3}),
        "groups compare exactly");
  check(is_rust_blank("") && is_rust_blank(" \t\r\n\v\f") && !is_rust_blank("a") &&
            !is_rust_blank("\xC2") && !is_rust_blank("\xFF"),
        "is_rust_blank edge cases");

  // --- Paths and bodies -------------------------------------------------------------
  check(list_path("") == "/ca/tasks", "list path");
  check(list_path("input_required") == "/ca/tasks?status=input_required", "filtered path");
  check(timeline_path("a/b c") == "/ca/activity/timeline?task_id=a%2Fb%20c", "timeline path");
  check(advance_body("t1", "", "") == R"({"from":null,"id":"t1","note":null})", "advance body");
  check(retry_body("t1", "claude", "again") == R"({"from":"claude","id":"t1","note":"again"})",
        "retry body");
  check(cancel_body("t1") == R"({"id":"t1"})", "cancel body");
  check(complete_member_body("t1", "grok", "") == R"({"agent":"grok","id":"t1","note":null})",
        "complete-member body");

  // --- Failed replies (shared) ------------------------------------------------------
  check(describe_reply(200, "", "").problem == Problem::kNone, "2xx is fine");
  const ReplyView role = describe_reply(403, "overseer role required", "Forbidden");
  check(role.problem == Problem::kRefused, "403 is a refusal");
  check(role.text.find("overseer role required") != std::string::npos,
        "403 shows the server's message");
  check(role.text.find("not the overseer") != std::string::npos, "role refusal names the account");
  const ReplyView host = describe_reply(403, "host not allowed", "");
  check(host.text.find("not the overseer") == std::string::npos, "host refusal is not a role one");
  check(describe_reply(0, "", "Connection refused").problem == Problem::kUnreachable, "no reply");
  check(describe_reply(401, "unauthorized", "").problem == Problem::kUnauthorized, "401");
  const ReplyView bad = describe_reply(400, "invalid argument: task is already failed", "");
  check(bad.problem == Problem::kRejected &&
            bad.text.find("task is already failed") != std::string::npos,
        "400 shows the store's message");
  check(describe_reply(500, "", "").problem == Problem::kServer, "500");
  check(short_time("2030-01-01T09:00:00.123+00:00") == "2030-01-01 09:00:00", "short time");
  check(short_time("<ts:1>") == "<ts:1>", "odd time kept");

  if (g_failures == 0) {
    std::cout << "ca_tasks_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "ca_tasks_core_tests: " << g_failures << " of " << g_checks << " failed\n";
  return 1;
}
