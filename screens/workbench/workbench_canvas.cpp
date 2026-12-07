#include "dashboard/screens/workbench/workbench_canvas.hpp"

#include <QBrush>
#include <QColor>
#include <QFont>
#include <QGraphicsEllipseItem>
#include <QGraphicsItem>
#include <QGraphicsRectItem>
#include <QGraphicsScene>
#include <QGraphicsSceneMouseEvent>
#include <QGraphicsSimpleTextItem>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::workbench {

namespace {

constexpr double kNodeWidth = 216.0;
constexpr double kHeaderHeight = 30.0;
constexpr double kPortRowHeight = 22.0;
constexpr double kPortRadius = 6.0;

QColor kind_color(ComponentKind kind) {
  switch (kind) {
    case ComponentKind::Model: return QColor("#4d82e8");
    case ComponentKind::Layer: return QColor("#3fa97a");
    case ComponentKind::Solver: return QColor("#c9a23b");
    case ComponentKind::Cut: return QColor("#d96472");
    case ComponentKind::Operator: return QColor("#b06fd6");
    case ComponentKind::Optimizer: return QColor("#46aeb8");
  }
  return QColor("#7a7a8c");
}

QColor run_state_color(NodeRunState state) {
  switch (state) {
    case NodeRunState::Idle: return QColor("#4a415c");
    case NodeRunState::Queued: return QColor("#e5c07b");
    case NodeRunState::Running: return QColor("#61afef");
    case NodeRunState::Done: return QColor("#45c486");
    case NodeRunState::Failed: return QColor("#e06c75");
    case NodeRunState::Cancelled: return QColor("#8a8299");
  }
  return QColor("#4a415c");
}

QString run_state_badge_text(NodeRunState state) {
  switch (state) {
    case NodeRunState::Idle: return QString();
    case NodeRunState::Queued: return QStringLiteral("QUEUED");
    case NodeRunState::Running: return QStringLiteral("RUN");
    case NodeRunState::Done: return QStringLiteral("DONE");
    case NodeRunState::Failed: return QStringLiteral("FAIL");
    case NodeRunState::Cancelled: return QStringLiteral("STOP");
  }
  return QString();
}

QPainterPath make_bezier_path(const QPointF& a, const QPointF& b, WorkbenchMode mode) {
  QPainterPath path(a);
  if (mode == WorkbenchMode::MlModel) {
    const double dx = std::max(45.0, std::abs(b.x() - a.x()) * 0.5);
    path.cubicTo(QPointF(a.x() + dx, a.y()), QPointF(b.x() - dx, b.y()), b);
  } else {
    const double dy = std::max(45.0, std::abs(b.y() - a.y()) * 0.5);
    path.cubicTo(QPointF(a.x(), a.y() + dy), QPointF(b.x(), b.y() - dy), b);
  }
  return path;
}

class PortPinItem : public QGraphicsEllipseItem {
 public:
  PortPinItem(WorkbenchCanvas* canvas, std::string node_id, std::string port_name, bool is_output,
              const QColor& color, QGraphicsItem* parent)
      : QGraphicsEllipseItem(-kPortRadius, -kPortRadius, kPortRadius * 2.0, kPortRadius * 2.0,
                             parent),
        canvas_(canvas),
        node_id_(std::move(node_id)),
        port_name_(std::move(port_name)),
        is_output_(is_output) {
    setBrush(color);
    setPen(QPen(QColor("#f0ece4"), 1.2));
    setZValue(4);
    setAcceptHoverEvents(true);
    setCursor(Qt::CrossCursor);
  }

  const std::string& node_id() const { return node_id_; }
  const std::string& port_name() const { return port_name_; }
  bool is_output() const { return is_output_; }

 protected:
  void mousePressEvent(QGraphicsSceneMouseEvent* event) override {
    if (event->button() == Qt::LeftButton && is_output_ && canvas_) {
      canvas_->begin_wire_drag(node_id_, port_name_, scenePos());
      event->accept();
      return;
    }
    QGraphicsEllipseItem::mousePressEvent(event);
  }

 private:
  WorkbenchCanvas* canvas_ = nullptr;
  std::string node_id_;
  std::string port_name_;
  bool is_output_ = false;
};

}  // namespace

class WorkbenchNodeItem : public QGraphicsRectItem {
 public:
  WorkbenchNodeItem(WorkbenchCanvas* canvas, const GraphNode& node, const ComponentSpec* spec,
                    WorkbenchMode mode, NodeRunState run_state)
      : canvas_(canvas), node_id_(node.id), mode_(mode), run_state_(run_state) {
    std::vector<PortSpec> in_ports;
    std::vector<PortSpec> out_ports;
    if (spec && mode == WorkbenchMode::MlModel) {
      for (const auto& p : spec->ports) {
        if (p.direction == PortDirection::In) {
          in_ports.push_back(p);
        } else {
          out_ports.push_back(p);
        }
      }
    }

    const int rows = (mode == WorkbenchMode::MlModel)
                         ? std::max(1, static_cast<int>(std::max(in_ports.size(), out_ports.size())))
                         : 1;
    const double body_h = 24.0 + static_cast<double>(rows) * kPortRowHeight + 10.0;
    const double total_h = kHeaderHeight + body_h;

    setRect(0.0, 0.0, kNodeWidth, total_h);
    setPos(node.x, node.y);
    setFlags(QGraphicsItem::ItemIsMovable | QGraphicsItem::ItemIsSelectable |
             QGraphicsItem::ItemSendsGeometryChanges);
    setZValue(2);

    const QColor hdr_color = spec ? kind_color(spec->kind) : QColor("#8f3f4a");
    setBrush(QBrush(QColor("#241f2e")));

    // Header strip.
    auto* hdr = new QGraphicsRectItem(0.0, 0.0, kNodeWidth, kHeaderHeight, this);
    hdr->setBrush(hdr_color);
    hdr->setPen(Qt::NoPen);

    QFont title_font;
    title_font.setPointSize(9);
    title_font.setBold(true);
    auto* title = new QGraphicsSimpleTextItem(QString::fromStdString(node.label), hdr);
    title->setFont(title_font);
    title->setBrush(QColor("#110f17"));
    title->setPos(8.0, 6.0);

    // Live per-node run status pill on right side of header.
    status_pill_ = new QGraphicsRectItem(kNodeWidth - 54.0, 5.0, 48.0, 20.0, hdr);
    status_pill_->setPen(Qt::NoPen);
    QFont pill_font;
    pill_font.setPointSize(7);
    pill_font.setBold(true);
    status_text_ = new QGraphicsSimpleTextItem(status_pill_);
    status_text_->setFont(pill_font);
    status_text_->setBrush(QColor("#110f17"));
    apply_run_state(run_state_);

    // Kind + id sub-line.
    QFont sub_font;
    sub_font.setPointSize(8);
    const std::string sub_str =
        (spec ? kind_to_string(spec->kind) : "unknown") + " · " + node.id;
    auto* sub = new QGraphicsSimpleTextItem(QString::fromStdString(sub_str), this);
    sub->setFont(sub_font);
    sub->setBrush(QColor("#a89fb8"));
    sub->setPos(8.0, kHeaderHeight + 4.0);

    if (mode == WorkbenchMode::MlModel) {
      for (std::size_t i = 0; i < in_ports.size(); ++i) {
        const double py = kHeaderHeight + 28.0 + static_cast<double>(i) * kPortRowHeight;
        auto* pin = new PortPinItem(canvas_, node.id, in_ports[i].name, false, QColor("#67b8de"),
                                    this);
        pin->setPos(0.0, py);
        pin->setToolTip(QString::fromStdString("in " + in_ports[i].name + " (" +
                                               in_ports[i].dtype + ")"));
        in_pins_[QString::fromStdString(in_ports[i].name)] = pin;

        auto* lbl = new QGraphicsSimpleTextItem(QString::fromStdString(in_ports[i].name), this);
        lbl->setFont(sub_font);
        lbl->setBrush(QColor("#dcd6e6"));
        lbl->setPos(11.0, py - 7.0);
      }
      for (std::size_t i = 0; i < out_ports.size(); ++i) {
        const double py = kHeaderHeight + 28.0 + static_cast<double>(i) * kPortRowHeight;
        auto* pin = new PortPinItem(canvas_, node.id, out_ports[i].name, true, QColor("#d4af37"),
                                    this);
        pin->setPos(kNodeWidth, py);
        pin->setToolTip(QString::fromStdString("out " + out_ports[i].name + " (" +
                                               out_ports[i].dtype + ")"));
        out_pins_[QString::fromStdString(out_ports[i].name)] = pin;

        auto* lbl = new QGraphicsSimpleTextItem(QString::fromStdString(out_ports[i].name), this);
        lbl->setFont(sub_font);
        lbl->setBrush(QColor("#dcd6e6"));
        lbl->setPos(kNodeWidth - 11.0 - lbl->boundingRect().width(), py - 7.0);
      }
    } else {
      auto* top_pin = new PortPinItem(canvas_, node.id, "", false, QColor("#67b8de"), this);
      top_pin->setPos(kNodeWidth * 0.5, 0.0);
      top_pin->setToolTip(QStringLiteral("Attach target (composition link, no tensor port)"));
      solver_in_pin_ = top_pin;

      if (spec &&
          (spec->kind == ComponentKind::Solver || spec->kind == ComponentKind::Optimizer)) {
        auto* bot_pin = new PortPinItem(canvas_, node.id, "", true, QColor("#d4af37"), this);
        bot_pin->setPos(kNodeWidth * 0.5, total_h);
        bot_pin->setToolTip(QStringLiteral("Drag to attach cut / operator / optimizer / solver"));
        solver_out_pin_ = bot_pin;
      }
    }
  }

  const std::string& node_id() const { return node_id_; }

  void apply_run_state(NodeRunState st) {
    run_state_ = st;
    const QString txt = run_state_badge_text(st);
    if (status_pill_ && status_text_) {
      if (txt.isEmpty()) {
        status_pill_->setVisible(false);
      } else {
        status_pill_->setVisible(true);
        status_pill_->setBrush(run_state_color(st));
        status_text_->setText(txt);
        const double tx = (48.0 - status_text_->boundingRect().width()) * 0.5;
        status_text_->setPos(kNodeWidth - 54.0 + std::max(2.0, tx), 8.0);
      }
    }
    update_border_pen();
  }

  QPointF output_anchor(const std::string& port_name) const {
    if (mode_ == WorkbenchMode::Solver) {
      if (solver_out_pin_) return solver_out_pin_->scenePos();
      return scenePos() + QPointF(rect().width() * 0.5, rect().height());
    }
    auto it = out_pins_.find(QString::fromStdString(port_name));
    if (it != out_pins_.end()) return it.value()->scenePos();
    return scenePos() + QPointF(rect().width(), rect().height() * 0.5);
  }

  QPointF input_anchor(const std::string& port_name) const {
    if (mode_ == WorkbenchMode::Solver) {
      if (solver_in_pin_) return solver_in_pin_->scenePos();
      return scenePos() + QPointF(rect().width() * 0.5, 0.0);
    }
    auto it = in_pins_.find(QString::fromStdString(port_name));
    if (it != in_pins_.end()) return it.value()->scenePos();
    return scenePos() + QPointF(0.0, rect().height() * 0.5);
  }

  PortPinItem* hit_input_pin(const QPointF& scene_pt) const {
    auto check_pin = [&](PortPinItem* pin) {
      if (!pin) return false;
      const QPointF d = pin->scenePos() - scene_pt;
      return (d.x() * d.x() + d.y() * d.y()) <= (kPortRadius * 2.5) * (kPortRadius * 2.5);
    };
    if (mode_ == WorkbenchMode::Solver) {
      return check_pin(solver_in_pin_) ? solver_in_pin_ : nullptr;
    }
    for (auto* pin : in_pins_) {
      if (check_pin(pin)) return pin;
    }
    return nullptr;
  }

 protected:
  void mousePressEvent(QGraphicsSceneMouseEvent* event) override {
    if (event->button() == Qt::LeftButton && canvas_) {
      emit canvas_->node_drag_started();
    }
    QGraphicsRectItem::mousePressEvent(event);
  }

  QVariant itemChange(GraphicsItemChange change, const QVariant& value) override {
    if (change == ItemPositionHasChanged && canvas_) {
      const QPointF p = value.toPointF();
      emit canvas_->node_moved(QString::fromStdString(node_id_), p.x(), p.y());
    }
    if (change == ItemSelectedHasChanged) {
      update_border_pen();
    }
    return QGraphicsRectItem::itemChange(change, value);
  }

 private:
  void update_border_pen() {
    if (isSelected()) {
      setPen(QPen(QColor("#d4af37"), 2.2));
    } else if (run_state_ != NodeRunState::Idle) {
      setPen(QPen(run_state_color(run_state_), 2.0));
    } else {
      setPen(QPen(QColor("#4a415c"), 1.4));
    }
  }

  WorkbenchCanvas* canvas_ = nullptr;
  std::string node_id_;
  WorkbenchMode mode_ = WorkbenchMode::MlModel;
  NodeRunState run_state_ = NodeRunState::Idle;
  QGraphicsRectItem* status_pill_ = nullptr;
  QGraphicsSimpleTextItem* status_text_ = nullptr;
  QMap<QString, PortPinItem*> in_pins_;
  QMap<QString, PortPinItem*> out_pins_;
  PortPinItem* solver_in_pin_ = nullptr;
  PortPinItem* solver_out_pin_ = nullptr;
};

WorkbenchCanvas::WorkbenchCanvas(QWidget* parent) : QGraphicsView(parent) {
  scene_ = new QGraphicsScene(this);
  scene_->setBackgroundBrush(QBrush(QColor("#17141d")));
  setScene(scene_);
  setRenderHint(QPainter::Antialiasing, true);
  setDragMode(QGraphicsView::RubberBandDrag);
  setTransformationAnchor(QGraphicsView::AnchorUnderMouse);
  setViewportUpdateMode(QGraphicsView::BoundingRectViewportUpdate);

  connect(scene_, &QGraphicsScene::selectionChanged, this,
          &WorkbenchCanvas::on_scene_selection_changed);
  connect(this, &WorkbenchCanvas::node_moved, this, [this](const QString&, double, double) {
    if (!rebuilding_) {
      update_all_edges();
      update_all_groups();
    }
  });
}

WorkbenchCanvas::~WorkbenchCanvas() {
  // QGraphicsScene is a QObject child. If it is deleted in ~QObject after this
  // vtable is already QObject, selectionChanged still invokes
  // on_scene_selection_changed and Qt asserts "destructor may have already run".
  rebuilding_ = true;
  if (!scene_) return;
  disconnect(scene_, nullptr, this, nullptr);
  scene_->blockSignals(true);
  node_items_.clear();
  edge_items_.clear();
  group_items_.clear();
  preview_path_ = nullptr;
  scene_->clear();
  setScene(nullptr);
  delete scene_;
  scene_ = nullptr;
}

void WorkbenchCanvas::set_graph(const WorkbenchGraph* graph, const ComponentCatalog* catalog) {
  graph_ = graph;
  catalog_ = catalog;
  rebuild();
}

void WorkbenchCanvas::set_node_statuses(const std::map<std::string, NodeRunState>& statuses) {
  node_statuses_ = statuses;
  for (auto it = node_items_.cbegin(); it != node_items_.cend(); ++it) {
    const auto st_it = node_statuses_.find(it.key().toStdString());
    it.value()->apply_run_state(st_it == node_statuses_.end() ? NodeRunState::Idle : st_it->second);
  }
}

void WorkbenchCanvas::clear_node_statuses() {
  node_statuses_.clear();
  for (auto* item : node_items_) item->apply_run_state(NodeRunState::Idle);
}

NodeRunState WorkbenchCanvas::node_status(const std::string& node_id) const {
  const auto it = node_statuses_.find(node_id);
  return it == node_statuses_.end() ? NodeRunState::Idle : it->second;
}

void WorkbenchCanvas::rebuild() {
  rebuilding_ = true;
  wiring_ = false;
  preview_path_ = nullptr;
  node_items_.clear();
  edge_items_.clear();
  group_items_.clear();
  scene_->clear();

  if (!graph_ || !catalog_) {
    rebuilding_ = false;
    return;
  }

  // Sub-graph group frames (zValue = 0, behind edges and nodes).
  for (const auto& g : graph_->groups) {
    auto* frame = new QGraphicsRectItem();
    QColor fill(QString::fromStdString(g.color.empty() ? "#3a2e52" : g.color));
    fill.setAlpha(60);
    frame->setBrush(fill);
    frame->setPen(QPen(QColor("#8e7ab5"), 1.5, Qt::DashLine));
    frame->setZValue(0);
    frame->setFlags(QGraphicsItem::ItemIsSelectable);
    frame->setData(0, QString::fromStdString(g.id));

    QFont gfont;
    gfont.setPointSize(8);
    gfont.setBold(true);
    auto* lbl = new QGraphicsSimpleTextItem(
        QString::fromStdString(g.label + " (" + g.id + ")"), frame);
    lbl->setFont(gfont);
    lbl->setBrush(QColor("#d4c6eb"));
    lbl->setData(1, QStringLiteral("group_label"));

    scene_->addItem(frame);
    group_items_.insert(QString::fromStdString(g.id), frame);
  }

  for (const auto& n : graph_->nodes) {
    const ComponentSpec* spec = catalog_->find(n.component_id);
    const auto st_it = node_statuses_.find(n.id);
    const NodeRunState st = (st_it == node_statuses_.end()) ? NodeRunState::Idle : st_it->second;
    auto* item = new WorkbenchNodeItem(this, n, spec, graph_->mode, st);
    scene_->addItem(item);
    node_items_.insert(QString::fromStdString(n.id), item);
  }

  for (const auto& e : graph_->edges) {
    auto* path_item = new QGraphicsPathItem();
    path_item->setPen(QPen(QColor("#cbb87c"), 2.0));
    path_item->setZValue(1);
    path_item->setFlags(QGraphicsItem::ItemIsSelectable);
    path_item->setData(0, QString::fromStdString(e.id));
    if (!e.role.empty()) {
      path_item->setToolTip(
          QString::fromStdString(e.role + ": " + e.from_node + " -> " + e.to_node));
    } else {
      path_item->setToolTip(QString::fromStdString(e.from_node + "." + e.from_port + " -> " +
                                                   e.to_node + "." + e.to_port));
    }
    scene_->addItem(path_item);
    edge_items_.insert(QString::fromStdString(e.id), path_item);
  }

  update_all_edges();
  update_all_groups();
  rebuilding_ = false;
}

void WorkbenchCanvas::update_all_edges() {
  if (!graph_) return;
  for (const auto& e : graph_->edges) {
    auto pit = edge_items_.find(QString::fromStdString(e.id));
    auto fit = node_items_.find(QString::fromStdString(e.from_node));
    auto tit = node_items_.find(QString::fromStdString(e.to_node));
    if (pit == edge_items_.end() || fit == node_items_.end() || tit == node_items_.end()) continue;
    const QPointF p1 = fit.value()->output_anchor(e.from_port);
    const QPointF p2 = tit.value()->input_anchor(e.to_port);
    pit.value()->setPath(make_bezier_path(p1, p2, graph_->mode));
  }
}

void WorkbenchCanvas::update_all_groups() {
  if (!graph_) return;
  for (const auto& g : graph_->groups) {
    auto git = group_items_.find(QString::fromStdString(g.id));
    if (git == group_items_.end()) continue;
    QRectF bounds;
    bool first = true;
    for (const auto& nid : g.node_ids) {
      auto nit = node_items_.find(QString::fromStdString(nid));
      if (nit == node_items_.end()) continue;
      const QRectF r = nit.value()->sceneBoundingRect();
      bounds = first ? r : bounds.united(r);
      first = false;
    }
    if (first) {
      git.value()->setVisible(false);
      continue;
    }
    git.value()->setVisible(true);
    const QRectF padded = bounds.adjusted(-18.0, -28.0, 18.0, 18.0);
    git.value()->setRect(padded);
    for (auto* child : git.value()->childItems()) {
      if (child->data(1).toString() == QStringLiteral("group_label")) {
        child->setPos(padded.left() + 8.0, padded.top() + 5.0);
      }
    }
  }
}

void WorkbenchCanvas::select_node(const std::string& node_id) {
  scene_->clearSelection();
  auto it = node_items_.find(QString::fromStdString(node_id));
  if (it != node_items_.end()) it.value()->setSelected(true);
}

void WorkbenchCanvas::select_nodes(const std::vector<std::string>& node_ids) {
  scene_->clearSelection();
  for (const auto& nid : node_ids) {
    auto it = node_items_.find(QString::fromStdString(nid));
    if (it != node_items_.end()) it.value()->setSelected(true);
  }
}

void WorkbenchCanvas::focus_node(const std::string& node_id) {
  select_node(node_id);
  auto it = node_items_.find(QString::fromStdString(node_id));
  if (it != node_items_.end()) centerOn(it.value());
}

void WorkbenchCanvas::fit_all() {
  if (!scene_->items().isEmpty()) {
    fitInView(scene_->itemsBoundingRect().adjusted(-40, -40, 40, 40), Qt::KeepAspectRatio);
  }
}

std::string WorkbenchCanvas::selected_node_id() const {
  for (auto it = node_items_.cbegin(); it != node_items_.cend(); ++it) {
    if (it.value()->isSelected()) return it.key().toStdString();
  }
  return "";
}

std::vector<std::string> WorkbenchCanvas::selected_node_ids() const {
  std::vector<std::string> out;
  for (auto it = node_items_.cbegin(); it != node_items_.cend(); ++it) {
    if (it.value()->isSelected()) out.push_back(it.key().toStdString());
  }
  return out;
}

std::string WorkbenchCanvas::selected_edge_id() const {
  for (auto it = edge_items_.cbegin(); it != edge_items_.cend(); ++it) {
    if (it.value()->isSelected()) return it.key().toStdString();
  }
  return "";
}

std::string WorkbenchCanvas::selected_group_id() const {
  for (auto it = group_items_.cbegin(); it != group_items_.cend(); ++it) {
    if (it.value()->isSelected()) return it.key().toStdString();
  }
  return "";
}

void WorkbenchCanvas::begin_wire_drag(const std::string& from_node_id,
                                      const std::string& from_port_name,
                                      const QPointF& scene_pos) {
  wiring_ = true;
  wire_from_node_ = from_node_id;
  wire_from_port_ = from_port_name;
  wire_start_pos_ = scene_pos;
  if (preview_path_) {
    scene_->removeItem(preview_path_);
    delete preview_path_;
  }
  preview_path_ = new QGraphicsPathItem();
  preview_path_->setPen(QPen(QColor("#d4af37"), 2.0, Qt::DashLine));
  preview_path_->setZValue(5);
  scene_->addItem(preview_path_);
}

void WorkbenchCanvas::update_wire_drag(const QPointF& scene_pos) {
  if (!wiring_ || !preview_path_ || !graph_) return;
  preview_path_->setPath(make_bezier_path(wire_start_pos_, scene_pos, graph_->mode));
}

void WorkbenchCanvas::finish_wire_drag(const QPointF& scene_pos) {
  if (!wiring_) return;
  wiring_ = false;
  if (preview_path_) {
    scene_->removeItem(preview_path_);
    delete preview_path_;
    preview_path_ = nullptr;
  }
  for (auto* node_item : node_items_) {
    if (node_item->node_id() == wire_from_node_) continue;
    if (auto* pin = node_item->hit_input_pin(scene_pos)) {
      emit edge_requested(QString::fromStdString(wire_from_node_),
                          QString::fromStdString(wire_from_port_),
                          QString::fromStdString(pin->node_id()),
                          QString::fromStdString(pin->port_name()));
      return;
    }
  }
}

void WorkbenchCanvas::on_scene_selection_changed() {
  if (rebuilding_) return;
  const auto nids = selected_node_ids();
  emit selection_changed_count(static_cast<int>(nids.size()));
  if (!nids.empty()) {
    emit node_selected(QString::fromStdString(nids.front()));
    return;
  }
  const std::string eid = selected_edge_id();
  if (!eid.empty()) {
    emit edge_selected(QString::fromStdString(eid));
    return;
  }
  emit node_selected(QString());
}

void WorkbenchCanvas::wheelEvent(QWheelEvent* event) {
  const double factor = event->angleDelta().y() > 0 ? 1.15 : (1.0 / 1.15);
  scale(factor, factor);
  event->accept();
}

void WorkbenchCanvas::keyPressEvent(QKeyEvent* event) {
  if (event->matches(QKeySequence::Undo)) {
    emit undo_requested();
    event->accept();
    return;
  }
  if (event->matches(QKeySequence::Redo)) {
    emit redo_requested();
    event->accept();
    return;
  }
  if (event->matches(QKeySequence::Copy)) {
    emit copy_requested();
    event->accept();
    return;
  }
  if (event->matches(QKeySequence::Paste)) {
    emit paste_requested();
    event->accept();
    return;
  }
  if ((event->modifiers() & Qt::ControlModifier) && event->key() == Qt::Key_G) {
    if (event->modifiers() & Qt::ShiftModifier) {
      emit ungroup_requested();
    } else {
      emit group_requested();
    }
    event->accept();
    return;
  }
  if (event->key() == Qt::Key_Delete || event->key() == Qt::Key_Backspace) {
    emit delete_requested();
    event->accept();
    return;
  }
  QGraphicsView::keyPressEvent(event);
}

void WorkbenchCanvas::mouseMoveEvent(QMouseEvent* event) {
  if (wiring_) {
    update_wire_drag(mapToScene(event->pos()));
    event->accept();
    return;
  }
  QGraphicsView::mouseMoveEvent(event);
}

void WorkbenchCanvas::mouseReleaseEvent(QMouseEvent* event) {
  if (wiring_) {
    finish_wire_drag(mapToScene(event->pos()));
    event->accept();
    return;
  }
  QGraphicsView::mouseReleaseEvent(event);
}

}  // namespace rp::dashboard::workbench
