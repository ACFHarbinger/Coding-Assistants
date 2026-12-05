#pragma once

// CPU-only QPainter §7 relationship graph for the Lore Atlas (#265, lane D).
// Zero OpenGL, zero markdown parsing. Built from /lore/index graph nodes/edges.

#include <QPointF>
#include <QString>
#include <QWidget>

#include <string>
#include <unordered_set>
#include <vector>

#include "atlas_graph_model.hpp"
#include "atlas_graph_path.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

class QLabel;

namespace rp::dashboard::atlas_graph {

class AtlasGraphWidget : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasGraphWidget(QWidget* parent = nullptr);
  ~AtlasGraphWidget() override = default;

  bool set_index_json(const std::string& json_text, std::string* error_out = nullptr);
  void set_index(const rp::dashboard::atlas_shell::AtlasIndex* idx);
  const rp::dashboard::atlas_shell::AtlasIndex& index() const { return owned_index_; }

  void set_filters(const QString& query, bool undecided_only, bool show_mechanics);
  void set_search_query(const QString& query);
  void set_undecided_only(bool enabled);
  void set_show_mechanics(bool enabled);

  void set_selected_entity(const QString& id);
  QString selected_entity() const { return selected_id_; }

  // Shortest-path overlay (#313): highlights path nodes/edges and dims non-path items.
  void set_highlighted_paths(const PathFindResult& result);
  void clear_highlighted_paths();
  bool has_highlighted_paths() const { return path_result_.active(); }
  const PathFindResult& highlighted_paths() const { return path_result_; }
  int highlighted_node_count() const { return static_cast<int>(path_node_ids_.size()); }
  int highlighted_edge_count() const { return static_cast<int>(path_edge_ids_.size()); }

  void fit_to_window();
  void zoom_in();
  void zoom_out();
  void set_zoom(double target);
  double zoom() const { return zoom_; }
  QPointF pan() const { return pan_; }
  QString zoom_readout() const;
  QString hover_name() const;

  int visible_node_count() const { return static_cast<int>(view_.visible_nodes.size()); }
  int visible_edge_count() const { return static_cast<int>(view_.visible_edges.size()); }
  int layout_node_count() const { return static_cast<int>(layout_.nodes.size()); }
  int layout_edge_count() const { return static_cast<int>(layout_.edges.size()); }
  const GraphLayout& layout() const { return layout_; }
  const GraphView& view() const { return view_; }
  const std::vector<EdgeLabelPlacement>& edge_labels() const { return labels_; }

 signals:
  void entity_clicked(const QString& entity_id);
  void edge_clicked(const QString& edge_key);

 protected:
  void paintEvent(QPaintEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;
  void showEvent(QShowEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;
  void leaveEvent(QEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;

 private:
  void rebuild_layout();
  void rebuild_view();
  void rebuild_labels();
  void update_summary_banner();
  void update_readouts();
  void pan_by_pixels(double dx, double dy);
  bool is_path_edge(const GraphLayoutEdge& e) const;
  bool is_path_node(const GraphLayoutNode& n) const;
  QPointF world_to_view(QPointF world) const;
  QPointF view_to_world(QPointF view) const;
  void apply_zoom_at(QPointF view_pos, double new_zoom);
  void paint_edge(class QPainter& p, const GraphLayoutEdge& e, bool selected, bool hovered,
                  bool highlighted, bool dimmed) const;
  void paint_node(class QPainter& p, const GraphLayoutNode& n, bool selected, bool hovered,
                  bool highlighted, bool dimmed, const QString& endpoint_badge) const;
  void paint_label(class QPainter& p, const QString& text, QPointF centre, double box_w,
                   const QColor& color, bool emphasised, bool highlighted, bool dimmed) const;

  rp::dashboard::atlas_shell::AtlasIndex owned_index_;
  const rp::dashboard::atlas_shell::AtlasIndex* index_ = nullptr;
  GraphLayout layout_;
  GraphView view_;
  std::vector<EdgeLabelPlacement> labels_;
  GraphFilter filter_;
  QString selected_id_;
  int hovered_node_ = -1;
  int hovered_edge_ = -1;

  PathFindResult path_result_;
  std::unordered_set<std::string> path_node_ids_;
  std::unordered_set<std::string> path_edge_ids_;

  double zoom_ = 1.0;
  QPointF pan_{0.0, 0.0};
  bool fitted_once_ = false;
  bool user_view_ = false;  // the user panned or zoomed: stop auto-fitting
  bool panning_ = false;
  QPoint last_mouse_;

  QLabel* summary_ = nullptr;
  QLabel* zoom_readout_ = nullptr;
  QLabel* hover_readout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_graph
