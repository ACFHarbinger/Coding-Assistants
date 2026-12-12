#include "grid_panes.hpp"

#include <QApplication>
#include <QDrag>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QHBoxLayout>
#include <QMimeData>
#include <QMouseEvent>
#include <QPainter>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <set>

#include "screens/ca_overview/ca_tone.hpp"

namespace rp::dashboard::ca_terminals {

namespace {

QString q(const std::string& s) { return QString::fromStdString(s); }

std::string base_name(const std::string& path) {
  std::string trimmed = path;
  while (trimmed.size() > 1 && (trimmed.back() == '/' || trimmed.back() == '\\')) trimmed.pop_back();
  const std::size_t at = trimmed.find_last_of("/\\");
  return at == std::string::npos ? trimmed : trimmed.substr(at + 1);
}

}  // namespace

// ---- TerminalPane ------------------------------------------------------------------------

TerminalPane::TerminalPane(const NodePtr& leaf, QWidget* parent) : QWidget(parent), leaf_id_(leaf->id) {
  setObjectName("caTerminalsPane");
  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->setSpacing(0);
  title_bar_ = new QWidget(this);
  title_bar_->setObjectName("caTerminalsPaneTitle");
  title_bar_->setCursor(Qt::OpenHandCursor);
  auto* bar = new QHBoxLayout(title_bar_);
  bar->setContentsMargins(6, 3, 6, 3);
  bar->setSpacing(4);
  title_ = new QLabel(title_bar_);
  QFont f = title_->font();
  f.setBold(true);
  title_->setFont(f);
  bar->addWidget(title_);
  state_ = new QLabel(title_bar_);
  state_->setObjectName("mutedLabel");
  bar->addWidget(state_, 1);
  connect_btn_ = new QPushButton(QStringLiteral("Connect"), title_bar_);
  max_btn_ = new QPushButton(QStringLiteral("Maximize"), title_bar_);
  close_btn_ = new QPushButton(QStringLiteral("Close"), title_bar_);
  for (QPushButton* b : {connect_btn_, max_btn_, close_btn_}) bar->addWidget(b);
  layout->addWidget(title_bar_);

  body_ = new QLabel(this);
  body_->setObjectName("mutedLabel");
  body_->setWordWrap(true);
  body_->setAlignment(Qt::AlignCenter);
  body_->setMargin(12);
  layout->addWidget(body_, 1);

  connect(connect_btn_, &QPushButton::clicked, this, &TerminalPane::connect_clicked);
  connect(max_btn_, &QPushButton::clicked, this, &TerminalPane::maximize_clicked);
  connect(close_btn_, &QPushButton::clicked, this, &TerminalPane::close_clicked);
}

void TerminalPane::show_state(const NodePtr& leaf, const std::string& session_id, unsigned spawn_serial,
                              PtyHub* hub, bool busy, bool maximized) {
  const std::string name = display_name(leaf->harness);
  QString title = q(name);
  if (leaf->cwd && !leaf->cwd->empty()) title += QStringLiteral(" · ") + q(base_name(*leaf->cwd));
  title_->setText(title);
  title_->setToolTip(leaf->cwd ? q(*leaf->cwd) : QString());
  max_btn_->setText(maximized ? QStringLiteral("Restore") : QStringLiteral("Maximize"));

  if (leaf->harness == kLlamaCppHarness) {
    connect_btn_->hide();
    const double port = leaf->port.value_or(0);
    const bool port_ok = std::floor(port) == port && port >= 1 && port <= 65535;
    const QString url = port_ok ? q(llamacpp_base_url(static_cast<int>(port))) : QStringLiteral("(no port)");
    const QString model = leaf->model_path ? q(base_name(*leaf->model_path)) : QStringLiteral("(no model)");
    state_->setText(model);
    body_->setText(QStringLiteral("llama-server for %1 at %2.\nCA control runs it, so it keeps running "
                                  "when this window closes; a restored layout does not restart it.")
                       .arg(model, url));
    body_->show();
    if (view_) view_->hide();
    return;
  }

  if (!session_id.empty() && hub) {
    if (!view_) {
      view_ = new TerminalView(this);
      static_cast<QVBoxLayout*>(layout())->addWidget(view_, 1);
      connect(view_, &TerminalView::exited, this, [this](const QString& detail) {
        exit_detail_ = detail;
        state_->setText(detail);
        connect_btn_->setVisible(true);
        connect_btn_->setText(QStringLiteral("Restart"));
        emit session_exited(detail);
      });
    }
    if (attached_ != session_id || attached_serial_ != spawn_serial) {
      attached_ = session_id;
      attached_serial_ = spawn_serial;
      exit_detail_.clear();
      view_->attach(hub, session_id);
      const SessionStatus status = hub->status(session_id);
      if (status.exited && status.exit_detail) exit_detail_ = q(*status.exit_detail);
    }
    body_->hide();
    view_->show();
    state_->setText(exit_detail_.isEmpty() ? QStringLiteral("running") : exit_detail_);
    connect_btn_->setVisible(!exit_detail_.isEmpty());
    connect_btn_->setText(QStringLiteral("Restart"));
    connect_btn_->setEnabled(!busy);
    return;
  }

  if (view_) view_->hide();
  attached_.clear();
  attached_serial_ = 0;
  body_->show();
  connect_btn_->show();
  connect_btn_->setText(QStringLiteral("Connect"));
  connect_btn_->setEnabled(!busy);
  state_->setText(busy ? QStringLiteral("starting…") : QStringLiteral("not connected"));
  body_->setText(QStringLiteral("%1 is not running in this pane. Loading a layout never starts a "
                                "process; press Connect to start it.")
                     .arg(q(name)));
}

// ---- SplitterHandle ----------------------------------------------------------------------

SplitterHandle::SplitterHandle(QWidget* parent, std::function<void(const SplitterHandle*, QPoint)> dragged)
    : QWidget(parent), dragged_(std::move(dragged)) {
  setObjectName("caTerminalsSplitter");
  setToolTip(QStringLiteral("Drag to resize panes"));
}

void SplitterHandle::set_info(const SplitterInfo& info) {
  info_ = info;
  setCursor(info.direction == "row" ? Qt::SplitHCursor : Qt::SplitVCursor);
  setGeometry(info.rect.x, info.rect.y, info.rect.width, info.rect.height);
}

void SplitterHandle::mousePressEvent(QMouseEvent* event) {
  dragging_ = event->button() == Qt::LeftButton;
}

void SplitterHandle::mouseMoveEvent(QMouseEvent* event) {
  if (dragging_ && dragged_) dragged_(this, mapToParent(event->position().toPoint()));
}

void SplitterHandle::mouseReleaseEvent(QMouseEvent*) { dragging_ = false; }

void SplitterHandle::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.fillRect(rect(), QColor(ca_overview_ops::active_palette(this).border));
}

// ---- GridCanvas --------------------------------------------------------------------------

GridCanvas::GridCanvas(TerminalGridModel* model, PtyHub* hub, QWidget* parent)
    : QWidget(parent), model_(model), hub_(hub), policy_(default_browser_policy()) {
  setObjectName("caTerminalsCanvas");
  setAcceptDrops(true);
  setMinimumHeight(240);
  setAttribute(Qt::WA_StyledBackground, true);
  empty_ = new QLabel(this);
  empty_->setObjectName("mutedLabel");
  empty_->setWordWrap(true);
  empty_->setAlignment(Qt::AlignCenter);
  empty_->setText(QStringLiteral(
      "No panes in the grid.\nAdd a harness CLI, a shell, the DeepSeek web GUI or a llama.cpp server "
      "with the buttons above. Drag a title bar onto another pane to move or swap it; drag a "
      "splitter to resize."));
}

GridCanvas::~GridCanvas() {
  // Panes (and their web pages) go before the screen deletes the browser profile.
  for (auto& [id, pane] : panes_) delete pane.data();
  panes_.clear();
}

TerminalPane* GridCanvas::terminal_pane(const std::string& leaf_id) const {
  auto it = panes_.find(leaf_id);
  return it == panes_.end() ? nullptr : qobject_cast<TerminalPane*>(it->second.data());
}

BrowserPane* GridCanvas::browser_pane(const std::string& leaf_id) const {
  auto it = panes_.find(leaf_id);
  return it == panes_.end() ? nullptr : qobject_cast<BrowserPane*>(it->second.data());
}

void GridCanvas::sync() {
  const NodePtr& layout = model_->layout();
  const auto leaves = collect_leaves(layout);
  std::set<std::string> live;
  for (const NodePtr& leaf : leaves) live.insert(leaf->id);
  for (auto it = panes_.begin(); it != panes_.end();) {
    if (live.count(it->first)) {
      ++it;
      continue;
    }
    delete it->second.data();
    it = panes_.erase(it);
  }

  for (const NodePtr& leaf : leaves) {
    const std::string id = leaf->id;
    const bool maximized = model_->maximized() == id;
    if (panes_.count(id)) {
      const bool want_browser = is_browser_leaf(*leaf);
      const bool have_browser = browser_pane(id) != nullptr;
      if (want_browser != have_browser) {
        delete panes_[id].data();
        panes_.erase(id);
      }
    }
    if (!panes_.count(id)) {
      if (is_browser_leaf(*leaf)) {
        BrowserUrlPolicy policy = is_web_harness(leaf->harness) ? web_harness_policy() : policy_;
        auto* pane = new BrowserPane(id, profile_, std::move(policy), this);
        connect(pane, &BrowserPane::url_changed, this,
                [this, id](const QString& url) { model_->set_browser_url(id, url.toStdString()); });
        connect(pane, &BrowserPane::maximize_clicked, this, [this, id] { model_->toggle_maximize(id); });
        connect(pane, &BrowserPane::close_clicked, this, [this, id] { model_->close_pane(id); });
        pane->title_bar()->installEventFilter(this);
        pane->title_bar()->setProperty("leaf_id", q(id));
        panes_[id] = pane;
        const std::string target =
            leaf->url.value_or(is_web_harness(leaf->harness) ? std::string() : std::string(kDeepSeekGuiHome));
        if (!target.empty()) {
          if (pane->has_engine()) pane->navigate(q(target));
          else pane->url_edit()->setText(q(target));
        }
      } else {
        auto* pane = new TerminalPane(leaf, this);
        const std::string harness = leaf->harness;
        connect(pane, &TerminalPane::connect_clicked, this,
                [this, id, harness] { model_->launch_harness(harness, id); });
        connect(pane, &TerminalPane::maximize_clicked, this, [this, id] { model_->toggle_maximize(id); });
        connect(pane, &TerminalPane::close_clicked, this, [this, id] { model_->close_pane(id); });
        connect(pane, &TerminalPane::session_exited, this,
                [this, id](const QString& detail) { model_->note_exit(id, detail.toStdString()); });
        pane->title_bar()->installEventFilter(this);
        pane->title_bar()->setProperty("leaf_id", q(id));
        panes_[id] = pane;
      }
    }
    if (auto* pane = terminal_pane(id)) {
      pane->show_state(leaf, model_->session_for(id), model_->spawn_serial(id), hub_, model_->busy() == id,
                       maximized);
    } else if (auto* bpane = browser_pane(id)) {
      bpane->set_maximized(maximized);
    }
  }
  place();
}

void GridCanvas::place() {
  computed_ = compute_rects(model_->layout(), {0, 0, width(), height()}, 6);
  const std::string& maximized = model_->maximized();
  for (const LeafRect& lr : computed_.leaves) {
    auto it = panes_.find(lr.node->id);
    if (it == panes_.end() || !it->second) continue;
    QWidget* pane = it->second;
    if (!maximized.empty()) {
      if (lr.node->id == maximized) {
        pane->setGeometry(rect());
        pane->show();
        pane->raise();
      } else {
        pane->hide();
      }
      continue;
    }
    pane->setGeometry(lr.rect.x, lr.rect.y, lr.rect.width, lr.rect.height);
    pane->show();
  }

  std::set<std::string> ids;
  for (const SplitterInfo& info : computed_.splitters) {
    ids.insert(info.id);
    SplitterHandle*& handle = splitters_[info.id];
    if (!handle) {
      handle = new SplitterHandle(this, [this](const SplitterHandle* h, QPoint at) {
        const SplitterInfo& s = h->info();
        const Rect& b = s.parent_bounds;
        double ratio = s.direction == "row" ? double(at.x() - b.x - 3) / std::max(1, b.width - 6)
                                            : double(at.y() - b.y - 3) / std::max(1, b.height - 6);
        model_->resize_split(s.id, ratio);
      });
    }
    handle->set_info(info);
    handle->setVisible(maximized.empty());
    handle->raise();
  }
  for (auto it = splitters_.begin(); it != splitters_.end();) {
    if (ids.count(it->first)) {
      ++it;
      continue;
    }
    delete it->second;
    it = splitters_.erase(it);
  }

  empty_->setGeometry(rect().adjusted(24, 24, -24, -24));
  empty_->setVisible(computed_.leaves.empty());
}

void GridCanvas::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  place();
}

std::pair<std::string, DropEdge> GridCanvas::drop_target(QPoint pos) const {
  for (const LeafRect& lr : computed_.leaves) {
    const Rect& r = lr.rect;
    if (pos.x() < r.x || pos.y() < r.y || pos.x() >= r.x + r.width || pos.y() >= r.y + r.height) continue;
    const double rx = double(pos.x() - r.x) / std::max(1, r.width);
    const double ry = double(pos.y() - r.y) / std::max(1, r.height);
    if (rx >= 0.3 && rx <= 0.7 && ry >= 0.3 && ry <= 0.7) return {lr.node->id, DropEdge::kCenter};
    const double left = rx, right = 1 - rx, top = ry, bottom = 1 - ry;
    const double best = std::min({left, right, top, bottom});
    if (best == left) return {lr.node->id, DropEdge::kLeft};
    if (best == right) return {lr.node->id, DropEdge::kRight};
    if (best == top) return {lr.node->id, DropEdge::kTop};
    return {lr.node->id, DropEdge::kBottom};
  }
  return {std::string(), DropEdge::kCenter};
}

bool GridCanvas::eventFilter(QObject* watched, QEvent* event) {
  auto* bar = qobject_cast<QWidget*>(watched);
  if (!bar) return false;
  if (event->type() == QEvent::MouseButtonPress) {
    auto* me = static_cast<QMouseEvent*>(event);
    if (me->button() == Qt::LeftButton) {
      press_pos_ = me->globalPosition().toPoint();
      press_leaf_ = bar->property("leaf_id").toString().toStdString();
    }
  } else if (event->type() == QEvent::MouseMove) {
    auto* me = static_cast<QMouseEvent*>(event);
    if ((me->buttons() & Qt::LeftButton) && !press_leaf_.empty() && model_->maximized().empty() &&
        (me->globalPosition().toPoint() - press_pos_).manhattanLength() >= QApplication::startDragDistance()) {
      const std::string leaf = press_leaf_;
      press_leaf_.clear();
      start_drag(leaf);
      return true;
    }
  } else if (event->type() == QEvent::MouseButtonRelease) {
    press_leaf_.clear();
  }
  return false;
}

void GridCanvas::start_drag(const std::string& leaf_id) {
  auto* drag = new QDrag(this);
  auto* mime = new QMimeData;
  mime->setData(kLeafMime, QByteArray::fromStdString(leaf_id));
  drag->setMimeData(mime);
  drag->exec(Qt::MoveAction);
}

void GridCanvas::dragEnterEvent(QDragEnterEvent* event) {
  if (event->mimeData()->hasFormat(kLeafMime)) event->acceptProposedAction();
}

void GridCanvas::dragMoveEvent(QDragMoveEvent* event) {
  if (event->mimeData()->hasFormat(kLeafMime)) event->acceptProposedAction();
}

void GridCanvas::dropEvent(QDropEvent* event) {
  if (!event->mimeData()->hasFormat(kLeafMime)) return;
  const std::string source = event->mimeData()->data(kLeafMime).toStdString();
  const auto [target, zone] = drop_target(event->position().toPoint());
  if (!target.empty() && target != source) model_->drop(source, target, zone);
  event->acceptProposedAction();
}

}  // namespace rp::dashboard::ca_terminals
