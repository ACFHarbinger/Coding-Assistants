#include "terminal_grid_model.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <set>

namespace rp::dashboard::ca_terminals {

namespace {

using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;
namespace ov = ca_overview_ops;

JsonValue canvas_json(const std::optional<CanvasSize>& canvas) {
  if (!canvas) return JsonValue(nullptr);
  return JsonValue(JsonObject{{"width", JsonValue(static_cast<int64_t>(canvas->width))},
                              {"height", JsonValue(static_cast<int64_t>(canvas->height))}});
}

std::string quoted(const std::string& name) { return "\"" + name + "\""; }

std::string plural_panes(std::size_t n) {
  return std::to_string(n) + (n == 1 ? " pane" : " panes");
}

}  // namespace

// ---- bodies and parsers -------------------------------------------------------------------

std::string layouts_path() { return "/ca/terminal-layouts"; }

std::string layout_path(const std::string& name) {
  return "/ca/terminal-layouts/layout?name=" + json_util::url_encode(name);
}

std::string save_layout_body(const std::string& name, const NodePtr& layout,
                             const std::optional<CanvasSize>& canvas) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"name", JsonValue(name)}, {"layout", layout_to_json(layout)}, {"canvas", canvas_json(canvas)}}));
}

std::string export_layout_body(const std::string& path, const NodePtr& layout,
                               const std::optional<CanvasSize>& canvas) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"path", JsonValue(path)}, {"layout", layout_to_json(layout)}, {"canvas", canvas_json(canvas)}}));
}

std::string import_layout_body(const std::string& path) {
  return json_util::json_stringify(JsonValue(JsonObject{{"path", JsonValue(path)}}));
}

std::optional<std::vector<LayoutSummary>> parse_layout_summaries(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) return std::nullopt;
  std::vector<LayoutSummary> out;
  for (const JsonValue& row : *value.as_array()) {
    if (!row.is_object()) continue;
    out.push_back({ov::str_at(row, "name"), ov::str_at(row, "savedAt"),
                   static_cast<int>(ov::int_at(row, "paneCount"))});
  }
  return out;
}

std::optional<LayoutFile> parse_layout_file(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return std::nullopt;
  LayoutFile file;
  file.name = ov::str_at(value, "name");
  file.saved_at = ov::str_at(value, "savedAt");
  if (const JsonValue* canvas = value.find("canvas"); canvas && canvas->is_object()) {
    file.canvas = parse_canvas_size(*canvas);
  }
  if (const JsonValue* layout = value.find("layout")) file.layout = layout_from_json(*layout);
  return file;
}

std::string relaunch_body(const std::string& harness, const std::string& workspace,
                          const std::string& instance_key, const std::optional<std::string>& cwd) {
  JsonObject obj{{"harness", JsonValue(harness)},
                 {"workspace", JsonValue(workspace)},
                 {"instance_key", JsonValue(instance_key)}};
  if (cwd) obj["cwd"] = JsonValue(*cwd);
  return json_util::json_stringify(JsonValue(std::move(obj)));
}

std::optional<EmbeddedLaunch> parse_embedded_launch(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return std::nullopt;
  EmbeddedLaunch out;
  out.harness = ov::str_at(value, "harness");
  out.session_id = ov::str_at(value, "sessionId", ov::str_at(value, "session_id"));
  out.detail = ov::str_at(value, "detail");
  out.resumed_session_id = ov::opt_str_at(value, "resumedSessionId");
  out.program = ov::str_at(value, "program");
  out.args = ov::strings_at(value, "args");
  out.cwd = ov::str_at(value, "cwd");
  out.rows = static_cast<int>(ov::int_at(value, "rows", 24));
  out.cols = static_cast<int>(ov::int_at(value, "cols", 80));
  if (out.rows <= 0) out.rows = 24;
  if (out.cols <= 0) out.cols = 80;
  return out;
}

std::string register_session_body(const std::string& harness, const std::string& workspace,
                                  const std::string& disk_session_id, long managed_pid) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"harness", JsonValue(harness)},
      {"workspace", JsonValue(workspace)},
      {"disk_session_id", JsonValue(disk_session_id)},
      {"managed_pid", JsonValue(static_cast<int64_t>(managed_pid))}}));
}

std::string llamacpp_launch_body(const std::string& session_id, const std::string& model_path,
                                 int port, const std::string& workspace) {
  JsonArray args;
  for (const std::string& a : llama_server_launch_args(port, model_path)) args.emplace_back(a);
  return json_util::json_stringify(JsonValue(JsonObject{
      {"session_id", JsonValue(session_id)},
      {"model_path", JsonValue(model_path)},
      {"port", JsonValue(static_cast<int64_t>(port))},
      {"workspace", JsonValue(workspace)},
      {"program", JsonValue(kLlamaServerBin)},
      {"args", JsonValue(std::move(args))},
      {"rows", JsonValue(static_cast<int64_t>(24))},
      {"cols", JsonValue(static_cast<int64_t>(80))}}));
}

std::optional<std::pair<std::string, std::string>> parse_llamacpp_launch(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return std::nullopt;
  return std::make_pair(ov::str_at(value, "sessionId", ov::str_at(value, "session_id")),
                        ov::str_at(value, "baseUrl", ov::str_at(value, "base_url")));
}

std::string reply_failure(const CaReply& reply, const std::string& what) {
  if (reply.status <= 0 || reply.status == 403 || ov::is_not_available(reply)) {
    return ov::describe_failure(reply, what);
  }
  const std::string server = ov::error_text(reply.body);
  return server.empty() ? ov::describe_failure(reply, what) : server;
}

bool is_absolute_path(const std::string& path) { return !path.empty() && path.front() == '/'; }

bool registers_presence(const std::string& harness) {
  // presence.rs PRESENCE_ALIASES: the fields a registration row feeds. Claude is read from
  // the Claude Channel only, and hermes has no field, so their rows would gain nothing.
  static const std::set<std::string> kRowBacked = {"chat",    "codex", "gemini", "agy",   "grok", "opencode",
                                                    "deepseek", "vibe",  "muse",   "cursor", "qwen", "kimi"};
  return kRowBacked.count(harness) > 0;
}

namespace {

std::string trimmed(const std::string& text) {
  const auto begin = text.find_first_not_of(" \t\r\n");
  if (begin == std::string::npos) return {};
  return text.substr(begin, text.find_last_not_of(" \t\r\n") - begin + 1);
}

std::string presence_key(const std::string& harness, const std::string& workspace) {
  return harness + "\n" + workspace;
}

}  // namespace

bool presence_row_free(const JsonValue& sessions, const std::string& harness, const std::string& workspace,
                       const std::set<long>& own_pids) {
  if (!sessions.is_array()) return false;  // unreadable: leave control's rows alone
  const std::string ws = trimmed(workspace);
  for (const JsonValue& row : *sessions.as_array()) {
    if (!row.is_object() || ov::str_at(row, "harness") != harness || ov::str_at(row, "workspace") != ws) continue;
    const JsonValue* pid = row.find("managed_pid");
    if (pid && pid->is_int() && own_pids.count(static_cast<long>(pid->as_int()))) return true;
    const std::string state = ov::str_at(row, "state");
    if (state != "ready" && state != "busy" && state != "queued") return true;
    if (ov::str_at(row, "mode") != "managed") return false;  // an observed row is present
    if (auto alive = ov::opt_bool_at(row, "pid_alive")) return !*alive;
    return false;  // no pid, or control could not read its process table: present
  }
  return true;
}

// ---- the model --------------------------------------------------------------------------

TerminalGridModel::TerminalGridModel(CaTransport* transport, PtyBackend* pty)
    : transport_(transport), pty_(pty) {}

void TerminalGridModel::changed() {
  if (on_changed_) on_changed_();
}

void TerminalGridModel::set_message(const std::string& text, Tone tone) {
  message_ = text;
  tone_ = tone;
}

std::string TerminalGridModel::session_for(const std::string& leaf_id) const {
  auto it = terminals_.find(leaf_id);
  return it == terminals_.end() ? std::string() : it->second;
}

std::map<std::string, int> TerminalGridModel::harness_counts() const {
  std::map<std::string, int> counts;
  for (const NodePtr& leaf : collect_leaves(layout_)) ++counts[leaf->harness];
  return counts;
}

void TerminalGridModel::launch_harness(const std::string& harness,
                                       const std::string& existing_leaf_id) {
  if (!is_absolute_path(workspace_)) {
    set_error("Set an absolute Workspace Root before launching a harness terminal.");
    changed();
    return;
  }
  const bool new_leaf = existing_leaf_id.empty();
  const std::string leaf_id = new_leaf ? generate_node_id("leaf-" + harness) : existing_leaf_id;
  std::optional<std::string> cwd;
  if (!new_leaf) {
    if (NodePtr leaf = find_leaf(layout_, existing_leaf_id)) cwd = leaf->cwd;
  }
  busy_ = leaf_id;
  set_message("Starting " + display_name(harness) + " terminal…", Tone::kMuted);
  changed();

  if (harness == kShellHarness) {
    EmbeddedLaunch launch;
    launch.harness = harness;
    launch.session_id = terminal_session_id(harness, workspace_, leaf_id);
    const char* shell = std::getenv("SHELL");
    launch.program = !shell_program_.empty() ? shell_program_
                     : (shell && *shell)     ? std::string(shell)
                                             : std::string("/bin/sh");
    launch.cwd = cwd.value_or(workspace_);
    launch.detail = display_name(harness) + " connected.";
    spawn_and_attach(harness, leaf_id, new_leaf, launch);
    return;
  }

  const std::string workspace = workspace_;
  transport_->send(
      "POST", "/ca/harness/relaunch/embedded", relaunch_body(harness, workspace, leaf_id, cwd),
      [this, harness, leaf_id, new_leaf, workspace](const CaReply& reply) {
        if (!reply.ok()) {
          busy_.clear();
          set_error(reply_failure(reply, display_name(harness) + " relaunch"));
          changed();
          return;
        }
        auto launch = parse_embedded_launch(reply.body);
        if (!launch || launch->session_id.empty()) {
          busy_.clear();
          set_error("Relaunch did not return an in-app terminal session id.");
          changed();
          return;
        }
        if (launch->program.empty()) {
          busy_.clear();
          set_error("Relaunch did not return a program to run in the terminal.");
          changed();
          return;
        }
        if (launch->detail.empty()) launch->detail = display_name(harness) + " connected.";
        spawn_and_attach(harness, leaf_id, new_leaf, *launch);
        // Presence (plan §3): register the pane's process, so it counts while it runs.
        if (session_for(leaf_id) != launch->session_id || !registers_presence(harness)) return;
        presence_panes_[leaf_id] = {harness, workspace,
                                    launch->resumed_session_id.value_or(launch->session_id)};
        register_presence(leaf_id);
      });
}

bool TerminalGridModel::pane_alive(const std::string& leaf_id) const {
  const std::string session = session_for(leaf_id);
  return !session.empty() && pid_of_(session) > 0 && !exited_.count(session);
}

std::set<long> TerminalGridModel::own_pids() const {
  std::set<long> out;
  for (const auto& [session, pid] : pids_) out.insert(pid);
  return out;
}

void TerminalGridModel::register_presence(const std::string& leaf_id) {
  const auto info = presence_panes_.find(leaf_id);
  if (info == presence_panes_.end() || !pane_alive(leaf_id)) return;
  const PresencePane pane = info->second;
  const std::string key = presence_key(pane.harness, pane.workspace);
  if (presence_pending_.count(key)) return;
  const auto owner = presence_owner_.find(key);
  if (owner != presence_owner_.end() && owner->second != leaf_id && pane_alive(owner->second)) {
    return;  // another live pane of this harness already holds the row
  }
  const std::string session = session_for(leaf_id);
  const long pid = pid_of_(session);
  presence_pending_.insert(key);
  auto failed = [this, key](const CaReply& reply) {
    presence_pending_.erase(key);
    set_message(message_ + " Presence was not registered: " + reply_failure(reply, "Session registration"),
                tone_);
    changed();
  };
  transport_->send("GET", "/ca/harness/sessions", {}, [=](const CaReply& list) {
    if (!list.ok()) return failed(list);
    JsonValue rows;
    // Control's row for this harness and workspace is its managed slot: take it only when it
    // is free, and only for a pane that still runs the pid we are about to name.
    if (!ov::parse_json(list.body, rows) ||
        !presence_row_free(rows, pane.harness, pane.workspace, own_pids())) {
      presence_pending_.erase(key);
      return;
    }
    if (session_for(leaf_id) != session || !pane_alive(leaf_id)) {
      presence_pending_.erase(key);
      register_other(leaf_id);  // the pane ended while its registration was pending
      return;
    }
    transport_->send("POST", "/ca/harness/sessions/managed",
                     register_session_body(pane.harness, pane.workspace, pane.disk_session_id, pid),
                     [=](const CaReply& reg) {
                       if (!reg.ok()) return failed(reg);
                       presence_pending_.erase(key);
                       presence_owner_[key] = leaf_id;
                       if (!pane_alive(leaf_id)) release_presence(leaf_id);  // it ended meanwhile
                     });
  });
}

void TerminalGridModel::release_presence(const std::string& leaf_id) {
  // The entry stays (reset_grid clears them): a registration still in flight for this pane
  // must find it to hand the row on when it lands.
  const auto info = presence_panes_.find(leaf_id);
  if (info == presence_panes_.end()) return;
  const std::string key = presence_key(info->second.harness, info->second.workspace);
  const auto owner = presence_owner_.find(key);
  if (owner == presence_owner_.end() || owner->second != leaf_id) return;
  presence_owner_.erase(owner);
  register_other(leaf_id);  // the row now names a dead pid, which control reports as not present
}

void TerminalGridModel::register_other(const std::string& leaf_id) {
  const auto info = presence_panes_.find(leaf_id);
  if (info == presence_panes_.end()) return;
  const PresencePane pane = info->second;
  for (const auto& [other, other_pane] : presence_panes_) {
    if (other != leaf_id && other_pane.harness == pane.harness && other_pane.workspace == pane.workspace &&
        pane_alive(other)) {
      register_presence(other);
      return;
    }
  }
}

void TerminalGridModel::spawn_and_attach(const std::string& harness, const std::string& leaf_id,
                                         bool new_leaf, const EmbeddedLaunch& launch) {
  SpawnSpec spec{launch.program, launch.args, launch.cwd, launch.rows, launch.cols};
  const SpawnResult spawned = pty_->spawn(launch.session_id, spec);
  busy_.clear();
  if (!spawned.ok) {
    set_error(spawned.error);
    changed();
    return;
  }
  pids_[launch.session_id] = spawned.pid;
  exited_.erase(launch.session_id);  // a reconnected leaf reuses its session id
  terminals_[leaf_id] = launch.session_id;
  if (new_leaf || !find_leaf(layout_, leaf_id)) {
    layout_ = insert_leaf(layout_, harness, {}, {}, leaf_id).tree;
  }
  set_message(launch.detail, Tone::kOk);
  changed();
}

long TerminalGridModel::pid_of_(const std::string& session_id) const {
  auto it = pids_.find(session_id);
  return it == pids_.end() ? -1 : static_cast<long>(it->second);
}

void TerminalGridModel::launch_llamacpp(const std::string& model_path_raw,
                                        const std::string& port_text,
                                        std::function<void(bool)> done) {
  auto finish = [done](bool ok) {
    if (done) done(ok);
  };
  if (llama_launching_) return finish(false);
  std::string model_path = model_path_raw;
  model_path.erase(0, model_path.find_first_not_of(" \t\r\n"));
  model_path.erase(model_path.find_last_not_of(" \t\r\n") + 1);
  if (model_path.empty()) {
    set_error("A model file path is required.");
    changed();
    return finish(false);
  }
  char* end = nullptr;
  const double port_value = std::strtod(port_text.c_str(), &end);
  const bool port_ok = !port_text.empty() && end && *end == '\0' && std::isfinite(port_value) &&
                       std::floor(port_value) == port_value && port_value >= 1 && port_value <= 65535;
  if (!port_ok) {
    set_error("Port must be an integer from 1 to 65535.");
    changed();
    return finish(false);
  }
  const int port = static_cast<int>(port_value);
  llama_launching_ = true;
  const std::string leaf_id = generate_node_id(std::string("leaf-") + kLlamaCppHarness);
  const std::string session_id = terminal_session_id(kLlamaCppHarness, workspace_, leaf_id);
  busy_ = leaf_id;
  set_message("Starting llama.cpp server…", Tone::kMuted);
  changed();
  transport_->send(
      "POST", "/ca/llamacpp/launch", llamacpp_launch_body(session_id, model_path, port, workspace_),
      [this, leaf_id, session_id, model_path, port, finish](const CaReply& reply) {
        llama_launching_ = false;
        busy_.clear();
        if (!reply.ok()) {
          const bool missing = ca_overview_ops::is_not_available(reply);
          set_message(reply_failure(reply, "llama.cpp launch"), missing ? Tone::kMuted : Tone::kError);
          changed();
          return finish(false);
        }
        auto outcome = parse_llamacpp_launch(reply.body);
        if (!outcome || outcome->first != session_id) {
          set_error("llama.cpp launch did not return a terminal session id.");
          changed();
          return finish(false);
        }
        terminals_[leaf_id] = session_id;
        layout_ = insert_leaf(layout_, kLlamaCppHarness, {}, {}, leaf_id).tree;
        LeafPatch patch;
        patch.port = port;
        patch.model_path = model_path;
        layout_ = stamp_leaf(layout_, leaf_id, patch);
        const std::string base = outcome->second.empty() ? llamacpp_base_url(port) : outcome->second;
        set_message("llama.cpp listening at " + base, Tone::kOk);
        changed();
        finish(true);
      });
}

void TerminalGridModel::add_browser_pane() {
  const std::string leaf_id = generate_node_id("leaf-browser");
  layout_ = insert_leaf(layout_, kBrowserHarness, {}, {}, leaf_id).tree;
  LeafPatch patch;
  patch.kind = std::string("browser");
  patch.url = std::string(kDeepSeekGuiHome);
  layout_ = stamp_leaf(layout_, leaf_id, patch);
  set_message("DeepSeek GUI pane added.", Tone::kOk);
  changed();
}

void TerminalGridModel::set_browser_url(const std::string& leaf_id, const std::string& url) {
  if (!layout_) return;
  LeafPatch patch;
  patch.url = url;
  layout_ = stamp_leaf(layout_, leaf_id, patch);
  changed();
}

void TerminalGridModel::close_pane(const std::string& leaf_id) {
  auto it = terminals_.find(leaf_id);
  if (it != terminals_.end()) {
    if (find_leaf(layout_, leaf_id) && find_leaf(layout_, leaf_id)->harness != kLlamaCppHarness) {
      pty_->kill(it->second);
    }
    terminals_.erase(it);
  }
  release_presence(leaf_id);
  layout_ = remove_leaf(layout_, leaf_id);
  if (maximized_ == leaf_id) maximized_.clear();
  changed();
}

void TerminalGridModel::reset_grid() {
  for (const NodePtr& leaf : collect_leaves(layout_)) {
    auto it = terminals_.find(leaf->id);
    if (it != terminals_.end() && leaf->harness != kLlamaCppHarness) pty_->kill(it->second);
  }
  terminals_.clear();
  presence_panes_.clear();  // every pane was killed: the rows name dead pids
  presence_owner_.clear();
  layout_.reset();
  maximized_.clear();
  set_message("All grid panes closed.", Tone::kOk);
  changed();
}

void TerminalGridModel::toggle_maximize(const std::string& leaf_id) {
  maximized_ = maximized_ == leaf_id ? std::string() : leaf_id;
  changed();
}

void TerminalGridModel::restore_grid() {
  maximized_.clear();
  changed();
}

void TerminalGridModel::resize_split(const std::string& split_id, double ratio) {
  if (!layout_) return;
  layout_ = ca_terminals::resize_split(layout_, split_id, ratio);
  changed();
}

void TerminalGridModel::drop(const std::string& source, const std::string& target, DropEdge zone) {
  if (!layout_) return;
  layout_ = zone == DropEdge::kCenter ? swap_leaves(layout_, source, target)
                                      : move_leaf(layout_, source, target, zone);
  changed();
}

void TerminalGridModel::note_exit(const std::string& leaf_id, const std::string& detail) {
  if (const std::string session = session_for(leaf_id); !session.empty()) exited_.insert(session);
  release_presence(leaf_id);
  NodePtr leaf = find_leaf(layout_, leaf_id);
  const std::string name = display_name(leaf ? leaf->harness : leaf_id);
  set_message(name + " exit: " + detail, Tone::kMuted);
  changed();
}

// ---- layouts ----------------------------------------------------------------------------

void TerminalGridModel::refresh_layouts() {
  layouts_loading_ = true;
  changed();
  transport_->send("GET", layouts_path(), {}, [this](const CaReply& reply) {
    layouts_loading_ = false;
    if (!reply.ok()) {
      set_error("Failed to list layouts: " + reply_failure(reply, "Listing layouts"));
    } else if (auto rows = parse_layout_summaries(reply.body)) {
      saved_ = *rows;
    } else {
      set_error("Failed to list layouts: the reply is not a list");
    }
    changed();
  });
}

void TerminalGridModel::save_layout(const std::string& raw_name) {
  std::string name = raw_name;
  name.erase(0, name.find_first_not_of(" \t\r\n"));
  name.erase(name.find_last_not_of(" \t\r\n") + 1);
  if (name.empty()) return;
  if (!layout_) {
    set_error("Cannot save empty layout. Open at least one harness pane first.");
    changed();
    return;
  }
  transport_->send("POST", layouts_path(), save_layout_body(name, layout_, canvas_),
                   [this](const CaReply& reply) {
                     if (!reply.ok()) {
                       set_error(reply_failure(reply, "Saving the layout"));
                       changed();
                       return;
                     }
                     auto file = parse_layout_file(reply.body);
                     set_message("Layout " + quoted(file ? file->name : std::string()) +
                                     " saved successfully.",
                                 Tone::kOk);
                     changed();
                     refresh_layouts();
                   });
}

void TerminalGridModel::apply_loaded(const NodePtr& layout, const std::optional<CanvasSize>& canvas) {
  // A loaded layout never starts anything. Panes whose leaf id is gone are closed, so no
  // PTY keeps running unseen (React left them running).
  std::set<std::string> kept;
  for (const NodePtr& leaf : collect_leaves(layout)) kept.insert(leaf->id);
  std::vector<std::string> closed;
  for (auto it = terminals_.begin(); it != terminals_.end();) {
    if (kept.count(it->first)) {
      ++it;
      continue;
    }
    NodePtr old_leaf = find_leaf(layout_, it->first);
    if (!old_leaf || old_leaf->harness != kLlamaCppHarness) pty_->kill(it->second);
    closed.push_back(it->first);
    it = terminals_.erase(it);
  }
  for (const std::string& leaf_id : closed) release_presence(leaf_id);
  layout_ = layout;
  canvas_ = canvas;
  maximized_.clear();
}

void TerminalGridModel::load_layout(const std::string& name) {
  transport_->send("GET", layout_path(name), {}, [this, name](const CaReply& reply) {
    if (!reply.ok()) {
      set_error("Failed to load layout " + quoted(name) + ": " + reply_failure(reply, "Loading"));
      changed();
      return;
    }
    auto file = parse_layout_file(reply.body);
    if (!file || !file->layout) {
      set_error("Failed to load layout " + quoted(name) + ": saved layout has an invalid tree shape");
      changed();
      return;
    }
    apply_loaded(file->layout, file->canvas);
    set_message("Layout " + quoted(name) + " loaded.", Tone::kOk);
    changed();
  });
}

void TerminalGridModel::delete_layout(const std::string& name) {
  transport_->send("DELETE", layout_path(name), {}, [this, name](const CaReply& reply) {
    if (!reply.ok()) {
      set_error("Failed to delete layout " + quoted(name) + ": " + reply_failure(reply, "Deleting"));
      changed();
      return;
    }
    set_message("Layout " + quoted(name) + " deleted.", Tone::kOk);
    changed();
    refresh_layouts();
  });
}

void TerminalGridModel::export_layout(const std::string& path) {
  if (!layout_) {
    set_error("Cannot export empty layout. Open at least one harness pane first.");
    changed();
    return;
  }
  if (path.empty()) return;  // cancelled
  transport_->send("POST", "/ca/terminal-layouts/export", export_layout_body(path, layout_, canvas_),
                   [this, path](const CaReply& reply) {
                     if (!reply.ok()) {
                       set_error(reply_failure(reply, "Exporting the layout"));
                       changed();
                       return;
                     }
                     const bool has_json = path.size() >= 5 &&
                                           (path.compare(path.size() - 5, 5, ".json") == 0 ||
                                            path.compare(path.size() - 5, 5, ".JSON") == 0);
                     set_message("Layout exported to " + (has_json ? path : path + ".json") + ".",
                                 Tone::kOk);
                     changed();
                   });
}

void TerminalGridModel::import_layout(const std::string& path) {
  if (path.empty()) return;  // cancelled
  transport_->send("POST", "/ca/terminal-layouts/import", import_layout_body(path),
                   [this](const CaReply& reply) {
                     if (!reply.ok()) {
                       set_error(reply_failure(reply, "Importing the layout"));
                       changed();
                       return;
                     }
                     auto file = parse_layout_file(reply.body);
                     if (!file || !file->layout) {
                       set_error("imported layout has an invalid tree shape");
                       changed();
                       return;
                     }
                     apply_loaded(file->layout, file->canvas);
                     const auto leaves = collect_leaves(file->layout);
                     std::vector<std::string> cwds;
                     for (const NodePtr& leaf : leaves) {
                       if (leaf->cwd && !leaf->cwd->empty() &&
                           std::find(cwds.begin(), cwds.end(), *leaf->cwd) == cwds.end()) {
                         cwds.push_back(*leaf->cwd);
                       }
                     }
                     std::string note;
                     if (!cwds.empty()) {
                       note = " Working directories: ";
                       for (std::size_t i = 0; i < cwds.size(); ++i) note += (i ? ", " : "") + cwds[i];
                       note += ".";
                     }
                     set_message("Layout " + quoted(file->name) + " imported from file (" +
                                     plural_panes(leaves.size()) + ")." + note,
                                 Tone::kOk);
                     changed();
                   });
}

}  // namespace rp::dashboard::ca_terminals
