#pragma once

// Qt 6 Widgets Overview screen (#222): summary stat cards, pipeline health
// checklist, job distribution bars, and quick jumps.

#include <QGridLayout>
#include <QLabel>
#include <QNetworkAccessManager>
#include <QProgressBar>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWidget>

#include <functional>
#include <string>
#include <vector>

#include "overview_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_OVERVIEW_HAS_SCREEN_IFACE 1
#else
#define RP_OVERVIEW_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::overview {

class OverviewWidget : public QWidget {
  Q_OBJECT

 public:
  explicit OverviewWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url, const QString& auth_header = QString());
  void set_navigate_callback(std::function<void(const std::string&)> cb);

  void reload();
  void set_overview_data(const OverviewData& data);
  const OverviewData& data() const { return data_; }
  int quick_jump_count() const { return jump_count_; }
  QString keyboard_hint_text() const;
  QString last_updated_text() const;
  bool is_pending_card_emphasized() const;
  bool is_ready_card_emphasized() const;
  void jump_to(const std::string& uri) { emit_nav(uri); }

 signals:
  void overview_loaded(int total_jobs, int pipeline_steps);
  void navigate_requested(const QString& uri);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void render_data();
  void emit_nav(const std::string& uri);

  QString base_url_ = "http://127.0.0.1:8877";
  QString auth_header_;
  QNetworkAccessManager nam_;
  OverviewData data_;
  std::function<void(const std::string&)> navigate_cb_;

  QLabel* error_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QLabel* last_updated_label_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;

  // Stat card buttons and value labels (8 cards: jobs + library + workflows).
  QPushButton* pending_card_ = nullptr;
  QPushButton* ready_card_ = nullptr;
  QLabel* stat_pending_ = nullptr;
  QLabel* stat_ready_ = nullptr;
  QLabel* stat_kept_ = nullptr;
  QLabel* stat_rejected_ = nullptr;
  QLabel* stat_sets_ = nullptr;
  QLabel* stat_drafts_ = nullptr;
  QLabel* stat_prompts_ = nullptr;
  QLabel* stat_workflows_ = nullptr;
  QLabel* keyboard_hint_ = nullptr;
  QLabel* models_label_ = nullptr;
  int jump_count_ = 0;

  QVBoxLayout* pipeline_layout_ = nullptr;
  QLabel* queue_summary_label_ = nullptr;
  QLabel* assets_summary_label_ = nullptr;
  QProgressBar* bar_kept_ = nullptr;
  QProgressBar* bar_ready_ = nullptr;
  QProgressBar* bar_pending_ = nullptr;
  QProgressBar* bar_rejected_ = nullptr;
};

#if RP_OVERVIEW_HAS_SCREEN_IFACE
class OverviewScreen : public rp::dashboard::Screen {
 public:
  explicit OverviewScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

 private:
  OverviewWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::overview
