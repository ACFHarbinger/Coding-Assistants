#pragma once

// Interactive Qt 6 QGraphicsView node-editor canvas for L3 + Lane 22.
// Supports ML-Model mode (typed tensor ports), Solver mode (composition links),
// multi-select, sub-graph group frames, live per-node run status badges, and
// drag-to-wire bezier edges.

#include <QGraphicsPathItem>
#include <QGraphicsRectItem>
#include <QGraphicsView>
#include <QMap>
#include <QString>

#include <map>
#include <string>
#include <vector>

#include "dashboard/screens/workbench/workbench_graph.hpp"

class QGraphicsScene;

namespace rp::dashboard::workbench {

class WorkbenchNodeItem;

class WorkbenchCanvas : public QGraphicsView {
  Q_OBJECT

 public:
  explicit WorkbenchCanvas(QWidget* parent = nullptr);
  ~WorkbenchCanvas() override;

  void set_graph(const WorkbenchGraph* graph, const ComponentCatalog* catalog);
  void rebuild();
  void select_node(const std::string& node_id);
  void select_nodes(const std::vector<std::string>& node_ids);
  void focus_node(const std::string& node_id);
  void fit_all();

  void set_node_statuses(const std::map<std::string, NodeRunState>& statuses);
  void clear_node_statuses();
  NodeRunState node_status(const std::string& node_id) const;

  std::string selected_node_id() const;
  std::vector<std::string> selected_node_ids() const;
  std::string selected_edge_id() const;
  std::string selected_group_id() const;

  void begin_wire_drag(const std::string& from_node_id, const std::string& from_port_name,
                       const QPointF& scene_pos);
  void update_wire_drag(const QPointF& scene_pos);
  void finish_wire_drag(const QPointF& scene_pos);

 signals:
  void node_selected(const QString& node_id);
  void selection_changed_count(int node_count);
  void edge_selected(const QString& edge_id);
  void node_drag_started();
  void node_moved(const QString& node_id, double x, double y);
  void edge_requested(const QString& from_node, const QString& from_port, const QString& to_node,
                      const QString& to_port);
  void delete_requested();
  void copy_requested();
  void paste_requested();
  void undo_requested();
  void redo_requested();
  void group_requested();
  void ungroup_requested();

 protected:
  void wheelEvent(QWheelEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;

 private:
  void update_all_edges();
  void update_all_groups();
  void on_scene_selection_changed();

  QGraphicsScene* scene_ = nullptr;
  const WorkbenchGraph* graph_ = nullptr;
  const ComponentCatalog* catalog_ = nullptr;
  QMap<QString, WorkbenchNodeItem*> node_items_;
  QMap<QString, QGraphicsPathItem*> edge_items_;
  QMap<QString, QGraphicsRectItem*> group_items_;
  std::map<std::string, NodeRunState> node_statuses_;

  bool wiring_ = false;
  std::string wire_from_node_;
  std::string wire_from_port_;
  QPointF wire_start_pos_;
  QGraphicsPathItem* preview_path_ = nullptr;
  bool rebuilding_ = false;
};

}  // namespace rp::dashboard::workbench
