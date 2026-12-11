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
    QPen pen(colour(pal.border), edge.count > 1 ? 2.6 : 1.6);
    pen.setCosmetic(true);
    s->addLine(a.x, a.y, b.x, b.y, pen)->setZValue(0);
    auto* label = s->addSimpleText(QString::fromStdString(edge.label), small);
    label->setBrush(colour(pal.text_muted));
    const QRectF box = label->boundingRect();
    label->setPos((a.x + b.x) / 2.0 - box.width() / 2.0, (a.y + b.y) / 2.0 - box.height() / 2.0);
    label->setZValue(1);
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
    circle->setToolTip(QString::fromStdString(memory::memory_label(node, 200)) +
                       QStringLiteral("\n") + QString::fromStdString(node.tier) +
                       (node.stale ? QStringLiteral(", stale") : QString()) +
                       QStringLiteral("\nhops: ") + QString::number(std::max(node.hops, 0)));

    auto* mark = s->addSimpleText(tier_mark(node.tier), small);
    mark->setBrush(colour(centre ? pal.accent_text : (node.stale ? pal.disabled_text : pal.text)));
    const QRectF mark_box = mark->boundingRect();
    mark->setPos(place.x - mark_box.width() / 2.0, place.y - mark_box.height() / 2.0);
    mark->setZValue(3);
    mark->setData(kIdRole, QString::fromStdString(node.id));

    auto* label = s->addSimpleText(QString::fromStdString(memory::memory_label(node, 26)));
    label->setBrush(colour(node.stale ? pal.disabled_text : pal.text));
    const QRectF box = label->boundingRect();
    label->setPos(place.x - box.width() / 2.0, place.y + r + 4.0);
    label->setZValue(3);
    label->setData(kIdRole, QString::fromStdString(node.id));
    ++node_items_;
  }
  s->setSceneRect(s->itemsBoundingRect().adjusted(-30, -30, 30, 30));
  fit();
}

void MemoryGraphView::fit() {
  if (user_zoomed_) return;
  resetTransform();
  const QRectF rect = sceneRect();
  if (rect.isEmpty() || viewport()->width() < 10 || viewport()->height() < 10) return;
  const double scale = std::min({1.0, viewport()->width() / rect.width(), viewport()->height() / rect.height()});
  this->scale(scale, scale);
  centerOn(rect.center());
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
  event->accept();
}

}  // namespace rp::dashboard::agents
