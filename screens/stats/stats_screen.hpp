#pragma once

// Qt 6 Widgets Stats screen (#230), ported from dashboard/src/screens/Stats.tsx:
// GET /stats report cards/tables and POST /stats/ingest.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QTextEdit>
#include <QVBoxLayout>
#include <QWidget>

#include <string>

#include "stats_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_STATS_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_STATS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::stats {

class StatsWidget : public QWidget {
  Q_OBJECT

 public:
  explicit StatsWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  // Applies a pre-parsed report directly (offline tests / smoke).
  void set_report(const StatsReport& report);
  const StatsReport& report() const { return report_; }

 private:
  void build_ui();
  void render();

  ApiClient* api_ = nullptr;
  StatsReport report_{};
  bool loaded_ = false;

  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTableWidget* cards_table_ = nullptr;
  QTableWidget* bands_table_ = nullptr;
  QTableWidget* encounters_table_ = nullptr;
  QLineEdit* ingest_text_ = nullptr;
  QLineEdit* ingest_path_ = nullptr;
  QLabel* ingest_message_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
};

#if RP_DASHBOARD_STATS_HAS_SCREEN_IFACE
class StatsScreen : public rp::dashboard::Screen {
 public:
  explicit StatsScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  StatsWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::stats
