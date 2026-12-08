// Standalone launcher for testing ExtractPlayerWidget on a real local video
// once Qt 6 dev headers (`qt6-base-dev`) are installed:
//   ./extract_player_demo /path/to/episode.mkv [/path/to/episode2.mkv ...]

#include <QApplication>
#include <QMainWindow>

#include <clocale>
#include "support/isolated_settings.hpp"

#include "screens/extract/player/extract_player_widget.hpp"

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  // libmpv requires C numeric locale after QApplication construction.
  std::setlocale(LC_NUMERIC, "C");

  QMainWindow win;
  win.setWindowTitle("Rogue Play Dashboard — Native Extract Player (libmpv)");
  win.resize(1200, 780);

  auto* player = new rp::dashboard::extract::ExtractPlayerWidget(&win);
  win.setCentralWidget(player);

  for (int i = 1; i < argc; ++i) {
    player->open_video(QString::fromLocal8Bit(argv[i]), true);
  }

  win.show();
  return app.exec();
}
