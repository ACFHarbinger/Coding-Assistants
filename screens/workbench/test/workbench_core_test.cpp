#include <cassert>
#include <iostream>
#include <string>
#include <vector>

#include "dashboard/screens/workbench/workbench_graph.hpp"
#include "dashboard/screens/workbench/workbench_json.hpp"
#include "dashboard/screens/workbench/workbench_spec.hpp"

using namespace rp::dashboard::workbench;

namespace {

int g_checks = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

void test_json_roundtrip_and_locale_safety() {
  JsonValue obj = JsonValue::make_object();
  obj.set("int", JsonValue::make_int(42));
  obj.set("flt", JsonValue::make_double(3.25));
  obj.set("flag", JsonValue::make_bool(true));
  obj.set("nil", JsonValue::make_null());
  obj.set("text", JsonValue::make_string("hello \"world\"\nline2"));
  const std::string dumped = dump_json(obj, 2);
  check(dumped.find("3.25") != std::string::npos, "float uses dot decimal");

  JsonValue parsed;
  std::string err;
  check(parse_json(dumped, &parsed, &err), "parse_json succeeds");
  check(parsed.find("int")->int_val == 42, "int round-trip");
  check(parsed.find("flt")->as_number() == 3.25, "double round-trip");
  check(parsed.find("flag")->bool_val == true, "bool round-trip");
  check(parsed.find("nil")->is_null(), "null round-trip");
  check(parsed.find("text")->str_val == "hello \"world\"\nline2", "string escape round-trip");
}

void test_starter_catalog_passes_l0() {
  ComponentCatalog cat = make_starter_catalog();
  JsonValue j = catalog_to_json(cat);
  auto issues = validate_catalog_json(j);
  check(issues.empty(), "starter catalog has zero L0 issues");

  ComponentCatalog reloaded;
  std::vector<SpecIssue> reload_issues;
  check(load_catalog_text(dump_json(j, 2), &reloaded, &reload_issues), "catalog JSON round-trip");
  check(reload_issues.empty(), "reloaded catalog has zero L0 issues");
  check(reloaded.components.size() == cat.components.size(), "catalog component count preserved");
}

void test_l0_spec_rejections() {
  // 1. Solver declaring ports MUST fail L0.
  {
    const std::string bad_solver = R"({
      "schema": "rp-component@1",
      "id": "bad_solver",
      "kind": "solver",
      "name": "Bad Solver",
      "factory": "pipeline.src.optimization:BadSolver",
      "params": {},
      "ports": [{"name": "x", "direction": "in", "dtype": "float32"}]
    })";
    JsonValue doc;
    check(parse_json(bad_solver, &doc), "bad_solver JSON parses");
    auto issues = validate_component_json(doc);
    check(!issues.empty(), "solver with ports rejected by L0");
  }

  // 2. Layer missing an 'out' port MUST fail L0.
  {
    const std::string bad_layer = R"({
      "schema": "rp-component@1",
      "id": "bad_layer",
      "kind": "layer",
      "name": "Bad Layer",
      "factory": "pipeline.src.ml:BadLayer",
      "params": {},
      "ports": [{"name": "x", "direction": "in", "dtype": "float32"}]
    })";
    JsonValue doc;
    check(parse_json(bad_layer, &doc), "bad_layer JSON parses");
    auto issues = validate_component_json(doc);
    check(!issues.empty(), "layer without out port rejected by L0");
  }

  // 3. Shape dim 0 MUST fail L0 (must use null for free dim).
  {
    const std::string bad_shape = R"({
      "schema": "rp-component@1",
      "id": "bad_shape",
      "kind": "layer",
      "name": "Bad Shape",
      "factory": "pipeline.src.ml:BadShape",
      "params": {},
      "ports": [
        {"name": "x", "direction": "in", "dtype": "float32", "shape": [0, 64]},
        {"name": "y", "direction": "out", "dtype": "float32", "shape": [null, 64]}
      ]
    })";
    JsonValue doc;
    check(parse_json(bad_shape, &doc), "bad_shape JSON parses");
    auto issues = validate_component_json(doc);
    check(!issues.empty(), "shape dim 0 rejected by L0");
  }

  // 4. Param default out of bounds & bool default for int param rejected.
  {
    const std::string bad_param = R"({
      "schema": "rp-component@1",
      "id": "bad_param",
      "kind": "optimizer",
      "name": "Bad Param",
      "factory": "pipeline.src.optimization:BadOpt",
      "params": {
        "steps": {"type": "int", "low": 10, "high": 100, "default": true},
        "lr": {"type": "float", "low": 0.001, "high": 0.1, "default": 5.0}
      },
      "ports": []
    })";
    JsonValue doc;
    check(parse_json(bad_param, &doc), "bad_param JSON parses");
    auto issues = validate_component_json(doc);
    check(issues.size() >= 2, "invalid param defaults rejected by L0");
  }

  // 5. Duplicate catalog IDs rejected.
  {
    ComponentCatalog cat;
    cat.name = "dup";
    auto starter = make_starter_catalog();
    cat.components.push_back(starter.components[0]);
    cat.components.push_back(starter.components[0]);
    auto issues = validate_catalog_json(catalog_to_json(cat));
    check(!issues.empty(), "duplicate catalog component IDs rejected");
  }
}

void test_ml_model_mode_validation_and_export() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_ml_starter_graph(cat);
  auto issues = validate_graph(g, cat);
  check(!has_errors(issues), "ML starter graph has zero errors");

  // Round-trip save/load.
  std::string err;
  WorkbenchGraph loaded;
  check(load_graph_text(dump_json(graph_to_json(g), 2), &loaded, &err), "ML graph JSON round-trip");
  check(loaded.nodes.size() == g.nodes.size() && loaded.edges.size() == g.edges.size(),
        "ML graph node/edge count preserved");

  // Export L2 config.
  ExportOptions opts;
  opts.run_name = "test_mlp_run";
  opts.seed = 77;
  auto exp = export_l2_config(g, cat, opts);
  check(exp.ok, "ML L2 config export succeeds");
  check(exp.config.find("schema")->str_val == kRunExportSchema, "L2 schema matches");
  check(exp.config.find("mode")->str_val == "ml_model", "L2 mode is ml_model");
  check(exp.config.find("nodes")->array_val.size() == 4, "L2 nodes exported in topo order");
  check(exp.config.find("nodes")->array_val[0].find("id")->str_val == "n1", "topo first is n1");
  check(exp.config.find("nodes")->array_val[3].find("id")->str_val == "n4", "topo last is n4");

  // Shape rank mismatch: linear (2D) -> conv2d (4D) must fail!
  WorkbenchGraph bad_shape_g = g;
  bad_shape_g.nodes.push_back(make_node_from_spec(*cat.find("conv2d"), "n5"));
  bad_shape_g.edges.push_back({"e_bad", "n3", "y", "n5", "image", ""});
  auto shape_issues = validate_graph(bad_shape_g, cat);
  check(has_errors(shape_issues), "2D -> 4D port shape mismatch rejected");
  auto bad_exp = export_l2_config(bad_shape_g, cat, opts);
  check(!bad_exp.ok, "export refused when graph has errors");

  // Cycle detection: n4.logits -> n1.x must fail!
  WorkbenchGraph cyclic_g = g;
  cyclic_g.edges.push_back({"e_cyc", "n4", "logits", "n1", "x", ""});
  check(topological_order(cyclic_g).empty(), "cyclic graph has empty topological order");
  check(has_errors(validate_graph(cyclic_g, cat)), "cyclic graph rejected");

  // Out-of-bounds param value must fail!
  WorkbenchGraph bad_param_g = g;
  bad_param_g.find_node_mut("n1")->params["depth"] = JsonValue::make_int(999);
  check(has_errors(validate_graph(bad_param_g, cat)), "out-of-bounds param rejected");
}

void test_solver_mode_l0_rules_and_export() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_solver_starter_graph(cat);
  auto issues = validate_graph(g, cat);
  check(!has_errors(issues), "Solver starter graph has zero errors");

  // Export L2 config.
  ExportOptions opts;
  opts.run_name = "test_alns_run";
  opts.time_limit_s = 120.0;
  auto exp = export_l2_config(g, cat, opts);
  check(exp.ok, "Solver L2 config export succeeds");
  check(exp.config.find("mode")->str_val == "solver", "L2 mode is solver");
  check(exp.config.find("root")->find("component_id")->str_val == "alns_solver",
        "L2 solver root is alns_solver");
  check(exp.config.find("operators")->array_val.size() == 2, "2 operators exported");
  check(exp.config.find("optimizers")->array_val.size() == 1, "1 optimizer exported");

  // L0 rule: attaching a port edge to a solver/operator MUST fail!
  WorkbenchGraph port_edge_g = g;
  port_edge_g.edges[0].from_port = "out";
  port_edge_g.edges[0].to_port = "in";
  check(has_errors(validate_graph(port_edge_g, cat)),
        "port edge on solver/operator rejected as L0 spec error");

  // Role mismatch: uses_cut pointing to an operator MUST fail!
  WorkbenchGraph bad_role_g = g;
  bad_role_g.edges[0].role = "uses_cut";
  check(has_errors(validate_graph(bad_role_g, cat)), "solver link role mismatch rejected");

  // Cross-mode guard: placing a layer in Solver mode MUST fail!
  WorkbenchGraph mixed_g = g;
  mixed_g.nodes.push_back(make_node_from_spec(*cat.find("linear"), "n_ml"));
  check(has_errors(validate_graph(mixed_g, cat)), "layer node in Solver mode rejected");
}

}  // namespace

int main() {
  test_json_roundtrip_and_locale_safety();
  test_starter_catalog_passes_l0();
  test_l0_spec_rejections();
  test_ml_model_mode_validation_and_export();
  test_solver_mode_l0_rules_and_export();
  std::cout << "workbench_core_tests: " << g_checks << " checks passed\n";
  return 0;
}
