#pragma once

// Qt-free L0 component & catalog model (`rp-component@1` and
// `rp-component-catalog@1`) matching `pipeline/src/core/contracts/component.py`.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/screens/workbench/workbench_json.hpp"

namespace rp::dashboard::workbench {

inline constexpr const char* kComponentSchema = "rp-component@1";
inline constexpr const char* kCatalogSchema = "rp-component-catalog@1";

enum class ComponentKind {
  Model,
  Layer,
  Solver,
  Cut,
  Operator,
  Optimizer,
};

enum class ParamType {
  Float,
  Int,
  Bool,
  Str,
  Categorical,
};

enum class PortDirection {
  In,
  Out,
};

struct SpecIssue {
  std::string path;
  std::string message;
};

struct ParamSpec {
  std::string name;
  ParamType type = ParamType::Float;
  std::optional<double> low;
  std::optional<double> high;
  bool log = false;
  std::optional<double> step;
  std::vector<JsonValue> choices;
  std::optional<JsonValue> default_value;
  std::string doc;
};

struct PortSpec {
  std::string name;
  PortDirection direction = PortDirection::In;
  std::string dtype;
  bool optional = false;
  bool has_shape = false;
  // Each element is a positive size, or std::nullopt for a free (null) dim.
  std::vector<std::optional<std::int64_t>> shape;
  std::string doc;
};

struct ComponentSpec {
  std::string schema = kComponentSchema;
  std::string id;
  ComponentKind kind = ComponentKind::Layer;
  std::string name;
  std::string factory;
  std::vector<ParamSpec> params;
  std::vector<PortSpec> ports;
  std::string origin;  // optional: "zoo" | "optim" | "pipeline"
  std::vector<std::string> tags;
  std::string description;

  const PortSpec* find_port(const std::string& port_name) const;
  const ParamSpec* find_param(const std::string& param_name) const;
};

struct ComponentCatalog {
  std::string schema = kCatalogSchema;
  std::string name;
  std::vector<ComponentSpec> components;

  const ComponentSpec* find(const std::string& component_id) const;
};

// Enum string conversions.
std::string kind_to_string(ComponentKind kind);
std::optional<ComponentKind> kind_from_string(const std::string& s);
bool is_graph_kind(ComponentKind kind);   // model, layer
bool is_solver_kind(ComponentKind kind);  // solver, cut, operator, optimizer

std::string param_type_to_string(ParamType type);
std::optional<ParamType> param_type_from_string(const std::string& s);

std::string port_direction_to_string(PortDirection dir);
std::optional<PortDirection> port_direction_from_string(const std::string& s);

// L0 identifier / factory regex checks.
bool is_valid_l0_id(const std::string& id);
bool is_valid_l0_factory(const std::string& factory);

// Validate raw JSON documents against L0 `rp-component@1` / `rp-component-catalog@1`.
std::vector<SpecIssue> validate_component_json(const JsonValue& doc, const std::string& path = "$");
std::vector<SpecIssue> validate_catalog_json(const JsonValue& doc, const std::string& path = "$");

// Validate a param value against an L0 ParamSpec.
std::vector<SpecIssue> validate_param_value(const ParamSpec& spec, const JsonValue& value,
                                            const std::string& path);

// Parse validated JSON into structs. Returns false and populates `issues` on any L0 error.
bool parse_component_json(const JsonValue& doc, ComponentSpec* out,
                          std::vector<SpecIssue>* issues = nullptr);
bool parse_catalog_json(const JsonValue& doc, ComponentCatalog* out,
                        std::vector<SpecIssue>* issues = nullptr);
bool load_catalog_text(const std::string& text, ComponentCatalog* out,
                       std::vector<SpecIssue>* issues = nullptr);

// Serialize specs back to L0 JSON.
JsonValue component_to_json(const ComponentSpec& c);
JsonValue catalog_to_json(const ComponentCatalog& cat);

// Built-in L0-valid starter catalog covering ML-Model (zoo) & Solver (optim) components.
ComponentCatalog make_starter_catalog();

}  // namespace rp::dashboard::workbench
