#include "dashboard/screens/research/graphs/research_graphs_core.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cmath>
#include <limits>
#include <set>
#include <system_error>
#include <utility>

namespace rp::dashboard::research_graphs {

namespace {

std::string lower(std::string s) {
  for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return s;
}

bool contains(const std::string& hay, const char* needle) { return hay.find(needle) != std::string::npos; }

std::string trim(const std::string& s) {
  size_t b = 0, e = s.size();
  while (b < e && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
  while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
  return s.substr(b, e - b);
}

bool all_digits(const std::string& s) {
  if (s.empty()) return false;
  return std::all_of(s.begin(), s.end(), [](char c) { return c >= '0' && c <= '9'; });
}

bool parse_ll(const std::string& s, long long* out) {
  auto r = std::from_chars(s.data(), s.data() + s.size(), *out);
  return r.ec == std::errc() && r.ptr == s.data() + s.size();
}

bool to_double(const std::string& s, double* out) {
  auto r = std::from_chars(s.data(), s.data() + s.size(), *out);
  return r.ec == std::errc() && r.ptr == s.data() + s.size();
}

// A well-formed link: [string node id, integer output index].
bool is_link_value(const JsonValue& v) {
  return v.is_array() && v.items.size() == 2 && v.items[0].is_string() && v.items[1].is_number() &&
         v.items[1].is_integer_literal();
}

// Two-element arrays that look like an attempted link but are not valid.
bool is_malformed_link(const JsonValue& v) {
  if (!v.is_array() || v.items.size() != 2 || is_link_value(v)) return false;
  const auto& a = v.items[0];
  const auto& b = v.items[1];
  if (a.is_string() && b.is_number()) return true;                         // ["4", 0.5]
  if (a.is_number() && a.is_integer_literal() && b.is_number()) return true;  // [4, 0]
  if (a.is_string() && b.is_string() && all_digits(b.text)) return true;   // ["4", "0"]
  return false;
}

LiteralType literal_type_of(const JsonValue& v) {
  switch (v.kind) {
    case JsonValue::Kind::Null: return LiteralType::Null;
    case JsonValue::Kind::Bool: return LiteralType::Bool;
    case JsonValue::Kind::Number: return v.is_integer_literal() ? LiteralType::Int : LiteralType::Float;
    case JsonValue::Kind::String: return LiteralType::String;
    default: return LiteralType::Other;
  }
}

std::string display_of(const JsonValue& v) {
  switch (v.kind) {
    case JsonValue::Kind::String: return v.text;
    case JsonValue::Kind::Number: return v.text;
    case JsonValue::Kind::Bool: return v.boolean ? "true" : "false";
    case JsonValue::Kind::Null: return "null";
    default: return compact_json(v);
  }
}

GraphInput make_input(const std::string& name, const JsonValue& v) {
  GraphInput in;
  in.name = name;
  if (is_link_value(v)) {
    in.is_link = true;
    in.link_node = v.items[0].text;
    long long idx = 0;
    if (!parse_ll(v.items[1].text, &idx)) idx = std::numeric_limits<long long>::max();
    in.link_output = idx;
    return in;
  }
  in.type = literal_type_of(v);
  in.display = display_of(v);
  return in;
}

std::string choice_text(const JsonValue& v) { return v.is_string() ? v.text : compact_json(v); }

void read_opts(const JsonValue* opts, InputSpec* spec) {
  if (!opts || !opts->is_object()) return;
  double d = 0;
  if (const auto* m = opts->find("min"); m && m->is_number() && to_double(m->text, &d)) {
    spec->has_min = true;
    spec->min = d;
  }
  if (const auto* m = opts->find("max"); m && m->is_number() && to_double(m->text, &d)) {
    spec->has_max = true;
    spec->max = d;
  }
  if (const auto* m = opts->find("step"); m && m->is_number() && to_double(m->text, &d)) spec->step = d;
  if (const auto* m = opts->find("multiline"); m && m->is_bool()) spec->multiline = m->boolean;
  if (const auto* m = opts->find("options"); m && m->is_array()) {
    for (const auto& c : m->items) spec->choices.push_back(choice_text(c));
  }
}

void read_input_group(const JsonValue* group, bool required, ClassSpec* cls) {
  if (!group || !group->is_object()) return;
  for (const auto& [name, def] : group->members) {
    InputSpec spec;
    spec.name = name;
    spec.required = required;
    if (def.is_array() && !def.items.empty()) {
      const JsonValue& t = def.items[0];
      if (t.is_string()) {
        spec.type = t.text;
      } else if (t.is_array()) {
        spec.type = "COMBO";
        for (const auto& c : t.items) spec.choices.push_back(choice_text(c));
      }
      if (def.items.size() > 1) read_opts(&def.items[1], &spec);
    } else if (def.is_string()) {
      spec.type = def.text;
    }
    cls->inputs.push_back(std::move(spec));
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// object_info
// ---------------------------------------------------------------------------
const InputSpec* ClassSpec::input(const std::string& n) const {
  for (const auto& i : inputs) {
    if (i.name == n) return &i;
  }
  return nullptr;
}

const ClassSpec* ObjectInfo::find(const std::string& class_type) const {
  auto it = classes.find(class_type);
  return it == classes.end() ? nullptr : &it->second;
}

bool parse_object_info(const JsonValue& root, ObjectInfo* out, std::string* error) {
  if (!root.is_object()) {
    if (error) *error = "object_info is not a JSON object";
    return false;
  }
  ObjectInfo info;
  for (const auto& [name, def] : root.members) {
    if (!def.is_object()) continue;
    ClassSpec cls;
    cls.name = name;
    if (const auto* v = def.find("display_name"); v && v->is_string()) cls.display_name = v->text;
    if (const auto* v = def.find("category"); v && v->is_string()) cls.category = v->text;
    if (const auto* v = def.find("output_node"); v && v->is_bool()) cls.output_node = v->boolean;
    if (const auto* v = def.find("output"); v && v->is_array()) {
      for (const auto& o : v->items) cls.outputs.push_back(o.is_string() ? o.text : "COMBO");
    }
    if (const auto* v = def.find("output_name"); v && v->is_array()) {
      for (const auto& o : v->items) cls.output_names.push_back(o.is_string() ? o.text : "");
    }
    if (const auto* in = def.find("input"); in && in->is_object()) {
      read_input_group(in->find("required"), true, &cls);
      read_input_group(in->find("optional"), false, &cls);
    }
    info.classes.emplace(name, std::move(cls));
  }
  *out = std::move(info);
  return true;
}

bool parse_object_info(const std::string& json_text, ObjectInfo* out, std::string* error) {
  JsonValue root;
  std::string err;
  if (!parse_json(json_text, &root, &err)) {
    if (error) *error = "object_info JSON: " + err;
    return false;
  }
  return parse_object_info(root, out, error);
}

// ---------------------------------------------------------------------------
// Names
// ---------------------------------------------------------------------------
const char* category_name(NodeCategory c) {
  switch (c) {
    case NodeCategory::Loader: return "loader";
    case NodeCategory::Conditioning: return "conditioning";
    case NodeCategory::Sampling: return "sampling";
    case NodeCategory::LatentImage: return "latent/image";
    case NodeCategory::Adapter: return "ipadapter/lora";
    case NodeCategory::Output: return "output";
    case NodeCategory::Other: return "other";
  }
  return "other";
}

const char* literal_type_name(LiteralType t) {
  switch (t) {
    case LiteralType::Int: return "int";
    case LiteralType::Float: return "float";
    case LiteralType::Bool: return "bool";
    case LiteralType::String: return "string";
    case LiteralType::Null: return "null";
    case LiteralType::Other: return "json";
  }
  return "json";
}

NodeCategory classify_node(const std::string& class_type, const ClassSpec* spec) {
  if (spec && spec->output_node) return NodeCategory::Output;
  const std::string n = lower(class_type);
  if (contains(n, "save") || contains(n, "preview")) return NodeCategory::Output;
  if (contains(n, "ipadapter") || contains(n, "lora") || contains(n, "clipvision") ||
      contains(n, "insightface")) {
    return NodeCategory::Adapter;
  }
  if (contains(n, "controlnet") || contains(n, "conditioning") || contains(n, "textencode")) {
    return NodeCategory::Conditioning;
  }
  if (contains(n, "loader") || n.rfind("load", 0) == 0) return NodeCategory::Loader;
  if (contains(n, "sampler") || contains(n, "scheduler") || contains(n, "guider") ||
      contains(n, "sigmas") || contains(n, "noise")) {
    return NodeCategory::Sampling;
  }
  if (contains(n, "latent") || contains(n, "vae") || contains(n, "image") || contains(n, "upscale") ||
      contains(n, "mask")) {
    return NodeCategory::LatentImage;
  }
  if (spec) {
    const std::string c = lower(spec->category);
    if (contains(c, "ipadapter") || contains(c, "lora")) return NodeCategory::Adapter;
    if (c.rfind("loaders", 0) == 0) return NodeCategory::Loader;
    if (c.rfind("conditioning", 0) == 0) return NodeCategory::Conditioning;
    if (c.rfind("sampling", 0) == 0) return NodeCategory::Sampling;
    if (c.rfind("latent", 0) == 0 || c.rfind("image", 0) == 0) return NodeCategory::LatentImage;
  }
  return NodeCategory::Other;
}

// ---------------------------------------------------------------------------
// Workflow
// ---------------------------------------------------------------------------
const GraphInput* GraphNode::input(const std::string& n) const {
  for (const auto& i : inputs) {
    if (i.name == n) return &i;
  }
  return nullptr;
}

const GraphNode* Workflow::node(const std::string& id) const {
  const int i = node_index(id);
  return i < 0 ? nullptr : &nodes_[static_cast<size_t>(i)];
}

int Workflow::node_index(const std::string& id) const {
  for (size_t i = 0; i < nodes_.size(); ++i) {
    if (nodes_[i].id == id) return static_cast<int>(i);
  }
  return -1;
}

void Workflow::rebuild(const ObjectInfo* info) {
  nodes_.clear();
  edges_.clear();
  for (const auto& [id, nv] : doc_.members) {
    GraphNode node;
    node.id = id;
    if (const auto* ct = nv.find("class_type"); ct && ct->is_string()) node.class_type = ct->text;
    if (const auto* meta = nv.find("_meta"); meta && meta->is_object()) {
      if (const auto* t = meta->find("title"); t && t->is_string()) node.title = t->text;
    }
    if (const auto* inputs = nv.find("inputs"); inputs && inputs->is_object()) {
      for (const auto& [name, v] : inputs->members) {
        node.inputs.push_back(make_input(name, v));
        const auto& in = node.inputs.back();
        if (in.is_link) edges_.push_back(GraphEdge{in.link_node, in.link_output, id, name});
      }
    }
    nodes_.push_back(std::move(node));
  }
  apply_categories(info);
}

void Workflow::apply_categories(const ObjectInfo* info) {
  for (auto& n : nodes_) n.category = classify_node(n.class_type, info ? info->find(n.class_type) : nullptr);
}

bool Workflow::set_literal(const std::string& node_id, const std::string& input, const std::string& text,
                           std::string* error) {
  auto fail = [&](const std::string& m) {
    if (error) *error = m;
    return false;
  };
  JsonValue* nv = doc_.find(node_id);
  if (!nv) return fail("no node " + node_id);
  JsonValue* inputs = nv->find("inputs");
  if (!inputs || !inputs->is_object()) return fail("node " + node_id + " has no inputs");
  JsonValue* v = inputs->find(input);
  if (!v) return fail("node " + node_id + " has no input " + input);
  if (is_link_value(*v)) return fail(input + " is a link, not a literal value");

  JsonValue next;
  const std::string t = trim(text);
  switch (literal_type_of(*v)) {
    case LiteralType::Int: {
      std::string digits = t;
      bool neg = false;
      if (!digits.empty() && (digits[0] == '-' || digits[0] == '+')) {
        neg = digits[0] == '-';
        digits.erase(0, 1);
      }
      if (!all_digits(digits)) return fail(input + " is an integer; \"" + text + "\" is not");
      digits.erase(0, std::min(digits.find_first_not_of('0'), digits.size() - 1));
      if (digits == "0") neg = false;
      next = JsonValue::make_number_text((neg ? "-" : "") + digits);
      break;
    }
    case LiteralType::Float: {
      double d = 0;
      std::string s = t;
      if (!s.empty() && s[0] == '+') s.erase(0, 1);
      if (!to_double(s, &d) || !std::isfinite(d)) return fail(input + " is a number; \"" + text + "\" is not");
      next = JsonValue::make_number_text(format_float(d));
      break;
    }
    case LiteralType::Bool: {
      const std::string l = lower(t);
      if (l == "true" || l == "1") next = JsonValue::make_bool(true);
      else if (l == "false" || l == "0") next = JsonValue::make_bool(false);
      else return fail(input + " is true/false; \"" + text + "\" is not");
      break;
    }
    case LiteralType::String:
      next = JsonValue::make_string(text);
      break;
    case LiteralType::Null:
    case LiteralType::Other: {
      std::string err;
      if (!parse_json(text, &next, &err)) return fail(input + " needs JSON: " + err);
      if (is_link_value(next)) return fail(input + ": a literal cannot be turned into a link here");
      break;
    }
  }
  if (json_equal(*v, next)) return true;  // keep the source spelling
  *v = std::move(next);
  const int ni = node_index(node_id);
  if (ni >= 0) {
    for (auto& gi : nodes_[static_cast<size_t>(ni)].inputs) {
      if (gi.name == input) {
        const NodeCategory keep = nodes_[static_cast<size_t>(ni)].category;
        gi = make_input(input, *v);
        nodes_[static_cast<size_t>(ni)].category = keep;
      }
    }
  }
  return true;
}

FileFormat detect_format(const JsonValue& root) {
  if (!root.is_object()) return FileFormat::Unknown;
  const auto* nodes = root.find("nodes");
  const auto* links = root.find("links");
  if ((nodes && nodes->is_array()) || (links && links->is_array())) return FileFormat::Ui;
  if (const auto* f = root.find("format"); f && f->is_string() && f->text.rfind("rp-comfy-segments", 0) == 0) {
    return FileFormat::Segments;
  }
  if (root.members.empty()) return FileFormat::Unknown;
  for (const auto& m : root.members) {
    if (!m.second.is_object() || !m.second.find("class_type")) return FileFormat::Unknown;
  }
  return FileFormat::Api;
}

bool parse_workflow(const std::string& text, Workflow* out, std::string* error) {
  auto fail = [&](const std::string& m) {
    if (error) *error = m;
    return false;
  };
  JsonValue root;
  std::string err;
  if (!parse_json(text, &root, &err)) return fail("Not valid JSON: " + err);
  if (!root.is_object()) return fail("API graph must be a JSON object of node id to node");
  switch (detect_format(root)) {
    case FileFormat::Ui:
      return fail(
          "This is a ComfyUI UI-format file (the browser \"Save\" file, with top-level \"nodes\"/\"links\" "
          "arrays). Open it in ComfyUI and use Save (API Format), then open that file here.");
    case FileFormat::Segments:
      return fail(
          "This is a Rogue Play segment template (rp-comfy-segments@1), not an API-format graph. "
          "run_batch.py assembles it into an API graph per prompt; open an API-format export instead.");
    default:
      break;
  }
  if (root.members.empty()) return fail("API graph must be a non-empty JSON object of node id to node");
  std::set<std::string> seen;
  for (const auto& [id, nv] : root.members) {
    if (!seen.insert(id).second) return fail("node \"" + id + "\": duplicate node id");
    if (!nv.is_object()) return fail("node \"" + id + "\": node is not an object");
    const auto* ct = nv.find("class_type");
    if (!ct || !ct->is_string() || ct->text.empty()) return fail("node \"" + id + "\": missing class_type");
    const auto* in = nv.find("inputs");
    if (!in || !in->is_object()) return fail("node \"" + id + "\": missing inputs object");
  }
  Workflow wf;
  wf.doc_ = std::move(root);
  wf.original_ = wf.doc_;
  wf.rebuild(nullptr);
  *out = std::move(wf);
  return true;
}

// ---------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------
bool has_errors(const std::vector<Issue>& issues) {
  return std::any_of(issues.begin(), issues.end(), [](const Issue& i) { return i.severity == Severity::Error; });
}

std::string format_issue(const Issue& issue) {
  std::string s = issue.severity == Severity::Error ? "error: " : "warning: ";
  s += "node " + issue.node_id;
  if (!issue.input.empty()) s += "." + issue.input;
  s += ": " + issue.message;
  return s;
}

namespace {

bool types_compatible(const std::string& want, const std::string& have) {
  if (want.empty() || have.empty() || want == "*" || have == "*") return true;
  if (want == have) return true;
  // Unions such as "IMAGE,MASK".
  auto split = [](const std::string& s) {
    std::vector<std::string> out;
    size_t b = 0;
    while (b <= s.size()) {
      size_t e = s.find(',', b);
      if (e == std::string::npos) e = s.size();
      out.push_back(s.substr(b, e - b));
      b = e + 1;
    }
    return out;
  };
  for (const auto& w : split(want)) {
    for (const auto& h : split(have)) {
      if (w == h) return true;
    }
  }
  return false;
}

// Kahn's algorithm; returns ids that sit on or behind a cycle, in doc order.
std::vector<std::string> nodes_in_cycles(const Workflow& wf) {
  const auto& nodes = wf.nodes();
  std::map<std::string, int> indeg;
  std::map<std::string, std::vector<std::string>> succ;
  for (const auto& n : nodes) indeg[n.id] = 0;
  std::set<std::pair<std::string, std::string>> seen;
  for (const auto& e : wf.edges()) {
    if (!indeg.count(e.from_node) || !seen.insert({e.from_node, e.to_node}).second) continue;
    succ[e.from_node].push_back(e.to_node);
    ++indeg[e.to_node];
  }
  std::vector<std::string> q;
  for (const auto& [id, d] : indeg) {
    if (d == 0) q.push_back(id);
  }
  while (!q.empty()) {
    const std::string id = q.back();
    q.pop_back();
    for (const auto& s : succ[id]) {
      if (--indeg[s] == 0) q.push_back(s);
    }
  }
  std::vector<std::string> out;
  for (const auto& n : nodes) {
    if (indeg[n.id] > 0) out.push_back(n.id);
  }
  return out;
}

}  // namespace

std::vector<Issue> validate(const Workflow& wf, const ObjectInfo* info) {
  if (info && info->empty()) info = nullptr;
  std::vector<Issue> out;
  auto add = [&](Severity s, const std::string& node, const std::string& input, std::string msg) {
    out.push_back(Issue{s, node, input, std::move(msg)});
  };
  const JsonValue& doc = wf.document();
  bool any_output = false;
  for (const auto& node : wf.nodes()) {
    const ClassSpec* spec = info ? info->find(node.class_type) : nullptr;
    if (info && !spec) {
      add(Severity::Error, node.id, "", "unknown class_type \"" + node.class_type + "\" (not installed on this ComfyUI)");
    }
    if (spec && spec->output_node) any_output = true;
    const JsonValue* raw_inputs = nullptr;
    if (const auto* nv = doc.find(node.id)) raw_inputs = nv->find("inputs");
    for (const auto& in : node.inputs) {
      const InputSpec* ispec = spec ? spec->input(in.name) : nullptr;
      const JsonValue* raw = raw_inputs ? raw_inputs->find(in.name) : nullptr;
      if (in.is_link) {
        if (in.link_node == node.id) {
          add(Severity::Error, node.id, in.name, "links to its own node");
          continue;
        }
        const GraphNode* src = wf.node(in.link_node);
        if (!src) {
          add(Severity::Error, node.id, in.name, "links to missing node " + in.link_node);
          continue;
        }
        if (in.link_output < 0) {
          add(Severity::Error, node.id, in.name, "negative output index " + std::to_string(in.link_output));
          continue;
        }
        if (const ClassSpec* sspec = info ? info->find(src->class_type) : nullptr) {
          if (static_cast<size_t>(in.link_output) >= sspec->outputs.size()) {
            add(Severity::Error, node.id, in.name,
                "output index " + std::to_string(in.link_output) + " out of range (" + src->class_type + " has " +
                    std::to_string(sspec->outputs.size()) + " output" + (sspec->outputs.size() == 1 ? "" : "s") + ")");
          } else if (ispec && !types_compatible(ispec->type, sspec->outputs[static_cast<size_t>(in.link_output)])) {
            add(Severity::Warning, node.id, in.name,
                "expects " + ispec->type + " but node " + src->id + "[" + std::to_string(in.link_output) +
                    "] gives " + sspec->outputs[static_cast<size_t>(in.link_output)]);
          }
        }
        continue;
      }
      if (raw && is_malformed_link(*raw)) {
        add(Severity::Error, node.id, in.name,
            "dangling link " + compact_json(*raw) + " (a link is [\"node_id\", output_index])");
        continue;
      }
      if (in.type == LiteralType::String && in.display.find("${") != std::string::npos) {
        add(Severity::Error, node.id, in.name, "unsubstituted ${ token");
      }
      if (!ispec) continue;
      if (!ispec->choices.empty() && in.type == LiteralType::String &&
          std::find(ispec->choices.begin(), ispec->choices.end(), in.display) == ispec->choices.end()) {
        add(Severity::Warning, node.id, in.name, "\"" + in.display + "\" is not one of the installed choices");
      }
      if (ispec->type == "INT" && in.type == LiteralType::Float) {
        add(Severity::Warning, node.id, in.name, "INT input holds a float literal");
      }
      if ((ispec->type == "INT" || ispec->type == "FLOAT") && (in.type == LiteralType::Int || in.type == LiteralType::Float)) {
        double d = 0;
        if (to_double(in.display, &d)) {
          if (ispec->has_min && d < ispec->min) add(Severity::Warning, node.id, in.name, "below minimum");
          if (ispec->has_max && d > ispec->max) add(Severity::Warning, node.id, in.name, "above maximum");
        }
      }
    }
    if (spec) {
      for (const auto& is : spec->inputs) {
        if (is.required && !node.input(is.name)) {
          add(Severity::Error, node.id, is.name, "required input missing");
        }
      }
    }
  }
  for (const auto& id : nodes_in_cycles(wf)) add(Severity::Error, id, "", "part of a cycle (ComfyUI cannot run it)");
  if (info && !wf.nodes().empty() && !any_output) {
    add(Severity::Error, wf.nodes().front().id, "", "graph has no output node (ComfyUI: \"Prompt has no outputs\")");
  }
  // Stable order: document order of the node, then insertion order.
  std::stable_sort(out.begin(), out.end(), [&](const Issue& a, const Issue& b) {
    return wf.node_index(a.node_id) < wf.node_index(b.node_id);
  });
  return out;
}

// ---------------------------------------------------------------------------
// Layout
// ---------------------------------------------------------------------------
bool natural_id_less(const std::string& a, const std::string& b) {
  const bool da = all_digits(a), db = all_digits(b);
  if (da && db) {
    const auto strip = [](const std::string& s) {
      const size_t p = s.find_first_not_of('0');
      return p == std::string::npos ? std::string("0") : s.substr(p);
    };
    const std::string sa = strip(a), sb = strip(b);
    if (sa.size() != sb.size()) return sa.size() < sb.size();
    if (sa != sb) return sa < sb;
    return a < b;
  }
  if (da != db) return da;
  return a < b;
}

int used_output_count(const Workflow& wf, const std::string& node_id) {
  long long hi = -1;
  for (const auto& e : wf.edges()) {
    if (e.from_node == node_id && e.from_output >= 0 && e.from_output < 64) hi = std::max(hi, e.from_output);
  }
  return static_cast<int>(hi + 1);
}

double node_height(const GraphNode& node, const LayoutParams& p, int output_rows) {
  const size_t rows = std::max<size_t>({node.inputs.size(), static_cast<size_t>(std::max(output_rows, 0)), size_t{1}});
  return p.header_height + static_cast<double>(rows) * p.row_height + 10;
}

std::vector<NodeLayout> layout_workflow(const Workflow& wf, const LayoutParams& p) {
  const auto& nodes = wf.nodes();
  const size_t n = nodes.size();
  std::vector<NodeLayout> out(n);
  if (n == 0) return out;

  std::map<std::string, size_t> idx;
  for (size_t i = 0; i < n; ++i) idx[nodes[i].id] = i;

  std::vector<std::vector<size_t>> preds(n), succs(n);
  {
    std::set<std::pair<size_t, size_t>> seen;
    for (const auto& e : wf.edges()) {
      auto f = idx.find(e.from_node);
      auto t = idx.find(e.to_node);
      if (f == idx.end() || t == idx.end() || f->second == t->second) continue;
      if (!seen.insert({f->second, t->second}).second) continue;
      preds[t->second].push_back(f->second);
      succs[f->second].push_back(t->second);
    }
  }
  auto id_less = [&](size_t a, size_t b) { return natural_id_less(nodes[a].id, nodes[b].id); };

  // Layers: longest path in a Kahn order; a stuck queue (cycle) releases the
  // smallest remaining id, so back edges are ignored deterministically.
  std::vector<int> indeg(n), layer(n, 0);
  std::vector<bool> placed(n, false);
  for (size_t i = 0; i < n; ++i) indeg[i] = static_cast<int>(preds[i].size());
  std::set<size_t, decltype(id_less)> ready(id_less);
  for (size_t i = 0; i < n; ++i) {
    if (indeg[i] == 0) ready.insert(i);
  }
  size_t done = 0;
  while (done < n) {
    if (ready.empty()) {
      size_t pick = n;
      for (size_t i = 0; i < n; ++i) {
        if (!placed[i] && (pick == n || id_less(i, pick))) pick = i;
      }
      ready.insert(pick);
    }
    const size_t cur = *ready.begin();
    ready.erase(ready.begin());
    if (placed[cur]) continue;
    int l = 0;
    for (size_t pr : preds[cur]) {
      if (placed[pr]) l = std::max(l, layer[pr] + 1);
    }
    layer[cur] = l;
    placed[cur] = true;
    ++done;
    for (size_t s : succs[cur]) {
      if (!placed[s] && --indeg[s] <= 0) ready.insert(s);
    }
  }

  int max_layer = 0;
  for (size_t i = 0; i < n; ++i) max_layer = std::max(max_layer, layer[i]);
  std::vector<std::vector<size_t>> layers(static_cast<size_t>(max_layer) + 1);
  for (size_t i = 0; i < n; ++i) layers[static_cast<size_t>(layer[i])].push_back(i);
  for (auto& L : layers) std::sort(L.begin(), L.end(), id_less);

  std::vector<double> pos(n, 0);
  auto assign_rows = [&](std::vector<size_t>& L) {
    for (size_t r = 0; r < L.size(); ++r) pos[L[r]] = static_cast<double>(r);
  };
  for (auto& L : layers) assign_rows(L);

  // Barycentre sweeps: forward (by predecessors), backward (by successors),
  // forward again. Nodes without neighbours on that side keep their row.
  auto sweep = [&](bool forward) {
    const int count = static_cast<int>(layers.size());
    for (int k = forward ? 1 : count - 2; forward ? k < count : k >= 0; k += forward ? 1 : -1) {
      auto& L = layers[static_cast<size_t>(k)];
      std::vector<std::pair<double, size_t>> keyed;
      for (size_t v : L) {
        const auto& nb = forward ? preds[v] : succs[v];
        double sum = 0;
        int cnt = 0;
        for (size_t u : nb) {
          if (forward ? layer[u] < layer[v] : layer[u] > layer[v]) {
            sum += pos[u];
            ++cnt;
          }
        }
        keyed.push_back({cnt ? sum / cnt : pos[v], v});
      }
      std::stable_sort(keyed.begin(), keyed.end(), [&](const auto& a, const auto& b) {
        if (a.first != b.first) return a.first < b.first;
        return id_less(a.second, b.second);
      });
      for (size_t r = 0; r < keyed.size(); ++r) L[r] = keyed[r].second;
      assign_rows(L);
    }
  };
  sweep(true);
  sweep(false);
  sweep(true);

  // Coordinates: columns left to right, each column centred on the tallest.
  std::vector<double> heights(n);
  for (size_t i = 0; i < n; ++i) heights[i] = node_height(nodes[i], p, used_output_count(wf, nodes[i].id));
  std::vector<double> col_h(layers.size(), 0);
  for (size_t k = 0; k < layers.size(); ++k) {
    for (size_t r = 0; r < layers[k].size(); ++r) {
      col_h[k] += heights[layers[k][r]] + (r ? p.v_gap : 0);
    }
  }
  const double tallest = *std::max_element(col_h.begin(), col_h.end());
  for (size_t k = 0; k < layers.size(); ++k) {
    double y = (tallest - col_h[k]) / 2.0;
    for (size_t r = 0; r < layers[k].size(); ++r) {
      const size_t v = layers[k][r];
      NodeLayout& nl = out[v];
      nl.id = nodes[v].id;
      nl.layer = static_cast<int>(k);
      nl.row = static_cast<int>(r);
      nl.width = p.node_width;
      nl.height = heights[v];
      nl.x = static_cast<double>(k) * (p.node_width + p.h_gap);
      nl.y = std::round(y);
      y += nl.height + p.v_gap;
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Diff
// ---------------------------------------------------------------------------
std::vector<InputChange> diff_inputs(const JsonValue& before, const JsonValue& after) {
  std::vector<InputChange> out;
  auto class_of = [](const JsonValue* nv) {
    if (!nv) return std::string();
    const auto* ct = nv->find("class_type");
    return ct && ct->is_string() ? ct->text : std::string();
  };
  auto inputs_of = [](const JsonValue* nv) -> const JsonValue* {
    if (!nv) return nullptr;
    const auto* in = nv->find("inputs");
    return in && in->is_object() ? in : nullptr;
  };
  for (const auto& [id, an] : after.members) {
    const JsonValue* bn = before.find(id);
    if (!bn) {
      out.push_back(InputChange{id, class_of(&an), "(node)", "", "added"});
      continue;
    }
    if (class_of(bn) != class_of(&an)) {
      out.push_back(InputChange{id, class_of(&an), "class_type", class_of(bn), class_of(&an)});
    }
    const JsonValue* bi = inputs_of(bn);
    const JsonValue* ai = inputs_of(&an);
    if (ai) {
      for (const auto& [name, av] : ai->members) {
        const JsonValue* bv = bi ? bi->find(name) : nullptr;
        if (!bv) {
          out.push_back(InputChange{id, class_of(&an), name, "", compact_json(av)});
        } else if (!json_equal(*bv, av)) {
          out.push_back(InputChange{id, class_of(&an), name, compact_json(*bv), compact_json(av)});
        }
      }
    }
    if (bi) {
      for (const auto& [name, bv] : bi->members) {
        if (!ai || !ai->find(name)) out.push_back(InputChange{id, class_of(&an), name, compact_json(bv), ""});
      }
    }
  }
  for (const auto& [id, bn] : before.members) {
    if (!after.find(id)) out.push_back(InputChange{id, class_of(&bn), "(node)", "present", "removed"});
  }
  return out;
}

std::vector<InputChange> diff_against_original(const Workflow& wf) {
  return diff_inputs(wf.original(), wf.document());
}

std::string format_change(const InputChange& c) {
  auto shorten = [](const std::string& s) { return s.size() > 60 ? s.substr(0, 57) + "..." : s; };
  std::string s = "node " + c.node_id;
  if (!c.class_type.empty()) s += " (" + c.class_type + ")";
  s += " " + c.input + ": " + (c.before.empty() ? "(absent)" : shorten(c.before)) + " -> " +
       (c.after.empty() ? "(absent)" : shorten(c.after));
  return s;
}

}  // namespace rp::dashboard::research_graphs
