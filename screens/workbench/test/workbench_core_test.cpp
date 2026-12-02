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

void test_lane22_undo_redo_history() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_ml_starter_graph(cat);
  WorkbenchHistory history;
  check(!history.can_undo() && !history.can_redo(), "fresh history is empty");

  // Push snapshot before adding a node.
  history.push(g, "add conv2d");
  g.nodes.push_back(make_node_from_spec(*cat.find("conv2d"), "n5"));
  check(history.can_undo(), "can undo after push");
  check(!history.can_redo(), "cannot redo before undo");
  check(history.undo_label() == "add conv2d", "undo label matches");

  // Push second snapshot before param edit.
  history.push(g, "edit depth");
  g.find_node_mut("n1")->params["depth"] = JsonValue::make_int(4);
  check(g.nodes.size() == 5, "graph has 5 nodes");

  // Undo param edit.
  check(history.undo(&g), "first undo succeeds");
  check(g.find_node("n1")->params.at("depth").int_val != 4, "param edit undone");
  check(history.can_redo(), "can redo after undo");
  check(history.redo_label() == "edit depth", "redo label matches");

  // Undo add node.
  check(history.undo(&g), "second undo succeeds");
  check(g.nodes.size() == 4, "node addition undone");
  check(!history.can_undo(), "undo stack exhausted");

  // Redo add node.
  check(history.redo(&g), "redo succeeds");
  check(g.nodes.size() == 5, "node addition redone");

  // Pushing a new change clears redo branch.
  history.push(g, "branching edit");
  check(!history.can_redo(), "redo stack cleared after new push");
}

void test_lane22_copy_paste_and_groups() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_ml_starter_graph(cat);

  // Create a sub-graph group over n1 and n2.
  const std::string gid = create_group(g, {"n1", "n2"}, "Encoder Block");
  check(!gid.empty(), "create_group returns non-empty group id");
  check(g.groups.size() == 1, "group added to graph");
  check(g.find_group(gid)->label == "Encoder Block", "group label preserved");
  check(g.find_group(gid)->node_ids.size() == 2, "group contains 2 nodes");

  // Save / load round-trip preserves groups.
  WorkbenchGraph reloaded;
  std::string err;
  check(load_graph_text(dump_json(graph_to_json(g), 2), &reloaded, &err),
        "graph with group JSON round-trip");
  check(reloaded.groups.size() == 1, "reloaded graph keeps 1 group");
  check(reloaded.groups[0].label == "Encoder Block", "reloaded group label preserved");
  check(reloaded.groups[0].node_ids.size() == 2, "reloaded group members preserved");

  // L2 export preserves groups metadata while keeping Lane 7 schema intact.
  ExportOptions opts;
  opts.run_name = "grouped_run";
  auto exp = export_l2_config(g, cat, opts);
  check(exp.ok, "grouped graph exports L2 config cleanly");
  check(exp.config.find("groups") != nullptr && exp.config.find("groups")->array_val.size() == 1,
        "L2 export includes groups metadata");

  // Copy/paste selection {"n1", "n2"} copies both nodes, internal edge, and contained group.
  const GraphClipboard clip = copy_selection(g, {"n1", "n2"});
  check(!clip.empty(), "clipboard populated");
  check(clip.nodes.size() == 2, "clipboard has 2 nodes");
  check(clip.edges.size() == 1, "clipboard has 1 internal edge");
  check(clip.groups.size() == 1, "clipboard captured fully contained group");

  const auto pasted = paste_clipboard(g, clip, 40.0, 40.0);
  check(pasted.size() == 2, "paste returns 2 new node ids");
  check(g.nodes.size() == 6, "graph now has 6 nodes");
  check(g.edges.size() == 4, "graph now has 4 edges");
  check(g.groups.size() == 2, "paste cloned contained group");
  check(g.find_node(pasted[0])->x == g.find_node("n1")->x + 40.0, "pasted node offset X");

  // Cross-mode paste must be refused.
  WorkbenchGraph solver_g = make_solver_starter_graph(cat);
  check(paste_clipboard(solver_g, clip).empty(), "cross-mode paste refused");

  // Ungroup removes group without deleting nodes.
  check(ungroup(g, gid), "ungroup succeeds");
  check(g.groups.size() == 1, "1 group remains after ungroup");
  check(g.nodes.size() == 6, "ungroup keeps nodes intact");
}

void test_lane22_l0_actionable_hints() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_ml_starter_graph(cat);

  // 1. Out-of-bounds param must carry a non-empty hint naming valid bounds.
  WorkbenchGraph bad_param_g = g;
  bad_param_g.find_node_mut("n1")->params["depth"] = JsonValue::make_int(999);
  auto p_issues = validate_graph(bad_param_g, cat);
  check(has_errors(p_issues), "out-of-bounds param has error");
  bool found_param_hint = false;
  for (const auto& iss : p_issues) {
    if (iss.severity == IssueSeverity::Error && !iss.hint.empty()) {
      found_param_hint = true;
    }
  }
  check(found_param_hint, "out-of-bounds param error includes actionable hint");

  // 2. Shape rank mismatch must carry a non-empty hint.
  WorkbenchGraph bad_shape_g = g;
  bad_shape_g.nodes.push_back(make_node_from_spec(*cat.find("conv2d"), "n5"));
  bad_shape_g.edges.push_back({"e_bad", "n3", "y", "n5", "image", ""});
  auto s_issues = validate_graph(bad_shape_g, cat);
  bool found_shape_hint = false;
  for (const auto& iss : s_issues) {
    if (iss.severity == IssueSeverity::Error && !iss.hint.empty()) {
      found_shape_hint = true;
    }
  }
  check(found_shape_hint, "shape mismatch error includes actionable hint");

  // 3. Solver L0 port-edge violation must carry a non-empty hint.
  WorkbenchGraph solver_g = make_solver_starter_graph(cat);
  solver_g.edges[0].from_port = "out";
  solver_g.edges[0].to_port = "in";
  auto sol_issues = validate_graph(solver_g, cat);
  bool found_solver_hint = false;
  for (const auto& iss : sol_issues) {
    if (iss.severity == IssueSeverity::Error && !iss.hint.empty()) {
      found_solver_hint = true;
    }
  }
  check(found_solver_hint, "solver port-edge violation includes actionable hint");

  // 4. Cycle error must carry a non-empty hint.
  WorkbenchGraph cyclic_g = g;
  cyclic_g.edges.push_back({"e_cyc", "n4", "logits", "n1", "x", ""});
  auto cyc_issues = validate_graph(cyclic_g, cat);
  bool found_cycle_hint = false;
  for (const auto& iss : cyc_issues) {
    if (iss.severity == IssueSeverity::Error && !iss.hint.empty()) {
      found_cycle_hint = true;
    }
  }
  check(found_cycle_hint, "cycle error includes actionable hint");
}

void test_lane22_launch_payload_and_node_statuses() {
  ComponentCatalog cat = make_starter_catalog();
  WorkbenchGraph g = make_ml_starter_graph(cat);
  ExportOptions opts;
  opts.run_name = "lane22_dry_run";
  opts.seed = 42;

  ExportResult payload_res = build_l2_launch_payload(g, cat, opts, true, false);
  check(payload_res.ok, "dry-run launch payload built");
  const JsonValue& payload = payload_res.config;
  check(payload.find("dry_run")->bool_val == true, "payload defaults to dry_run=true");
  check(payload.find("gpu")->bool_val == false, "payload gpu=false");
  check(payload.find("spec")->find("schema")->str_val == kRunExportSchema,
        "payload embeds rp-workbench-run@1 spec");

  // Live per-node status derivation from run status + structured log lines.
  const std::vector<std::string> logs = {
      "[node:n1] done",
      "[node:n2] running",
      "[node:n3] queued",
      "[node:n4] failed",
  };
  const auto statuses = derive_node_statuses(g, "running", logs);
  check(statuses.at("n1") == NodeRunState::Done, "n1 derived as Done");
  check(statuses.at("n2") == NodeRunState::Running, "n2 derived as Running");
  check(statuses.at("n3") == NodeRunState::Queued, "n3 derived as Queued");
  check(statuses.at("n4") == NodeRunState::Failed, "n4 derived as Failed");

  const auto done_all = derive_node_statuses(g, "succeeded", {});
  check(done_all.at("n1") == NodeRunState::Done && done_all.at("n4") == NodeRunState::Done,
        "succeeded run marks all nodes Done");
}

}  // namespace

int main() {
  test_json_roundtrip_and_locale_safety();
  test_starter_catalog_passes_l0();
  test_l0_spec_rejections();
  test_ml_model_mode_validation_and_export();
  test_solver_mode_l0_rules_and_export();
  test_lane22_undo_redo_history();
  test_lane22_copy_paste_and_groups();
  test_lane22_l0_actionable_hints();
  test_lane22_launch_payload_and_node_statuses();
  std::cout << "workbench_core_tests: " << g_checks << " checks passed\n";
  return 0;
}
