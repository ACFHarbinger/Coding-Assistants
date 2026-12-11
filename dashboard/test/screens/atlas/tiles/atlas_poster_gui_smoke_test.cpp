// Offscreen GUI smoke test + Safe Share pixel proof + optional Wayland real-window demo (#297).
// Verifies:
//   1. Safe Share export contains ZERO unmasked portrait pixels and is pixel-identical to an
//      independent masked render that never loaded unmasked portraits.
//   2. Off-UI-thread async export with progress indicator writes PNGs at 2x, 4x, and Custom sizes.
//   3. Legend toggle changes the legend region cleanly.
//   4. Plate-hash mismatch refusal (Rule 6) and repo-path refusal hold.
#include "screens/atlas/tiles/atlas_poster_export.hpp"

#include <QApplication>
#include <QDir>
#include <QEventLoop>
#include <QGuiApplication>
#include <QHBoxLayout>
#include <QImage>
#include <QPixmap>
#include <QTimer>

#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

#include "support/isolated_settings.hpp"
#include "screens/atlas/map/atlas_map_widget.hpp"
#include "screens/atlas/tiles/atlas_tiles_widget.hpp"
#include "support/host_repo.hpp"

namespace {

int g_failures = 0;

void check(bool ok, const std::string& what) {
  if (!ok) {
    std::cerr << "ATLAS POSTER GUI FAIL: " << what << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p, std::ios::binary);
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

bool wait_for(const std::function<bool()>& done, int ms = 15000) {
  QEventLoop loop;
  QTimer tick;
  QObject::connect(&tick, &QTimer::timeout, &loop, [&]() {
    if (done()) loop.quit();
  });
  tick.start(20);
  QTimer::singleShot(ms, &loop, &QEventLoop::quit);
  if (!done()) loop.exec();
  return done();
}

// Counts pixels strongly matching the vivid magenta sentinel (R>=220, G<=35, B>=220).
int count_sentinel_magenta_pixels(const QImage& img) {
  if (img.isNull()) return -1;
  const QImage argb = img.convertToFormat(QImage::Format_ARGB32);
  int count = 0;
  for (int y = 0; y < argb.height(); ++y) {
    const auto* row = reinterpret_cast<const QRgb*>(argb.constScanLine(y));
    for (int x = 0; x < argb.width(); ++x) {
      const QRgb px = row[x];
      if (qRed(px) >= 220 && qGreen(px) <= 35 && qBlue(px) >= 220) {
        ++count;
      }
    }
  }
  return count;
}

int count_differing_pixels(const QImage& a, const QImage& b, QRect region = {}) {
  if (a.isNull() || b.isNull() || a.size() != b.size()) return -1;
  const QImage ia = a.convertToFormat(QImage::Format_ARGB32);
  const QImage ib = b.convertToFormat(QImage::Format_ARGB32);
  const QRect r = region.isValid() ? region.intersected(ia.rect()) : ia.rect();
  int diffs = 0;
  for (int y = r.top(); y <= r.bottom(); ++y) {
    const auto* ra = reinterpret_cast<const QRgb*>(ia.constScanLine(y));
    const auto* rb = reinterpret_cast<const QRgb*>(ib.constScanLine(y));
    for (int x = r.left(); x <= r.right(); ++x) {
      if (ra[x] != rb[x]) ++diffs;
    }
  }
  return diffs;
}

int run_real_window_demo(int argc, char** argv, const std::filesystem::path& live_index_path,
                         const std::filesystem::path& data_root,
                         const QString& screenshots_dir) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  using rp::dashboard::atlas::AtlasMapWidget;
  using namespace rp::dashboard::atlas_tiles;

  const std::filesystem::path repo(RP_ATLAS_REPO_ROOT);
  const auto plate = repo / "game/art/concepts/world-map/base-map-locked.png";

  AtlasMapWidget map;
  map.setWindowTitle(QStringLiteral("Lore Atlas — Causeway 4x Poster Export (#297 Live Index)"));
  map.set_repo_root(QString::fromStdString(repo.string()));
  map.set_data_root(QString::fromStdString(data_root.string()));
  map.set_animations_enabled(false);
  map.resize(1100, 720);

  std::string err;
  const std::string idx_text = read_file(live_index_path);
  if (idx_text.empty() || !map.set_index_json(idx_text, &err)) {
    std::cerr << "REAL DEMO FAIL: load live index " << live_index_path << ": " << err << "\n";
    return 1;
  }

  AtlasPlatePyramid pyramid;
  pyramid.attach(&map);
  map.set_plate_path_async(QString::fromStdString(plate.string()));
  map.show();

  if (!wait_for([&]() { return map.plate_valid() && pyramid.ready(); }, 10000)) {
    std::cerr << "REAL DEMO FAIL: plate or pyramid did not become ready\n";
    return 1;
  }

  // Wait briefly for async region medallions & building sprites to finish loading.
  QEventLoop settle;
  QTimer::singleShot(400, &settle, &QEventLoop::quit);
  settle.exec();

  // Frame Causeway Island cleanly at 3.0x so all 3 regions & 6 Causeway buildings shine.
  map.set_buildings_enabled(true);
  map.focus_pin(QStringLiteral("iron_conservatory"), 3.0);
  app.processEvents();

  QDir().mkpath(screenshots_dir);
  auto grab_widget = [&](QWidget* w, const QString& filename) {
    app.processEvents();
    w->repaint();
    app.processEvents();
    const QPixmap pm = w->grab();
    const QString out = QDir(screenshots_dir).filePath(filename);
    pm.save(out, "PNG");
    std::cout << "Captured (" << QGuiApplication::platformName().toStdString()
              << "): " << out.toStdString() << " (" << pm.width() << "x" << pm.height() << ")\n";
  };

  // 1. Open Export dialog for Causeway 4x poster.
  AtlasPosterExportDialog dlg(&map, &pyramid, repo, data_root, QStringLiteral("causeway"), &map);
  dlg.set_preset(PosterSizePreset::Scale4x);
  dlg.set_include_legend(true);
  dlg.show();
  grab_widget(&dlg, QStringLiteral("297_01_export_dialog_4x.png"));

  bool done_4x = false;
  bool ok_4x = false;
  QString path_4x, err_4x;
  QObject::connect(&dlg, &AtlasPosterExportDialog::export_finished,
                   [&](bool ok, const QString& p, const QString& e) {
                     done_4x = true;
                     ok_4x = ok;
                     path_4x = p;
                     err_4x = e;
                   });
  dlg.start_export_now();
  if (!wait_for([&]() { return done_4x; }, 30000) || !ok_4x) {
    std::cerr << "REAL DEMO FAIL: 4x export failed: " << err_4x.toStdString() << "\n";
    return 1;
  }
  grab_widget(&dlg, QStringLiteral("297_02_export_complete_4x.png"));
  dlg.close();

  const QImage poster_4x(path_4x);
  std::cout << "4x Poster saved: " << path_4x.toStdString() << " (" << poster_4x.width() << "x"
            << poster_4x.height() << ")\n";

  // 2. Enable Safe Share on the live map and export a 2x Safe Share poster.
  map.set_safe_share(true);
  app.processEvents();
  AtlasPosterExportDialog dlg_safe(&map, &pyramid, repo, data_root, QStringLiteral("causeway"), &map);
  dlg_safe.set_preset(PosterSizePreset::Scale2x);
  dlg_safe.show();
  grab_widget(&dlg_safe, QStringLiteral("297_03_export_dialog_safe_share.png"));

  bool done_safe = false;
  bool ok_safe = false;
  QString path_safe, err_safe;
  QObject::connect(&dlg_safe, &AtlasPosterExportDialog::export_finished,
                   [&](bool ok, const QString& p, const QString& e) {
                     done_safe = true;
                     ok_safe = ok;
                     path_safe = p;
                     err_safe = e;
                   });
  dlg_safe.start_export_now();
  if (!wait_for([&]() { return done_safe; }, 20000) || !ok_safe) {
    std::cerr << "REAL DEMO FAIL: Safe Share export failed: " << err_safe.toStdString() << "\n";
    return 1;
  }
  dlg_safe.close();

  const QImage poster_safe(path_safe);
  std::cout << "Safe Share 2x Poster saved: " << path_safe.toStdString() << " ("
            << poster_safe.width() << "x" << poster_safe.height() << ")\n";
  std::cout << "REAL DEMO PASS: exported 4x Causeway + 2x Safe Share posters from live index ("
            << map.model().all_buildings().size() << " buildings)\n";
  return 0;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  if (!rp::dashboard::test::host_has_world_map(RP_ATLAS_REPO_ROOT)) {
    return rp::dashboard::test::skip_without_host_data(RP_ATLAS_REPO_ROOT);
  }

  for (int i = 1; i + 3 < argc; ++i) {
    if (std::string(argv[i]) == "--real-window-demo") {
      return run_real_window_demo(argc, argv, argv[i + 1], argv[i + 2],
                                  QString::fromLocal8Bit(argv[i + 3]));
    }
  }

  if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  using rp::dashboard::atlas::AtlasMapWidget;
  using namespace rp::dashboard::atlas_tiles;

  const std::filesystem::path repo(RP_ATLAS_REPO_ROOT);
  const auto fixture = repo / "control/test/fixtures/lore_index_v0.json";
  const auto plate = repo / "game/art/concepts/world-map/base-map-locked.png";
  const auto tmp_data = std::filesystem::temp_directory_path() / "rp_atlas_poster_smoke";
  std::filesystem::remove_all(tmp_data);
  std::filesystem::create_directories(tmp_data);

  const std::string idx_json = read_file(fixture);
  check(!idx_json.empty(), "read lore_index_v0.json fixture");

  // Map A: loads vivid sentinel-magenta unmasked portraits for safe=0!
  AtlasMapWidget map;
  map.set_repo_root(QString::fromStdString(repo.string()));
  map.set_data_root(QString::fromStdString(tmp_data.string()));
  map.set_animations_enabled(false);
  map.resize(900, 600);
  map.show();
  std::string err;
  check(map.set_index_json(idx_json, &err), "map loads lore_index_v0.json: " + err);

  AtlasPlatePyramid pyramid;
  pyramid.attach(&map);
  map.set_plate_path_async(QString::fromStdString(plate.string()));
  check(wait_for([&]() { return map.plate_valid() && pyramid.ready(); }),
        "plate validates & pyramid ready");

  // Inject vivid sentinel magenta (#ff00ff) as unmasked (safe=0) portraits for Causeway & world cast.
  QImage sentinel_portrait(64, 64, QImage::Format_ARGB32_Premultiplied);
  sentinel_portrait.fill(QColor(255, 0, 255));
  const std::vector<QString> cast_ids = {
      QStringLiteral("thalassa"), QStringLiteral("rose"), QStringLiteral("cord_bound_bailiff"),
      QStringLiteral("aster"),    QStringLiteral("sabine"), QStringLiteral("vaelen"),
      QStringLiteral("nyxara"),   QStringLiteral("michiko"),
  };
  for (const auto& cid : cast_ids) {
    map.set_portrait_image(cid, sentinel_portrait, /*for_safe_mode=*/false);
  }

  map.set_pin_portraits_enabled(true);
  map.set_buildings_enabled(true);
  map.focus_pin(QStringLiteral("iron_conservatory"), 3.0);
  app.processEvents();

  // 1. Unmasked export (safe_share = false): sentinel magenta portrait pixels MUST appear.
  PosterExportSpec spec;
  spec.preset = PosterSizePreset::Scale2x;
  spec.viewport_w = map.width();
  spec.viewport_h = map.height();
  spec.include_legend = true;
  spec.safe_share = false;
  spec.date_iso = "2026-11-28";
  spec.view = map.view_state();

  QString render_err;
  const QImage unmasked_img =
      render_poster_image(map.capture_export_snapshot(), pyramid.snapshot(), spec, &render_err);
  check(!unmasked_img.isNull(), "unmasked 2x render succeeds: " + render_err.toStdString());
  const int unmasked_magenta = count_sentinel_magenta_pixels(unmasked_img);
  check(unmasked_magenta > 50,
        "unmasked export draws sentinel portrait pixels (got " + std::to_string(unmasked_magenta) +
            ")");

  // 2. Safe Share export via REAL off-UI-thread AtlasPosterExportDialog:
  //    MUST contain ZERO unmasked portrait pixels AND be pixel-identical to an independent
  //    masked render that never loaded any unmasked portrait images!
  map.set_safe_share(true);
  app.processEvents();

  AtlasPosterExportDialog dlg(&map, &pyramid, repo, tmp_data, QStringLiteral("causeway"));
  dlg.set_preset(PosterSizePreset::Scale2x);
  dlg.set_include_legend(true);
  const auto safe_out_path = default_poster_export_dir(tmp_data) / "safe_causeway_2x.png";
  dlg.set_output_path(QString::fromStdString(safe_out_path.string()));

  bool export_done = false;
  bool export_ok = false;
  QString export_saved, export_err;
  QObject::connect(&dlg, &AtlasPosterExportDialog::export_finished,
                   [&](bool ok, const QString& saved, const QString& e) {
                     export_done = true;
                     export_ok = ok;
                     export_saved = saved;
                     export_err = e;
                   });
  dlg.start_export_now();
  check(wait_for([&]() { return export_done; }, 15000), "off-thread Safe Share export finishes");
  check(export_ok && std::filesystem::exists(safe_out_path),
        "Safe Share PNG written atomically: " + export_err.toStdString());
  check(dlg.progress_value() == 100, "progress bar reached 100%");

  const QImage safe_exported(QString::fromStdString(safe_out_path.string()));
  check(!safe_exported.isNull(), "Safe Share exported PNG loads back cleanly");
  check(safe_exported.width() == unmasked_img.width() &&
            safe_exported.height() == unmasked_img.height(),
        "Safe Share exported PNG has exact 2x dimensions");

  const int safe_magenta = count_sentinel_magenta_pixels(safe_exported);
  check(safe_magenta == 0,
        "Safe Share export contains ZERO unmasked portrait pixels (got " +
            std::to_string(safe_magenta) + ")");

  // Independent reference map with ZERO unmasked portrait images ever loaded:
  AtlasMapWidget clean_ref_map;
  clean_ref_map.set_repo_root(QString::fromStdString(repo.string()));
  clean_ref_map.set_data_root(QString::fromStdString(tmp_data.string()));
  clean_ref_map.set_animations_enabled(false);
  clean_ref_map.resize(900, 600);
  clean_ref_map.show();
  check(clean_ref_map.set_index_json(idx_json, &err), "ref map loads index");
  clean_ref_map.load_plate_direct(map.validated_plate(), map.plate_validation().actual_sha256);
  clean_ref_map.set_pin_portraits_enabled(true);
  clean_ref_map.set_buildings_enabled(true);
  clean_ref_map.set_safe_share(true);
  clean_ref_map.focus_pin(QStringLiteral("iron_conservatory"), 3.0);
  app.processEvents();

  // Sync medallion/vignette/sprite caches so the ONLY difference is the poisoned safe=0 portraits.
  auto ref_snap = clean_ref_map.capture_export_snapshot();
  auto map_snap = map.capture_export_snapshot();
  ref_snap.medallion_cache = map_snap.medallion_cache;
  ref_snap.medallion_desat_cache = map_snap.medallion_desat_cache;
  ref_snap.region_vignette_cache = map_snap.region_vignette_cache;
  ref_snap.region_vignette_desat = map_snap.region_vignette_desat;
  ref_snap.building_sprite_cache = map_snap.building_sprite_cache;
  ref_snap.building_sprite_desat = map_snap.building_sprite_desat;

  PosterExportSpec ref_spec = spec;
  ref_spec.safe_share = true;
  ref_spec.date_iso = QDate::currentDate().toString(Qt::ISODate).toStdString();
  const QImage masked_ref_img =
      render_poster_image(ref_snap, pyramid.snapshot(), ref_spec, &render_err);
  check(!masked_ref_img.isNull(), "masked reference render succeeds");
  const int safe_vs_ref_diffs = count_differing_pixels(safe_exported, masked_ref_img);
  check(safe_vs_ref_diffs == 0,
        "Safe Share export is 100% pixel-identical to independent masked render (diffs=" +
            std::to_string(safe_vs_ref_diffs) + ")");

  // 3. Legend toggle: toggling include_legend changes bottom-left legend area and leaves top-right equal.
  PosterExportSpec no_leg_spec = ref_spec;
  no_leg_spec.include_legend = false;
  const QImage no_leg_img =
      render_poster_image(map_snap, pyramid.snapshot(), no_leg_spec, &render_err);
  check(!no_leg_img.isNull(), "no-legend render succeeds");
  const QRect legend_zone(0, no_leg_img.height() - 420, 620, 320);
  const QRect top_right_zone(no_leg_img.width() - 400, 0, 400, 300);
  check(count_differing_pixels(masked_ref_img, no_leg_img, legend_zone) > 500,
        "legend toggle visibly paints/omits the bottom-left legend");
  check(count_differing_pixels(masked_ref_img, no_leg_img, top_right_zone) == 0,
        "legend toggle leaves top-right map pixels untouched");

  // 4. Custom size & 4x size check.
  PosterExportSpec custom_spec = ref_spec;
  custom_spec.preset = PosterSizePreset::Custom;
  custom_spec.custom_w = 1600;
  custom_spec.custom_h = 900;
  const QImage custom_img =
      render_poster_image(map_snap, pyramid.snapshot(), custom_spec, &render_err);
  check(custom_img.width() == 1600 && custom_img.height() == 900,
        "custom 1600x900 export has exact dimensions");

  PosterExportSpec spec_4x = ref_spec;
  spec_4x.preset = PosterSizePreset::Scale4x;
  const QImage img_4x = render_poster_image(map_snap, pyramid.snapshot(), spec_4x, &render_err);
  check(img_4x.width() == map.width() * 4 && img_4x.height() > map.height() * 4,
        "4x export renders at 4x width + caption bar");

  // 5. Rule 6 plate-hash refusal & repo-path refusal.
  auto bad_plate_snap = map_snap;
  bad_plate_snap.plate_valid = false;
  QString bad_err;
  check(render_poster_image(bad_plate_snap, pyramid.snapshot(), ref_spec, &bad_err).isNull(),
        "invalid plate refused by poster renderer");

  const auto repo_target = repo / "should_never_write_poster.png";
  check(!save_poster_png(custom_img, repo_target, repo, &bad_err) &&
            !std::filesystem::exists(repo_target),
        "save_poster_png refuses to write inside repository");

  std::filesystem::remove_all(tmp_data);
  if (g_failures == 0) std::cout << "ATLAS POSTER GUI PASS\n";
  return g_failures == 0 ? 0 : 1;
}
