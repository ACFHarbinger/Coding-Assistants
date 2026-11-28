// Offscreen smoke test: the plate pyramid takes over plate painting after the hash guard,
// and the pin-nudge workbench previews and saves a world_map.json diff (on a temp copy).
#include "atlas_tiles_widget.hpp"

#include <QApplication>
#include <QEventLoop>
#include <QKeyEvent>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <iterator>
#include <string>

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

  // A drag emits pin_nudged; the workbench records it by region id.
  emit map.pin_nudged(QStringLiteral("annex"), 0.63, 0.25);
  check(bench.pending_count() == 1, "nudge recorded");
  check(bench.diff_text().contains("0.63") && bench.diff_text().contains("--- a/"),
        "diff preview shows the new value");

  // Arrow keys move the selected pin by one plate pixel.
  map.set_selected_pin(QStringLiteral("twins_homeland"));
  QKeyEvent right(QEvent::KeyPress, Qt::Key_Right, Qt::NoModifier);
  QApplication::sendEvent(&map, &right);
  check(bench.pending_count() == 2, "arrow key nudges the selected pin");

  // A moved reviewed spot becomes drafted unless marked reviewed.
  check(bench.diff_text().contains("\"drafted\""), "twins_homeland would become drafted");

  QString save_err;
  check(bench.save(&save_err), "save: " + save_err.toStdString());
  const std::string saved = read_file(copy);
  check(saved != original, "file changed");
  check(saved.find("0.63,") != std::string::npos, "annex u saved");
  check(bench.pending_count() == 0, "edits cleared after save");
  check(read_file(wm).size() == original.size() && read_file(wm) == original,
        "the real world_map.json is untouched");

  bench.reset();
  bench.set_active(false);
  check(!map.nudge_mode(), "deactivating turns nudge mode off");
  std::filesystem::remove_all(tmp);

  if (g_failures == 0) std::cout << "ATLAS TILES GUI PASS\n";
  return g_failures == 0 ? 0 : 1;
}
