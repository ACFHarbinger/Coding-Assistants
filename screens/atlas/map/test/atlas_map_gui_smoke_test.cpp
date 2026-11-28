#include "atlas_map_widget.hpp"

#include <QApplication>
#include <QBuffer>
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

QByteArray make_png_bytes(const QColor& col) {
  QImage img(48, 48, QImage::Format_ARGB32);
  img.fill(col);
  QByteArray out;
  QBuffer buf(&out);
  buf.open(QIODevice::WriteOnly);
  img.save(&buf, "PNG");
  return out;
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

  // Inject U1-shaped character portrait metadata alongside the 10 real world pins.
  AtlasMapModel enriched = map.model();
  {
    MapCharacterInfo sab;
    sab.id = "sabine";
    sab.name = "Sabine";
    sab.kind = "playable";
    sab.confidence = "doc";
    sab.portrait.available = true;
    sab.portrait.tier = "T0";
    sab.portrait.path = "game/art/concepts/character-3/character_3-concept.jpg";
    enriched.characters["sabine"] = sab;

    MapCharacterInfo vae;
    vae.id = "vaelen";
    vae.name = "Vaelen";
    vae.kind = "boss";
    vae.confidence = "doc";
    vae.portrait.available = true;
    vae.portrait.tier = "";  // null/unknown tier -> masks under safe=1!
    vae.portrait.path = "game/art/concepts/boss-3/vaelen-combat.jpg";
    enriched.characters["vaelen"] = vae;

    MapCharacterInfo tha;
    tha.id = "thalassa";
    tha.name = "Thalassa";
    tha.kind = "boss";
    tha.confidence = "doc";
    tha.portrait.available = false;
    enriched.characters["thalassa"] = tha;
  }
  map.set_model(std::move(enriched));

  // Attach mock U1 portrait fetcher to verify exact URL contract (?size=thumb&safe=0|1).
  QStringList fetched_urls;
  map.set_portrait_fetcher([&](const QString& url, auto done) {
    fetched_urls << url;
    done(true, make_png_bytes(url.contains("safe=1") ? QColor(120, 80, 40) : QColor(80, 140, 210)));
  });

  // Inject synthetic region art vignette to verify L2 region art layer draws & respects hash guard.
  QImage synth_region(64, 64, QImage::Format_ARGB32);
  synth_region.fill(QColor(180, 140, 90, 220));
  map.set_region_art_image("feline_homeland", synth_region);
  map.set_region_art_image("sovereign_sanctum", synth_region);

  // 1. Async plate load & SHA-256 verification completes off-thread.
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

  // Trigger paint: 8 items at fit zoom (Causeway clustered), region art + portrait pips drawn!
  map.grab();
  QApplication::processEvents();
  assert(map.drawn_pin_count() == 8);
  assert(map.drawn_region_art_count() >= 2);
  assert(map.drawn_portrait_pip_count() >= 1);
  assert(fetched_urls.contains("/lore/portrait/sabine?size=thumb&safe=0"));
  assert(fetched_urls.contains("/lore/portrait/vaelen?size=thumb&safe=0"));

  // Safe Share toggle re-requests portraits with safe=1 (Rule 7).
  map.set_safe_share(true);
  map.grab();
  assert(fetched_urls.contains("/lore/portrait/vaelen?size=thumb&safe=1"));
  map.set_safe_share(false);

  // Region art layer toggle & Layers popover.
  map.set_layers_popover_visible(true);
  assert(map.layers_popover_visible());
  map.set_region_art_enabled(false);
  map.grab();
  assert(map.drawn_region_art_count() == 0);
  map.set_region_art_enabled(true);
  map.set_layers_popover_visible(false);

  // 2. Click Causeway Island cluster -> emits cluster_clicked with all 3 pins.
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
    assert(cluster_emitted && received_members.size() == 3);
  }

  // 3. Hover Sovereign Sanctum -> animated hover card becomes visible & pin_hovered fires.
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
    map.finish_animations_now();
    map.grab();
    assert(hovered == "sovereign_sanctum");
    assert(map.hover_card_visible());
    assert(!map.hover_card_rect().isEmpty());
  }

  // 4. U4 Map Animations: fly-to starts when animations_enabled == true, cancels on user drag,
  //    and snaps in 0 ms when animations_enabled == false!
  {
    assert(map.animations_enabled());
    assert(map.focus_pin("iron_conservatory", 4.0));
    assert(map.is_animating());

    // User press immediately cancels fly-to animation (U0 §2 interruptibility rule).
    QMouseEvent press(QEvent::MouseButtonPress, QPointF(200, 200), QPointF(200, 200),
                      Qt::LeftButton, Qt::LeftButton, Qt::NoModifier);
    QMouseEvent release(QEvent::MouseButtonRelease, QPointF(200, 200), QPointF(200, 200),
                        Qt::LeftButton, Qt::NoButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &press);
    assert(!map.is_animating());
    QApplication::sendEvent(&map, &release);

    // Motion OFF snaps in 0 ms directly to 4x with all 3 Causeway pins expanded!
    map.set_animations_enabled(false);
    assert(map.focus_pin("iron_conservatory", 4.0));
    assert(!map.is_animating());
    assert(std::fabs(map.view_state().zoom - 4.0) < 1e-4);
    map.grab();

    int causeway_visible = 0;
    for (const auto& item : map.laid_out_items()) {
      assert(!item.is_cluster);
      if (item.id == "iron_conservatory" || item.id == "quicksilver_gallery" || item.id == "annex") {
        ++causeway_visible;
      }
    }
    assert(causeway_visible == 3);
    map.set_animations_enabled(true);
  }

  // 5. Pin-nudge workbench hook + tile overlay hook preserved intact.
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
    QObject::connect(&map, &AtlasMapWidget::pin_nudged,
                     [&](const QString& id, double, double) { nudged_id = id; });
    map.set_nudge_mode(true);
    assert(map.focus_pin("annex", 3.0));  // nudge mode snaps immediately
    assert(!map.is_animating());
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
    map.set_nudge_mode(false);
    map.clear_pin_uv_overrides();
  }

  // 6. Tampered plate SHA-256 MUST refuse BOTH region art AND pins (Roadmap Rule 6).
  {
    QImage fake(1672, 941, QImage::Format_RGB32);
    fake.fill(QColor(80, 70, 60));
    map.load_plate_direct(fake, "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff");
    map.grab();
    assert(!map.plate_valid());
    assert(map.drawn_pin_count() == 0);
    assert(map.drawn_region_art_count() == 0);
    assert(!map.hover_card_visible());
  }

  std::cout << "atlas_map_gui_smoke: ALL PASSED\n";
  return 0;
}
