// Standalone real-window launcher & Wayland verification driver for AtlasMapWidget (#263).
// Never saves screenshots inside the repo — callers must pass an external dir
// under ~/RoguePlay-Data/screenshots/gemini-1/ when capturing.
#include "atlas_map_widget.hpp"

#include <QApplication>
#include <QDir>
#include <QEventLoop>
#include <QHBoxLayout>
#include <QLabel>
#include <QMainWindow>
#include <QMouseEvent>
#include <QPushButton>
#include <QTimer>
#include <QVBoxLayout>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>

using namespace rp::dashboard::atlas;

namespace {

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

}  // namespace

int main(int argc, char** argv) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QString capture_dir;
  for (int i = 1; i < argc; ++i) {
    const QString arg = QString::fromLocal8Bit(argv[i]);
    if (arg == "--capture-dir" && i + 1 < argc) {
      capture_dir = QString::fromLocal8Bit(argv[++i]);
    }
  }

  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  const auto wm_path = repo_root / "game/data/world_map/world_map.json";
  const auto plate_path = repo_root / "game/art/concepts/world-map/base-map-locked.png";

  QMainWindow win;
  win.setWindowTitle("Lore Atlas Map Canvas (#263 — Gemini Cross A)");
  win.resize(1360, 820);

  auto* central = new QWidget(&win);
  auto* root = new QVBoxLayout(central);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(0);

  auto* bar = new QWidget(central);
  bar->setStyleSheet("background: #1a1521; color: #f2ece2; border-bottom: 1px solid #3c3048;");
  auto* bar_l = new QHBoxLayout(bar);
  bar_l->setContentsMargins(10, 6, 10, 6);
  auto* status = new QLabel("Loading locked plate...", bar);
  auto* btn_fit = new QPushButton("Fit (1x cluster)", bar);
  auto* btn_causeway = new QPushButton("Causeway 2.4x", bar);
  auto* btn_undecided = new QPushButton("Undecided only", bar);
  btn_undecided->setCheckable(true);
  bar_l->addWidget(status, 1);
  bar_l->addWidget(btn_fit);
  bar_l->addWidget(btn_causeway);
  bar_l->addWidget(btn_undecided);

  auto* map = new AtlasMapWidget(central);
  root->addWidget(bar);
  root->addWidget(map, 1);
  win.setCentralWidget(central);

  std::string err;
  if (!map->set_atlas_json(read_file(wm_path), &err)) {
    std::cerr << "Failed to parse world_map.json: " << err << "\n";
    return 1;
  }

  QObject::connect(btn_fit, &QPushButton::clicked, map, &AtlasMapWidget::fit_to_window);
  QObject::connect(btn_causeway, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 2.4); });
  QObject::connect(btn_undecided, &QPushButton::toggled, map, &AtlasMapWidget::set_undecided_only);
  QObject::connect(map, &AtlasMapWidget::pin_clicked, [status](const QString& id) {
    status->setText("Selected pin: " + id);
  });
  QObject::connect(map, &AtlasMapWidget::cluster_clicked,
                   [status](const QString& id, const QStringList& members) {
                     status->setText("Cluster " + id + ": " + members.join(", "));
                   });
  QObject::connect(map, &AtlasMapWidget::plate_validation_changed,
                   [status](bool ok, const QString& msg) {
                     status->setText(ok ? "Locked plate verified (SHA-256 OK, 1672x941)" : msg);
                   });

  win.show();
  map->set_plate_path_async(QString::fromStdString(plate_path.string()));

  if (!capture_dir.isEmpty()) {
    QDir().mkpath(capture_dir);
    QEventLoop loop;
    QObject::connect(map, &AtlasMapWidget::plate_load_finished, &loop, &QEventLoop::quit);
    QTimer::singleShot(5000, &loop, &QEventLoop::quit);
    loop.exec();
    QApplication::processEvents();

    auto snap = [&](const QString& name) {
      win.repaint();
      win.grab().save(capture_dir + "/" + name);
    };

    // 1. Fit overview (Causeway Island (3) cluster badge + Sanctum inferred diamond).
    map->fit_to_window();
    QApplication::processEvents();
    snap("263_01_fit_overview.png");

    // 2. Hover Sovereign Sanctum (inferred placement + drafted coords hover card).
    QApplication::processEvents();
    for (const auto& item : map->laid_out_items()) {
      if (item.id == "sovereign_sanctum") {
        const QPointF pt(item.sx, item.sy);
        QMouseEvent mv(QEvent::MouseMove, pt, map->mapToGlobal(pt), Qt::NoButton, Qt::NoButton,
                       Qt::NoModifier);
        QApplication::sendEvent(map, &mv);
        break;
      }
    }
    snap("263_02_hover_sanctum_inferred.png");
    const bool sanctum_hover_ok = map->hover_card_visible();

    // 3. Zoom 2.5x onto Causeway Island (3 drafted-coord pins expanded cleanly + hover Conservatory).
    map->focus_pin("iron_conservatory", 2.5);
    QApplication::processEvents();
    for (const auto& item : map->laid_out_items()) {
      if (item.id == "iron_conservatory") {
        const QPointF pt(item.sx, item.sy);
        QMouseEvent mv(QEvent::MouseMove, pt, map->mapToGlobal(pt), Qt::NoButton, Qt::NoButton,
                       Qt::NoModifier);
        QApplication::sendEvent(map, &mv);
        break;
      }
    }
    snap("263_03_causeway_expanded_2_5x.png");
    const bool cons_hover_ok = map->hover_card_visible();

    // 4. Undecided-only filter at fit view (Sanctum + Causeway drafted coords only).
    map->set_hovered_pin("");
    btn_undecided->setChecked(true);
    map->fit_to_window();
    snap("263_04_undecided_only.png");

    // 5. Tampered SHA-256 hash guard refusal banner (0 pins drawn).
    btn_undecided->setChecked(false);
    QImage real_plate(QString::fromStdString(plate_path.string()));
    map->load_plate_direct(real_plate,
                           "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef");
    snap("263_05_hash_mismatch_refusal.png");

    std::cout << "QPA platform: " << QApplication::platformName().toStdString()
              << " | hover_sanctum=" << (sanctum_hover_ok ? "OK" : "MISSING")
              << " | hover_conservatory=" << (cons_hover_ok ? "OK" : "MISSING")
              << " | SUMMARY 263: captured 5 views to " << capture_dir.toStdString() << "\n";
    return (sanctum_hover_ok && cons_hover_ok) ? 0 : 1;
  }

  return app.exec();
}
