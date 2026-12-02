#include "dashboard/screens/workbench/workbench_graph.hpp"

#include <algorithm>
#include <queue>
#include <set>

namespace rp::dashboard::workbench {

namespace {

bool is_valid_solver_role(const std::string& role) {
  return role == "uses_cut" || role == "uses_operator" || role == "uses_optimizer" ||
         role == "sub_solver";
}

bool role_matches_kind(const std::string& role, ComponentKind target) {
  if (role == "uses_cut") return target == ComponentKind::Cut;
  if (role == "uses_operator") return target == ComponentKind::Operator;
  if (role == "uses_optimizer") return target == ComponentKind::Optimizer;
  if (role == "sub_solver") return target == ComponentKind::Solver;
  return false;
}

std::string format_shape(const PortSpec& p) {
  if (!p.has_shape) return "any";
  std::string out = "[";
  for (std::size_t i = 0; i < p.shape.size(); ++i) {
    if (i > 0) out += ", ";
    out += p.shape[i].has_value() ? format_int_c(*p.shape[i]) : "?";
  }
  out += "]";
  return out;
}

std::string format_param_hint(const ParamSpec& ps) {
  if (ps.type == ParamType::Float || ps.type == ParamType::Int) {
    std::string h = "Set '" + ps.name + "' to a " + param_type_to_string(ps.type);
    if (ps.low.has_value() && ps.high.has_value()) {
      h += " in [" + format_double_c(*ps.low) + ", " + format_double_c(*ps.high) + "]";
    }
    if (ps.default_value.has_value()) {
      h += " (default " + dump_json(*ps.default_value, 0) + ")";
    }
    return h;
  }
  if (ps.type == ParamType::Categorical && !ps.choices.empty()) {
    std::string h = "Choose one of: ";
    for (std::size_t i = 0; i < ps.choices.size(); ++i) {
      if (i > 0) h += ", ";
      h += ps.choices[i].is_string() ? ps.choices[i].str_val : dump_json(ps.choices[i], 0);
    }
    return h;
  }
  return "Provide a valid " + param_type_to_string(ps.type) + " value for '" + ps.name + "'";
}

JsonValue params_map_to_json(const std::map<std::string, JsonValue>& params) {
  JsonValue obj = JsonValue::make_object();
  for (const auto& kv : params) obj.set(kv.first, kv.second);
  return obj;
}

}  // namespace

const GraphNode* WorkbenchGraph::find_node(const std::string& id) const {
  for (const auto& n : nodes) {
    if (n.id == id) return &n;
  }
  return nullptr;
}

GraphNode* WorkbenchGraph::find_node_mut(const std::string& id) {
  for (auto& n : nodes) {
    if (n.id == id) return &n;
  }
  return nullptr;
}

const GraphEdge* WorkbenchGraph::find_edge(const std::string& id) const {
  for (const auto& e : edges) {
    if (e.id == id) return &e;
  }
  return nullptr;
}

const GraphGroup* WorkbenchGraph::find_group(const std::string& id) const {
  for (const auto& g : groups) {
    if (g.id == id) return &g;
  }
  return nullptr;
}

GraphGroup* WorkbenchGraph::find_group_mut(const std::string& id) {
  for (auto& g : groups) {
    if (g.id == id) return &g;
  }
  return nullptr;
}

std::string WorkbenchGraph::next_node_id() const {
  for (std::int64_t i = 1; i < 100000; ++i) {
    const std::string cand = "n" + format_int_c(i);
    if (!find_node(cand)) return cand;
  }
  return "n_overflow";
}

std::string WorkbenchGraph::next_edge_id() const {
  for (std::int64_t i = 1; i < 100000; ++i) {
    const std::string cand = "e" + format_int_c(i);
    if (!find_edge(cand)) return cand;
  }
  return "e_overflow";
}

std::string WorkbenchGraph::next_group_id() const {
  for (std::int64_t i = 1; i < 100000; ++i) {
    const std::string cand = "g" + format_int_c(i);
    if (!find_group(cand)) return cand;
  }
  return "g_overflow";
}

void WorkbenchHistory::clear() {
  undo_stack_.clear();
  redo_stack_.clear();
}

void WorkbenchHistory::push(const WorkbenchGraph& snapshot, std::string description) {
  undo_stack_.push_back({snapshot, std::move(description)});
  if (undo_stack_.size() > max_depth_) {
    undo_stack_.erase(undo_stack_.begin());
  }
  redo_stack_.clear();
}

std::string WorkbenchHistory::undo_label() const {
  return undo_stack_.empty() ? "" : undo_stack_.back().label;
}

std::string WorkbenchHistory::redo_label() const {
  return redo_stack_.empty() ? "" : redo_stack_.back().label;
}

bool WorkbenchHistory::undo(WorkbenchGraph* current) {
  if (!current || undo_stack_.empty()) return false;
  Entry prev = std::move(undo_stack_.back());
  undo_stack_.pop_back();
  redo_stack_.push_back({*current, prev.label});
  *current = std::move(prev.graph);
  return true;
}

bool WorkbenchHistory::redo(WorkbenchGraph* current) {
  if (!current || redo_stack_.empty()) return false;
  Entry next = std::move(redo_stack_.back());
  redo_stack_.pop_back();
  undo_stack_.push_back({*current, next.label});
  *current = std::move(next.graph);
  return true;
}

std::string mode_to_string(WorkbenchMode mode) {
  return mode == WorkbenchMode::MlModel ? "ml_model" : "solver";
}

std::optional<WorkbenchMode> mode_from_string(const std::string& s) {
  if (s == "ml_model") return WorkbenchMode::MlModel;
  if (s == "solver") return WorkbenchMode::Solver;
  return std::nullopt;
}

std::string node_run_state_to_string(NodeRunState state) {
  switch (state) {
    case NodeRunState::Idle: return "idle";
    case NodeRunState::Queued: return "queued";
    case NodeRunState::Running: return "running";
    case NodeRunState::Done: return "done";
    case NodeRunState::Failed: return "failed";
    case NodeRunState::Cancelled: return "cancelled";
  }
  return "idle";
}

NodeRunState node_run_state_from_run_status(const std::string& run_status) {
  if (run_status == "queued" || run_status == "waiting_gpu") return NodeRunState::Queued;
  if (run_status == "running" || run_status == "stopping") return NodeRunState::Running;
  if (run_status == "done" || run_status == "ok" || run_status == "completed" ||
      run_status == "succeeded") {
    return NodeRunState::Done;
  }
  if (run_status == "failed" || run_status == "error") return NodeRunState::Failed;
  if (run_status == "cancelled" || run_status == "canceled") return NodeRunState::Cancelled;
  return NodeRunState::Idle;
}

std::string default_solver_role(ComponentKind target_kind) {
  switch (target_kind) {
    case ComponentKind::Cut: return "uses_cut";
    case ComponentKind::Operator: return "uses_operator";
    case ComponentKind::Optimizer: return "uses_optimizer";
    case ComponentKind::Solver: return "sub_solver";
    default: return "";
  }
}

GraphNode make_node_from_spec(const ComponentSpec& spec, std::string instance_id, double x,
                              double y) {
  GraphNode n;
  n.id = std::move(instance_id);
  n.component_id = spec.id;
  n.label = spec.name;
  n.x = x;
  n.y = y;
  for (const auto& p : spec.params) {
    if (p.default_value.has_value()) {
      n.params[p.name] = *p.default_value;
    } else if (p.type == ParamType::Int) {
      n.params[p.name] = JsonValue::make_int(
          p.low.has_value() ? static_cast<std::int64_t>(*p.low) : 0);
    } else if (p.type == ParamType::Float) {
      n.params[p.name] = JsonValue::make_double(p.low.value_or(0.0));
    } else if (p.type == ParamType::Bool) {
      n.params[p.name] = JsonValue::make_bool(false);
    } else if (p.type == ParamType::Str) {
      n.params[p.name] = JsonValue::make_string("");
    } else if (p.type == ParamType::Categorical && !p.choices.empty()) {
      n.params[p.name] = p.choices.front();
    }
  }
  return n;
}

std::string create_group(WorkbenchGraph& graph, const std::vector<std::string>& node_ids,
                         const std::string& label) {
  std::vector<std::string> valid;
  std::set<std::string> seen;
  for (const auto& id : node_ids) {
    if (graph.find_node(id) && seen.insert(id).second) {
      valid.push_back(id);
    }
  }
  if (valid.empty()) return "";

  // Remove selected nodes from any existing group so groups stay disjoint.
  for (auto& g : graph.groups) {
    g.node_ids.erase(
        std::remove_if(g.node_ids.begin(), g.node_ids.end(),
                       [&](const std::string& id) { return seen.count(id) > 0; }),
        g.node_ids.end());
  }
  prune_empty_groups(graph);

  GraphGroup grp;
  grp.id = graph.next_group_id();
  grp.label = label.empty() ? ("Sub-graph " + grp.id) : label;
  grp.node_ids = std::move(valid);
  const std::string gid = grp.id;
  graph.groups.push_back(std::move(grp));
  return gid;
}

bool ungroup(WorkbenchGraph& graph, const std::string& group_id) {
  const auto before = graph.groups.size();
  graph.groups.erase(
      std::remove_if(graph.groups.begin(), graph.groups.end(),
                     [&](const GraphGroup& g) { return g.id == group_id; }),
      graph.groups.end());
  return graph.groups.size() != before;
}

void prune_empty_groups(WorkbenchGraph& graph) {
  for (auto& g : graph.groups) {
    g.node_ids.erase(
        std::remove_if(g.node_ids.begin(), g.node_ids.end(),
                       [&](const std::string& id) { return graph.find_node(id) == nullptr; }),
        g.node_ids.end());
  }
  graph.groups.erase(
      std::remove_if(graph.groups.begin(), graph.groups.end(),
                     [](const GraphGroup& g) { return g.node_ids.empty(); }),
      graph.groups.end());
}

GraphClipboard copy_selection(const WorkbenchGraph& graph,
                              const std::vector<std::string>& node_ids) {
  GraphClipboard clip;
  clip.mode = graph.mode;
  std::set<std::string> selected;
  for (const auto& id : node_ids) {
    if (const auto* n = graph.find_node(id); n && selected.insert(id).second) {
      clip.nodes.push_back(*n);
    }
  }
  for (const auto& e : graph.edges) {
    if (selected.count(e.from_node) && selected.count(e.to_node)) {
      clip.edges.push_back(e);
    }
  }
  for (const auto& g : graph.groups) {
    bool all_in = !g.node_ids.empty();
    for (const auto& nid : g.node_ids) {
      if (!selected.count(nid)) {
        all_in = false;
        break;
      }
    }
    if (all_in) clip.groups.push_back(g);
  }
  return clip;
}

std::vector<std::string> paste_clipboard(WorkbenchGraph& graph, const GraphClipboard& clip,
                                         double dx, double dy) {
  std::vector<std::string> created;
  if (clip.empty() || clip.mode != graph.mode) return created;

  std::map<std::string, std::string> id_map;
  for (const auto& src : clip.nodes) {
    GraphNode copy = src;
    copy.id = graph.next_node_id();
    copy.x += dx;
    copy.y += dy;
    id_map[src.id] = copy.id;
    created.push_back(copy.id);
    graph.nodes.push_back(std::move(copy));
  }
  for (const auto& e : clip.edges) {
    auto fi = id_map.find(e.from_node);
    auto ti = id_map.find(e.to_node);
    if (fi == id_map.end() || ti == id_map.end()) continue;
    GraphEdge copy = e;
    copy.id = graph.next_edge_id();
    copy.from_node = fi->second;
    copy.to_node = ti->second;
    graph.edges.push_back(std::move(copy));
  }
  for (const auto& g : clip.groups) {
    std::vector<std::string> remapped;
    for (const auto& nid : g.node_ids) {
      if (auto it = id_map.find(nid); it != id_map.end()) remapped.push_back(it->second);
    }
    if (!remapped.empty()) {
      create_group(graph, remapped, g.label + " (copy)");
    }
  }
  return created;
}

bool ports_compatible(const PortSpec& out_port, const PortSpec& in_port, std::string* reason) {
  if (out_port.direction != PortDirection::Out || in_port.direction != PortDirection::In) {
    if (reason) *reason = "edge must connect an 'out' port to an 'in' port";
    return false;
  }
  const bool dtype_ok = (out_port.dtype == in_port.dtype) || out_port.dtype == "any" ||
                        out_port.dtype == "*" || in_port.dtype == "any" || in_port.dtype == "*";
  if (!dtype_ok) {
    if (reason) {
      *reason = "dtype mismatch: '" + out_port.dtype + "' -> '" + in_port.dtype + "'";
    }
    return false;
  }
  if (out_port.has_shape && in_port.has_shape) {
    if (out_port.shape.size() != in_port.shape.size()) {
      if (reason) {
        *reason = "shape rank mismatch: " + format_shape(out_port) + " -> " + format_shape(in_port);
      }
      return false;
    }
    for (std::size_t i = 0; i < out_port.shape.size(); ++i) {
      if (out_port.shape[i].has_value() && in_port.shape[i].has_value() &&
          *out_port.shape[i] != *in_port.shape[i]) {
        if (reason) {
          *reason = "shape dim[" + format_int_c(static_cast<std::int64_t>(i)) + "] mismatch: " +
                    format_shape(out_port) + " -> " + format_shape(in_port);
        }
        return false;
      }
    }
  }
  return true;
}

std::vector<std::string> topological_order(const WorkbenchGraph& graph) {
  std::map<std::string, int> indegree;
  std::map<std::string, std::vector<std::string>> adj;
  for (const auto& n : graph.nodes) indegree[n.id] = 0;
  for (const auto& e : graph.edges) {
    if (!indegree.count(e.from_node) || !indegree.count(e.to_node)) continue;
    adj[e.from_node].push_back(e.to_node);
    indegree[e.to_node]++;
  }
  std::queue<std::string> q;
  for (const auto& n : graph.nodes) {
    if (indegree[n.id] == 0) q.push(n.id);
  }
  std::vector<std::string> order;
  order.reserve(graph.nodes.size());
  while (!q.empty()) {
    std::string u = q.front();
    q.pop();
    order.push_back(u);
    for (const auto& v : adj[u]) {
      if (--indegree[v] == 0) q.push(v);
    }
  }
  if (order.size() != graph.nodes.size()) return {};
  return order;
}

std::vector<ValidationIssue> validate_graph(const WorkbenchGraph& graph,
                                            const ComponentCatalog& catalog) {
  std::vector<ValidationIssue> out;
  if (graph.nodes.empty()) {
    out.push_back({IssueSeverity::Error, "", "", "$.nodes",
                   "graph has no nodes; add at least one component",
                   "Double-click a component in the L0 palette or click Starter."});
    return out;
  }

  std::set<std::string> node_ids;
  std::map<std::string, const ComponentSpec*> node_specs;
  int solver_roots = 0;

  for (const auto& n : graph.nodes) {
    const std::string npath = "$.nodes." + n.id;
    if (n.id.empty()) {
      out.push_back({IssueSeverity::Error, n.id, "", npath, "node id must be non-empty",
                     "Assign a unique instance id such as 'n1'."});
    } else if (!node_ids.insert(n.id).second) {
      out.push_back({IssueSeverity::Error, n.id, "", npath, "duplicate node id '" + n.id + "'",
                     "Rename one of the duplicate node instances."});
    }
    const ComponentSpec* spec = catalog.find(n.component_id);
    if (!spec) {
      out.push_back({IssueSeverity::Error, n.id, "", npath + ".component_id",
                     "unknown component '" + n.component_id + "' not in L0 catalog",
                     "Load the matching rp-component-catalog@1 JSON or replace this node."});
      continue;
    }
    node_specs[n.id] = spec;

    // Mode / kind compatibility.
    if (graph.mode == WorkbenchMode::MlModel && !is_graph_kind(spec->kind)) {
      out.push_back({IssueSeverity::Error, n.id, "", npath + ".kind",
                     "component '" + spec->id + "' (kind '" + kind_to_string(spec->kind) +
                         "') cannot be placed in ML-Model mode; use Solver mode",
                     "Switch to Solver mode or remove this non-tensor component."});
    } else if (graph.mode == WorkbenchMode::Solver && !is_solver_kind(spec->kind)) {
      out.push_back({IssueSeverity::Error, n.id, "", npath + ".kind",
                     "component '" + spec->id + "' (kind '" + kind_to_string(spec->kind) +
                         "') cannot be placed in Solver mode; use ML-Model mode",
                     "Switch to ML-Model mode or remove this layer/model component."});
    }

    if (spec->kind == ComponentKind::Solver || spec->kind == ComponentKind::Optimizer) {
      ++solver_roots;
    }

    // Validate param values against L0 ParamSpec bounds & types.
    for (const auto& kv : n.params) {
      const ParamSpec* ps = spec->find_param(kv.first);
      if (!ps) {
        out.push_back({IssueSeverity::Warning, n.id, "", npath + ".params." + kv.first,
                       "unknown param '" + kv.first + "' for component '" + spec->id + "'",
                       "Remove extra param or check the L0 component spec."});
        continue;
      }
      auto pissues = validate_param_value(*ps, kv.second, npath + ".params." + kv.first);
      const std::string hint = format_param_hint(*ps);
      for (auto& pi : pissues) {
        out.push_back({IssueSeverity::Error, n.id, "", pi.path, pi.message, hint});
      }
    }
    for (const auto& ps : spec->params) {
      if (!n.params.count(ps.name) && !ps.default_value.has_value()) {
        out.push_back({IssueSeverity::Error, n.id, "", npath + ".params." + ps.name,
                       "missing required param '" + ps.name + "'", format_param_hint(ps)});
      }
    }
  }

  std::set<std::string> edge_ids;
  std::set<std::pair<std::string, std::string>> driven_inputs;
  std::set<std::string> nodes_with_in;
  std::set<std::string> nodes_with_out;

  for (const auto& e : graph.edges) {
    const std::string epath = "$.edges." + e.id;
    if (e.id.empty()) {
      out.push_back({IssueSeverity::Error, "", e.id, epath, "edge id must be non-empty",
                     "Assign a unique edge id such as 'e1'."});
    } else if (!edge_ids.insert(e.id).second) {
      out.push_back({IssueSeverity::Error, "", e.id, epath, "duplicate edge id '" + e.id + "'",
                     "Remove or rename the duplicate edge."});
    }
    if (e.from_node == e.to_node) {
      out.push_back({IssueSeverity::Error, e.from_node, e.id, epath, "self-loop edge is invalid",
                     "Delete the self-loop edge; graphs must be acyclic."});
      continue;
    }
    const auto from_it = node_specs.find(e.from_node);
    const auto to_it = node_specs.find(e.to_node);
    if (from_it == node_specs.end()) {
      out.push_back({IssueSeverity::Error, e.from_node, e.id, epath + ".from_node",
                     "edge references unknown source node '" + e.from_node + "'",
                     "Delete this dangling edge."});
      continue;
    }
    if (to_it == node_specs.end()) {
      out.push_back({IssueSeverity::Error, e.to_node, e.id, epath + ".to_node",
                     "edge references unknown target node '" + e.to_node + "'",
                     "Delete this dangling edge."});
      continue;
    }
    const ComponentSpec* from_spec = from_it->second;
    const ComponentSpec* to_spec = to_it->second;
    nodes_with_out.insert(e.from_node);
    nodes_with_in.insert(e.to_node);

    // L0 ports rule: solver/cut/operator/optimizer declare NO ports, so any port edge to/from
    // them is a spec error in EITHER mode.
    if ((!e.from_port.empty() && is_solver_kind(from_spec->kind)) ||
        (!e.to_port.empty() && is_solver_kind(to_spec->kind))) {
      out.push_back({IssueSeverity::Error, e.to_node, e.id, epath,
                     "L0 spec error: solver/cut/operator/optimizer components declare no ports "
                     "and cannot carry port edges",
                     "Use a portless composition link (role: uses_cut / uses_operator / "
                     "uses_optimizer / sub_solver) instead of a port edge."});
      continue;
    }

    if (graph.mode == WorkbenchMode::MlModel) {
      const PortSpec* fp = from_spec->find_port(e.from_port);
      const PortSpec* tp = to_spec->find_port(e.to_port);
      if (!fp) {
        out.push_back({IssueSeverity::Error, e.from_node, e.id, epath + ".from_port",
                       "source node '" + e.from_node + "' has no port '" + e.from_port + "'",
                       "Reconnect from one of '" + from_spec->id + "'s declared 'out' ports."});
        continue;
      }
      if (!tp) {
        out.push_back({IssueSeverity::Error, e.to_node, e.id, epath + ".to_port",
                       "target node '" + e.to_node + "' has no port '" + e.to_port + "'",
                       "Reconnect to one of '" + to_spec->id + "'s declared 'in' ports."});
        continue;
      }
      std::string reason;
      if (!ports_compatible(*fp, *tp, &reason)) {
        out.push_back({IssueSeverity::Error, e.to_node, e.id, epath,
                       "incompatible port connection (" + e.from_node + "." + e.from_port +
                           " -> " + e.to_node + "." + e.to_port + "): " + reason,
                       "Match port dtypes and tensor ranks (" + fp->dtype + " " +
                           format_shape(*fp) + " vs " + tp->dtype + " " + format_shape(*tp) +
                           ") or insert a conversion layer."});
      }
      if (!driven_inputs.insert({e.to_node, e.to_port}).second) {
        out.push_back({IssueSeverity::Error, e.to_node, e.id, epath + ".to_port",
                       "input port '" + e.to_node + "." + e.to_port +
                           "' already has an incoming edge",
                       "Delete one of the duplicate incoming edges into this input port."});
      }
    } else {
      // Solver mode: composition links from solver/optimizer -> cut/operator/optimizer/solver.
      if (from_spec->kind != ComponentKind::Solver &&
          from_spec->kind != ComponentKind::Optimizer) {
        out.push_back({IssueSeverity::Error, e.from_node, e.id, epath + ".from_node",
                       "solver link source '" + e.from_node + "' must be a solver or optimizer",
                       "Drag composition links starting from a 'solver' or 'optimizer' node."});
      }
      if (!is_valid_solver_role(e.role)) {
        out.push_back({IssueSeverity::Error, e.from_node, e.id, epath + ".role",
                       "invalid solver link role '" + e.role + "'",
                       "Expected role '" + default_solver_role(to_spec->kind) + "'."});
      } else if (!role_matches_kind(e.role, to_spec->kind)) {
        out.push_back({IssueSeverity::Error, e.to_node, e.id, epath + ".role",
                       "link role '" + e.role + "' does not match target kind '" +
                           kind_to_string(to_spec->kind) + "'",
                       "Use role '" + default_solver_role(to_spec->kind) + "' for a '" +
                           kind_to_string(to_spec->kind) + "' component."});
      }
    }
  }

  // Validate sub-graph group membership.
  std::set<std::string> group_ids;
  for (const auto& g : graph.groups) {
    const std::string gpath = "$.groups." + g.id;
    if (g.id.empty() || !group_ids.insert(g.id).second) {
      out.push_back({IssueSeverity::Error, "", "", gpath,
                     "duplicate or empty sub-graph group id '" + g.id + "'",
                     "Ungroup and recreate the sub-graph."});
    }
    for (const auto& nid : g.node_ids) {
      if (!node_ids.count(nid)) {
        out.push_back({IssueSeverity::Warning, "", "", gpath,
                       "sub-graph '" + g.label + "' references missing node '" + nid + "'",
                       "Ungroup or re-save to prune missing node references."});
      }
    }
  }

  // Cycle check (both ML-Model DAG and Solver composition must be acyclic).
  if (topological_order(graph).empty()) {
    out.push_back({IssueSeverity::Error, "", "", "$.edges",
                   "graph contains a cycle; graphs must be acyclic (DAG)",
                   "Select and delete one back-edge to break the cycle."});
  }

  if (graph.mode == WorkbenchMode::Solver) {
    if (solver_roots == 0) {
      out.push_back({IssueSeverity::Error, "", "", "$.nodes",
                     "solver graph needs at least one root 'solver' or 'optimizer' component",
                     "Add a solver (e.g. alns_solver, bpc_solver) or optimizer (e.g. sa_optimizer)."});
    }
    for (const auto& n : graph.nodes) {
      auto it = node_specs.find(n.id);
      if (it == node_specs.end()) continue;
      if ((it->second->kind == ComponentKind::Cut ||
           it->second->kind == ComponentKind::Operator) &&
          !nodes_with_in.count(n.id)) {
        out.push_back({IssueSeverity::Warning, n.id, "", "$.nodes." + n.id,
                       kind_to_string(it->second->kind) + " '" + n.label +
                           "' is not linked to any solver or optimizer",
                       "Drag from a solver/optimizer bottom pin to attach this component."});
      }
    }
  } else {
    if (graph.nodes.size() > 1) {
      for (const auto& n : graph.nodes) {
        if (!nodes_with_in.count(n.id) && !nodes_with_out.count(n.id)) {
          out.push_back({IssueSeverity::Warning, n.id, "", "$.nodes." + n.id,
                         "node '" + n.label + "' is disconnected",
                         "Wire an input or output port to connect this node into the DAG."});
        }
      }
    }
  }

  return out;
}

bool has_errors(const std::vector<ValidationIssue>& issues) {
  for (const auto& i : issues) {
    if (i.severity == IssueSeverity::Error) return true;
  }
  return false;
}

void auto_layout(WorkbenchGraph& graph) {
  if (graph.nodes.empty()) return;
  auto order = topological_order(graph);
  if (order.empty()) {
    for (const auto& n : graph.nodes) order.push_back(n.id);
  }
  std::map<std::string, int> depth;
  for (const auto& id : order) depth[id] = 0;
  for (const auto& id : order) {
    for (const auto& e : graph.edges) {
      if (e.from_node == id && depth.count(e.to_node)) {
        depth[e.to_node] = std::max(depth[e.to_node], depth[id] + 1);
      }
    }
  }
  std::map<int, std::vector<std::string>> layers;
  for (const auto& id : order) layers[depth[id]].push_back(id);

  for (const auto& kv : layers) {
    const int layer = kv.first;
    const auto& ids = kv.second;
    for (std::size_t idx = 0; idx < ids.size(); ++idx) {
      if (auto* n = graph.find_node_mut(ids[idx])) {
        if (graph.mode == WorkbenchMode::MlModel) {
          n->x = 40.0 + static_cast<double>(layer) * 260.0;
          n->y = 40.0 + static_cast<double>(idx) * 150.0;
        } else {
          n->x = 40.0 + static_cast<double>(idx) * 250.0;
          n->y = 40.0 + static_cast<double>(layer) * 170.0;
        }
      }
    }
  }
}

JsonValue graph_to_json(const WorkbenchGraph& graph) {
  JsonValue doc = JsonValue::make_object();
  doc.set("schema", JsonValue::make_string(kGraphSchema));
  doc.set("mode", JsonValue::make_string(mode_to_string(graph.mode)));
  doc.set("name", JsonValue::make_string(graph.name));

  JsonValue nodes = JsonValue::make_array();
  for (const auto& n : graph.nodes) {
    JsonValue no = JsonValue::make_object();
    no.set("id", JsonValue::make_string(n.id));
    no.set("component_id", JsonValue::make_string(n.component_id));
    no.set("label", JsonValue::make_string(n.label));
    no.set("x", JsonValue::make_double(n.x));
    no.set("y", JsonValue::make_double(n.y));
    no.set("params", params_map_to_json(n.params));
    nodes.array_val.push_back(std::move(no));
  }
  doc.set("nodes", std::move(nodes));

  JsonValue edges = JsonValue::make_array();
  for (const auto& e : graph.edges) {
    JsonValue eo = JsonValue::make_object();
    eo.set("id", JsonValue::make_string(e.id));
    eo.set("from_node", JsonValue::make_string(e.from_node));
    eo.set("to_node", JsonValue::make_string(e.to_node));
    if (!e.from_port.empty()) eo.set("from_port", JsonValue::make_string(e.from_port));
    if (!e.to_port.empty()) eo.set("to_port", JsonValue::make_string(e.to_port));
    if (!e.role.empty()) eo.set("role", JsonValue::make_string(e.role));
    edges.array_val.push_back(std::move(eo));
  }
  doc.set("edges", std::move(edges));

  if (!graph.groups.empty()) {
    JsonValue groups = JsonValue::make_array();
    for (const auto& g : graph.groups) {
      JsonValue go = JsonValue::make_object();
      go.set("id", JsonValue::make_string(g.id));
      go.set("label", JsonValue::make_string(g.label));
      go.set("collapsed", JsonValue::make_bool(g.collapsed));
      go.set("color", JsonValue::make_string(g.color));
      JsonValue nids = JsonValue::make_array();
      for (const auto& nid : g.node_ids) nids.array_val.push_back(JsonValue::make_string(nid));
      go.set("node_ids", std::move(nids));
      groups.array_val.push_back(std::move(go));
    }
    doc.set("groups", std::move(groups));
  }
  return doc;
}

bool parse_graph_json(const JsonValue& doc, WorkbenchGraph* out, std::string* error) {
  if (!doc.is_object() || !out) {
    if (error) *error = "graph document must be a JSON object";
    return false;
  }
  const auto* schema = doc.find("schema");
  if (!schema || !schema->is_string() || schema->str_val != kGraphSchema) {
    if (error) *error = std::string("graph schema must be '") + kGraphSchema + "'";
    return false;
  }
  const auto* mode_v = doc.find("mode");
  if (!mode_v || !mode_v->is_string()) {
    if (error) *error = "graph mode is required";
    return false;
  }
  auto mode = mode_from_string(mode_v->str_val);
  if (!mode.has_value()) {
    if (error) *error = "unknown graph mode '" + mode_v->str_val + "'";
    return false;
  }
  WorkbenchGraph g;
  g.mode = *mode;
  if (const auto* name = doc.find("name"); name && name->is_string()) g.name = name->str_val;

  const auto* nodes_v = doc.find("nodes");
  if (!nodes_v || !nodes_v->is_array()) {
    if (error) *error = "graph nodes must be an array";
    return false;
  }
  for (const auto& nv : nodes_v->array_val) {
    if (!nv.is_object()) continue;
    GraphNode n;
    if (const auto* v = nv.find("id"); v && v->is_string()) n.id = v->str_val;
    if (const auto* v = nv.find("component_id"); v && v->is_string()) n.component_id = v->str_val;
    if (const auto* v = nv.find("label"); v && v->is_string()) n.label = v->str_val;
    if (const auto* v = nv.find("x"); v && v->is_number()) n.x = v->as_number();
    if (const auto* v = nv.find("y"); v && v->is_number()) n.y = v->as_number();
    if (const auto* pv = nv.find("params"); pv && pv->is_object()) {
      for (const auto& kv : pv->object_val) n.params[kv.first] = kv.second;
    }
    g.nodes.push_back(std::move(n));
  }

  if (const auto* edges_v = doc.find("edges"); edges_v && edges_v->is_array()) {
    for (const auto& ev : edges_v->array_val) {
      if (!ev.is_object()) continue;
      GraphEdge e;
      if (const auto* v = ev.find("id"); v && v->is_string()) e.id = v->str_val;
      if (const auto* v = ev.find("from_node"); v && v->is_string()) e.from_node = v->str_val;
      if (const auto* v = ev.find("from_port"); v && v->is_string()) e.from_port = v->str_val;
      if (const auto* v = ev.find("to_node"); v && v->is_string()) e.to_node = v->str_val;
      if (const auto* v = ev.find("to_port"); v && v->is_string()) e.to_port = v->str_val;
      if (const auto* v = ev.find("role"); v && v->is_string()) e.role = v->str_val;
      g.edges.push_back(std::move(e));
    }
  }

  if (const auto* groups_v = doc.find("groups"); groups_v && groups_v->is_array()) {
    for (const auto& gv : groups_v->array_val) {
      if (!gv.is_object()) continue;
      GraphGroup grp;
      if (const auto* v = gv.find("id"); v && v->is_string()) grp.id = v->str_val;
      if (const auto* v = gv.find("label"); v && v->is_string()) grp.label = v->str_val;
      if (const auto* v = gv.find("collapsed"); v && v->is_bool()) grp.collapsed = v->bool_val;
      if (const auto* v = gv.find("color"); v && v->is_string()) grp.color = v->str_val;
      if (const auto* nids = gv.find("node_ids"); nids && nids->is_array()) {
        for (const auto& nv : nids->array_val) {
          if (nv.is_string()) grp.node_ids.push_back(nv.str_val);
        }
      }
      g.groups.push_back(std::move(grp));
    }
  }

  *out = std::move(g);
  return true;
}

bool load_graph_text(const std::string& text, WorkbenchGraph* out, std::string* error) {
  JsonValue root;
  if (!parse_json(text, &root, error)) return false;
  return parse_graph_json(root, out, error);
}

ExportResult export_l2_config(const WorkbenchGraph& graph, const ComponentCatalog& catalog,
                              const ExportOptions& opts) {
  ExportResult res;
  res.issues = validate_graph(graph, catalog);
  if (has_errors(res.issues)) {
    res.ok = false;
    return res;
  }

  const std::string run_name =
      !opts.run_name.empty() ? opts.run_name : (!graph.name.empty() ? graph.name : "workbench_run");
  auto order = topological_order(graph);

  JsonValue cfg = JsonValue::make_object();
  cfg.set("schema", JsonValue::make_string(kRunExportSchema));
  cfg.set("mode", JsonValue::make_string(mode_to_string(graph.mode)));
  cfg.set("run_name", JsonValue::make_string(run_name));
  cfg.set("seed", JsonValue::make_int(opts.seed));
  if (!catalog.name.empty()) cfg.set("catalog", JsonValue::make_string(catalog.name));

  auto node_obj = [&](const GraphNode& n, const ComponentSpec& spec) {
    JsonValue o = JsonValue::make_object();
    o.set("id", JsonValue::make_string(n.id));
    o.set("component_id", JsonValue::make_string(spec.id));
    o.set("kind", JsonValue::make_string(kind_to_string(spec.kind)));
    o.set("factory", JsonValue::make_string(spec.factory));
    o.set("params", params_map_to_json(n.params));
    return o;
  };

  if (graph.mode == WorkbenchMode::MlModel) {
    JsonValue trainer = JsonValue::make_object();
    trainer.set("max_steps", JsonValue::make_int(opts.max_steps));
    trainer.set("eval_every", JsonValue::make_int(opts.eval_every));
    trainer.set("log_every", JsonValue::make_int(opts.log_every));
    trainer.set("clip_grad_norm", JsonValue::make_double(opts.clip_grad_norm));
    cfg.set("trainer", std::move(trainer));

    JsonValue nodes = JsonValue::make_array();
    for (const auto& nid : order) {
      const GraphNode* n = graph.find_node(nid);
      const ComponentSpec* spec = n ? catalog.find(n->component_id) : nullptr;
      if (n && spec) nodes.array_val.push_back(node_obj(*n, *spec));
    }
    cfg.set("nodes", std::move(nodes));

    JsonValue edges = JsonValue::make_array();
    for (const auto& e : graph.edges) {
      JsonValue eo = JsonValue::make_object();
      eo.set("from_node", JsonValue::make_string(e.from_node));
      eo.set("from_port", JsonValue::make_string(e.from_port));
      eo.set("to_node", JsonValue::make_string(e.to_node));
      eo.set("to_port", JsonValue::make_string(e.to_port));
      edges.array_val.push_back(std::move(eo));
    }
    cfg.set("edges", std::move(edges));
  } else {
    cfg.set("time_limit_s", JsonValue::make_double(opts.time_limit_s));

    JsonValue root_node = JsonValue::make_null();
    JsonValue cuts = JsonValue::make_array();
    JsonValue operators = JsonValue::make_array();
    JsonValue optimizers = JsonValue::make_array();
    JsonValue sub_solvers = JsonValue::make_array();
    bool have_root = false;

    for (const auto& nid : order) {
      const GraphNode* n = graph.find_node(nid);
      const ComponentSpec* spec = n ? catalog.find(n->component_id) : nullptr;
      if (!n || !spec) continue;
      if (!have_root &&
          (spec->kind == ComponentKind::Solver || spec->kind == ComponentKind::Optimizer)) {
        root_node = node_obj(*n, *spec);
        have_root = true;
        continue;
      }
      switch (spec->kind) {
        case ComponentKind::Cut: cuts.array_val.push_back(node_obj(*n, *spec)); break;
        case ComponentKind::Operator: operators.array_val.push_back(node_obj(*n, *spec)); break;
        case ComponentKind::Optimizer: optimizers.array_val.push_back(node_obj(*n, *spec)); break;
        case ComponentKind::Solver: sub_solvers.array_val.push_back(node_obj(*n, *spec)); break;
        default: break;
      }
    }
    cfg.set("root", std::move(root_node));
    cfg.set("cuts", std::move(cuts));
    cfg.set("operators", std::move(operators));
    cfg.set("optimizers", std::move(optimizers));
    cfg.set("sub_solvers", std::move(sub_solvers));

    JsonValue links = JsonValue::make_array();
    for (const auto& e : graph.edges) {
      JsonValue lo = JsonValue::make_object();
      lo.set("from_node", JsonValue::make_string(e.from_node));
      lo.set("to_node", JsonValue::make_string(e.to_node));
      lo.set("role", JsonValue::make_string(e.role));
      links.array_val.push_back(std::move(lo));
    }
    cfg.set("links", std::move(links));
  }

  if (!graph.groups.empty()) {
    JsonValue groups = JsonValue::make_array();
    for (const auto& g : graph.groups) {
      JsonValue go = JsonValue::make_object();
      go.set("id", JsonValue::make_string(g.id));
      go.set("label", JsonValue::make_string(g.label));
      JsonValue nids = JsonValue::make_array();
      for (const auto& nid : g.node_ids) nids.array_val.push_back(JsonValue::make_string(nid));
      go.set("node_ids", std::move(nids));
      groups.array_val.push_back(std::move(go));
    }
    cfg.set("groups", std::move(groups));
  }

  res.ok = true;
  res.json_text = dump_json(cfg, 2);
  res.config = std::move(cfg);
  return res;
}

ExportResult build_l2_launch_payload(const WorkbenchGraph& graph, const ComponentCatalog& catalog,
                                     const ExportOptions& opts, bool dry_run, bool gpu) {
  ExportResult exp = export_l2_config(graph, catalog, opts);
  if (!exp.ok) return exp;
  JsonValue body = JsonValue::make_object();
  body.set("spec", exp.config);
  body.set("dry_run", JsonValue::make_bool(dry_run));
  body.set("gpu", JsonValue::make_bool(gpu));
  exp.config = std::move(body);
  exp.json_text = dump_json(exp.config, 2);
  return exp;
}

std::map<std::string, NodeRunState> derive_node_statuses(
    const WorkbenchGraph& graph, const std::string& run_status,
    const std::vector<std::string>& log_lines) {
  std::map<std::string, NodeRunState> out;
  const NodeRunState base = node_run_state_from_run_status(run_status);
  for (const auto& n : graph.nodes) out[n.id] = base;

  // Parse explicit per-node status markers in log lines: "[node:<id>] <state>"
  for (const auto& line : log_lines) {
    const std::size_t pos = line.find("[node:");
    if (pos == std::string::npos) continue;
    const std::size_t close = line.find(']', pos + 6);
    if (close == std::string::npos) continue;
    const std::string nid = line.substr(pos + 6, close - (pos + 6));
    if (!out.count(nid)) continue;
    std::string rest = line.substr(close + 1);
    while (!rest.empty() && (rest.front() == ' ' || rest.front() == ':' || rest.front() == '\t')) {
      rest.erase(rest.begin());
    }
    const std::size_t sp = rest.find_first_of(" \t\r\n");
    const std::string tok = (sp == std::string::npos) ? rest : rest.substr(0, sp);
    const NodeRunState parsed = node_run_state_from_run_status(tok);
    if (parsed != NodeRunState::Idle || tok == "idle") {
      out[nid] = parsed;
    }
  }
  return out;
}

WorkbenchGraph make_ml_starter_graph(const ComponentCatalog& catalog) {
  WorkbenchGraph g;
  g.mode = WorkbenchMode::MlModel;
  g.name = "mlp_classifier_starter";
  const auto* backbone = catalog.find("mlp_backbone");
  const auto* norm = catalog.find("layer_norm");
  const auto* act = catalog.find("activation");
  const auto* head = catalog.find("classifier_head");
  if (backbone && norm && act && head) {
    g.nodes.push_back(make_node_from_spec(*backbone, "n1"));
    g.nodes.push_back(make_node_from_spec(*norm, "n2"));
    g.nodes.push_back(make_node_from_spec(*act, "n3"));
    g.nodes.push_back(make_node_from_spec(*head, "n4"));
    g.edges.push_back({"e1", "n1", "emb", "n2", "x", ""});
    g.edges.push_back({"e2", "n2", "y", "n3", "x", ""});
    g.edges.push_back({"e3", "n3", "y", "n4", "features", ""});
    auto_layout(g);
  }
  return g;
}

WorkbenchGraph make_solver_starter_graph(const ComponentCatalog& catalog) {
  WorkbenchGraph g;
  g.mode = WorkbenchMode::Solver;
  g.name = "alns_routing_starter";
  const auto* alns = catalog.find("alns_solver");
  const auto* shaw = catalog.find("shaw_destroy");
  const auto* regret = catalog.find("regret_repair");
  const auto* sa = catalog.find("sa_optimizer");
  if (alns && shaw && regret && sa) {
    g.nodes.push_back(make_node_from_spec(*alns, "n1"));
    g.nodes.push_back(make_node_from_spec(*shaw, "n2"));
    g.nodes.push_back(make_node_from_spec(*regret, "n3"));
    g.nodes.push_back(make_node_from_spec(*sa, "n4"));
    g.edges.push_back({"e1", "n1", "", "n2", "", "uses_operator"});
    g.edges.push_back({"e2", "n1", "", "n3", "", "uses_operator"});
    g.edges.push_back({"e3", "n1", "", "n4", "", "uses_optimizer"});
    auto_layout(g);
  }
  return g;
}

}  // namespace rp::dashboard::workbench
