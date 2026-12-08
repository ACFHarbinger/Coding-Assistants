#pragma once

// The painted charts of the Cast screen.

#include <QColor>
#include <QStringList>

#include <optional>
#include <vector>

#include "dashboard/screens/cast/cast_chart.hpp"

namespace rp::dashboard::cast {

// Colour swatches (and shapes in the map) that name the categories.
class Legend : public QWidget {
  Q_OBJECT

 public:
  explicit Legend(QWidget* parent = nullptr);
  // `order` fixes each category's slot; only the `present` ones are listed.
  void set_categories(const QStringList& order, const QStringList& present);
  QStringList present() const { return present_; }
  QSize sizeHint() const override;
  QSize minimumSizeHint() const override { return sizeHint(); }

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  QStringList order_;
  QStringList present_;
};

// Category marker shared by the legend, the map and the pairing graph.
void draw_marker(QPainter& painter, const QPointF& centre, double radius, int slot,
                 const QColor& fill, const QColor& ring);

struct BarSegment {
  int slot = 0;  // category slot
  int count = 0;
};

struct Bar {
  QString label;
  std::vector<BarSegment> segments;  // stacked mode
  double value = 0.0;                // share and change modes
  QString value_text;
  QString tip;
  QStringList ids;
  QColor swatch;  // invalid: none
};

class BarChart : public Chart {
  Q_OBJECT

 public:
  enum class Mode { Stacked, Share, Change };

  explicit BarChart(QWidget* parent = nullptr);
  void set_bars(std::vector<Bar> bars, Mode mode);
  const std::vector<Bar>& bars() const { return bars_; }
  QSize sizeHint() const override;

 protected:
  std::vector<Mark> layout_marks() const override;
  void paint_chart(QPainter& painter, const Colors& colors) override;

 private:
  int row_height() const;
  int label_width() const;
  int value_width() const;

  std::vector<Bar> bars_;
  Mode mode_ = Mode::Stacked;
};

struct Dot {
  QString id;
  QString label;
  int slot = 0;
  double x = 0.0;
  double y = 0.0;
  QString tip;
};

struct Link {
  QString a;
  QString b;
};

// Cast map: similar characters land close together. Links join flagged look-alikes.
class ScatterChart : public Chart {
  Q_OBJECT

 public:
  explicit ScatterChart(QWidget* parent = nullptr);
  void set_dots(std::vector<Dot> dots, std::vector<Link> links);
  const std::vector<Dot>& dots() const { return dots_; }

 protected:
  std::vector<Mark> layout_marks() const override;
  void paint_chart(QPainter& painter, const Colors& colors) override;

 private:
  QPointF place(const Dot& dot) const;

  std::vector<Dot> dots_;
  std::vector<Link> links_;
};

struct GraphNode {
  QString id;
  QString label;
  int slot = 0;
};

struct GraphEdge {
  QString a;
  QString b;
  QString tip;
  bool one_sided = false;
};

// Pairing graph: paired characters on a ring, partners next to each other.
class GraphChart : public Chart {
  Q_OBJECT

 public:
  explicit GraphChart(QWidget* parent = nullptr);
  void set_graph(std::vector<GraphNode> nodes, std::vector<GraphEdge> edges);
  const std::vector<GraphNode>& nodes() const { return nodes_; }
  int label_room() const;  // width given to a name beside the ring

 protected:
  std::vector<Mark> layout_marks() const override;
  void paint_chart(QPainter& painter, const Colors& colors) override;

 private:
  QPointF place(int node) const;
  int node_index(const QString& id) const;

  std::vector<GraphNode> nodes_;  // ring order
  std::vector<GraphEdge> edges_;
};

// Similarity matrix, rows and columns in cluster order.
class MatrixChart : public Chart {
  Q_OBJECT

 public:
  explicit MatrixChart(QWidget* parent = nullptr);
  void set_matrix(const QStringList& ids, const QStringList& labels,
                  const std::vector<std::vector<std::optional<double>>>& matrix,
                  const QStringList& order);
  const QStringList& ordered_ids() const { return ids_; }
  double top_score() const { return top_; }  // the highest score, which gets full colour
  int label_width() const;                   // room for the widest name, even in bold
  QSize sizeHint() const override;
  QSize minimumSizeHint() const override;

 protected:
  std::vector<Mark> layout_marks() const override;
  void paint_chart(QPainter& painter, const Colors& colors) override;
  int step_mark(int from, int key) const override;

 private:
  double cell_size() const;

  QStringList ids_;
  QStringList labels_;
  std::vector<std::vector<std::optional<double>>> matrix_;
  double top_ = 0.0;
};

// The fill of a matrix cell. The ramp runs up to `top`, and its low end stays clear of
// the background so that a compared pair never looks like an empty cell.
QColor matrix_color(const Colors& colors, double score, double top);

// Colour scale of the similarity matrix.
class MatrixKey : public QWidget {
  Q_OBJECT

 public:
  explicit MatrixKey(QWidget* parent = nullptr);
  void set_top(double top);
  QString text() const;  // what the scale says
  QSize sizeHint() const override;
  QSize minimumSizeHint() const override { return sizeHint(); }

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  double top_ = 0.0;
};

}  // namespace rp::dashboard::cast
