#pragma once

#include <QCloseEvent>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QMainWindow>
#include <QPushButton>
#include <QStackedWidget>
#include <QTreeWidget>

#include <map>
#include <memory>
#include <string>
#include <vector>

#include "desk/app/server_launcher.hpp"
#include "desk/core/api/api_client.hpp"
#include "desk/core/screen.h"
#include "desk/core/settings_store.hpp"

namespace rp::desk {

class MainWindow : public QMainWindow {
  Q_OBJECT

 public:
  MainWindow(ApiClient* api,
             SettingsStore* settings,
             ServerLauncher* launcher,
             std::string data_root,
             std::string repo_root,
             QWidget* parent = nullptr);

  // Registers (or replaces) a screen implementation behind the Screen interface.
  // Screens remain alive inside the QStackedWidget across tab switches.
  void register_screen(std::unique_ptr<Screen> screen);

  // Navigates to a screen by id (resolving legacy aliases) and passes params.
  bool navigate_to(const NavigationRequest& request);
  bool navigate_to(const std::string& uri_or_id);

  std::string active_screen_id() const { return active_screen_id_; }
  Screen* screen_by_id(const std::string& id) const;
  Screen* active_screen() const { return screen_by_id(active_screen_id_); }
  void set_nav_filter(const QString& query);
  int visible_nav_item_count() const;

  void check_control_health();
  void apply_theme(const std::string& theme_id);

 protected:
  void closeEvent(QCloseEvent* event) override;

 private:
  void build_ui();
  void rebuild_nav_tree(const QString& query);
  ScreenContext make_context();

  ApiClient* api_ = nullptr;
  SettingsStore* settings_ = nullptr;
  ServerLauncher* launcher_ = nullptr;
  std::string data_root_;
  std::string repo_root_;

  std::vector<std::string> screen_order_;
  std::map<std::string, std::unique_ptr<Screen>> screens_;
  std::string active_screen_id_;
  // Set once the active screen has been re-activated after control came online;
  // reset whenever health drops back offline.
  bool reactivated_online_ = false;

  QLineEdit* nav_filter_ = nullptr;
  QTreeWidget* nav_tree_ = nullptr;
  QComboBox* theme_box_ = nullptr;
  QLabel* header_title_ = nullptr;
  QLabel* header_summary_ = nullptr;
  QLabel* health_pill_ = nullptr;
  QPushButton* check_desk_btn_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QLabel* footer_status_ = nullptr;
};

}  // namespace rp::desk
