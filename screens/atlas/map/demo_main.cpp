// Standalone real-window launcher & Wayland verification driver for AtlasMapWidget (#263, #276 U4).
// Supports `--fixture <path-to-lore_index_v0.json>` (defaults to control/test/fixtures/lore_index_v0.json
// or game/data/world_map/world_map.json). Never saves screenshots inside the repo — callers must pass
// an external dir under ~/RoguePlay-Data/screenshots/gemini-1/ when capturing.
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
  QString fixture_override;
  for (int i = 1; i < argc; ++i) {
    const QString arg = QString::fromLocal8Bit(argv[i]);
    if (arg == "--capture-dir" && i + 1 < argc) {
      capture_dir = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--fixture" && i + 1 < argc) {
      fixture_override = QString::fromLocal8Bit(argv[++i]);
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
  win.setWindowTitle("Lore Atlas Map Canvas (#276 U4 — Gemini Cross A)");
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
  auto* btn_causeway = new QPushButton("Causeway 2.4x", bar);
  auto* btn_empire = new QPushButton("Eastern Empire 2.4x", bar);
  auto* btn_safe = new QPushButton("Safe Share: T0", bar);
  btn_safe->setCheckable(true);
  auto* btn_motion = new QPushButton("Motion: ON", bar);
  btn_motion->setCheckable(true);
  btn_motion->setChecked(true);
  bar_l->addWidget(status, 1);
  bar_l->addWidget(btn_fit);
  bar_l->addWidget(btn_causeway);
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
                   [map]() { map->focus_pin("iron_conservatory", 2.4); });
  QObject::connect(btn_empire, &QPushButton::clicked,
                   [map]() { map->focus_pin("eastern_empire", 2.4); });
  QObject::connect(btn_safe, &QPushButton::toggled, map, &AtlasMapWidget::set_safe_share);
  QObject::connect(btn_motion, &QPushButton::toggled, [map, btn_motion](bool on) {
    btn_motion->setText(on ? "Motion: ON" : "Motion: OFF");
    map->set_animations_enabled(on);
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
    // Allow async medallion/region vignette loader thread to finish before grabbing.
    QTimer::singleShot(400, &loop, &QEventLoop::quit);
    loop.exec();
    QApplication::processEvents();

    auto snap = [&](const QString& name) {
      map->finish_animations_now();
      win.repaint();
      win.grab().save(capture_dir + "/" + name);
    };

    // 1. Fit 1x overview with Region Art vignettes, Picked Medallions, 1-pip portraits, Causeway (3).
    map->fit_to_window();
    snap("276_01_overview_medallions_and_region_art.png");

    // 2. Causeway 2.4x expanded + Iron Conservatory portrait hover card (Thalassa '?', Rose, Bailiff).
    map->focus_pin("iron_conservatory", 2.4);
    map->finish_animations_now();
    map->set_hovered_pin("iron_conservatory");
    snap("276_02_causeway_portraits_hover_card.png");

    // 3. Eastern Empire 2.4x showing 3 stacked portrait pips + '+1' overflow + 4-portrait hover card.
    map->focus_pin("eastern_empire", 2.4);
    map->finish_animations_now();
    map->set_hovered_pin("eastern_empire");
    snap("276_03_eastern_empire_pips_and_hover.png");

    // 4. Sovereign Sanctum (inferred 55% desaturated art + hatched diamond + hover card) + Layers popover.
    map->focus_pin("sovereign_sanctum", 2.0);
    map->finish_animations_now();
    map->set_hovered_pin("sovereign_sanctum");
    map->set_layers_popover_visible(true);
    snap("276_04_sanctum_inferred_and_layers_popover.png");
    map->set_layers_popover_visible(false);

    // 5. Safe Share ON (Rule 7): T0 MASK on all >T0/unknown portraits on pins & hover card.
    btn_safe->setChecked(true);
    map->focus_pin("sovereign_sanctum", 2.0);
    map->finish_animations_now();
    map->set_hovered_pin("sovereign_sanctum");
    snap("276_05_safe_share_t0_masked.png");
    btn_safe->setChecked(false);

    // 6. Hash mismatch refusal: 0 region art, 0 pins drawn (Rule 6).
    map->set_hovered_pin("");
    QImage real_plate(QString::fromStdString(plate_path.string()));
    map->load_plate_direct(real_plate,
                           "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef");
    snap("276_06_hash_mismatch_refusal.png");

    std::cout << "QPA platform: " << QApplication::platformName().toStdString()
              << " | SUMMARY 276: captured 6 views to " << capture_dir.toStdString() << "\n";
    return 0;
  }

  return app.exec();
}
