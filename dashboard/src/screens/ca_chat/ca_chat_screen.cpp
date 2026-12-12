// Chat: channels, the active channel's posts, and a composer that posts as "human".

#include "ca_chat_screen.hpp"

#include <QFrame>
#include <QHBoxLayout>
#include <QKeySequence>
#include <QShortcut>
#include <QSplitter>
#include <QUuid>
#include <QVBoxLayout>

#include "core/json/json_util.hpp"
#include "net/api_client.hpp"

namespace rp::dashboard::agents {

namespace {

constexpr int kPollMs = 5000;
constexpr int kTimeoutMs = 10000;

QString qs(const std::string& text) { return QString::fromStdString(text); }

QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QString error_text(const rp::dashboard::ApiResponse& res) {
  if (!res.error.isEmpty()) return res.error;
  if (!res.transport_error.isEmpty()) return res.transport_error;
  return QStringLiteral("HTTP %1").arg(res.status);
}

QString message_text(const chat::Message& m, const std::string& channel,
                     const std::vector<chat::ReadMarker>& markers) {
  QString head = qs(m.from_agent) + QStringLiteral("  ") + qs(chat::recipients_label(m)) +
                 QStringLiteral("  ·  ") + qs(chat::short_time(m.created_at));
  const std::string root = chat::thread_root_id(m, channel);
  if (!root.empty()) head += QStringLiteral("  ·  reply to ") + qs(root.substr(0, 8));
  if (!m.status.empty() && m.status != "pending") head += QStringLiteral("  ·  ") + qs(m.status);
  QString text = head + QStringLiteral("\n") + qs(m.body);
  const auto readers = chat::readers_of(m, markers);
  if (!readers.empty()) {
    QStringList names;
    for (const auto& r : readers) names << qs(r);
    text += QStringLiteral("\nread by ") + names.join(QStringLiteral(", "));
  }
  return text;
}

}  // namespace

CaChatWidget::CaChatWidget(QWidget* parent) : QWidget(parent), link_(this) {
  build_ui();
  channels_ = chat::default_channels();
  rebuild_channel_list();
  rebuild_message_list();
  poll_timer_.setInterval(kPollMs);
  connect(&poll_timer_, &QTimer::timeout, this, [this] { refresh(); });
}

void CaChatWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh(); });
  layout->addWidget(status_strip_);

  auto* splitter = new QSplitter(Qt::Horizontal, this);
  splitter->setObjectName("caChatSplitter");

  // --- Channels --------------------------------------------------------------
  auto* side = new QFrame(splitter);
  side->setObjectName("statCard");
  auto* side_layout = new QVBoxLayout(side);
  side_layout->addWidget(card_title(side, QStringLiteral("Channels")));
  channel_list_ = new QListWidget(side);
  channel_list_->setObjectName("caChatChannelList");
  connect(channel_list_, &QListWidget::currentRowChanged, this, [this](int row) {
    if (row < 0 || row >= static_cast<int>(channels_.size())) return;
    if (channels_[static_cast<size_t>(row)].id != active_channel_) {
      select_channel(channels_[static_cast<size_t>(row)].id);
    }
  });
  side_layout->addWidget(channel_list_, 1);
  new_channel_edit_ = new QLineEdit(side);
  new_channel_edit_->setObjectName("caChatNewChannelEdit");
  new_channel_edit_->setPlaceholderText(QStringLiteral("New channel name"));
  side_layout->addWidget(new_channel_edit_);
  auto* channel_buttons = new QHBoxLayout();
  create_channel_btn_ = new QPushButton(QStringLiteral("Create"), side);
  create_channel_btn_->setObjectName("caChatCreateChannelButton");
  connect(create_channel_btn_, &QPushButton::clicked, this, [this] { create_channel(); });
  connect(new_channel_edit_, &QLineEdit::returnPressed, this, [this] { create_channel(); });
  delete_channel_btn_ = new QPushButton(QStringLiteral("Delete"), side);
  delete_channel_btn_->setObjectName("caChatDeleteChannelButton");
  delete_channel_btn_->setToolTip(QStringLiteral("Built-in channels cannot be deleted"));
  connect(delete_channel_btn_, &QPushButton::clicked, this, [this] { delete_channel(); });
  channel_buttons->addWidget(create_channel_btn_);
  channel_buttons->addWidget(delete_channel_btn_);
  side_layout->addLayout(channel_buttons);

  // --- Conversation ----------------------------------------------------------
  auto* main = new QFrame(splitter);
  main->setObjectName("statCard");
  auto* main_layout = new QVBoxLayout(main);
  auto* head = new QHBoxLayout();
  auto* titles = new QVBoxLayout();
  channel_title_ = card_title(main, QStringLiteral("#general"));
  channel_title_->setObjectName("caChatChannelTitle");
  channel_topic_ = new QLabel(main);
  channel_topic_->setObjectName("mutedLabel");
  channel_topic_->setWordWrap(true);
  titles->addWidget(channel_title_);
  titles->addWidget(channel_topic_);
  head->addLayout(titles, 1);
  search_edit_ = new QLineEdit(main);
  search_edit_->setObjectName("caChatSearchEdit");
  search_edit_->setPlaceholderText(QStringLiteral("Search this channel"));
  search_edit_->setClearButtonEnabled(true);
  connect(search_edit_, &QLineEdit::textChanged, this, [this] { rebuild_message_list(); });
  head->addWidget(search_edit_);
  sort_box_ = new QComboBox(main);
  sort_box_->setObjectName("caChatSortBox");
  sort_box_->addItem(QStringLiteral("Newest first"), true);
  sort_box_->addItem(QStringLiteral("Oldest first"), false);
  connect(sort_box_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this] { rebuild_message_list(); });
  head->addWidget(sort_box_);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), main);
  refresh_btn_->setObjectName("caChatRefreshButton");
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  head->addWidget(refresh_btn_);
  main_layout->addLayout(head);

  message_list_ = new QListWidget(main);
  message_list_->setObjectName("caChatMessageList");
  message_list_->setWordWrap(true);
  message_list_->setSpacing(4);
  message_list_->setVerticalScrollMode(QAbstractItemView::ScrollPerPixel);
  message_list_->setSelectionMode(QAbstractItemView::SingleSelection);
  connect(message_list_, &QListWidget::itemSelectionChanged, this,
          [this] { reply_btn_->setEnabled(!message_list_->selectedItems().isEmpty()); });
  main_layout->addWidget(message_list_, 1);

  auto* reply_row = new QHBoxLayout();
  reply_banner_ = new QLabel(main);
  reply_banner_->setObjectName("mutedLabel");
  reply_banner_->setWordWrap(true);
  reply_row->addWidget(reply_banner_, 1);
  reply_btn_ = new QPushButton(QStringLiteral("Reply in thread"), main);
  reply_btn_->setObjectName("caChatReplyButton");
  reply_btn_->setEnabled(false);
  connect(reply_btn_, &QPushButton::clicked, this, [this] { start_reply(); });
  reply_row->addWidget(reply_btn_);
  cancel_reply_btn_ = new QPushButton(QStringLiteral("Cancel reply"), main);
  cancel_reply_btn_->setVisible(false);
  connect(cancel_reply_btn_, &QPushButton::clicked, this, [this] { clear_reply(); });
  reply_row->addWidget(cancel_reply_btn_);
  main_layout->addLayout(reply_row);

  auto* compose_row = new QHBoxLayout();
  composer_ = new QPlainTextEdit(main);
  composer_->setObjectName("caChatComposer");
  composer_->setPlaceholderText(QStringLiteral("Message the channel (Ctrl+Enter sends)"));
  composer_->setMaximumHeight(90);
  compose_row->addWidget(composer_, 1);
  auto* send_col = new QVBoxLayout();
  recipient_box_ = new QComboBox(main);
  recipient_box_->setObjectName("caChatRecipientBox");
  recipient_box_->addItem(QStringLiteral("team"));
  recipient_box_->setToolTip(QStringLiteral("Recipient: the whole team or one agent"));
  send_col->addWidget(recipient_box_);
  send_btn_ = new QPushButton(QStringLiteral("Send"), main);
  send_btn_->setObjectName("caChatSendButton");
  connect(send_btn_, &QPushButton::clicked, this, [this] { send_message(); });
  send_col->addWidget(send_btn_);
  compose_row->addLayout(send_col);
  main_layout->addLayout(compose_row);
  auto* send_shortcut = new QShortcut(QKeySequence(QStringLiteral("Ctrl+Return")), composer_);
  send_shortcut->setContext(Qt::WidgetShortcut);
  connect(send_shortcut, &QShortcut::activated, this, [this] { send_message(); });

  splitter->addWidget(side);
  splitter->addWidget(main);
  splitter->setStretchFactor(0, 0);
  splitter->setStretchFactor(1, 1);
  splitter->setSizes({240, 760});
  layout->addWidget(splitter, 1);
}

void CaChatWidget::set_api(rp::dashboard::ApiClient* api) {
  link_.use(api);
  api_set_ = api != nullptr;
}

bool CaChatWidget::online() { return api_set_ && link_.has_shared(); }

void CaChatWidget::set_polling(bool on) {
  if (on && online()) {
    poll_timer_.start();
  } else {
    poll_timer_.stop();
  }
}

int CaChatWidget::unread_for(const std::string& channel_id) const {
  const auto it = markers_.find(channel_id);
  const std::string watermark = it == markers_.end() ? std::string() : chat::human_watermark(it->second);
  std::vector<chat::Message> pool = all_rows_;
  if (const auto rows = channel_rows_.find(channel_id); rows != channel_rows_.end()) {
    pool.insert(pool.end(), rows->second.begin(), rows->second.end());
  }
  return chat::unread_count(pool, channel_id, watermark);
}

void CaChatWidget::refresh() {
  if (!online()) return;
  status_strip_->set_loading(QStringLiteral("Loading channels and messages..."));
  link_.get(QStringLiteral("/ca/channels"), [this](const rp::dashboard::ApiResponse& res) {
    if (!res.ok) return show_error(QStringLiteral("Channels: ") + error_text(res));
    std::vector<chat::Channel> channels;
    std::string error;
    if (!chat::parse_channels(res.raw_body.toStdString(), channels, &error)) {
      return show_error(QStringLiteral("Channels: ") + qs(error));
    }
    show_channels(channels);
    for (const chat::Channel& channel : channels_) {
      const std::string id = channel.id;
      link_.get(qs(chat::read_markers_path(id)), [this, id](const rp::dashboard::ApiResponse& r) {
        std::vector<chat::ReadMarker> markers;
        if (r.ok && chat::parse_read_markers(r.raw_body.toStdString(), markers)) {
          show_read_markers(id, markers);
        }
      });
    }
    load_active_channel();
  });
  link_.get(QStringLiteral("/ca/agents"), [this](const rp::dashboard::ApiResponse& res) {
    std::vector<chat::AgentEntry> agents;
    if (res.ok && chat::parse_agents(res.raw_body.toStdString(), agents)) show_agents(agents);
  });
  link_.get(QStringLiteral("/ca/messages"), [this](const rp::dashboard::ApiResponse& res) {
    std::vector<chat::Message> rows;
    if (!res.ok) return show_error(QStringLiteral("Messages: ") + error_text(res));
    if (chat::parse_messages(res.raw_body.toStdString(), rows)) show_all_messages(rows);
  });
}

void CaChatWidget::load_active_channel() {
  if (!online()) return;
  const std::string id = active_channel_;
  link_.get(qs(chat::channel_messages_path(id)), [this, id](const rp::dashboard::ApiResponse& res) {
    if (!res.ok) return show_error(QStringLiteral("#") + qs(id) + QStringLiteral(": ") + error_text(res));
    std::vector<chat::Message> rows;
    std::string error;
    if (!chat::parse_messages(res.raw_body.toStdString(), rows, &error)) return show_error(qs(error));
    status_strip_->settle();
    show_channel_messages(id, rows);
  });
  link_.get(qs(chat::read_markers_path(id)), [this, id](const rp::dashboard::ApiResponse& res) {
    std::vector<chat::ReadMarker> markers;
    if (res.ok && chat::parse_read_markers(res.raw_body.toStdString(), markers)) {
      show_read_markers(id, markers);
    }
  });
}

void CaChatWidget::show_channels(const std::vector<chat::Channel>& channels) {
  channels_ = channels.empty() ? chat::default_channels() : channels;
  bool found = false;
  for (const auto& channel : channels_) found = found || channel.id == active_channel_;
  if (!found) active_channel_ = channels_.front().id;
  rebuild_channel_list();
  rebuild_message_list();
}

void CaChatWidget::show_agents(const std::vector<chat::AgentEntry>& agents) {
  const QString current = recipient_box_->currentText();
  recipient_box_->clear();
  for (const std::string& choice : chat::recipient_choices(agents)) recipient_box_->addItem(qs(choice));
  const int idx = recipient_box_->findText(current);
  recipient_box_->setCurrentIndex(idx >= 0 ? idx : 0);
}

void CaChatWidget::show_all_messages(const std::vector<chat::Message>& rows) {
  all_rows_ = rows;
  rebuild_channel_list();
  rebuild_message_list();
}

void CaChatWidget::show_channel_messages(const std::string& channel_id,
                                         const std::vector<chat::Message>& rows) {
  channel_rows_[channel_id] = rows;
  rebuild_channel_list();
  if (channel_id == active_channel_) {
    rebuild_message_list();
    maybe_mark_read();
  }
}

void CaChatWidget::show_read_markers(const std::string& channel_id,
                                     const std::vector<chat::ReadMarker>& markers) {
  markers_[channel_id] = markers;
  rebuild_channel_list();
  if (channel_id == active_channel_) rebuild_message_list();
}

void CaChatWidget::show_error(const QString& text) { status_strip_->set_error(text); }

void CaChatWidget::select_channel(const std::string& channel_id) {
  if (channel_id.empty()) return;
  active_channel_ = channel_id;
  clear_reply();
  rebuild_channel_list();
  rebuild_message_list();
  load_active_channel();
}

void CaChatWidget::rebuild_channel_list() {
  QSignalBlocker block(channel_list_);
  channel_list_->clear();
  int active_row = -1;
  for (size_t i = 0; i < channels_.size(); ++i) {
    const chat::Channel& channel = channels_[i];
    auto* item = new QListWidgetItem(qs(chat::channel_label(channel, unread_for(channel.id))));
    item->setData(Qt::UserRole, qs(channel.id));
    item->setToolTip(qs(channel.topic));
    channel_list_->addItem(item);
    if (channel.id == active_channel_) active_row = static_cast<int>(i);
  }
  channel_list_->setCurrentRow(active_row);
  bool builtin = true;
  for (const auto& channel : channels_) {
    if (channel.id == active_channel_) {
      builtin = channel.builtin;
      channel_title_->setText(qs(channel.name.empty() ? "#" + channel.id : channel.name));
      channel_topic_->setText(qs(channel.topic));
    }
  }
  delete_channel_btn_->setEnabled(!builtin && online());
}

void CaChatWidget::rebuild_message_list() {
  const auto rows = channel_rows_.find(active_channel_);
  const std::vector<chat::Message> empty;
  const bool newest_first = sort_box_->currentData().toBool();
  shown_ = chat::visible_messages(rows == channel_rows_.end() ? empty : rows->second, all_rows_,
                                  active_channel_, search_edit_->text().toStdString(), newest_first);
  const auto markers_it = markers_.find(active_channel_);
  const std::vector<chat::ReadMarker> no_markers;
  const auto& markers = markers_it == markers_.end() ? no_markers : markers_it->second;
  const QString selected = message_list_->currentItem()
                               ? message_list_->currentItem()->data(Qt::UserRole).toString()
                               : QString();
  message_list_->clear();
  for (const chat::Message& m : shown_) {
    auto* item = new QListWidgetItem(message_text(m, active_channel_, markers));
    item->setData(Qt::UserRole, qs(m.id));
    message_list_->addItem(item);
    if (qs(m.id) == selected) message_list_->setCurrentItem(item);
  }
  if (shown_.empty()) {
    auto* item = new QListWidgetItem(
        search_edit_->text().isEmpty()
            ? QStringLiteral("No messages in this channel yet. Write one below.")
            : QStringLiteral("No messages match the search."));
    item->setFlags(Qt::NoItemFlags);
    message_list_->addItem(item);
  }
  if (newest_first) {
    message_list_->scrollToTop();
  } else {
    message_list_->scrollToBottom();
  }
  reply_btn_->setEnabled(!message_list_->selectedItems().isEmpty());
}

void CaChatWidget::maybe_mark_read() {
  if (!online()) return;
  const auto rows = channel_rows_.find(active_channel_);
  if (rows == channel_rows_.end()) return;
  const std::string latest = chat::latest_created_at(chat::unique_channel_posts(rows->second, active_channel_));
  const auto markers = markers_.find(active_channel_);
  const std::string watermark =
      markers == markers_.end() ? std::string() : chat::human_watermark(markers->second);
  if (latest.empty() || watermark >= latest) return;
  const std::string id = active_channel_;
  link_.post(QStringLiteral("/ca/messages/read"), QByteArray::fromStdString(chat::mark_read_body(id)),
             [this, id](const rp::dashboard::ApiResponse& res) {
               if (!res.ok) return;
               link_.get(qs(chat::read_markers_path(id)), [this, id](const rp::dashboard::ApiResponse& r) {
                 std::vector<chat::ReadMarker> markers;
                 if (r.ok && chat::parse_read_markers(r.raw_body.toStdString(), markers)) {
                   show_read_markers(id, markers);
                 }
               });
             });
}

void CaChatWidget::start_reply() {
  QListWidgetItem* item = message_list_->currentItem();
  if (!item) return;
  const std::string id = item->data(Qt::UserRole).toString().toStdString();
  for (const chat::Message& m : shown_) {
    if (m.id != id) continue;
    const std::string root = chat::thread_root_id(m, active_channel_);
    reply_root_ = root.empty() ? m.id : root;
    QString preview = qs(m.body).left(80);
    if (m.body.size() > 80) preview += QStringLiteral("...");
    reply_banner_->setText(QStringLiteral("Replying to ") + qs(m.from_agent) + QStringLiteral(": ") + preview);
    cancel_reply_btn_->setVisible(true);
    composer_->setFocus();
    return;
  }
}

void CaChatWidget::clear_reply() {
  reply_root_.clear();
  reply_banner_->clear();
  cancel_reply_btn_->setVisible(false);
}

void CaChatWidget::send_message() {
  const QString text = composer_->toPlainText().trimmed();
  if (text.isEmpty() || !online()) return;
  const std::string uuid = QUuid::createUuid().toString(QUuid::WithoutBraces).toStdString();
  const std::string body = chat::send_body(active_channel_, text.toStdString(),
                                           recipient_box_->currentText().toStdString(), reply_root_, uuid);
  send_btn_->setEnabled(false);
  link_.post(QStringLiteral("/ca/messages"), QByteArray::fromStdString(body),
             [this](const rp::dashboard::ApiResponse& res) {
               send_btn_->setEnabled(true);
               if (!res.ok) return show_error(QStringLiteral("Send failed: ") + error_text(res));
               composer_->clear();
               clear_reply();
               status_strip_->clear();
               refresh();
             });
}

void CaChatWidget::create_channel() {
  const QString name = new_channel_edit_->text().trimmed();
  if (name.isEmpty() || !online()) return;
  link_.post(QStringLiteral("/ca/channels"),
             QByteArray::fromStdString(chat::create_channel_body(name.toStdString())),
             [this](const rp::dashboard::ApiResponse& res) {
               if (!res.ok) return show_error(QStringLiteral("Create channel: ") + error_text(res));
               new_channel_edit_->clear();
               const std::string id = chat::reply_id(res.raw_body.toStdString());
               if (!id.empty()) active_channel_ = id;
               refresh();
             });
}

void CaChatWidget::delete_channel() {
  if (!online()) return;
  for (const auto& channel : channels_) {
    if (channel.id != active_channel_ || channel.builtin) continue;
    rp::dashboard::ApiRequest request;
    request.verb = "DELETE";
    request.path = qs(chat::delete_channel_path(channel.id));
    link_.send(request, [this](const rp::dashboard::ApiResponse& res) {
      if (!res.ok) return show_error(QStringLiteral("Delete channel: ") + error_text(res));
      active_channel_ = "general";
      refresh();
    });
    return;
  }
}

// ---------------------------------------------------------------------------- screen

CaChatScreen::CaChatScreen(QWidget* parent) { widget_ = new CaChatWidget(parent); }

rp::dashboard::ScreenDescriptor CaChatScreen::descriptor() const {
  return {"ca-chat", "Chat", "Agents", "Team channels: read, search, reply and post as human"};
}

void CaChatScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaChatScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("channel"); it != request.params.end() && !it->second.empty()) {
    widget_->select_channel(it->second);
  }
  widget_->refresh();
  widget_->set_polling(true);
}

void CaChatScreen::on_deactivated() { widget_->set_polling(false); }

std::vector<rp::dashboard::ScreenCommand> CaChatScreen::commands() {
  return {{"ca-chat.refresh", "Refresh chat", "Chat", "", "chat channels messages reload",
           [w = widget_]() { w->refresh(); }},
          {"ca-chat.send", "Send chat message", "Chat", "Ctrl+Enter", "chat post send",
           [w = widget_]() { w->send_message(); }}};
}

std::vector<rp::dashboard::ShortcutHint> CaChatScreen::shortcuts() const {
  return {{"Ctrl+Enter", "Send the message in the composer", "Chat"}};
}

}  // namespace rp::dashboard::agents
