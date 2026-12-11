#pragma once

// Qt 6 "Agents Home" screen (id "ca-home", lane P3): a placeholder that shows
// CA control's GET /health and lists the Agents screens still to come.

#include <QLabel>
#include <QPushButton>
#include <QTableWidget>
#include <QTreeWidget>
#include <QWidget>

#include "ca_home_core.hpp"
#include "core/screen.h"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::agents {

class CaHomeWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaHomeWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // one GET /health
  void show_health(const HealthView& view);

  // Introspection for the offscreen GUI smoke test.
  QLabel* health_label() const { return health_label_; }
  QLabel* endpoint_label() const { return endpoint_label_; }
  QTableWidget* health_table() const { return health_table_; }
  QTreeWidget* planned_tree() const { return planned_tree_; }
  QPushButton* refresh_button() const { return refresh_btn_; }

 private:
  void build_ui();

  rp::dashboard::ApiClient* api_ = nullptr;
  bool in_flight_ = false;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* health_label_ = nullptr;
  QLabel* endpoint_label_ = nullptr;
  QTableWidget* health_table_ = nullptr;
  QTreeWidget* planned_tree_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
};

class CaHomeScreen : public rp::dashboard::Screen {
 public:
  explicit CaHomeScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaHomeWidget* home_widget() const { return widget_; }

 private:
  CaHomeWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::agents
