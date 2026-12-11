#include "memory_graph_view.hpp"

#include <QEvent>
#include <QGraphicsEllipseItem>
#include <QGraphicsLineItem>
#include <QGraphicsScene>
#include <QGraphicsSimpleTextItem>
#include <QMouseEvent>
#include <QPen>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>

#include "core/theme.hpp"

namespace rp::dashboard::agents {

namespace {

constexpr double kNodeRadius = 24.0;
constexpr double kCentreRadius = 32.0;
constexpr int kIdRole = 0;

const rp::dashboard::ThemePalette& theme_of(const QWidget* widget) {
  const QWidget* top = widget ? widget->window() : nullptr;
  const QString id = top ? top->property("theme_id").toString() : QString();
  return rp::dashboard::palette_for(id.toStdString());
}

QColor colour(const char* hex) { return QColor(QString::fromLatin1(hex)); }

// Text that keeps its size at any zoom: anchored at `at` in scene units, centred on it
// (`middle`) or hanging below it, offset in device pixels.
QGraphicsItem* add_label(QGraphicsScene* scene, const QString& text, const QFont& font, const QColor& colour_,
                         QPointF at, bool middle, double z, const QColor& plate = QColor()) {
  constexpr double kPad = 2.0;
  auto* label = new QGraphicsSimpleTextItem(text);
  label->setFont(font);
  label->setBrush(colour_);
  const QRectF box = label->boundingRect().adjusted(-kPad, -kPad, kPad, kPad);
  // A plate behind the text (transparent when `plate` is invalid) keeps lines from crossing it.
  auto* back = scene->addRect(box, Qt::NoPen, plate.isValid() ? QBrush(plate) : QBrush(Qt::NoBrush));
  label->setParentItem(back);
  back->setFlag(QGraphicsItem::ItemIgnoresTransformations, true);
  back->setPos(at);
  back->setTransform(QTransform::fromTranslate(-box.width() / 2.0 + kPad, middle ? -box.height() / 2.0 + kPad : 3.0));
  back->setZValue(z);
  return back;
}

QString tier_mark(const std::string& tier) {
  if (tier == "short_term") return QStringLiteral("ST");
  if (tier == "episodic") return QStringLiteral("EP");
  if (tier == "semantic") return QStringLiteral("SE");
  return QStringLiteral("?");
}

}  // namespace

MemoryGraphView::MemoryGraphView(QWidget* parent) : QGraphicsView(parent) {
  setObjectName("caMemoryGraphView");
  setScene(new QGraphicsScene(this));
  setRenderHint(QPainter::Antialiasing, true);
  setRenderHint(QPainter::TextAntialiasing, true);
  setDragMode(QGraphicsView::ScrollHandDrag);
  setTransformationAnchor(QGraphicsView::AnchorUnderMouse);
  setMinimumHeight(220);
  clear_graph(QStringLiteral("Select a memory to see its graph."));
}

void MemoryGraphView::set_graph(const memory::Graph& graph) {
  graph_ = graph;
  places_ = memory::layout_graph(graph_);
  message_.clear();
  user_zoomed_ = false;
  rebuild();
}

void MemoryGraphView::clear_graph(const QString& message) {
  graph_ = memory::Graph{};
  places_.clear();
  message_ = message;
  rebuild();
}

void MemoryGraphView::set_selected(const QString& memory_id) {
  if (selected_ == memory_id) return;
  selected_ = memory_id;
  rebuild();
}

void MemoryGraphView::rebuild() {
  const auto& pal = theme_of(this);
  QGraphicsScene* s = scene();
  s->clear();
  edge_labels_.clear();
  obstacles_.clear();
  node_items_ = 0;
  edge_items_ = 0;
  setBackgroundBrush(colour(pal.bg_input));

  if (graph_.nodes.empty()) {
    auto* text = s->addSimpleText(message_);
    text->setBrush(colour(pal.text_muted));
    s->setSceneRect(text->boundingRect().adjusted(-40, -40, 40, 40));
    fit();
    return;
  }

  QFont small = font();
  small.setPointSizeF(std::max(7.0, small.pointSizeF() - 1.0));

  // Edges first, so nodes paint over their ends.
  for (const memory::EdgeGroup& edge : memory::group_edges(graph_)) {
    const auto& a = places_[static_cast<size_t>(edge.a)];
    const auto& b = places_[static_cast<size_t>(edge.b)];
    QColor line = colour(pal.text_muted);
    line.setAlpha(170);
    QPen pen(line, edge.count > 1 ? 2.6 : 1.6);
    pen.setCosmetic(true);
    auto* drawn = s->addLine(a.x, a.y, b.x, b.y, pen);
    drawn->setZValue(0);
    drawn->setToolTip(QString::fromStdString(edge.label));
    // Nodes come in hop order, so `a` is the inner end. place_edge_labels() moves the label.
    QColor plate = colour(pal.bg_input);
    plate.setAlpha(210);
    edge_labels_.push_back({add_label(s, QString::fromStdString(edge.label), small, colour(pal.text_muted),
                                      QPointF(a.x, a.y), true, 1, plate),
                            QPointF(a.x, a.y), QPointF(b.x, b.y)});
    ++edge_items_;
  }

  for (const memory::NodePlace& place : places_) {
    const memory::Memory& node = graph_.nodes[static_cast<size_t>(place.node)];
    const bool centre = place.node == 0;
    const bool chosen = QString::fromStdString(node.id) == selected_;
    const double r = centre ? kCentreRadius : kNodeRadius;
    QColor fill = colour(centre ? pal.accent : pal.bg_raised);
    if (node.stale && !centre) fill = colour(pal.disabled_bg);
    QPen outline(colour(chosen ? pal.info : (centre ? pal.accent_hover : pal.border)), chosen ? 3.0 : 1.5);
    outline.setCosmetic(true);
    auto* circle = s->addEllipse(place.x - r, place.y - r, 2 * r, 2 * r, outline, QBrush(fill));
    circle->setData(kIdRole, QString::fromStdString(node.id));
    circle->setZValue(2);
    obstacles_.push_back(circle);
    circle->setToolTip(QString::fromStdString(memory::memory_label(node, 200)) +
                       QStringLiteral("\n") + QString::fromStdString(node.tier) +
                       (node.stale ? QStringLiteral(", stale") : QString()) +
                       QStringLiteral("\nhops: ") + QString::number(std::max(node.hops, 0)));

    const QString id = QString::fromStdString(node.id);
    QColor plate = colour(pal.bg_input);
    plate.setAlpha(225);
    for (QGraphicsItem* item :
         {add_label(s, tier_mark(node.tier), small,
                    colour(centre ? pal.accent_text : (node.stale ? pal.disabled_text : pal.text)),
                    {place.x, place.y}, true, 3),
          add_label(s, QString::fromStdString(memory::memory_label(node, 26)), font(),
                    colour(node.stale ? pal.disabled_text : pal.text), {place.x, place.y + r}, false, 4, plate)}) {
      item->setData(kIdRole, id);
      for (QGraphicsItem* child : item->childItems()) child->setData(kIdRole, id);
      obstacles_.push_back(item);
    }
    ++node_items_;
  }
  s->setSceneRect(s->itemsBoundingRect().adjusted(-70, -40, 70, 60));
  fit();
}

void MemoryGraphView::fit() {
  if (user_zoomed_) return place_edge_labels();
  resetTransform();
  const QRectF rect = sceneRect();
  if (rect.isEmpty() || viewport()->width() < 10 || viewport()->height() < 10) return place_edge_labels();
  const double scale = std::min({1.0, viewport()->width() / rect.width(), viewport()->height() / rect.height()});
  this->scale(scale, scale);
  centerOn(rect.center());
  place_edge_labels();
}

QRectF MemoryGraphView::device_rect(const QGraphicsItem* item) const {
  if (!item->flags().testFlag(QGraphicsItem::ItemIgnoresTransformations)) {
    return mapFromScene(item->sceneBoundingRect()).boundingRect();
  }
  const QPointF anchor = mapFromScene(item->pos());
  const QRectF box = item->boundingRect();
  return box.translated(anchor + QPointF(item->transform().dx(), item->transform().dy()));
}

void MemoryGraphView::place_edge_labels() {
  std::vector<QRectF> taken;
  for (const QGraphicsItem* item : obstacles_) taken.push_back(device_rect(item).adjusted(-2, -2, 2, 2));
  const double zoom = std::max(0.05, transform().m11());
  for (const EdgeLabel& label : edge_labels_) {
    const QPointF along = label.b - label.a;
    const double length = std::hypot(along.x(), along.y());
    // One step of 14 device pixels square to the edge, for labels that do not fit on the line.
    const QPointF side = length > 0 ? QPointF(-along.y(), along.x()) * (14.0 / (length * zoom)) : QPointF();
    bool placed = false;
    for (double shift : {0.0, 1.0, -1.0}) {
      for (double t : {0.5, 0.62, 0.38, 0.72, 0.28, 0.8}) {
        label.item->setPos(label.a + along * t + side * shift);
        const QRectF rect = device_rect(label.item);
        const bool clear = std::none_of(taken.begin(), taken.end(),
                                        [&rect](const QRectF& other) { return other.intersects(rect); });
        if (clear) {
          taken.push_back(rect);
          placed = true;
          break;
        }
      }
      if (placed) break;
    }
    label.item->setVisible(placed);
  }
}

int MemoryGraphView::visible_edge_labels() const {
  int count = 0;
  for (const EdgeLabel& label : edge_labels_) count += label.item->isVisible() ? 1 : 0;
  return count;
}

void MemoryGraphView::changeEvent(QEvent* event) {
  QGraphicsView::changeEvent(event);
  if (event->type() == QEvent::StyleChange || event->type() == QEvent::PaletteChange) rebuild();
}

void MemoryGraphView::resizeEvent(QResizeEvent* event) {
  QGraphicsView::resizeEvent(event);
  fit();
}

QString MemoryGraphView::id_at(const QPoint& view_pos) const {
  for (QGraphicsItem* item : items(view_pos)) {
    const QString id = item->data(kIdRole).toString();
    if (!id.isEmpty()) return id;
  }
  return {};
}

QString MemoryGraphView::node_at(const QPointF& scene_pos) const {
  for (QGraphicsItem* item : scene()->items(scene_pos)) {
    const QString id = item->data(kIdRole).toString();
    if (!id.isEmpty()) return id;
  }
  return {};
}

QPointF MemoryGraphView::node_position(const QString& memory_id) const {
  for (const memory::NodePlace& place : places_) {
    if (QString::fromStdString(graph_.nodes[static_cast<size_t>(place.node)].id) == memory_id) {
      return {place.x, place.y};
    }
  }
  return {};
}

void MemoryGraphView::mousePressEvent(QMouseEvent* event) {
  const QString id = event->button() == Qt::LeftButton ? id_at(event->position().toPoint()) : QString();
  if (!id.isEmpty()) {
    set_selected(id);
    emit node_clicked(id);
    event->accept();
    return;
  }
  QGraphicsView::mousePressEvent(event);
}

void MemoryGraphView::mouseDoubleClickEvent(QMouseEvent* event) {
  const QString id = id_at(event->position().toPoint());
  if (!id.isEmpty()) {
    emit node_double_clicked(id);
    event->accept();
    return;
  }
  QGraphicsView::mouseDoubleClickEvent(event);
}

void MemoryGraphView::wheelEvent(QWheelEvent* event) {
  if (!(event->modifiers() & Qt::ControlModifier)) {
    QGraphicsView::wheelEvent(event);
    return;
  }
  const double factor = event->angleDelta().y() > 0 ? 1.15 : 1.0 / 1.15;
  user_zoomed_ = true;
  scale(factor, factor);
  place_edge_labels();
  event->accept();
}

}  // namespace rp::dashboard::agents
