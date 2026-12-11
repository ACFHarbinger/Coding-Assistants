#pragma once

// The memory graph of GET /ca/memory/graph drawn on a QGraphicsScene (plan D3, lane S1).
// Colours come from the dashboard theme the window carries (property "theme_id").
// Click a node to select it; double-click to centre the graph on it; Ctrl+wheel zooms.

#include <QGraphicsView>
#include <QString>

#include "ca_memory_core.hpp"

namespace rp::dashboard::agents {

class MemoryGraphView : public QGraphicsView {
  Q_OBJECT

 public:
  explicit MemoryGraphView(QWidget* parent = nullptr);

  void set_graph(const memory::Graph& graph);
  void clear_graph(const QString& message);
  void set_selected(const QString& memory_id);

  const memory::Graph& graph() const { return graph_; }
  int node_items() const { return node_items_; }
  int edge_items() const { return edge_items_; }
  QString selected() const { return selected_; }
  // The id of the node drawn nearest `scene_pos`, or "" (tests).
  QString node_at(const QPointF& scene_pos) const;
  QPointF node_position(const QString& memory_id) const;

 signals:
  void node_clicked(const QString& memory_id);
  void node_double_clicked(const QString& memory_id);

 protected:
  void changeEvent(QEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseDoubleClickEvent(QMouseEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;

 private:
  void rebuild();
  void fit();
  QString id_at(const QPoint& view_pos) const;

  memory::Graph graph_;
  std::vector<memory::NodePlace> places_;
  QString message_;
  QString selected_;
  int node_items_ = 0;
  int edge_items_ = 0;
  bool user_zoomed_ = false;
};

}  // namespace rp::dashboard::agents
