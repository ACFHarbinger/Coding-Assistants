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
//   GET    /ca/harness/sessions                     the registrations, read before registering
//   POST   /ca/harness/sessions/managed             {harness, workspace, disk_session_id,
//                                                    managed_pid} so presence sees the pane
//          Control keeps one row per (harness, workspace), the slot its own managed worker
//          uses. So the grid registers one live pane per harness, only when that row is free
//          (missing, already the grid's, or not present to control), never for claude
//          (presence reads the Claude Channel) or harnesses presence has no field for, and
//          hands the row to another live pane of that harness when its pane closes or exits.
//   POST   /ca/llamacpp/launch                      Rust's launch_llamacpp_server parameters
//          (lane P11 part 2; a 404 shows "not available from control yet")

#include <functional>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "browser_policy.hpp"
#include "grid_layout.hpp"
#include "pty_session.hpp"
#include "screens/ca_overview/ca_common.hpp"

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
std::string register_session_body(const std::string& harness, const std::string& workspace,
                                  const std::string& disk_session_id, long managed_pid);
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
// Whether the grid may write the (harness, workspace) row of GET /ca/harness/sessions: no
// row, a row holding one of the grid's own pids, or a row control would not count as present
// (presence.rs registered_session_is_present). A live row of someone else is left alone.
bool presence_row_free(const json_util::JsonValue& sessions, const std::string& harness,
                       const std::string& workspace, const std::set<long>& own_pids);

enum class Tone { kNormal, kOk, kError, kMuted };

class TerminalGridModel {
 public:
  TerminalGridModel(CaTransport* transport, PtyBackend* pty);

  // Called after every change; the widget re-renders from the getters.
  void set_on_changed(std::function<void()> fn) { on_changed_ = std::move(fn); }
  // The shell for "+ Shell" panes ($SHELL, else /bin/sh when empty).
  void set_shell_program(std::string program) { shell_program_ = std::move(program); }

  void set_workspace(const std::string& workspace) { workspace_ = workspace; }
  const std::string& workspace() const { return workspace_; }

  const NodePtr& layout() const { return layout_; }
  const std::map<std::string, std::string>& terminals() const { return terminals_; }
  std::string session_for(const std::string& leaf_id) const;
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
                        const EmbeddedLaunch& launch);
  long pid_of_(const std::string& session_id) const;
  bool pane_alive(const std::string& leaf_id) const;
  std::set<long> own_pids() const;
  void register_presence(const std::string& leaf_id);
  // After `leaf_id` closed or exited: if it held its harness's row, give the row to another
  // live pane of that harness and workspace.
  void release_presence(const std::string& leaf_id);
  // Registers another live pane of `leaf_id`'s harness and workspace, if there is one.
  void register_other(const std::string& leaf_id);

  CaTransport* transport_;
  PtyBackend* pty_;
  std::function<void()> on_changed_;
  std::string shell_program_;
  std::string workspace_;
  NodePtr layout_;
  std::map<std::string, std::string> terminals_;  // leaf id -> PTY (or llama.cpp) session id
  std::map<std::string, long> pids_;              // PTY session id -> child pid
  std::set<std::string> exited_;                  // PTY session ids that exited
  // Presence: what each embedded pane would register, and which pane holds each
  // (harness, workspace) row; a key is "<harness>\n<workspace>".
  struct PresencePane {
    std::string harness, workspace, disk_session_id;
  };
  std::map<std::string, PresencePane> presence_panes_;  // leaf id -> registration
  std::map<std::string, std::string> presence_owner_;   // key -> leaf whose pid control holds
  std::set<std::string> presence_pending_;              // keys with a registration in flight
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
