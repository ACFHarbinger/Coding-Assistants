#pragma once

// Qt 6 "Server" screen (TASKS lane 29): start/stop/restart the loopback
// control server as a dashboard child process, attach to an already-running
// one, and watch its state — /health endpoint, PID, uptime and a live log
// tail. All launcher access goes through the Qt-free ServerControl interface
// (server_core.hpp), implemented by the shell over ServerLauncher.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QTimer>
#include <QWidget>

#include <memory>

#include "server_core.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_SERVER_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_SERVER_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
class SettingsStore;
}

namespace rp::dashboard::server {

class ServerWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ServerWidget(QWidget* parent = nullptr);

  void set_control(std::shared_ptr<ServerControl> control);
  void set_context(rp::dashboard::ApiClient* api, rp::dashboard::SettingsStore* settings);

  void reload_form();    // settings -> widgets
  void refresh_now();    // one poll of the control snapshot + log tail

  ServerFormState form_state() const;             // widgets -> state
  void set_form_state(const ServerFormState&);    // state -> widgets

  // Introspection for the offscreen GUI smoke test.
  QLabel* state_value() const { return state_value_; }
  QLabel* pid_value() const { return pid_value_; }
  QLabel* uptime_value() const { return uptime_value_; }
  QLabel* ownership_value() const { return ownership_value_; }
  QLabel* detail_label() const { return detail_label_; }
  QPushButton* start_button() const { return start_btn_; }
  QPushButton* stop_button() const { return stop_btn_; }
  QPushButton* restart_button() const { return restart_btn_; }
  QLineEdit* host_edit() const { return host_edit_; }
  QSpinBox* port_spin() const { return port_spin_; }
  QSpinBox* cap_spin() const { return cap_spin_; }
  QComboBox* session_combo() const { return session_combo_; }
  QCheckBox* autostart_check() const { return autostart_check_; }
  QPlainTextEdit* log_view() const { return log_view_; }
  QTimer* poll_timer() const { return poll_timer_; }

 private:
  void build_ui();
  void poll();
  void render_snapshot(const StatusSnapshot& snap);
  void render_log();
  void persist_form();
  void on_start();
  void on_stop();
  void on_restart();
  void apply_endpoint_to_api(const ServerLaunchOptions& options);

  std::shared_ptr<ServerControl> control_;
  rp::dashboard::ApiClient* api_ = nullptr;
  rp::dashboard::SettingsStore* settings_ = nullptr;
  bool loading_form_ = false;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* state_value_ = nullptr;
  QLabel* endpoint_value_ = nullptr;
  QLabel* pid_value_ = nullptr;
  QLabel* uptime_value_ = nullptr;
  QLabel* ownership_value_ = nullptr;
  QLabel* detail_label_ = nullptr;
  QPushButton* start_btn_ = nullptr;
  QPushButton* stop_btn_ = nullptr;
  QPushButton* restart_btn_ = nullptr;
  QLabel* env_note_ = nullptr;
  QLineEdit* host_edit_ = nullptr;
  QSpinBox* port_spin_ = nullptr;
  QSpinBox* cap_spin_ = nullptr;
  QComboBox* session_combo_ = nullptr;
  QCheckBox* autostart_check_ = nullptr;
  QPlainTextEdit* log_view_ = nullptr;
  QTimer* poll_timer_ = nullptr;

  int rendered_log_count_ = -1;
  std::string rendered_log_last_;
};

#if RP_DASHBOARD_SERVER_HAS_SCREEN_IFACE
class ServerScreen : public rp::dashboard::Screen {
 public:
  explicit ServerScreen(QWidget* parent, std::shared_ptr<ServerControl> control);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

 private:
  ServerWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::server
