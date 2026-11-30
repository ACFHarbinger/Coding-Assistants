#pragma once

// Research / Graphs: Qt-free model of a ComfyUI API-format workflow.
//
// API format (image-gen guide §12, §12.3) is a JSON object of node id to
// {"class_type", "inputs", optional "_meta": {"title"}}. An input whose value
// is [node_id, output_index] is a link; anything else is a literal widget
// value. The browser "Save" file (UI format: top-level "nodes"/"links"
// arrays) and this repo's segment templates ("format": "rp-comfy-segments@1")
// are refused with a message that says what to do instead.
//
// The document is kept as order-preserving JSON so Save As writes back the
// same node ids, member order, number spellings and untouched fields.

#include <map>
#include <string>
#include <vector>

#include "dashboard/screens/research/graphs/research_graphs_json.hpp"

namespace rp::dashboard::research_graphs {

// ---------------------------------------------------------------------------
// object_info (GET /object_info) — optional type information.
// ---------------------------------------------------------------------------
struct InputSpec {
  std::string name;
  std::string type;                  // "INT", "FLOAT", "STRING", "BOOLEAN", "MODEL", "COMBO", ...
  bool required = false;
  std::vector<std::string> choices;  // non-empty for combo inputs
  bool has_min = false;
  bool has_max = false;
  double min = 0;
  double max = 0;
  double step = 0;
  bool multiline = false;
};

struct ClassSpec {
  std::string name;
  std::string display_name;
  std::string category;
  std::vector<std::string> outputs;       // output types in index order
  std::vector<std::string> output_names;  // may be empty
  std::vector<InputSpec> inputs;          // required first, then optional
  bool output_node = false;

  const InputSpec* input(const std::string& n) const;
};

struct ObjectInfo {
  std::map<std::string, ClassSpec> classes;
  bool empty() const { return classes.empty(); }
  const ClassSpec* find(const std::string& class_type) const;
};

bool parse_object_info(const std::string& json_text, ObjectInfo* out, std::string* error);
bool parse_object_info(const JsonValue& root, ObjectInfo* out, std::string* error);

// ---------------------------------------------------------------------------
// Workflow model
// ---------------------------------------------------------------------------
enum class LiteralType { Int, Float, Bool, String, Null, Other };

enum class NodeCategory { Loader, Conditioning, Sampling, LatentImage, Adapter, Output, Other };

const char* category_name(NodeCategory c);
const char* literal_type_name(LiteralType t);

struct GraphInput {
  std::string name;
  bool is_link = false;
  // Link inputs.
  std::string link_node;
  long long link_output = 0;
  // Literal inputs.
  LiteralType type = LiteralType::Other;
  std::string display;  // decoded string / literal text / compact JSON
};

struct GraphNode {
  std::string id;
  std::string class_type;
  std::string title;  // _meta.title when present, else empty
  std::vector<GraphInput> inputs;
  NodeCategory category = NodeCategory::Other;

  const GraphInput* input(const std::string& n) const;
  std::string label() const { return title.empty() ? class_type : title; }
};

struct GraphEdge {
  std::string from_node;
  long long from_output = 0;
  std::string to_node;
  std::string to_input;
};

class Workflow {
 public:
  // Nodes in document order.
  const std::vector<GraphNode>& nodes() const { return nodes_; }
  const std::vector<GraphEdge>& edges() const { return edges_; }
  const GraphNode* node(const std::string& id) const;
  int node_index(const std::string& id) const;

  const JsonValue& document() const { return doc_; }
  const JsonValue& original() const { return original_; }

  // Literal edit with type preservation. `text` is parsed according to the
  // input's current literal type: Int rejects fractions, Float accepts "2"
  // and stores "2.0", Bool accepts true/false/1/0, String stores as-is.
  bool set_literal(const std::string& node_id, const std::string& input, const std::string& text,
                   std::string* error);

  // Re-baseline the diff (after a successful save).
  void mark_saved() { original_ = doc_; }

  std::string serialize() const { return serialize_json(doc_); }

  // Internal: rebuild nodes_/edges_ from doc_.
  void rebuild(const ObjectInfo* info = nullptr);
  void apply_categories(const ObjectInfo* info);

 private:
  friend bool parse_workflow(const std::string&, Workflow*, std::string*);
  JsonValue doc_;
  JsonValue original_;
  std::vector<GraphNode> nodes_;
  std::vector<GraphEdge> edges_;
};

enum class FileFormat { Api, Ui, Segments, Unknown };

// Detects the shape of a parsed document without validating it.
FileFormat detect_format(const JsonValue& root);

// Parses API-format text. On failure `error` says why, including the UI-format
// and segment-template refusals.
bool parse_workflow(const std::string& text, Workflow* out, std::string* error);

// Category from the class name, refined by object_info's category when known.
NodeCategory classify_node(const std::string& class_type, const ClassSpec* spec);

// ---------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------
enum class Severity { Error, Warning };

struct Issue {
  Severity severity = Severity::Error;
  std::string node_id;
  std::string input;  // may be empty
  std::string message;
};

// Structural checks always; type checks (unknown class, output index range,
// missing required inputs, combo choices) only when `info` is non-null and
// non-empty. Issues are ordered by document node order.
std::vector<Issue> validate(const Workflow& wf, const ObjectInfo* info);
bool has_errors(const std::vector<Issue>& issues);
std::string format_issue(const Issue& issue);

// ---------------------------------------------------------------------------
// Layout
// ---------------------------------------------------------------------------
struct LayoutParams {
  double node_width = 240;
  double header_height = 46;
  double row_height = 18;
  double h_gap = 90;
  double v_gap = 28;
};

struct NodeLayout {
  std::string id;
  int layer = 0;
  int row = 0;
  double x = 0;
  double y = 0;
  double width = 0;
  double height = 0;
};

// Layered left-to-right layout: layer = longest path from a source, rows by
// predecessor barycentre with natural id order as tie-break. Cycles are
// broken deterministically. Output order matches wf.nodes().
std::vector<NodeLayout> layout_workflow(const Workflow& wf, const LayoutParams& params = {});
// Height for max(inputs, output_rows) rows; output_rows is the number of
// output ports drawn on the right edge.
double node_height(const GraphNode& node, const LayoutParams& params, int output_rows = 0);

// Output ports a node needs: highest linked output index + 1 (0 when unused).
int used_output_count(const Workflow& wf, const std::string& node_id);

// "2" < "10" < "a"; ids compare numerically when both are integers.
bool natural_id_less(const std::string& a, const std::string& b);

// ---------------------------------------------------------------------------
// Diff
// ---------------------------------------------------------------------------
struct InputChange {
  std::string node_id;
  std::string class_type;
  std::string input;
  std::string before;  // compact JSON, empty when absent
  std::string after;
};

std::vector<InputChange> diff_inputs(const JsonValue& before, const JsonValue& after);
std::vector<InputChange> diff_against_original(const Workflow& wf);
std::string format_change(const InputChange& c);

}  // namespace rp::dashboard::research_graphs
