#pragma once

// Qt 6 Widgets Search screen (#229): catalog tag search sharing the crawl
// query builder and compile preview. Ports dashboard/src/screens/Search.tsx
// plus components/QueryBuilder.tsx (search mode).

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QNetworkAccessManager>
#include <QPushButton>
#include <QTableWidget>
#include <QTimer>
#include <QWidget>

#include <string>
#include <vector>

#include "search_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_SEARCH_HAS_SCREEN_IFACE 1
#else
#define RP_SEARCH_HAS_SCREEN_IFACE 0
#endif

class QScrollArea;
class QSettings;

namespace rp::dashboard::search {

struct SavedPreset {
  std::string id;
  std::string label;
  TagQueryDraft query;
  std::string source;
};

class SearchWidget : public QWidget {
  Q_OBJECT

 public:
  explicit SearchWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url);
  void reload();  // loads role + presets + triggers a preview

  const TagQueryDraft& query() const { return query_; }
  const std::string& source() const { return source_; }
  const std::vector<SavedPreset>& presets() const { return presets_; }
  std::string role() const { return role_; }
  void reset_layout_state();
  void set_source_and_tags(const QString& source, const QStringList& include_tags,
                           const QStringList& exclude_tags);
  int current_sort_column() const { return sort_column_; }
  Qt::SortOrder current_sort_order() const { return sort_order_; }
  void set_hits_sort(int column, Qt::SortOrder order);
  // Applies a parsed preview without the network. Offline tests use this to
  // prove locked chips render with no remove control.
  void apply_preview(PreviewResponse preview);
  void show_source_status(const std::string& source, const std::string& sources_json);
  void show_preview_metrics(const std::string& preview_json);
  // Catalog graph edges for the current hit. A body that is not ready leaves
  // the stub line in place.
  void show_graph_neighbourhood(const std::string& graph_json);

 signals:
  void preview_refreshed(long long count);
  void search_finished(int hits, long long estimate);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_include_chips();
  void rebuild_exclude_chips();
  void rebuild_effective_panel();
  void rebuild_presets_row();
  void refresh_preview();
  void run_search();
  void schedule_preview();
  void load_presets();
  void save_presets();
  void persist_query_state();
  void restore_query_state();
  void add_tag(bool exclude, const QString& raw);
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok);
  void post_json(const QString& path, const std::string& body,
                 std::function<void(const QByteArray&)> on_ok);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager nam_;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QSettings* settings_ = nullptr;
  TagQueryDraft query_;
  std::string source_ = "danbooru";
  std::string role_ = "overseer";
  PreviewResponse preview_;
  std::vector<SavedPreset> presets_;

  QComboBox* source_combo_ = nullptr;
  QWidget* include_chips_host_ = nullptr;
  QLineEdit* include_edit_ = nullptr;
  QWidget* exclude_chips_host_ = nullptr;
  QLineEdit* exclude_edit_ = nullptr;
  QWidget* presets_host_ = nullptr;
  QLineEdit* preset_label_edit_ = nullptr;
  QLabel* preview_count_label_ = nullptr;
  QLabel* preview_error_label_ = nullptr;
  QLabel* rate_label_ = nullptr;
  QLabel* paid_label_ = nullptr;
  QLabel* pass_label_ = nullptr;
  QLabel* hits_label_ = nullptr;
  QLabel* samples_label_ = nullptr;
  QLabel* graph_label_ = nullptr;
  QPushButton* show_effective_btn_ = nullptr;
  QWidget* effective_panel_ = nullptr;
  QLineEdit* nl_edit_ = nullptr;
  QLabel* estimate_label_ = nullptr;
  QTableWidget* hits_table_ = nullptr;
  QTimer preview_debounce_;
  bool restoring_layout_ = false;
  int sort_column_ = 0;
  Qt::SortOrder sort_order_ = Qt::AscendingOrder;
};

#if RP_SEARCH_HAS_SCREEN_IFACE
class SearchScreen : public rp::dashboard::Screen {
 public:
  explicit SearchScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_layout_reset() override;

 private:
  SearchWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::search
