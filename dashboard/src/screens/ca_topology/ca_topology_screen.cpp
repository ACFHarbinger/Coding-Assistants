// Orion Topology: the 3D collaboration graph of agents, messages, goals and Hub wakes.

#include "ca_topology_screen.hpp"

#include <QContextMenuEvent>
#include <QDateTime>
#include <QFrame>
#include <QHeaderView>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QSignalBlocker>
#include <QSplitter>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <memory>
#include <utility>
#include <vector>

#include "net/api_client.hpp"

namespace rp::dashboard::ca_topology {

namespace {

constexpr int kRequestTimeoutMs = 8000;
constexpr int kOrbitIntervalMs = 16;  // about one requestAnimationFrame
constexpr int kDragThresholdPx = 4;
constexpr int kItemPickKind = Qt::UserRole;
constexpr int kItemPickId = Qt::UserRole + 1;

QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QLabel* muted(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  label->setWordWrap(true);
  return label;
}

QString q(const std::string& s) { return QString::fromStdString(s); }

Pick pick_of(const Mark& mark) {
  const bool node = mark.kind == "hub" || mark.kind == "agent";
  return Pick{node ? DrawKind::kNode : DrawKind::kLink, mark.id};
}

// What the React view's requests return, gathered until every reply is in.
struct PendingRead {
  int generation = 0;
  int remaining = 0;
  QString error;
  TopologyData data;
  std::vector<std::optional<Budget>> budgets;
};

}  // namespace

// ==================================================================== widget

CaTopologyWidget::CaTopologyWidget(QWidget* parent, CanvasBackend backend) : QWidget(parent) {
  orbit_timer_.setInterval(kOrbitIntervalMs);
  connect(&orbit_timer_, &QTimer::timeout, this, [this] {
    camera_ = orbit_step(camera_);
    if (canvas_) canvas_->update();
  });
  build_ui(backend);
}

CaTopologyWidget::~CaTopologyWidget() {
  // The canvas calls back into this object (hide, leave); delete it while this half of
  // the object still exists, not later among QWidget's children.
  orbit_timer_.stop();
  QWidget* canvas = canvas_;
  canvas_ = nullptr;
  delete canvas;
}

void CaTopologyWidget::build_ui(CanvasBackend backend) {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh(); });
  layout->addWidget(status_strip_);

  // --- Header: title, window, filter chip, orbit --------------------------
  auto* header = new QFrame(this);
  header->setObjectName("statCard");
  auto* header_layout = new QVBoxLayout(header);
  auto* title_row = new QHBoxLayout();
  title_row->addWidget(card_title(header, QStringLiteral("Orion Hub Topology: 3D collaboration")), 1);

  filter_chip_ = new QPushButton(header);
  filter_chip_->setObjectName("caTopologyFilterChip");
  filter_chip_->setToolTip(QStringLiteral("Clear the agent filter"));
  filter_chip_->setVisible(false);
  connect(filter_chip_, &QPushButton::clicked, this, [this] { set_agent_filter(std::nullopt); });
  title_row->addWidget(filter_chip_);

  title_row->addWidget(new QLabel(QStringLiteral("Window"), header));
  window_box_ = new QComboBox(header);
  window_box_->setObjectName("caTopologyWindowBox");
  for (WindowPreset preset : window_presets()) {
    window_box_->addItem(q(window_id(preset)), q(window_id(preset)));
  }
  window_box_->setCurrentText(q(window_id(window_)));
  connect(window_box_, &QComboBox::currentIndexChanged, this, [this](int) {
    if (auto preset = parse_window(window_box_->currentData().toString().toStdString())) set_window(*preset);
  });
  title_row->addWidget(window_box_);

  orbit_btn_ = new QPushButton(QStringLiteral("Cinematic orbit"), header);
  orbit_btn_->setObjectName("caTopologyOrbitButton");
  orbit_btn_->setCheckable(true);
  connect(orbit_btn_, &QPushButton::toggled, this, [this](bool on) { set_orbit(on); });
  title_row->addWidget(orbit_btn_);

  reset_btn_ = new QPushButton(QStringLiteral("Reset view"), header);
  reset_btn_->setObjectName("caTopologyResetButton");
  connect(reset_btn_, &QPushButton::clicked, this, [this] { reset_camera(); });
  title_row->addWidget(reset_btn_);

  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), header);
  refresh_btn_->setObjectName("caTopologyRefreshButton");
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  title_row->addWidget(refresh_btn_);
  header_layout->addLayout(title_row);

  subtitle_label_ = muted(header, QString());
  subtitle_label_->setObjectName("caTopologySubtitle");
  header_layout->addWidget(subtitle_label_);
  auto* hint = muted(header, QStringLiteral(
      "Drag to orbit, scroll to zoom, double-click to reset. Click a node or link for its "
      "value, window and provenance; right-click filters to that agent."));
  header_layout->addWidget(hint);
  layout->addWidget(header);

  // --- Canvas and readout -----------------------------------------------------
  auto* splitter = new QSplitter(Qt::Vertical, this);
  splitter->setObjectName("caTopologySplitter");
  splitter->setChildrenCollapsible(false);
  canvas_ = make_canvas(this, backend, splitter, &uses_opengl_);
  splitter->addWidget(canvas_);

  auto* readout = new QFrame(splitter);
  readout->setObjectName("statCard");
  auto* readout_layout = new QVBoxLayout(readout);
  readout_label_ = new QLabel(QStringLiteral("Hover a node or link."), readout);
  readout_label_->setObjectName("caTopologyReadout");
  readout_label_->setWordWrap(true);
  readout_layout->addWidget(readout_label_);
  detail_label_ = muted(readout, QString());
  detail_label_->setObjectName("caTopologyDetail");
  detail_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  readout_layout->addWidget(detail_label_);
  auto* marks_row = new QHBoxLayout();
  marks_row->addWidget(card_title(readout, QStringLiteral("Marks")));
  updated_label_ = muted(readout, QString());
  updated_label_->setObjectName("caTopologyUpdated");
  updated_label_->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
  marks_row->addWidget(updated_label_, 1);
  readout_layout->addLayout(marks_row);
  marks_list_ = new QTreeWidget(readout);
  marks_list_->setObjectName("caTopologyMarks");
  marks_list_->setAccessibleName(QStringLiteral("3D collaboration marks"));
  marks_list_->setRootIsDecorated(false);
  marks_list_->setColumnCount(4);
  marks_list_->setHeaderLabels({QStringLiteral("Mark"), QStringLiteral("Value"), QStringLiteral("Window"),
                                QStringLiteral("Provenance")});
  marks_list_->header()->setStretchLastSection(true);
  marks_list_->setContextMenuPolicy(Qt::CustomContextMenu);
  marks_list_->setMinimumHeight(90);
  connect(marks_list_, &QTreeWidget::itemClicked, this, [this](QTreeWidgetItem* item, int) {
    const auto kind = static_cast<DrawKind>(item->data(0, kItemPickKind).toInt());
    activate(Pick{kind, item->data(0, kItemPickId).toString().toStdString()}, Qt::LeftButton);
  });
  connect(marks_list_, &QTreeWidget::customContextMenuRequested, this, [this](const QPoint& pos) {
    if (QTreeWidgetItem* item = marks_list_->itemAt(pos)) {
      const auto kind = static_cast<DrawKind>(item->data(0, kItemPickKind).toInt());
      activate(Pick{kind, item->data(0, kItemPickId).toString().toStdString()}, Qt::RightButton);
    }
  });
  readout_layout->addWidget(marks_list_, 1);
  splitter->addWidget(readout);
  splitter->setStretchFactor(0, 3);
  splitter->setStretchFactor(1, 1);
  splitter->setSizes({560, 300});
  layout->addWidget(splitter, 1);

  rebuild();
}

void CaTopologyWidget::set_api(rp::dashboard::ApiClient* api) {
  if (api_ == api) return;
  api_ = api;
  // Replies still due from the old client belong to an older read: drop them.
  ++generation_;
  if (in_flight_) {
    in_flight_ = false;
    refresh_btn_->setEnabled(true);
    status_strip_->clear();
  }
}

void CaTopologyWidget::fail(const QString& message) {
  in_flight_ = false;
  refresh_btn_->setEnabled(true);
  // The shared strip's error hint names Rogue Play's `just art-serve`; this one names CA's.
  status_strip_->set_empty(QStringLiteral("Could not read CA control: ") + message,
                           QStringLiteral("Start or attach CA control on the Server screen, then Refresh."));
}

void CaTopologyWidget::refresh() {
  if (!api_ || in_flight_) return;
  in_flight_ = true;
  refresh_btn_->setEnabled(false);
  status_strip_->set_loading(QStringLiteral("Reading agents, messages and wakes..."));
  const int generation = ++generation_;

  auto get = [this](const std::string& path, std::function<void(const ApiResponse&)> done) {
    api_->send(ApiRequest{"GET", q(path), {}, {}, {}, kRequestTimeoutMs, false}, this, std::move(done));
  };
  auto reply_error = [](const ApiResponse& res) {
    if (!res.transport_error.isEmpty()) return res.transport_error;
    return res.error.isEmpty() ? QStringLiteral("HTTP %1").arg(res.status) : res.error;
  };

  get("/ca/agents", [this, generation, get, reply_error](const ApiResponse& res) {
    if (generation != generation_) return;
    std::vector<Agent> agents;
    std::string error;
    if (!res.ok) return fail(QStringLiteral("GET /ca/agents: ") + reply_error(res));
    if (!parse_agents(res.raw_body.toStdString(), agents, &error)) return fail(q(error));

    auto pending = std::make_shared<PendingRead>();
    pending->generation = generation;
    pending->data.agents = agents;
    pending->budgets.resize(agents.size());
    pending->remaining = 3 + static_cast<int>(agents.size());
    auto finish = [this, pending]() {
      if (pending->generation != generation_ || --pending->remaining > 0) return;
      if (!pending->error.isEmpty()) return fail(pending->error);
      for (const auto& b : pending->budgets)
        if (b) pending->data.budgets.push_back(*b);
      in_flight_ = false;
      refresh_btn_->setEnabled(true);
      status_strip_->clear();
      set_data(std::move(pending->data), QDateTime::currentMSecsSinceEpoch());
    };
    // Each reply: parse it into `pending`, or keep the first error.
    auto read = [pending, finish, reply_error](const char* path, auto parse) {
      return [pending, finish, reply_error, path, parse](const ApiResponse& res) {
        std::string error;
        if (!res.ok) {
          if (pending->error.isEmpty()) pending->error = QStringLiteral("GET %1: ").arg(path) + reply_error(res);
        } else if (!parse(res.raw_body.toStdString(), error)) {
          if (pending->error.isEmpty()) pending->error = q(error);
        }
        finish();
      };
    };
    get("/ca/metrics", read("/ca/metrics", [pending](const std::string& body, std::string& e) {
          return parse_metrics(body, pending->data.metrics, &e);
        }));
    get("/ca/messages", read("/ca/messages", [pending](const std::string& body, std::string& e) {
          return parse_messages(body, pending->data.messages, &e);
        }));
    get("/ca/wakes", read("/ca/wakes", [pending](const std::string& body, std::string& e) {
          return parse_wakes(body, pending->data.wakes, &e);
        }));
    for (std::size_t i = 0; i < agents.size(); ++i) {
      get(budget_path(agents[i].id), read("/ca/budget", [pending, i](const std::string& body, std::string& e) {
            return parse_budget(body, pending->budgets[i], &e);
          }));
    }
  });
}

void CaTopologyWidget::set_data(TopologyData data, int64_t now_ms) {
  data_ = std::move(data);
  now_ms_ = now_ms;
  loaded_ = true;
  updated_label_->setText(QStringLiteral("Read at ") +
                          QDateTime::fromMSecsSinceEpoch(now_ms).toString(QStringLiteral("HH:mm:ss")));
  rebuild();
}

void CaTopologyWidget::set_window(WindowPreset preset) {
  if (window_ == preset && window_box_->currentData().toString() == q(window_id(preset))) return;
  window_ = preset;
  {
    const QSignalBlocker block(window_box_);
    window_box_->setCurrentIndex(window_box_->findData(q(window_id(preset))));
  }
  // React captures `now` again when the window changes.
  if (loaded_) now_ms_ = std::max<int64_t>(now_ms_, QDateTime::currentMSecsSinceEpoch());
  rebuild();
}

void CaTopologyWidget::set_agent_filter(const std::optional<std::string>& agent_id) {
  filter_ = agent_id;
  rebuild();
}

void CaTopologyWidget::set_orbit(bool on) {
  orbit_ = on;
  if (orbit_btn_->isChecked() != on) {
    const QSignalBlocker block(orbit_btn_);
    orbit_btn_->setChecked(on);
  }
  sync_orbit();
}

void CaTopologyWidget::sync_orbit() {
  // Qt has no reduced-motion query; the loop runs only while the toggle is on and the
  // canvas is on screen.
  const bool allowed = orbit_loop_allowed(orbit_, canvas_visible_ && isVisible(), false);
  if (allowed && !orbit_timer_.isActive()) orbit_timer_.start();
  if (!allowed && orbit_timer_.isActive()) orbit_timer_.stop();
}

void CaTopologyWidget::set_camera(const Camera& camera) {
  camera_ = camera;
  canvas_->update();
}

void CaTopologyWidget::reset_camera() {
  auto_fit_ = true;
  set_camera(default_camera());
}

void CaTopologyWidget::zoom_by(double wheel_steps) {
  if (auto_fit_) {
    camera_ = camera_for(canvas_->size());
    auto_fit_ = false;
  }
  set_camera(zoom_camera(camera_, wheel_steps));
}

Camera CaTopologyWidget::camera_for(const QSize& size) const {
  return auto_fit_ ? fit_camera(camera_, size.width(), size.height()) : camera_;
}

void CaTopologyWidget::rebuild() {
  view_ = build_view(data_, window_, now_ms_, filter_);
  subtitle_label_->setText(q(view_.subtitle));

  if (filter_) {
    std::string name = *filter_;
    for (const Agent& a : data_.agents)
      if (a.id == *filter_ && !a.display_name.empty()) name = a.display_name;
    filter_chip_->setText(QStringLiteral("Agent: %1  ✕").arg(q(name)));
    filter_chip_->setVisible(true);
  } else {
    filter_chip_->setVisible(false);
  }

  // A selection that left the graph is dropped.
  if (selected_ && !mark_for(view_.graph, *selected_)) selected_.reset();
  if (hover_ && !mark_for(view_.graph, *hover_)) hover_.reset();

  marks_list_->clear();
  // One row per node and edge, named by what it belongs to (React lists bare marks).
  auto add_row = [this](const std::string& name, const Mark& mark) {
    auto* item = new QTreeWidgetItem(marks_list_);
    item->setText(0, q(name + " \xC2\xB7 " + mark.label));
    item->setText(1, q(format_mark_value(mark)));
    item->setText(2, q(mark.bucket));
    item->setText(3, q(provenance_name(mark.provenance)));
    const Pick pick = pick_of(mark);
    item->setData(0, kItemPickKind, static_cast<int>(pick.kind));
    item->setData(0, kItemPickId, q(pick.id));
    item->setToolTip(0, q(mark_readout(mark)));
  };
  for (const GraphNode& n : view_.graph.nodes) add_row(n.label, n.mark);
  for (const GraphEdge& e : view_.graph.edges) add_row(e.label, e.mark);
  for (int col = 0; col < 3; ++col) marks_list_->resizeColumnToContents(col);
  show_detail();
  canvas_->update();
}

void CaTopologyWidget::show_detail() {
  if (!selected_) {
    detail_label_->setText(loaded_ || !view_.graph.nodes.empty()
                               ? QStringLiteral("Nothing selected.")
                               : QStringLiteral("Not read yet. Open the screen or press Refresh."));
    return;
  }
  QStringList lines;
  if (selected_->kind == DrawKind::kNode) {
    for (const GraphNode& n : view_.graph.nodes) {
      if (n.id != selected_->id) continue;
      lines << q(n.label + " \xC2\xB7 " + n.role);
      lines << q(n.metric_label + ": " + n.metric);
      QStringList data;
      for (const auto& [key, value] : n.data) data << q(key + ": " + value);
      if (!data.isEmpty()) lines << data.join(QStringLiteral(" · "));
      lines << q(mark_readout(n.mark));
    }
  } else {
    for (const GraphEdge& e : view_.graph.edges) {
      if (e.id != selected_->id) continue;
      lines << q(e.label) + (e.active ? QStringLiteral(" · pending") : QString());
      lines << q(mark_readout(e.mark));
      if (!e.mark.target_id.empty()) lines << q("Latest " + e.mark.target_kind + ": " + e.mark.target_id);
    }
  }
  detail_label_->setText(lines.join(QStringLiteral("\n")));
}

void CaTopologyWidget::activate(const Pick& pick, Qt::MouseButton button) {
  const Mark* mark = mark_for(view_.graph, pick);
  if (!mark) return;
  if (button == Qt::RightButton) {
    if (!mark->agent_id.empty()) set_agent_filter(mark->agent_id);
    return;
  }
  selected_ = pick;
  for (int row = 0; row < marks_list_->topLevelItemCount(); ++row) {
    QTreeWidgetItem* item = marks_list_->topLevelItem(row);
    if (item->data(0, kItemPickId).toString() == q(pick.id) &&
        item->data(0, kItemPickKind).toInt() == static_cast<int>(pick.kind)) {
      const QSignalBlocker block(marks_list_);
      marks_list_->setCurrentItem(item);
    }
  }
  show_detail();
  canvas_->update();
}

const ThemePalette& CaTopologyWidget::palette() const {
  for (const QWidget* w = this; w; w = w->parentWidget()) {
    const QVariant theme = w->property("theme_id");
    if (theme.isValid()) return rp::dashboard::palette_for(theme.toString().toStdString());
  }
  return rp::dashboard::palette_for("velvet");
}

PaintState CaTopologyWidget::paint_state() const {
  PaintState state;
  state.palette = &palette();
  state.hover = hover_;
  state.selected = selected_;
  if (view_.empty_roster) {
    state.empty_text = loaded_ ? QStringLiteral("No workspace agents enrolled.")
                               : QStringLiteral("Not read yet. Open the screen or press Refresh.");
  }
  return state;
}

QImage CaTopologyWidget::render_image(const QSize& size) const {
  return render_topology(size, view_.scene, camera_for(size), paint_state());
}

std::optional<Pick> CaTopologyWidget::pick_at_point(const QPoint& pos) const {
  if (view_.empty_roster) return std::nullopt;
  const Frame frame = project_scene(view_.scene, camera_for(canvas_->size()), canvas_->width(), canvas_->height(), 0);
  return pick_at(view_.scene, frame, pos.x(), pos.y());
}

// ---------------------------------------------------------------- CanvasDelegate

void CaTopologyWidget::paint_canvas(QPainter& painter, const QSize& size) {
  paint_topology(painter, size, view_.scene, camera_for(size), paint_state());
}

void CaTopologyWidget::canvas_mouse_press(QMouseEvent* event) {
  if (event->button() != Qt::LeftButton) return;
  press_pos_ = event->position().toPoint();
  last_drag_pos_ = *press_pos_;
  dragging_ = false;
}

void CaTopologyWidget::canvas_mouse_move(QMouseEvent* event) {
  const QPoint pos = event->position().toPoint();
  if (press_pos_ && (event->buttons() & Qt::LeftButton)) {
    if (!dragging_ && (pos - *press_pos_).manhattanLength() >= kDragThresholdPx) dragging_ = true;
    if (dragging_) {
      const QPoint delta = pos - last_drag_pos_;
      last_drag_pos_ = pos;
      set_camera(drag_camera(camera_, delta.x(), delta.y()));
      return;
    }
  }
  const std::optional<Pick> hit = pick_at_point(pos);
  const bool changed = hit.has_value() != hover_.has_value() || (hit && hover_ && (hit->id != hover_->id || hit->kind != hover_->kind));
  if (!changed) return;
  hover_ = hit;
  const Mark* mark = hit ? mark_for(view_.graph, *hit) : nullptr;
  readout_label_->setText(mark ? q(mark_readout(*mark)) : QStringLiteral("Hover a node or link."));
  canvas_->setCursor(hit ? Qt::PointingHandCursor : Qt::OpenHandCursor);
  canvas_->update();
}

void CaTopologyWidget::canvas_mouse_release(QMouseEvent* event) {
  if (event->button() != Qt::LeftButton || !press_pos_) return;
  const bool was_drag = dragging_;
  press_pos_.reset();
  dragging_ = false;
  if (was_drag) return;
  if (auto hit = pick_at_point(event->position().toPoint())) activate(*hit, Qt::LeftButton);
}

void CaTopologyWidget::canvas_double_click(QMouseEvent* event) {
  if (event->button() == Qt::LeftButton && !pick_at_point(event->position().toPoint())) reset_camera();
}

void CaTopologyWidget::canvas_wheel(QWheelEvent* event) {
  const double steps = event->angleDelta().y() / 120.0;
  if (steps != 0.0) zoom_by(steps);
  event->accept();
}

void CaTopologyWidget::canvas_context_menu(QContextMenuEvent* event) {
  if (auto hit = pick_at_point(event->pos())) activate(*hit, Qt::RightButton);
  event->accept();
}

void CaTopologyWidget::canvas_key(QKeyEvent* event) {
  switch (event->key()) {
    case Qt::Key_Left: set_camera(drag_camera(camera_, -20, 0)); break;
    case Qt::Key_Right: set_camera(drag_camera(camera_, 20, 0)); break;
    case Qt::Key_Up: set_camera(drag_camera(camera_, 0, -10)); break;
    case Qt::Key_Down: set_camera(drag_camera(camera_, 0, 10)); break;
    case Qt::Key_Plus:
    case Qt::Key_Equal: zoom_by(1); break;
    case Qt::Key_Minus: zoom_by(-1); break;
    case Qt::Key_0: reset_camera(); break;
    case Qt::Key_O: set_orbit(!orbit_); break;
    default: event->ignore(); return;
  }
  event->accept();
}

void CaTopologyWidget::canvas_leave() {
  if (!hover_ || !canvas_) return;
  hover_.reset();
  readout_label_->setText(QStringLiteral("Hover a node or link."));
  canvas_->update();
}

void CaTopologyWidget::canvas_visibility(bool visible) {
  canvas_visible_ = visible && canvas_ != nullptr;
  sync_orbit();
}

// ==================================================================== screen

CaTopologyScreen::CaTopologyScreen(QWidget* parent, CanvasBackend backend) {
  widget_ = new CaTopologyWidget(parent, backend);
}

rp::dashboard::ScreenDescriptor CaTopologyScreen::descriptor() const {
  return {kScreenId, "Orion Topology", "Agents",
          "3D graph of agents, messages, goals and Hub wakes"};
}

void CaTopologyScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaTopologyScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("window"); it != request.params.end()) {
    if (auto preset = parse_window(it->second)) widget_->set_window(*preset);
  }
  if (auto it = request.params.find("agent"); it != request.params.end() && !it->second.empty()) {
    widget_->set_agent_filter(it->second);
  }
  widget_->refresh();
}

void CaTopologyScreen::on_deactivated() { widget_->set_orbit(false); }

std::vector<rp::dashboard::ScreenCommand> CaTopologyScreen::commands() {
  auto* w = widget_;
  return {
      {"ca-topology.refresh", "Refresh the topology", "Agents", "F5 / Ctrl+R",
       "topology orion graph agents messages wakes refresh", [w]() { w->refresh(); }},
      {"ca-topology.orbit", "Toggle the cinematic orbit", "Agents", "O", "orbit rotate 3d camera",
       [w]() { w->set_orbit(!w->orbit_running()); }},
      {"ca-topology.reset-view", "Reset the topology camera", "Agents", "0", "camera reset view zoom",
       [w]() { w->reset_camera(); }},
      {"ca-topology.clear-filter", "Clear the topology agent filter", "Agents", "", "filter agent clear",
       [w]() { w->set_agent_filter(std::nullopt); }},
  };
}

std::vector<rp::dashboard::ShortcutHint> CaTopologyScreen::shortcuts() const {
  return {
      {"Drag", "Orbit the camera", "Canvas"},
      {"Wheel / + / -", "Zoom", "Canvas"},
      {"Arrows", "Orbit in steps", "Canvas"},
      {"0 / double-click", "Reset the camera", "Canvas"},
      {"O", "Cinematic orbit on or off", "Canvas"},
      {"Right-click", "Filter to that agent", "Canvas"},
  };
}

}  // namespace rp::dashboard::ca_topology
