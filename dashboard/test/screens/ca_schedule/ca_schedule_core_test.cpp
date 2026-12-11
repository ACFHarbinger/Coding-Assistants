// ca-schedule core: the Rust-recorded schedule list, trigger status and tick summary
// (fixtures/golden/store_work), labels, counts, and the create and install bodies.

#include <iostream>
#include <string>

#include "screens/ca_schedule/ca_schedule_core.hpp"
#include "screens/ca_tasks/golden_output.hpp"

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

std::string golden(const std::string& command, size_t index) {
  return rp::dashboard::test::golden_output("store_work", command, index);
}

}  // namespace

int main() {
  using namespace rp::dashboard::ca_schedule;
  std::string error;

  // --- hub_schedule_list (step 9): a team digest and a nightly review ---------------
  std::vector<ScheduledTask> tasks;
  check(parse_schedule_list(golden("hub_schedule_list", 1), tasks, &error), "list parses: " + error);
  check(tasks.size() == 2, "two goals");
  if (tasks.size() == 2) {
    const ScheduledTask& digest = tasks[0];
    check(digest.name == "Team digest" && target_text(digest) == "team", "team target");
    check(digest.repeat_interval_secs && *digest.repeat_interval_secs == 604800, "weekly repeat");
    check(cadence_text(digest.repeat_interval_secs) == "every 7 d", "cadence");
    check(digest.gates.size() == 1 && digest.gates[0] == "at least 100 tokens written", "gate line");
    check(digest.gate_combinator == "any", "combinator");
    check(budget_text(digest) == "5 credits, 0 spent", "budget");
    check(digest.created_by == "gemini" && digest.max_attempts == 3, "creator and attempts");
    const ScheduledTask& review = tasks[1];
    check(target_text(review) == "agent claude", "agent target");
    check(cadence_text(review.repeat_interval_secs) == "one-shot", "one-shot");
    check(budget_text(review) == "no credit limit", "no budget");
    check(review.response_timeout_secs == 3600 && review.deadline == "<ts:2>", "timeout, deadline");
    check(can_cancel(review.status) && status_tone(review.status) == "ok", "scheduled: cancellable");
  }
  std::vector<ScheduledTask> cancelled;
  check(parse_schedule_list(golden("hub_schedule_list", 2), cancelled), "later list parses");
  const ScheduleCounts c = count_schedule(cancelled);
  check(c.total == 2 && c.ended == 1 && c.completed == 1 && c.live == 0, "one cancelled, one completed");
  check(!can_cancel("cancelled") && !can_cancel("completed") && can_cancel("paused"), "cancel rule");
  ScheduledTask one;
  check(parse_schedule_task(golden("hub_schedule_create", 0), one) && one.name == "Nightly review",
        "create reply parses");

  // --- settings_schedule_trigger_status ---------------------------------------------
  TriggerStatus t;
  check(parse_trigger(golden("settings_schedule_trigger_status", 0), t, &error), "trigger parses");
  check(!t.available && !t.installed, "systemd unavailable");
  check(trigger_headline(t) == "systemd user manager is unavailable" && trigger_tone(t) == "error",
        "unavailable headline");
  check(t.detail.find("loginctl enable-linger") != std::string::npos, "detail kept");
  check(parse_trigger(golden("settings_schedule_trigger_status", 1), t) &&
            trigger_headline(t) == "Not installed" && trigger_tone(t) == "muted",
        "not installed");
  check(parse_trigger(golden("settings_schedule_trigger_status", 2), t) &&
            trigger_headline(t) == "Installed, enabled and active" && trigger_tone(t) == "ok" &&
            t.exec_start == "/opt/ca/bin/ca schedule tick",
        "installed and active");
  check(parse_trigger(golden("settings_schedule_trigger_status", 3), t) &&
            trigger_headline(t) == "Installed, but the systemd user manager is unavailable",
        "installed but unavailable");
  check(!parse_trigger("{}", t), "an empty object is not a trigger status");

  // --- hub_schedule_tick ------------------------------------------------------------
  std::vector<TickOutcome> outcomes;
  check(parse_tick(golden("hub_schedule_tick", 0), outcomes) && outcomes.empty(), "empty tick");
  check(tick_summary(outcomes) == "Tick ran: nothing was due.", "empty tick text");
  check(parse_tick(golden("hub_schedule_tick", 1), outcomes) && outcomes.size() == 1, "one outcome");
  check(tick_summary(outcomes) == "Tick ran: 1 outcome; <uuid:1> completed (one-shot dispatched).",
        "tick text");

  // --- Bodies -----------------------------------------------------------------------
  CreateForm form;
  form.name = " Nightly ";
  form.instruction = "Review PRs";
  form.agent_id = "claude";
  form.workspace = "/w";
  form.fire_at = "2030-01-01T02:00:00Z";
  form.repeat_minutes = "1440";
  form.max_attempts = "2";
  check(create_body(form, &error) ==
            R"({"args":{"fire_at":"2030-01-01T02:00:00Z","instruction":"Review PRs","max_attempts":2,"name":"Nightly","repeat_interval_secs":86400,"target":{"agent_id":"claude","kind":"agent"},"workspace":"/w"},"caller_agent_id":null})",
        "create body");
  form.target_kind = "team";
  form.repeat_minutes.clear();
  form.deadline = "2030-01-02T00:00:00Z";
  check(create_body(form, &error).find(R"("target":{"kind":"team"})") != std::string::npos &&
            create_body(form, &error).find("repeat_interval_secs") == std::string::npos &&
            create_body(form, &error).find(R"("deadline":"2030-01-02T00:00:00Z")") != std::string::npos,
        "team, one-shot, deadline");
  form.max_attempts = "two";
  check(create_body(form, &error).empty() && error == "Max attempts must be a whole number.",
        "bad attempts refused locally");
  // The store refuses 0 ("max_attempts must be at least 1"), so the form does too.
  form.max_attempts = "0";
  check(create_body(form, &error).empty() && error == "Max attempts must be at least 1.",
        "zero attempts refused locally");
  form.max_attempts = " 00 ";
  check(create_body(form, &error).empty(), "00 attempts refused locally");
  form.max_attempts = "1";
  form.name = " ";
  check(create_body(form, &error).empty() && error.find("name") != std::string::npos, "name needed");
  form.name = "x";
  form.target_kind = "agent";
  form.agent_id = "";
  check(create_body(form, &error).empty() && error.find("agent") != std::string::npos, "agent needed");
  check(install_body("", "15", " /w ", &error) ==
            R"({"ca_bin":null,"interval_minutes":15,"workspace":"/w"})",
        "install body");
  check(install_body("/opt/ca", "-1", "/w", &error).empty() && !error.empty(), "bad interval");
  // schedule_trigger refuses interval_minutes 0 ("must be at least 1").
  check(install_body("", "0", "/w", &error).empty() &&
            error == "The trigger interval must be at least 1 minute.",
        "zero interval refused locally");
  check(!install_body("", "1", "/w", &error).empty() && error.empty(), "one minute is fine");
  check(cancel_path("abc") == "/ca/schedule/tasks/abc/cancel", "cancel path");

  if (g_failures == 0) {
    std::cout << "ca_schedule_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "ca_schedule_core_tests: " << g_failures << " of " << g_checks << " failed\n";
  return 1;
}
