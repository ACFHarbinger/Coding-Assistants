#pragma once

// The terminal grid's state and actions, ported from React's useTerminalGridSessions.ts and
// GridLayoutMenu.tsx. Qt-free: it talks to CA control through the CA screens' CaTransport
// seam (screens/ca_overview/ca_common.hpp) and starts PTYs through PtyBackend, so tests run
// it against a fake control and a real /bin/sh.
//
// Routes:
//   GET    /ca/terminal-layouts                     list (summaries)
//   POST   /ca/terminal-layouts                     save {name, layout, canvas}
//   GET    /ca/terminal-layouts/layout?name=        load
//   DELETE /ca/terminal-layouts/layout?name=        delete
//   POST   /ca/terminal-layouts/export              {path, layout, canvas}      (overseer)
//   POST   /ca/terminal-layouts/import              {path}                      (overseer)
//   POST   /ca/harness/relaunch/embedded            {harness, workspace, instance_key, cwd?}
//          -> the PTY launch (program, args, cwd, rows, cols); the dashboard spawns it
//   POST   /ca/harness/sessions/embedded            {pane_id, pid, harness, workspace} -> {id}
//   DELETE /ca/harness/sessions/embedded?id=        {id} -> {}
//          Presence (plan §3), through ControlPresenceRegistrar below; the screen installs it.
//          The model's own default registers nothing (as Rust's embedded panes never did).
//   POST   /ca/llamacpp/launch                      Rust's launch_llamacpp_server parameters
//          (lane P11 part 2; a 404 shows "not available from control yet")
//   POST   /ca/harness/web/start                    {harness, workspace} -> {url, port, pid, detail}
//   GET    /ca/harness/web/status?harness=&workspace=
//   POST   /ca/harness/web/stop                     {harness, workspace}

#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "browser_policy.hpp"
#include "grid_layout.hpp"
#include "pty_session.hpp"
#include "screens/ca_overview/ca_common.hpp"
#include "web_harness.hpp"

namespace rp::dashboard::ca_terminals {

using ca_overview_ops::CaReply;
using ca_overview_ops::CaTransport;

// Where the grid starts its PTYs. The Qt side adds the read notifiers; tests use PtySessions.
class PtyBackend {
 public:
  virtual ~PtyBackend() = default;
  virtual SpawnResult spawn(const std::string& session_id, const SpawnSpec& spec) = 0;
  virtual void kill(const std::string& session_id) = 0;
};

// One row of GET /ca/terminal-layouts (Tauri's camelCase).
struct LayoutSummary {
  std::string name;
  std::string saved_at;
  int pane_count = 0;
};

// GET /ca/terminal-layouts/layout and the import reply (TerminalGridLayoutFile).
struct LayoutFile {
  std::string name;
  std::string saved_at;
  std::optional<CanvasSize> canvas;
  NodePtr layout;  // nullptr when the tree is invalid
};

// hub_relaunch_harness_embedded's reply plus the PTY launch.
struct EmbeddedLaunch {
  std::string harness;
  std::string session_id;
  std::string detail;
  std::optional<std::string> resumed_session_id;
  std::string program;
  std::vector<std::string> args;
  std::string cwd;
  int rows = 24;
  int cols = 80;
};

// ---- request bodies and reply parsers ----------------------------------------
std::string layouts_path();
std::string layout_path(const std::string& name);  // ?name=<percent-encoded>
std::string save_layout_body(const std::string& name, const NodePtr& layout,
                             const std::optional<CanvasSize>& canvas);
std::string export_layout_body(const std::string& path, const NodePtr& layout,
                               const std::optional<CanvasSize>& canvas);
std::string import_layout_body(const std::string& path);
std::optional<std::vector<LayoutSummary>> parse_layout_summaries(const std::string& body);
std::optional<LayoutFile> parse_layout_file(const std::string& body);
std::string relaunch_body(const std::string& harness, const std::string& workspace,
                          const std::string& instance_key, const std::optional<std::string>& cwd);
std::optional<EmbeddedLaunch> parse_embedded_launch(const std::string& body);
std::string llamacpp_launch_body(const std::string& session_id, const std::string& model_path,
                                 int port, const std::string& workspace);
// {sessionId|session_id, baseUrl|base_url}
std::optional<std::pair<std::string, std::string>> parse_llamacpp_launch(const std::string& body);

// "Layout file '<p>' not found" for a control error, or describe_failure() for no reply, a 403
// and a missing route. `what` names the action for the latter.
std::string reply_failure(const CaReply& reply, const std::string& what);

bool is_absolute_path(const std::string& path);

// Harnesses whose presence comes from a registration row (presence.rs's pid-backed fields).
bool registers_presence(const std::string& harness);

// An embedded pane whose process would count for workspace presence.
struct EmbeddedPane {
  std::string leaf_id;
  std::string harness;
  std::string workspace;
  std::string session_id;       // the dashboard's PTY session id
  std::string disk_session_id;  // relaunch's resumedSessionId, else session_id
  long pid = -1;
};

// Where embedded panes are registered for workspace presence. POST /ca/harness/sessions/managed
// does not fit (control's managed start and stop kill that pid), nor POST /ca/harness/sessions
// (its observed row counts as present for ever). ControlPresenceRegistrar uses control's
// embedded register/unregister routes; the default (NoPresenceRegistrar) registers nothing.
class PresenceRegistrar {
 public:
  using NoteSink = std::function<void(const std::string& note)>;

  virtual ~PresenceRegistrar() = default;
  // A pane of a registers_presence() harness started. Returns a note for the status line, or "".
  virtual std::string pane_started(const EmbeddedPane& pane) = 0;
  // That pane's process ended (exit, close, reset, a load without it, or a restart).
  virtual void pane_ended(const std::string& leaf_id) = 0;
  // Where a note that arrives later (a reply) goes. The model sets it and clears it ({}).
  virtual void set_note_sink(NoteSink) {}
};

inline constexpr const char* kPresenceNotPorted =
    "Workspace presence does not count in-app panes yet (not ported yet: embedded session registration).";

class NoPresenceRegistrar : public PresenceRegistrar {
 public:
  std::string pane_started(const EmbeddedPane&) override { return kPresenceNotPorted; }
  void pane_ended(const std::string&) override {}
};

std::string embedded_register_body(const EmbeddedPane& pane);
std::string embedded_unregister_path(const std::string& id);  // ...?id=<percent-encoded>
std::string embedded_unregister_body(const std::string& id);
// The {id} of the register reply (a string, or a positive number), else "".
std::string parse_embedded_registration(const std::string& body);

// Registers each started pane with POST /ca/harness/sessions/embedded and takes it back with
// DELETE when the pane ends. Keyed by registration, not leaf: a pane that ends (or restarts)
// before its POST answers is unregistered as soon as the id arrives. A 404 from a control
// without the route notes kPresenceNotPorted once and registers nothing more.
//
// The id goes in the query as well as the body: the dashboard's ApiClient sends DELETE through
// QNetworkAccessManager::deleteResource, which carries no body.
class ControlPresenceRegistrar : public PresenceRegistrar {
 public:
  // `transport` must outlive every reply it delivers (ApiTransport drops replies once its
  // owner widget is gone).
  explicit ControlPresenceRegistrar(CaTransport* transport);

  std::string pane_started(const EmbeddedPane& pane) override;
  void pane_ended(const std::string& leaf_id) override;
  void set_note_sink(NoteSink sink) override;

  // Registrations control has answered and that are still live (leaf id -> control's id).
  std::map<std::string, std::string> live_ids() const;
  // POSTs not answered yet.
  std::size_t pending() const;
  bool unavailable() const;

 private:
  struct State;
  std::shared_ptr<State> state_;
};

enum class Tone { kNormal, kOk, kError, kMuted };

class TerminalGridModel {
 public:
  TerminalGridModel(CaTransport* transport, PtyBackend* pty);
  // Ends every live registration (the registrar must still be alive).
  ~TerminalGridModel();
  TerminalGridModel(const TerminalGridModel&) = delete;
  TerminalGridModel& operator=(const TerminalGridModel&) = delete;

  // Called after every change; the widget re-renders from the getters.
  void set_on_changed(std::function<void()> fn) { on_changed_ = std::move(fn); }
  // The shell for "+ Shell" panes ($SHELL, else /bin/sh when empty).
  void set_shell_program(std::string program) { shell_program_ = std::move(program); }

  // nullptr restores the default, which registers nothing. The registrar must outlive the model.
  // Panes already registered stay with the registrar that registered them until they end.
  void set_presence_registrar(PresenceRegistrar* registrar);

  void set_workspace(const std::string& workspace) { workspace_ = workspace; }
  const std::string& workspace() const { return workspace_; }

  const NodePtr& layout() const { return layout_; }
  const std::map<std::string, std::string>& terminals() const { return terminals_; }
  std::string session_for(const std::string& leaf_id) const;
  // Bumped each time a PTY starts in the leaf. A restart reuses the leaf's session id, so the
  // pane re-attaches when this changes.
  unsigned spawn_serial(const std::string& leaf_id) const;
  const std::string& maximized() const { return maximized_; }
  const std::string& busy() const { return busy_; }
  const std::string& message() const { return message_; }
  Tone message_tone() const { return tone_; }
  const std::optional<CanvasSize>& canvas() const { return canvas_; }
  const std::vector<LayoutSummary>& saved_layouts() const { return saved_; }
  bool layouts_loading() const { return layouts_loading_; }
  std::map<std::string, int> harness_counts() const;

  // Panes.
  void launch_harness(const std::string& harness, const std::string& existing_leaf_id = {});
  void launch_llamacpp(const std::string& model_path, const std::string& port_text,
                       std::function<void(bool)> done = {});
  void add_browser_pane();
  void set_browser_url(const std::string& leaf_id, const std::string& url);
  void close_pane(const std::string& leaf_id);
  void reset_grid();
  void toggle_maximize(const std::string& leaf_id);
  void restore_grid();
  void resize_split(const std::string& split_id, double ratio);
  void drop(const std::string& source_leaf_id, const std::string& target_leaf_id, DropEdge zone);
  void note_exit(const std::string& leaf_id, const std::string& detail);  // a PTY exited

  // Layouts (GridLayoutMenu). None of them ever starts a process.
  void refresh_layouts();
  void save_layout(const std::string& name);
  void load_layout(const std::string& name);
  void delete_layout(const std::string& name);
  void export_layout(const std::string& path);
  void import_layout(const std::string& path);
  void apply_loaded(const NodePtr& layout, const std::optional<CanvasSize>& canvas);

  void set_error(const std::string& text) { set_message(text, Tone::kError); }

 private:
  void set_message(const std::string& text, Tone tone);
  void changed();
  void spawn_and_attach(const std::string& harness, const std::string& leaf_id, bool new_leaf,
                        const EmbeddedLaunch& launch, const std::string& workspace);
  void launch_web_harness(const std::string& harness, const std::string& leaf_id, bool new_leaf);
  void stop_web_harness_if_last(const std::string& harness, const std::string& closing_leaf_id);
  void end_presence(const std::string& leaf_id);
  void add_note(const std::string& note);

  CaTransport* transport_;
  PtyBackend* pty_;
  std::function<void()> on_changed_;
  std::string shell_program_;
  std::string workspace_;
  NodePtr layout_;
  std::map<std::string, std::string> terminals_;  // leaf id -> PTY (or llama.cpp) session id
  std::map<std::string, unsigned> spawn_serial_;  // leaf id -> PTY starts in it
  NoPresenceRegistrar no_registrar_;
  PresenceRegistrar* registrar_ = &no_registrar_;
  std::map<std::string, PresenceRegistrar*> registered_;  // leaf id -> the registrar told it started
  std::string maximized_;
  std::string busy_;
  std::string message_;
  Tone tone_ = Tone::kNormal;
  std::optional<CanvasSize> canvas_;
  std::vector<LayoutSummary> saved_;
  bool layouts_loading_ = false;
  bool llama_launching_ = false;
};

}  // namespace rp::dashboard::ca_terminals
