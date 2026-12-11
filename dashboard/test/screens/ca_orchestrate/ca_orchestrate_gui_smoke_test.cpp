// Offscreen smoke test for the ca-orchestrate screen against a scripted CaTransport. A run:
// the form refuses a blank task, the event cursor starts before POST /ca/run, the run's
// question opens Approvals and the answer goes to /ca/run/input, an ASK_AGENT authorization
// is approved with "APPROVED", a cancel keeps the run live until the held POST answers.
// Harness and llama.cpp forms check their input and send Rust's parameter names. The Remote
// tab says "not available from control yet" while /ca/listeners and /ca/remote answer 404 and
// works once they answer. Gates resolve their wake; OS tool proposals open their dialog, an
// unreadable one cannot be approved, approve and reject send their routes. Overseer refusals
// show in place, and every theme draws the tabs and dialogs.

#include <QApplication>
#include <QElapsedTimer>
#include <QPushButton>

#include <cstdlib>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "core/theme.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_dialogs.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_screen.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

void pump(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 10);
}

std::string field(const std::string& body, const std::string& key) {
  rp::dashboard::json_util::JsonValue v;
  if (!rp::dashboard::json_util::json_parse(body, v)) return "<bad json>";
  const auto* f = v.find(key);
  if (!f) return "<missing>";
  return f->is_string() ? f->as_string() : rp::dashboard::json_util::json_stringify(*f);
}

using rp::dashboard::ca_overview_ops::CaReply;
using rp::dashboard::ca_overview_ops::CaReplyFn;
using rp::dashboard::ca_overview_ops::CaTransport;
using rp::dashboard::ca_overview_ops::test::FakeTransport;

// Holds POST /ca/run as control does (the reply comes when the task ends).
class HoldRun : public CaTransport {
 public:
  explicit HoldRun(FakeTransport& inner) : inner_(inner) {}
  void send(const std::string& verb, const std::string& path, const std::string& body, CaReplyFn done) override {
    if (verb == "POST" && path == "/ca/run") {
      inner_.sent.push_back({verb, path, body});
      held_ = std::move(done);
      return;
    }
    inner_.send(verb, path, body, std::move(done));
  }
  bool holding() const { return static_cast<bool>(held_); }
  void release(const CaReply& reply) {
    auto done = std::move(held_);
    held_ = nullptr;
    if (done) done(reply);
  }

 private:
  FakeTransport& inner_;
  CaReplyFn held_;
};

QPushButton* find_button(QWidget* root, const char* name, int index = 0) {
  const auto list = root->findChildren<QPushButton*>(QString::fromLatin1(name));
  return index < list.size() ? list[index] : nullptr;
}

const char* kGit = R"({\"kind\":\"os_tool\",\"cmdline\":[\"git\",\"commit\",\"-m\",\"ship it\",\"; rm -rf /\"],\"cwd\":\"/workspace/app\"})";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_orchestrate;

  FakeTransport fake;
  HoldRun transport(fake);
  fake.reply("GET", "/ca/models", 200, R"({"openai":["gpt-4o","gpt-4o-mini"],"ollama":["llama3"]})");
  fake.reply("GET", "/ca/harness/sessions", 403, R"({"error": "overseer role required"})");
  fake.reply("GET", "/ca/llamacpp/jobs", 200,
             R"([{"sessionId":"harness-terminal:llamacpp:/w:orchestrate-8080","baseUrl":"http://127.0.0.1:8080",
                 "pid":77,"running":true,"exitCode":null,"log":"loading\nlistening\n"}])");
  fake.reply("GET", "/ca/audit?pending_only=true", 200,
             std::string(R"([{"id":"prop-git","root_path":"/workspace","path":"/workspace","operation":"os_tool.proposed",
                 "observed_at":"t","event_hash":"h","status":"pending","process_json":")") + kGit + R"("},
                {"id":"bad","root_path":"/workspace","path":"/workspace","operation":"os_tool.proposed",
                 "observed_at":"t","event_hash":"h","status":"pending","process_json":"{"},
                {"id":"file","root_path":"/workspace","path":"/workspace","operation":"os_tool.file_write",
                 "observed_at":"t","event_hash":"h","status":"pending","process_json":"{}"}])");
  fake.reply("POST", "/ca/os-tool/approve", 200, R"({"status":"ran","audit_id":"prop-git","decision":"allow"})");
  fake.reply("POST", "/ca/audit/bad/quarantine", 200, "null");
  fake.reply("GET", "/ca/events", 200, R"({"boot":"b1","events":[],"next":5})");
  fake.reply("GET", "/ca/events?after=5&wait=20&boot=b1", 200, R"({"boot":"b1","next":7,"events":[
      {"seq":6,"topic":"task-lifecycle","payload":{"task_id":"dash-1000-1","status":"started","detail":null},"at":"a"},
      {"seq":7,"topic":"agent-event","payload":{"source":"Planner","event_type":"question","content":"Which DB?"},"at":"b"}]})");
  fake.reply("GET", "/ca/events?after=7&wait=20&boot=b1", 200, R"({"boot":"b1","events":[],"next":7})");
  fake.reply("POST", "/ca/run/input", 200, "null");
  fake.reply("POST", "/ca/run/cancel", 200, "null");
  fake.reply("GET", "/ca/tasks", 200,
             R"([{"id":"t1","title":"Release","workspace_path":"/w","status":"input_required","step_index":0,
                  "steps":[{"agent":"claude","instruction":"x"}],"created_at":"c","updated_at":"u",
                  "open_agents":[],"pending_agents":[],"max_parallel":4,"require_human_approval":true,"attempts":{}},
                 {"id":"t2","title":"Other","workspace_path":null,"status":"running","step_index":0,"steps":[],
                  "created_at":"c","updated_at":"u","open_agents":[],"pending_agents":[],"max_parallel":4,
                  "require_human_approval":true,"attempts":{}}])");
  fake.reply("GET", "/ca/wakes?pending_only=true", 200,
             R"([{"id":"w1","target_agent":"claude","message_id":"m1","reason":"task t1 stage 1/1","status":"pending",
                  "requires_human_gate":true,"created_at":"c"}])");
  fake.reply("GET", "/ca/agents", 200,
             R"([{"id":"claude","display_name":"Claude","oversight_role":"trial","effective_oversight_role":"reviewer"},
                 {"id":"grok","display_name":"Grok","oversight_role":null,"effective_oversight_role":null}])");
  fake.reply("POST", "/ca/wakes/w1/resolve", 200, "null");
  fake.reply("POST", "/ca/harness/managed/start", 200,
             R"({"start":{"harness":"claude","pid":5,"status":"started","detail":"claude started"},"registration":{}})");
  fake.reply("POST", "/ca/llamacpp/launch", 200,
             R"({"sessionId":"harness-terminal:llamacpp:/w:orchestrate-8081","baseUrl":"http://127.0.0.1:8081"})");
  fake.route("GET", "/ca/endpoint/credential");
  fake.reply("GET", "/ca/endpoint/credential", 200, R"({"is_set":false})");

  CaOrchestrateScreen screen(nullptr, &transport);
  check(screen.descriptor().id == "ca-orchestrate" && screen.descriptor().group == "Agents",
        "ca-orchestrate in the Agents group");
  CaOrchestrateWidget* w = screen.orchestrate_widget();
  w->set_clock([] { return int64_t{1000}; });
  w->resize(1400, 950);
  w->show();
  check(w->tabs()->count() == 2 && w->tabs()->tabText(0) == "Setup && Config" && w->tabs()->tabText(1) == "Remote",
        "two tabs");
  check(fake.sent.empty(), "nothing is sent before activation");
  check(w->roles_table()->rowCount() == 3, "the default roles fill the table");

  // ---- activation: models, sessions, jobs, OS tool proposals, the event cursor
  screen.on_activated({"ca-orchestrate", {}});
  pump(50);
  check(fake.count("GET", "/ca/models") == 1, "models are read once");
  check(w->harness_note()->text() == "Harness sessions needs the overseer role (overseer role required)",
        "a 403 names the overseer role in place");
  check(w->llama_table()->rowCount() == 1 && w->llama_table()->item(0, 3)->text() == "running", "llama.cpp jobs listed");
  check(w->cursor().next == 5 && w->cursor().boot == "b1", "the event cursor starts from now");
  check(w->proposals().size() == 2, "two pending os_tool.proposed rows; other operations skipped");
  check(w->os_tool_dialog()->isVisible(), "a new proposal opens the tool approval dialog");
  auto programs = w->os_tool_dialog()->list()->findChildren<QLabel*>("caOsToolProgram");
  auto args = w->os_tool_dialog()->list()->findChildren<QLabel*>("caOsToolArg");
  check(programs.size() == 1 && programs[0]->text() == "git", "the program is shown alone");
  check(args.size() == 4 && args[3]->text() == "4.  ; rm -rf /", "each argument is its own line");
  QPushButton* approve_git = find_button(w->os_tool_dialog()->list(), "caOsToolApprove", 0);
  QPushButton* approve_bad = find_button(w->os_tool_dialog()->list(), "caOsToolApprove", 1);
  check(approve_git && approve_git->isEnabled() && approve_bad && !approve_bad->isEnabled(),
        "an unreadable proposal cannot be approved");
  approve_git->click();
  pump(20);
  check(fake.last("POST", "/ca/os-tool/approve") &&
            field(fake.last("POST", "/ca/os-tool/approve")->body, "audit_id") == "prop-git",
        "approve sends {audit_id}");
  check(w->proposals().size() == 1, "an approved proposal leaves the list");
  find_button(w->os_tool_dialog()->list(), "caOsToolReject", 0)->click();
  pump(20);
  check(fake.count("POST", "/ca/audit/bad/quarantine") == 1, "reject quarantines and runs nothing");
  check(w->proposals().empty(), "both proposals decided");
  w->os_tool_dialog()->hide();
  fake.reply("GET", "/ca/audit?pending_only=true", 200, "[]");
  w->open_os_tool_dialog();
  pump(20);
  auto empty = w->os_tool_dialog()->list()->findChildren<QLabel*>();
  bool says_empty = false;
  for (QLabel* l : empty) says_empty = says_empty || l->text() == "No tool call is waiting for approval.";
  check(w->os_tool_dialog()->isVisible() && says_empty, "opened by hand, an empty list stays open and says so");
  w->os_tool_dialog()->hide();

  // ---- the run form
  w->work_dir_edit()->setText("/w");
  w->run_button()->click();
  check(w->run_note()->text() == "Write the task for the team first.", "a blank task is refused");
  check(fake.count("POST", "/ca/run") == 0, "nothing is sent for a refused form");
  w->task_edit()->setPlainText("Ship it");
  w->run_button()->click();
  check(transport.holding(), "POST /ca/run is held while the task runs");
  const auto* run = fake.last("POST", "/ca/run");
  check(run && field(run->body, "task_id") == "dash-1000-1" && field(run->body, "task") == "Ship it",
        "the run body carries the task and its id");
  check(run && run->body.find("\"work_dir\":\"/w\"") != std::string::npos &&
            run->body.find("\"provider\":\"openai\"") != std::string::npos,
        "the run body carries the AgentConfig");
  check(!w->run_button()->isEnabled() && w->cancel_button()->isEnabled(), "one run at a time");

  pump(60);
  check(w->run().phase() == RunPhase::kRunning && w->run().prompt().kind == Prompt::Kind::kQuestion,
        "the run's question arrives on /ca/events");
  ApprovalDialog* approvals = w->approval_dialog();
  check(approvals->isVisible(), "a question opens Approvals by itself");
  check(approvals->heading()->text() == "Agent needs input" && approvals->question_label()->text() == "Which DB?",
        "the question is shown");
  check(approvals->target_box()->count() == 1 && approvals->target_box()->currentData().toString() == "dash-1000-1",
        "the answer goes to the screen's run");
  check(approvals->gates_table()->rowCount() == 1 && approvals->gates_table()->item(0, 2)->text() == "w1",
        "the waiting task shows its gated wake");
  check(approvals->oversight_table()->rowCount() == 1 && approvals->oversight_table()->item(0, 2)->text() == "reviewer",
        "oversight roles list agents with a role");
  approvals->answer_edit()->setPlainText("Postgres");
  approvals->submit_button()->click();
  const auto* input = fake.last("POST", "/ca/run/input");
  check(input && field(input->body, "task_id") == "dash-1000-1" && field(input->body, "input") == "Postgres",
        "the answer is {task_id, input}");
  check(w->run().prompt().kind == Prompt::Kind::kNone, "an accepted answer clears the prompt");

  approvals->gates_table()->selectRow(0);
  check(approvals->gate_approve_button()->isEnabled(), "a row with a wake can be approved");
  approvals->gate_approve_button()->click();
  check(fake.last("POST", "/ca/wakes/w1/resolve") &&
            field(fake.last("POST", "/ca/wakes/w1/resolve")->body, "status") == "delivered",
        "approving a gate delivers its wake");
  approvals->gates_table()->selectRow(0);
  approvals->gate_reject_button()->click();
  check(fake.count("POST", "/ca/wakes/w1/resolve") == 2 &&
            field(fake.last("POST", "/ca/wakes/w1/resolve")->body, "status") == "cancelled",
        "rejecting a gate cancels its wake");

  fake.reply("GET", "/ca/events?after=7&wait=20&boot=b1", 200, R"({"boot":"b1","next":8,"events":[
      {"seq":8,"topic":"agent-event","payload":{"source":"System","event_type":"authorization",
       "content":"{\"question\":\"Is the schema right?\",\"role\":\"Reviewer\"}"},"at":"c"}]})");
  fake.reply("GET", "/ca/events?after=8&wait=20&boot=b1", 200, R"({"boot":"b1","events":[],"next":8})");
  w->poll_events_now();
  pump(30);
  check(approvals->heading()->text() == "Authorization required" &&
            approvals->question_label()->text().contains("Is the schema right?") &&
            approvals->approve_button()->isVisible() && !approvals->submit_button()->isVisible(),
        "an ASK_AGENT authorization offers approve and deny");
  check(approvals->deny_button()->isVisible(), "deny is offered with approve");
  approvals->approve_button()->click();
  check(field(fake.last("POST", "/ca/run/input")->body, "input") == "APPROVED", "approve answers APPROVED");

  w->open_task_dialog();
  TaskDialog* task = w->task_dialog();
  check(task->isVisible() && task->title_label()->text() == "Ship it", "the task dialog shows the run");
  check(task->log_table()->rowCount() >= 4, "the transcript lists the run's events");
  check(task->send_button()->isEnabled(), "input can be sent while the run is live");

  fake.reply("POST", "/ca/run/cancel", 500, R"({"error":"cancel failed"})");
  task->cancel_button()->click();
  check(w->run().phase() == RunPhase::kRunning && task->cancel_button()->isEnabled() &&
            task->send_button()->isEnabled(),
        "a failed cancel leaves the run live and the dialog usable");
  check(w->run_note()->text().contains("cancel failed"), "a failed cancel says why: " + w->run_note()->text().toStdString());
  fake.reply("POST", "/ca/run/cancel", 200, "null");
  w->cancel_button()->click();
  check(fake.count("POST", "/ca/run/cancel") == 2 && w->run().phase() == RunPhase::kCancelling && w->run().live(),
        "cancel keeps the run live until it ends");
  transport.release(CaReply{400, R"({"error":"Task cancelled"})", {}});
  pump(10);
  check(w->run().phase() == RunPhase::kCancelled && w->run_button()->isEnabled(), "the held reply ends the run");
  check(task->phase_pill()->text() == "Cancelled", "the open task dialog follows the run");
  task->hide();
  approvals->hide();

  // ---- harness and llama.cpp forms
  w->harness_box()->setCurrentText("chat");
  w->harness_start_button()->click();
  check(w->harness_note()->text().contains("real chat thread") && fake.count("POST", "/ca/harness/managed/start") == 0,
        "chat needs its real session id");
  w->harness_box()->setCurrentText("claude");
  w->harness_start_button()->click();
  const auto* start = fake.last("POST", "/ca/harness/managed/start");
  check(start && field(start->body, "disk_session_id") == "channel" && field(start->body, "workspace") == "/w",
        "Claude starts managed on its channel");
  check(w->harness_note()->text() == "claude started", "the start detail is shown");
  w->llama_model_edit()->setText("model.gguf");
  w->llama_launch_button()->click();
  check(fake.count("POST", "/ca/llamacpp/launch") == 0 && w->llama_note()->text().contains("absolute path"),
        "a relative model path is refused");
  w->llama_model_edit()->setText("/m/model.gguf");
  w->llama_port_edit()->setText("8081");
  w->llama_launch_button()->click();
  const auto* launch = fake.last("POST", "/ca/llamacpp/launch");
  check(launch && field(launch->body, "program") == "llama-server" && field(launch->body, "port") == "8081" &&
            field(launch->body, "session_id") == "harness-terminal:llamacpp:/w:orchestrate-8081",
        "the launch sends launch_llamacpp_server's parameters");
  check(w->llama_note()->text() == "llama.cpp listening at http://127.0.0.1:8081", "the launch says where it listens");

  // ---- Remote tab: routes other lanes are writing
  w->select_tab("remote");
  pump(20);
  check(w->listeners_note()->text() == "Listener status is not available from control yet",
        "listeners: not available from control yet");
  check(!w->tcp_button()->isEnabled(), "no start without the route");
  check(w->remote_note("telegram")->text() == "The Telegram remote is not available from control yet",
        "remote: not available from control yet");
  w->endpoint_edit()->setText("http://127.0.0.1:8080/v1");
  w->endpoint_check_button()->click();
  check(w->endpoint_note()->text() == "The endpoint check is not available from control yet",
        "endpoint health: not available from control yet");
  emit w->endpoint_edit()->editingFinished();
  check(w->key_status()->text() == "No API key saved", "the credential route exists and answers");

  fake.reply("GET", "/ca/listeners", 200,
             R"({"tcp":{"running":true,"address":"0.0.0.0:5555"},"a2a":{"running":false,"enabled":false},"server_ip":"192.168.1.4"})");
  fake.reply("POST", "/ca/listeners/tcp/stop", 200, "null");
  fake.reply("GET", "/ca/remote/telegram", 200,
             R"({"token_set":true,"bound":[{"user_id":7,"chat_id":70,"username":"cross","bound_at":"2026-12-11T09:00:00+00:00"}]})");
  fake.reply("POST", "/ca/remote/telegram/pair", 200, R"({"code":"ABC123","expires_at":"e"})");
  w->refresh_remote();
  check(w->tcp_status()->text() == "Server listening on 0.0.0.0:5555" && w->tcp_button()->text() == "Stop server" &&
            w->tcp_button()->isEnabled(),
        "a running TCP listener can be stopped");
  check(w->remote_table("telegram")->rowCount() == 1, "telegram bound users listed");
  w->tcp_button()->click();
  check(fake.count("POST", "/ca/listeners/tcp/stop") == 1, "stop goes to /ca/listeners/tcp/stop");
  find_button(w->tabs()->widget(1), "caOrchestrateRemotePair", 0)->click();
  check(w->remote_note("telegram")->text() == "pairing code ABC123 (10 minutes). DM the bot: /start ABC123",
        "pairing prints the CLI's instruction");

  // ---- leaving the screen stops polling when no run is live
  screen.on_deactivated();
  const size_t polls = fake.count("GET", "/ca/events");
  pump(1300);
  check(fake.count("GET", "/ca/events") == polls, "no event polling while the screen is hidden");

  // ---- every theme draws the tabs and the dialogs
  for (const char* theme : {"velvet", "obsidian", "parchment"}) {
    w->setProperty("theme_id", theme);
    app.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
    for (int tab = 0; tab < 2; ++tab) {
      w->tabs()->setCurrentIndex(tab);
      check(!w->grab().isNull(), std::string("draws tab ") + std::to_string(tab) + " in " + theme);
    }
    w->open_approval_dialog();
    check(!w->approval_dialog()->grab().isNull(), std::string("draws Approvals in ") + theme);
    w->approval_dialog()->hide();
  }

  if (g_failures > 0) {
    std::cerr << g_failures << " failure(s)\n";
    return EXIT_FAILURE;
  }
  std::cout << "ca_orchestrate_gui_smoke_test: OK\n";
  return EXIT_SUCCESS;
}
