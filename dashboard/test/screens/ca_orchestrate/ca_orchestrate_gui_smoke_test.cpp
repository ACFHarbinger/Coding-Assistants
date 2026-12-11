// Offscreen smoke test for the ca-orchestrate screen against a scripted CaTransport. A run:
// the form refuses a blank task, the event cursor starts before POST /ca/run, the roles are
// saved to the hub, the run's question opens Approvals and the answer goes to /ca/run/input,
// an ASK_AGENT authorization is approved with "APPROVED" and another denied with "DENIED", a
// cancel keeps the run live until the held POST answers. While an answer is out, approve,
// deny, submit and Send stay disabled and a second click sends nothing (control's input
// channel would hand it to the next question). A "now" events read that lands after the run's
// own one is dropped, so the run's first events are kept. Harness start/stop and llama.cpp
// forms check their input and send Rust's parameter names. The Remote tab says "not
// available from control yet" and disables its buttons while the P14/P15 routes answer 404,
// and drives every button once they answer with those lanes' shapes. Gates resolve their
// wake, gated sends resolve through /ca/roles/gate-approvals/resolve one at a time; OS tool
// proposals open their dialog, an unreadable one cannot be approved, approve
// (on the long transport) and reject send their routes. The form is kept in LayoutStore's
// file, never the user's config. Overseer refusals show in place, and every theme draws the
// tabs and dialogs.

#include <QApplication>
#include <QElapsedTimer>
#include <QPushButton>
#include <QScrollArea>
#include <QScrollBar>

#include <cstdlib>
#include <filesystem>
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
#include "ui/frame/layout_store.hpp"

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
    if (!hold_post.empty() && verb == "POST" && path == hold_post) {
      inner_.sent.push_back({verb, path, body});
      held_post_ = std::move(done);
      return;
    }
    if (hold_input && verb == "POST" && path == "/ca/run/input") {
      inner_.sent.push_back({verb, path, body});
      held_inputs_.push_back(std::move(done));
      return;
    }
    inner_.send(verb, path, body, std::move(done));
  }
  bool holding() const { return static_cast<bool>(held_); }
  // Holds POST /ca/run/input until release_input, as a slow control would.
  bool hold_input = false;
  size_t held_inputs() const { return held_inputs_.size(); }
  // Holds one POST to this path until release_post.
  std::string hold_post;
  void release_post(const CaReply& reply) {
    auto done = std::move(held_post_);
    held_post_ = nullptr;
    hold_post.clear();
    if (done) done(reply);
  }
  void release_input(const CaReply& reply) {
    auto list = std::move(held_inputs_);
    held_inputs_.clear();
    for (auto& done : list) done(reply);
  }
  void release(const CaReply& reply) {
    auto done = std::move(held_);
    held_ = nullptr;
    if (done) done(reply);
  }

 private:
  FakeTransport& inner_;
  CaReplyFn held_;
  std::vector<CaReplyFn> held_inputs_;
  CaReplyFn held_post_;
};

// Holds the "start from now" GET /ca/events reads (no cursor) so a test picks their order.
class HoldNow : public CaTransport {
 public:
  explicit HoldNow(CaTransport& inner) : inner_(inner) {}
  void send(const std::string& verb, const std::string& path, const std::string& body, CaReplyFn done) override {
    if (verb == "GET" && path == "/ca/events") {
      held.push_back(std::move(done));
      return;
    }
    inner_.send(verb, path, body, std::move(done));
  }
  std::vector<CaReplyFn> held;

 private:
  CaTransport& inner_;
};

// Records what goes over the long (no-timeout) transport, then forwards it.
class Recorder : public CaTransport {
 public:
  explicit Recorder(CaTransport& inner) : inner_(inner) {}
  void send(const std::string& verb, const std::string& path, const std::string& body, CaReplyFn done) override {
    paths.push_back(verb + " " + path.substr(0, path.find('?')));
    inner_.send(verb, path, body, std::move(done));
  }
  bool saw(const std::string& entry) const {
    for (const auto& p : paths) {
      if (p == entry) return true;
    }
    return false;
  }
  std::vector<std::string> paths;

 private:
  CaTransport& inner_;
};

int files_under(const std::filesystem::path& dir) {
  std::error_code ec;
  int n = 0;
  for (auto it = std::filesystem::recursive_directory_iterator(dir, ec);
       !ec && it != std::filesystem::recursive_directory_iterator(); it.increment(ec)) {
    if (it->is_regular_file()) ++n;
  }
  return n;
}

QPushButton* find_button(QWidget* root, const char* name, int index = 0) {
  const auto list = root->findChildren<QPushButton*>(QString::fromLatin1(name));
  return index < list.size() ? list[index] : nullptr;
}

const char* kGit = R"({\"kind\":\"os_tool\",\"cmdline\":[\"git\",\"commit\",\"-m\",\"ship it\",\"; rm -rf /\"],\"cwd\":\"/workspace/app\"})";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  // A bare QSettings would write under $XDG_CONFIG_HOME; point it at an empty temp dir and
  // check below that nothing lands there.
  std::string config_template = (std::filesystem::temp_directory_path() / "ca_orch_cfg_XXXXXX").string();
  const char* config_dir = mkdtemp(config_template.data());
  if (!config_dir) return EXIT_FAILURE;
  setenv("XDG_CONFIG_HOME", config_dir, 1);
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
  fake.reply("GET", "/ca/roles/gate-approvals?status=pending", 200,
             R"([{"id":"g1","subject":"Deploy","from_agent":"grok","to_agents":["claude","codex"],"is_task":true,
                  "is_wake":false,"body":"ship it","workspace_path":null,"task_id":null,"session_id":null,
                  "reason":"trial role needs a gate","status":"pending","created_at":"2026-12-11T09:00:00+00:00",
                  "resolved_at":null}])");
  fake.reply("POST", "/ca/roles/gate-approvals/resolve", 200,
             R"({"id":"g1","status":"approved","to_agents":["claude","codex"]})");
  fake.reply("POST", "/ca/harness/managed/start", 200,
             R"({"start":{"harness":"claude","pid":5,"status":"started","detail":"claude started"},"registration":{}})");
  fake.reply("POST", "/ca/llamacpp/launch", 200,
             R"({"sessionId":"harness-terminal:llamacpp:/w:orchestrate-8081","baseUrl":"http://127.0.0.1:8081"})");
  fake.route("GET", "/ca/endpoint/credential");
  fake.reply("GET", "/ca/endpoint/credential", 200, R"({"is_set":false})");

  fake.reply("POST", "/ca/roles", 200, R"({"id":"planner"})");
  fake.reply("POST", "/ca/roles/provider-defaults", 200, "null");
  Recorder long_transport(transport);
  CaOrchestrateScreen screen(nullptr, &transport, &long_transport);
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
  w->os_tool_dialog()->on_decide("bad", true);
  check(fake.count("POST", "/ca/os-tool/approve") == 1 && !w->os_tool_dialog()->error_label()->isHidden(),
        "an unreadable proposal is not approved even when asked for directly");
  w->os_tool_dialog()->on_decide("no-such-id", true);
  check(fake.count("POST", "/ca/os-tool/approve") == 1, "an unknown proposal is not approved");
  check(long_transport.saw("POST /ca/os-tool/approve"),
        "approve goes on the long transport (control answers after the command ran)");
  check(!long_transport.saw("POST /ca/audit/bad/quarantine") && !long_transport.saw("GET /ca/audit"),
        "short requests stay on the short transport");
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
  check(long_transport.saw("POST /ca/run"), "the held run goes on the long transport");
  check(fake.count("POST", "/ca/roles/provider-defaults") == 3, "each role's provider is made its default");
  {
    int upserts = 0;
    bool planner = false;
    for (const auto& sent : fake.sent) {
      if (sent.verb != "POST" || sent.path != "/ca/roles") continue;
      ++upserts;
      planner = planner || (sent.body.find("\"id\":\"planner\"") != std::string::npos &&
                            sent.body.find("\"displayName\":\"Planner\"") != std::string::npos &&
                            sent.body.find("\"canAllocateTasks\":true") != std::string::npos);
    }
    check(upserts == 3 && planner, "the run saves each role to the hub (savePersistedRoles)");
  }
  {
    const auto stored = rp::dashboard::common::LayoutStore::make_settings();
    check(stored->value("ca_orchestrate/work_dir").toString() == "/w" &&
            stored->value("ca_orchestrate/roles").toString().contains("Planner"),
          "the form is kept in LayoutStore's file");
  }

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
  check(approvals->gated_sends_table()->rowCount() == 1 &&
            approvals->gated_sends_table()->item(0, 1)->text() == "claude, codex" &&
            approvals->gated_sends_table()->item(0, 2)->text() == "task" &&
            approvals->gated_sends_table()->item(0, 3)->text() == "Deploy",
        "a gated send is listed (GET /ca/roles/gate-approvals?status=pending)");
  check(!approvals->send_approve_button()->isEnabled(), "no gated send is picked yet");
  approvals->answer_edit()->setPlainText("Postgres");
  transport.hold_input = true;
  approvals->submit_button()->click();
  approvals->submit_button()->click();
  check(transport.held_inputs() == 1 && fake.count("POST", "/ca/run/input") == 1,
        "a second submit while the first is out sends nothing");
  check(!approvals->submit_button()->isEnabled(), "submit is disabled while the answer is out");
  w->open_task_dialog();
  check(!w->task_dialog()->send_button()->isEnabled(), "the task dialog's Send is disabled while the answer is out");
  w->poll_events_now();
  pump(30);
  check(!approvals->submit_button()->isEnabled() && !w->task_dialog()->send_button()->isEnabled(),
        "a later event does not re-enable the buttons while the answer is out");
  transport.hold_input = false;
  transport.release_input(CaReply{200, "null", {}});
  w->task_dialog()->hide();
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

  approvals->gated_sends_table()->selectRow(0);
  check(approvals->send_approve_button()->isEnabled() && approvals->send_reject_button()->isEnabled(),
        "a picked gated send can be approved or rejected");
  transport.hold_post = "/ca/roles/gate-approvals/resolve";
  approvals->send_approve_button()->click();
  approvals->send_approve_button()->click();
  check(fake.count("POST", "/ca/roles/gate-approvals/resolve") == 1 && !approvals->send_approve_button()->isEnabled() &&
            !approvals->gate_approve_button()->isEnabled(),
        "one decision at a time: the buttons are off while it is out");
  {
    // The decision lands; the reloaded list is held, and the buttons wait for it.
    const size_t lists = fake.count("GET", "/ca/roles/gate-approvals");
    fake.deferred = true;
    transport.release_post(CaReply{200, R"({"id":"g1","status":"approved"})", {}});
    check(fake.count("GET", "/ca/roles/gate-approvals") == lists + 1 && !approvals->send_approve_button()->isEnabled(),
          "after the decision lands the list reloads, and the buttons wait for it");
    fake.flush();
    fake.deferred = false;
  }
  check(approvals->send_approve_button()->isEnabled() == !approvals->gated_sends_table()->selectedItems().isEmpty(),
        "the reloaded list gives the buttons back");
  {
    const auto* resolved = fake.last("POST", "/ca/roles/gate-approvals/resolve");
    check(resolved && field(resolved->body, "id") == "g1" && field(resolved->body, "approve") == "true",
          "approving a gated send sends {id, approve:true}");
  }
  fake.reply("POST", "/ca/roles/gate-approvals/resolve", 403, R"({"error": "overseer role required"})");
  approvals->gated_sends_table()->selectRow(0);
  approvals->send_reject_button()->click();
  check(field(fake.last("POST", "/ca/roles/gate-approvals/resolve")->body, "approve") == "false" &&
            approvals->note_label()->text().contains("overseer role"),
        "rejecting sends approve:false; a 403 says the overseer role is needed");
  check(approvals->send_reject_button()->isEnabled(), "after a refusal the decision can be made again");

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
  {
    const size_t before = fake.count("POST", "/ca/run/input");
    transport.hold_input = true;
    approvals->approve_button()->click();
    approvals->approve_button()->click();
    approvals->deny_button()->click();
    check(fake.count("POST", "/ca/run/input") == before + 1 && transport.held_inputs() == 1,
          "approve twice (or approve then deny) while the answer is out sends one answer");
    check(!approvals->approve_button()->isEnabled() && !approvals->deny_button()->isEnabled(),
          "approve and deny are disabled while the answer is out");
    transport.release_input(CaReply{500, R"({"error":"input channel closed"})", {}});
    check(approvals->approve_button()->isEnabled() && approvals->deny_button()->isEnabled() &&
              approvals->note_label()->text().contains("input channel closed"),
          "a failed answer gives the buttons back and says why");
    transport.hold_input = false;
  }
  approvals->approve_button()->click();
  check(field(fake.last("POST", "/ca/run/input")->body, "input") == "APPROVED", "approve answers APPROVED");

  fake.reply("GET", "/ca/events?after=8&wait=20&boot=b1", 200, R"({"boot":"b1","next":9,"events":[
      {"seq":9,"topic":"agent-event","payload":{"source":"System","event_type":"authorization",
       "content":"{\"question\":\"Drop the old table?\",\"role\":\"Reviewer\"}"},"at":"d"}]})");
  fake.reply("GET", "/ca/events?after=9&wait=20&boot=b1", 200, R"({"boot":"b1","events":[],"next":9})");
  w->poll_events_now();
  pump(30);
  check(approvals->question_label()->text().contains("Drop the old table?") && approvals->deny_button()->isVisible(),
        "a second authorization is offered");
  const size_t inputs = fake.count("POST", "/ca/run/input");
  approvals->deny_button()->click();
  const auto* denied = fake.last("POST", "/ca/run/input");
  check(fake.count("POST", "/ca/run/input") == inputs + 1 && denied && field(denied->body, "input") == "DENIED" &&
            field(denied->body, "task_id") == "dash-1000-1",
        "deny answers DENIED to the run");
  check(w->run().prompt().kind == Prompt::Kind::kNone, "a denied authorization clears the prompt");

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
  fake.reply("POST", "/ca/harness/managed/stop", 200, R"({"harness":"claude","killed_pids":[5],"detail":"stopped pid 5"})");
  w->harness_stop_button()->click();
  const auto* stop = fake.last("POST", "/ca/harness/managed/stop");
  check(stop && field(stop->body, "harness") == "claude" && field(stop->body, "workspace") == "/w" &&
            stop->body.find("disk_session_id") == std::string::npos,
        "Stop managed sends {harness, workspace}");
  check(w->harness_note()->text() == "stopped pid 5", "the stop detail is shown");
  w->work_dir_edit()->setText("rel");
  w->harness_stop_button()->click();
  check(fake.count("POST", "/ca/harness/managed/stop") == 1 && w->harness_note()->text().contains("absolute"),
        "stop needs an absolute workspace");
  w->work_dir_edit()->setText("/w");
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

  // ---- Remote tab: P14/P15 routes not merged yet answer 404
  w->select_tab("remote");
  pump(20);
  check(w->listeners_note()->text() == "Listener status is not available from control yet",
        "listeners: not available from control yet");
  check(!w->tcp_button()->isEnabled() && !w->a2a_button()->isEnabled(), "no listener toggle without the route");
  check(w->tcp_status()->text() == "Status unknown" && w->a2a_status_label()->text() == "Status unknown",
        "an unknown listener state is not shown as stopped");
  check(w->remote_note("telegram")->text() == "The Telegram remote is not available from control yet" &&
            w->remote_note("discord")->text() == "The Discord remote is not available from control yet",
        "remote: not available from control yet");
  for (const char* platform : {"telegram", "discord"}) {
    check(!w->remote_pair(platform)->isEnabled() && !w->remote_unbind(platform)->isEnabled() &&
              !w->remote_toggle(platform)->isEnabled(),
          std::string(platform) + ": no remote buttons without the route");
  }
  check(fake.count("GET", "/ca/remote/telegram/status") == 1, "status is read from /ca/remote/<platform>/status");
  check(w->endpoint_note()->text() == "The endpoint link is not available from control yet" &&
            !w->endpoint_connect_button()->isEnabled() && !w->endpoint_disconnect_button()->isEnabled() &&
            !w->endpoint_check_button()->isEnabled(),
        "endpoint link: not available, and its buttons are disabled");
  w->endpoint_edit()->setText("http://127.0.0.1:8080/v1");
  emit w->endpoint_edit()->editingFinished();
  check(w->key_status()->text() == "No API key saved", "the credential route exists and answers");

  // A status read that fails after a good one goes back to unknown.
  fake.reply("GET", "/ca/listeners", 200,
             R"({"tcp":{"running":false,"address":null,"bind":null,"connections":0,"running_tasks":[]},
                 "a2a":{"running":false,"address":null}})");
  w->refresh_remote();
  check(w->tcp_status()->text() == "Server not started" && w->tcp_button()->isEnabled(), "a known stopped listener");
  fake.reply("GET", "/ca/listeners", 500, R"({"error":"boom"})");
  w->refresh_remote();
  check(w->tcp_status()->text() == "Status unknown" && !w->tcp_button()->isEnabled(),
        "a failed status read is unknown, not stopped");

  // The routes as P14 and P15 answer them.
  fake.reply("GET", "/ca/listeners", 200,
             R"({"tcp":{"running":true,"address":"192.168.1.4:5555","bind":"0.0.0.0:5555","connections":1,
                 "running_tasks":[]},"a2a":{"running":false,"address":null}})");
  fake.reply("GET", "/ca/listeners/ip", 200, R"("192.168.1.4")");
  fake.reply("POST", "/ca/listeners/tcp/stop", 200, "null");
  fake.reply("POST", "/ca/listeners/a2a/start", 200, R"("127.0.0.1:41241")");
  fake.reply("POST", "/ca/listeners/a2a/stop", 200, "null");
  fake.reply("GET", "/ca/endpoint/health", 400, R"({"error":"endpoint must be a string"})");
  fake.reply("POST", "/ca/endpoint/connect", 200,
             R"({"endpoint":"http://127.0.0.1:8080/v1","state":"connected","owns_process":false})");
  fake.reply("POST", "/ca/endpoint/disconnect", 200,
             R"({"endpoint":"http://127.0.0.1:8080/v1","state":"disconnected","owns_process":false})");
  fake.reply("GET", "/ca/remote/telegram/status", 200,
             R"({"token":"set","bound":[{"user_id":7,"chat_id":70,"username":"cross","bound_at":"2026-12-11T09:00:00+00:00"}],
                 "running":false,"started_at":null,"stopped_at":null,"error":null})");
  fake.reply("GET", "/ca/remote/discord/status", 200,
             R"({"token":"set","bound":[{"user_id":"9007199254740993","channel_id":"1180000000000000001",
                 "username":"cross","bound_at":"2026-12-11T09:00:00+00:00"},
                {"user_id":"18446744073709551615","channel_id":"18446744073709551615","username":"max",
                 "bound_at":"2026-12-11T09:00:00+00:00"}],
                 "running":true,"started_at":"2026-12-11T09:00:00+00:00","stopped_at":null,"error":null})");
  fake.reply("POST", "/ca/remote/telegram/pair", 200, R"({"code":"ABC123"})");
  fake.reply("POST", "/ca/remote/discord/pair", 200, R"({"code":"DEF456","channel":"1180000000000000001"})");
  fake.reply("POST", "/ca/remote/telegram/unbind", 200, R"({"removed":1})");
  fake.reply("POST", "/ca/remote/discord/unbind", 200, R"({"removed":1})");
  fake.reply("POST", "/ca/remote/telegram/start", 200,
             R"({"token":"set","bound":[],"running":true,"started_at":"s","stopped_at":null,"error":null})");
  fake.reply("POST", "/ca/remote/discord/stop", 200,
             R"({"token":"set","bound":[],"running":false,"started_at":"s","stopped_at":"t","error":null})");
  w->refresh_remote();
  check(w->tcp_status()->text() == "Server listening on 192.168.1.4:5555 (1 connected)" &&
            w->tcp_button()->text() == "Stop server" && w->tcp_button()->isEnabled(),
        "a running TCP listener can be stopped");
  check(w->server_ip_label()->text() == "LAN 192.168.1.4", "the LAN address comes from /ca/listeners/ip");
  check(w->endpoint_connect_button()->isEnabled() && w->endpoint_check_button()->isEnabled() &&
            w->endpoint_note()->isHidden(),
        "the endpoint route answers (400 for the bare probe), so its buttons come back");
  check(w->remote_table("telegram")->rowCount() == 1 && w->remote_table("telegram")->item(0, 1)->text() == "70",
        "telegram bound users listed");
  check(w->remote_table("discord")->item(0, 0)->text() == "9007199254740993" &&
            w->remote_table("discord")->item(0, 1)->text() == "1180000000000000001",
        "discord ids keep every digit");
  check(w->remote_table("discord")->rowCount() == 2 &&
            w->remote_table("discord")->item(1, 0)->text() == "18446744073709551615" &&
            w->remote_table("discord")->item(1, 1)->text() == "18446744073709551615",
        "a 20-digit discord id (u64 max) keeps every digit");
  check(w->remote_toggle("telegram")->text() == "Start bot" && w->remote_toggle("discord")->text() == "Stop bot" &&
            w->remote_runner("discord")->text().startsWith("Bot running since"),
        "the runner state is shown");

  w->tcp_button()->click();
  check(fake.count("POST", "/ca/listeners/tcp/stop") == 1, "stop goes to /ca/listeners/tcp/stop");
  w->a2a_port_edit()->setText("abc");
  w->a2a_button()->click();
  check(fake.count("POST", "/ca/listeners/a2a/start") == 0 && w->listeners_note()->text().contains("A2A port"),
        "a bad A2A port is refused before it is sent");
  w->a2a_port_edit()->setText("41241");
  w->a2a_button()->click();
  const auto* a2a_start = fake.last("POST", "/ca/listeners/a2a/start");
  check(a2a_start && a2a_start->body.find("\"port\":41241") != std::string::npos &&
            a2a_start->body.find("\"bind\":null") != std::string::npos,
        "A2A start sends {bind, port}");
  fake.reply("GET", "/ca/listeners", 200,
             R"({"tcp":{"running":false,"address":null,"bind":null,"connections":0,"running_tasks":[]},
                 "a2a":{"running":true,"address":"127.0.0.1:41241"}})");
  w->refresh_remote();
  check(w->a2a_button()->text() == "Stop A2A" && w->a2a_status_label()->text() == "Server listening on 127.0.0.1:41241",
        "a running A2A listener");
  w->a2a_button()->click();
  check(fake.count("POST", "/ca/listeners/a2a/stop") == 1, "A2A stop goes to /ca/listeners/a2a/stop");
  fake.reply("POST", "/ca/listeners/a2a/start", 409, R"({"error":"A2A is disabled"})");
  fake.reply("GET", "/ca/listeners", 200,
             R"({"tcp":{"running":false,"address":null,"bind":null,"connections":0,"running_tasks":[]},
                 "a2a":{"running":false,"address":null}})");
  w->refresh_remote();
  w->a2a_button()->click();
  check(w->listeners_note()->text().contains("A2A is disabled"), "a disabled A2A says why");

  fake.reply("GET", "/ca/endpoint/health?endpoint=http%3A%2F%2F127.0.0.1%3A8080%2Fv1&endpoint_state=connected", 200,
             R"({"kind":"unreachable","status":null,"message":"connection refused"})");
  w->endpoint_check_button()->click();
  check(fake.last("GET", "/ca/endpoint/health?") &&
            fake.last("GET", "/ca/endpoint/health?")->path.find("endpoint_state=connected") != std::string::npos &&
            w->endpoint_note()->text() == "connection refused",
        "Check before Connect still probes the address (EndpointLinkField asks as connected)");
  w->endpoint_connect_button()->click();
  const auto* connect = fake.last("POST", "/ca/endpoint/connect");
  check(connect && field(connect->body, "endpoint") == "http://127.0.0.1:8080/v1", "connect sends {endpoint}");
  fake.reply("GET", "/ca/endpoint/health?endpoint=http%3A%2F%2F127.0.0.1%3A8080%2Fv1&endpoint_state=connected", 200,
             R"({"kind":"reachable","status":200,"message":"ok"})");
  w->endpoint_check_button()->click();
  check(w->endpoint_note()->text() == "ok", "a connected endpoint is checked");
  w->endpoint_disconnect_button()->click();
  check(fake.count("POST", "/ca/endpoint/disconnect") == 1 &&
            field(fake.last("POST", "/ca/endpoint/disconnect")->body, "endpoint") == "http://127.0.0.1:8080/v1",
        "disconnect sends {endpoint} to /ca/endpoint/disconnect");
  const size_t checks = fake.count("GET", "/ca/endpoint/health?");
  w->endpoint_check_button()->click();
  check(fake.count("GET", "/ca/endpoint/health?") == checks + 1 && w->endpoint_note()->text() == "ok",
        "after Disconnect, Check still probes as connected");

  w->remote_pair("telegram")->click();
  check(fake.last("POST", "/ca/remote/telegram/pair")->body == "{}" &&
            w->remote_note("telegram")->text() == "pairing code ABC123 (10 minutes). DM the bot: /start ABC123",
        "pairing prints the CLI's instruction");
  w->discord_channel_edit()->clear();
  w->remote_pair("discord")->click();
  check(fake.count("POST", "/ca/remote/discord/pair") == 0 &&
            w->remote_note("discord")->text().startsWith("Give the Discord channel id"),
        "discord pairing needs a channel and sends nothing without one");
  w->discord_channel_edit()->setText("1180000000000000001");
  w->remote_pair("discord")->click();
  check(fake.last("POST", "/ca/remote/discord/pair") &&
            fake.last("POST", "/ca/remote/discord/pair")->body == R"({"channel":"1180000000000000001"})" &&
            w->remote_note("discord")->text().contains("In channel 1180000000000000001, post: /start DEF456"),
        "discord pairs in the channel, sent as a string");
  w->remote_table("discord")->selectRow(0);
  w->remote_unbind("discord")->click();
  check(fake.last("POST", "/ca/remote/discord/unbind") &&
            fake.last("POST", "/ca/remote/discord/unbind")->body == R"({"user_id":"9007199254740993"})",
        "discord unbinds the selected user by string id");
  w->remote_table("discord")->selectRow(1);
  w->remote_unbind("discord")->click();
  check(fake.last("POST", "/ca/remote/discord/unbind")->body == R"({"user_id":"18446744073709551615"})",
        "a 20-digit discord id is unbound with every digit");
  w->discord_channel_edit()->setText("18446744073709551615");
  w->remote_pair("discord")->click();
  check(fake.last("POST", "/ca/remote/discord/pair")->body == R"({"channel":"18446744073709551615"})",
        "a 20-digit channel id pairs");
  w->remote_table("telegram")->selectRow(0);
  w->remote_unbind("telegram")->click();
  check(fake.last("POST", "/ca/remote/telegram/unbind") &&
            fake.last("POST", "/ca/remote/telegram/unbind")->body == R"({"user_id":7})",
        "telegram unbinds the selected user by number");
  w->remote_toggle("telegram")->click();
  check(fake.count("POST", "/ca/remote/telegram/start") == 1, "Start bot starts the control-owned runner");
  w->remote_toggle("discord")->click();
  check(fake.count("POST", "/ca/remote/discord/stop") == 1, "Stop bot stops it");

  // A status read that fails after a good one leaves the remote unknown: no Pair either.
  check(w->remote_pair("telegram")->isEnabled(), "pair is on after a good status read");
  fake.reply("GET", "/ca/remote/telegram/status", 500, R"({"error":"boom"})");
  w->refresh_remote();
  check(!w->remote_pair("telegram")->isEnabled() && !w->remote_unbind("telegram")->isEnabled() &&
            !w->remote_toggle("telegram")->isEnabled() && w->remote_note("telegram")->text().contains("boom"),
        "a 500 status read disables Pair, Unbind and the toggle");
  fake.reply("GET", "/ca/remote/telegram/status", 200, "[]");
  w->refresh_remote();
  check(!w->remote_pair("telegram")->isEnabled() && w->remote_table("telegram")->rowCount() == 0 &&
            w->remote_note("telegram")->text() == "The Telegram remote: the reply is not a JSON object",
        "a status reply that is not an object disables Pair and clears the list");
  fake.reply("GET", "/ca/remote/telegram/status", 200,
             R"({"token":"set","bound":[],"running":false,"started_at":null,"stopped_at":null,"error":null})");
  w->refresh_remote();
  check(w->remote_pair("telegram")->isEnabled() && w->remote_toggle("telegram")->isEnabled(),
        "a good read gives the buttons back");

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

  // ---- a short Approvals dialog scrolls; its cards keep their height
  {
    ApprovalDialog* small = w->approval_dialog();
    w->open_approval_dialog();
    small->resize(900, 480);
    pump(50);
    auto* scroll = small->findChild<QScrollArea*>("caApprovalScroll");
    check(scroll && scroll->verticalScrollBar()->maximum() > 0, "a short Approvals dialog scrolls");
    check(small->gates_table()->height() >= 130 && small->gated_sends_table()->height() >= 110 &&
              small->oversight_table()->height() >= 100,
          "the cards are not squeezed below their tables' minimum heights");
    small->hide();
    small->resize(900, 820);
  }

  // ---- a "now" events read that lands after the run's own one is dropped
  {
    FakeTransport fake2;
    HoldRun run2(fake2);
    HoldNow now2(run2);
    fake2.reply("GET", "/ca/events?after=5&wait=20&boot=b2", 200, R"({"boot":"b2","next":8,"events":[
        {"seq":6,"topic":"task-lifecycle","payload":{"task_id":"dash-2000-1","status":"started","detail":null},"at":"a"},
        {"seq":7,"topic":"agent-event","payload":{"source":"Planner","event_type":"plan","content":"step one"},"at":"b"},
        {"seq":8,"topic":"agent-event","payload":{"source":"Coder","event_type":"code","content":"done"},"at":"c"}]})");
    fake2.reply("GET", "/ca/events?after=8&wait=20&boot=b2", 200, R"({"boot":"b2","events":[],"next":8})");
    CaOrchestrateScreen screen2(nullptr, &now2, &now2);
    CaOrchestrateWidget* w2 = screen2.orchestrate_widget();
    w2->set_clock([] { return int64_t{2000}; });
    screen2.on_activated({"ca-orchestrate", {}});
    pump(20);
    check(now2.held.size() == 1, "activation asks where now is");
    w2->work_dir_edit()->setText("/w");
    w2->task_edit()->setPlainText("Race");
    w2->run_button()->click();
    check(now2.held.size() == 2 && fake2.count("POST", "/ca/run") == 0, "the run asks where now is before it posts");
    auto run_now = std::move(now2.held[1]);
    auto activation_now = std::move(now2.held[0]);
    now2.held.clear();
    run_now(CaReply{200, R"({"boot":"b2","events":[],"next":5})", {}});
    check(run2.holding() && w2->cursor().next == 5, "the run posts once its cursor is set");
    // Control answered the activation read after the run had published seqs 6..8.
    activation_now(CaReply{200, R"({"boot":"b2","events":[],"next":8})", {}});
    check(w2->cursor().next == 5, "the late activation read does not move the cursor past the run's events");
    pump(60);
    check(fake2.count("GET", "/ca/events?after=5") >= 1, "the next read starts from the run's cursor");
    bool saw_first = false;
    for (const auto& line : w2->run().log()) saw_first = saw_first || line.seq == 7;
    check(saw_first && w2->cursor().next == 8, "the run's first events are kept");
    run2.release(CaReply{200, R"("done")", {}});
    screen2.on_deactivated();
  }

  check(files_under(config_dir) == 0, "nothing is written under the user's config dir");
  std::filesystem::remove_all(config_dir);

  if (g_failures > 0) {
    std::cerr << g_failures << " failure(s)\n";
    return EXIT_FAILURE;
  }
  std::cout << "ca_orchestrate_gui_smoke_test: OK\n";
  return EXIT_SUCCESS;
}
