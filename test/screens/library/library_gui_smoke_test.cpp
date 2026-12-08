#include <QApplication>
#include <QEventLoop>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "support/isolated_settings.hpp"

#include "screens/library/library_screen.hpp"
#include "screens/library/register.hpp"

using namespace rp::dashboard::library;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  auto screen = create_library_screen();
  expect(screen != nullptr && screen->descriptor().id == "library", "LibraryScreen registered");

  auto* widget = dynamic_cast<LibraryWidget*>(screen->widget());
  expect(widget != nullptr, "LibraryWidget cast");
  widget->resize(1024, 720);

  CatalogData cat;
  cat.workflows.push_back({"character_lock.v1", "rp-comfy-segments@1", {"base"}, {}});
  cat.style = {"anime cel", "blurry", "charlotte_v2"};
  widget->set_catalog(cat);
  expect(widget->catalog().workflows.size() == 1, "catalog applied");

  if (const char* port_env = std::getenv("RP_LIBRARY_LIVE_PORT"); port_env && *port_env) {
    rp::dashboard::ApiClient live(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url(std::string("http://127.0.0.1:") + port_env).url, {}});
    widget->set_api_client(&live);
    QEventLoop loop;
    bool cat_ok = false;
    bool led_ok = false;
    QObject::connect(widget, &LibraryWidget::catalog_loaded, &loop, [&](int wfs, int) {
      cat_ok = (wfs >= 1);
      if (cat_ok && led_ok) loop.quit();
    });
    QObject::connect(widget, &LibraryWidget::ledger_loaded, &loop, [&](int) {
      led_ok = true;
      if (cat_ok && led_ok) loop.quit();
    });
    QTimer::singleShot(3000, &loop, &QEventLoop::quit);
    widget->reload();
    loop.exec();
    expect(cat_ok && led_ok, "LibraryWidget::reload() loaded live /catalog & /ledger");
  }

  std::cout << "library_gui_smoke_test: ALL PASS\n";
  return 0;
}
