#include "atlas_graph_widget.hpp"

#include <QEvent>
#include <QFont>
#include <QFontMetrics>
#include <QKeyEvent>
#include <QLabel>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QResizeEvent>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::atlas_graph {
namespace {

constexpr double kKeyPanPx = 56.0;

QString readout_style(bool emphasis) {
  if (emphasis) {
    return QStringLiteral(
        "QLabel { color: #f6d37b; background: #1b1410; border: 1px solid #d9a74a; "
        "border-radius: 6px; padding: 3px 8px; font-weight: 700; font-size: 12px; }");
  }
  return QStringLiteral(
      "QLabel { color: #b7a394; background: #1b1410; border: 1px solid #4a3527; "
      "border-radius: 6px; padding: 3px 8px; font-size: 12px; }");
}

QColor kind_fill(const std::string& kind) {
  if (kind == "playable") return QColor("#18332a");
  if (kind == "boss") return QColor("#3a2b12");
  if (kind == "elite") return QColor("#3b2312");
  if (kind == "faction") return QColor("#2a1b33");
  if (kind == "region") return QColor("#152d36");
  return QColor("#2d2220");
}

QColor kind_stroke(const std::string& kind) {
  if (kind == "playable") return QColor("#3e9b78");
  if (kind == "boss") return QColor("#d9a74a");
  if (kind == "elite") return QColor("#e38b3b");
  if (kind == "faction") return QColor("#a57cc4");
  if (kind == "region") return QColor("#48b6d4");
  return QColor("#8c7565");
}

QColor kind_text(const std::string& kind) {
  if (kind == "playable") return QColor("#8ae6c1");
  if (kind == "boss") return QColor("#f6d37b");
  if (kind == "elite") return QColor("#f7ba74");
  if (kind == "faction") return QColor("#e3c6f5");
  if (kind == "region") return QColor("#8ee2f7");
  return QColor("#d4c3b3");
}

QColor edge_color(const std::string& style, bool mechanics) {
  if (mechanics) return QColor("#c07070");
  if (style == "dashed") return QColor("#e38b3b");
  if (style == "bidirectional") return QColor("#8ae6c1");
  if (style == "undirected") return QColor("#c9a0dc");
  return QColor("#c2ae9b");
}

void draw_arrow_head(QPainter& p, QPointF from, QPointF to, const QColor& color) {
  const QPointF dir = to - from;
  const double len = std::hypot(dir.x(), dir.y());
  if (len < 4.0) return;
  const QPointF unit = dir / len;
  const QPointF n(-unit.y(), unit.x());
  const QPointF tip = to;
  const QPointF a = tip - unit * 10.0 + n * 4.5;
  const QPointF b = tip - unit * 10.0 - n * 4.5;
  QPainterPath path;
  path.moveTo(tip);
  path.lineTo(a);
  path.lineTo(b);
  path.closeSubpath();
  p.fillPath(path, color);
}

}  // namespace

AtlasGraphWidget::AtlasGraphWidget(QWidget* parent) : QWidget(parent) {
  setObjectName(QStringLiteral("atlasGraphWidget"));
  setMinimumSize(420, 280);
  setMouseTracking(true);
  setFocusPolicy(Qt::StrongFocus);
  summary_ = new QLabel(this);
  summary_->setObjectName(QStringLiteral("atlasGraphSummary"));
  summary_->setText(QStringLiteral("§7 Relationship Graph — waiting for /lore/index…"));
  summary_->setWordWrap(true);
  summary_->setAttribute(Qt::WA_TransparentForMouseEvents, true);
  summary_->setStyleSheet(
      QStringLiteral("QLabel { color: #f0e2d0; background: #1a110e; padding: 8px 12px; "
                     "border-bottom: 1px solid #463022; font-weight: bold; }"));

  zoom_readout_ = new QLabel(this);
  zoom_readout_->setObjectName(QStringLiteral("atlasGraphZoomReadout"));
  zoom_readout_->setAttribute(Qt::WA_TransparentForMouseEvents, true);
  zoom_readout_->setStyleSheet(readout_style(true));
  zoom_readout_->setToolTip(QStringLiteral(
      "Zoom. Keys: + and - zoom, arrow keys pan, 0 or Home fits the graph, Esc clears the selection."));

  hover_readout_ = new QLabel(this);
  hover_readout_->setObjectName(QStringLiteral("atlasGraphHoverReadout"));
  hover_readout_->setAttribute(Qt::WA_TransparentForMouseEvents, true);
  hover_readout_->setStyleSheet(readout_style(false));
  hover_readout_->setToolTip(QStringLiteral("Name of the node under the pointer."));
  update_readouts();
}

bool AtlasGraphWidget::set_index_json(const std::string& json_text, std::string* error_out) {
  rp::dashboard::atlas_shell::AtlasIndex parsed;
  if (!rp::dashboard::atlas_shell::parse_lore_index_json(json_text, parsed, error_out)) {
    return false;
  }
  owned_index_ = std::move(parsed);
  index_ = &owned_index_;
  path_result_ = {};
  path_node_ids_.clear();
  path_edge_ids_.clear();
  fitted_once_ = false;
  rebuild_layout();
  rebuild_view();
  update();
  return true;
}

void AtlasGraphWidget::set_index(const rp::dashboard::atlas_shell::AtlasIndex* idx) {
  if (idx && idx != &owned_index_) owned_index_ = *idx;
  if (!idx) owned_index_ = {};
  index_ = idx ? &owned_index_ : nullptr;
  path_result_ = {};
  path_node_ids_.clear();
  path_edge_ids_.clear();
  fitted_once_ = false;
  rebuild_layout();
  rebuild_view();
  update();
}

void AtlasGraphWidget::set_filters(const QString& query, bool undecided_only, bool show_mechanics) {
  filter_.query = query.toStdString();
  filter_.undecided_only = undecided_only;
  filter_.show_mechanics = show_mechanics;
  rebuild_view();
  update();
}

void AtlasGraphWidget::set_search_query(const QString& query) {
  set_filters(query, filter_.undecided_only, filter_.show_mechanics);
}

void AtlasGraphWidget::set_undecided_only(bool enabled) {
  set_filters(QString::fromStdString(filter_.query), enabled, filter_.show_mechanics);
}

void AtlasGraphWidget::set_show_mechanics(bool enabled) {
  set_filters(QString::fromStdString(filter_.query), filter_.undecided_only, enabled);
}

void AtlasGraphWidget::set_selected_entity(const QString& id) {
  selected_id_ = id;
  rebuild_labels();
  update();
}

void AtlasGraphWidget::set_highlighted_paths(const PathFindResult& result) {
  path_result_ = result;
  path_node_ids_.clear();
  path_edge_ids_.clear();
  if (path_result_.active()) {
    for (const auto& nid : path_result_.highlighted_node_ids) path_node_ids_.insert(nid);
    for (const auto& eid : path_result_.highlighted_edge_keys) path_edge_ids_.insert(eid);
  }
  rebuild_labels();
  update_summary_banner();
  update();
}

void AtlasGraphWidget::clear_highlighted_paths() {
  if (!path_result_.active() && path_node_ids_.empty() && path_edge_ids_.empty()) return;
  path_result_ = {};
  path_node_ids_.clear();
  path_edge_ids_.clear();
  rebuild_labels();
  update_summary_banner();
  update();
}

bool AtlasGraphWidget::is_path_edge(const GraphLayoutEdge& e) const {
  if (path_edge_ids_.empty()) return false;
  if (!e.key.empty() && path_edge_ids_.find(e.key) != path_edge_ids_.end()) return true;
  if (!e.id.empty() && path_edge_ids_.find(e.id) != path_edge_ids_.end()) return true;
  return false;
}

bool AtlasGraphWidget::is_path_node(const GraphLayoutNode& n) const {
  return !path_node_ids_.empty() && path_node_ids_.find(n.id) != path_node_ids_.end();
}

void AtlasGraphWidget::update_summary_banner() {
  if (!summary_) return;
  if (!index_) {
    summary_->setText(QStringLiteral("§7 Relationship Graph — no index loaded"));
    summary_->setStyleSheet(
        QStringLiteral("QLabel { color: #f0e2d0; background: #1a110e; padding: 8px 12px; "
                       "border-bottom: 1px solid #463022; font-weight: bold; }"));
    return;
  }
  if (path_result_.active()) {
    const QString border = path_result_.found ? QStringLiteral("#c49a45") : QStringLiteral("#a15242");
    const QString bg = path_result_.found ? QStringLiteral("#241a10") : QStringLiteral("#261412");
    summary_->setStyleSheet(
        QStringLiteral("QLabel { color: #f6e7cf; background: %1; padding: 8px 12px; "
                       "border-bottom: 2px solid %2; font-weight: bold; }")
            .arg(bg, border));
    summary_->setText(QStringLiteral("§7 Path Finder — %1")
                          .arg(QString::fromStdString(path_result_.summary)));
    const int w = std::max(width(), 200);
    const int h = summary_->hasHeightForWidth() ? summary_->heightForWidth(w)
                                                : summary_->sizeHint().height();
    summary_->setGeometry(0, 0, width(), std::max(h, 32));
    return;
  }
  summary_->setStyleSheet(
      QStringLiteral("QLabel { color: #f0e2d0; background: #1a110e; padding: 8px 12px; "
                     "border-bottom: 1px solid #463022; font-weight: bold; }"));
  summary_->setText(
      QStringLiteral("§7 Relationship Graph — %1/%2 nodes · %3/%4 edges  ·  "
                     "solid = decided  ·  dashed = open  ·  click a node to inspect")
          .arg(view_.visible_nodes.size())
          .arg(layout_.nodes.size())
          .arg(view_.visible_edges.size())
          .arg(layout_.edges.size()));
  const int w = std::max(width(), 200);
  const int h = summary_->hasHeightForWidth() ? summary_->heightForWidth(w)
                                              : summary_->sizeHint().height();
  summary_->setGeometry(0, 0, width(), std::max(h, 32));
}

void AtlasGraphWidget::rebuild_labels() {
  // Highlighted path edges first, then hovered edge, then edges of the selected/hovered node.
  std::vector<std::size_t> priority;
  if (!path_edge_ids_.empty()) {
    for (std::size_t idx : view_.visible_edges) {
      if (is_path_edge(layout_.edges[idx])) priority.push_back(idx);
    }
  }
  if (hovered_edge_ >= 0) priority.push_back(static_cast<std::size_t>(hovered_edge_));
  const std::string sel = selected_id_.toStdString();
  std::string hov;
  if (hovered_node_ >= 0) hov = layout_.nodes[static_cast<std::size_t>(hovered_node_)].id;
  for (std::size_t idx : view_.visible_edges) {
    const auto& e = layout_.edges[idx];
    if ((!sel.empty() && (e.from == sel || e.to == sel)) ||
        (!hov.empty() && (e.from == hov || e.to == hov))) {
      priority.push_back(idx);
    }
  }
  labels_ = place_edge_labels(layout_, view_, filter_.show_mechanics, LabelMetrics{}, priority);
}

void AtlasGraphWidget::rebuild_layout() {
  if (!index_) {
    layout_ = {};
    return;
  }
  layout_ = layout_graph(*index_);
}

void AtlasGraphWidget::rebuild_view() {
  if (!index_) {
    view_ = {};
    update_summary_banner();
    return;
  }
  apply_graph_filter(*index_, layout_, filter_, view_);
  rebuild_labels();
  update_summary_banner();
}

QPointF AtlasGraphWidget::world_to_view(QPointF world) const {
  return QPointF(world.x() * zoom_ + pan_.x(), world.y() * zoom_ + pan_.y());
}

QPointF AtlasGraphWidget::view_to_world(QPointF view) const {
  const double z = std::max(zoom_, 1e-6);
  return QPointF((view.x() - pan_.x()) / z, (view.y() - pan_.y()) / z);
}

void AtlasGraphWidget::fit_to_window() {
  const double header = summary_ ? static_cast<double>(summary_->height()) : 0.0;
  const GraphCanvasFit fit =
      fit_graph_canvas(layout_.width, layout_.height, 0.0, header, static_cast<double>(width()),
                       static_cast<double>(height()) - header);
  if (!fit.applied) {
    update_readouts();
    return;
  }
  zoom_ = fit.zoom;
  pan_ = QPointF(fit.pan_x, fit.pan_y);
  fitted_once_ = true;
  user_view_ = false;
  update_readouts();
  update();
}

void AtlasGraphWidget::set_zoom(double target) {
  apply_zoom_at(QPointF(width() * 0.5, height() * 0.5),
                std::clamp(target, kGraphMinZoom, kGraphMaxZoom));
}

void AtlasGraphWidget::zoom_in() { set_zoom(zoom_ * 1.18); }

void AtlasGraphWidget::zoom_out() { set_zoom(zoom_ / 1.18); }

void AtlasGraphWidget::apply_zoom_at(QPointF view_pos, double new_zoom) {
  user_view_ = true;
  const QPointF world = view_to_world(view_pos);
  zoom_ = std::clamp(new_zoom, kGraphMinZoom, kGraphMaxZoom);
  pan_ = QPointF(view_pos.x() - world.x() * zoom_, view_pos.y() - world.y() * zoom_);
  update_readouts();
  update();
}

QString AtlasGraphWidget::zoom_readout() const {
  return QString::fromStdString(format_zoom_readout(zoom_));
}

QString AtlasGraphWidget::hover_name() const {
  if (hovered_node_ < 0 || hovered_node_ >= static_cast<int>(layout_.nodes.size())) return {};
  const auto& n = layout_.nodes[static_cast<std::size_t>(hovered_node_)];
  if (!n.display.empty()) return QString::fromStdString(n.display);
  return QString::fromStdString(n.id);
}

void AtlasGraphWidget::update_readouts() {
  if (zoom_readout_) {
    zoom_readout_->setText(zoom_readout());
    zoom_readout_->adjustSize();
    const int margin = 10;
    zoom_readout_->move(std::max(margin, width() - zoom_readout_->width() - margin),
                        std::max(margin, height() - zoom_readout_->height() - margin));
    zoom_readout_->raise();
  }
  if (hover_readout_) {
    const QString name = hover_name();
    const bool named = !name.isEmpty();
    hover_readout_->setStyleSheet(readout_style(named));
    hover_readout_->setText(named ? name : QStringLiteral("Hover a node"));
    hover_readout_->adjustSize();
    const int margin = 10;
    const int top = summary_ ? summary_->height() + 8 : margin;
    int y = height() - hover_readout_->height() - margin;
    if (zoom_readout_ && y + hover_readout_->height() > zoom_readout_->y() &&
        hover_readout_->width() + margin * 2 + zoom_readout_->width() > width()) {
      y = std::max(top, zoom_readout_->y() - hover_readout_->height() - 6);
    }
    hover_readout_->move(margin, std::max(top, y));
    hover_readout_->raise();
  }
}

void AtlasGraphWidget::pan_by_pixels(double dx, double dy) {
  pan_ += QPointF(dx, dy);
  user_view_ = true;
  update_readouts();
  update();
}

void AtlasGraphWidget::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.fillRect(rect(), QColor("#140d0a"));

  const int header_h = summary_ ? summary_->height() : 0;
  p.setClipRect(QRect(0, header_h, width(), height() - header_h));

  if (layout_.nodes.empty()) {
    p.setPen(QColor("#c2ae9b"));
    p.drawText(rect().adjusted(24, header_h + 24, -24, -24),
               Qt::AlignCenter | Qt::TextWordWrap,
               QStringLiteral("No §7 graph in /lore/index yet."));
    return;
  }

  for (const auto& col : layout_.columns) {
    const QPointF tl = world_to_view(QPointF(col.x, col.y));
    const QPointF br = world_to_view(QPointF(col.x + col.w, col.y + 22.0));
    QFont hf = font();
    hf.setBold(true);
    hf.setPointSizeF(std::max(9.0, 11.0 * zoom_));
    p.setFont(hf);
    p.setPen(QColor("#c2ae9b"));
    const QFontMetrics fm(hf);
    const QRectF r(tl, br);
    p.drawText(r, Qt::AlignLeft | Qt::AlignVCenter,
               fm.elidedText(QString::fromStdString(col.label), Qt::ElideRight,
                             static_cast<int>(std::max(24.0, r.width()))));
  }

  const std::string sel_id = selected_id_.toStdString();
  const bool path_active = path_result_.active();

  // Pass 1: non-highlighted edges (dimmed when path overlay is active).
  for (std::size_t idx : view_.visible_edges) {
    const auto& e = layout_.edges[idx];
    if (path_active && is_path_edge(e)) continue;
    const bool sel = !sel_id.empty() && (e.from == sel_id || e.to == sel_id);
    paint_edge(p, e, sel, static_cast<int>(idx) == hovered_edge_, false, path_active);
  }
  // Pass 2: highlighted path edges on top so they are never obscured by background curves.
  if (path_active) {
    for (std::size_t idx : view_.visible_edges) {
      const auto& e = layout_.edges[idx];
      if (!is_path_edge(e)) continue;
      const bool sel = !sel_id.empty() && (e.from == sel_id || e.to == sel_id);
      paint_edge(p, e, sel, static_cast<int>(idx) == hovered_edge_, true, false);
    }
  }

  for (std::size_t idx : view_.visible_nodes) {
    const auto& n = layout_.nodes[idx];
    const bool sel = (n.id == sel_id);
    const bool hi = path_active && is_path_node(n);
    const bool dim = path_active && !hi;
    QString badge;
    if (path_active) {
      if (n.id == path_result_.from_id && n.id == path_result_.to_id) {
        badge = QStringLiteral("A=B");
      } else if (n.id == path_result_.from_id) {
        badge = QStringLiteral("A");
      } else if (n.id == path_result_.to_id) {
        badge = QStringLiteral("B");
      }
    }
    paint_node(p, n, sel, static_cast<int>(idx) == hovered_node_, hi, dim, badge);
  }

  // Labels last, so nodes never cover them. Placed labels never overlap nodes or each other;
  // highlighted path edges and selected/hovered edges are placed first and shown in full.
  for (const auto& lab : labels_) {
    const auto& e = layout_.edges[lab.edge];
    const bool hi = path_active && is_path_edge(e);
    const bool dim = path_active && !hi;
    if (!lab.full && !hi && zoom_ < 0.45) continue;
    QColor color = hi ? (e.style == "dashed" ? QColor("#ffbe76") : QColor("#fce19c"))
                      : edge_color(e.style, e.mechanics);
    if (!hi && lab.full) color = color.lighter(130);
    paint_label(p, QString::fromStdString(lab.text), world_to_view(QPointF(lab.x, lab.y)),
                lab.w * zoom_, color, lab.full || hi, hi, dim);
  }
}

void AtlasGraphWidget::paint_label(QPainter& p, const QString& text, QPointF centre, double box_w,
                                   const QColor& color, bool emphasised, bool highlighted,
                                   bool dimmed) const {
  p.save();
  if (dimmed) p.setOpacity(0.18);
  QFont lf = font();
  // Scales with zoom like the placement estimate, so a label stays inside its placed box.
  lf.setPointSizeF(std::max(6.0, (highlighted ? 8.8 : 8.5) * zoom_));
  if (highlighted) lf.setBold(true);
  p.setFont(lf);
  const QFontMetrics fm(lf);
  // Elide to the placed box (highlighted path labels get generous room so short phrases read cleanly).
  const double effective_w = highlighted ? std::max(box_w * 1.35, 110.0) : box_w;
  const QString shown =
      fm.elidedText(text, Qt::ElideRight, static_cast<int>(std::max(16.0, effective_w)));
  const QRect br = fm.boundingRect(shown);
  const QRectF box(centre.x() - br.width() * 0.5 - 5, centre.y() - br.height() * 0.5 - 2,
                   br.width() + 10, br.height() + 4);
  if (highlighted) {
    p.setPen(QPen(color, 1.1));
    p.setBrush(QColor(34, 23, 14, 248));
  } else {
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(20, 13, 10, emphasised ? 240 : 215));
  }
  p.drawRoundedRect(box, 3.5, 3.5);
  p.setPen(color);
  p.drawText(box, Qt::AlignCenter, shown);
  p.restore();
}

void AtlasGraphWidget::paint_edge(QPainter& p, const GraphLayoutEdge& e, bool selected,
                                 bool hovered, bool highlighted, bool dimmed) const {
  p.save();
  if (dimmed) p.setOpacity(0.17);
  const QPointF a = world_to_view(QPointF(e.x0, e.y0));
  const QPointF b = world_to_view(QPointF(e.x1, e.y1));
  const QPointF c1((a.x() * 0.55 + b.x() * 0.45), a.y());
  const QPointF c2((a.x() * 0.45 + b.x() * 0.55), b.y());
  QPainterPath path;
  path.moveTo(a);
  path.cubicTo(c1, c2, b);

  QColor color = highlighted ? (e.style == "dashed" ? QColor("#ffad5c") : QColor("#f6d37b"))
                             : edge_color(e.style, e.mechanics);
  if (!highlighted && (hovered || selected)) color = color.lighter(130);

  if (highlighted) {
    QColor glow = color;
    glow.setAlpha(82);
    QPen glow_pen(glow, 7.6, Qt::SolidLine, Qt::RoundCap);
    p.setPen(glow_pen);
    p.drawPath(path);
  }

  QPen pen(color, highlighted ? 3.2 : (selected ? 2.6 : 1.6));
  if (e.style == "dashed") {
    pen.setStyle(Qt::DashLine);
    pen.setDashPattern(highlighted ? QList<qreal>{7, 4} : QList<qreal>{6, 4});
  } else if (e.style == "undirected") {
    pen.setStyle(Qt::SolidLine);
    pen.setWidthF(highlighted ? 3.4 : (selected ? 3.0 : 2.2));
  } else {
    pen.setStyle(Qt::SolidLine);
  }
  p.setPen(pen);
  p.drawPath(path);

  if (e.style != "undirected") {
    draw_arrow_head(p, c2, b, color);
  }
  if (e.style == "bidirectional") {
    draw_arrow_head(p, c1, a, color);
  }
  p.restore();
}

void AtlasGraphWidget::paint_node(QPainter& p, const GraphLayoutNode& n, bool selected,
                                 bool hovered, bool highlighted, bool dimmed,
                                 const QString& endpoint_badge) const {
  p.save();
  if (dimmed) p.setOpacity(0.24);
  const QPointF c = world_to_view(QPointF(n.x, n.y));
  const double w = n.w * zoom_;
  const double h = n.h * zoom_;
  QRectF box(c.x() - w * 0.5, c.y() - h * 0.5, w, h);
  QColor fill = kind_fill(n.kind);
  QColor stroke = kind_stroke(n.kind);
  if (hovered) fill = fill.lighter(130);
  if (highlighted) {
    fill = fill.lighter(122);
    stroke = !endpoint_badge.isEmpty() ? QColor("#f6d37b") : QColor("#8ae6c1");
    QColor halo = stroke;
    halo.setAlpha(68);
    p.setPen(QPen(halo, 5.5));
    p.setBrush(Qt::NoBrush);
    p.drawRoundedRect(box.adjusted(-1.5, -1.5, 1.5, 1.5), 9.0 * zoom_, 9.0 * zoom_);
  } else if (selected) {
    stroke = QColor("#f6d37b");
  }
  p.setBrush(fill);
  QPen pen(stroke, (highlighted || selected) ? 2.6 : 1.4);
  if (n.undecided) pen.setStyle(Qt::DashLine);
  p.setPen(pen);
  p.drawRoundedRect(box, 8.0 * zoom_, 8.0 * zoom_);

  QFont nf = font();
  nf.setBold(true);
  const QRectF text_box = box.adjusted(6, 2, -6, -2);
  const QString name = QString::fromStdString(n.display);
  // Shrink until the (possibly two-line) name fits its box, so no name is clipped.
  double pt = std::clamp(10.0 * zoom_, 6.0, 13.0);
  for (; pt > 6.0; pt -= 0.5) {
    nf.setPointSizeF(pt);
    const QRect need = QFontMetrics(nf).boundingRect(text_box.toAlignedRect(),
                                                     Qt::AlignCenter | Qt::TextWordWrap, name);
    if (need.height() <= text_box.height() + 1 && need.width() <= text_box.width() + 1) break;
  }
  nf.setPointSizeF(pt);
  p.setFont(nf);
  p.setPen(kind_text(n.kind));
  p.drawText(text_box, Qt::AlignCenter | Qt::TextWordWrap, name);

  if (!endpoint_badge.isEmpty()) {
    QFont bf = font();
    bf.setBold(true);
    bf.setPointSizeF(std::clamp(8.5 * zoom_, 7.0, 10.0));
    p.setFont(bf);
    const QFontMetrics bfm(bf);
    const double bw = std::max(18.0, static_cast<double>(bfm.horizontalAdvance(endpoint_badge)) + 10.0);
    const double bh = std::max(16.0, static_cast<double>(bfm.height()) + 3.0);
    const QRectF pill(box.left() - 4.0, box.top() - bh * 0.55, bw, bh);
    p.setPen(QPen(QColor("#1a110e"), 1.2));
    p.setBrush(QColor("#f6d37b"));
    p.drawRoundedRect(pill, 4.0, 4.0);
    p.setPen(QColor("#1a110e"));
    p.drawText(pill, Qt::AlignCenter, endpoint_badge);
  }
  p.restore();
}

void AtlasGraphWidget::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  if (summary_) {
    const int w = std::max(width(), 200);
    const int h = summary_->hasHeightForWidth() ? summary_->heightForWidth(w)
                                                : summary_->sizeHint().height();
    summary_->setGeometry(0, 0, width(), std::max(h, 32));
  }
  // Keep the graph fitted (the stack resizes hidden pages too) until the user pans or zooms.
  if ((!fitted_once_ || !user_view_) && layout_.width > 1.0) fit_to_window();
  else update_readouts();
}

void AtlasGraphWidget::showEvent(QShowEvent* event) {
  QWidget::showEvent(event);
  if (!user_view_ && layout_.width > 1.0) fit_to_window();
}

void AtlasGraphWidget::mousePressEvent(QMouseEvent* event) {
  last_mouse_ = event->pos();
  if (event->button() == Qt::MiddleButton ||
      (event->button() == Qt::LeftButton && hovered_node_ < 0 && hovered_edge_ < 0)) {
    panning_ = true;
    setCursor(Qt::ClosedHandCursor);
    return;
  }
  if (event->button() == Qt::LeftButton) {
    const QPointF world = view_to_world(event->position());
    const int node = hit_test_node(layout_, view_, world.x(), world.y());
    if (node >= 0) {
      const QString id = QString::fromStdString(layout_.nodes[static_cast<std::size_t>(node)].id);
      set_selected_entity(id);
      emit entity_clicked(id);
      return;
    }
    const int edge = hit_test_edge(layout_, view_, world.x(), world.y());
    if (edge >= 0) {
      const auto& e = layout_.edges[static_cast<std::size_t>(edge)];
      emit edge_clicked(QString::fromStdString(e.key.empty() ? e.id : e.key));
      const QString from = QString::fromStdString(e.from);
      set_selected_entity(from);
      emit entity_clicked(from);
    }
  }
}

void AtlasGraphWidget::mouseMoveEvent(QMouseEvent* event) {
  if (panning_) {
    const QPoint delta = event->pos() - last_mouse_;
    pan_ += QPointF(delta);
    user_view_ = true;
    last_mouse_ = event->pos();
    update();
    return;
  }
  const QPointF world = view_to_world(event->position());
  const int node = hit_test_node(layout_, view_, world.x(), world.y());
  const int edge = (node >= 0) ? -1 : hit_test_edge(layout_, view_, world.x(), world.y());
  if (node != hovered_node_ || edge != hovered_edge_) {
    hovered_node_ = node;
    hovered_edge_ = edge;
    rebuild_labels();
    setCursor(node >= 0 || edge >= 0 ? Qt::PointingHandCursor : Qt::ArrowCursor);
    update_readouts();
    update();
  }
}

void AtlasGraphWidget::mouseReleaseEvent(QMouseEvent* event) {
  if (event->button() == Qt::LeftButton || event->button() == Qt::MiddleButton) {
    panning_ = false;
    unsetCursor();
  }
}

void AtlasGraphWidget::wheelEvent(QWheelEvent* event) {
  const double steps = event->angleDelta().y() / 120.0;
  if (std::abs(steps) < 0.01) return;
  apply_zoom_at(event->position(), zoom_ * std::pow(1.12, steps));
}

void AtlasGraphWidget::leaveEvent(QEvent* event) {
  QWidget::leaveEvent(event);
  hovered_node_ = -1;
  hovered_edge_ = -1;
  panning_ = false;
  rebuild_labels();
  update_readouts();
  update();
}

void AtlasGraphWidget::keyPressEvent(QKeyEvent* event) {
  const double step = (event->modifiers() & Qt::ShiftModifier) ? kKeyPanPx * 3.0 : kKeyPanPx;
  switch (event->key()) {
    case Qt::Key_Plus:
    case Qt::Key_Equal:
      zoom_in();
      event->accept();
      return;
    case Qt::Key_Minus:
    case Qt::Key_Underscore:
      zoom_out();
      event->accept();
      return;
    case Qt::Key_0:
    case Qt::Key_Home:
      fit_to_window();
      event->accept();
      return;
    case Qt::Key_Left:
      pan_by_pixels(-step, 0.0);
      event->accept();
      return;
    case Qt::Key_Right:
      pan_by_pixels(step, 0.0);
      event->accept();
      return;
    case Qt::Key_Up:
      pan_by_pixels(0.0, -step);
      event->accept();
      return;
    case Qt::Key_Down:
      pan_by_pixels(0.0, step);
      event->accept();
      return;
    case Qt::Key_Escape:
      if (!selected_id_.isEmpty()) {
        selected_id_.clear();
        rebuild_labels();
        update();
      }
      event->accept();
      return;
    default:
      QWidget::keyPressEvent(event);
      return;
  }
}

}  // namespace rp::dashboard::atlas_graph
