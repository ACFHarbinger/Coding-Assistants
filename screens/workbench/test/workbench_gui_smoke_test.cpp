#include <QApplication>
#include <QDir>
#include <QFile>
#include <QTemporaryDir>

#include <clocale>
#include <cstdlib>
#include <iostream>

#include "dashboard/screens/workbench/register.hpp"
#include "dashboard/screens/workbench/workbench_widget.hpp"
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::workbench;

namespace {

int g_checks = 0;
int g_form_takeat_warnings = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

void capture_qt_message(QtMsgType type, const QMessageLogContext& ctx, const QString& msg) {
  (void)type;
  (void)ctx;
  if (msg.contains(QLatin1String("QFormLayout::takeAt"))) ++g_form_takeat_warnings;
  std::cerr << msg.toStdString() << "\n";
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qInstallMessageHandler(capture_qt_message);
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  auto screen = create_workbench_screen(nullptr);
  check(screen != nullptr, "create_workbench_screen returns screen");
  check(screen->descriptor().id == "workbench", "screen id is workbench");
  check(!screen->commands().empty(), "Ctrl+K commands registered");

  auto* w = dynamic_cast<WorkbenchWidget*>(screen->widget());
  check(w != nullptr, "screen widget is WorkbenchWidget");
  w->resize(1200, 760);
  w->show();
  QApplication::processEvents();

  // 1. Default ML-Model starter graph is valid and exports L2 config.
  check(w->mode() == WorkbenchMode::MlModel, "starts in ML-Model mode");
  check(!w->has_validation_errors(), "ML starter graph has zero errors");
  check(w->export_preview_text().contains(QStringLiteral("rp-workbench-run@1")),
        "ML L2 export preview rendered");

  QTemporaryDir tmp;
  check(tmp.isValid(), "temp dir created");

  QString err;
  const QString ml_graph_path = tmp.filePath(QStringLiteral("ml_graph.json"));
  const QString ml_export_path = tmp.filePath(QStringLiteral("ml_run.json"));
  check(w->save_graph_file(ml_graph_path, &err), "save ML graph JSON");
  check(w->export_l2_file(ml_export_path, &err), "export ML L2 config JSON");

  // 2. Add a 4D Conv2D node and verify connecting 2D output -> 4D input is rejected.
  const std::string conv_id = w->add_component_node("conv2d");
  check(!conv_id.empty(), "added conv2d node");
  QString conn_err;
  check(!w->connect_nodes("n3", "y", conv_id, "image", &conn_err),
        "2D -> 4D incompatible port connection rejected");
  check(!conn_err.isEmpty(), "rejection reason populated");

  // 3. Switch to Solver mode, add a cut, wire it, and export Solver L2 config.
  w->set_mode(WorkbenchMode::Solver, true);
  QApplication::processEvents();
  check(w->mode() == WorkbenchMode::Solver, "switched to Solver mode");
  check(!w->has_validation_errors(), "Solver starter graph has zero errors");

  const std::string cut_id = w->add_component_node("capacity_cut");
  check(!cut_id.empty(), "added capacity_cut node");
  check(w->connect_nodes("n1", "", cut_id, "", &conn_err), "linked capacity_cut to alns_solver");
  check(!w->has_validation_errors(), "Solver graph valid after linking cut");

  const QString solver_export_path = tmp.filePath(QStringLiteral("solver_run.json"));
  check(w->export_l2_file(solver_export_path, &err), "export Solver L2 config JSON");
  QFile sf(solver_export_path);
  check(sf.open(QIODevice::ReadOnly), "open exported Solver L2 config");
  const QByteArray bytes = sf.readAll();
  check(bytes.contains("\"mode\": \"solver\""), "exported Solver config has mode=solver");
  check(bytes.contains("\"capacity_cut\""), "exported Solver config includes capacity_cut");

  // 4. Reload saved ML graph and verify mode restores cleanly.
  check(w->open_graph_file(ml_graph_path, &err), "re-open saved ML graph");
  check(w->mode() == WorkbenchMode::MlModel, "mode restored to MlModel on open");

  // 5. Load a custom L0 catalog file from disk.
  const QString cat_path = tmp.filePath(QStringLiteral("catalog.json"));
  {
    QFile cf(cat_path);
    check(cf.open(QIODevice::WriteOnly), "write temp L0 catalog");
    cf.write(QByteArray::fromStdString(dump_json(catalog_to_json(make_starter_catalog()), 2)));
  }
  check(w->load_catalog_file(cat_path, &err), "load L0 catalog JSON from disk");

  // 6. Lane 22: Run straight from canvas (dry-run by default) updates per-node status & log.
  check(w->is_dry_run_default(), "dry-run checkbox is enabled by default");
  QString run_err;
  check(w->run_graph(&run_err), "offline dry-run from canvas succeeds");
  QApplication::processEvents();
  check(w->node_run_state("n1") == NodeRunState::Done, "n1 marked Done after dry-run");
  check(w->node_run_state("n4") == NodeRunState::Done, "n4 marked Done after dry-run");
  check(w->run_log_text().contains(QStringLiteral("offline dry-run")),
        "run log records offline dry-run trace");
  check(w->run_log_text().contains(QStringLiteral("[node:n1] done")),
        "run log records per-node completion");

  // 7. Lane 22: Multi-select, copy/paste, undo, redo.
  const std::size_t base_nodes = w->graph().nodes.size();
  const std::size_t base_edges = w->graph().edges.size();
  w->select_nodes({"n1", "n2"});
  check(w->copy_selected(), "copy_selected succeeds for 2 nodes");
  const auto pasted = w->paste_from_clipboard();
  check(pasted.size() == 2, "paste_from_clipboard created 2 nodes");
  check(w->graph().nodes.size() == base_nodes + 2, "node count increased by 2 after paste");
  check(w->graph().edges.size() == base_edges + 1, "internal edge copied on paste");
  check(w->can_undo(), "can_undo true after paste");
  check(w->undo(), "undo reverts paste");
  check(w->graph().nodes.size() == base_nodes, "undo restored node count");
  check(w->can_redo(), "can_redo true after undo");
  check(w->redo(), "redo re-applies paste");
  check(w->graph().nodes.size() == base_nodes + 2, "redo restored pasted nodes");

  // 8. Lane 22: Sub-graph grouping, save/load preservation, and ungroup.
  w->select_nodes({"n1", "n2"});
  const std::string gid = w->group_selected("Encoder Block");
  check(!gid.empty(), "group_selected created sub-graph group");
  check(w->graph().groups.size() == 1, "graph holds 1 group");

  const QString grouped_path = tmp.filePath(QStringLiteral("grouped_ml.json"));
  check(w->save_graph_file(grouped_path, &err), "save grouped graph");
  check(w->open_graph_file(grouped_path, &err), "re-open grouped graph");
  check(w->graph().groups.size() == 1, "re-opened graph preserves group");
  check(w->graph().groups[0].label == "Encoder Block", "re-opened group label preserved");

  w->select_nodes({"n1"});
  check(w->ungroup_selected(), "ungroup_selected removes group");
  check(w->graph().groups.empty(), "groups empty after ungroup");

  check(g_form_takeat_warnings == 0, "inspector rebuild does not warn QFormLayout::takeAt");

  // Parentless widget: destroy it while QApplication is still alive so a
  // QGraphicsScene::selectionChanged-after-~WorkbenchCanvas abort is caught here.
  delete w;
  screen.reset();
  QApplication::processEvents();

  std::cout << "workbench_gui_smoke_test: " << g_checks << " checks passed\n";
  return 0;
}
