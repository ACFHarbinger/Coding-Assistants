#include "screens/atlas/map/atlas_map_widget.hpp"
#include "world_map_test_support.hpp"

#include <QApplication>
#include <QBuffer>
#include <QEventLoop>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QTimer>
#include <QToolButton>
#include <QWheelEvent>

#include <cassert>
#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include "support/isolated_settings.hpp"
#include "support/host_repo.hpp"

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
  rp::dashboard::test::IsolatedSettings isolated_settings;
  if (!rp::dashboard::test::host_has_world_map(RP_ATLAS_REPO_ROOT)) {
    return rp::dashboard::test::skip_without_host_data(RP_ATLAS_REPO_ROOT);
  }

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
  const auto source = read_text(wm_path);
  assert(map.set_atlas_json(source, &err));
  test::assert_world_map_pins(source, map.model());

  // Inject U1-shaped character portrait metadata alongside the world map pins.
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

    // U8a (#283) + U8e (#291) building sites with closed-vocabulary kinds for U8f (#292) checks.
    for (auto& p : enriched.pins) {
      if (p.id == "iron_conservatory") {
        if (p.buildings.empty()) {
          p.buildings.push_back(MapBuilding{"academy_courtyard", p.id, "Academy Courtyard",
                                            "lore_bible.md §5.3-5.4", BuildingKind::Courtyard,
                                            0.581, 0.254, PlacementConfidence::Overseer,
                                            CoordConfidence::Drafted});
          p.buildings.push_back(MapBuilding{"velvet_salon", p.id, "Velvet Salon",
                                            "lore_bible.md §3.1", BuildingKind::Salon, 0.606,
                                            0.268, PlacementConfidence::Overseer,
                                            CoordConfidence::Drafted});
        } else {
          for (auto& b : p.buildings) {
            if (b.id == "academy_courtyard" && b.kind == BuildingKind::Unknown)
              b.kind = BuildingKind::Courtyard;
            if (b.id == "academy_halls" && b.kind == BuildingKind::Unknown)
              b.kind = BuildingKind::Academy;
            if (b.id == "velvet_salon" && b.kind == BuildingKind::Unknown)
              b.kind = BuildingKind::Salon;
          }
        }
      } else if (p.id == "sovereign_sanctum") {
        if (p.buildings.empty()) {
          p.buildings.push_back(MapBuilding{"sanctum_citadel", p.id, "Sanctum Citadel",
                                            "Inferred pin architecture per U5 t659u",
                                            BuildingKind::Citadel, 0.678, 0.354,
                                            PlacementConfidence::Inferred,
                                            CoordConfidence::Drafted});
        } else {
          for (auto& b : p.buildings) {
            if (b.id == "sanctum_citadel" && b.kind == BuildingKind::Unknown)
              b.kind = BuildingKind::Citadel;
          }
        }
      }
    }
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

  // Trigger paint: world pins at fit zoom (Causeway clustered), 0 buildings at 1x, region art + pips!
  map.grab();
  QApplication::processEvents();
  test::assert_fit_zoom_members(map.model().pins, map.laid_out_items());
  assert(map.drawn_pin_count() == static_cast<int>(map.laid_out_items().size()));
  assert(map.drawn_building_count() == 0);
  assert(map.laid_out_buildings().empty());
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
    const auto conn = QObject::connect(
        &map, &AtlasMapWidget::cluster_clicked,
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
    QObject::disconnect(conn);
  }

  // 3. Hover Sovereign Sanctum -> animated hover card becomes visible & pin_hovered fires.
  {
    QString hovered;
    const auto conn = QObject::connect(
        &map, &AtlasMapWidget::pin_hovered, [&](const QString& id) { hovered = id; });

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
    QObject::disconnect(conn);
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
    assert(map.drawn_building_count() >= 2);
    map.set_animations_enabled(true);
  }

  // 4b. U8b (#284) + U8f (#292): Deep-zoom building layer readable at 1.8x, distinct kind icons,
  //     sprite-overrides-icon hook, hover card, click signal (region_id, building_id), toggle.
  {
    map.set_animations_enabled(false);
    // Readable right at 1.8x (U8f #292)!
    assert(map.focus_pin("iron_conservatory", 1.8));
    map.grab();
    assert(map.drawn_building_count() >= 2);
    for (const auto& b : map.laid_out_buildings()) {
      assert(b.opacity >= 0.42);
    }

    assert(map.focus_pin("iron_conservatory", 2.5));
    map.grab();
    assert(map.drawn_building_count() >= 2);

    // Inject synthetic sprite for Academy Courtyard while Velvet Salon stays outline marker.
    QImage synth_sprite(48, 48, QImage::Format_ARGB32);
    synth_sprite.fill(Qt::transparent);
    synth_sprite.fill(QColor(210, 175, 110, 235));
    map.set_building_sprite_image("iron_conservatory", "academy_courtyard", synth_sprite);
    map.grab();

    QPointF bldg_pt;
    double size_25 = 0.0;
    bool found_bldg = false;
    for (const auto& b : map.laid_out_buildings()) {
      if (b.region_id == "iron_conservatory" && b.building_id == "academy_courtyard") {
        bldg_pt = QPointF(b.sx, b.sy);
        size_25 = b.rect.w;
        found_bldg = true;
        break;
      }
    }
    assert(found_bldg && size_25 > 0.0);

    QString hovered_r, hovered_b;
    QString clicked_r, clicked_b;
    const auto hover_conn = QObject::connect(&map, &AtlasMapWidget::building_hovered,
                                             [&](const QString& r, const QString& b) {
                                               hovered_r = r;
                                               hovered_b = b;
                                             });
    const auto click_conn = QObject::connect(&map, &AtlasMapWidget::building_clicked,
                                             [&](const QString& r, const QString& b) {
                                               clicked_r = r;
                                               clicked_b = b;
                                             });

    // Hover Academy Courtyard -> building_hovered signal + building hover card visible.
    QMouseEvent bmove(QEvent::MouseMove, bldg_pt, bldg_pt, Qt::NoButton, Qt::NoButton,
                      Qt::NoModifier);
    QApplication::sendEvent(&map, &bmove);
    map.grab();
    assert(hovered_r == "iron_conservatory" && hovered_b == "academy_courtyard");
    assert(map.hover_card_visible());

    // Click Academy Courtyard -> building_clicked(region_id, building_id) fires!
    QMouseEvent bpress(QEvent::MouseButtonPress, bldg_pt, bldg_pt, Qt::LeftButton, Qt::LeftButton,
                       Qt::NoModifier);
    QMouseEvent brelease(QEvent::MouseButtonRelease, bldg_pt, bldg_pt, Qt::LeftButton, Qt::NoButton,
                         Qt::NoModifier);
    QApplication::sendEvent(&map, &bpress);
    QApplication::sendEvent(&map, &brelease);
    assert(clicked_r == "iron_conservatory" && clicked_b == "academy_courtyard");
    assert(map.selected_building_id() == "academy_courtyard");

    // Zoom to 4x -> buildings scale smoothly larger.
    assert(map.focus_pin("iron_conservatory", 4.0));
    map.grab();
    double size_40 = 0.0;
    for (const auto& b : map.laid_out_buildings()) {
      if (b.building_id == "academy_courtyard") size_40 = b.rect.w;
    }
    assert(size_40 > size_25);

    // Layer toggle off -> 0 buildings drawn; back on -> buildings restored.
    map.set_buildings_enabled(false);
    map.grab();
    assert(map.drawn_building_count() == 0);
    map.set_buildings_enabled(true);
    map.grab();
    assert(map.drawn_building_count() >= 2);
    map.set_animations_enabled(true);
    QObject::disconnect(hover_conn);
    QObject::disconnect(click_conn);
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
    const auto nudge_conn = QObject::connect(
        &map, &AtlasMapWidget::pin_nudged,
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
    QObject::disconnect(nudge_conn);
  }

  // 5b. "Changed since…" highlight layer (#303): ring/glow on changed pins & buildings,
  //     hover commit subject + date, Motion OFF (no pulse), Safe Share + poster export snapshot.
  {
    const char* kChangesJson = R"json({
      "since": "HEAD~20",
      "head": "fc45aa1200000000000000000000000000000000",
      "changes": [
        {
          "commit": "717cd3c8aaaa1111bbbb2222cccc3333dddd4444",
          "date": "2026-11-28T16:43:37+00:00",
          "author": "Afonso",
          "subject": "feat(data,atlas): add closed building kind vocabulary",
          "files": ["game/data/world_map/world_map.json"],
          "entities": [
            {"id": "iron_conservatory", "kind": "region"},
            {"id": "academy_courtyard", "kind": "building"}
          ]
        }
      ]
    })json";

    MapChangeHighlights hl;
    assert(parse_and_map_changes_json(kChangesJson, map.model(), hl));
    assert(hl.find_pin("iron_conservatory") != nullptr);
    assert(hl.find_building("iron_conservatory", "academy_courtyard") != nullptr);

    map.set_animations_enabled(false);
    map.set_selected_pin("");
    map.set_selected_building("", "");
    assert(map.focus_pin("iron_conservatory", 2.6));
    map.set_selected_pin("");  // ensure pulse timer is only tested against change highlights
    map.set_change_highlights(hl);
    map.set_changed_since_enabled(true);
    map.grab();

    assert(map.changed_since_enabled());
    assert(map.changed_since_layers_label() == "Changed since HEAD~20");
    assert(map.drawn_changed_pin_count() >= 1);
    assert(map.drawn_changed_building_count() >= 1);
    // Motion OFF MUST keep pulse timer stopped (no animation).
    assert(!map.pulse_timer_active());

    // Hover changed pin -> hover card renders commit subject + date.
    QPointF ic_pt;
    bool found_ic = false;
    for (const auto& item : map.laid_out_items()) {
      if (item.id == "iron_conservatory") {
        ic_pt = QPointF(item.sx, item.sy);
        found_ic = true;
        break;
      }
    }
    assert(found_ic);
    QMouseEvent hpin(QEvent::MouseMove, ic_pt, ic_pt, Qt::NoButton, Qt::NoButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &hpin);
    map.grab();
    assert(map.hover_card_visible());
    assert(map.last_hover_change_text().contains("2026-11-28"));
    assert(map.last_hover_change_text().contains("closed building kind vocabulary"));

    // Hover changed building -> building hover card also renders commit subject + date.
    QPointF ac_pt;
    bool found_ac = false;
    for (const auto& b : map.laid_out_buildings()) {
      if (b.building_id == "academy_courtyard") {
        ac_pt = QPointF(b.sx, b.sy);
        found_ac = true;
        break;
      }
    }
    assert(found_ac);
    QMouseEvent hbldg(QEvent::MouseMove, ac_pt, ac_pt, Qt::NoButton, Qt::NoButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &hbldg);
    map.grab();
    assert(map.hover_card_visible());
    assert(map.last_hover_change_text().contains("2026-11-28"));
    assert(map.last_hover_change_text().contains("717cd3c8"));

    // Poster export snapshot (#297) carries changed highlights AND respects Safe Share (Rule 7).
    map.set_safe_share(true);
    const auto snap_on = map.capture_export_snapshot();
    assert(snap_on.changed_since_enabled);
    assert(snap_on.safe_share);
    assert(snap_on.change_highlights.find_pin("iron_conservatory") != nullptr);
    assert(snap_on.change_highlights.find_building("iron_conservatory", "academy_courtyard") !=
           nullptr);

    auto snap_off = snap_on;
    snap_off.changed_since_enabled = false;

    auto render_snap = [&](const AtlasMapWidget::ExportSnapshot& s) {
      QImage img(640, 420, QImage::Format_ARGB32_Premultiplied);
      img.fill(QColor(20, 17, 25));
      QPainter p(&img);
      AtlasMapWidget::render_export_snapshot(p, s, map.view_state(), QRectF(0, 0, 640, 420), 1.0,
                                             {}, true);
      p.end();
      return img;
    };
    const QImage poster_on = render_snap(snap_on);
    const QImage poster_off = render_snap(snap_off);
    assert(poster_on != poster_off);  // emerald changed rings + legend row rendered in poster!

    // Clean up state for section 5c.
    map.set_safe_share(false);
    map.set_changed_since_enabled(false);
    map.set_animations_enabled(true);
  }

  // 5c. Zoom tier HUD readout formatting, keyboard navigation (+/-/0/Home/Arrows/Esc),
  //     and subtle Street View HUD button affordance.
  {
    assert(AtlasMapWidget::format_zoom_hud_text(1.0, rp::dashboard::atlas_scene::AtlasZoomLevel::World) ==
           QStringLiteral("World · 1.0x"));
    assert(AtlasMapWidget::format_zoom_hud_text(2.2, rp::dashboard::atlas_scene::AtlasZoomLevel::Region) ==
           QStringLiteral("Region · 2.2x"));
    assert(AtlasMapWidget::format_zoom_hud_text(4.0, rp::dashboard::atlas_scene::AtlasZoomLevel::District) ==
           QStringLiteral("District · 4.0x"));
    assert(AtlasMapWidget::format_zoom_hud_text(6.5, rp::dashboard::atlas_scene::AtlasZoomLevel::Street) ==
           QStringLiteral("Street · 6.5x"));

    map.set_animations_enabled(false);
    map.set_zoom(1.0);
    assert(map.zoom_hud_text() == QStringLiteral("World · 1.0x"));
    map.set_zoom(2.2);
    assert(map.zoom_hud_text() == QStringLiteral("Region · 2.2x"));
    map.set_zoom(4.0);
    assert(map.zoom_hud_text() == QStringLiteral("District · 4.0x"));
    map.set_zoom(6.5);
    assert(map.zoom_hud_text() == QStringLiteral("Street · 6.5x"));

    // Keyboard navigation on focused map canvas: +, -, Arrow pan, Home fit.
    map.setFocus();
    map.set_zoom(2.0);
    const double z_before_plus = map.view_state().zoom;
    QKeyEvent plus_ev(QEvent::KeyPress, Qt::Key_Plus, Qt::NoModifier);
    QApplication::sendEvent(&map, &plus_ev);
    assert(map.view_state().zoom > z_before_plus);

    const double z_before_minus = map.view_state().zoom;
    QKeyEvent minus_ev(QEvent::KeyPress, Qt::Key_Minus, Qt::NoModifier);
    QApplication::sendEvent(&map, &minus_ev);
    assert(map.view_state().zoom < z_before_minus);

    const double pan_x_before = map.view_state().pan_x;
    QKeyEvent right_ev(QEvent::KeyPress, Qt::Key_Right, Qt::NoModifier);
    QApplication::sendEvent(&map, &right_ev);
    assert(map.view_state().pan_x < pan_x_before);

    QKeyEvent home_ev(QEvent::KeyPress, Qt::Key_Home, Qt::NoModifier);
    QApplication::sendEvent(&map, &home_ev);
    assert(map.view_state().zoom < 1.35);

    // Escape closes Layers popover first (keeping selection), then clears pin selection.
    map.set_selected_pin(QStringLiteral("iron_conservatory"));
    map.set_layers_popover_visible(true);
    assert(map.layers_popover_visible());
    assert(map.selected_pin() == QStringLiteral("iron_conservatory"));

    QKeyEvent esc1(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
    QApplication::sendEvent(&map, &esc1);
    assert(!map.layers_popover_visible());
    assert(map.selected_pin() == QStringLiteral("iron_conservatory"));

    QKeyEvent esc2(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
    QApplication::sendEvent(&map, &esc2);
    assert(map.selected_pin().isEmpty());

    // Subtle HUD Street button emits enter_scene_requested for selected pin.
    assert(map.street_view_hud_button() != nullptr);
    map.set_selected_pin(QStringLiteral("iron_conservatory"));
    QString emitted_rid;
    double emitted_zoom = 0.0;
    const auto sc_conn = QObject::connect(
        &map, &AtlasMapWidget::enter_scene_requested,
        [&](const QString& rid, double, double, double zoom) {
          emitted_rid = rid;
          emitted_zoom = zoom;
        });
    map.street_view_hud_button()->click();
    assert(emitted_rid == QStringLiteral("iron_conservatory"));
    assert(emitted_zoom >= 7.2);
    QObject::disconnect(sc_conn);

    map.set_selected_pin(QString());
    map.set_animations_enabled(true);
  }

  // 6. Tampered plate SHA-256 MUST refuse region art, buildings, AND pins (Roadmap Rule 6).
  {
    QImage fake(1672, 941, QImage::Format_RGB32);
    fake.fill(QColor(80, 70, 60));
    map.load_plate_direct(fake, "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff");
    map.grab();
    assert(!map.plate_valid());
    assert(map.drawn_pin_count() == 0);
    assert(map.drawn_building_count() == 0);
    assert(map.drawn_region_art_count() == 0);
    assert(!map.hover_card_visible());
  }

  std::cout << "atlas_map_gui_smoke: ALL PASSED\n";
  return 0;
}
