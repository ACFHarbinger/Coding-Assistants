// Offscreen GUI smoke for the native dashboard Drafts screen (#229).
#include "drafts_screen.hpp"

#include <QApplication>
#include <QTest>
#include <clocale>
#include <iostream>
#include "dashboard/testutil/isolated_settings.hpp"

using namespace rp::dashboard::drafts;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  DraftsWidget widget;
  widget.set_control_endpoint(QStringLiteral("http://127.0.0.1:1"));
  widget.resize(1200, 800);
  widget.show();

  bool saw_error = false;
  QObject::connect(&widget, &DraftsWidget::error_occurred, [&saw_error] { saw_error = true; });
  widget.reload();
  for (int i = 0; i < 50; ++i) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 50);
    QTest::qWait(20);
  }
  if (!saw_error) {
    std::cerr << "FAIL: expected an error signal against a closed port\n";
    return 1;
  }
  if (!widget.drafts().empty()) {
    std::cerr << "FAIL: no data expected against a closed port\n";
    return 1;
  }

  std::cout << "drafts_gui_smoke_test OK (offscreen)\n";
  return 0;
}
