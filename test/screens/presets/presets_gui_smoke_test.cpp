// Offscreen GUI smoke for the native dashboard Presets screen (#229).
// The base URL points at a closed port: network failures must surface as the
// error signal, not a crash.
#include "screens/presets/presets_screen.hpp"

#include <QApplication>
#include <QTest>
#include <clocale>
#include <iostream>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::presets;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
  PresetsWidget widget;
  widget.set_api_client(&api);
  widget.resize(1100, 700);
  widget.show();

  bool saw_error = false;
  QObject::connect(&widget, &PresetsWidget::error_occurred, [&saw_error] { saw_error = true; });
  widget.reload();
  for (int i = 0; i < 50; ++i) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 50);
    QTest::qWait(20);
  }
  // The closed port must surface an error, and the widget must stay empty.
  if (!saw_error) {
    std::cerr << "FAIL: expected an error signal against a closed port\n";
    return 1;
  }
  if (!widget.presets().empty() || !widget.bible().rules.empty()) {
    std::cerr << "FAIL: no data expected against a closed port\n";
    return 1;
  }

  std::cout << "presets_gui_smoke_test OK (offscreen)\n";
  return 0;
}
