// Channels: the hub's chat channels and their recent posts.

#include "ca_channels_screen.hpp"

#include <algorithm>

#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonObject>
#include <QSignalBlocker>
#include <QSplitter>
#include <QVBoxLayout>

#include "net/api_client.hpp"

namespace rp::dashboard::ca_channels {

using namespace rp::dashboard::ca_work;

namespace {

QString q(const std::string& s) { return QString::fromStdString(s); }

QString server_error_of(const rp::dashboard::ApiResponse& res) {
  return res.json.object().value(QStringLiteral("error")).toString();
}

}  // namespace

CaChannelsWidget::CaChannelsWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void CaChannelsWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  auto* top = new QHBoxLayout();
  top->addWidget(bold_label(this, QStringLiteral("Channels")));
  top->addWidget(muted_label(this, QStringLiteral("Chat channels of the hub: built-in and custom")), 1);
  top->addWidget(muted_label(this, QStringLiteral("Show")));
  limit_combo_ = new QComboBox(this);
  limit_combo_->setObjectName(QStringLiteral("caChannelsLimit"));
  for (int n : {50, 100, 200}) limit_combo_->addItem(QStringLiteral("%1 posts").arg(n), n);
  limit_combo_->setCurrentIndex(1);
  connect(limit_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this](int) { load_messages(); });
  top->addWidget(limit_combo_);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn->setObjectName(QStringLiteral("caChannelsRefresh"));
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  top->addWidget(refresh_btn);
  layout->addLayout(top);
  banner_ = ProblemBanner(this);
  layout->addWidget(banner_.frame());

  auto* split = new QSplitter(Qt::Horizontal, this);
  auto* left = new QWidget(split);
  auto* ll = new QVBoxLayout(left);
  ll->setContentsMargins(0, 0, 6, 0);
  channel_list_ = new QListWidget(left);
  channel_list_->setObjectName(QStringLiteral("caChannelsList"));
  channel_list_->setWordWrap(true);
  channel_list_->setSpacing(3);
  // currentItemChanged follows the keyboard as well as the mouse.
  connect(channel_list_, &QListWidget::currentItemChanged, this,
          [this](QListWidgetItem* item, QListWidgetItem*) {
            if (item) select_channel(item->data(Qt::UserRole).toString());
          });
  connect(channel_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    if (item) select_channel(item->data(Qt::UserRole).toString());
  });
  ll->addWidget(channel_list_, 1);
  auto* form = new QFrame(left);
  form->setObjectName(QStringLiteral("pipelineRow"));
  auto* fl = new QGridLayout(form);
  fl->setContentsMargins(8, 6, 8, 6);
  fl->addWidget(bold_label(form, QStringLiteral("New channel")), 0, 0, 1, 2);
  name_edit_ = new QLineEdit(form);
  name_edit_->setObjectName(QStringLiteral("caChannelsName"));
  name_edit_->setPlaceholderText(QStringLiteral("Name, e.g. Design Review"));
  fl->addWidget(name_edit_, 1, 0, 1, 2);
  topic_edit_ = new QLineEdit(form);
  topic_edit_->setObjectName(QStringLiteral("caChannelsTopic"));
  topic_edit_->setPlaceholderText(QStringLiteral("Topic (optional)"));
  fl->addWidget(topic_edit_, 2, 0);
  create_btn_ = new QPushButton(QStringLiteral("Create"), form);
  create_btn_->setObjectName(QStringLiteral("caChannelsCreate"));
  fl->addWidget(create_btn_, 2, 1);
  fl->addWidget(muted_label(form, QStringLiteral(
                    "The name becomes a slug: letters, numbers and hyphens, up to 40.")),
                3, 0, 1, 2);
  ll->addWidget(form);
  delete_btn_ = new QPushButton(QStringLiteral("Delete channel"), left);
  delete_btn_->setObjectName(QStringLiteral("caChannelsDelete"));
  ll->addWidget(delete_btn_);

  auto* right = new QWidget(split);
  auto* rl = new QVBoxLayout(right);
  rl->setContentsMargins(6, 0, 0, 0);
  channel_title_ = bold_label(right, QStringLiteral("No channel selected"));
  rl->addWidget(channel_title_);
  channel_topic_ = muted_label(right, QString());
  rl->addWidget(channel_topic_);
  message_list_ = new QListWidget(right);
  message_list_->setObjectName(QStringLiteral("caChannelsMessages"));
  message_list_->setWordWrap(true);
  message_list_->setSpacing(4);
  message_list_->setSelectionMode(QAbstractItemView::NoSelection);
  rl->addWidget(message_list_, 1);
  rl->addWidget(muted_label(right, QStringLiteral(
      "Read-only here: posting to a channel is part of the Chat screen (ca-chat).")));

  split->addWidget(left);
  split->addWidget(right);
  split->setStretchFactor(0, 1);
  split->setStretchFactor(1, 3);
  split->setSizes({320, 840});
  layout->addWidget(split, 1);
  result_label_ = muted_label(this, QString());
  layout->addWidget(result_label_);

  connect(create_btn_, &QPushButton::clicked, this, [this] {
    const QString name = name_edit_->text().trimmed();
    if (name.isEmpty()) {
      banner_.show_text(QStringLiteral("A channel needs a name."));
      return;
    }
    if (!api_) return;
    api_->send(rp::dashboard::ApiRequest{"POST", QStringLiteral("/ca/channels"),
                                         QByteArray::fromStdString(create_body(
                                             name.toStdString(), topic_edit_->text().toStdString())),
                                         "application/json", {}, 10000, true},
               this, [this](const rp::dashboard::ApiResponse& res) {
                 if (!res.ok) {
                   show_problem(res.status, server_error_of(res), res.transport_error);
                   return;
                 }
                 banner_.clear();
                 Channel created;
                 if (parse_channel(res.raw_body.toStdString(), created)) {
                   result_label_->setText(QStringLiteral("Created ") + q(created.name));
                   wanted_id_ = q(created.id);
                 }
                 name_edit_->clear();
                 topic_edit_->clear();
                 refresh();
               });
  });
  connect(delete_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_ || selected_->builtin) return;
    if (!delete_armed_) {  // two clicks: the first one asks
      delete_armed_ = true;
      delete_btn_->setText(QStringLiteral("Click again to delete ") + q(selected_->name));
      return;
    }
    const Channel gone = *selected_;
    disarm_delete();
    if (!api_) return;
    api_->send(rp::dashboard::ApiRequest{"DELETE", q(delete_path(gone.id)), {}, {}, {}, 10000, true},
               this, [this, gone](const rp::dashboard::ApiResponse& res) {
                 if (!res.ok) {
                   show_problem(res.status, server_error_of(res), res.transport_error);
                   return;
                 }
                 banner_.clear();
                 result_label_->setText(QStringLiteral("Deleted ") + q(gone.name));
                 selected_.reset();
                 refresh();
               });
  });
  show_selected();
}

void CaChannelsWidget::set_api(rp::dashboard::ApiClient* api) { api_ = api; }

void CaChannelsWidget::refresh() {
  if (!api_) return;
  if (in_flight_) {  // one list GET at a time; run again when it lands
    refresh_again_ = true;
    return;
  }
  in_flight_ = true;
  const int mark = banner_.mark();
  api_->send(rp::dashboard::ApiRequest{"GET", QStringLiteral("/ca/channels"), {}, {}, {}, 10000, true},
             this, [this, mark](const rp::dashboard::ApiResponse& res) {
               in_flight_ = false;
               if (refresh_again_) {  // a newer refresh was asked for: this reply is stale
                 refresh_again_ = false;
                 refresh();
                 return;
               }
               if (!res.ok) {
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               std::vector<Channel> channels;
               std::string error;
               if (!parse_channels(res.raw_body.toStdString(), channels, &error)) {
                 banner_.show_text(QStringLiteral("CA control sent an unexpected reply: ") + q(error));
                 return;
               }
               banner_.clear_since(mark);  // keeps a write's refusal that landed meanwhile
               show_channels(channels);
             });
}

void CaChannelsWidget::show_problem(int status, const QString& server_error,
                                    const QString& transport_error) {
  banner_.show_reply(status, server_error, transport_error);
}

void CaChannelsWidget::show_channels(const std::vector<Channel>& channels) {
  channels_ = channels;
  if (wanted_id_.isEmpty() && selected_) wanted_id_ = q(selected_->id);
  const bool listed = std::any_of(channels_.begin(), channels_.end(),
                                  [this](const Channel& c) { return q(c.id) == wanted_id_; });
  if (!listed) wanted_id_.clear();  // deleted elsewhere: fall back to the first channel
  if (wanted_id_.isEmpty() && !channels_.empty()) wanted_id_ = q(channels_.front().id);
  selected_.reset();
  const QSignalBlocker block(channel_list_);  // rebuilding is not a selection
  channel_list_->clear();
  for (const auto& c : channels_) {
    QString text = q(c.name);
    if (c.builtin) text += QStringLiteral("  (built-in)");
    if (!c.topic.empty()) text += "\n" + q(c.topic);
    auto* item = new QListWidgetItem(text, channel_list_);
    item->setData(Qt::UserRole, q(c.id));
    if (q(c.id) == wanted_id_) {
      item->setSelected(true);
      channel_list_->setCurrentItem(item);
      selected_ = c;
    }
  }
  wanted_id_.clear();
  disarm_delete();
  show_selected();
  load_messages();
}

void CaChannelsWidget::select_channel(const QString& id) {
  for (const auto& c : channels_) {
    if (q(c.id) != id) continue;
    if (selected_ && selected_->id == c.id) return;
    selected_ = c;
    {
      const QSignalBlocker block(channel_list_);
      for (int r = 0; r < channel_list_->count(); ++r) {
        if (channel_list_->item(r)->data(Qt::UserRole).toString() == id) {
          channel_list_->setCurrentRow(r);
        }
      }
    }
    disarm_delete();
    show_selected();
    load_messages();
    return;
  }
  wanted_id_ = id;
}

void CaChannelsWidget::disarm_delete() {
  delete_armed_ = false;
  delete_btn_->setText(QStringLiteral("Delete channel"));
}

void CaChannelsWidget::show_selected() {
  if (!selected_) {
    channel_title_->setText(channels_.empty() ? QStringLiteral("No channels") : QStringLiteral("No channel selected"));
    channel_topic_->clear();
    delete_btn_->setEnabled(false);
    message_list_->clear();
    return;
  }
  channel_title_->setText(q(selected_->name));
  channel_topic_->setText(selected_->topic.empty() ? QStringLiteral("No topic") : q(selected_->topic));
  delete_btn_->setEnabled(!selected_->builtin);
  delete_btn_->setToolTip(selected_->builtin ? QStringLiteral("Built-in channels cannot be deleted")
                                             : QString());
}

void CaChannelsWidget::load_messages() {
  if (!selected_ || !api_) return;
  const std::string id = selected_->id;
  const int limit = limit_combo_->currentData().toInt();
  api_->send(rp::dashboard::ApiRequest{"GET", q(messages_path(id, limit)), {}, {}, {}, 10000, true},
             this, [this, id](const rp::dashboard::ApiResponse& res) {
               if (!selected_ || selected_->id != id) return;
               if (!res.ok) {
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               std::vector<ChannelMessage> messages;
               std::string error;
               if (!parse_messages(res.raw_body.toStdString(), messages, &error)) {
                 banner_.show_text(QStringLiteral("Unexpected reply: ") + q(error));
                 return;
               }
               show_messages(messages);
             });
}

void CaChannelsWidget::show_messages(const std::vector<ChannelMessage>& messages) {
  message_list_->clear();
  if (messages.empty()) {
    auto* item = new QListWidgetItem(QStringLiteral("No posts in this channel yet."), message_list_);
    item->setFlags(Qt::NoItemFlags);
    return;
  }
  const std::string channel = selected_ ? selected_->id : std::string();
  for (const auto& m : messages) {
    QString head = q(short_time(m.created_at)) + "   " + q(message_header(m));
    if (thread_root(m, channel)) head += QStringLiteral("   (thread reply)");
    auto* item = new QListWidgetItem(head + "\n" + q(m.body), message_list_);
    item->setToolTip(q(m.subject) + "\n" + q(m.id) + "  ·  " + q(m.status));
  }
  message_list_->scrollToBottom();
}

CaChannelsScreen::CaChannelsScreen(QWidget* parent) { widget_ = new CaChannelsWidget(parent); }

rp::dashboard::ScreenDescriptor CaChannelsScreen::descriptor() const {
  return {kScreenId, "Channels", "Agents", "Hub chat channels: posts, new channels, delete"};
}

void CaChannelsScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaChannelsScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("channel"); it != request.params.end()) {
    widget_->select_channel(QString::fromStdString(it->second));
  }
  widget_->refresh();
}

std::vector<rp::dashboard::ScreenCommand> CaChannelsScreen::commands() {
  return {{"ca-channels.refresh", "Refresh channels", "Channels", "", "channels chat refresh",
           [w = widget_]() { w->refresh(); }}};
}

}  // namespace rp::dashboard::ca_channels
