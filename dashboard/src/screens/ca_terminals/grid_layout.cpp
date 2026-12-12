#include "grid_layout.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>

namespace rp::dashboard::ca_terminals {

namespace {

using json_util::JsonObject;
using json_util::JsonValue;

// JavaScript's Math.round (half up).
int js_round(double v) { return static_cast<int>(std::floor(v + 0.5)); }

std::string base36(unsigned long long v) {
  if (v == 0) return "0";
  std::string out;
  while (v) {
    out.insert(out.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[v % 36]);
    v /= 36;
  }
  return out;
}

bool matches(const LayoutNode& leaf, const std::string& id_or_harness) {
  return leaf.id == id_or_harness || leaf.harness == id_or_harness;
}

NodePtr with_children(const LayoutNode& split, NodePtr first, NodePtr second) {
  if (first == split.first && second == split.second) return nullptr;  // unchanged
  auto copy = std::make_shared<LayoutNode>(split);
  copy->first = std::move(first);
  copy->second = std::move(second);
  return copy;
}

}  // namespace

NodePtr make_leaf(std::string id, std::string harness) {
  auto leaf = std::make_shared<LayoutNode>();
  leaf->type = LayoutNode::Type::kLeaf;
  leaf->id = std::move(id);
  leaf->harness = std::move(harness);
  return leaf;
}

NodePtr make_split(std::string id, std::string direction, double ratio, NodePtr first,
                   NodePtr second) {
  auto split = std::make_shared<LayoutNode>();
  split->type = LayoutNode::Type::kSplit;
  split->id = std::move(id);
  split->direction = std::move(direction);
  split->ratio = ratio;
  split->first = std::move(first);
  split->second = std::move(second);
  return split;
}

double clamp_ratio(double ratio, double min, double max) {
  if (std::isnan(ratio)) return 0.5;
  return std::max(min, std::min(max, ratio));
}

std::string generate_node_id(const std::string& prefix) {
  static unsigned long long counter = 0;
  ++counter;
  const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                      std::chrono::system_clock::now().time_since_epoch())
                      .count();
  return prefix + "-" + base36(static_cast<unsigned long long>(ms)) + "-" + base36(counter);
}

ComputedLayout compute_rects(const NodePtr& root, const Rect& bounds, int thickness) {
  ComputedLayout out;
  if (!root || bounds.width <= 0 || bounds.height <= 0) return out;
  struct Walker {
    ComputedLayout& out;
    int thickness;
    void walk(const NodePtr& node, const Rect& b) {
      if (node->is_leaf()) {
        out.leaves.push_back({node, b});
        return;
      }
      const double ratio = clamp_ratio(node->ratio, 0.05, 0.95);
      Rect first, splitter, second;
      if (node->direction == "row") {
        const int avail = std::max(0, b.width - thickness);
        const int first_w = js_round(avail * ratio);
        const int second_w = std::max(0, avail - first_w);
        first = {b.x, b.y, first_w, b.height};
        splitter = {b.x + first_w, b.y, thickness, b.height};
        second = {b.x + first_w + thickness, b.y, second_w, b.height};
      } else {
        const int avail = std::max(0, b.height - thickness);
        const int first_h = js_round(avail * ratio);
        const int second_h = std::max(0, avail - first_h);
        first = {b.x, b.y, b.width, first_h};
        splitter = {b.x, b.y + first_h, b.width, thickness};
        second = {b.x, b.y + first_h + thickness, b.width, second_h};
      }
      out.splitters.push_back({node->id, node->direction, splitter, node, b});
      walk(node->first, first);
      walk(node->second, second);
    }
  } walker{out, thickness};
  walker.walk(root, bounds);
  return out;
}

std::vector<NodePtr> collect_leaves(const NodePtr& root) {
  std::vector<NodePtr> out;
  if (!root) return out;
  if (root->is_leaf()) return {root};
  for (const NodePtr& child : {root->first, root->second}) {
    auto sub = collect_leaves(child);
    out.insert(out.end(), sub.begin(), sub.end());
  }
  return out;
}

NodePtr find_leaf(const NodePtr& root, const std::string& id_or_harness) {
  if (!root) return nullptr;
  if (root->is_leaf()) return matches(*root, id_or_harness) ? root : nullptr;
  if (NodePtr hit = find_leaf(root->first, id_or_harness)) return hit;
  return find_leaf(root->second, id_or_harness);
}

bool has_harness(const NodePtr& root, const std::string& harness) {
  return find_leaf(root, harness) != nullptr;
}

InsertResult insert_leaf(const NodePtr& root, const std::string& harness,
                         const std::string& target_leaf_id, const std::string& direction,
                         const std::string& leaf_id) {
  const std::string new_id = leaf_id.empty() ? generate_node_id("leaf-" + harness) : leaf_id;
  NodePtr new_leaf = make_leaf(new_id, harness);
  if (!root) return {new_leaf, new_id};

  std::string target = target_leaf_id;
  std::string dir = direction;
  if (target.empty()) {
    const auto leaves = compute_rects(root, {0, 0, 1000, 1000}).leaves;
    if (!leaves.empty()) {
      const LeafRect* largest = &leaves.front();
      long max_area = static_cast<long>(largest->rect.width) * largest->rect.height;
      for (std::size_t i = 1; i < leaves.size(); ++i) {
        const long area = static_cast<long>(leaves[i].rect.width) * leaves[i].rect.height;
        if (area > max_area) {
          max_area = area;
          largest = &leaves[i];
        }
      }
      target = largest->node->id;
      if (dir.empty()) dir = largest->rect.width >= largest->rect.height ? "row" : "col";
    }
  }

  struct Replacer {
    const std::string& target;
    const std::string& dir;
    const NodePtr& new_leaf;
    NodePtr replace(const NodePtr& node) {
      if (node->is_leaf()) {
        if (node->id == target || target.empty()) {
          return make_split(generate_node_id("split"), dir.empty() ? "row" : dir, 0.5, node,
                            new_leaf);
        }
        return node;
      }
      NodePtr first = replace(node->first);
      NodePtr second = replace(node->second);
      NodePtr changed = with_children(*node, first, second);
      return changed ? changed : node;
    }
  } replacer{target, dir, new_leaf};
  return {replacer.replace(root), new_id};
}

NodePtr remove_leaf(const NodePtr& root, const std::string& id_or_harness) {
  if (!root) return nullptr;
  if (root->is_leaf()) return matches(*root, id_or_harness) ? nullptr : root;
  if (root->first->is_leaf() && matches(*root->first, id_or_harness)) return root->second;
  if (root->second->is_leaf() && matches(*root->second, id_or_harness)) return root->first;
  NodePtr first = remove_leaf(root->first, id_or_harness);
  NodePtr second = remove_leaf(root->second, id_or_harness);
  if (!first) return second;
  if (!second) return first;
  NodePtr changed = with_children(*root, first, second);
  return changed ? changed : root;
}

NodePtr resize_split(const NodePtr& root, const std::string& split_id, double ratio, double min,
                     double max) {
  if (!root || root->is_leaf()) return root;
  if (root->id == split_id) {
    auto copy = std::make_shared<LayoutNode>(*root);
    copy->ratio = clamp_ratio(ratio, min, max);
    return copy;
  }
  NodePtr changed = with_children(*root, resize_split(root->first, split_id, ratio, min, max),
                                  resize_split(root->second, split_id, ratio, min, max));
  return changed ? changed : root;
}

NodePtr swap_leaves(const NodePtr& root, const std::string& a, const std::string& b) {
  NodePtr leaf_a = find_leaf(root, a);
  NodePtr leaf_b = find_leaf(root, b);
  if (!leaf_a || !leaf_b || leaf_a->id == leaf_b->id) return root;
  struct Swapper {
    NodePtr a, b;
    NodePtr walk(const NodePtr& node) {
      if (node->is_leaf()) {
        if (node->id == a->id) return b;
        if (node->id == b->id) return a;
        return node;
      }
      NodePtr changed = with_children(*node, walk(node->first), walk(node->second));
      return changed ? changed : node;
    }
  } swapper{leaf_a, leaf_b};
  return swapper.walk(root);
}

NodePtr move_leaf(const NodePtr& root, const std::string& source, const std::string& target,
                  DropEdge edge) {
  NodePtr src = find_leaf(root, source);
  NodePtr dst = find_leaf(root, target);
  if (!src || !dst || src->id == dst->id || edge == DropEdge::kCenter) return root;
  NodePtr without = remove_leaf(root, src->id);
  if (!without) return root;
  const std::string direction = edge == DropEdge::kLeft || edge == DropEdge::kRight ? "row" : "col";
  const bool source_first = edge == DropEdge::kLeft || edge == DropEdge::kTop;
  struct Inserter {
    NodePtr src;
    std::string target_id;
    std::string direction;
    bool source_first;
    NodePtr walk(const NodePtr& node) {
      if (node->is_leaf()) {
        if (node->id == target_id) {
          return make_split(generate_node_id("split"), direction, 0.5, source_first ? src : node,
                            source_first ? node : src);
        }
        return node;
      }
      NodePtr changed = with_children(*node, walk(node->first), walk(node->second));
      return changed ? changed : node;
    }
  } inserter{src, dst->id, direction, source_first};
  return inserter.walk(without);
}

NodePtr stamp_leaf(const NodePtr& root, const std::string& leaf_id, const LeafPatch& patch) {
  if (!root) return root;
  if (root->is_leaf()) {
    if (root->id != leaf_id) return root;
    auto copy = std::make_shared<LayoutNode>(*root);
    if (patch.kind) copy->kind = patch.kind;
    if (patch.url) copy->url = patch.url;
    if (patch.harness) copy->harness = *patch.harness;
    if (patch.cwd) copy->cwd = patch.cwd;
    if (patch.model_path) copy->model_path = patch.model_path;
    if (patch.port) copy->port = patch.port;
    return copy;
  }
  NodePtr changed = with_children(*root, stamp_leaf(root->first, leaf_id, patch),
                                  stamp_leaf(root->second, leaf_id, patch));
  return changed ? changed : root;
}

bool is_web_harness(const std::string& harness) { return harness == "deepseek"; }

bool is_browser_leaf(const LayoutNode& leaf) {
  if (leaf.kind == std::optional<std::string>("browser") || leaf.harness == kBrowserHarness) return true;
  return leaf.kind == std::optional<std::string>("web_app") && leaf.url && !leaf.url->empty();
}

bool nodes_equal(const NodePtr& a, const NodePtr& b) {
  if (a == b) return true;
  if (!a || !b || a->type != b->type || a->id != b->id) return false;
  if (a->is_leaf()) {
    return a->harness == b->harness && a->cwd == b->cwd && a->kind == b->kind && a->url == b->url &&
           a->port == b->port && a->model_path == b->model_path;
  }
  return a->direction == b->direction && a->ratio == b->ratio && nodes_equal(a->first, b->first) &&
         nodes_equal(a->second, b->second);
}

JsonValue layout_to_json(const NodePtr& root) {
  if (!root) return JsonValue(nullptr);
  JsonObject obj;
  obj["id"] = root->id;
  if (root->is_leaf()) {
    obj["type"] = "leaf";
    obj["harness"] = root->harness;
    if (root->cwd) obj["cwd"] = *root->cwd;
    if (root->kind) obj["kind"] = *root->kind;
    if (root->url) obj["url"] = *root->url;
    if (root->port) {
      const double p = *root->port;
      obj["port"] = (std::floor(p) == p && std::fabs(p) < 9.0e15) ? JsonValue(static_cast<int64_t>(p))
                                                                  : JsonValue(p);
    }
    if (root->model_path) obj["modelPath"] = *root->model_path;
  } else {
    obj["type"] = "split";
    obj["direction"] = root->direction;
    obj["ratio"] = root->ratio;
    obj["first"] = layout_to_json(root->first);
    obj["second"] = layout_to_json(root->second);
  }
  return JsonValue(std::move(obj));
}

NodePtr layout_from_json(const JsonValue& value) {
  const JsonObject* obj = value.as_object();
  if (!obj) return nullptr;
  auto get = [&](const char* key) -> const JsonValue* {
    auto it = obj->find(key);
    return it == obj->end() ? nullptr : &it->second;
  };
  auto opt_string = [&](const char* key, std::optional<std::string>& out) {
    const JsonValue* v = get(key);
    if (!v) return true;  // undefined
    if (!v->is_string()) return false;
    out = v->as_string();
    return true;
  };
  const JsonValue* type = get("type");
  const JsonValue* id = get("id");
  if (!type || !type->is_string() || !id || !id->is_string()) return nullptr;
  if (type->as_string() == "leaf") {
    const JsonValue* harness = get("harness");
    if (!harness || !harness->is_string()) return nullptr;
    auto leaf = std::make_shared<LayoutNode>();
    leaf->id = id->as_string();
    leaf->harness = harness->as_string();
    if (!opt_string("cwd", leaf->cwd) || !opt_string("url", leaf->url) ||
        !opt_string("modelPath", leaf->model_path) || !opt_string("kind", leaf->kind)) {
      return nullptr;
    }
    if (leaf->kind && *leaf->kind != "terminal" && *leaf->kind != "browser" &&
        *leaf->kind != "web_app") {
      return nullptr;
    }
    if (const JsonValue* port = get("port")) {
      if (!port->is_number()) return nullptr;
      leaf->port = port->as_double();
    }
    return leaf;
  }
  if (type->as_string() == "split") {
    const JsonValue* direction = get("direction");
    const JsonValue* ratio = get("ratio");
    if (!direction || !direction->is_string() ||
        (direction->as_string() != "row" && direction->as_string() != "col") || !ratio ||
        !ratio->is_number()) {
      return nullptr;
    }
    const JsonValue* first = get("first");
    const JsonValue* second = get("second");
    NodePtr a = first ? layout_from_json(*first) : nullptr;
    NodePtr b = second ? layout_from_json(*second) : nullptr;
    if (!a || !b) return nullptr;
    return make_split(id->as_string(), direction->as_string(), ratio->as_double(), a, b);
  }
  return nullptr;
}

std::string serialize_layout(const NodePtr& root) {
  return root ? json_util::json_stringify(layout_to_json(root)) : std::string();
}

NodePtr deserialize_layout(const std::string& raw) {
  if (raw.find_first_not_of(" \t\r\n") == std::string::npos) return nullptr;
  JsonValue value;
  if (!json_util::json_parse(raw, value)) return nullptr;
  return layout_from_json(value);
}

const std::vector<std::string>& all_harnesses() {
  static const std::vector<std::string> kAll = {"grok", "chat",   "claude", "gemini", "muse",
                                                "cursor", "qwen", "kimi",   "hermes", "deepseek"};
  return kAll;
}

std::string display_name(const std::string& harness) {
  static const std::vector<std::pair<std::string, std::string>> kNames = {
      {"grok", "Grok"},       {"chat", "Codex"},       {"claude", "Claude"},
      {"gemini", "Gemini"},   {"muse", "Muse"},        {"cursor", "Cursor"},
      {"qwen", "Qwen"},       {"kimi", "Kimi"},        {"hermes", "Hermes"},
      {"deepseek", "DeepSeek"}, {"browser", "DeepSeek GUI"}, {"llamacpp", "llama.cpp"},
      {"shell", "Shell"},
  };
  for (const auto& [id, name] : kNames) {
    if (id == harness) return name;
  }
  return harness;
}

std::string llamacpp_base_url(int port) {
  return std::string("http://") + kLlamaServerHost + ":" + std::to_string(port);
}

std::vector<std::string> llama_server_launch_args(int port, const std::string& model_path) {
  return {"--host", kLlamaServerHost, "--port", std::to_string(port), "-m", model_path};
}

std::string terminal_session_id(const std::string& harness, const std::string& workspace,
                                const std::string& instance_key) {
  std::string id = "harness-terminal:" + harness + ":" + workspace;
  if (!instance_key.empty()) id += ":" + instance_key;
  return id;
}

std::optional<CanvasSize> parse_canvas_size(const JsonValue& value) {
  const JsonValue* w = value.find("width");
  const JsonValue* h = value.find("height");
  if (!value.is_object() || !w || !h || !w->is_number() || !h->is_number()) return std::nullopt;
  const double width = w->as_double();
  const double height = h->as_double();
  if (!std::isfinite(width) || !std::isfinite(height) || width <= 0 || height <= 0) {
    return std::nullopt;
  }
  return CanvasSize{std::max(kMinCanvasWidth, js_round(width)),
                    std::min(kMaxCanvasHeight, std::max(kMinCanvasHeight, js_round(height)))};
}

}  // namespace rp::dashboard::ca_terminals
