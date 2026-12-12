// Standalone real-window launcher & Wayland verification driver for AtlasMapWidget
// (#263, #276 U4, #284 U8b, #292 U8f).
// Defaults to the LIVE `control` lore-index (`cd control && PYTHONPATH=. python3 -m src.main lore-index`)
// so the demo can never diverge from the real dashboard again. Optional overrides:
//   --fixture <path>      Load a specific JSON file instead of live lore-index
//   --control-dir <path>  Run live lore-index from a specific control/ directory
//   --data-root <path>    Override $ROGUE_PLAY_DATA (e.g. empty dir to showcase icons without sprites)
//   --capture-dir <path>  Save Wayland screenshots strictly outside the repo (~/RoguePlay-Data/screenshots/gemini-1/)
//   --mode 292|284|276    Capture suite (default: 292)
#include "screens/atlas/map/atlas_map_widget.hpp"

#include <QApplication>
#include <QDir>
#include <QEventLoop>
#include <QHBoxLayout>
#include <QLabel>
#include <QMainWindow>
#include <QMouseEvent>
#include <QPainter>
#include <QProcess>
#include <QProcessEnvironment>
#include <QPushButton>
#include <QTimer>
#include <QVBoxLayout>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::atlas;

namespace {

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

bool load_live_lore_index(const std::filesystem::path& control_dir, std::string& json_out,
                          std::string& err_out) {
  QProcess proc;
  proc.setWorkingDirectory(QString::fromStdString(control_dir.string()));
  QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
  env.insert("PYTHONPATH", ".");
  proc.setProcessEnvironment(env);
  proc.start("python3", {"-m", "src.main", "lore-index"});
  if (!proc.waitForStarted(5000)) {
    err_out = "failed to start python3 -m src.main lore-index";
    return false;
  }
  if (!proc.waitForFinished(15000)) {
    proc.kill();
    err_out = "timed out waiting for python3 -m src.main lore-index";
    return false;
  }
  if (proc.exitStatus() != QProcess::NormalExit || proc.exitCode() != 0) {
    err_out = "lore-index failed (exit " + std::to_string(proc.exitCode()) +
              "): " + proc.readAllStandardError().toStdString();
    return false;
  }
  json_out = proc.readAllStandardOutput().toStdString();
  if (json_out.empty()) {
    err_out = "lore-index produced empty stdout";
    return false;
  }
  return true;
}

// Simple crisp architectural test sprite (only used in mode 284 view 5).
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
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QString capture_dir;
  QString fixture_override;
  QString control_dir_override;
  QString data_root_override;
  QString capture_mode = "292";
  for (int i = 1; i < argc; ++i) {
    const QString arg = QString::fromLocal8Bit(argv[i]);
    if (arg == "--capture-dir" && i + 1 < argc) {
      capture_dir = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--fixture" && i + 1 < argc) {
      fixture_override = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--control-dir" && i + 1 < argc) {
      control_dir_override = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--data-root" && i + 1 < argc) {
      data_root_override = QString::fromLocal8Bit(argv[++i]);
    } else if (arg == "--mode" && i + 1 < argc) {
      capture_mode = QString::fromLocal8Bit(argv[++i]);
    }
  }

  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  const std::filesystem::path control_dir =
      control_dir_override.isEmpty()
          ? (repo_root / "control")
          : std::filesystem::path(control_dir_override.toStdString());
  const auto plate_path = repo_root / "game/art/concepts/world-map/base-map-locked.png";

  std::string json_text;
  std::string source_tag;
  if (!fixture_override.isEmpty()) {
    const std::filesystem::path fp(fixture_override.toStdString());
    if (!std::filesystem::exists(fp)) {
      std::cerr << "Fixture file not found: " << fp << "\n";
      return 1;
    }
    json_text = read_file(fp);
    source_tag = "fixture: " + fp.filename().string();
  } else {
    std::string live_err;
    if (!load_live_lore_index(control_dir, json_text, live_err)) {
      std::cerr << "Failed to build live lore-index from " << control_dir << ": " << live_err
                << "\n";
      return 1;
    }
    source_tag = "live lore-index (" + control_dir.string() + ")";
  }

  QMainWindow win;
  win.setWindowTitle("Lore Atlas Map Canvas (#292 U8f — Live Lore Index — Gemini Cross A)");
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
  auto* btn_causeway18 = new QPushButton("Causeway 1.8x", bar);
  auto* btn_causeway25 = new QPushButton("Causeway 2.5x", bar);
  auto* btn_causeway4 = new QPushButton("Causeway 4x", bar);
  auto* btn_empire = new QPushButton("Eastern Empire 3.2x", bar);
  auto* btn_safe = new QPushButton("Safe Share: T0", bar);
  btn_safe->setCheckable(true);
  auto* btn_motion = new QPushButton("Motion: ON", bar);
  btn_motion->setCheckable(true);
  btn_motion->setChecked(true);
  bar_l->addWidget(status, 1);
  bar_l->addWidget(btn_fit);
  bar_l->addWidget(btn_causeway18);
  bar_l->addWidget(btn_causeway25);
  bar_l->addWidget(btn_causeway4);
  bar_l->addWidget(btn_empire);
  bar_l->addWidget(btn_safe);
  bar_l->addWidget(btn_motion);

  auto* map = new AtlasMapWidget(central);
  map->set_repo_root(QString::fromStdString(repo_root.string()));
  if (!data_root_override.isEmpty()) {
    map->set_data_root(data_root_override);
  }
  root->addWidget(bar);
  root->addWidget(map, 1);
  win.setCentralWidget(central);

  std::string err;
  if (!map->set_atlas_json(json_text, &err)) {
    std::cerr << "Failed to parse " << source_tag << ": " << err << "\n";
    return 1;
  }

  QObject::connect(btn_fit, &QPushButton::clicked, map, &AtlasMapWidget::fit_to_window);
  QObject::connect(btn_causeway18, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 1.8); });
  QObject::connect(btn_causeway25, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 2.5); });
  QObject::connect(btn_causeway4, &QPushButton::clicked,
                   [map]() { map->focus_pin("iron_conservatory", 4.0); });
  QObject::connect(btn_empire, &QPushButton::clicked,
                   [map]() { map->focus_pin("eastern_empire", 3.2); });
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
                   [status, source_tag](bool ok, const QString& msg) {
                     status->setText(
                         ok ? QString("Locked plate OK · %1").arg(QString::fromStdString(source_tag))
                            : msg);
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
    QTimer::singleShot(450, &loop, &QEventLoop::quit);
    loop.exec();
    QApplication::processEvents();

    auto snap = [&](const QString& name) {
      map->finish_animations_now();
      win.repaint();
      win.grab().save(capture_dir + "/" + name);
    };

    if (capture_mode == "292") {
      // 1. Causeway 1.8x fade-in check: all 6 Causeway icons already readable right at 1.8x!
      map->focus_pin("iron_conservatory", 1.8);
      map->finish_animations_now();
      map->set_hovered_building("", "");
      snap("292_01_causeway_1p8x_readable.png");

      // 2. Causeway & Annex 3.4x: all 6 distinct building icons (academy, courtyard, salon,
      //    gallery, compound, hall) unobstructed + selected state + hover card on Sparring Hall.
      map->focus_pin("iron_conservatory", 3.4);
      map->finish_animations_now();
      map->set_selected_building("iron_conservatory", "academy_courtyard");
      map->set_hovered_building("annex", "sparring");
      snap("292_02_causeway_annex_distinct_icons.png");
      map->set_selected_building("", "");

      // 3. Eastern Empire & Island 3.0x: all 5 eastern icons (ruins, spires, shrine_gate,
      //    harbour_town, temple) + hover card on weathered_torii.
      map->focus_pin("eastern_empire", 3.0);
      map->finish_animations_now();
      map->set_selected_building("eastern_island_offshoot", "hydrangea_temple");
      map->set_hovered_building("eastern_empire", "weathered_torii");
      snap("292_03_eastern_empire_and_island_icons.png");
      map->set_selected_building("", "");

      // 4. Sovereign Sanctum & Twins' Homeland 2.5x: inferred desaturated citadel & villa icons
      //    (dashed amber ring + hatch + '~' badge) + updated Legend & Layers popover.
      map->focus_pin("sovereign_sanctum", 2.5);
      map->finish_animations_now();
      map->set_hovered_building("sovereign_sanctum", "sanctum_citadel");
      map->set_layers_popover_visible(true);
      snap("292_04_sanctum_inferred_citadel_and_legend.png");
      map->set_layers_popover_visible(false);

      // 5. Twins' Homeland 3.2x: inferred alchemist_villa icon.
      map->focus_pin("twins_homeland", 3.2);
      map->finish_animations_now();
      map->set_hovered_building("twins_homeland", "alchemist_villa");
      snap("292_05_twins_homeland_inferred_villa.png");

      std::cout << "QPA platform: " << QApplication::platformName().toStdString()
                << " | SOURCE: " << source_tag
                << " | BUILDINGS: " << map->model().all_buildings().size()
                << " | SUMMARY 292: captured 5 views to " << capture_dir.toStdString() << "\n";
      return 0;
    }

    if (capture_mode == "292_sprites") {
      // Live $ROGUE_PLAY_DATA sprites + pending-sprite icons (academy_courtyard, gallery_hall,
      // island_harbour_town) proving real picked sprites replace icons when present!
      map->focus_pin("iron_conservatory", 3.4);
      map->finish_animations_now();
      map->set_hovered_building("annex", "sparring");
      snap("292_06_live_sprites_and_pending_icons_causeway.png");

      map->focus_pin("eastern_empire", 3.0);
      map->finish_animations_now();
      map->set_hovered_building("eastern_island_offshoot", "island_harbour_town");
      snap("292_07_live_sprites_and_pending_icons_east.png");

      std::cout << "QPA platform: " << QApplication::platformName().toStdString()
                << " | SOURCE: " << source_tag
                << " | SUMMARY 292_sprites: captured 2 views to " << capture_dir.toStdString()
                << "\n";
      return 0;
    }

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

    // Mode 284 (U8b): 1x / 2.5x / 4x verification.
    map->fit_to_window();
    map->set_hovered_pin("");
    map->set_hovered_building("", "");
    snap("284_01_1x_fit_no_buildings.png");

    map->focus_pin("iron_conservatory", 2.5);
    map->finish_animations_now();
    map->set_hovered_building("iron_conservatory", "academy_courtyard");
    snap("284_02_2p5x_causeway_buildings_hover.png");

    map->focus_pin("iron_conservatory", 4.0);
    map->finish_animations_now();
    map->set_selected_building("iron_conservatory", "velvet_salon");
    map->set_hovered_building("iron_conservatory", "velvet_salon");
    snap("284_03_4x_causeway_deep_zoom.png");
    map->set_selected_building("", "");

    map->focus_pin("sovereign_sanctum", 2.5);
    map->finish_animations_now();
    map->set_hovered_building("sovereign_sanctum", "sanctum_citadel");
    map->set_layers_popover_visible(true);
    snap("284_04_2p5x_sanctum_inferred_building.png");
    map->set_layers_popover_visible(false);

    map->set_building_sprite_image("eastern_empire", "dead_capital", make_demo_spire_sprite());
    map->focus_pin("eastern_empire", 4.0);
    map->finish_animations_now();
    map->set_hovered_building("eastern_empire", "dead_capital");
    snap("284_05_4x_eastern_empire_sprite_and_outlines.png");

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
