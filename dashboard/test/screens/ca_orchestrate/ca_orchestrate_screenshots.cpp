// Screenshots of the ca-orchestrate screen against a running CA control. Not a ctest: run it
// by hand, offscreen, with a scratch control (temp CA_HOME and HOME, CA_SECRET_BACKEND=file,
// a PATH with no agent CLIs, opencode, ollama or vibe: GET /ca/models runs those):
//
//   QT_QPA_PLATFORM=offscreen ./ca_orchestrate_screenshots --port <control port> --out <dir>
//       [--workspace <seeded workspace>]
//
// Writes <dir>/<view>-<theme>.png for the views setup, setup-end, remote, remote-preview, task,
// approvals-question, approvals-end (the dialog scrolled to its last cards),
// approvals-authorization and os-tools, in the themes velvet, obsidian and parchment.
// Ports 8877, 8878 and 5555 (live servers) are refused.
//
// Everything is read from that control except one thing: a run needs an LLM turn, so the run
// is scripted. POST /ca/run is held here and never reaches control, /ca/run/input and
// /ca/run/cancel answer null here, and GET /ca/events answers a scripted run (started, two
// thoughts, an ASK_USER question, then an ASK_AGENT authorization). "remote" is what control on
// this branch answers (the P14/P15 routes are not merged: 404); "remote-preview" answers those
// routes here with the shapes P14 and P15 return, to show the filled-in tab.

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QPixmap>
#include <QScrollArea>
#include <QScrollBar>
#include <QStandardPaths>
#include <QVBoxLayout>
#include <QWidget>

#include <iostream>
#include <string>
#include <vector>

#include "core/ca_control.hpp"
#include "core/theme.hpp"
#include "core/url_policy.hpp"
#include "net/api_client.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_dialogs.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_screen.hpp"
#include "screens/ca_orchestrate/temp_home.hpp"
#include "screens/ca_overview/ca_api_transport.hpp"
#include "support/isolated_settings.hpp"

namespace {

using rp::dashboard::ca_overview_ops::CaReply;
using rp::dashboard::ca_overview_ops::CaReplyFn;
using rp::dashboard::ca_overview_ops::CaTransport;

void pump(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
}

bool grab(QWidget* widget, const QString& path) {
  pump(200);
  const bool ok = widget->grab().save(path);
  std::cout << (ok ? "wrote " : "FAILED ") << path.toStdString() << "\n";
  return ok;
}

// Live control for everything but the run (see the file comment).
class ScriptedRun : public CaTransport {
 public:
  explicit ScriptedRun(CaTransport& live) : live_(live) {}

  void send(const std::string& verb, const std::string& path, const std::string& body, CaReplyFn done) override {
    if (verb == "POST" && path == "/ca/run") {  // held: the scripted run never ends
      started_ = true;
      return;
    }
    if (verb == "POST" && (path == "/ca/run/input" || path == "/ca/run/cancel")) {
      done(CaReply{200, "null", {}});
      return;
    }
    if (verb == "GET" && path.rfind("/ca/events", 0) == 0) {
      done(CaReply{200, events(path), {}});
      return;
    }
    if (remote_preview) {
      if (const char* reply = preview(verb, path)) {
        done(CaReply{verb == "GET" && path == "/ca/endpoint/health" ? 400 : 200, reply, {}});
        return;
      }
    }
    live_.send(verb, path, body, std::move(done));
  }

  bool authorize = false;
  bool remote_preview = false;

 private:
  bool started_ = false;

 private:
  // P14's listeners status() and get_server_ip(), P15's remote status (see the file comment).
  static const char* preview(const std::string& verb, const std::string& path) {
    if (verb != "GET") return nullptr;
    if (path == "/ca/listeners") {
      return R"({"tcp":{"running":true,"address":"192.168.1.4:5555","bind":"0.0.0.0:5555","connections":1,
                 "running_tasks":[]},"a2a":{"running":false,"address":null}})";
    }
    if (path == "/ca/listeners/ip") return R"("192.168.1.4")";
    if (path == "/ca/endpoint/health") return R"({"error":"endpoint must be a string"})";
    if (path == "/ca/remote/telegram/status") {
      return R"({"token":"set","bound":[{"user_id":5550001,"chat_id":5550001,"username":"overseer",
                 "bound_at":"2026-12-11T09:00:00+00:00"}],"running":true,"started_at":"2026-12-11T09:05:00+00:00",
                 "stopped_at":null,"error":null})";
    }
    if (path == "/ca/remote/discord/status") {
      return R"({"token":"missing","bound":[{"user_id":"9007199254740993","channel_id":"1180000000000000001",
                 "username":null,"bound_at":"2026-12-11T09:00:00+00:00"},
                {"user_id":"18446744073709551615","channel_id":"18446744073709551615","username":"u64-max",
                 "bound_at":"2026-12-11T09:10:00+00:00"}],"running":false,"started_at":null,
                 "stopped_at":null,"error":null})";
    }
    return nullptr;
  }

  std::string events(const std::string& path) const {
    if (path == "/ca/events") return R"({"boot":"shot","events":[],"next":0})";
    // Control publishes the run's events only once POST /ca/run has reached it.
    if (started_ && path.find("after=0&") != std::string::npos) {
      return R"({"boot":"shot","next":4,"events":[
        {"seq":1,"topic":"task-lifecycle","payload":{"task_id":"dash-1000-1","status":"started","detail":null},"at":"t"},
        {"seq":2,"topic":"agent-event","payload":{"source":"Planner","event_type":"thought","content":"Reading the release checklist and the open issues."},"at":"t"},
        {"seq":3,"topic":"agent-event","payload":{"source":"Planner","event_type":"thought","content":"Two migrations touch the same table; the order matters."},"at":"t"},
        {"seq":4,"topic":"agent-event","payload":{"source":"Planner","event_type":"question","content":"Should the schema migration run before or after the data backfill?"},"at":"t"}]})";
    }
    if (path.find("after=4&") != std::string::npos && authorize) {
      return R"({"boot":"shot","next":6,"events":[
        {"seq":5,"topic":"agent-event","payload":{"source":"User","event_type":"input","content":"Before the backfill."},"at":"t"},
        {"seq":6,"topic":"agent-event","payload":{"source":"System","event_type":"authorization","content":"{\"question\":\"Can you review the migration order before I write it?\",\"role\":\"Reviewer\"}"},"at":"t"}]})";
    }
    const auto at = path.find("after=");
    const std::string next = at == std::string::npos ? "0" : path.substr(at + 6, path.find('&', at) - at - 6);
    return R"({"boot":"shot","events":[],"next":)" + next + "}";
  }

  CaTransport& live_;
};

}  // namespace

int main(int argc, char* argv[]) {
  // HOME and the XDG dirs point at a temp dir removed on every exit path, so a bare
  // QSettings or QStandardPaths never writes the user's ~/.config.
  rp::dashboard::ca_orchestrate::test::TempHome temp_home("ca_orch_shots_");
  if (!temp_home.ok()) return 2;
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QStandardPaths::setTestModeEnabled(true);
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_orchestrate;

  int port = 0;
  QString out;
  QString workspace;
  int wait_ms = 1500;
  const QStringList args = app.arguments();
  for (int i = 1; i + 1 < args.size(); ++i) {
    if (args[i] == "--port") port = args[++i].toInt();
    else if (args[i] == "--out") out = args[++i];
    else if (args[i] == "--workspace") workspace = args[++i];
    else if (args[i] == "--wait-ms") wait_ms = args[++i].toInt();
  }
  if (port <= 0 || out.isEmpty()) {
    std::cerr << "usage: ca_orchestrate_screenshots --port <control port> --out <dir> [--workspace <dir>]\n";
    return 2;
  }
  if (port == 8878 || port == 5555) {
    std::cerr << "port " << port << " belongs to a live server on this machine; use a scratch control\n";
    return 2;
  }
  if (const std::string refusal = rp::dashboard::ca::control_port_refusal(port); !refusal.empty()) {
    std::cerr << refusal << "\n";
    return 2;
  }
  const auto url = rp::dashboard::validate_control_url("http://127.0.0.1:" + std::to_string(port));
  if (!url.ok) {
    std::cerr << "bad control URL: " << url.error << "\n";
    return 2;
  }
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{url.url, {}});
  QDir().mkpath(out);

  QWidget frame;
  auto* layout = new QVBoxLayout(&frame);
  layout->setContentsMargins(12, 12, 12, 12);
  rp::dashboard::ca_overview_ops::ApiTransport live(&frame);
  live.use(&api);
  ScriptedRun transport(live);
  CaOrchestrateScreen screen(&frame, &transport);
  layout->addWidget(screen.widget());
  CaOrchestrateWidget* w = screen.orchestrate_widget();
  w->set_clock([] { return int64_t{1000}; });
  frame.resize(1400, 1000);
  frame.show();

  if (!workspace.isEmpty()) w->work_dir_edit()->setText(workspace);
  w->endpoint_edit()->setText(QStringLiteral("http://127.0.0.1:8080/v1"));
  w->task_edit()->setPlainText(QStringLiteral("Prepare the 0.9 release: order the two migrations, update the "
                                              "changelog and open the release branch."));
  screen.on_activated({"ca-orchestrate", {}});
  pump(wait_ms);
  w->run_task();
  pump(wait_ms);

  const std::vector<std::string> themes = {"velvet", "obsidian", "parchment"};
  int failures = 0;
  auto shoot = [&](QWidget* widget, const std::string& view, const std::string& theme) {
    if (!grab(widget, out + "/" + QString::fromStdString(view + "-" + theme) + ".png")) ++failures;
  };
  auto set_theme = [&](const std::string& theme) {
    frame.setProperty("theme_id", QString::fromStdString(theme));
    frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
  };
  for (const auto& theme : themes) {
    set_theme(theme);
    w->select_tab("setup");
    w->refresh();
    pump(wait_ms);
    shoot(&frame, "setup", theme);
    if (auto* scroll = qobject_cast<QScrollArea*>(w->tabs()->widget(0))) {
      scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum());
      shoot(&frame, "setup-end", theme);
      scroll->verticalScrollBar()->setValue(0);
    }
    w->select_tab("remote");
    pump(wait_ms);
    shoot(&frame, "remote", theme);
    w->select_tab("setup");

    w->open_task_dialog();
    shoot(w->task_dialog(), "task", theme);
    w->task_dialog()->hide();
    w->open_approval_dialog();
    pump(wait_ms);
    shoot(w->approval_dialog(), "approvals-question", theme);
    if (auto* scroll = w->approval_dialog()->findChild<QScrollArea*>("caApprovalScroll")) {
      scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum());
      shoot(w->approval_dialog(), "approvals-end", theme);
      scroll->verticalScrollBar()->setValue(0);
    }
    w->approval_dialog()->hide();
    w->open_os_tool_dialog();
    pump(wait_ms);
    shoot(w->os_tool_dialog(), "os-tools", theme);
    w->os_tool_dialog()->hide();
  }

  transport.remote_preview = true;
  for (const auto& theme : themes) {
    set_theme(theme);
    w->select_tab("remote");
    w->refresh();
    pump(wait_ms);
    shoot(&frame, "remote-preview", theme);
  }
  w->select_tab("setup");

  transport.authorize = true;
  w->poll_events_now();
  pump(wait_ms);
  for (const auto& theme : themes) {
    set_theme(theme);
    w->open_approval_dialog();
    pump(wait_ms);
    shoot(w->approval_dialog(), "approvals-authorization", theme);
    w->approval_dialog()->hide();
  }
  screen.on_deactivated();
  return failures == 0 ? 0 : 1;
}
