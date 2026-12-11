// Offscreen smoke test for the ca-schedule screen against a canned CA control on 127.0.0.1
// port 0: the goal list and detail, a trigger status refused with 403 (OVERSEER), a tick
// refused with 403, a cancel and a create with their bodies, and a create refused locally.

#include <QApplication>
#include <QElapsedTimer>

#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_schedule/ca_schedule_screen.hpp"
#include "screens/ca_tasks/fake_control.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(const std::function<bool()>& done, int ms = 5000) {
  QElapsedTimer timer;
  timer.start();
  while (!done() && timer.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
  return done();
}

const char* kList = R"([
 {"id":"s1","name":"Nightly review","instruction":"Review open pull requests","target":{"kind":"agent","agent_id":"claude"},
  "workspace":"/w","fire_at":"2030-01-01T02:00:00Z","repeat_interval_secs":86400,"response_timeout_secs":3600,
  "gate_criteria":[{"kind":"command","program":"cargo","args":["test"],"check":"exit_code_zero"}],
  "gate_combinator":"all","budget":{"credit_allowance":null,"credit_spent":0.0,"stop_on_quota_exhausted":false},
  "max_attempts":2,"deadline":null,"status":"scheduled","created_by":"human","created_at":"2029-12-31T00:00:00Z",
  "updated_at":"2029-12-31T00:00:00Z","last_fired_at":null,"next_fire_at":"2030-01-01T02:00:00Z","attempts":0,"token_baseline":{}},
 {"id":"s2","name":"Old cleanup","instruction":"Delete stale worktrees","target":{"kind":"team"},
  "workspace":"/w","fire_at":"2030-01-01T02:00:00Z","repeat_interval_secs":null,"response_timeout_secs":3600,
  "gate_criteria":[],"gate_combinator":"all","budget":{"credit_allowance":2.5,"credit_spent":1.0,"stop_on_quota_exhausted":true},
  "max_attempts":1,"deadline":null,"status":"cancelled","created_by":"human","created_at":"2029-12-31T00:00:00Z",
  "updated_at":"2029-12-31T00:00:00Z","last_fired_at":null,"next_fire_at":null,"attempts":0,"token_baseline":{}}])";

const char* kInstalled = R"({"available":true,"installed":true,"enabled":true,"active":true,
 "exec_start":"/opt/ca schedule tick --workspace /w","detail":null,
 "service_path":"/h/.config/systemd/user/ca-schedule.service",
 "timer_path":"/h/.config/systemd/user/ca-schedule.timer"})";
const char* kNotInstalled = R"({"available":true,"installed":false,"enabled":false,"active":false,
 "exec_start":null,"detail":null,"service_path":"/h/.config/systemd/user/ca-schedule.service",
 "timer_path":"/h/.config/systemd/user/ca-schedule.timer"})";
const char* kUnavailable = R"({"available":false,"installed":false,"enabled":false,"active":false,
 "exec_start":null,"detail":"systemd user manager is unavailable","service_path":"/h/.config/systemd/user/ca-schedule.service",
 "timer_path":"/h/.config/systemd/user/ca-schedule.timer"})";
const char* kTick = R"({"outcomes":[{"action":"completed","detail":"one-shot dispatched","id":"0123456789abcdef"}]})";
const char* kCreated = R"({"id":"s3","name":"Digest","instruction":"Post the digest","target":{"kind":"team"},
  "workspace":"/w","fire_at":"2030-01-06T09:00:00Z","repeat_interval_secs":604800,"response_timeout_secs":3600,
  "gate_criteria":[],"gate_combinator":"all","budget":{"credit_allowance":null,"credit_spent":0.0,"stop_on_quota_exhausted":false},
  "max_attempts":1,"deadline":null,"status":"scheduled","created_by":"human","created_at":"2029-12-31T00:00:00Z",
  "updated_at":"2029-12-31T00:00:00Z","last_fired_at":null,"next_fire_at":"2030-01-06T09:00:00Z","attempts":0,"token_baseline":{}})";

QByteArray body_of(const rp::dashboard::test::FakeControl& fake, const QByteArray& target) {
  QByteArray last;
  for (const auto& s : fake.seen()) {
    if (s.target == target) last = s.body;
  }
  return last;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_schedule;

  CaScheduleScreen screen(nullptr);
  check(screen.descriptor().id == "ca-schedule" && screen.descriptor().group == "Agents", "descriptor");
  screen.attach(rp::dashboard::ScreenContext{});
  screen.on_activated({"ca-schedule", {}});  // no client: nothing sent
  CaScheduleWidget* w = screen.schedule_widget();
  check(w->task_table()->rowCount() == 0 && !w->cancel_button()->isEnabled(), "idle");
  check(screen.commands().size() == 1, "one palette command");

  rp::dashboard::test::FakeControl fake;
  fake.reply("GET /ca/schedule/tasks", 200, kList);
  fake.reply("GET /ca/schedule/trigger", 403, R"({"error":"overseer role required"})");
  fake.reply("POST /ca/schedule/tick", 403, R"({"error":"overseer role required"})");
  fake.reply("POST /ca/schedule/tasks/s1/cancel", 200, "{}");
  fake.reply("POST /ca/schedule/tasks", 400, R"({"error":"invalid argument: args.workspace must be an absolute path"})");
  w->set_api(fake.make_client(w));
  w->resize(1200, 800);
  w->show();
  screen.on_activated({"ca-schedule", {}});
  check(wait_for([&] { return w->task_table()->rowCount() == 2; }), "two goals listed");
  check(w->stat_text(0) == "2" && w->stat_text(1) == "1" && w->stat_text(4) == "1", "counts");
  check(w->task_table()->item(0, 4)->text() == "every 1 d", "cadence column");
  check(w->detail_label()->text().contains("command `cargo test` exits 0"), "gate in the detail");
  check(w->cancel_button()->isEnabled(), "scheduled goal can be cancelled");
  check(wait_for([&] { return !w->trigger_problem_text().isEmpty(); }), "trigger 403 shown");
  check(w->trigger_problem_text().contains("overseer role required") &&
            w->trigger_problem_text().contains("not the overseer"),
        "trigger 403 names the overseer account");
  check(w->trigger_pill()->text() == "Unknown", "trigger pill unknown");
  check(!w->remove_button()->isEnabled(), "no Remove while the trigger status is unknown");
  // React ScheduleTriggerSection: no Install until the status says systemd is available.
  check(!w->install_button()->isEnabled(), "no Install while the trigger status is unknown");
  check(w->install_button()->toolTip().contains("overseer"), "Install's tooltip says why");

  w->select_task(QStringLiteral("s2"));
  check(!w->cancel_button()->isEnabled(), "cancelled goal cannot be cancelled");
  check(w->detail_label()->text().contains("2.5 credits, 1 spent"), "budget in the detail");

  // A refusal that lands while a list GET is out survives that GET's success.
  fake.delay("GET /ca/schedule/tasks", 300);
  const int lists = fake.count("GET", "/ca/schedule/tasks");
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/schedule/tasks") >= lists + 1; }), "slow list GET out");
  w->tick_button()->click();
  check(wait_for([&] { return w->problem_text().contains("overseer role required"); }), "tick 403 shown");
  {
    QElapsedTimer settle;
    settle.start();
    while (settle.elapsed() < 600) QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  fake.delay("GET /ca/schedule/tasks", 0);
  check(w->problem_text().contains("overseer role required"),
        "the list GET that was out does not wipe the tick's 403");

  w->select_task(QStringLiteral("s1"));
  w->cancel_button()->click();
  check(wait_for([&] { return fake.count("POST", "/ca/schedule/tasks/s1/cancel") == 1; }), "cancel sent");
  check(wait_for([&] { return w->result_text() == "Cancelled Nightly review"; }), "cancel result");

  // Create: a missing instruction stays local; then the server's refusal shows.
  const int before = fake.count("POST", "/ca/schedule/tasks");
  w->name_edit()->setText(QStringLiteral("Digest"));
  w->create_button()->click();
  check(w->problem_text().contains("instruction"), "missing instruction refused locally");
  check(fake.count("POST", "/ca/schedule/tasks") == before, "nothing sent");
  w->instruction_edit()->setPlainText(QStringLiteral("Post the digest"));
  w->target_combo()->setCurrentIndex(1);  // team
  w->workspace_edit()->setText(QStringLiteral("w"));
  w->fire_at_edit()->setText(QStringLiteral("2030-01-06T09:00:00Z"));
  w->repeat_edit()->setText(QStringLiteral("10080"));
  w->create_button()->click();
  check(wait_for([&] { return w->problem_text().contains("absolute path"); }), "server refusal shown");
  check(body_of(fake, "/ca/schedule/tasks") ==
            R"({"args":{"fire_at":"2030-01-06T09:00:00Z","instruction":"Post the digest","max_attempts":1,"name":"Digest","repeat_interval_secs":604800,"target":{"kind":"team"},"workspace":"w"},"caller_agent_id":null})",
        "create body");

  // Zero attempts stay local (the store refuses 0).
  const int sent = fake.count("POST", "/ca/schedule/tasks");
  w->attempts_edit()->setText(QStringLiteral("0"));
  w->create_button()->click();
  check(w->problem_text() == "Max attempts must be at least 1.", "zero attempts refused locally");
  check(fake.count("POST", "/ca/schedule/tasks") == sent, "nothing sent for zero attempts");

  // A create that succeeds.
  fake.reply("POST /ca/schedule/tasks", 200, kCreated);
  w->attempts_edit()->setText(QStringLiteral("1"));
  w->workspace_edit()->setText(QStringLiteral("/w"));
  w->create_button()->click();
  check(wait_for([&] { return w->result_text() == "Scheduled Digest"; }), "create result");
  check(w->problem_text().isEmpty(), "banner cleared after the create");

  // A tick that succeeds shows its summary.
  fake.reply("POST /ca/schedule/tick", 200, kTick);
  w->tick_button()->click();
  check(wait_for([&] { return w->result_text().startsWith("Tick ran: 1 outcome"); }),
        "tick summary shown");
  check(w->result_text().contains("01234567 completed (one-shot dispatched)"), "tick outcome text");

  // Install needs an available systemd and a workspace (React ScheduleTriggerSection).
  fake.reply("GET /ca/schedule/trigger", 200, kUnavailable);
  w->trigger_workspace_edit()->setText(QStringLiteral("/w"));
  w->refresh();
  check(wait_for([&] { return w->trigger_pill()->text() != "Unknown"; }), "unavailable status loads");
  check(!w->install_button()->isEnabled(), "no Install while systemd is unavailable");
  fake.reply("GET /ca/schedule/trigger", 200, kNotInstalled);
  w->refresh();
  check(wait_for([&] { return w->install_button()->isEnabled(); }), "Install once systemd is available");
  w->trigger_workspace_edit()->clear();
  check(!w->install_button()->isEnabled(), "no Install without a workspace");
  check(w->install_button()->toolTip().contains("workspace"), "the tooltip asks for a workspace");
  w->trigger_workspace_edit()->setText(QStringLiteral("/w"));
  check(w->install_button()->isEnabled(), "Install back with a workspace");

  // Trigger install: a bad or zero interval stays local.
  w->interval_edit()->setText(QStringLiteral("soon"));
  w->install_button()->click();
  check(w->trigger_problem_text().contains("whole number of minutes"), "bad interval refused locally");
  w->interval_edit()->setText(QStringLiteral("0"));
  w->install_button()->click();
  check(w->trigger_problem_text().contains("at least 1 minute"), "zero interval refused locally");
  check(fake.count("POST", "/ca/schedule/trigger/install") == 0, "nothing sent for a bad interval");

  // Install and remove are OVERSEER: a 403 (say the token changed) shows the server's message.
  fake.reply("POST /ca/schedule/trigger/install", 403, R"({"error":"overseer role required"})");
  fake.reply("POST /ca/schedule/trigger/remove", 403, R"({"error":"overseer role required"})");
  w->interval_edit()->setText(QStringLiteral("15"));
  w->install_button()->click();
  check(wait_for([&] { return w->trigger_problem_text().contains("overseer role required"); }),
        "install 403 shown");
  check(w->trigger_problem_text().contains("not the overseer"), "install 403 names the account");
  check(body_of(fake, "/ca/schedule/trigger/install") ==
            R"({"ca_bin":null,"interval_minutes":15,"workspace":"/w"})",
        "install body");
  check(!w->remove_button()->isEnabled(), "still no Remove after a refused install");

  // The overseer installs; then Remove is offered, a refused remove keeps it, a good one ends it.
  // A status GET still out when the install lands is stale and must not undo it.
  fake.delay("GET /ca/schedule/trigger", 400);
  const int status_gets = fake.count("GET", "/ca/schedule/trigger");
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/schedule/trigger") == status_gets + 1; }),
        "a slow status GET is out");
  fake.reply("POST /ca/schedule/trigger/install", 200, kInstalled);
  w->install_button()->click();
  check(wait_for([&] { return w->result_text() == "Trigger installed"; }), "install result");
  {
    QElapsedTimer settle;
    settle.start();
    while (settle.elapsed() < 700) QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  fake.delay("GET /ca/schedule/trigger", 0);
  check(w->trigger_pill()->text() == "Installed, enabled and active",
        "installed pill (the late not-installed status is dropped)");
  check(w->remove_button()->isEnabled(), "Remove offered once installed");
  check(w->trigger_problem_text().isEmpty(), "trigger banner cleared");
  w->remove_button()->click();
  check(wait_for([&] { return w->trigger_problem_text().contains("overseer role required"); }),
        "remove 403 shown");
  check(w->remove_button()->isEnabled(), "a refused remove leaves the trigger as it was");
  fake.reply("POST /ca/schedule/trigger/remove", 200, kNotInstalled);
  w->remove_button()->click();
  check(wait_for([&] { return w->result_text() == "Trigger removed"; }), "remove result");
  check(w->trigger_pill()->text() == "Not installed" && !w->remove_button()->isEnabled(),
        "removed: no Remove");

  // A trigger status that loads, then one that fails again: Remove goes away.
  fake.reply("GET /ca/schedule/trigger", 200, kInstalled);
  w->refresh();
  check(wait_for([&] { return w->remove_button()->isEnabled(); }), "installed status loads");
  fake.reply("GET /ca/schedule/trigger", 403, R"({"error":"overseer role required"})");
  w->refresh();
  check(wait_for([&] { return w->trigger_pill()->text() == "Unknown"; }), "status unknown again");
  check(!w->remove_button()->isEnabled(), "no Remove once the status is unknown again");

  // The selected goal is gone from a new list: the first live goal is picked instead.
  w->select_task(QStringLiteral("s1"));
  check(w->selected() && w->selected()->id == "s1", "s1 selected");
  fake.reply("GET /ca/schedule/tasks", 200, QByteArray("[") + kCreated + "]");
  w->refresh();
  check(wait_for([&] { return w->task_table()->rowCount() == 1; }), "s1 gone from the list");
  check(w->selected() && w->selected()->id == "s3", "falls back to the first live goal");
  check(w->cancel_button()->isEnabled() && w->detail_title()->text() == "Digest", "its detail shown");

  if (g_failures == 0) {
    std::cout << "ca_schedule_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_schedule_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
