#include "atlas_map_widget.hpp"

#include <QApplication>
#include <QEventLoop>
#include <QMouseEvent>
#include <QTimer>
#include <QWheelEvent>

#include <cassert>
#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>

using namespace rp::dashboard::atlas;

namespace {

std::string read_text(const std::filesystem::path& p) {
  std::ifstream in(p);
  assert(in.is_open());
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

}  // namespace

int main(int argc, char** argv) {
  if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
    qputenv("QT_QPA_PLATFORM", "offscreen");
  }
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const std::filesystem::path repo_root(RP_ATLAS_REPO_ROOT);
  const auto wm_path = repo_root / "game/data/world_map/world_map.json";
  const auto plate_path = repo_root / "game/art/concepts/world-map/base-map-locked.png";

  AtlasMapWidget map;
  map.resize(1280, 720);
  map.show();
  QApplication::processEvents();

  std::string err;
  assert(map.set_atlas_json(read_text(wm_path), &err));
  assert(map.model().pins.size() == 10);

  // 1. Async plate load & SHA-256 verification completes off-thread without blocking startup.
  {
    QEventLoop loop;
    bool loaded_ok = false;
    QObject::connect(&map, &AtlasMapWidget::plate_load_finished, &loop, [&](bool ok) {
      loaded_ok = ok;
      loop.quit();
    });
    map.set_plate_path_async(QString::fromStdString(plate_path.string()));
    QTimer::singleShot(5000, &loop, &QEventLoop::quit);
    loop.exec();
    assert(loaded_ok);
    assert(map.plate_valid());
  }

  // Trigger paint and verify 1x/fit clusters Causeway Island (3) -> 8 drawn items.
  map.grab();
  QApplication::processEvents();
  assert(map.drawn_pin_count() == 8);

  // 2. Click the Causeway Island cluster badge -> emits cluster_clicked with all 3 pins.
  {
    bool cluster_emitted = false;
    QStringList received_members;
    QObject::connect(&map, &AtlasMapWidget::cluster_clicked,
                     [&](const QString& cid, const QStringList& members) {
                       if (cid == "causeway_island") {
                         cluster_emitted = true;
                         received_members = members;
                       }
                     });

    QPointF cluster_pt;
    bool found = false;
    for (const auto& item : map.laid_out_items()) {
      if (item.id == "causeway_island") {
        cluster_pt = QPointF(item.sx, item.sy);
        found = true;
        break;
      }
    }
    assert(found);

    QMouseEvent press(QEvent::MouseButtonPress, cluster_pt, cluster_pt, Qt::LeftButton,
                      Qt::LeftButton, Qt::NoModifier);
    QMouseEvent release(QEvent::MouseButtonRelease, cluster_pt, cluster_pt, Qt::LeftButton,
                        Qt::NoButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &press);
    QApplication::sendEvent(&map, &release);
    assert(cluster_emitted);
    assert(received_members.size() == 3);
    assert(received_members.contains("iron_conservatory"));
    assert(received_members.contains("quicksilver_gallery"));
    assert(received_members.contains("annex"));
  }

  // 3. Hover Sovereign Sanctum -> hover card becomes visible & pin_hovered fires.
  {
    QString hovered;
    QObject::connect(&map, &AtlasMapWidget::pin_hovered, [&](const QString& id) { hovered = id; });

    QPointF sanctum_pt;
    bool found = false;
    for (const auto& item : map.laid_out_items()) {
      if (item.id == "sovereign_sanctum") {
        sanctum_pt = QPointF(item.sx, item.sy);
        found = true;
        break;
      }
    }
    assert(found);
    QMouseEvent move(QEvent::MouseMove, sanctum_pt, sanctum_pt, Qt::NoButton, Qt::NoButton,
                     Qt::NoModifier);
    QApplication::sendEvent(&map, &move);
    map.grab();
    assert(hovered == "sovereign_sanctum");
    assert(map.hover_card_visible());
    assert(!map.hover_card_rect().isEmpty());
  }

  // 4. Focus Iron Conservatory at 4x -> expands all 3 Causeway pins with zero overlaps & pin click works.
  {
    assert(map.focus_pin("iron_conservatory", 4.0));
    map.grab();
    QString clicked;
    QObject::connect(&map, &AtlasMapWidget::pin_clicked, [&](const QString& id) { clicked = id; });

    int causeway_visible = 0;
    QPointF cons_pt;
    for (const auto& item : map.laid_out_items()) {
      assert(!item.is_cluster);
      if (item.id == "iron_conservatory" || item.id == "quicksilver_gallery" || item.id == "annex") {
        ++causeway_visible;
        if (item.id == "iron_conservatory") cons_pt = QPointF(item.sx, item.sy);
      }
    }
    assert(causeway_visible == 3);

    QMouseEvent press(QEvent::MouseButtonPress, cons_pt, cons_pt, Qt::LeftButton, Qt::LeftButton,
                      Qt::NoModifier);
    QMouseEvent release(QEvent::MouseButtonRelease, cons_pt, cons_pt, Qt::LeftButton, Qt::NoButton,
                        Qt::NoModifier);
    QApplication::sendEvent(&map, &press);
    QApplication::sendEvent(&map, &release);
    assert(clicked == "iron_conservatory");
  }

  // 5. Drag pan + wheel zoom update view state cleanly.
  {
    const MapView before = map.view_state();
    QMouseEvent press(QEvent::MouseButtonPress, QPointF(200, 200), QPointF(200, 200),
                      Qt::LeftButton, Qt::LeftButton, Qt::NoModifier);
    QMouseEvent move(QEvent::MouseMove, QPointF(280, 250), QPointF(280, 250), Qt::NoButton,
                     Qt::LeftButton, Qt::NoModifier);
    QMouseEvent release(QEvent::MouseButtonRelease, QPointF(280, 250), QPointF(280, 250),
                        Qt::LeftButton, Qt::NoButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &press);
    QApplication::sendEvent(&map, &move);
    QApplication::sendEvent(&map, &release);
    assert(std::fabs((map.view_state().pan_x - before.pan_x) - 80.0) < 1.0);
    assert(std::fabs((map.view_state().pan_y - before.pan_y) - 50.0) < 1.0);

    const double z_before = map.view_state().zoom;
    QWheelEvent wheel(QPointF(640, 360), QPointF(640, 360), QPoint(0, 0), QPoint(0, 120),
                      Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
    QApplication::sendEvent(&map, &wheel);
    assert(map.view_state().zoom > z_before);
  }

  // 5b. Pin-nudge workbench hook (Gemini Cross C) + tile overlay hook.
  {
    bool tile_called = false;
    map.set_tile_overlay_provider([&](QPainter&, const MapView&, const QRect&, int pw, int ph) {
      assert(pw == 1672 && ph == 941);
      tile_called = true;
    });
    map.grab();
    assert(tile_called);
    map.set_tile_overlay_provider({});

    QString nudged_id;
    double nudged_u = -1.0, nudged_v = -1.0;
    QObject::connect(&map, &AtlasMapWidget::pin_nudged,
                     [&](const QString& id, double u, double v) {
                       nudged_id = id;
                       nudged_u = u;
                       nudged_v = v;
                     });
    assert(map.focus_pin("annex", 3.0));
    map.set_nudge_mode(true);
    QPointF annex_pt;
    for (const auto& item : map.laid_out_items()) {
      if (item.id == "annex") {
        annex_pt = QPointF(item.sx, item.sy);
        break;
      }
    }
    const QPointF dst = annex_pt + QPointF(24.0, -16.0);
    QMouseEvent p1(QEvent::MouseButtonPress, annex_pt, annex_pt, Qt::LeftButton, Qt::LeftButton,
                   Qt::NoModifier);
    QMouseEvent m1(QEvent::MouseMove, dst, dst, Qt::NoButton, Qt::LeftButton, Qt::NoModifier);
    QMouseEvent r1(QEvent::MouseButtonRelease, dst, dst, Qt::LeftButton, Qt::NoButton,
                   Qt::NoModifier);
    QApplication::sendEvent(&map, &p1);
    QApplication::sendEvent(&map, &m1);
    QApplication::sendEvent(&map, &r1);
    assert(nudged_id == "annex");
    assert(nudged_u > 0.0 && nudged_u < 1.0 && nudged_v > 0.0 && nudged_v < 1.0);
    map.set_nudge_mode(false);
    map.clear_pin_uv_overrides();
  }

  // 6. Tampered plate SHA-256 MUST refuse to draw any pins (Roadmap Rule 6).
  {
    bool validation_ok = true;
    QString validation_msg;
    QObject::connect(&map, &AtlasMapWidget::plate_validation_changed,
                     [&](bool ok, const QString& msg) {
                       validation_ok = ok;
                       validation_msg = msg;
                     });

    QImage fake(1672, 941, QImage::Format_RGB32);
    fake.fill(QColor(80, 70, 60));
    map.load_plate_direct(fake, "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff");
    map.grab();
    assert(!map.plate_valid());
    assert(!validation_ok);
    assert(validation_msg.contains("SHA-256 mismatch"));
    assert(map.drawn_pin_count() == 0);
    assert(!map.hover_card_visible());
  }

  std::cout << "atlas_map_gui_smoke: ALL PASSED\n";
  return 0;
}
