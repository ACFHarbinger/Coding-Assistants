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

  w->select_task(QStringLiteral("s2"));
  check(!w->cancel_button()->isEnabled(), "cancelled goal cannot be cancelled");
  check(w->detail_label()->text().contains("2.5 credits, 1 spent"), "budget in the detail");

  w->tick_button()->click();
  check(wait_for([&] { return w->problem_text().contains("overseer role required"); }), "tick 403 shown");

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

  // Trigger install: a bad interval stays local.
  w->interval_edit()->setText(QStringLiteral("soon"));
  w->install_button()->click();
  check(w->trigger_problem_text().contains("whole number of minutes"), "bad interval refused locally");

  if (g_failures == 0) {
    std::cout << "ca_schedule_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_schedule_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
