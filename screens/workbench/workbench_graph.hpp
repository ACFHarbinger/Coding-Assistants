#pragma once

// Qt-free graph model, L0 validation (with actionable hints), sub-graph
// grouping, multi-select clipboard copy/paste, undo/redo history, auto-layout,
// graph save/load (`rp-workbench-graph@1`), L2-runnable config export
// (`rp-workbench-run@1`), and per-node live run status helpers (L3 + Lane 22).

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/screens/workbench/workbench_json.hpp"
#include "dashboard/screens/workbench/workbench_spec.hpp"

namespace rp::dashboard::workbench {

inline constexpr const char* kGraphSchema = "rp-workbench-graph@1";
inline constexpr const char* kRunExportSchema = "rp-workbench-run@1";

enum class WorkbenchMode {
  MlModel,  // DAG of `model` / `layer` components connected by typed tensor ports.
  Solver,   // Composition of `solver` / `optimizer` / `cut` / `operator` (no tensor ports per L0).
};

enum class IssueSeverity {
  Error,
  Warning,
};

enum class NodeRunState {
  Idle,
  Queued,
  Running,
  Done,
  Failed,
  Cancelled,
};

struct ValidationIssue {
  IssueSeverity severity = IssueSeverity::Error;
  std::string node_id;
  std::string edge_id;
  std::string path;
  std::string message;
  std::string hint;  // Actionable L0 suggestion for fixing this issue.
};

struct GraphNode {
  std::string id;            // Unique node instance id, e.g. "n1"
  std::string component_id;  // References ComponentSpec::id in the active catalog
  std::string label;         // Display label (defaults to ComponentSpec::name)
  double x = 0.0;
  double y = 0.0;
  std::map<std::string, JsonValue> params;
};

struct GraphEdge {
  std::string id;         // Unique edge id, e.g. "e1"
  std::string from_node;  // Source node id
  std::string from_port;  // ML-Model mode: output port name (must be empty in Solver mode!)
  std::string to_node;    // Target node id
  std::string to_port;    // ML-Model mode: input port name (must be empty in Solver mode!)
  std::string role;       // Solver mode: "uses_cut" | "uses_operator" | "uses_optimizer" | "sub_solver"
};

struct GraphGroup {
  std::string id;                    // Unique group id, e.g. "g1"
  std::string label;                 // Display title for the sub-graph frame
  std::vector<std::string> node_ids; // Member node IDs
  bool collapsed = false;
  std::string color = "#3a2e52";
};

struct WorkbenchGraph {
  WorkbenchMode mode = WorkbenchMode::MlModel;
  std::string name = "untitled";
  std::vector<GraphNode> nodes;
  std::vector<GraphEdge> edges;
  std::vector<GraphGroup> groups;

  const GraphNode* find_node(const std::string& id) const;
  GraphNode* find_node_mut(const std::string& id);
  const GraphEdge* find_edge(const std::string& id) const;
  const GraphGroup* find_group(const std::string& id) const;
  GraphGroup* find_group_mut(const std::string& id);
  std::string next_node_id() const;
  std::string next_edge_id() const;
  std::string next_group_id() const;
};

struct GraphClipboard {
  WorkbenchMode mode = WorkbenchMode::MlModel;
  std::vector<GraphNode> nodes;
  std::vector<GraphEdge> edges;
  std::vector<GraphGroup> groups;

  bool empty() const { return nodes.empty(); }
};

class WorkbenchHistory {
 public:
  explicit WorkbenchHistory(std::size_t max_depth = 100) : max_depth_(max_depth) {}

  void clear();
  void push(const WorkbenchGraph& snapshot, std::string description = "");
  bool can_undo() const { return !undo_stack_.empty(); }
  bool can_redo() const { return !redo_stack_.empty(); }
  std::string undo_label() const;
  std::string redo_label() const;

  bool undo(WorkbenchGraph* current);
  bool redo(WorkbenchGraph* current);

 private:
  struct Entry {
    WorkbenchGraph graph;
    std::string label;
  };
  std::size_t max_depth_ = 100;
  std::vector<Entry> undo_stack_;
  std::vector<Entry> redo_stack_;
};

struct ExportOptions {
  std::string run_name;
  std::int64_t seed = 42;
  // ML-Model mode trainer defaults matching pipeline/configs/train/config.yaml.
  std::int64_t max_steps = 300;
  std::int64_t eval_every = 10;
  std::int64_t log_every = 1;
  double clip_grad_norm = 5.0;
  // Solver mode defaults.
  double time_limit_s = 60.0;
};

struct ExportResult {
  bool ok = false;
  JsonValue config;
  std::string json_text;
  std::vector<ValidationIssue> issues;
};

std::string mode_to_string(WorkbenchMode mode);
std::optional<WorkbenchMode> mode_from_string(const std::string& s);
std::string node_run_state_to_string(NodeRunState state);
NodeRunState node_run_state_from_run_status(const std::string& run_status);

// Default solver composition role for a target component kind.
std::string default_solver_role(ComponentKind target_kind);

// Build a GraphNode with all default L0 params populated from `spec`.
GraphNode make_node_from_spec(const ComponentSpec& spec, std::string instance_id, double x = 0.0,
                              double y = 0.0);

// Sub-graph grouping helpers.
std::string create_group(WorkbenchGraph& graph, const std::vector<std::string>& node_ids,
                         const std::string& label = "");
bool ungroup(WorkbenchGraph& graph, const std::string& group_id);
void prune_empty_groups(WorkbenchGraph& graph);

// Multi-select clipboard copy/paste (remaps IDs and offsets coordinates).
GraphClipboard copy_selection(const WorkbenchGraph& graph,
                              const std::vector<std::string>& node_ids);
std::vector<std::string> paste_clipboard(WorkbenchGraph& graph, const GraphClipboard& clip,
                                         double dx = 36.0, double dy = 36.0);

// Check dtype & shape compatibility between an `out` port and an `in` port.
bool ports_compatible(const PortSpec& out_port, const PortSpec& in_port,
                      std::string* reason = nullptr);

// Validate the entire graph against the L0 catalog and active mode rules.
std::vector<ValidationIssue> validate_graph(const WorkbenchGraph& graph,
                                            const ComponentCatalog& catalog);

bool has_errors(const std::vector<ValidationIssue>& issues);

// Topological order of node IDs (returns empty vector if cyclic).
std::vector<std::string> topological_order(const WorkbenchGraph& graph);

// Assign clean layered coordinates (left-to-right for ML-Model, top-to-bottom for Solver).
void auto_layout(WorkbenchGraph& graph);

// Graph persistence (`rp-workbench-graph@1`).
JsonValue graph_to_json(const WorkbenchGraph& graph);
bool parse_graph_json(const JsonValue& doc, WorkbenchGraph* out, std::string* error = nullptr);
bool load_graph_text(const std::string& text, WorkbenchGraph* out, std::string* error = nullptr);

// Export L2-runnable config (`rp-workbench-run@1`). Refuses if validation has any Error.
ExportResult export_l2_config(const WorkbenchGraph& graph, const ComponentCatalog& catalog,
                              const ExportOptions& opts = {});

// Build the POST /workbench/runs request body wrapping `rp-workbench-run@1` (dry_run=true default).
ExportResult build_l2_launch_payload(const WorkbenchGraph& graph, const ComponentCatalog& catalog,
                                     const ExportOptions& opts = {}, bool dry_run = true,
                                     bool gpu = false);

// Map L2 run status + optional log lines (`[node:<id>] <state>`) into per-node states.
std::map<std::string, NodeRunState> derive_node_statuses(
    const WorkbenchGraph& graph, const std::string& run_status,
    const std::vector<std::string>& log_lines = {});

// Ready-to-run starter graphs for both modes.
WorkbenchGraph make_ml_starter_graph(const ComponentCatalog& catalog);
WorkbenchGraph make_solver_starter_graph(const ComponentCatalog& catalog);

}  // namespace rp::dashboard::workbench
