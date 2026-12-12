#pragma once

// Qt 6 "Memory" screen (id "ca-memory", lane S1): list and search (plain, semantic, hybrid)
// on the left; detail, links and the memory graph on the right. Replaces the Memory tab of
// the Tauri Chat & Memory view. Routes: GET /ca/memory, /ca/memory/search{,/semantic,/hybrid},
// /ca/memory/{id}/links, /ca/memory/graph; POST /ca/memory/links, /ca/memory/{id}/stale,
// /ca/memory/{id}/promote; DELETE /ca/memory/{id}, /ca/memory/links/{id}.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QTabWidget>
#include <QTreeWidget>
#include <QWidget>

#include <vector>

#include "ca_memory_core.hpp"
#include "core/screen.h"
#include "memory_graph_view.hpp"
#include "net/api_link.hpp"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard::agents {

class CaMemoryWidget : public QWidget {
  Q_OBJECT

 public:
  enum Tab { kDetailTab = 0, kLinksTab = 1, kGraphTab = 2 };

  explicit CaMemoryWidget(QWidget* parent = nullptr);

  // With no shared client (tests), the widget makes no requests until one is set.
  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // the list, or the current search
  void select_memory(const QString& memory_id);  // detail + links + graph
  void load_graph();
  void show_tab(Tab tab);

  // Replies fed straight in (tests and the request callbacks).
  void show_results(const std::vector<memory::Memory>& results);
  void show_links(const QString& memory_id, const std::vector<memory::Link>& links);
  void show_graph(const memory::Graph& graph);
  void show_error(const QString& text);

  memory::Filters filters() const;
  memory::SearchMode search_mode() const;
  const std::vector<memory::Memory>& results() const { return results_; }
  QString current_id() const { return current_id_; }

  // Introspection for the offscreen GUI smoke test.
  QLineEdit* search_edit() const { return search_edit_; }
  QComboBox* mode_box() const { return mode_box_; }
  QComboBox* tier_box() const { return tier_box_; }
  QComboBox* scope_box() const { return scope_box_; }
  QCheckBox* stale_check() const { return stale_check_; }
  QTreeWidget* result_tree() const { return result_tree_; }
  QTabWidget* tabs() const { return tabs_; }
  QLabel* detail_title() const { return detail_title_; }
  QPlainTextEdit* detail_body() const { return detail_body_; }
  QTreeWidget* detail_fields() const { return detail_fields_; }
  QPushButton* stale_button() const { return stale_btn_; }
  QPushButton* promote_button() const { return promote_btn_; }
  QPushButton* delete_button() const { return delete_btn_; }
  QTreeWidget* link_tree() const { return link_tree_; }
  QLineEdit* link_target_edit() const { return link_target_edit_; }
  QPushButton* link_button() const { return link_btn_; }
  QPushButton* unlink_button() const { return unlink_btn_; }
  QSpinBox* depth_spin() const { return depth_spin_; }
  QLabel* graph_summary() const { return graph_summary_; }
  MemoryGraphView* graph_view() const { return graph_view_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 private:
  void build_ui();
  QWidget* build_detail_tab();
  QWidget* build_links_tab();
  QWidget* build_graph_tab();
  void show_detail(const memory::Memory* found);
  void load_links();
  void action(const QByteArray& verb, const QString& path, const QByteArray& body, const QString& done);
  const memory::Memory* find(const QString& memory_id) const;
  bool online();

  rp::dashboard::ApiLink link_;
  bool api_set_ = false;
  std::vector<memory::Memory> results_;
  std::vector<memory::Memory> graph_nodes_;  // memories known only from the graph reply
  std::vector<memory::Link> links_;
  QString current_id_;
  int search_serial_ = 0;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QComboBox* mode_box_ = nullptr;
  QComboBox* tier_box_ = nullptr;
  QComboBox* scope_box_ = nullptr;
  QCheckBox* stale_check_ = nullptr;
  QPushButton* search_btn_ = nullptr;
  QLabel* result_count_ = nullptr;
  QTreeWidget* result_tree_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  QLabel* detail_title_ = nullptr;
  QTreeWidget* detail_fields_ = nullptr;
  QPlainTextEdit* detail_body_ = nullptr;
  QPushButton* stale_btn_ = nullptr;
  QComboBox* promote_box_ = nullptr;
  QPushButton* promote_btn_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QTreeWidget* link_tree_ = nullptr;
  QLineEdit* link_target_edit_ = nullptr;
  QLineEdit* link_relation_edit_ = nullptr;
  QPushButton* link_btn_ = nullptr;
  QPushButton* unlink_btn_ = nullptr;
  QSpinBox* depth_spin_ = nullptr;
  QPushButton* graph_reload_btn_ = nullptr;
  QLabel* graph_summary_ = nullptr;
  MemoryGraphView* graph_view_ = nullptr;
};

class CaMemoryScreen : public rp::dashboard::Screen {
 public:
  explicit CaMemoryScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: query=<text>, mode=plain|semantic|hybrid, memory=<id>, view=detail|links|graph,
  // depth=1..3.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaMemoryWidget* memory_widget() const { return widget_; }

 private:
  CaMemoryWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::agents
