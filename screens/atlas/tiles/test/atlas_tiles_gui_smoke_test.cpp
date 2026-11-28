// Offscreen smoke test: the plate pyramid takes over plate painting after the hash guard,
// and the pin-nudge workbench previews and saves a world_map.json diff (on a temp copy).
#include "atlas_tiles_widget.hpp"

#include <QApplication>
#include <QEventLoop>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QShortcut>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <iterator>
#include <string>
#include <utility>

#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"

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

int main(int argc, char** argv) {
  if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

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
  bench.set_active(false);
  check(!map.nudge_mode(), "deactivating turns nudge mode off");
  std::filesystem::remove_all(tmp);

  if (g_failures == 0) std::cout << "ATLAS TILES GUI PASS\n";
  return g_failures == 0 ? 0 : 1;
}
