#pragma once

// Qt 6 "Chat" screen (id "ca-chat", lane S1): channels on the left, the active channel's
// posts and a composer on the right. Replaces the Chat tab of the Tauri Chat & Memory view.
// Routes: GET/POST/DELETE /ca/channels, GET /ca/channels/messages, GET/POST /ca/messages,
// GET/POST /ca/messages/read, GET /ca/agents.

#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTimer>
#include <QWidget>

#include <map>
#include <string>
#include <vector>

#include "ca_chat_core.hpp"
#include "core/screen.h"
#include "net/api_link.hpp"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard::agents {

class CaChatWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaChatWidget(QWidget* parent = nullptr);

  // With no shared client (tests), the widget makes no requests until one is set.
  void set_api(rp::dashboard::ApiClient* api);
  void refresh();       // channels, agents, all messages, read markers, the active channel
  void send_message();  // POST /ca/messages from the composer
  void select_channel(const std::string& channel_id);
  void set_polling(bool on);

  // Replies fed straight in (tests and refresh()).
  void show_channels(const std::vector<chat::Channel>& channels);
  void show_agents(const std::vector<chat::AgentEntry>& agents);
  void show_all_messages(const std::vector<chat::Message>& rows);
  void show_channel_messages(const std::string& channel_id, const std::vector<chat::Message>& rows);
  void show_read_markers(const std::string& channel_id, const std::vector<chat::ReadMarker>& markers);
  void show_error(const QString& text);

  const std::string& active_channel() const { return active_channel_; }
  int unread_for(const std::string& channel_id) const;

  // Introspection for the offscreen GUI smoke test.
  QListWidget* channel_list() const { return channel_list_; }
  QListWidget* message_list() const { return message_list_; }
  QLabel* channel_title() const { return channel_title_; }
  QLabel* reply_banner() const { return reply_banner_; }
  QLineEdit* search_edit() const { return search_edit_; }
  QComboBox* sort_box() const { return sort_box_; }
  QComboBox* recipient_box() const { return recipient_box_; }
  QPlainTextEdit* composer() const { return composer_; }
  QPushButton* send_button() const { return send_btn_; }
  QPushButton* reply_button() const { return reply_btn_; }
  QPushButton* delete_channel_button() const { return delete_channel_btn_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 private:
  void build_ui();
  void rebuild_channel_list();
  void rebuild_message_list();
  void load_active_channel();
  void maybe_mark_read();
  void start_reply();
  void clear_reply();
  void create_channel();
  void delete_channel();
  bool online();

  rp::dashboard::ApiLink link_;
  bool api_set_ = false;
  QTimer poll_timer_;
  std::string active_channel_ = "general";
  std::vector<chat::Channel> channels_;
  std::vector<chat::Message> all_rows_;
  std::map<std::string, std::vector<chat::Message>> channel_rows_;
  std::map<std::string, std::vector<chat::ReadMarker>> markers_;
  std::vector<chat::Message> shown_;
  std::string reply_root_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QListWidget* channel_list_ = nullptr;
  QLineEdit* new_channel_edit_ = nullptr;
  QPushButton* create_channel_btn_ = nullptr;
  QPushButton* delete_channel_btn_ = nullptr;
  QLabel* channel_title_ = nullptr;
  QLabel* channel_topic_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QComboBox* sort_box_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QListWidget* message_list_ = nullptr;
  QLabel* reply_banner_ = nullptr;
  QPushButton* reply_btn_ = nullptr;
  QPushButton* cancel_reply_btn_ = nullptr;
  QComboBox* recipient_box_ = nullptr;
  QPlainTextEdit* composer_ = nullptr;
  QPushButton* send_btn_ = nullptr;
};

class CaChatScreen : public rp::dashboard::Screen {
 public:
  explicit CaChatScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  // Params: channel=<id> selects a channel.
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_deactivated() override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

  CaChatWidget* chat_widget() const { return widget_; }

 private:
  CaChatWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::agents
