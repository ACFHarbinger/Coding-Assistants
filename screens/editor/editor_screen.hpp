#pragma once

// Qt 6 Widgets Editor screen (#230), ported from dashboard/src/screens/Editor.tsx:
// review-job / curation-set pickers, crop + rotate form with aspect presets,
// preview image, apply / undo via the set or job edit routes.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>

#include <vector>

#include "editor_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_EDITOR_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_EDITOR_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::editor {

class EditorWidget : public QWidget {
  Q_OBJECT

 public:
  explicit EditorWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload_lists();
  void set_jobs(const std::vector<Job>& jobs);
  void set_sets(const std::vector<ArtSet>& sets);
  void set_set_detail(const ArtSetDetail& detail);
  // The crop form as a payload (offline tests).
  json_lite::Value current_payload() const;
  void set_crop_fields(const Crop& c);
  // Slug of the selected curation set ("" for "None"/out of range). The combo
  // shows display names; every /sets/<key> route keys by slug (#256).
  std::string current_set_id() const;

 private:
  void build_ui();
  void apply_edit();
  void undo();

  ApiClient* api_ = nullptr;
  std::vector<Job> jobs_;
  std::vector<ArtSet> sets_;
  ArtSetDetail detail_;

  QComboBox* job_box_ = nullptr;
  QComboBox* set_box_ = nullptr;
  QTableWidget* images_table_ = nullptr;
  QLineEdit* image_name_edit_ = nullptr;
  QLineEdit* x_edit_ = nullptr;
  QLineEdit* y_edit_ = nullptr;
  QLineEdit* w_edit_ = nullptr;
  QLineEdit* h_edit_ = nullptr;
  QLineEdit* rotate_edit_ = nullptr;
  QLabel* preview_label_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* error_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
};

#if RP_DASHBOARD_EDITOR_HAS_SCREEN_IFACE
class EditorScreen : public rp::dashboard::Screen {
 public:
  explicit EditorScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  EditorWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::editor
