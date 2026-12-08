// The cast map, the pairing graph and the category legend: everything drawn with markers.

#include "dashboard/screens/cast/cast_charts.hpp"

#include <QPainter>
#include <QPainterPath>
#include <QSet>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::cast {
namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kRadius = 6.0;

QPolygonF polygon(const QPointF& c, double r, int corners, double start) {
  QPolygonF out;
  for (int i = 0; i < corners; ++i) {
    const double a = start + 2 * kPi * i / corners;
    out << c + QPointF(r * std::cos(a), r * std::sin(a));
  }
  return out;
}

// Puts a label beside its marker where it does not cover an earlier one.
bool place_label(const QPointF& at, const QSizeF& size, const QRectF& bounds,
                 std::vector<QRectF>* taken, bool required, QRectF* out) {
  const QPointF offsets[] = {{kRadius + 4, -size.height() / 2},
                             {-kRadius - 4 - size.width(), -size.height() / 2},
                             {-size.width() / 2, -kRadius - 3 - size.height()},
                             {-size.width() / 2, kRadius + 3}};
  for (const QPointF& offset : offsets) {
    const QRectF r(at + offset, size);
    const bool free = std::none_of(taken->begin(), taken->end(),
                                   [&r](const QRectF& t) { return t.intersects(r); });
    if (free && bounds.contains(r)) {
      taken->push_back(r);
      *out = r;
      return true;
    }
  }
  if (!required) return false;
  *out = QRectF(at + offsets[at.x() + size.width() + kRadius + 4 > bounds.right() ? 1 : 0], size);
  taken->push_back(*out);
  return true;
}

}  // namespace

void draw_marker(QPainter& painter, const QPointF& c, double r, int slot, const QColor& fill,
                 const QColor& ring) {
  painter.setPen(QPen(ring, 2));
  painter.setBrush(fill);
  switch (slot) {
    case 1:
      painter.drawRect(QRectF(c.x() - r * 0.85, c.y() - r * 0.85, r * 1.7, r * 1.7));
      break;
    case 2:
      painter.drawPolygon(polygon(c, r * 1.2, 4, -kPi / 2));
      break;
    case 3:
      painter.drawPolygon(polygon(c, r * 1.25, 3, -kPi / 2));
      break;
    case 4:
      painter.drawPolygon(polygon(c, r * 1.25, 3, kPi / 2));
      break;
    case 5:
      painter.drawPolygon(polygon(c, r * 1.1, 6, 0));
      break;
    default:
      painter.drawEllipse(c, r, r);
  }
}

Legend::Legend(QWidget* parent) : QWidget(parent) {
  setSizePolicy(QSizePolicy::Fixed, QSizePolicy::Fixed);
  setAccessibleName(QStringLiteral("Category legend"));
}

void Legend::set_categories(const QStringList& order, const QStringList& present) {
  order_ = order;
  present_.clear();
  for (const QString& name : order) {
    if (present.contains(name)) present_ << name;
  }
  setAccessibleDescription(present_.join(QStringLiteral(", ")));
  updateGeometry();
  update();
}

QSize Legend::sizeHint() const {
  int width = 0;
  for (const QString& name : present_) width += fontMetrics().horizontalAdvance(name) + 30;
  return {width, std::max(18, fontMetrics().height() + 2)};
}

void Legend::paintEvent(QPaintEvent*) {
  const Colors colors = theme_colors(this);
  QPainter painter(this);
  painter.setRenderHint(QPainter::Antialiasing);
  double x = 0;
  for (const QString& name : present_) {
    const int slot = static_cast<int>(order_.indexOf(name));
    draw_marker(painter, QPointF(x + 7, height() / 2.0), 5, slot, series_color(colors, slot),
                colors.bg);
    painter.setPen(colors.muted);
    const int w = fontMetrics().horizontalAdvance(name);
    painter.drawText(QRectF(x + 16, 0, w + 2, height()), Qt::AlignVCenter, name);
    x += w + 30;
  }
}

ScatterChart::ScatterChart(QWidget* parent) : Chart(parent) { setMinimumSize(300, 260); }

void ScatterChart::set_dots(std::vector<Dot> dots, std::vector<Link> links) {
  dots_ = std::move(dots);
  links_ = std::move(links);
  invalidate();
}

QPointF ScatterChart::place(const Dot& dot) const {
  double min_x = 0, max_x = 0, min_y = 0, max_y = 0;
  for (const Dot& d : dots_) {
    min_x = std::min(min_x, d.x);
    max_x = std::max(max_x, d.x);
    min_y = std::min(min_y, d.y);
    max_y = std::max(max_y, d.y);
  }
  // One scale for both axes, so that distance on screen means difference in looks.
  const double pad = 34;
  const double scale = std::min((width() - 2 * pad) / std::max(1e-6, max_x - min_x),
                                (height() - 2 * pad) / std::max(1e-6, max_y - min_y));
  return {width() / 2.0 + (dot.x - (min_x + max_x) / 2) * scale,
          height() / 2.0 + (dot.y - (min_y + max_y) / 2) * scale};
}

std::vector<Mark> ScatterChart::layout_marks() const {
  std::vector<Mark> out;
  for (size_t i = 0; i < dots_.size(); ++i) {
    const QPointF at = place(dots_[i]);
    // Characters drawn on the same spot share one mark, which asks which one is meant.
    auto same = std::find_if(out.begin(), out.end(), [&at](const Mark& m) {
      return std::hypot(m.hit.center().x() - at.x(), m.hit.center().y() - at.y()) < 5;
    });
    if (same != out.end()) {
      same->ids << dots_[i].id;
      same->tip += QStringLiteral("\n\n") + dots_[i].tip;
      continue;
    }
    Mark mark;
    mark.hit = QRectF(at.x() - 10, at.y() - 10, 20, 20);
    mark.tip = dots_[i].tip;
    mark.ids = {dots_[i].id};
    mark.index = static_cast<int>(i);
    out.push_back(mark);
  }
  return out;
}

void ScatterChart::paint_chart(QPainter& painter, const Colors& colors) {
  painter.fillRect(rect(), colors.surface);
  if (dots_.empty()) {
    painter.setPen(colors.muted);
    painter.drawText(rect(), Qt::AlignCenter, QStringLiteral("No characters to map"));
    return;
  }
  auto find = [this](const QString& id) -> const Dot* {
    for (const Dot& d : dots_) {
      if (d.id == id) return &d;
    }
    return nullptr;
  };
  for (const Link& link : links_) {
    const Dot* a = find(link.a);
    const Dot* b = find(link.b);
    if (!a || !b) continue;
    const bool chosen = is_selected(link.a) || is_selected(link.b);
    painter.setPen(QPen(chosen ? colors.accent : colors.muted, chosen ? 2.0 : 1.0));
    painter.drawLine(place(*a), place(*b));
  }
  std::vector<QRectF> taken;
  for (const Dot& d : dots_) {
    const QPointF at = place(d);
    taken.push_back(QRectF(at.x() - kRadius, at.y() - kRadius, 2 * kRadius, 2 * kRadius));
  }
  for (const Dot& d : dots_) {
    const QPointF at = place(d);
    draw_marker(painter, at, kRadius, d.slot, series_color(colors, d.slot), colors.surface);
    if (is_selected(d.id)) {
      painter.setPen(QPen(colors.text, 2));
      painter.setBrush(Qt::NoBrush);
      painter.drawEllipse(at, kRadius + 5, kRadius + 5);
    }
  }
  // Selected names first so that they always get a place.
  for (const bool selected_pass : {true, false}) {
    for (const Dot& d : dots_) {
      if (is_selected(d.id) != selected_pass) continue;
      QFont font = painter.font();
      font.setBold(selected_pass);
      painter.setFont(font);
      const QSizeF size(QFontMetrics(font).horizontalAdvance(d.label) + 4,
                        QFontMetrics(font).height());
      QRectF r;
      if (!place_label(place(d), size, rect(), &taken, selected_pass, &r)) continue;
      painter.setPen(colors.text);
      painter.drawText(r, Qt::AlignCenter, d.label);
    }
  }
}

namespace {
constexpr double kMinRing = 40;  // radius kept for the ring however long the names are
}  // namespace

int GraphChart::label_room() const {
  QFont bold = font();
  bold.setBold(true);  // the selected name is drawn bold
  const QFontMetrics metrics(bold);
  int widest = 40;
  for (const GraphNode& node : nodes_) {
    widest = std::max(widest, metrics.horizontalAdvance(node.label) + 4);
  }
  return std::min(widest, std::max(40, static_cast<int>(width() / 2.0 - 14 - kMinRing)));
}

GraphChart::GraphChart(QWidget* parent) : Chart(parent) { setMinimumSize(280, 240); }

void GraphChart::set_graph(std::vector<GraphNode> nodes, std::vector<GraphEdge> edges) {
  edges_ = std::move(edges);
  // Walk each connected group so that partners sit next to each other on the ring.
  std::vector<GraphNode> ordered;
  QSet<QString> seen;
  for (const GraphNode& start : nodes) {
    QStringList queue{start.id};
    while (!queue.isEmpty()) {
      const QString id = queue.takeFirst();
      if (seen.contains(id)) continue;
      for (const GraphNode& n : nodes) {
        if (n.id != id) continue;
        seen.insert(id);
        ordered.push_back(n);
        for (const GraphEdge& e : edges_) {
          if (e.a == id) queue << e.b;
          if (e.b == id) queue << e.a;
        }
      }
    }
  }
  nodes_ = std::move(ordered);
  invalidate();
}

QPointF GraphChart::place(int node) const {
  const double angle = -kPi / 2 + 2 * kPi * node / std::max<size_t>(1, nodes_.size());
  // The side margin holds a label on either end of the ring.
  return {width() / 2.0 + std::max(20.0, width() / 2.0 - label_room() - 14) * std::cos(angle),
          height() / 2.0 + std::max(20.0, height() / 2.0 - 30) * std::sin(angle)};
}

int GraphChart::node_index(const QString& id) const {
  for (size_t i = 0; i < nodes_.size(); ++i) {
    if (nodes_[i].id == id) return static_cast<int>(i);
  }
  return -1;
}

std::vector<Mark> GraphChart::layout_marks() const {
  std::vector<Mark> out;
  for (size_t i = 0; i < nodes_.size(); ++i) {
    const QPointF at = place(static_cast<int>(i));
    Mark mark;
    mark.hit = QRectF(at.x() - 10, at.y() - 10, 20, 20);
    mark.ids = {nodes_[i].id};
    mark.index = static_cast<int>(i);
    int partners = 0;
    for (const GraphEdge& e : edges_) partners += (e.a == nodes_[i].id || e.b == nodes_[i].id);
    mark.tip = QStringLiteral("%1\npairings: %2").arg(nodes_[i].label).arg(partners);
    out.push_back(mark);
  }
  for (const GraphEdge& e : edges_) {
    const int a = node_index(e.a);
    const int b = node_index(e.b);
    if (a < 0 || b < 0) continue;
    const QPointF mid = (place(a) + place(b)) / 2;
    Mark mark;
    mark.hit = QRectF(mid.x() - 8, mid.y() - 8, 16, 16);
    mark.tip = e.tip;
    mark.ids = {e.a, e.b};
    mark.index = -1;
    out.push_back(mark);
  }
  return out;
}

void GraphChart::paint_chart(QPainter& painter, const Colors& colors) {
  painter.fillRect(rect(), colors.surface);
  if (nodes_.empty()) {
    painter.setPen(colors.muted);
    painter.drawText(rect(), Qt::AlignCenter, QStringLiteral("No pairings between characters in this view"));
    return;
  }
  for (const GraphEdge& e : edges_) {
    const int a = node_index(e.a);
    const int b = node_index(e.b);
    if (a < 0 || b < 0) continue;
    const bool chosen = is_selected(e.a) || is_selected(e.b);
    painter.setPen(QPen(chosen ? colors.accent : colors.muted, chosen ? 2.5 : 1.5,
                        e.one_sided ? Qt::DashLine : Qt::SolidLine));
    painter.drawLine(place(a), place(b));
  }
  for (size_t i = 0; i < nodes_.size(); ++i) {
    const GraphNode& node = nodes_[i];
    const QPointF at = place(static_cast<int>(i));
    draw_marker(painter, at, 7, node.slot, series_color(colors, node.slot), colors.surface);
    const bool chosen = is_selected(node.id);
    if (chosen) {
      painter.setPen(QPen(colors.text, 2));
      painter.setBrush(Qt::NoBrush);
      painter.drawEllipse(at, 12, 12);
    }
    QFont font = painter.font();
    font.setBold(chosen);
    painter.setFont(font);
    painter.setPen(colors.text);
    const bool leftwards = at.x() < width() / 2.0 - 1;
    const int room = label_room();
    const double line = QFontMetrics(font).height() + 2;
    const QRectF label(leftwards ? at.x() - room - 14 : at.x() + 14, at.y() - line / 2, room,
                       line);
    painter.drawText(label, (leftwards ? Qt::AlignRight : Qt::AlignLeft) | Qt::AlignVCenter,
                     QFontMetrics(font).elidedText(node.label, Qt::ElideRight, room));
  }
}

}  // namespace rp::dashboard::cast
