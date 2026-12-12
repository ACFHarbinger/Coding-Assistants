#pragma once

// The tiled terminal grid's layout tree, ported from React's
// src/components/panels/terminal/layoutTree.ts, gridConstants.ts and browserUrl.ts (#295,
// #296, #301, U15). Qt-free. A tree is immutable: every operation returns a new root that
// shares the untouched branches, and returns the given root itself when nothing changes.
//
// JSON keeps the React names (`modelPath`). Unknown leaf keys are not kept on a round trip;
// control sorts the keys of a saved layout anyway.

#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "core/json/json_util.hpp"

namespace rp::dashboard::ca_terminals {

struct LayoutNode;
using NodePtr = std::shared_ptr<const LayoutNode>;

struct LayoutNode {
  enum class Type { kLeaf, kSplit };
  Type type = Type::kLeaf;
  std::string id;

  // Leaf.
  std::string harness;
  std::optional<std::string> cwd;         // per-pane working directory (imported layouts)
  std::optional<std::string> kind;        // absent or "terminal": a PTY; "browser": public GUI; "web_app": local dsh
  std::optional<std::string> url;         // browser pane address
  std::optional<double> port;             // llama.cpp listen port
  std::optional<std::string> model_path;  // llama.cpp model file ("modelPath")

  // Split.
  std::string direction;  // "row" (side by side) or "col" (stacked)
  double ratio = 0.5;
  NodePtr first, second;

  bool is_leaf() const { return type == Type::kLeaf; }
};

struct Rect {
  int x = 0, y = 0, width = 0, height = 0;
  bool operator==(const Rect& o) const {
    return x == o.x && y == o.y && width == o.width && height == o.height;
  }
};

struct LeafRect {
  NodePtr node;
  Rect rect;
};

struct SplitterInfo {
  std::string id;
  std::string direction;
  Rect rect;
  NodePtr split;
  Rect parent_bounds;
};

struct ComputedLayout {
  std::vector<LeafRect> leaves;
  std::vector<SplitterInfo> splitters;
};

enum class DropEdge { kTop, kBottom, kLeft, kRight, kCenter };

NodePtr make_leaf(std::string id, std::string harness);
NodePtr make_split(std::string id, std::string direction, double ratio, NodePtr first, NodePtr second);

double clamp_ratio(double ratio, double min = 0.1, double max = 0.9);
std::string generate_node_id(const std::string& prefix);

ComputedLayout compute_rects(const NodePtr& root, const Rect& bounds, int splitter_thickness = 6);
std::vector<NodePtr> collect_leaves(const NodePtr& root);
NodePtr find_leaf(const NodePtr& root, const std::string& id_or_harness);
bool has_harness(const NodePtr& root, const std::string& harness);

struct InsertResult {
  NodePtr tree;
  std::string leaf_id;
};
// Each call adds a new leaf. Without a target, splits the largest pane (on a 1000x1000
// canvas) along its longer side. `direction` is "row" or "col"; empty picks.
InsertResult insert_leaf(const NodePtr& root, const std::string& harness,
                         const std::string& target_leaf_id = {}, const std::string& direction = {},
                         const std::string& leaf_id = {});
NodePtr remove_leaf(const NodePtr& root, const std::string& id_or_harness);
NodePtr resize_split(const NodePtr& root, const std::string& split_id, double ratio,
                     double min = 0.1, double max = 0.9);
NodePtr swap_leaves(const NodePtr& root, const std::string& a, const std::string& b);
NodePtr move_leaf(const NodePtr& root, const std::string& source, const std::string& target,
                  DropEdge edge);  // edge is never kCenter (that is a swap)

// browserUrl.ts stampLeaf: sets the given leaf fields on one leaf.
struct LeafPatch {
  std::optional<std::string> kind, url, harness, cwd, model_path;
  std::optional<double> port;
};
NodePtr stamp_leaf(const NodePtr& root, const std::string& leaf_id, const LeafPatch& patch);
bool is_browser_leaf(const LayoutNode& leaf);
bool is_web_harness(const std::string& harness);

bool nodes_equal(const NodePtr& a, const NodePtr& b);  // deep equality

json_util::JsonValue layout_to_json(const NodePtr& root);
// isValidLayoutNode + building: nullptr when the value is not a layout tree.
NodePtr layout_from_json(const json_util::JsonValue& value);
std::string serialize_layout(const NodePtr& root);  // "" for an empty grid
NodePtr deserialize_layout(const std::string& raw);  // nullptr when invalid

// ---- gridConstants.ts ------------------------------------------------------
inline constexpr const char* kLlamaCppHarness = "llamacpp";
inline constexpr const char* kLlamaServerBin = "llama-server";
inline constexpr const char* kLlamaServerHost = "127.0.0.1";
// Not in React: a plain shell pane ($SHELL, else /bin/sh) in the workspace.
inline constexpr const char* kShellHarness = "shell";
inline constexpr const char* kBrowserHarness = "browser";

// The harness CLIs the palette offers, in React's order.
const std::vector<std::string>& all_harnesses();
std::string display_name(const std::string& harness);
std::string llamacpp_base_url(int port);
std::vector<std::string> llama_server_launch_args(int port, const std::string& model_path);
std::string terminal_session_id(const std::string& harness, const std::string& workspace,
                                const std::string& instance_key = {});

struct CanvasSize {
  int width = 0;
  int height = 0;
};
inline constexpr int kMinCanvasWidth = 360;
inline constexpr int kMinCanvasHeight = 280;
inline constexpr int kMaxCanvasHeight = 20000;
std::optional<CanvasSize> parse_canvas_size(const json_util::JsonValue& value);

}  // namespace rp::dashboard::ca_terminals
