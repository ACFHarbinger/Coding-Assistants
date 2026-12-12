// Offscreen smoke test for the ca-channels screen against a canned CA control on
// 127.0.0.1 port 0: channels and posts load, built-ins cannot be deleted, a custom
// channel is deleted only on the second click, and the server's refusals show.

#include <QApplication>
#include <QElapsedTimer>

#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_channels/ca_channels_screen.hpp"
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

const char* kChannels = R"([
 {"id":"general","name":"#general","topic":"Team-wide coordination","builtin":true,"created_at":"2030-01-01T00:00:00Z"},
 {"id":"design-review","name":"#design-review","topic":null,"builtin":false,"created_at":"2030-01-02T00:00:00Z"}])";

const char* kGeneral = R"([
 {"id":"m2","from_agent":"human","to_agent":"grok","workspace_path":null,"task_id":null,"kind":"message","status":"pending",
  "subject":"channel:general:thread:m1:x","body":"Thanks.","created_at":"2030-01-01T10:05:00Z","acked_at":null},
 {"id":"m1","from_agent":"grok","to_agent":"human","workspace_path":null,"task_id":null,"kind":"message","status":"pending",
  "subject":"channel:general","body":"Build is green on main.","created_at":"2030-01-01T10:00:00Z","acked_at":null}])";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_channels;

  CaChannelsScreen screen(nullptr);
  check(screen.descriptor().id == "ca-channels" && screen.descriptor().group == "Agents", "descriptor");
  screen.attach(rp::dashboard::ScreenContext{});
  screen.on_activated({"ca-channels", {}});
  CaChannelsWidget* w = screen.channels_widget();
  check(w->channel_list()->count() == 0 && !w->delete_button()->isEnabled(), "idle without a client");
  check(screen.commands().size() == 1, "one palette command");

  rp::dashboard::test::FakeControl fake;
  fake.reply("GET /ca/channels", 200, kChannels);
  fake.reply("GET /ca/channels/messages?channel=general&limit=100", 200, kGeneral);
  fake.reply("GET /ca/channels/messages?channel=design-review&limit=100", 200, "[]");
  fake.reply("DELETE /ca/channels?id=design-review", 200, "null");
  fake.reply("POST /ca/channels", 400,
             R"({"error":"invalid argument: #general is a built-in channel and already exists"})");
  w->set_api(fake.make_client(w));
  w->resize(1100, 700);
  w->show();
  screen.on_activated({"ca-channels", {}});
  check(wait_for([&] { return w->channel_list()->count() == 2; }), "two channels");
  check(w->selected() && w->selected()->id == "general", "general selected first");
  check(!w->delete_button()->isEnabled(), "built-in cannot be deleted");
  check(wait_for([&] { return w->message_list()->count() == 2; }), "two posts");
  check(w->message_list()->item(0)->text().contains("Build is green"), "oldest first");
  check(w->message_list()->item(1)->text().contains("(thread reply)"), "thread reply marked");

  // The keyboard moves the selection (currentItemChanged), not only a click.
  w->channel_list()->setCurrentRow(1);
  check(w->selected() && w->selected()->id == "design-review", "keyboard selects a channel");
  check(wait_for([&] {
          return fake.count("GET", "/ca/channels/messages?channel=design-review&limit=100") == 1;
        }),
        "its posts are loaded once");
  w->channel_list()->setCurrentRow(0);
  check(w->selected() && w->selected()->id == "general", "keyboard back to general");
  check(w->channel_list()->currentRow() == 0, "list highlight follows");

  w->select_channel(QStringLiteral("design-review"));
  check(w->channel_title()->text() == "#design-review", "custom channel selected");
  check(w->channel_list()->currentRow() == 1, "highlight follows a selection made in code");
  check(wait_for([&] { return w->message_list()->count() == 1 &&
                              w->message_list()->item(0)->text().contains("No posts"); }),
        "empty channel says so");
  check(w->delete_button()->isEnabled(), "custom channel can be deleted");
  w->delete_button()->click();
  check(fake.count("DELETE", "/ca/channels?id=design-review") == 0, "first click only asks");
  check(w->delete_button()->text().contains("Click again"), "button asks to confirm");
  w->delete_button()->click();
  check(wait_for([&] { return fake.count("DELETE", "/ca/channels?id=design-review") == 1; }), "deleted");
  check(wait_for([&] { return w->result_text() == "Deleted #design-review"; }), "delete result");

  w->name_edit()->setText(QStringLiteral("general"));
  w->create_button()->click();
  check(wait_for([&] { return w->problem_text().contains("built-in channel and already exists"); }),
        "server refusal shown");
  bool body_ok = false;
  for (const auto& s : fake.seen()) {
    if (s.method == "POST" && s.target == "/ca/channels") body_ok = s.body == R"({"name":"general","topic":null})";
  }
  check(body_ok, "create body");

  // A create that succeeds selects the new channel after the refresh.
  fake.reply("POST /ca/channels", 200,
             R"({"id":"release","name":"#release","topic":"Ship notes","builtin":false,"created_at":"2030-01-03T00:00:00Z"})");
  fake.reply("GET /ca/channels", 200,
             R"([{"id":"general","name":"#general","topic":null,"builtin":true,"created_at":"2030-01-01T00:00:00Z"},
                 {"id":"release","name":"#release","topic":"Ship notes","builtin":false,"created_at":"2030-01-03T00:00:00Z"}])");
  fake.reply("GET /ca/channels/messages?channel=release&limit=100", 200, "[]");
  w->name_edit()->setText(QStringLiteral("Release"));
  w->topic_edit()->setText(QStringLiteral("Ship notes"));
  w->create_button()->click();
  check(wait_for([&] { return w->result_text() == "Created #release"; }), "create result");
  check(wait_for([&] { return w->selected() && w->selected()->id == "release"; }),
        "the new channel is selected");
  check(w->problem_text().isEmpty() && w->name_edit()->text().isEmpty(), "form cleared");

  // Two refreshes in a row: the second runs when the first lands.
  const int lists = fake.count("GET", "/ca/channels");
  w->refresh();
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/channels") == lists + 2; }),
        "a refresh asked for during another one still runs");

  // The selected channel is deleted elsewhere: the next list falls back to the first one.
  check(wait_for([&] { return w->selected() && w->selected()->id == "release"; }), "release selected");
  fake.reply("GET /ca/channels", 200,
             R"([{"id":"general","name":"#general","topic":null,"builtin":true,"created_at":"2030-01-01T00:00:00Z"}])");
  w->refresh();
  check(wait_for([&] { return w->channel_list()->count() == 1; }), "release gone from the list");
  check(w->selected() && w->selected()->id == "general", "falls back to the first channel");
  check(w->channel_title()->text() == "#general", "its title shown");
  check(wait_for([&] { return w->message_list()->count() == 2; }), "its posts load");

  w->show_problem(403, QStringLiteral("overseer role required"), QString());
  check(w->problem_text().contains("not the overseer"), "a 403 names the overseer account");

  if (g_failures == 0) {
    std::cout << "ca_channels_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_channels_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
