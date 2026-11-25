#include <QApplication>
#include <QLabel>
#include <unistd.h>

#include <filesystem>
#include <iostream>
#include <memory>

#include "desk/app/main_window.hpp"
#include "desk/app/server_launcher.hpp"
#include "desk/core/api/api_client.hpp"
#include "desk/core/screen.h"
#include "desk/core/settings_store.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

class TestStitchScreen final : public rp::desk::Screen {
 public:
  explicit TestStitchScreen(QWidget* parent = nullptr) : label_(new QLabel("Stitch", parent)) {}
  rp::desk::ScreenDescriptor descriptor() const override {
    return {"stitch", "Stitch", "Dataset & Models", "Test stitch screen"};
  }
  QWidget* widget() override { return label_; }
  void on_activated(const rp::desk::NavigationRequest& request) override {
    last_inputs = request.params.count("inputs") ? request.params.at("inputs") : "";
  }
  std::string last_inputs;

 private:
  QLabel* label_ = nullptr;
};

}  // namespace

int main(int argc, char* argv[]) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("rp_desk_gui_smoke_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  rp::desk::SettingsStore settings(rp::desk::SettingsStore::default_path(tmp_root));
  rp::desk::ApiClient api(tmp_root);
  rp::desk::ServerLauncher launcher(tmp_root, "127.0.0.1", 18879);
  rp::desk::MainWindow window(&api, &settings, &launcher, tmp_root.string(), tmp_root.string());

  auto stitch = std::make_unique<TestStitchScreen>();
  TestStitchScreen* stitch_ptr = stitch.get();
  window.register_screen(std::move(stitch));

  window.set_nav_filter("Extract");
  check(window.visible_nav_item_count() == 1, "nav filter narrows to Extract");
  window.set_nav_filter("");

  check(window.navigate_to("#/stitch?inputs=run42:0,2"), "deep-link navigate to stitch");
  check(window.active_screen_id() == "stitch", "active screen updated to stitch");
  check(stitch_ptr->last_inputs == "run42:0,2", "Screen::on_activated received inputs param");

  window.apply_theme("obsidian");
  check(settings.get_string("ui.theme") == "obsidian", "theme persisted in SettingsStore");

  window.show();
  app.processEvents();
  window.close();

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures > 0) return 1;
  std::cout << "desk_gui_smoke: PASS\n";
  return 0;
}
