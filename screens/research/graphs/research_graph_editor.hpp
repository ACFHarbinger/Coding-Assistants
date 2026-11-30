#pragma once

// Research / Graphs: ComfyUI API-format workflow viewer and editor.
//
// QGraphicsScene of the workflow (nodes coloured by category, links as curves
// labelled with the output index), pan/zoom/fit, a form for the selected
// node's literal inputs, live validation and a diff against the opened file.
// Save As never overwrites the opened file and refuses while validation has
// errors. Type information comes from an optional, asynchronous
// GET <COMFYUI_URL or http://127.0.0.1:8188>/object_info; without it the
// editor still works with plain text fields.
//
// Host screens use the factory:
//   QWidget* rp::dashboard::research_graphs::create_research_graph_editor(QWidget* parent);
// CMake target: research_graphs_qt.

#include <QByteArray>
#include <QList>
#include <QPointer>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <memory>

#include "dashboard/screens/research/graphs/research_graphs_core.hpp"

class QAction;
class QGraphicsScene;
class QLabel;
class QListWidget;
class QNetworkAccessManager;
class QNetworkReply;
class QPlainTextEdit;
class QScrollArea;
class QTabWidget;
class QThread;

namespace rp::dashboard::research_graphs {

class GraphCanvasView;
class GraphNodeItem;

class ResearchGraphEditor : public QWidget {
  Q_OBJECT

 public:
  // fetch_object_info=false skips the automatic object_info request at
  // construction (Reload object_info still fetches on demand).
  explicit ResearchGraphEditor(QWidget* parent = nullptr, bool fetch_object_info = true);
  ~ResearchGraphEditor() override;

  bool open_file(const QString& path, QString* error = nullptr);
  // Opens a workflow received over the network (e.g. a run's graphs/<shot>_s<seed>.json
  // from the Research Runs tab). Nothing is on disk yet, so Save As starts in the
  // workflows directory. Invokable so the Research screen can call it without linking.
  Q_INVOKABLE bool open_json(const QByteArray& bytes, const QString& display_name);
  // Writes the edited workflow to `path`. Refuses the opened file itself and
  // any workflow with validation errors.
  bool save_as(const QString& path, QString* error = nullptr);
  // Runs validation, refreshes the Issues tab, returns formatted issues.
  QStringList validate_now();

  void reload_object_info();
  bool set_object_info_json(const QByteArray& json, QString* error = nullptr);
  bool object_info_available() const { return info_available_; }
  QString object_info_base_url() const;

  bool select_node(const QString& id);
  QString selected_node() const { return selected_id_; }
  void fit_to_view();

  bool has_workflow() const { return loaded_; }
  const Workflow& workflow() const { return workflow_; }
  QString opened_path() const { return opened_path_; }
  QStringList change_summary() const;

  QString status_text() const;
  QString object_info_status_text() const;

  void set_workflows_dir(const QString& dir) { workflows_dir_ = dir; }
  QString workflows_dir() const { return workflows_dir_; }

  QGraphicsScene* scene() const { return scene_; }
  QWidget* form_widget() const;

 signals:
  void workflow_loaded(const QString& path);
  void workflow_changed();
  void workflow_saved(const QString& path);
  void object_info_changed(bool available);

 private:
  void build_ui();
  void rebuild_scene();
  void rebuild_form();
  void refresh_after_edit(const QString& node_id);
  void refresh_issues();
  void refresh_changes();
  void set_status(const QString& text, bool error = false);
  void set_info_status(const QString& text);
  bool commit_literal(const QString& node_id, const QString& input, const QString& text);
  void apply_object_info(std::shared_ptr<ObjectInfo> info, const QString& source);
  void set_offline(const QString& reason);
  void on_open();
  void on_save_as();
  void on_selection_changed();
  QString default_workflows_dir() const;

  Workflow workflow_;
  ObjectInfo info_;
  bool info_available_ = false;
  bool loaded_ = false;
  QString opened_path_;
  QString selected_id_;
  QString workflows_dir_;
  std::vector<Issue> issues_;

  QGraphicsScene* scene_ = nullptr;
  GraphCanvasView* view_ = nullptr;
  QScrollArea* form_scroll_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  QListWidget* issues_list_ = nullptr;
  QListWidget* changes_list_ = nullptr;
  QLabel* file_label_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* info_label_ = nullptr;
  QAction* save_action_ = nullptr;
  QList<GraphNodeItem*> node_items_;

  QNetworkAccessManager* nam_ = nullptr;
  QPointer<QNetworkReply> reply_;
  QList<QThread*> workers_;
  int info_generation_ = 0;
  bool rebuilding_form_ = false;
};

QWidget* create_research_graph_editor(QWidget* parent);

}  // namespace rp::dashboard::research_graphs
