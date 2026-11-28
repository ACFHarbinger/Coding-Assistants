#pragma once

// Qt 6 Widgets Drafts screen (#229): prompt drafts with local-model Assist.
// Ports dashboard/src/screens/Drafts.tsx.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>
#include <QWidget>

#include <random>
#include <string>
#include <vector>

#include "drafts_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DRAFTS_HAS_SCREEN_IFACE 1
#else
#define RP_DRAFTS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::drafts {

class DraftsWidget : public QWidget {
  Q_OBJECT

 public:
  explicit DraftsWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url);
  void reload();

  const std::vector<Draft>& drafts() const { return drafts_; }
  std::string selected_id() const { return selected_id_; }

 signals:
  void drafts_loaded(int count);
  void error_occurred(const QString& message);
  void notice(const QString& message);

 private:
  void build_ui();
  void rebuild_list();
  void fill_form(const Draft& draft);
  void clear_form();
  void save_draft();
  void assist();
  void accept_draft();
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok);
  void post_json(const QString& path, const std::string& body,
                 std::function<void(const QByteArray&)> on_ok);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager nam_;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  std::vector<std::string> workflows_;
  std::vector<Draft> drafts_;
  std::string selected_id_;
  std::mt19937 rng_{std::random_device{}()};

  QLineEdit* title_edit_ = nullptr;
  QComboBox* workflow_combo_ = nullptr;
  QLineEdit* asset_edit_ = nullptr;
  QSpinBox* seed_spin_ = nullptr;
  QPlainTextEdit* prompt_edit_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QPushButton* assist_btn_ = nullptr;
  QPushButton* accept_btn_ = nullptr;
  QLineEdit* filter_edit_ = nullptr;
  QLabel* count_label_ = nullptr;
  QListWidget* drafts_list_ = nullptr;
  QLabel* status_label_ = nullptr;
};

#if RP_DRAFTS_HAS_SCREEN_IFACE
class DraftsScreen : public rp::dashboard::Screen {
 public:
  explicit DraftsScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  DraftsWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::drafts
