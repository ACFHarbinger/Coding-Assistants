// Offscreen GUI smoke for the native dashboard Search screen (#229).
#include "search_screen.hpp"

#include <QApplication>
#include <QTest>
#include <clocale>
#include <iostream>
#include "dashboard/testutil/isolated_settings.hpp"

using namespace rp::dashboard::search;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  SearchWidget widget;
  widget.set_control_endpoint(QStringLiteral("http://127.0.0.1:1"));
  widget.resize(1200, 900);
  widget.show();

  // Against a closed port the preview error path must surface, not crash.
  widget.reload();
  for (int i = 0; i < 60; ++i) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 50);
    QTest::qWait(20);
  }
  if (!widget.query().include.empty() || widget.source() != "danbooru") {
    std::cerr << "FAIL: default query/source state changed\n";
    return 1;
  }
  if (widget.role() != "overseer") {
    std::cerr << "FAIL: role must fall back to overseer\n";
    return 1;
  }

  std::cout << "search_gui_smoke_test OK (offscreen)\n";
  return 0;
}
