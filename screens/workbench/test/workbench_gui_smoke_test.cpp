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

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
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

  std::cout << "workbench_gui_smoke_test: " << g_checks << " checks passed\n";
  return 0;
}
