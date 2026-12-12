#include "terminal_grid_model.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <set>

#include "web_harness.hpp"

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

// ---- presence through control's embedded registration -----------------------------------

namespace {
constexpr const char* kEmbeddedSessions = "/ca/harness/sessions/embedded";
}  // namespace

std::string embedded_register_body(const EmbeddedPane& pane) {
  return json_util::json_stringify(JsonValue(JsonObject{{"pane_id", JsonValue(pane.leaf_id)},
                                                        {"pid", JsonValue(static_cast<int64_t>(pane.pid))},
                                                        {"harness", JsonValue(pane.harness)},
                                                        {"workspace", JsonValue(pane.workspace)}}));
}

std::string embedded_unregister_path(const std::string& id) {
  return std::string(kEmbeddedSessions) + "?id=" + ov::query_value(id);
}

std::string embedded_unregister_body(const std::string& id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"id", JsonValue(id)}}));
}

std::string parse_embedded_registration(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return {};
  if (std::string id = ov::str_at(value, "id"); !id.empty()) return id;
  const int64_t n = ov::int_at(value, "id");
  return n > 0 ? std::to_string(n) : std::string();
}

struct ControlPresenceRegistrar::State {
  struct Registration {
    std::string id;      // control's id, once the POST answered
    bool ended = false;  // the pane ended before that
  };
  CaTransport* transport = nullptr;
  NoteSink sink;
  bool unavailable = false;
  uint64_t next = 0;
  std::map<std::string, uint64_t> live;          // leaf id -> registration
  std::map<uint64_t, Registration> registrations;  // still to be taken back

  void note(const std::string& text) {
    if (sink && !text.empty()) sink(text);
  }
  // A refusal is noted; a 404 (control no longer has it, or no such route) is not.
  static void unregister(const std::shared_ptr<State>& st, const std::string& id) {
    st->transport->send("DELETE", embedded_unregister_path(id), embedded_unregister_body(id),
                        [st](const CaReply& reply) {
                          if (reply.ok() || reply.status == 404) return;
                          st->note("Workspace presence: " + reply_failure(reply, "Unregistering the pane"));
                        });
  }
};

ControlPresenceRegistrar::ControlPresenceRegistrar(CaTransport* transport)
    : state_(std::make_shared<State>()) {
  state_->transport = transport;
}

void ControlPresenceRegistrar::set_note_sink(NoteSink sink) { state_->sink = std::move(sink); }

std::string ControlPresenceRegistrar::pane_started(const EmbeddedPane& pane) {
  if (state_->unavailable) return kPresenceNotPorted;
  if (pane.pid <= 0) return {};
  const uint64_t serial = ++state_->next;
  state_->live[pane.leaf_id] = serial;
  state_->registrations[serial] = {};
  // Shared, not `this`: a reply may arrive after the registrar is gone.
  std::shared_ptr<State> st = state_;
  st->transport->send("POST", kEmbeddedSessions, embedded_register_body(pane), [st, serial](const CaReply& reply) {
    auto it = st->registrations.find(serial);
    if (it == st->registrations.end()) return;
    const std::string id = reply.ok() ? parse_embedded_registration(reply.body) : std::string();
    if (id.empty()) {
      st->registrations.erase(it);
      for (auto l = st->live.begin(); l != st->live.end(); ++l) {
        if (l->second == serial) {
          st->live.erase(l);
          break;
        }
      }
      if (ov::is_unknown_route(reply)) {
        if (!st->unavailable) st->note(kPresenceNotPorted);
        st->unavailable = true;
      } else if (reply.ok()) {
        st->note("Workspace presence registration did not return an id.");
      } else {
        st->note("Workspace presence: " + reply_failure(reply, "Registering the pane"));
      }
      return;
    }
    if (it->second.ended) {
      st->registrations.erase(it);
      State::unregister(st, id);
      return;
    }
    it->second.id = id;
  });
  return {};
}

void ControlPresenceRegistrar::pane_ended(const std::string& leaf_id) {
  auto l = state_->live.find(leaf_id);
  if (l == state_->live.end()) return;
  const uint64_t serial = l->second;
  state_->live.erase(l);
  auto it = state_->registrations.find(serial);
  if (it == state_->registrations.end()) return;
  if (it->second.id.empty()) {
    it->second.ended = true;  // the POST's reply unregisters it
    return;
  }
  const std::string id = it->second.id;
  state_->registrations.erase(it);
  State::unregister(state_, id);
}

std::map<std::string, std::string> ControlPresenceRegistrar::live_ids() const {
  std::map<std::string, std::string> out;
  for (const auto& [leaf, serial] : state_->live) {
    auto it = state_->registrations.find(serial);
    if (it != state_->registrations.end() && !it->second.id.empty()) out[leaf] = it->second.id;
  }
  return out;
}

std::size_t ControlPresenceRegistrar::pending() const {
  std::size_t n = 0;
  for (const auto& [serial, reg] : state_->registrations) n += reg.id.empty() ? 1 : 0;
  return n;
}

bool ControlPresenceRegistrar::unavailable() const { return state_->unavailable; }

// ---- the model --------------------------------------------------------------------------

TerminalGridModel::TerminalGridModel(CaTransport* transport, PtyBackend* pty)
    : transport_(transport), pty_(pty) {}

TerminalGridModel::~TerminalGridModel() {
  std::set<PresenceRegistrar*> registrars{registrar_};
  for (const auto& [leaf_id, registrar] : registered_) {
    registrars.insert(registrar);
    registrar->pane_ended(leaf_id);
  }
  registered_.clear();
  for (PresenceRegistrar* registrar : registrars) registrar->set_note_sink({});
}

void TerminalGridModel::set_presence_registrar(PresenceRegistrar* registrar) {
  registrar_->set_note_sink({});
  registrar_ = registrar ? registrar : &no_registrar_;
  registrar_->set_note_sink([this](const std::string& note) {
    add_note(note);
    changed();
  });
}

void TerminalGridModel::add_note(const std::string& note) {
  if (note.empty()) return;
  if (!message_.empty() && message_.back() != '.') message_ += '.';  // control's detail has no stop
  message_ += message_.empty() ? note : " " + note;
}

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

unsigned TerminalGridModel::spawn_serial(const std::string& leaf_id) const {
  auto it = spawn_serial_.find(leaf_id);
  return it == spawn_serial_.end() ? 0 : it->second;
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
    spawn_and_attach(harness, leaf_id, new_leaf, launch, workspace_);
    return;
  }

  if (is_web_harness(harness)) {
    launch_web_harness(harness, leaf_id, new_leaf);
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
        spawn_and_attach(harness, leaf_id, new_leaf, *launch, workspace);
      });
}

void TerminalGridModel::launch_web_harness(const std::string& harness, const std::string& leaf_id,
                                           bool new_leaf) {
  set_message("Starting " + display_name(harness) + " web app…", Tone::kMuted);
  changed();
  const std::string workspace = workspace_;
  transport_->send(
      "POST", kWebStartPath, web_start_body(harness, workspace),
      [this, harness, leaf_id, new_leaf, workspace](const CaReply& reply) {
        if (!reply.ok()) {
          busy_.clear();
          set_error(reply_failure(reply, display_name(harness) + " web start"));
          changed();
          return;
        }
        auto session = parse_web_session(reply.body);
        if (!session || session->url.empty()) {
          busy_.clear();
          set_error("Web harness start did not return a local URL.");
          changed();
          return;
        }
        busy_.clear();
        end_presence(leaf_id);
        if (new_leaf || !find_leaf(layout_, leaf_id)) {
          layout_ = insert_leaf(layout_, harness, {}, {}, leaf_id).tree;
        }
        LeafPatch patch;
        patch.kind = std::string(kWebAppKind);
        patch.url = session->url;
        if (session->port > 0) patch.port = session->port;
        layout_ = stamp_leaf(layout_, leaf_id, patch);
        set_message(session->detail.empty() ? display_name(harness) + " connected." : session->detail,
                    Tone::kOk);
        if (registers_presence(harness) && session->pid > 0) {
          registered_[leaf_id] = registrar_;
          add_note(registrar_->pane_started({leaf_id, harness, workspace, leaf_id, leaf_id, session->pid}));
        }
        changed();
      });
}

void TerminalGridModel::stop_web_harness_if_last(const std::string& harness,
                                                 const std::string& closing_leaf_id) {
  if (!is_web_harness(harness) || !is_absolute_path(workspace_)) return;
  for (const NodePtr& leaf : collect_leaves(layout_)) {
    if (leaf->id != closing_leaf_id && leaf->harness == harness) return;
  }
  transport_->send("POST", kWebStopPath, web_stop_body(harness, workspace_), [](const CaReply&) {});
}

void TerminalGridModel::end_presence(const std::string& leaf_ref) {
  auto it = registered_.find(leaf_ref);
  if (it == registered_.end()) return;
  const std::string leaf_id = it->first;  // a copy: `leaf_ref` may be the key erased below
  PresenceRegistrar* registrar = it->second;
  registered_.erase(it);
  registrar->pane_ended(leaf_id);
}

void TerminalGridModel::spawn_and_attach(const std::string& harness, const std::string& leaf_id,
                                         bool new_leaf, const EmbeddedLaunch& launch,
                                         const std::string& workspace) {
  SpawnSpec spec{launch.program, launch.args, launch.cwd, launch.rows, launch.cols};
  end_presence(leaf_id);  // a restart replaces the leaf's process (spawn kills the old one)
  const SpawnResult spawned = pty_->spawn(launch.session_id, spec);
  busy_.clear();
  if (!spawned.ok) {
    set_error(spawned.error);
    changed();
    return;
  }
  terminals_[leaf_id] = launch.session_id;
  ++spawn_serial_[leaf_id];
  if (new_leaf || !find_leaf(layout_, leaf_id)) {
    layout_ = insert_leaf(layout_, harness, {}, {}, leaf_id).tree;
  }
  set_message(launch.detail, Tone::kOk);
  if (registers_presence(harness)) {
    // Presence (plan §3): the registrar decides; the default registers nothing and says so.
    // A note that comes back during the call (a synchronous reply) lands through the sink.
    registered_[leaf_id] = registrar_;
    add_note(registrar_->pane_started(
        {leaf_id, harness, workspace, launch.session_id,
         launch.resumed_session_id.value_or(launch.session_id), static_cast<long>(spawned.pid)}));
  }
  changed();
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
  NodePtr leaf = find_leaf(layout_, leaf_id);
  const std::string harness = leaf ? leaf->harness : std::string();
  auto it = terminals_.find(leaf_id);
  if (it != terminals_.end()) {
    if (leaf && leaf->harness != kLlamaCppHarness && !is_web_harness(leaf->harness)) {
      pty_->kill(it->second);
    }
    terminals_.erase(it);
  }
  end_presence(leaf_id);
  spawn_serial_.erase(leaf_id);
  stop_web_harness_if_last(harness, leaf_id);
  layout_ = remove_leaf(layout_, leaf_id);
  if (maximized_ == leaf_id) maximized_.clear();
  changed();
}

void TerminalGridModel::reset_grid() {
  std::set<std::string> web;
  for (const NodePtr& leaf : collect_leaves(layout_)) {
    auto it = terminals_.find(leaf->id);
    if (it != terminals_.end() && leaf->harness != kLlamaCppHarness && !is_web_harness(leaf->harness)) {
      pty_->kill(it->second);
    }
    if (is_web_harness(leaf->harness)) web.insert(leaf->harness);
  }
  terminals_.clear();
  spawn_serial_.clear();
  while (!registered_.empty()) end_presence(registered_.begin()->first);
  if (is_absolute_path(workspace_)) {
    for (const std::string& harness : web) {
      transport_->send("POST", kWebStopPath, web_stop_body(harness, workspace_), [](const CaReply&) {});
    }
  }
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
  end_presence(leaf_id);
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
  for (const std::string& leaf_id : closed) {
    end_presence(leaf_id);
    spawn_serial_.erase(leaf_id);
  }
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
