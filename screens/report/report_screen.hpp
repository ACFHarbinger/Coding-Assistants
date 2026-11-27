#pragma once

// Qt 6 Widgets Report screen (#230), ported from dashboard/src/screens/Report.tsx:
// GET /metrics weekly report (markdown) + GET /workflows/check.

#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QTextBrowser>
#include <QVBoxLayout>
#include <QWidget>

#include "report_model.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DESK_REPORT_HAS_SCREEN_IFACE 1
#else
#define RP_DESK_REPORT_HAS_SCREEN_IFACE 0
#endif

namespace rp::desk {
class ApiClient;
}

namespace rp::desk::report {

class ReportWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ReportWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  void set_metrics(const Metrics& m);
  void set_workflow_check(const WorkflowCheck& c);
  const Metrics& metrics() const { return metrics_; }
  const WorkflowCheck& workflow_check() const { return check_; }

 private:
  void build_ui();
  void render();

  ApiClient* api_ = nullptr;
  Metrics metrics_{};
  WorkflowCheck check_{};
  bool loaded_ = false;

  QLabel* summary_ = nullptr;
  QLabel* ledger_line_ = nullptr;
  QLabel* check_badge_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTextBrowser* markdown_ = nullptr;
  QListWidget* workflows_list_ = nullptr;
};

#if RP_DESK_REPORT_HAS_SCREEN_IFACE
class ReportScreen : public rp::desk::Screen {
 public:
  explicit ReportScreen(QWidget* parent = nullptr);

  rp::desk::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::desk::ScreenContext& ctx) override;
  void on_activated(const rp::desk::NavigationRequest& request) override;

 private:
  ReportWidget* widget_ = nullptr;
  rp::desk::ScreenContext ctx_{};
};
#endif

}  // namespace rp::desk::report
