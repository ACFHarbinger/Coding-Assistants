#pragma once

// Qt 6 "Channels" screen (id "ca-channels", lane S2): the hub's chat channels (built-in
// and custom), their recent posts, and creating or deleting custom channels.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QWidget>

#include <optional>
#include <string>
#include <vector>

#include "ca_channels_core.hpp"
#include "core/screen.h"
#include "screens/ca_tasks/ca_widgets.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_channels {

class CaChannelsWidget : public QWidget {
  Q_OBJECT

 public:
  explicit CaChannelsWidget(QWidget* parent = nullptr);

  void set_api(rp::dashboard::ApiClient* api);
  void refresh();  // the channel list, then the selected channel's posts
  void select_channel(const QString& id);

  // Replies, also fed directly by the offscreen smoke test.
  void show_channels(const std::vector<Channel>& channels);
  void show_messages(const std::vector<ChannelMessage>& messages);
  void show_problem(int status, const QString& server_error, const QString& transport_error);

  // Introspection for the smoke test.
  QListWidget* channel_list() const { return channel_list_; }
  QListWidget* message_list() const { return message_list_; }
  QLabel* channel_title() const { return channel_title_; }
  QLineEdit* name_edit() const { return name_edit_; }
  QLineEdit* topic_edit() const { return topic_edit_; }
  QPushButton* create_button() const { return create_btn_; }
  QPushButton* delete_button() const { return delete_btn_; }
  QComboBox* limit_combo() const { return limit_combo_; }
  QString problem_text() const { return banner_.text(); }
  QString result_text() const { return result_label_->text(); }
  std::optional<Channel> selected() const { return selected_; }

 private:
  void build_ui();
  void load_messages();
  void show_selected();
  void disarm_delete();

  rp::dashboard::ApiClient* api_ = nullptr;
  bool in_flight_ = false;
  bool refresh_again_ = false;  // a refresh asked for while the list GET was out
  bool delete_armed_ = false;
  std::vector<Channel> channels_;
  std::optional<Channel> selected_;
  QString wanted_id_;

  ca_work::ProblemBanner banner_;
  QListWidget* channel_list_ = nullptr;
  QLineEdit* name_edit_ = nullptr;
  QLineEdit* topic_edit_ = nullptr;
  QPushButton* create_btn_ = nullptr;
  QPushButton* delete_btn_ = nullptr;
  QLabel* channel_title_ = nullptr;
  QLabel* channel_topic_ = nullptr;
  QComboBox* limit_combo_ = nullptr;
  QListWidget* message_list_ = nullptr;
  QLabel* result_label_ = nullptr;
};

class CaChannelsScreen : public rp::dashboard::Screen {
 public:
  explicit CaChannelsScreen(QWidget* parent);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;

  CaChannelsWidget* channels_widget() const { return widget_; }

 private:
  CaChannelsWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_channels
