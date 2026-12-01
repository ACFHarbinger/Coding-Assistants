#pragma once

// Interactive Qt 6 QGraphicsView node-editor canvas for L3 (Graph Builder).
// Supports both ML-Model mode (typed tensor ports on left/right edges) and
// Solver mode (factory-level composition links, no tensor ports per L0).

#include <QGraphicsPathItem>
#include <QGraphicsView>
#include <QMap>
#include <QString>

#include <string>

#include "dashboard/screens/workbench/workbench_graph.hpp"

class QGraphicsScene;

namespace rp::dashboard::workbench {

class WorkbenchNodeItem;

class WorkbenchCanvas : public QGraphicsView {
  Q_OBJECT

 public:
  explicit WorkbenchCanvas(QWidget* parent = nullptr);

  void set_graph(const WorkbenchGraph* graph, const ComponentCatalog* catalog);
  void rebuild();
  void select_node(const std::string& node_id);
  void focus_node(const std::string& node_id);
  void fit_all();

  std::string selected_node_id() const;
  std::string selected_edge_id() const;

  void begin_wire_drag(const std::string& from_node_id, const std::string& from_port_name,
                       const QPointF& scene_pos);
  void update_wire_drag(const QPointF& scene_pos);
  void finish_wire_drag(const QPointF& scene_pos);

 signals:
  void node_selected(const QString& node_id);
  void edge_selected(const QString& edge_id);
  void node_moved(const QString& node_id, double x, double y);
  void edge_requested(const QString& from_node, const QString& from_port, const QString& to_node,
                      const QString& to_port);
  void delete_requested();

 protected:
  void wheelEvent(QWheelEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;

 private:
  void update_all_edges();
  void on_scene_selection_changed();

  QGraphicsScene* scene_ = nullptr;
  const WorkbenchGraph* graph_ = nullptr;
  const ComponentCatalog* catalog_ = nullptr;
  QMap<QString, WorkbenchNodeItem*> node_items_;
  QMap<QString, QGraphicsPathItem*> edge_items_;

  bool wiring_ = false;
  std::string wire_from_node_;
  std::string wire_from_port_;
  QPointF wire_start_pos_;
  QGraphicsPathItem* preview_path_ = nullptr;
  bool rebuilding_ = false;
};

}  // namespace rp::dashboard::workbench
