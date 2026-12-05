#pragma once

// Qt 6 Widgets Crawl screen (#230), ported from dashboard/src/screens/Crawl.tsx:
// GET /session role, source + tag query editor, dry-run default,
// POST /jobs/pipeline kind=crawl (live crawl needs overseer confirm).

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWidget>

#include "crawl_model.hpp"
#include "../common/query_chips.hpp"
#include "../common/query_desk.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_CRAWL_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_CRAWL_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::crawl {

class CrawlWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CrawlWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload_session();
  // Applies the current form as a draft (offline tests).
  TagQueryDraft current_draft() const;
  void set_draft(const TagQueryDraft& q);
  DashboardRole role() const { return role_; }
  void set_role(DashboardRole role);
  // Preview chips from the query compiler. Locked badges stay even when the
  // payload marks them removable. Offline tests pass a fixture here.
  void set_preview_chips(const std::vector<rp::dashboard::query_chips::ChipView>& chips);
  // Source allowlist block and preview extras (#59). Unknown fields stay as
  // the "unknown" / em-dash lines rather than a guessed number.
  void show_source_status(const std::string& source, const std::string& sources_json);
  void show_preview_metrics(const std::string& preview_json);

 private:
  void build_ui();
  void rebuild_exclude_chips();
  void remove_shown_chip(const rp::dashboard::query_chips::ChipView& chip);

  ApiClient* api_ = nullptr;
  DashboardRole role_ = DashboardRole::Overseer;

  QComboBox* source_box_ = nullptr;
  QLineEdit* include_edit_ = nullptr;
  QLineEdit* exclude_edit_ = nullptr;
  QWidget* exclude_chips_host_ = nullptr;
  std::vector<rp::dashboard::query_chips::ChipView> preview_chips_;
  QLineEdit* rating_edit_ = nullptr;
  QCheckBox* dry_run_box_ = nullptr;
  QLabel* rate_label_ = nullptr;
  QLabel* paid_label_ = nullptr;
  QLabel* pass_label_ = nullptr;
  QLabel* hits_label_ = nullptr;
  QLabel* samples_label_ = nullptr;
  QPushButton* enqueue_btn_ = nullptr;
  QLabel* message_ = nullptr;
  QLabel* error_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
};

#if RP_DASHBOARD_CRAWL_HAS_SCREEN_IFACE
class CrawlScreen : public rp::dashboard::Screen {
 public:
  explicit CrawlScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  CrawlWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::crawl
