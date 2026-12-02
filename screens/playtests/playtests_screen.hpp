#pragma once

// Qt 6 Widgets Playtests screen: session list + detail (metadata, notes, scores,
// media, telemetry) and a compare view, backed by the /playtests control API.

#include <QWidget>

#include <string>

#include "dashboard/core/screen.h"
#include "playtests_model.hpp"

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QPlainTextEdit;
class QPushButton;
class QSlider;
class QTabWidget;
class QTableWidget;
class QTextBrowser;

namespace rp::dashboard {
class ApiClient;
}
namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::playtests {

class CompareView;
class MediaPanel;
class TelemetryPanel;

class PlaytestsWidget : public QWidget {
  Q_OBJECT
 public:
  explicit PlaytestsWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void reload_list();
  void open_session(const std::string& id);
  void set_session_rows(const SessionList& list);
  void show_session(const Session& s);
  // Reads the form back into a Session (starting from the loaded one).
  Session collect_session() const;
  void save_session();
  bool dirty() const { return dirty_; }
  const std::string& current_id() const { return current_id_; }
  int row_count() const;
  MediaPanel* media_panel() const { return media_; }
  TelemetryPanel* telemetry_panel() const { return telemetry_; }
  CompareView* compare_view() const { return compare_; }

 private:
  void build_ui();
  QWidget* build_list_pane();
  QWidget* build_detail_pane();
  void new_session();
  void delete_session();
  void reload_current();
  bool confirm_leave();
  void set_detail_enabled(bool on);
  void mark_dirty();
  void add_custom_row(const CustomScore& c);
  void update_score_label(int i);
  void render_preview();
  ListFilter current_filter() const;

  rp::dashboard::ApiClient* api_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_ = nullptr;
  SessionList list_;
  Session session_;
  std::string current_id_;
  bool dirty_ = false;
  bool loading_form_ = false;
  int list_gen_ = 0;
  int session_gen_ = 0;

  // list pane
  QLineEdit* f_build_ = nullptr;
  QLineEdit* f_proto_ = nullptr;
  QLineEdit* f_tester_ = nullptr;
  QComboBox* f_status_ = nullptr;
  QComboBox* f_sort_ = nullptr;
  QComboBox* f_order_ = nullptr;
  QTableWidget* table_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QLabel* count_label_ = nullptr;

  // detail pane
  QTabWidget* detail_tabs_ = nullptr;
  QLineEdit* commit_ = nullptr;
  QLineEdit* version_ = nullptr;
  QComboBox* platform_ = nullptr;
  QLineEdit* tester_ = nullptr;
  QLineEdit* prototype_ = nullptr;
  QLineEdit* duration_ = nullptr;
  QComboBox* status_box_ = nullptr;
  QLabel* meta_info_ = nullptr;
  QPlainTextEdit* notes_ = nullptr;
  QTextBrowser* preview_ = nullptr;
  QSlider* sliders_[kScoreCount] = {};
  QCheckBox* unset_[kScoreCount] = {};
  QLabel* score_labels_[kScoreCount] = {};
  QTableWidget* custom_table_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QLabel* save_msg_ = nullptr;
  MediaPanel* media_ = nullptr;
  TelemetryPanel* telemetry_ = nullptr;
  CompareView* compare_ = nullptr;
  QTabWidget* main_tabs_ = nullptr;
};

class PlaytestsScreen : public rp::dashboard::Screen {
 public:
  explicit PlaytestsScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

  PlaytestsWidget* playtests_widget() const { return widget_; }

 private:
  PlaytestsWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::playtests
