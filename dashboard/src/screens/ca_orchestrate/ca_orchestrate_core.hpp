#pragma once

// Qt-free core of the "ca-orchestrate" screen (plan §5, lane S3; React Orchestrate ->
// Setup & Config). The run form and its POST /ca/run body (ConfigPanel, ModelSelect,
// rolesConfig.ts), the /ca/events cursor, one run's state (the TaskTab dialog and the
// ApprovalPanel prompts), harness sessions (HarnessReadinessPanel) and the llama.cpp jobs.
//
// Routes (control/src/agents/routes): POST /ca/run, /ca/run/cancel, /ca/run/input;
// GET /ca/events; GET /ca/models; GET /ca/harness/sessions, POST /ca/harness/managed/start,
// /ca/harness/managed/stop; POST /ca/llamacpp/launch, GET /ca/llamacpp/jobs,
// POST /ca/llamacpp/stop.

#include <cstdint>
#include <deque>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_orchestrate {

using ca_overview_ops::CaReply;
using ca_overview_ops::Tone;

inline constexpr const char* kScreenId = "ca-orchestrate";

// ---- The run form ----------------------------------------------------------------------

// One role of AgentConfig.roles (types.ts RoleConfig + ModelConfig). Empty optional files
// and an empty endpoint go out as null.
struct RoleDraft {
  std::string name;
  std::string provider;
  std::string model;
  std::string endpoint;
  std::string endpoint_state = "connected";  // "connected" or "disconnected"
  std::string prompt_file;
  std::string rule_file;
  std::string workflow_file;
  std::string skill_file;
};

// rolesConfig.ts DEFAULT_ROLES: Planner, Developer, Reviewer.
std::vector<RoleDraft> default_roles();
// hubState.ts PROVIDERS, in React's order: (id, label).
const std::vector<std::pair<std::string, std::string>>& providers();
// rolesConfig.ts defaultMcpConfig(workDir), the same text JSON.stringify(..., 2) gives.
std::string default_mcp_config(const std::string& work_dir);

// Roles kept between sessions (React keeps them in localStorage "ca.orchestrateRoles").
std::string roles_to_json(const std::vector<RoleDraft>& roles);
// Falls back to default_roles() for anything but a non-empty array of roles, as React does.
std::vector<RoleDraft> roles_from_json(const std::string& text);

// savePersistedRoles: the hub role a form role is saved as. POST /ca/roles {args:
// UpsertRoleArgs} and POST /ca/roles/provider-defaults {role_id, provider}.
inline constexpr const char* kRolesPath = "/ca/roles";
inline constexpr const char* kRoleProviderDefaultsPath = "/ca/roles/provider-defaults";
// name.toLowerCase().replace(/[^a-z0-9_-]/g, "-"): one "-" per UTF-16 unit replaced.
std::string role_id_for(const std::string& name);
std::string role_upsert_body(const RoleDraft& role);
std::string role_provider_default_body(const RoleDraft& role);

struct RunForm {
  std::vector<RoleDraft> roles;
  std::string work_dir;
  std::string mcp_config;
  std::string task;
};

// What stops the form before it is sent ("" when it may go). Control checks the rest.
std::string check_run_form(const RunForm& form);
// POST /ca/run {config: AgentConfig, task, task_id}.
std::string run_body(const RunForm& form, const std::string& task_id);
// task_state.py next_task_id's form with a dashboard prefix: "dash-<millis>-<serial>".
std::string make_task_id(int64_t epoch_ms, int serial);
// [A-Za-z0-9_-]+, as control's is_valid_task_id.
bool is_valid_task_id(const std::string& id);

std::string cancel_body(const std::string& task_id);
std::string input_body(const std::string& task_id, const std::string& text);
// What the orchestrator compares an ASK_AGENT answer with (orchestrator.rs: "APPROVED").
inline constexpr const char* kApproved = "APPROVED";
inline constexpr const char* kDenied = "DENIED";

// GET /ca/models: {provider: [model, ...]}. Non-string models are skipped.
std::map<std::string, std::vector<std::string>> parse_models(const std::string& body);

// ---- /ca/events ------------------------------------------------------------------------

// The cursor of control/README.md "Events". `next` < 0 means not started: the first read
// has no `after` and only learns where "now" is.
struct EventCursor {
  std::string boot;
  int64_t next = -1;
};

struct BusEvent {
  int64_t seq = 0;
  std::string topic;
  json_util::JsonValue payload;
  std::string at;
};

enum class PollOutcome {
  kEvents,  // the cursor moved (maybe with no events)
  kReset,   // 410 or a new boot: the cursor now starts at `latest`; reload what is shown
  kError,   // no reply or an error: keep the cursor and try again later
};

struct PollResult {
  PollOutcome outcome = PollOutcome::kError;
  std::vector<BusEvent> events;
  std::string error;
};

// "/ca/events" before the cursor starts, else "/ca/events?after=N&wait=W&boot=B".
std::string events_path(const EventCursor& cursor, int wait_seconds);
PollResult apply_events_reply(EventCursor& cursor, const CaReply& reply);

// ---- One run (the TaskTab dialog and ApprovalPanel's prompts) ----------------------------

enum class RunPhase { kIdle, kRunning, kCancelling, kFinished, kFailed, kCancelled };
std::string phase_label(RunPhase phase);
Tone phase_tone(RunPhase phase);

struct LogLine {
  int64_t seq = 0;
  std::string source;
  std::string event_type;
  std::string content;
};

// What the run waits for: an ASK_USER question, or the authorization of an ASK_AGENT turn
// (orchestrator.py emits {role, question} as the "authorization" event's content).
struct Prompt {
  enum class Kind { kNone, kQuestion, kAuthorization };
  Kind kind = Kind::kNone;
  std::string source;
  std::string role;
  std::string question;
};

// One task started from this screen. agent-event carries no task id (types.rs AgentEvent),
// so agent events count as this run's only while it is live, as the Tauri window had it.
// task-lifecycle events carry one and are matched exactly.
class RunSession {
 public:
  static constexpr size_t kMaxLog = 500;

  void begin(const std::string& task_id, const std::string& task);
  bool live() const { return phase_ == RunPhase::kRunning || phase_ == RunPhase::kCancelling; }

  void on_event(const BusEvent& event);
  // The POST /ca/run reply: 200 {task_id, result} ends it, any other reply fails it.
  void on_run_reply(const CaReply& reply);
  // POST /ca/run/cancel went out (a cancel does not wake a task waiting for input).
  void on_cancel_sent();
  // POST /ca/run/input was accepted: the prompt is answered.
  void on_input_sent();

  RunPhase phase() const { return phase_; }
  const std::string& task_id() const { return task_id_; }
  const std::string& task() const { return task_; }
  const std::string& result() const { return result_; }
  const std::string& error() const { return error_; }
  const std::deque<LogLine>& log() const { return log_; }
  const Prompt& prompt() const { return prompt_; }
  // Counts events this session accepted, so a view redraws only on change.
  int revision() const { return revision_; }

 private:
  void add_log(int64_t seq, const std::string& source, const std::string& type,
               const std::string& content);
  void finish(RunPhase phase);

  RunPhase phase_ = RunPhase::kIdle;
  std::string task_id_;
  std::string task_;
  std::string result_;
  std::string error_;
  std::deque<LogLine> log_;
  Prompt prompt_;
  int revision_ = 0;
};

// The other runs control reports on task-lifecycle (TCP StartTask, another window), so the
// screen can list them: started adds, finished/failed remove. Cancelled keeps the id: the
// task may still wait for its next input.
class LiveTasks {
 public:
  void on_event(const BusEvent& event);
  void clear() { ids_.clear(); }
  const std::vector<std::string>& ids() const { return ids_; }

 private:
  std::vector<std::string> ids_;
};

// ---- Harness sessions (HarnessReadinessPanel) ------------------------------------------

struct HarnessSession {
  std::string harness;
  std::string workspace;
  std::string disk_session_id;
  std::string mode;
  std::string state;
  std::string registered_at;
  std::optional<int64_t> managed_pid;
  std::optional<bool> pid_alive;
};

bool parse_harness_sessions(const std::string& body, std::vector<HarnessSession>& out,
                            std::string* error = nullptr);
// The rows of one workspace (all rows when it is empty), as React filters them.
std::vector<HarnessSession> sessions_for(const std::vector<HarnessSession>& rows,
                                         const std::string& workspace);
// HarnessReadinessPanel PROVIDERS: grok, chat, claude, gemini, muse, cursor, qwen, kimi.
const std::vector<std::string>& managed_harnesses();
// React's startManaged refusals ("" when the start may go): an absolute workspace, no Grok,
// and a real disk session id for every harness that does not mint its own.
std::string check_managed_start(const std::string& harness, const std::string& workspace,
                                const std::string& disk_id);
// {harness, workspace, disk_session_id, prompt}; a blank id becomes "channel" for Claude
// and "new-session" for the rest, as React sends.
std::string managed_start_body(const std::string& harness, const std::string& workspace,
                               const std::string& disk_id);
std::string managed_stop_body(const std::string& harness, const std::string& workspace);

struct HarnessOutcome {
  bool started = false;  // start: start.status == "started"
  std::string detail;
};
// StartManagedHarnessOutcome {start: {status, detail}} or StopManagedOutcome {detail}.
HarnessOutcome parse_start_outcome(const std::string& body);
HarnessOutcome parse_stop_outcome(const std::string& body);

// ---- llama.cpp jobs --------------------------------------------------------------------

struct LlamaJob {
  std::string session_id;
  std::string base_url;
  std::optional<int64_t> pid;
  bool running = false;
  std::optional<int64_t> exit_code;
  std::string log;
};

bool parse_llama_jobs(const std::string& body, std::vector<LlamaJob>& out,
                      std::string* error = nullptr);
// A port from the form: 1..65535, digits only.
std::optional<int> parse_port(const std::string& text);
std::string llama_stop_body(const std::string& session_id);
// The last `lines` lines of a job log.
std::string log_tail(const std::string& log, int lines);

}  // namespace rp::dashboard::ca_orchestrate
