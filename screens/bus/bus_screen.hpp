#pragma once

// Qt 6 Widgets Agent Bus screen: read-only view of GET /bus/claims (open claims,
// GPU slots, stale claims highlighted). It never posts to the bus.

#include <QLabel>
#include <QPushButton>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>

#include "bus_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_BUS_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_BUS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::bus {

class BusWidget : public QWidget {
  Q_OBJECT

 public:
  explicit BusWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  void set_report(const Report& report);
  const Report& report() const { return report_; }

  QTableWidget* claims_table() const { return claims_table_; }
  QTableWidget* gpu_table() const { return gpu_table_; }
  QLabel* summary_label() const { return summary_; }
  QPushButton* refresh_button() const { return refresh_btn_; }

 private:
  void build_ui();
  void render();

  ApiClient* api_ = nullptr;
  Report report_{};
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  bool loaded_ = false;

  QPushButton* refresh_btn_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTableWidget* gpu_table_ = nullptr;
  QTableWidget* claims_table_ = nullptr;
};

#if RP_DASHBOARD_BUS_HAS_SCREEN_IFACE
class BusScreen : public rp::dashboard::Screen {
 public:
  explicit BusScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  BusWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::bus
