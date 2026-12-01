#pragma once

// Qt-free graph model, L0 validation, auto-layout, graph save/load
// (`rp-workbench-graph@1`), and L2-runnable config export (`rp-workbench-run@1`)
// for the ML/Optimization Workbench (L3).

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

struct ValidationIssue {
  IssueSeverity severity = IssueSeverity::Error;
  std::string node_id;
  std::string edge_id;
  std::string path;
  std::string message;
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

struct WorkbenchGraph {
  WorkbenchMode mode = WorkbenchMode::MlModel;
  std::string name = "untitled";
  std::vector<GraphNode> nodes;
  std::vector<GraphEdge> edges;

  const GraphNode* find_node(const std::string& id) const;
  GraphNode* find_node_mut(const std::string& id);
  const GraphEdge* find_edge(const std::string& id) const;
  std::string next_node_id() const;
  std::string next_edge_id() const;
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

// Default solver composition role for a target component kind.
std::string default_solver_role(ComponentKind target_kind);

// Build a GraphNode with all default L0 params populated from `spec`.
GraphNode make_node_from_spec(const ComponentSpec& spec, std::string instance_id, double x = 0.0,
                              double y = 0.0);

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

// Ready-to-run starter graphs for both modes.
WorkbenchGraph make_ml_starter_graph(const ComponentCatalog& catalog);
WorkbenchGraph make_solver_starter_graph(const ComponentCatalog& catalog);

}  // namespace rp::dashboard::workbench
