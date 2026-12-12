#pragma once

#include <QCloseEvent>
#include <QComboBox>
#include <QFrame>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QMainWindow>
#include <QPaintEvent>
#include <QPointer>
#include <QPushButton>
#include <QShortcut>
#include <QSplitter>
#include <QStackedWidget>
#include <QTimer>
#include <QTreeWidget>

#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "app/command_palette_dialog.hpp"
#include "app/server_launcher.hpp"
#include "app/shortcut_help_dialog.hpp"
#include "app/task_tray_widget.hpp"
#include "net/api_client.hpp"
#include "core/command_palette.hpp"
#include "core/screen.h"
#include "core/settings_store.hpp"
#include "core/status_bar_model.hpp"
#include "screens/server/server_core.hpp"

namespace rp::dashboard {

class MainWindow : public QMainWindow {
  Q_OBJECT

 public:
  enum class BannerMode {
    Hidden,
    Offline,
    Crashed,
    PortBusy,
  };

  MainWindow(ApiClient* api,
             SettingsStore* settings,
             ServerLauncher* launcher,
             std::string data_root,
             std::string repo_root,
             std::optional<NavigationRequest> initial_nav = std::nullopt,
             QWidget* parent = nullptr);

  // ScreenContext::data_root for the screens created afterwards (the art screens read
  // $ROGUE_PLAY_DATA through it); the dashboard's own files stay under `data_root`.
  void set_screen_data_root(std::string root) { screen_data_root_ = std::move(root); }

  // Registers (or replaces) an already-instantiated screen behind the Screen interface.
  // Screens remain alive inside the QStackedWidget across tab switches.
  void register_screen(std::unique_ptr<Screen> screen);

  // Registers a lazy screen factory: the nav entry appears immediately at zero
  // startup cost, and the Qt widget is created on first navigation or lookup.
  void register_screen_factory(ScreenDescriptor descriptor,
                               std::function<std::unique_ptr<Screen>()> factory);

  // Navigates to a screen by id (resolving legacy aliases) and passes params.
  bool navigate_to(const NavigationRequest& request);
  bool navigate_to(const std::string& uri_or_id);
  bool can_go_back() const;
  bool can_go_forward() const;
  bool navigate_back();
  bool navigate_forward();

  // Collapsible left navigation sidebar (Ctrl+B).
  bool is_sidebar_collapsed() const { return sidebar_collapsed_; }
  void set_sidebar_collapsed(bool collapsed);
  void toggle_sidebar() { set_sidebar_collapsed(!sidebar_collapsed_); }

  // Handles single-instance activation from a secondary launch: focuses the
  // window and opens `--video` or `--screen` if provided.
  void activate_from_external(const QString& video_path, const QString& screen_uri);

  std::string active_screen_id() const { return active_screen_id_; }
  const NavigationRequest& active_route() const { return active_route_; }
  QSplitter* main_splitter() const { return main_splitter_; }
  QWidget* sidebar_widget() const { return sidebar_; }
  QTreeWidget* nav_tree() const { return nav_tree_; }
  QLineEdit* nav_filter() const { return nav_filter_; }
  QPushButton* nav_back_button() const { return nav_back_btn_; }
  QPushButton* nav_forward_button() const { return nav_forward_btn_; }
  QPushButton* sidebar_toggle_button() const { return sidebar_toggle_btn_; }
  std::string selected_nav_screen_id() const;
  Screen* screen_by_id(const std::string& id) const;
  Screen* active_screen() const { return screen_by_id(active_screen_id_); }
  void set_nav_filter(const QString& query);
  int visible_nav_item_count() const;
  QString nav_item_text(const std::string& screen_id) const;

  void check_control_health();
  void refresh_tasks_unread();
  void set_tasks_unread_count(int unread);
  int tasks_unread_count() const { return tasks_unread_count_; }
  // Floating open-tasks tray over every screen (collapsible).
  TaskTrayWidget* task_tray() const { return task_tray_; }

  void apply_theme(const std::string& theme_id);
  std::string current_theme() const { return current_theme_; }
  void set_font_scale(double scale);
  void step_font_scale_by(int delta_steps);
  double font_scale() const { return font_scale_; }

  // Persistent status bar & job completion/failure notifications (Lane 28).
  void refresh_status_bar();
  void ingest_status_payloads(const std::string& gpu_json,
                              const std::string& jobs_json,
                              const std::string& bus_json);
  void push_notification(const JobNotification& note);
  void dismiss_notification();
  bool notification_visible() const;
  QString notification_text() const;
  QString status_gpu_pill_text() const;
  QString status_jobs_pill_text() const;
  QString status_bus_pill_text() const;

  // Walk registered screens. `delta` is +1 (next) or -1 (previous); wraps.
  void cycle_screen(int delta);

  // #250: Ctrl+K command palette & F1 shortcut help overlay across all screens.
  CommandPaletteDialog* open_command_palette();
  CommandPaletteDialog* active_command_palette() const { return palette_dialog_.data(); }
  ShortcutHelpDialog* open_shortcut_help();
  ShortcutHelpDialog* active_shortcut_help() const { return shortcut_help_dialog_.data(); }
  void refresh_active_screen();
  void focus_nav_filter();
  void reset_layout();
  void save_layout_state();
  std::vector<PaletteEntry> collect_palette_entries(
      std::vector<std::function<void()>>* action_callbacks = nullptr) const;
  std::vector<ShortcutGroup> collect_shortcut_groups() const;

  bool is_control_online() const { return control_online_; }
  bool is_offline_banner_visible() const;
  BannerMode banner_mode() const { return banner_mode_; }
  QString offline_banner_text() const;
  QString start_server_button_text() const;
  QString health_pill_text() const;

  static QIcon make_app_icon();

 signals:
  void first_painted();

 protected:
  void closeEvent(QCloseEvent* event) override;
  void paintEvent(QPaintEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  bool eventFilter(QObject* watched, QEvent* event) override;

 private:
  struct LazyFactory {
    ScreenDescriptor descriptor;
    std::function<std::unique_ptr<Screen>()> create;
  };

  void build_ui();
  void register_default_screens();
  Screen* ensure_screen_materialized(const std::string& resolved_id) const;
  ScreenDescriptor descriptor_for_id(const std::string& id) const;
  void rebuild_nav_tree(const QString& query);
  void sync_nav_selection(const std::string& screen_id);
  void update_nav_history_buttons();
  void apply_sidebar_collapsed(bool collapsed, bool persist);
  bool handle_escape_for_widget(QWidget* target);
  void update_tasks_nav_badge();
  void update_offline_banner(BannerMode mode, const QString& detail);
  void restore_window_geometry();
  void save_window_geometry();
  void place_task_tray();
  void place_toast_overlay();
  void update_status_bar_pills();
  ScreenContext make_context() const;

  ApiClient* api_ = nullptr;
  SettingsStore* settings_ = nullptr;
  ServerLauncher* launcher_ = nullptr;
  // Qt-free control surface handed to the Server screen (lane 29).
  std::shared_ptr<server::ServerControl> server_control_;
  std::string data_root_;         // the dashboard's own data root (settings, layouts, accounts)
  std::string screen_data_root_;  // ScreenContext::data_root for the art screens; empty = data_root_
  std::string repo_root_;
  std::string current_theme_ = "velvet";
  double font_scale_ = 1.0;

  std::vector<std::string> screen_order_;
  mutable std::map<std::string, LazyFactory> screen_factories_;
  mutable std::map<std::string, std::unique_ptr<Screen>> screens_;
  bool defer_nav_rebuild_ = false;
  std::string active_screen_id_;
  NavigationRequest active_route_;
  std::vector<NavigationRequest> nav_history_;
  int nav_history_index_ = -1;
  bool navigating_history_ = false;
  bool sidebar_collapsed_ = false;
  int last_sidebar_width_ = 240;

  // Tracks online state and avoids duplicate screen re-activation / overlapping polls.
  bool control_online_ = false;
  bool reactivated_online_ = false;
  bool health_check_in_flight_ = false;
  bool tasks_unread_in_flight_ = false;
  bool first_painted_ = false;
  int tasks_unread_count_ = 0;
  BannerMode banner_mode_ = BannerMode::Hidden;
  QTimer* health_timer_ = nullptr;

  QSplitter* main_splitter_ = nullptr;
  QWidget* sidebar_ = nullptr;
  QLineEdit* nav_filter_ = nullptr;
  QTreeWidget* nav_tree_ = nullptr;
  QComboBox* theme_box_ = nullptr;
  QPushButton* sidebar_toggle_btn_ = nullptr;
  QPushButton* nav_back_btn_ = nullptr;
  QPushButton* nav_forward_btn_ = nullptr;
  QLabel* header_title_ = nullptr;
  QLabel* header_summary_ = nullptr;
  QLabel* health_pill_ = nullptr;
  QPushButton* palette_btn_ = nullptr;
  QPushButton* shortcuts_btn_ = nullptr;
  QPushButton* check_dashboard_btn_ = nullptr;
  QFrame* offline_banner_ = nullptr;
  QLabel* offline_banner_label_ = nullptr;
  QPushButton* start_server_btn_ = nullptr;
  QPushButton* retry_now_btn_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QLabel* footer_status_ = nullptr;
  TaskTrayWidget* task_tray_ = nullptr;

  // Lane 28: Persistent status bar, font scale controls & job toast overlay.
  StatusBarState status_bar_state_;
  JobNotificationTracker job_notifier_;
  QTimer* status_bar_timer_ = nullptr;
  QFrame* persistent_status_bar_ = nullptr;
  QPushButton* status_server_pill_ = nullptr;
  QPushButton* status_gpu_pill_ = nullptr;
  QPushButton* status_jobs_pill_ = nullptr;
  QPushButton* status_bus_pill_ = nullptr;
  QPushButton* font_dec_btn_ = nullptr;
  QPushButton* font_pct_btn_ = nullptr;
  QPushButton* font_inc_btn_ = nullptr;

  QFrame* toast_overlay_ = nullptr;
  QLabel* toast_title_label_ = nullptr;
  QLabel* toast_detail_label_ = nullptr;
  QPushButton* toast_open_btn_ = nullptr;
  QTimer* toast_timer_ = nullptr;
  std::string toast_target_screen_;

  QPointer<CommandPaletteDialog> palette_dialog_;
  QPointer<ShortcutHelpDialog> shortcut_help_dialog_;
};

}  // namespace rp::dashboard
