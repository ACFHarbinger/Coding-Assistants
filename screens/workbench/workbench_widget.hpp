#pragma once

// Qt 6 Widgets ML/Optimization Workbench Graph Builder screen (L3 + Lane 22).
// Provides ML-Model mode and Solver mode, L0 (`rp-component@1`) catalog & graph
// validation with actionable hints, undo/redo, multi-select copy/paste,
// sub-graph grouping, graph save/load, L2 config export, and run-from-canvas
// (dry-run by default) with live per-node status.

#include <QString>
#include <QWidget>

#include <functional>
#include <map>
#include <string>
#include <vector>

#include "dashboard/screens/workbench/workbench_graph.hpp"
#include "dashboard/screens/workbench/workbench_spec.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_WORKBENCH_HAS_SCREEN_IFACE 1
#else
#define RP_WORKBENCH_HAS_SCREEN_IFACE 0
#endif

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPlainTextEdit;
class QPushButton;
class QScrollArea;
class QSplitter;
class QTabWidget;
class QTimer;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::workbench {

class WorkbenchCanvas;

class WorkbenchWidget : public QWidget {
  Q_OBJECT

 public:
  explicit WorkbenchWidget(QWidget* parent = nullptr);

  void set_status_callback(std::function<void(const std::string&)> cb);
  void set_api_client(rp::dashboard::ApiClient* api);

  WorkbenchMode mode() const { return graph_.mode; }
  void set_mode(WorkbenchMode mode, bool load_starter = true);
  void load_starter_graph(WorkbenchMode mode);

  bool load_catalog_file(const QString& path, QString* error = nullptr);
  bool open_graph_file(const QString& path, QString* error = nullptr);
  bool save_graph_file(const QString& path, QString* error = nullptr);
  bool export_l2_file(const QString& path, QString* error = nullptr);

  std::string add_component_node(const std::string& component_id);
  bool connect_nodes(const std::string& from_node, const std::string& from_port,
                     const std::string& to_node, const std::string& to_port,
                     QString* error = nullptr);
  void select_nodes(const std::vector<std::string>& node_ids);
  void delete_selected();

  // Undo / redo.
  bool undo();
  bool redo();
  bool can_undo() const { return history_.can_undo(); }
  bool can_redo() const { return history_.can_redo(); }

  // Multi-select copy / paste.
  bool copy_selected();
  std::vector<std::string> paste_from_clipboard();

  // Sub-graph grouping.
  std::string group_selected(const std::string& label = "");
  bool ungroup_selected();

  // Run straight from canvas (dry-run by default) with live per-node status.
  bool is_dry_run_default() const;
  void set_dry_run(bool dry_run);
  bool run_graph(QString* error = nullptr);
  void stop_run();
  NodeRunState node_run_state(const std::string& node_id) const;
  QString run_log_text() const;

  void auto_layout_graph();
  void fit_canvas();
  void reset_layout_state();

  const std::vector<ValidationIssue>& validate_now();
  bool has_validation_errors() const { return has_errors(issues_); }

  const WorkbenchGraph& graph() const { return graph_; }
  const ComponentCatalog& catalog() const { return catalog_; }
  QString export_preview_text() const;
  QString status_text() const;

 private:
  void build_ui();
  void rebuild_palette();
  void rebuild_inspector();
  void refresh_validation_and_preview();
  void refresh_history_buttons();
  void push_undo_snapshot(const std::string& label);
  void set_status(const QString& msg, bool is_error = false);
  void poll_active_run();
  void apply_run_status(const std::string& run_status, const std::vector<std::string>& log_lines);

  void on_mode_combo_changed(int index);
  void on_load_catalog_clicked();
  void on_open_graph_clicked();
  void on_save_graph_clicked();
  void on_export_l2_clicked();

  ComponentCatalog catalog_;
  WorkbenchGraph graph_;
  WorkbenchHistory history_;
  GraphClipboard clipboard_;
  std::vector<ValidationIssue> issues_;
  std::string selected_node_id_;
  std::function<void(const std::string&)> status_cb_;
  rp::dashboard::ApiClient* api_ = nullptr;

  bool drag_snapshot_armed_ = true;
  QString active_run_id_;
  std::vector<std::string> active_log_lines_;
  QTimer* poll_timer_ = nullptr;

  QComboBox* mode_combo_ = nullptr;
  QLineEdit* run_name_edit_ = nullptr;
  QLineEdit* palette_search_ = nullptr;
  QListWidget* palette_list_ = nullptr;
  QPushButton* undo_btn_ = nullptr;
  QPushButton* redo_btn_ = nullptr;
  QPushButton* export_btn_ = nullptr;
  QCheckBox* dry_run_cb_ = nullptr;
  QPushButton* run_btn_ = nullptr;
  QPushButton* stop_btn_ = nullptr;
  QSplitter* main_splitter_ = nullptr;
  WorkbenchCanvas* canvas_ = nullptr;

  QTabWidget* right_tabs_ = nullptr;
  QScrollArea* param_scroll_ = nullptr;
  QWidget* param_container_ = nullptr;
  QLabel* node_header_label_ = nullptr;
  QListWidget* issues_list_ = nullptr;
  QPlainTextEdit* export_preview_ = nullptr;
  QPlainTextEdit* run_log_view_ = nullptr;
  QLabel* status_label_ = nullptr;
};

#if RP_WORKBENCH_HAS_SCREEN_IFACE
class WorkbenchScreen : public rp::dashboard::Screen {
 public:
  explicit WorkbenchScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override;
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;
  void on_layout_reset() override;

  WorkbenchWidget* workbench_widget() const { return widget_; }

 private:
  WorkbenchWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::workbench
