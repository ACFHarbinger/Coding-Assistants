#include "kanban_board.hpp"

#include <QApplication>
#include <QDateTime>
#include <QDrag>
#include <QDragEnterEvent>
#include <QDragMoveEvent>
#include <QDropEvent>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMimeData>
#include <QMouseEvent>
#include <QVBoxLayout>

#include "bus_row_style.hpp"
#include "core/json/json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "net/api_client.hpp"
#endif

namespace rp::dashboard::bus {

namespace {

QString qs(const std::string& s) { return QString::fromStdString(s); }

constexpr int kRefreshMs = 60 * 1000;
constexpr int kColumnWidth = 250;

std::string mime_id(const QMimeData* mime) {
  if (!mime || !mime->hasFormat(kKanbanCardMime)) return {};
  return mime->data(kKanbanCardMime).toStdString();
}

}  // namespace

// ---- card ----------------------------------------------------------------------

KanbanCardWidget::KanbanCardWidget(const KanbanCard& card, QWidget* parent)
    : QFrame(parent), id_(card.id), movable_(card.movable) {
  setObjectName("kanbanCard");
  setProperty("card_id", qs(card.id));
  setStyleSheet(card_style_sheet(card.agent, card.stale));
  setCursor(movable_ ? Qt::OpenHandCursor : Qt::ArrowCursor);
  if (!card.url.empty()) setToolTip(qs(card.url));

  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(6, 4, 6, 4);
  layout->setSpacing(2);

  auto* top = new QHBoxLayout();
  auto* title = new QLabel(qs(card.title), this);
  title->setObjectName("kanbanCardTitle");
  title->setWordWrap(true);
  QFont bold = title->font();
  bold.setBold(true);
  title->setFont(bold);
  top->addWidget(title, 1);
  if (card.stale) {
    auto* badge = new QLabel("STALE", this);
    badge->setObjectName("kanbanStaleBadge");
    badge->setStyleSheet(stale_badge_style_sheet());
    top->addWidget(badge, 0, Qt::AlignTop);
  }
  layout->addLayout(top);

  std::string meta = card_meta_line(card);
  if (card.kind == "bus") meta = meta.empty() ? "bus task" : "bus task · " + meta;
  if (!meta.empty()) {
    auto* m = new QLabel(qs(meta), this);
    m->setObjectName("kanbanCardMeta");
    layout->addWidget(m);
  }
  if (!card.labels.empty()) {
    QStringList labels;
    for (const auto& l : card.labels) labels << qs(l);
    auto* l = new QLabel(labels.join(", "), this);
    l->setObjectName("kanbanCardLabels");
    l->setTextFormat(Qt::PlainText);
    l->setWordWrap(true);
    layout->addWidget(l);
  }
  if (card.kind == "github") {
    const auto updated = QDateTime::fromString(qs(card.updated_at), Qt::ISODate);
    if (updated.isValid()) {
      auto* time = new QLabel(updated.toUTC().toString("'Updated' yyyy-MM-dd HH:mm 'UTC'"), this);
      time->setObjectName("kanbanCardUpdated");
      layout->addWidget(time);
    }
  }
  if (!card.agent.empty()) {
    auto* a = new QLabel(qs(card.agent), this);
    a->setObjectName("kanbanCardAgent");
    layout->addWidget(a);
  }
}

void KanbanCardWidget::mousePressEvent(QMouseEvent* event) {
  if (event->button() == Qt::LeftButton) press_pos_ = event->pos();
  QFrame::mousePressEvent(event);
}

void KanbanCardWidget::mouseMoveEvent(QMouseEvent* event) {
  if (!movable_ || !(event->buttons() & Qt::LeftButton) ||
      (event->pos() - press_pos_).manhattanLength() < QApplication::startDragDistance()) {
    QFrame::mouseMoveEvent(event);
    return;
  }
  auto* mime = new QMimeData();
  mime->setData(kKanbanCardMime, QByteArray::fromStdString(id_));
  auto* drag = new QDrag(this);
  drag->setMimeData(mime);
  drag->setPixmap(grab());
  drag->setHotSpot(event->pos());
  const DragFn cb = drag_cb_;  // the card may be gone once exec() returns
  if (cb) cb(true);
  drag->exec(Qt::MoveAction);
  if (cb) cb(false);
}

// ---- column --------------------------------------------------------------------

KanbanColumnWidget::KanbanColumnWidget(const KanbanColumn& column, AcceptFn accept, DropFn drop,
                                       QWidget* parent)
    : QFrame(parent), name_(column.name), accept_(std::move(accept)), drop_(std::move(drop)) {
  setObjectName("kanbanColumn");
  setFrameShape(QFrame::StyledPanel);
  setAcceptDrops(true);
  setFixedWidth(kColumnWidth);

  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(6, 6, 6, 6);
  auto* header = new QLabel(
      QString("%1 (%2)").arg(qs(column.name)).arg(static_cast<int>(column.cards.size())), this);
  header->setObjectName("kanbanColumnHeader");
  QFont bold = header->font();
  bold.setBold(true);
  header->setFont(bold);
  layout->addWidget(header);

  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  auto* body = new QWidget(scroll);
  cards_ = new QVBoxLayout(body);
  cards_->setContentsMargins(0, 0, 0, 0);
  cards_->setSpacing(6);
  cards_->addStretch();
  scroll->setWidget(body);
  layout->addWidget(scroll, 1);
}

void KanbanColumnWidget::dragEnterEvent(QDragEnterEvent* event) {
  const std::string id = mime_id(event->mimeData());
  if (!id.empty() && accept_ && accept_(id)) {
    event->acceptProposedAction();
  } else {
    event->ignore();
  }
}

void KanbanColumnWidget::dragMoveEvent(QDragMoveEvent* event) {
  const std::string id = mime_id(event->mimeData());
  if (!id.empty() && accept_ && accept_(id)) {
    event->acceptProposedAction();
  } else {
    event->ignore();
  }
}

void KanbanColumnWidget::dropEvent(QDropEvent* event) {
  const std::string id = mime_id(event->mimeData());
  if (id.empty() || !accept_ || !accept_(id)) {
    event->ignore();
    return;
  }
  event->acceptProposedAction();
  if (drop_) drop_(id);
}

// ---- board ---------------------------------------------------------------------

KanbanBoard::KanbanBoard(QWidget* parent) : QWidget(parent) {
  auto* layout = new QVBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);

  auto* bar = new QHBoxLayout();
  refresh_btn_ = new QPushButton("Refresh board", this);
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { reload(); });
  bar->addWidget(refresh_btn_);
  summary_ = new QLabel("Board not loaded yet.", this);
  bar->addWidget(summary_, 1);
  layout->addLayout(bar);

  notice_ = new QLabel(this);
  notice_->setObjectName("kanbanNotice");
  notice_->setWordWrap(true);
  notice_->hide();
  layout->addWidget(notice_);

  error_ = new QLabel(this);
  error_->setObjectName("kanbanError");
  error_->setWordWrap(true);
  error_->hide();
  layout->addWidget(error_);

  scroll_ = new QScrollArea(this);
  scroll_->setWidgetResizable(true);
  strip_ = new QWidget(scroll_);
  strip_layout_ = new QHBoxLayout(strip_);
  strip_layout_->setContentsMargins(0, 0, 0, 0);
  strip_layout_->setSpacing(8);
  strip_layout_->addStretch();
  scroll_->setWidget(strip_);
  layout->addWidget(scroll_, 1);

  refresh_timer_ = new QTimer(this);
  refresh_timer_->setInterval(kRefreshMs);
  connect(refresh_timer_, &QTimer::timeout, this, [this] {
    if (isVisible() && !move_in_flight_ && !drag_active_) reload();
  });
}

void KanbanBoard::set_api(ApiClient* api) {
  api_ = api;
  if (api_) {
    refresh_timer_->start();
  } else {
    refresh_timer_->stop();
  }
}

void KanbanBoard::set_move_handler(MoveHandler handler) { move_handler_ = std::move(handler); }

void KanbanBoard::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json("/board/project", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      show_load_error("Project board unavailable (" +
                      (resp.error.isEmpty() ? QStringLiteral("no reply") : resp.error) + ")");
      return;
    }
    json_lite::Value root;
    ProjectBoard board;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root) ||
        !parse_project_board(root, board)) {
      show_load_error("Project board: unexpected reply");
      return;
    }
    set_board(board);
  });
#endif
}

void KanbanBoard::set_board(const ProjectBoard& board) {
  if (drag_active_) {
    pending_board_ = board;
    has_pending_board_ = true;
    return;
  }
  board_ = board;
  loaded_ = true;
  error_->clear();
  error_->hide();
  render();
}

void KanbanBoard::set_drag_active(bool active) {
  drag_active_ = active;
  if (!active && has_pending_board_) {
    has_pending_board_ = false;
    set_board(pending_board_);
  }
}

void KanbanBoard::show_load_error(const QString& error) {
  error_->setText(error);
  error_->show();
  if (!loaded_) summary_->setText("Board not loaded.");
}

bool KanbanBoard::request_move(const std::string& id, const std::string& status) {
  if (move_in_flight_) return false;
  if (!can_drop(board_, id, status)) {
    const KanbanCard* card = find_card(board_, id);
    if (card && !card->movable) {
      error_->setText("Bus tasks move on the bus, not here.");
      error_->show();
    }
    return false;
  }
  send_move(id, status);
  return true;
}

void KanbanBoard::send_move(const std::string& id, const std::string& status) {
  last_move_body_ = move_request_body(id, status);
  move_in_flight_ = true;
  error_->setText(qs("Moving to " + status + "…"));
  error_->show();
  if (move_handler_) {
    move_handler_(id, status);
    return;
  }
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) {
    move_in_flight_ = false;
    return;
  }
  const QJsonObject payload =
      QJsonDocument::fromJson(QByteArray::fromStdString(last_move_body_)).object();
  api_->post_json("/board/project/move", payload, [this](const ApiResponse& resp) {
    json_lite::Value root;
    json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root);
    MoveReply reply = parse_move_reply(resp.status, root);
    if (!reply.ok && root.string_or("error").empty() && !resp.error.isEmpty()) {
      reply.error = resp.error.toStdString();
    }
    apply_move_reply(reply);
  });
#else
  move_in_flight_ = false;
#endif
}

void KanbanBoard::apply_move_reply(const MoveReply& reply) {
  move_in_flight_ = false;
  if (!reply.ok) {
    // Snap back: the board was never changed locally, so redraw it as it was.
    render();
    error_->setText(qs("Move refused: " + reply.error));
    error_->show();
    return;
  }
  if (reply.has_board) {
    set_board(reply.board);
  } else {
    error_->hide();
    reload();
  }
}

std::vector<std::string> KanbanBoard::column_card_ids(int i) const {
  std::vector<std::string> ids;
  auto* layout = column_widget(i)->cards_layout();
  for (int k = 0; k < layout->count(); ++k) {
    if (auto* card = qobject_cast<KanbanCardWidget*>(layout->itemAt(k)->widget())) {
      ids.push_back(card->card_id());
    }
  }
  return ids;
}

KanbanCardWidget* KanbanBoard::card_widget(const std::string& id) const {
  return cards_.value(qs(id), nullptr);
}

void KanbanBoard::render() {
  for (auto* col : columns_) {
    strip_layout_->removeWidget(col);
    col->deleteLater();
  }
  columns_.clear();
  cards_.clear();

  summary_->setText(qs(kanban_summary_line(board_)));
  const std::string notice = board_notice_line(board_);
  notice_->setText(qs(notice));
  notice_->setVisible(!notice.empty());

  for (const auto& column : board_.columns) {
    const std::string name = column.name;
    auto* col = new KanbanColumnWidget(
        column, [this, name](const std::string& id) { return can_drop(board_, id, name); },
        [this, name](const std::string& id) { request_move(id, name); }, strip_);
    for (const auto& card : column.cards) {
      auto* w = new KanbanCardWidget(card, col);
      w->set_drag_callback([this](bool active) { set_drag_active(active); });
      col->cards_layout()->insertWidget(col->cards_layout()->count() - 1, w);
      cards_.insert(qs(card.id), w);
    }
    strip_layout_->insertWidget(strip_layout_->count() - 1, col);
    columns_.push_back(col);
  }
}

}  // namespace rp::dashboard::bus
