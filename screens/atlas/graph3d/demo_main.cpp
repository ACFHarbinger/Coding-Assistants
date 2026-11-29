// Standalone real-window Wayland verification & screenshot harness for the
// Lore Atlas 3D relationship graph pop-out window (#274, lane U2).
//
// Usage:
//   ./atlas_graph_3d_demo [--fixture path/to/lore_index.json] [--repo-root path/to/repo]
//                         [--screenshot-dir ~/RoguePlay-Data/screenshots/gemini-3]

#include <QApplication>
#include <QDir>
#include <QImage>
#include <QPainter>
#include <QPixmap>
#include <QQuickWidget>
#include <QString>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/testutil/isolated_settings.hpp"
#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_window.hpp"

namespace {

std::filesystem::path find_repo_root() {
  std::filesystem::path cur = std::filesystem::current_path();
  for (int i = 0; i < 8; ++i) {
    if (std::filesystem::exists(cur / "control/test/fixtures/lore_index_v0.json")) return cur;
    if (!cur.has_parent_path() || cur.parent_path() == cur) break;
    cur = cur.parent_path();
  }
  return {};
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

// Captures the full window by compositing the QQuickWidget framebuffer onto the QWidget
// grab so Wayland RHI Quick3D content is captured faithfully with zero desktop bleed.
void capture_window(rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow& win,
                    const QString& out_path) {
  QPixmap pm = win.grab();
  if (auto* qw = win.quick_widget()) {
    const QImage fb = qw->grabFramebuffer();
    if (!fb.isNull()) {
      QPainter p(&pm);
      const QPoint pos = qw->mapTo(&win, QPoint(0, 0));
      p.drawImage(QRect(pos, qw->size()), fb);
    }
  }
  pm.save(out_path);
  std::cout << "saved " << out_path.toStdString() << " (" << pm.width() << "x" << pm.height()
            << ")\n";
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  std::filesystem::path repo_root = find_repo_root();
  std::filesystem::path fixture_path;
  QString screenshot_dir;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--fixture" && i + 1 < argc) {
      fixture_path = argv[++i];
    } else if (arg == "--repo-root" && i + 1 < argc) {
      repo_root = argv[++i];
    } else if (arg == "--screenshot-dir" && i + 1 < argc) {
      screenshot_dir = QString::fromUtf8(argv[++i]);
    }
  }

  if (fixture_path.empty() && !repo_root.empty()) {
    fixture_path = repo_root / "control/test/fixtures/lore_index_v0.json";
  }

  rp::dashboard::atlas_shell::AtlasIndex idx;
  std::string err;
  if (!rp::dashboard::atlas_shell::parse_lore_index_json(read_file(fixture_path), idx, &err)) {
    std::cerr << "Failed to parse fixture " << fixture_path << ": " << err << "\n";
    return 1;
  }

  rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow win;
  win.set_repo_root(repo_root);
  win.set_reduced_motion(true);  // Deterministic instant camera moves for captures
  win.set_index(idx);
  win.resize(1240, 800);
  win.show();

  if (screenshot_dir.isEmpty()) {
    return app.exec();
  }

  QDir().mkpath(screenshot_dir);

  // Scripted Wayland real-window capture sequence across all key U2 states.
  QTimer::singleShot(900, &win, [&]() {
    capture_window(win, screenshot_dir + QStringLiteral("/274_01_overview.png"));
    win.set_selected_id(QStringLiteral("thalassa"));
    QTimer::singleShot(500, &win, [&]() {
      capture_window(win, screenshot_dir + QStringLiteral("/274_02_thalassa_1hop.png"));
      win.set_filters({}, false, true);  // GDD: ON
      QTimer::singleShot(450, &win, [&]() {
        capture_window(win, screenshot_dir + QStringLiteral("/274_03_gdd_on.png"));
        win.set_filters({}, false, false);  // GDD: OFF
        win.set_safe_share(true);           // Safe Share: T0 masked
        QTimer::singleShot(450, &win, [&]() {
          capture_window(win, screenshot_dir + QStringLiteral("/274_04_safe_share_t0.png"));
          win.set_safe_share(false);
          win.set_selected_id(QStringLiteral("charlotte"));
          win.focus_selected();
          QTimer::singleShot(500, &win, [&]() {
            capture_window(win, screenshot_dir + QStringLiteral("/274_05_focus_charlotte.png"));
            app.quit();
          });
        });
      });
    });
  });

  return app.exec();
}
