#pragma once

// Qt 6 Widgets Library screen (#222): read-only catalog of workflows, prompt
// recipes, style block, pinned custom nodes, and model ledger with on-demand
// SHA-256 verification.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QPushButton>
#include <QTableWidget>
#include <QWidget>

#include <functional>
#include <string>

#include "library_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_LIBRARY_HAS_SCREEN_IFACE 1
#else
#define RP_LIBRARY_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::library {

class LibraryWidget : public QWidget {
  Q_OBJECT

 public:
  explicit LibraryWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url, const QString& auth_header = QString());
  void set_status_callback(std::function<void(const std::string&)> cb);

  void reload();
  void set_catalog(const CatalogData& catalog);
  void set_ledger(const LedgerData& ledger);

  const CatalogData& catalog() const { return catalog_; }
  const LedgerData& ledger() const { return ledger_; }
  void reset_layout_state();
  QString current_search_filter() const;
  bool current_issues_only() const;
  QString current_sort_order() const;
  void set_filters_and_sort(const QString& search, bool issues_only, const QString& sort_order);

 signals:
  void catalog_loaded(int workflows, int prompts);
  void ledger_loaded(int rows);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void refresh_catalog_views();
  void refresh_ledger_view();
  void hash_model_file(const std::string& key);

  QString base_url_ = "http://127.0.0.1:8877";
  QString auth_header_;
  QNetworkAccessManager nam_;
  std::function<void(const std::string&)> status_cb_;

  CatalogData catalog_;
  LedgerData ledger_;
  std::string hashing_key_;

  QLabel* error_label_ = nullptr;
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
  QLabel* stat_workflows_ = nullptr;
  QLabel* stat_prompts_ = nullptr;
  QLabel* stat_nodes_ = nullptr;
  QLabel* stat_models_ = nullptr;

  QLabel* style_pos_ = nullptr;
  QLabel* style_neg_ = nullptr;
  QLabel* style_lora_ = nullptr;

  QLineEdit* search_edit_ = nullptr;
  QCheckBox* issues_only_check_ = nullptr;
  QComboBox* sort_combo_ = nullptr;
  bool restoring_layout_ = false;
  QLabel* workflows_heading_ = nullptr;
  QListWidget* workflows_list_ = nullptr;
  QLabel* prompts_heading_ = nullptr;
  QListWidget* prompts_list_ = nullptr;
  QListWidget* nodes_list_ = nullptr;

  QLabel* models_root_label_ = nullptr;
  QLabel* hash_note_label_ = nullptr;
  QTableWidget* ledger_table_ = nullptr;
};

#if RP_LIBRARY_HAS_SCREEN_IFACE
class LibraryScreen : public rp::dashboard::Screen {
 public:
  explicit LibraryScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  void on_layout_reset() override;

 private:
  LibraryWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::library
