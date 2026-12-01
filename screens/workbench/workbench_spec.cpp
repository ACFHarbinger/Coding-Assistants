#include "dashboard/screens/workbench/workbench_spec.hpp"

#include <cmath>
#include <set>

namespace rp::dashboard::workbench {

namespace {

bool is_ascii_alpha(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

bool is_ascii_digit(char c) { return c >= '0' && c <= '9'; }

bool is_word_char(char c) { return is_ascii_alpha(c) || is_ascii_digit(c) || c == '_'; }

std::string ptr_join(const std::string& base, const std::string& key) {
  return base + "." + key;
}

std::string ptr_idx(const std::string& base, std::size_t idx) {
  return base + "[" + format_int_c(static_cast<std::int64_t>(idx)) + "]";
}

bool json_values_equal(const JsonValue& a, const JsonValue& b) {
  if (a.type != b.type) {
    if (a.is_number() && b.is_number()) return a.as_number() == b.as_number();
    return false;
  }
  switch (a.type) {
    case JsonValue::Type::Null: return true;
    case JsonValue::Type::Bool: return a.bool_val == b.bool_val;
    case JsonValue::Type::Int: return a.int_val == b.int_val;
    case JsonValue::Type::Double: return a.double_val == b.double_val;
    case JsonValue::Type::String: return a.str_val == b.str_val;
    case JsonValue::Type::Array:
      if (a.array_val.size() != b.array_val.size()) return false;
      for (std::size_t i = 0; i < a.array_val.size(); ++i) {
        if (!json_values_equal(a.array_val[i], b.array_val[i])) return false;
      }
      return true;
    case JsonValue::Type::Object:
      if (a.object_val.size() != b.object_val.size()) return false;
      for (const auto& kv : a.object_val) {
        const JsonValue* other = b.find(kv.first);
        if (!other || !json_values_equal(kv.second, *other)) return false;
      }
      return true;
  }
  return false;
}

bool is_valid_origin(const std::string& s) {
  return s == "zoo" || s == "optim" || s == "pipeline";
}

}  // namespace

const PortSpec* ComponentSpec::find_port(const std::string& port_name) const {
  for (const auto& p : ports) {
    if (p.name == port_name) return &p;
  }
  return nullptr;
}

const ParamSpec* ComponentSpec::find_param(const std::string& param_name) const {
  for (const auto& p : params) {
    if (p.name == param_name) return &p;
  }
  return nullptr;
}

const ComponentSpec* ComponentCatalog::find(const std::string& component_id) const {
  for (const auto& c : components) {
    if (c.id == component_id) return &c;
  }
  return nullptr;
}

std::string kind_to_string(ComponentKind kind) {
  switch (kind) {
    case ComponentKind::Model: return "model";
    case ComponentKind::Layer: return "layer";
    case ComponentKind::Solver: return "solver";
    case ComponentKind::Cut: return "cut";
    case ComponentKind::Operator: return "operator";
    case ComponentKind::Optimizer: return "optimizer";
  }
  return "layer";
}

std::optional<ComponentKind> kind_from_string(const std::string& s) {
  if (s == "model") return ComponentKind::Model;
  if (s == "layer") return ComponentKind::Layer;
  if (s == "solver") return ComponentKind::Solver;
  if (s == "cut") return ComponentKind::Cut;
  if (s == "operator") return ComponentKind::Operator;
  if (s == "optimizer") return ComponentKind::Optimizer;
  return std::nullopt;
}

bool is_graph_kind(ComponentKind kind) {
  return kind == ComponentKind::Model || kind == ComponentKind::Layer;
}

bool is_solver_kind(ComponentKind kind) { return !is_graph_kind(kind); }

std::string param_type_to_string(ParamType type) {
  switch (type) {
    case ParamType::Float: return "float";
    case ParamType::Int: return "int";
    case ParamType::Bool: return "bool";
    case ParamType::Str: return "str";
    case ParamType::Categorical: return "categorical";
  }
  return "float";
}

std::optional<ParamType> param_type_from_string(const std::string& s) {
  if (s == "float") return ParamType::Float;
  if (s == "int") return ParamType::Int;
  if (s == "bool") return ParamType::Bool;
  if (s == "str") return ParamType::Str;
  if (s == "categorical") return ParamType::Categorical;
  return std::nullopt;
}

std::string port_direction_to_string(PortDirection dir) {
  return dir == PortDirection::In ? "in" : "out";
}

std::optional<PortDirection> port_direction_from_string(const std::string& s) {
  if (s == "in") return PortDirection::In;
  if (s == "out") return PortDirection::Out;
  return std::nullopt;
}

bool is_valid_l0_id(const std::string& id) {
  if (id.empty() || id.size() > 64) return false;
  if (!(id[0] >= 'a' && id[0] <= 'z')) return false;
  for (char c : id) {
    if (!((c >= 'a' && c <= 'z') || is_ascii_digit(c) || c == '_' || c == '-')) {
      return false;
    }
  }
  return true;
}

bool is_valid_l0_factory(const std::string& factory) {
  const auto colon = factory.find(':');
  if (colon == std::string::npos || colon == 0 || colon + 1 >= factory.size()) return false;
  if (factory.find(':', colon + 1) != std::string::npos) return false;
  const std::string mod = factory.substr(0, colon);
  const std::string attr = factory.substr(colon + 1);
  auto check_part = [](const std::string& part) {
    if (part.empty()) return false;
    if (!(is_ascii_alpha(part[0]) || part[0] == '_')) return false;
    for (char c : part) {
      if (!(is_word_char(c) || c == '.')) return false;
    }
    return true;
  };
  return check_part(mod) && check_part(attr);
}

std::vector<SpecIssue> validate_param_value(const ParamSpec& spec, const JsonValue& value,
                                            const std::string& path) {
  std::vector<SpecIssue> out;
  switch (spec.type) {
    case ParamType::Float: {
      if (!value.is_number() || !std::isfinite(value.as_number())) {
        out.push_back({path, "float param '" + spec.name + "' requires a finite number"});
        return out;
      }
      const double v = value.as_number();
      if (spec.low.has_value() && v < *spec.low) {
        out.push_back({path, "value " + format_double_c(v) + " is below low " +
                                 format_double_c(*spec.low)});
      }
      if (spec.high.has_value() && v > *spec.high) {
        out.push_back({path, "value " + format_double_c(v) + " is above high " +
                                 format_double_c(*spec.high)});
      }
      break;
    }
    case ParamType::Int: {
      if (!value.is_int()) {
        if (value.is_double() && std::isfinite(value.double_val) &&
            std::floor(value.double_val) == value.double_val) {
          // Accept integer-valued doubles if within bounds.
        } else {
          out.push_back({path, "int param '" + spec.name + "' requires an integer"});
          return out;
        }
      }
      const double v = value.as_number();
      if (spec.low.has_value() && v < *spec.low) {
        out.push_back({path, "value " + format_double_c(v) + " is below low " +
                                 format_double_c(*spec.low)});
      }
      if (spec.high.has_value() && v > *spec.high) {
        out.push_back({path, "value " + format_double_c(v) + " is above high " +
                                 format_double_c(*spec.high)});
      }
      break;
    }
    case ParamType::Bool:
      if (!value.is_bool()) {
        out.push_back({path, "bool param '" + spec.name + "' requires a boolean"});
      }
      break;
    case ParamType::Str:
      if (!value.is_string()) {
        out.push_back({path, "str param '" + spec.name + "' requires a string"});
      }
      break;
    case ParamType::Categorical: {
      bool found = false;
      for (const auto& ch : spec.choices) {
        if (json_values_equal(ch, value)) {
          found = true;
          break;
        }
      }
      if (!found) {
        out.push_back({path, "value for categorical param '" + spec.name +
                                 "' is not in declared choices"});
      }
      break;
    }
  }
  return out;
}

std::vector<SpecIssue> validate_component_json(const JsonValue& doc, const std::string& path) {
  std::vector<SpecIssue> out;
  if (!doc.is_object()) {
    out.push_back({path, "component must be a JSON object"});
    return out;
  }

  // schema
  const auto* schema = doc.find("schema");
  if (!schema || !schema->is_string() || schema->str_val != kComponentSchema) {
    out.push_back({ptr_join(path, "schema"),
                   std::string("schema must be '") + kComponentSchema + "'"});
  }

  // id
  const auto* id = doc.find("id");
  if (!id || !id->is_string() || !is_valid_l0_id(id->str_val)) {
    out.push_back({ptr_join(path, "id"),
                   "id must match ^[a-z][a-z0-9_-]*$ (length 1..64)"});
  }

  // kind
  const auto* kind_v = doc.find("kind");
  std::optional<ComponentKind> kind;
  if (!kind_v || !kind_v->is_string()) {
    out.push_back({ptr_join(path, "kind"), "kind must be a string"});
  } else {
    kind = kind_from_string(kind_v->str_val);
    if (!kind.has_value()) {
      out.push_back({ptr_join(path, "kind"),
                     "unknown kind '" + kind_v->str_val + "'"});
    }
  }

  // name
  const auto* name = doc.find("name");
  if (!name || !name->is_string() || name->str_val.empty() || name->str_val.size() > 120) {
    out.push_back({ptr_join(path, "name"), "name must be a non-empty string (max 120 chars)"});
  }

  // factory
  const auto* factory = doc.find("factory");
  if (!factory || !factory->is_string() || !is_valid_l0_factory(factory->str_val)) {
    out.push_back({ptr_join(path, "factory"),
                   "factory must be 'module.path:Attribute'"});
  }

  // optional origin
  if (const auto* origin = doc.find("origin"); origin && !origin->is_null()) {
    if (!origin->is_string() || !is_valid_origin(origin->str_val)) {
      out.push_back({ptr_join(path, "origin"), "origin must be 'zoo', 'optim', or 'pipeline'"});
    }
  }

  // optional tags
  if (const auto* tags = doc.find("tags"); tags && !tags->is_null()) {
    if (!tags->is_array()) {
      out.push_back({ptr_join(path, "tags"), "tags must be an array of unique strings"});
    } else {
      std::set<std::string> seen;
      for (std::size_t i = 0; i < tags->array_val.size(); ++i) {
        const auto& t = tags->array_val[i];
        if (!t.is_string() || t.str_val.empty()) {
          out.push_back({ptr_idx(ptr_join(path, "tags"), i), "tag must be a non-empty string"});
        } else if (!seen.insert(t.str_val).second) {
          out.push_back({ptr_idx(ptr_join(path, "tags"), i),
                         "duplicate tag '" + t.str_val + "'"});
        }
      }
    }
  }

  // optional description
  if (const auto* desc = doc.find("description"); desc && !desc->is_null()) {
    if (!desc->is_string() || desc->str_val.size() > 2000) {
      out.push_back({ptr_join(path, "description"), "description must be a string <= 2000 chars"});
    }
  }

  // params
  const auto* params = doc.find("params");
  if (!params || !params->is_object()) {
    out.push_back({ptr_join(path, "params"), "params must be an object"});
  } else {
    for (const auto& kv : params->object_val) {
      const std::string ppath = ptr_join(ptr_join(path, "params"), kv.first);
      const JsonValue& pv = kv.second;
      if (!pv.is_object()) {
        out.push_back({ppath, "param spec must be an object"});
        continue;
      }
      const auto* tv = pv.find("type");
      if (!tv || !tv->is_string()) {
        out.push_back({ptr_join(ppath, "type"), "param type is required"});
        continue;
      }
      auto ptype = param_type_from_string(tv->str_val);
      if (!ptype.has_value()) {
        out.push_back({ptr_join(ppath, "type"), "unknown param type '" + tv->str_val + "'"});
        continue;
      }
      const auto* low_v = pv.find("low");
      const auto* high_v = pv.find("high");
      const auto* step_v = pv.find("step");
      const auto* choices_v = pv.find("choices");
      const auto* def_v = pv.find("default");

      ParamSpec parsed_param;
      parsed_param.name = kv.first;
      parsed_param.type = *ptype;

      if (*ptype == ParamType::Float || *ptype == ParamType::Int) {
        if (!low_v || !low_v->is_number() || !std::isfinite(low_v->as_number()) ||
            !high_v || !high_v->is_number() || !std::isfinite(high_v->as_number())) {
          out.push_back({ppath, "a " + tv->str_val + " param needs finite low and high"});
        } else {
          parsed_param.low = low_v->as_number();
          parsed_param.high = high_v->as_number();
          if (*parsed_param.low > *parsed_param.high) {
            out.push_back({ppath, "low is above high"});
          }
        }
      }
      if (*ptype == ParamType::Categorical) {
        if (!choices_v || !choices_v->is_array() || choices_v->array_val.empty()) {
          out.push_back({ppath, "a categorical param needs non-empty choices"});
        } else {
          parsed_param.choices = choices_v->array_val;
        }
      }
      if (step_v && !step_v->is_null()) {
        if (!step_v->is_number() || !std::isfinite(step_v->as_number()) ||
            step_v->as_number() <= 0.0) {
          out.push_back({ptr_join(ppath, "step"), "step must be a positive finite number"});
        }
      }
      if (def_v && !def_v->is_null()) {
        auto dissues = validate_param_value(parsed_param, *def_v, ptr_join(ppath, "default"));
        out.insert(out.end(), dissues.begin(), dissues.end());
      }
    }
  }

  // ports
  const auto* ports = doc.find("ports");
  if (!ports || !ports->is_array()) {
    out.push_back({ptr_join(path, "ports"), "ports must be an array"});
  } else {
    std::set<std::string> port_names;
    int ins = 0;
    int outs = 0;
    for (std::size_t i = 0; i < ports->array_val.size(); ++i) {
      const std::string ppath = ptr_idx(ptr_join(path, "ports"), i);
      const JsonValue& pv = ports->array_val[i];
      if (!pv.is_object()) {
        out.push_back({ppath, "port must be an object"});
        continue;
      }
      const auto* pname = pv.find("name");
      if (!pname || !pname->is_string() || !is_valid_l0_id(pname->str_val)) {
        out.push_back({ptr_join(ppath, "name"), "port name must match ^[a-z][a-z0-9_-]*$"});
      } else if (!port_names.insert(pname->str_val).second) {
        out.push_back({ptr_join(path, "ports"), "duplicate port name '" + pname->str_val + "'"});
      }
      const auto* dir_v = pv.find("direction");
      if (!dir_v || !dir_v->is_string()) {
        out.push_back({ptr_join(ppath, "direction"), "port direction must be 'in' or 'out'"});
      } else {
        auto d = port_direction_from_string(dir_v->str_val);
        if (!d.has_value()) {
          out.push_back({ptr_join(ppath, "direction"), "port direction must be 'in' or 'out'"});
        } else if (*d == PortDirection::In) {
          ++ins;
        } else {
          ++outs;
        }
      }
      const auto* dtype_v = pv.find("dtype");
      if (!dtype_v || !dtype_v->is_string() || dtype_v->str_val.empty()) {
        out.push_back({ptr_join(ppath, "dtype"), "port dtype must be a non-empty string"});
      }
      if (const auto* shape_v = pv.find("shape"); shape_v && !shape_v->is_null()) {
        if (!shape_v->is_array()) {
          out.push_back({ptr_join(ppath, "shape"), "port shape must be an array"});
        } else {
          for (std::size_t d = 0; d < shape_v->array_val.size(); ++d) {
            const auto& dim = shape_v->array_val[d];
            if (dim.is_null()) continue;
            if (!dim.is_int() || dim.int_val <= 0) {
              out.push_back({ptr_idx(ptr_join(ppath, "shape"), d),
                             "shape dim must be a positive integer or null (not 0)"});
            }
          }
        }
      }
    }
    if (kind.has_value()) {
      if (is_graph_kind(*kind)) {
        if (ins < 1 || outs < 1) {
          out.push_back({ptr_join(path, "ports"),
                         "a " + kind_to_string(*kind) +
                             " needs at least one 'in' and one 'out' port"});
        }
      } else if (!ports->array_val.empty()) {
        out.push_back({ptr_join(path, "ports"),
                       "a " + kind_to_string(*kind) +
                           " is invoked by factory and declares no ports"});
      }
    }
  }

  return out;
}

std::vector<SpecIssue> validate_catalog_json(const JsonValue& doc, const std::string& path) {
  std::vector<SpecIssue> out;
  if (!doc.is_object()) {
    out.push_back({path, "catalog must be a JSON object"});
    return out;
  }
  const auto* schema = doc.find("schema");
  if (!schema || !schema->is_string() || schema->str_val != kCatalogSchema) {
    out.push_back({ptr_join(path, "schema"),
                   std::string("schema must be '") + kCatalogSchema + "'"});
  }
  if (const auto* name = doc.find("name"); name && !name->is_null()) {
    if (!name->is_string() || name->str_val.empty()) {
      out.push_back({ptr_join(path, "name"), "catalog name must be a non-empty string"});
    }
  }
  const auto* comps = doc.find("components");
  if (!comps || !comps->is_array() || comps->array_val.empty()) {
    out.push_back({ptr_join(path, "components"),
                   "components must be a non-empty array of rp-component@1 documents"});
    return out;
  }
  std::set<std::string> seen_ids;
  for (std::size_t i = 0; i < comps->array_val.size(); ++i) {
    const std::string cpath = ptr_idx(ptr_join(path, "components"), i);
    auto sub = validate_component_json(comps->array_val[i], cpath);
    out.insert(out.end(), sub.begin(), sub.end());
    if (const auto* id = comps->array_val[i].find("id"); id && id->is_string()) {
      if (!seen_ids.insert(id->str_val).second) {
        out.push_back({cpath, "duplicate component id '" + id->str_val + "'"});
      }
    }
  }
  return out;
}

bool parse_component_json(const JsonValue& doc, ComponentSpec* out,
                          std::vector<SpecIssue>* issues) {
  auto found = validate_component_json(doc);
  if (issues) *issues = found;
  if (!found.empty() || !out) return false;

  ComponentSpec c;
  c.schema = doc.find("schema")->str_val;
  c.id = doc.find("id")->str_val;
  c.kind = *kind_from_string(doc.find("kind")->str_val);
  c.name = doc.find("name")->str_val;
  c.factory = doc.find("factory")->str_val;
  if (const auto* origin = doc.find("origin"); origin && origin->is_string()) {
    c.origin = origin->str_val;
  }
  if (const auto* desc = doc.find("description"); desc && desc->is_string()) {
    c.description = desc->str_val;
  }
  if (const auto* tags = doc.find("tags"); tags && tags->is_array()) {
    for (const auto& t : tags->array_val) c.tags.push_back(t.str_val);
  }
  if (const auto* params = doc.find("params"); params && params->is_object()) {
    for (const auto& kv : params->object_val) {
      ParamSpec p;
      p.name = kv.first;
      p.type = *param_type_from_string(kv.second.find("type")->str_val);
      if (const auto* v = kv.second.find("low"); v && v->is_number()) p.low = v->as_number();
      if (const auto* v = kv.second.find("high"); v && v->is_number()) p.high = v->as_number();
      if (const auto* v = kv.second.find("log"); v && v->is_bool()) p.log = v->bool_val;
      if (const auto* v = kv.second.find("step"); v && v->is_number()) p.step = v->as_number();
      if (const auto* v = kv.second.find("choices"); v && v->is_array()) p.choices = v->array_val;
      if (const auto* v = kv.second.find("default"); v && !v->is_null()) p.default_value = *v;
      if (const auto* v = kv.second.find("doc"); v && v->is_string()) p.doc = v->str_val;
      c.params.push_back(std::move(p));
    }
  }
  if (const auto* ports = doc.find("ports"); ports && ports->is_array()) {
    for (const auto& pv : ports->array_val) {
      PortSpec p;
      p.name = pv.find("name")->str_val;
      p.direction = *port_direction_from_string(pv.find("direction")->str_val);
      p.dtype = pv.find("dtype")->str_val;
      if (const auto* v = pv.find("optional"); v && v->is_bool()) p.optional = v->bool_val;
      if (const auto* v = pv.find("doc"); v && v->is_string()) p.doc = v->str_val;
      if (const auto* sv = pv.find("shape"); sv && sv->is_array()) {
        p.has_shape = true;
        for (const auto& dim : sv->array_val) {
          if (dim.is_null()) {
            p.shape.push_back(std::nullopt);
          } else {
            p.shape.push_back(dim.int_val);
          }
        }
      }
      c.ports.push_back(std::move(p));
    }
  }
  *out = std::move(c);
  return true;
}

bool parse_catalog_json(const JsonValue& doc, ComponentCatalog* out,
                        std::vector<SpecIssue>* issues) {
  auto found = validate_catalog_json(doc);
  if (issues) *issues = found;
  if (!found.empty() || !out) return false;

  ComponentCatalog cat;
  cat.schema = doc.find("schema")->str_val;
  if (const auto* name = doc.find("name"); name && name->is_string()) {
    cat.name = name->str_val;
  }
  const auto* comps = doc.find("components");
  for (const auto& cv : comps->array_val) {
    ComponentSpec c;
    parse_component_json(cv, &c);
    cat.components.push_back(std::move(c));
  }
  *out = std::move(cat);
  return true;
}

bool load_catalog_text(const std::string& text, ComponentCatalog* out,
                       std::vector<SpecIssue>* issues) {
  JsonValue root;
  std::string perr;
  if (!parse_json(text, &root, &perr)) {
    if (issues) issues->push_back({"$", "JSON parse error: " + perr});
    return false;
  }
  // Accept either a catalog or a single component document.
  if (const auto* s = root.find("schema"); s && s->is_string() && s->str_val == kComponentSchema) {
    ComponentSpec one;
    if (!parse_component_json(root, &one, issues)) return false;
    ComponentCatalog cat;
    cat.name = one.id;
    cat.components.push_back(std::move(one));
    if (out) *out = std::move(cat);
    return true;
  }
  return parse_catalog_json(root, out, issues);
}

JsonValue component_to_json(const ComponentSpec& c) {
  JsonValue doc = JsonValue::make_object();
  doc.set("schema", JsonValue::make_string(kComponentSchema));
  doc.set("id", JsonValue::make_string(c.id));
  doc.set("kind", JsonValue::make_string(kind_to_string(c.kind)));
  doc.set("name", JsonValue::make_string(c.name));
  doc.set("factory", JsonValue::make_string(c.factory));

  JsonValue params = JsonValue::make_object();
  for (const auto& p : c.params) {
    JsonValue po = JsonValue::make_object();
    po.set("type", JsonValue::make_string(param_type_to_string(p.type)));
    if (p.low.has_value()) po.set("low", JsonValue::make_double(*p.low));
    if (p.high.has_value()) po.set("high", JsonValue::make_double(*p.high));
    if (p.log) po.set("log", JsonValue::make_bool(true));
    if (p.step.has_value()) po.set("step", JsonValue::make_double(*p.step));
    if (!p.choices.empty()) po.set("choices", JsonValue::make_array(p.choices));
    if (p.default_value.has_value()) po.set("default", *p.default_value);
    if (!p.doc.empty()) po.set("doc", JsonValue::make_string(p.doc));
    params.set(p.name, std::move(po));
  }
  doc.set("params", std::move(params));

  JsonValue ports = JsonValue::make_array();
  for (const auto& pt : c.ports) {
    JsonValue po = JsonValue::make_object();
    po.set("name", JsonValue::make_string(pt.name));
    po.set("direction", JsonValue::make_string(port_direction_to_string(pt.direction)));
    po.set("dtype", JsonValue::make_string(pt.dtype));
    if (pt.optional) po.set("optional", JsonValue::make_bool(true));
    if (pt.has_shape) {
      JsonValue sh = JsonValue::make_array();
      for (const auto& d : pt.shape) {
        sh.array_val.push_back(d.has_value() ? JsonValue::make_int(*d) : JsonValue::make_null());
      }
      po.set("shape", std::move(sh));
    }
    if (!pt.doc.empty()) po.set("doc", JsonValue::make_string(pt.doc));
    ports.array_val.push_back(std::move(po));
  }
  doc.set("ports", std::move(ports));

  if (!c.origin.empty()) doc.set("origin", JsonValue::make_string(c.origin));
  if (!c.tags.empty()) {
    JsonValue ta = JsonValue::make_array();
    for (const auto& t : c.tags) ta.array_val.push_back(JsonValue::make_string(t));
    doc.set("tags", std::move(ta));
  }
  if (!c.description.empty()) doc.set("description", JsonValue::make_string(c.description));
  return doc;
}

JsonValue catalog_to_json(const ComponentCatalog& cat) {
  JsonValue doc = JsonValue::make_object();
  doc.set("schema", JsonValue::make_string(kCatalogSchema));
  if (!cat.name.empty()) doc.set("name", JsonValue::make_string(cat.name));
  JsonValue comps = JsonValue::make_array();
  for (const auto& c : cat.components) comps.array_val.push_back(component_to_json(c));
  doc.set("components", std::move(comps));
  return doc;
}

namespace {

ParamSpec p_int(std::string name, std::int64_t lo, std::int64_t hi, std::int64_t def,
                std::int64_t step = 1, std::string doc = "") {
  ParamSpec p;
  p.name = std::move(name);
  p.type = ParamType::Int;
  p.low = static_cast<double>(lo);
  p.high = static_cast<double>(hi);
  p.step = static_cast<double>(step);
  p.default_value = JsonValue::make_int(def);
  p.doc = std::move(doc);
  return p;
}

ParamSpec p_float(std::string name, double lo, double hi, double def, double step = 0.01,
                  bool log = false, std::string doc = "") {
  ParamSpec p;
  p.name = std::move(name);
  p.type = ParamType::Float;
  p.low = lo;
  p.high = hi;
  p.step = step;
  p.log = log;
  p.default_value = JsonValue::make_double(def);
  p.doc = std::move(doc);
  return p;
}

ParamSpec p_bool(std::string name, bool def, std::string doc = "") {
  ParamSpec p;
  p.name = std::move(name);
  p.type = ParamType::Bool;
  p.default_value = JsonValue::make_bool(def);
  p.doc = std::move(doc);
  return p;
}

ParamSpec p_cat(std::string name, std::vector<std::string> choices, std::string def,
                std::string doc = "") {
  ParamSpec p;
  p.name = std::move(name);
  p.type = ParamType::Categorical;
  for (auto& ch : choices) p.choices.push_back(JsonValue::make_string(std::move(ch)));
  p.default_value = JsonValue::make_string(std::move(def));
  p.doc = std::move(doc);
  return p;
}

PortSpec make_port(std::string name, PortDirection dir, std::string dtype,
                   std::vector<std::optional<std::int64_t>> shape, bool optional = false) {
  PortSpec pt;
  pt.name = std::move(name);
  pt.direction = dir;
  pt.dtype = std::move(dtype);
  pt.optional = optional;
  pt.has_shape = !shape.empty();
  pt.shape = std::move(shape);
  return pt;
}

}  // namespace

ComponentCatalog make_starter_catalog() {
  ComponentCatalog cat;
  cat.name = "rogue-play-workbench-starter";

  // --- ML-Model Mode components (L1a zoo / pipeline) ---
  {
    ComponentSpec c;
    c.id = "linear";
    c.kind = ComponentKind::Layer;
    c.name = "Linear Projection";
    c.factory = "pipeline.src.ml.layers:Linear";
    c.origin = "zoo";
    c.tags = {"ml", "dense"};
    c.description = "Fully connected affine layer (y = xW^T + b).";
    c.params = {
        p_int("in_features", 1, 8192, 128, 1, "Input feature dimension"),
        p_int("out_features", 1, 8192, 128, 1, "Output feature dimension"),
        p_bool("bias", true, "Include learnable bias"),
    };
    c.ports = {
        make_port("x", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("y", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "layer_norm";
    c.kind = ComponentKind::Layer;
    c.name = "LayerNorm";
    c.factory = "pipeline.src.ml.layers:LayerNorm";
    c.origin = "zoo";
    c.tags = {"ml", "norm"};
    c.description = "Per-token feature normalization.";
    c.params = {
        p_int("normalized_shape", 1, 8192, 128, 1, "Normalized feature size"),
        p_float("eps", 1e-8, 1e-2, 1e-5, 1e-5, true, "Numerical stability epsilon"),
    };
    c.ports = {
        make_port("x", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("y", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "activation";
    c.kind = ComponentKind::Layer;
    c.name = "Activation";
    c.factory = "pipeline.src.ml.layers:Activation";
    c.origin = "zoo";
    c.tags = {"ml", "nonlinearity"};
    c.description = "Elementwise non-linear activation.";
    c.params = {
        p_cat("fn", {"relu", "gelu", "silu", "tanh"}, "gelu", "Activation function"),
    };
    c.ports = {
        make_port("x", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("y", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "dropout";
    c.kind = ComponentKind::Layer;
    c.name = "Dropout";
    c.factory = "pipeline.src.ml.layers:Dropout";
    c.origin = "zoo";
    c.tags = {"ml", "regularization"};
    c.description = "Stochastic feature dropout during training.";
    c.params = {
        p_float("p", 0.0, 0.9, 0.1, 0.05, false, "Drop probability"),
    };
    c.ports = {
        make_port("x", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("y", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "conv2d";
    c.kind = ComponentKind::Layer;
    c.name = "Conv2D";
    c.factory = "pipeline.src.ml.layers:Conv2D";
    c.origin = "zoo";
    c.tags = {"ml", "vision"};
    c.description = "2D spatial convolution over NCHW feature maps.";
    c.params = {
        p_int("in_channels", 1, 2048, 3, 1, "Input channels"),
        p_int("out_channels", 1, 2048, 64, 1, "Output channels"),
        p_int("kernel_size", 1, 11, 3, 2, "Square kernel width"),
        p_int("stride", 1, 4, 1, 1, "Convolution stride"),
    };
    c.ports = {
        make_port("image", PortDirection::In, "float32",
                  {std::nullopt, std::nullopt, std::nullopt, std::nullopt}),
        make_port("features", PortDirection::Out, "float32",
                  {std::nullopt, std::nullopt, std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "mlp_backbone";
    c.kind = ComponentKind::Model;
    c.name = "MLP Backbone";
    c.factory = "pipeline.src.ml.models:MlpBackbone";
    c.origin = "zoo";
    c.tags = {"ml", "model"};
    c.description = "Multi-layer perceptron feature extractor.";
    c.params = {
        p_int("hidden_dim", 16, 4096, 256, 16, "Hidden layer width"),
        p_int("depth", 1, 16, 3, 1, "Number of hidden blocks"),
        p_float("dropout", 0.0, 0.7, 0.1, 0.05, false, "Hidden dropout"),
    };
    c.ports = {
        make_port("x", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("emb", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "classifier_head";
    c.kind = ComponentKind::Model;
    c.name = "Classifier Head";
    c.factory = "pipeline.src.ml.models:ClassifierHead";
    c.origin = "zoo";
    c.tags = {"ml", "head"};
    c.description = "Linear classification head producing class logits.";
    c.params = {
        p_int("num_classes", 2, 1024, 10, 1, "Number of output classes"),
    };
    c.ports = {
        make_port("features", PortDirection::In, "float32", {std::nullopt, std::nullopt}),
        make_port("logits", PortDirection::Out, "float32", {std::nullopt, std::nullopt}),
    };
    cat.components.push_back(std::move(c));
  }

  // --- Solver Mode components (L1b optim, zero ports per L0 spec) ---
  {
    ComponentSpec c;
    c.id = "alns_solver";
    c.kind = ComponentKind::Solver;
    c.name = "ALNS Solver";
    c.factory = "pipeline.src.optimization.alns:AlnsSolver";
    c.origin = "optim";
    c.tags = {"routing", "alns"};
    c.description = "Adaptive Large Neighborhood Search framework.";
    c.params = {
        p_int("max_iterations", 10, 100000, 1000, 50, "Maximum ALNS iterations"),
        p_float("reaction_factor", 0.01, 1.0, 0.1, 0.05, false, "Weight update decay"),
        p_cat("acceptance",
              {"late_acceptance", "threshold_accepting", "simulated_annealing", "great_deluge"},
              "late_acceptance", "Acceptance criterion"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "bpc_solver";
    c.kind = ComponentKind::Solver;
    c.name = "Branch-Price-and-Cut";
    c.factory = "pipeline.src.optimization.exact.bpc:BpcSolver";
    c.origin = "optim";
    c.tags = {"exact", "bpc"};
    c.description = "Exact BPC solver with pluggable cutting-plane families.";
    c.params = {
        p_cat("backend", {"highs", "gurobi"}, "highs", "LP/MIP solver backend"),
        p_float("time_limit_s", 1.0, 7200.0, 60.0, 5.0, false, "Wall-clock limit in seconds"),
        p_float("mip_gap", 0.0, 0.5, 0.001, 0.001, false, "Relative MIP optimality gap"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "sa_optimizer";
    c.kind = ComponentKind::Optimizer;
    c.name = "Simulated Annealing";
    c.factory = "pipeline.src.optimization.meta.sa:SimulatedAnnealing";
    c.origin = "optim";
    c.tags = {"metaheuristic", "hpo"};
    c.description = "General-purpose Simulated Annealing optimizer.";
    c.params = {
        p_float("t_start", 1e-3, 1e4, 10.0, 1.0, true, "Initial temperature"),
        p_float("cooling_rate", 0.5, 0.9999, 0.99, 0.005, false, "Geometric cooling factor"),
        p_int("budget", 10, 100000, 500, 10, "Maximum evaluations"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "de_optimizer";
    c.kind = ComponentKind::Optimizer;
    c.name = "Differential Evolution";
    c.factory = "pipeline.src.optimization.meta.de:DifferentialEvolution";
    c.origin = "optim";
    c.tags = {"metaheuristic", "hpo", "population"};
    c.description = "Population-based Differential Evolution optimizer.";
    c.params = {
        p_int("pop_size", 4, 256, 20, 2, "Population size"),
        p_float("mutation_f", 0.1, 2.0, 0.8, 0.05, false, "Differential weight F"),
        p_float("crossover_cr", 0.0, 1.0, 0.7, 0.05, false, "Crossover probability CR"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "capacity_cut";
    c.kind = ComponentKind::Cut;
    c.name = "Capacity Cut";
    c.factory = "pipeline.src.optimization.exact.cuts:CapacityCut";
    c.origin = "optim";
    c.tags = {"cut", "exact"};
    c.description = "Rounded capacity inequalities separator.";
    c.params = {
        p_float("min_violation", 1e-5, 0.5, 0.01, 0.005, false, "Minimum cut violation"),
        p_int("max_cuts_per_round", 1, 200, 20, 1, "Maximum cuts added per round"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "subset_row_cut";
    c.kind = ComponentKind::Cut;
    c.name = "Subset-Row Cut";
    c.factory = "pipeline.src.optimization.exact.cuts:SubsetRowCut";
    c.origin = "optim";
    c.tags = {"cut", "exact"};
    c.description = "Chvatal-Gomory rank-1 subset-row inequalities.";
    c.params = {
        p_int("subset_size", 3, 5, 3, 1, "Customer subset cardinality"),
        p_float("min_violation", 1e-4, 0.5, 0.05, 0.01, false, "Minimum cut violation"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "shaw_destroy";
    c.kind = ComponentKind::Operator;
    c.name = "Shaw Destroy";
    c.factory = "pipeline.src.optimization.operators:ShawDestroy";
    c.origin = "optim";
    c.tags = {"destroy", "alns"};
    c.description = "Relatedness-based ALNS destroy operator.";
    c.params = {
        p_float("fraction", 0.05, 0.6, 0.2, 0.05, false, "Fraction of nodes removed"),
        p_float("determinism", 1.0, 10.0, 3.0, 0.5, false, "Selection determinism exponent"),
    };
    cat.components.push_back(std::move(c));
  }
  {
    ComponentSpec c;
    c.id = "regret_repair";
    c.kind = ComponentKind::Operator;
    c.name = "Regret-k Repair";
    c.factory = "pipeline.src.optimization.operators:RegretRepair";
    c.origin = "optim";
    c.tags = {"repair", "alns"};
    c.description = "Regret-k insertion ALNS repair operator.";
    c.params = {
        p_int("k", 2, 6, 3, 1, "Regret lookahead k"),
    };
    cat.components.push_back(std::move(c));
  }

  return cat;
}

}  // namespace rp::dashboard::workbench
