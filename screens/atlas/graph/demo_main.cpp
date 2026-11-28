// Real-window verification & screenshot capture for Atlas §7 graph (#265).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_graph_demo --fixture <lore_index_v0.json> --capture-dir ~/RoguePlay-Data/screenshots/cursor

#include <QApplication>
#include <QDir>
#include <QGuiApplication>
#include <QPixmap>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/screens/atlas/graph/atlas_graph_widget.hpp"

namespace {

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return {};
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

const char* kVelvet = R"(
  QWidget { background: #140d0a; color: #f0e2d0; }
  QLabel { color: #f0e2d0; }
)";

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(kVelvet);

  std::filesystem::path fixture;
  QString capture_dir;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--fixture") fixture = argv[++i];
    if (arg == "--capture-dir") capture_dir = QString::fromLocal8Bit(argv[++i]);
  }
  if (fixture.empty()) {
    fixture = std::filesystem::path(argv[0]).parent_path() / ".." / ".." / ".." / ".." /
              "screens" / "atlas" / "graph" / "test" / "fixtures" / "lore_index_v0.json";
  }
  // Source-tree fixture (stable regardless of build dir).
  const auto src_fixture = std::filesystem::path(__FILE__).parent_path() / "test" / "fixtures" /
                           "lore_index_v0.json";
  if (std::filesystem::exists(src_fixture)) fixture = src_fixture;

  const std::string json = read_file(fixture);
  if (json.empty()) {
    std::cerr << "atlas_graph_demo: could not read fixture at " << fixture << "\n";
    return 1;
  }

  rp::dashboard::atlas_graph::AtlasGraphWidget w;
  w.setWindowTitle("Rogue Play Dashboard — Lore Atlas graph (#265)");
  w.resize(1280, 820);
  std::string err;
  if (!w.set_index_json(json, &err)) {
    std::cerr << "atlas_graph_demo: parse failed: " << err << "\n";
    return 1;
  }
  w.show();

  if (capture_dir.isEmpty()) {
    return app.exec();
  }

  QDir().mkpath(capture_dir);
  auto grab = [&](const QString& filename) {
    app.processEvents();
    app.processEvents();
    const QPixmap pm = w.grab();
    const QString out = QDir(capture_dir).filePath(filename);
    pm.save(out, "PNG");
    std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
              << ")\n";
  };

  QTimer::singleShot(400, [&]() {
    std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
    w.fit_to_window();
    grab("265_01_graph_default_mechanics_off.png");

    w.set_show_mechanics(true);
    w.fit_to_window();
    grab("265_02_graph_mechanics_on.png");

    w.set_show_mechanics(false);
    w.set_selected_entity(QStringLiteral("charlotte"));
    grab("265_03_graph_charlotte_selected.png");

    w.set_selected_entity(QStringLiteral("sovereign_sanctum"));
    grab("265_04_graph_sanctum_region_node.png");

    w.set_undecided_only(true);
    w.set_show_mechanics(true);
    grab("265_05_graph_undecided_dashed.png");

    w.set_undecided_only(false);
    w.set_show_mechanics(true);
    w.set_search_query(QStringLiteral("thalassa"));
    grab("265_06_graph_search_thalassa.png");

    app.quit();
  });

  return app.exec();
}
