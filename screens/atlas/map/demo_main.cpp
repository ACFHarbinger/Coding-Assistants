// Standalone real-window launcher & Wayland verification driver for AtlasMapWidget
// (#263, #276 U4, #284 U8b). Supports `--fixture <path-to-json>` (defaults to
// control/test/fixtures/lore_index_v0.json or game/data/world_map/world_map.json) and
// `--mode 284` for the deep-zoom building layer capture suite (1x / 2.5x / 4x).
// Never saves screenshots inside the repo — callers must pass an external dir under
// ~/RoguePlay-Data/screenshots/gemini-1/ when capturing.
#include "atlas_map_widget.hpp"

#include <QApplication>
#include <QDir>
#include <QEventLoop>
#include <QHBoxLayout>
#include <QLabel>
#include <QMainWindow>
#include <QMouseEvent>
#include <QPainter>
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

// Simple crisp architectural test sprite (only used in demo 284 view 5 to show sprite-loaded state).
QImage make_demo_spire_sprite() {
  QImage img(96, 96, QImage::Format_ARGB32_Premultiplied);
  img.fill(Qt::transparent);
  QPainter p(&img);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setPen(QPen(QColor(227, 184, 87), 2.5));
  p.setBrush(QColor(52, 42, 66, 235));
  QPolygonF tower;
  tower << QPointF(48, 12) << QPointF(62, 34) << QPointF(66, 78) << QPointF(30, 78)
        << QPointF(34, 34);
  p.drawPolygon(tower);
  p.setBrush(QColor(246, 208, 124, 230));
  p.setPen(Qt::NoPen);
  p.drawRect(QRectF(43, 40, 10, 14));
  p.drawRect(QRectF(41, 60, 14, 18));
  p.setPen(QPen(QColor(227, 184, 87), 2.0));
  p.drawLine(QPointF(20, 80), QPointF(76, 80));
  return img;
}

}  // namespace

int main(int argc, char** argv) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QString capture_dir;
  QString fixture_override;
  QString capture_mode = "284";
  for (int i = 1; i < argc; ++i) {
    const QString arg = QString::fromLocal8Bit(argv[i]);
    if (arg == "--capture-dir" && i + 1 < argc) {
      capture_dir = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--fixture" && i + 1 < argc) {
      fixture_override = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--mode" && i + 1 < argc) {
      capture_mode = QString::fromLocal8Bit(argv[++i]);
    }
  }

  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  std::filesystem::path json_path =
      fixture_override.isEmpty()
          ? (repo_root / "control/test/fixtures/lore_index_v0.json")
          : std::filesystem::path(fixture_override.toStdString());
  if (!std::filesystem::exists(json_path)) {
    json_path = repo_root / "game/data/world_map/world_map.json";
  }
  const auto plate_path = repo_root / "game/art/concepts/world-map/base-map-locked.png";

  QMainWindow win;
  win.setWindowTitle("Lore Atlas Map Canvas (#276 U4 + #284 U8b — Gemini Cross A)");
  win.resize(1360, 820);

  auto* central = new QWidget(&win);
  auto* root = new QVBoxLayout(central);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(0);

  auto* bar = new QWidget(central);
  bar->setStyleSheet(
      "background: #1a1521; color: #f2ece2; border-bottom: 1px solid #3c3048;"
      "QPushButton { background: #261f30; color: #f2ece2; border: 1px solid #4a3b5c; "
      "border-radius: 5px; padding: 4px 10px; }"
      "QPushButton:checked { background: #3b2d4b; border-color: #e3b857; color: #e3b857; }");
  auto* bar_l = new QHBoxLayout(bar);
  bar_l->setContentsMargins(10, 6, 10, 6);
  auto* status = new QLabel("Loading locked plate...", bar);
  auto* btn_fit = new QPushButton("Fit (1x)", bar);
  auto* btn_causeway = new QPushButton("Causeway 2.5x", bar);
  auto* btn_causeway4 = new QPushButton("Causeway 4x", bar);
  auto* btn_empire = new QPushButton("Eastern Empire 4x", bar);
  auto* btn_safe = new QPushButton("Safe Share: T0", bar);
  btn_safe->setCheckable(true);
  auto* btn_motion = new QPushButton("Motion: ON", bar);
  btn_motion->setCheckable(true);
  btn_motion->setChecked(true);
  bar_l->addWidget(status, 1);
  bar_l->addWidget(btn_fit);
  bar_l->addWidget(btn_causeway);
  bar_l->addWidget(btn_causeway4);
  bar_l->addWidget(btn_empire);
  bar_l->addWidget(btn_safe);
  bar_l->addWidget(btn_motion);

  auto* map = new AtlasMapWidget(central);
  map->set_repo_root(QString::fromStdString(repo_root.string()));
  root->addWidget(bar);
  root->addWidget(map, 1);
  win.setCentralWidget(central);

  std::string err;
  if (!map->set_atlas_json(read_file(json_path), &err)) {
    std::cerr << "Failed to parse " << json_path << ": " << err << "\n";
    return 1;
  }

  QObject::connect(btn_fit, &QPushButton::clicked, map, &AtlasMapWidget::fit_to_window);
  QObject::connect(btn_causeway, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 2.5); });
  QObject::connect(btn_causeway4, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 4.0); });
  QObject::connect(btn_empire, &QPushButton::clicked,
                   [map]() { map->focus_pin("eastern_empire", 4.0); });
  QObject::connect(btn_safe, &QPushButton::toggled, map, &AtlasMapWidget::set_safe_share);
  QObject::connect(btn_motion, &QPushButton::toggled, [map, btn_motion](bool on) {
    btn_motion->setText(on ? "Motion: ON" : "Motion: OFF");
    map->set_animations_enabled(on);
  });
  QObject::connect(map, &AtlasMapWidget::building_clicked,
                   [status](const QString& rid, const QString& bid) {
                     status->setText(QString("building_clicked -> region=%1 · building=%2")
                                         .arg(rid, bid));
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
    // Allow async medallion/region vignette/building sprite loader thread to finish before grabbing.
    QTimer::singleShot(400, &loop, &QEventLoop::quit);
    loop.exec();
    QApplication::processEvents();

    auto snap = [&](const QString& name) {
      map->finish_animations_now();
      win.repaint();
      win.grab().save(capture_dir + "/" + name);
    };

    if (capture_mode == "276") {
      map->fit_to_window();
      snap("276_01_overview_medallions_and_region_art.png");

      map->focus_pin("iron_conservatory", 2.4);
      map->finish_animations_now();
      map->set_hovered_pin("iron_conservatory");
      snap("276_02_causeway_portraits_hover_card.png");

      map->focus_pin("eastern_empire", 2.4);
      map->finish_animations_now();
      map->set_hovered_pin("eastern_empire");
      snap("276_03_eastern_empire_pips_and_hover.png");

      map->focus_pin("sovereign_sanctum", 2.0);
      map->finish_animations_now();
      map->set_hovered_pin("sovereign_sanctum");
      map->set_layers_popover_visible(true);
      snap("276_04_sanctum_inferred_and_layers_popover.png");
      map->set_layers_popover_visible(false);

      btn_safe->setChecked(true);
      map->focus_pin("sovereign_sanctum", 2.0);
      map->finish_animations_now();
      map->set_hovered_pin("sovereign_sanctum");
      snap("276_05_safe_share_t0_masked.png");
      btn_safe->setChecked(false);

      map->set_hovered_pin("");
      QImage real_plate(QString::fromStdString(plate_path.string()));
      map->load_plate_direct(real_plate,
                             "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef");
      snap("276_06_hash_mismatch_refusal.png");

      std::cout << "QPA platform: " << QApplication::platformName().toStdString()
                << " | SUMMARY 276: captured 6 views to " << capture_dir.toStdString() << "\n";
      return 0;
    }

    // Mode 284 (U8b): 1x / 2.5x / 4x real-window Wayland verification for deep-zoom building layer.
    // 1. Fit 1x overview: 0 buildings drawn (clean world view).
    map->fit_to_window();
    map->set_hovered_pin("");
    map->set_hovered_building("", "");
    snap("284_01_1x_fit_no_buildings.png");

    // 2. Causeway 2.5x: all 6 Causeway buildings faded in cleanly (outline markers under pins).
    map->focus_pin("iron_conservatory", 2.5);
    map->finish_animations_now();
    map->set_hovered_building("iron_conservatory", "academy_courtyard");
    snap("284_02_2p5x_causeway_buildings_hover.png");

    // 3. Causeway 4x: deep local zoom with larger building markers, faded 35% region art, and hover card.
    map->focus_pin("iron_conservatory", 4.0);
    map->finish_animations_now();
    map->set_selected_building("iron_conservatory", "velvet_salon");
    map->set_hovered_building("iron_conservatory", "velvet_salon");
    snap("284_03_4x_causeway_deep_zoom.png");
    map->set_selected_building("", "");

    // 4. Sovereign Sanctum 2.5x: inferred building (~ Sanctum Citadel) + Layers popover with Buildings toggle.
    map->focus_pin("sovereign_sanctum", 2.5);
    map->finish_animations_now();
    map->set_hovered_building("sovereign_sanctum", "sanctum_citadel");
    map->set_layers_popover_visible(true);
    snap("284_04_2p5x_sanctum_inferred_building.png");
    map->set_layers_popover_visible(false);

    // 5. Eastern Empire 4x: synthetic test sprite on Dead Capital alongside outline markers on Gothic Spires & Torii.
    map->set_building_sprite_image("eastern_empire", "dead_capital", make_demo_spire_sprite());
    map->focus_pin("eastern_empire", 4.0);
    map->finish_animations_now();
    map->set_hovered_building("eastern_empire", "dead_capital");
    snap("284_05_4x_eastern_empire_sprite_and_outlines.png");

    // 6. Hash mismatch refusal: 0 pins, 0 buildings, 0 region art (Rule 6).
    map->set_hovered_building("", "");
    map->set_hovered_pin("");
    QImage real_plate(QString::fromStdString(plate_path.string()));
    map->load_plate_direct(real_plate,
                           "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef");
    snap("284_06_hash_mismatch_refuses_buildings.png");

    std::cout << "QPA platform: " << QApplication::platformName().toStdString()
              << " | SUMMARY 284: captured 6 views to " << capture_dir.toStdString() << "\n";
    return 0;
  }

  return app.exec();
}
