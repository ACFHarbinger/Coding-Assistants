// Offscreen smoke test: the plate pyramid takes over plate painting after the hash guard,
// and the pin-nudge workbench previews and saves a world_map.json diff (on a temp copy).
#include "screens/atlas/tiles/atlas_tiles_widget.hpp"

#include <QApplication>
#include <QDir>
#include <QEventLoop>
#include <QGuiApplication>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QPixmap>
#include <QShortcut>
#include <QSplitter>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <iterator>
#include <string>
#include <utility>

#include "support/isolated_settings.hpp"
#include "screens/atlas/map/atlas_map_widget.hpp"
#include "support/host_repo.hpp"

namespace {

int g_failures = 0;

void check(bool ok, const std::string& what) {
  if (!ok) {
    std::cerr << "ATLAS TILES GUI FAIL: " << what << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p, std::ios::binary);
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

bool wait_for(const std::function<bool()>& done, int ms = 8000) {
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

}  // namespace

int run_real_window_demo(int argc, char** argv, const std::filesystem::path& index_path,
                         const std::filesystem::path& world_map_path,
                         const QString& capture_dir) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(
      "QWidget { background: #140d0a; color: #f0e2d0; }"
      "QPlainTextEdit { background: #1e1510; color: #f0e2d0; border: 1px solid #463022; }"
      "QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; "
      "border-radius: 5px; font-weight: bold; }"
      "QPushButton:disabled { background: #3b2a22; color: #7e6c5e; }");

  using rp::dashboard::atlas::AtlasMapWidget;
  using namespace rp::dashboard::atlas_tiles;

  const std::filesystem::path repo(RP_ATLAS_REPO_ROOT);
  const auto plate = repo / "game/art/concepts/world-map/base-map-locked.png";

  QWidget win;
  win.setWindowTitle(QStringLiteral("Lore Atlas — Building Nudge Workbench (#293 Live Index)"));
  win.resize(1380, 820);
  auto* lay = new QHBoxLayout(&win);
  lay->setContentsMargins(6, 6, 6, 6);
  auto* split = new QSplitter(Qt::Horizontal, &win);
  lay->addWidget(split);

  auto* map = new AtlasMapWidget(split);
  map->set_repo_root(QString::fromStdString(repo.string()));
  map->set_animations_enabled(false);
  auto* bench = new PinNudgeWorkbench(split);
  bench->setMinimumWidth(470);
  split->setStretchFactor(0, 2);
  split->setStretchFactor(1, 1);

  std::string err;
  const std::string idx_text = read_file(index_path);
  if (idx_text.empty() || !map->set_index_json(idx_text, &err)) {
    std::cerr << "REAL DEMO FAIL: load live index " << index_path << ": " << err << "\n";
    return 1;
  }

  AtlasPlatePyramid pyramid(&win);
  pyramid.attach(map);
  map->set_plate_path_async(QString::fromStdString(plate.string()));

  bench->attach(map);
  bench->set_world_map_path(world_map_path);
  bench->set_active(true);
  win.show();

  if (!wait_for([&]() { return map->plate_valid() && pyramid.ready(); }, 10000)) {
    std::cerr << "REAL DEMO FAIL: plate or pyramid did not finish\n";
    return 1;
  }

  QDir().mkpath(capture_dir);
  auto grab = [&](const QString& name) {
    app.processEvents();
    win.repaint();
    app.processEvents();
    const QPixmap pm = win.grab();
    const QString out = QDir(capture_dir).filePath(name);
    pm.save(out, "PNG");
    std::cout << "Captured (" << QGuiApplication::platformName().toStdString()
              << "): " << out.toStdString() << " (" << pm.width() << "x" << pm.height() << ")\n";
  };

  auto bldg_pos = [&](const std::string& rid, const std::string& bid) -> QPointF {
    for (const auto& b : map->laid_out_buildings()) {
      if (b.region_id == rid && b.building_id == bid) return QPointF(b.sx, b.sy);
    }
    return QPointF(-1, -1);
  };
  auto mouse = [&](QEvent::Type type, QPointF pos) {
    QMouseEvent ev(type, pos, map->mapToGlobal(pos),
                   type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton,
                   type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton,
                   Qt::NoModifier);
    QApplication::sendEvent(map, &ev);
  };

  map->set_buildings_enabled(true);
  map->focus_pin(QStringLiteral("iron_conservatory"), 3.4);
  app.processEvents();
  const QPointF p0 = bldg_pos("iron_conservatory", "velvet_salon");
  if (p0.x() < 0) {
    std::cerr << "REAL DEMO FAIL: velvet_salon not visible on live index\n";
    return 1;
  }

  // 1. Plain click selects Velvet Salon in Nudge mode.
  mouse(QEvent::MouseButtonPress, p0);
  mouse(QEvent::MouseButtonRelease, p0);
  grab(QStringLiteral("293_01_building_nudge_ready.png"));

  // 2. Drag Velvet Salon slightly south-east and inspect live diff preview.
  mouse(QEvent::MouseButtonPress, p0);
  mouse(QEvent::MouseMove, p0 + QPointF(34, 24));
  mouse(QEvent::MouseButtonRelease, p0 + QPointF(34, 24));
  grab(QStringLiteral("293_02_building_dragged_diff.png"));

  // 3. Tick "Mark moved spots as reviewed by Overseer Cross" -> diff shows overseer_reviewed.
  bench->set_mark_reviewed(true);
  grab(QStringLiteral("293_03_building_mark_reviewed.png"));

  // 4. Save atomically to world_map.json.
  QString save_err;
  if (!bench->save(&save_err)) {
    std::cerr << "REAL DEMO FAIL: save failed: " << save_err.toStdString() << "\n";
    return 1;
  }
  grab(QStringLiteral("293_04_building_saved.png"));

  std::cout << "REAL DEMO PASS: moved and saved iron_conservatory/velvet_salon from live index ("
            << map->model().all_buildings().size() << " buildings)\n";
  return 0;
}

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
  const auto wm = repo / kWorldMapRelPath;
  const auto plate = repo / "game/art/concepts/world-map/base-map-locked.png";

  AtlasMapWidget map;
  map.resize(1100, 700);
  map.show();
  std::string err;
  check(map.set_atlas_json(read_file(wm), &err), "map loads world_map.json: " + err);

  AtlasPlatePyramid pyramid;
  pyramid.attach(&map);
  check(!pyramid.ready(), "pyramid waits for a validated plate");
  map.set_plate_path_async(QString::fromStdString(plate.string()));
  check(wait_for([&]() { return map.plate_valid(); }), "plate validates");
  check(wait_for([&]() { return pyramid.ready(); }), "pyramid builds off the UI thread");
  check(pyramid.level_count() == 3, "3 pyramid levels");
  check(pyramid.level_size(1) == QSize(836, 471), "level 1 is half size");

  map.fit_to_window();
  const QImage fit_shot = map.grab().toImage();
  check(!fit_shot.isNull(), "grab at fit");
  check(pyramid.last_level_drawn() >= 0, "pyramid painted the plate");
  map.set_zoom(4.0);
  map.grab();
  check(pyramid.last_level_drawn() == 0, "deep zoom draws level 0");
  map.fit_to_window();

  // Workbench on a temp copy of world_map.json.
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_tiles_smoke";
  std::filesystem::create_directories(tmp);
  const auto copy = tmp / "world_map.json";
  std::filesystem::copy_file(wm, copy, std::filesystem::copy_options::overwrite_existing);
  const std::string original = read_file(copy);

  PinNudgeWorkbench bench;
  bench.attach(&map);
  bench.set_world_map_path(copy);
  check(!bench.isVisible() && !map.nudge_mode(), "workbench starts inactive");
  bench.set_active(true);
  check(map.nudge_mode(), "activating the workbench turns on nudge mode");

  // Helpers: a pin's screen position, real mouse drags, and the workbench's shortcuts.
  auto pin_pos = [&](const std::string& id) -> QPointF {
    for (const auto& it : map.laid_out_items()) {
      if (it.id == id && !it.is_cluster) return QPointF(it.sx, it.sy);
    }
    return QPointF(-1, -1);
  };
  auto mouse = [&](QEvent::Type type, QPointF pos) {
    QMouseEvent ev(type, pos, map.mapToGlobal(pos), type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton,
                   type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton, Qt::NoModifier);
    QApplication::sendEvent(&map, &ev);
  };
  auto fire = [&](const QKeySequence& seq) {
    for (auto* sc : bench.findChildren<QShortcut*>()) {
      if (sc->key() == seq) {
        emit sc->activated();
        return true;
      }
    }
    return false;
  };
  auto uv_of = [&](const std::string& id) {
    for (const auto& it : map.laid_out_items()) {
      if (it.id == id) return std::make_pair(it.u, it.v);
    }
    return std::make_pair(-1.0, -1.0);
  };

  map.focus_pin(QStringLiteral("annex"), 3.0);  // causeway pins are separate at 3x
  map.grab();
  const QPointF p0 = pin_pos("annex");
  check(p0.x() >= 0, "annex is on screen at 3x");
  const auto annex0 = uv_of("annex");

  // A plain click never moves the pin.
  mouse(QEvent::MouseButtonPress, p0);
  mouse(QEvent::MouseButtonRelease, p0);
  check(bench.pending_count() == 0 && uv_of("annex") == annex0, "click on a pin does not move it");

  // A drag moves it; nothing is written until save.
  mouse(QEvent::MouseButtonPress, p0);
  mouse(QEvent::MouseMove, p0 + QPointF(30, 0));
  mouse(QEvent::MouseMove, p0 + QPointF(60, 10));
  mouse(QEvent::MouseButtonRelease, p0 + QPointF(60, 10));
  check(bench.pending_count() == 1 && bench.can_undo(), "drag = one pending move, undoable");
  check(read_file(copy) == original, "nothing written before save");
  check(bench.diff_text().contains("--- a/"), "diff preview shown");

  // Esc during a drag puts the pin back where the drag started.
  const auto moved = uv_of("annex");
  const QPointF p1 = pin_pos("annex");
  mouse(QEvent::MouseButtonPress, p1);
  mouse(QEvent::MouseMove, p1 + QPointF(80, 80));
  QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&map, &esc);
  mouse(QEvent::MouseButtonRelease, p1 + QPointF(80, 80));
  check(uv_of("annex") == moved, "Esc cancels the drag");

  // Ctrl+Z / Ctrl+Shift+Z.
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_Z)), "Ctrl+Z is bound");
  check(uv_of("annex") == annex0 && bench.pending_count() == 0, "undo restores the saved spot");
  check(fire(QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_Z)), "Ctrl+Shift+Z is bound");
  check(uv_of("annex") == moved && bench.pending_count() == 1, "redo re-applies the move");
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_Y)), "Ctrl+Y is bound");

  // Arrow keys: one undo step per press; a reviewed spot would become drafted.
  map.set_selected_pin(QStringLiteral("twins_homeland"));
  QKeyEvent right(QEvent::KeyPress, Qt::Key_Right, Qt::NoModifier);
  QApplication::sendEvent(&map, &right);
  check(bench.pending_count() == 2, "arrow key nudges the selected pin");
  check(bench.diff_text().contains("\"drafted\""), "twins_homeland would become drafted");

  // Ctrl+S saves (no dialog); history survives the save.
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_S)), "Ctrl+S is bound");
  const std::string saved = read_file(copy);
  check(saved != original && bench.pending_count() == 0, "Ctrl+S saved both moves");
  check(read_file(wm) == original, "the real world_map.json is untouched");
  check(bench.can_undo(), "undo still available after save");
  check(bench.undo() && bench.undo(), "undo both moves after save");
  check(bench.pending_count() == 2, "undone moves are pending again");
  check(bench.save(), "save the undo");
  check(read_file(copy) == original, "undo + save restores the original file byte for byte");

  // Discard unsaved is undoable too.
  check(bench.redo() && bench.pending_count() == 1, "redo a move");
  bench.discard_unsaved();
  check(bench.pending_count() == 0, "discard puts unsaved pins back");
  check(bench.undo() && bench.pending_count() == 1, "discard is undoable");

  bench.reset();

  // -------------------------------------------------------------------------
  // U8g (#293): Nudge workbench moves deep-zoom buildings too
  // -------------------------------------------------------------------------
  auto bldg_pos = [&](const std::string& rid, const std::string& bid) -> QPointF {
    for (const auto& b : map.laid_out_buildings()) {
      if (b.region_id == rid && b.building_id == bid) return QPointF(b.sx, b.sy);
    }
    return QPointF(-1, -1);
  };
  auto bldg_uv = [&](const std::string& rid, const std::string& bid) {
    for (const auto& b : map.laid_out_buildings()) {
      if (b.region_id == rid && b.building_id == bid) return std::make_pair(b.u, b.v);
    }
    return std::make_pair(-1.0, -1.0);
  };

  int building_viewer_clicks = 0;
  QObject::connect(&map, &AtlasMapWidget::building_clicked,
                   [&](const QString&, const QString&) { ++building_viewer_clicks; });

  map.set_buildings_enabled(true);
  map.focus_pin(QStringLiteral("iron_conservatory"), 3.2);
  map.grab();
  const QPointF bp0 = bldg_pos("iron_conservatory", "velvet_salon");
  check(bp0.x() >= 0, "velvet_salon building is visible on screen at 3.2x");
  const auto vs0 = bldg_uv("iron_conservatory", "velvet_salon");

  // Plain click on a building in nudge mode selects it without moving it or opening 3D viewer.
  mouse(QEvent::MouseButtonPress, bp0);
  mouse(QEvent::MouseButtonRelease, bp0);
  check(bench.pending_count() == 0 && bldg_uv("iron_conservatory", "velvet_salon") == vs0,
        "plain click on a building does not move it");
  check(building_viewer_clicks == 0,
        "plain click on a building in nudge mode does not emit building_clicked");
  check(map.selected_building_region_id() == "iron_conservatory" &&
            map.selected_building_id() == "velvet_salon",
        "plain click selects the building for arrow-key nudging");

  // Arrow key nudges the selected building (Shift: 10 plate px).
  QKeyEvent shift_right(QEvent::KeyPress, Qt::Key_Right, Qt::ShiftModifier);
  QApplication::sendEvent(&map, &shift_right);
  const auto vs_arrow = bldg_uv("iron_conservatory", "velvet_salon");
  check(bench.pending_count() == 1 && vs_arrow.first > vs0.first,
        "Shift+Right arrow key nudges selected building");
  check(bench.diff_text().contains("--- a/"), "building diff preview shown");

  // Drag the building further.
  const QPointF bp1 = bldg_pos("iron_conservatory", "velvet_salon");
  mouse(QEvent::MouseButtonPress, bp1);
  mouse(QEvent::MouseMove, bp1 + QPointF(24, 18));
  mouse(QEvent::MouseButtonRelease, bp1 + QPointF(24, 18));
  const auto vs_dragged = bldg_uv("iron_conservatory", "velvet_salon");
  check(vs_dragged != vs_arrow && bench.pending_count() == 1,
        "dragging a building updates its live position");

  // Esc during a building drag puts it back where the drag started.
  const QPointF bp2 = bldg_pos("iron_conservatory", "velvet_salon");
  mouse(QEvent::MouseButtonPress, bp2);
  mouse(QEvent::MouseMove, bp2 + QPointF(50, 40));
  QKeyEvent esc2(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&map, &esc2);
  mouse(QEvent::MouseButtonRelease, bp2 + QPointF(50, 40));
  check(bldg_uv("iron_conservatory", "velvet_salon") == vs_dragged,
        "Esc cancels a building drag");

  // Mark reviewed flips building coord_confidence to "overseer_reviewed" in diff & saved file.
  bench.set_mark_reviewed(true);
  check(bench.diff_text().contains("\"overseer_reviewed\""),
        "mark reviewed previews overseer_reviewed for moved building");
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_S)), "Ctrl+S saves building edit");
  const std::string bldg_saved = read_file(copy);
  check(bldg_saved != original && bench.pending_count() == 0,
        "Ctrl+S saved building move atomically");
  check(bldg_saved.find("\"velvet_salon\"") != std::string::npos &&
            bench.diff_text().isEmpty(),
        "saved file retains velvet_salon and clears pending diff");

  // Undo both building moves (drag + arrow) after save and save again -> exact original bytes!
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_Z)), "Ctrl+Z undoes building drag after save");
  check(bldg_uv("iron_conservatory", "velvet_salon") == vs_arrow,
        "first undo restores arrow-nudged building spot");
  check(fire(QKeySequence(Qt::CTRL | Qt::Key_Z)), "second Ctrl+Z undoes building arrow nudge");
  check(bldg_uv("iron_conservatory", "velvet_salon") == vs0 && bench.pending_count() == 1,
        "second undo restores original building spot and marks pending");
  check(bench.save(), "save building undo");
  check(read_file(copy) == original,
        "building undo + save restores world_map.json byte for byte");

  // Redo + Discard unsaved works on buildings too.
  check(fire(QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_Z)) && bench.pending_count() == 1,
        "Ctrl+Shift+Z redoes building move");
  bench.discard_unsaved();
  check(bench.pending_count() == 0 && bldg_uv("iron_conservatory", "velvet_salon") == vs0,
        "discard unsaved puts moved building back");

  bench.reset();
  bench.set_active(false);
  check(!map.nudge_mode(), "deactivating turns nudge mode off");
  std::filesystem::remove_all(tmp);

  if (g_failures == 0) std::cout << "ATLAS TILES GUI PASS\n";
  return g_failures == 0 ? 0 : 1;
}
