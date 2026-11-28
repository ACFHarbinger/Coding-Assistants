#pragma once

// Qt 6 Widgets Training screen (#229): pinned LoRA plan (GET /training),
// network plans (GET /training/networks), dataset browser (GET /browse).
// The dashboard does not launch training. Ports dashboard/src/screens/Training.tsx.

#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QNetworkAccessManager>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QWidget>

#include <string>
#include <vector>

#include "training_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_TRAINING_HAS_SCREEN_IFACE 1
#else
#define RP_TRAINING_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::training {

class TrainingWidget : public QWidget {
  Q_OBJECT

 public:
  explicit TrainingWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url);
  void reload();

  const TrainingPlan& plan() const { return plan_; }
  const std::vector<NetworkVariant>& networks() const { return networks_; }
  const BrowseResult& browse() const { return browse_; }
  QString dataset_dir() const;

 signals:
  void plan_loaded();
  void networks_loaded(int count);
  void browse_loaded(int directories);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_network_cards();
  void rebuild_plan_card();
  void rebuild_browse_list();
  void load_browse(const QString& path);
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager nam_;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  TrainingPlan plan_;
  std::vector<NetworkVariant> networks_;
  BrowseResult browse_;

  QWidget* networks_host_ = nullptr;
  QWidget* plan_host_ = nullptr;
  QLineEdit* dataset_edit_ = nullptr;
  QLabel* browse_path_label_ = nullptr;
  QListWidget* directories_list_ = nullptr;
  QLabel* status_label_ = nullptr;
};

#if RP_TRAINING_HAS_SCREEN_IFACE
class TrainingScreen : public rp::dashboard::Screen {
 public:
  explicit TrainingScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  TrainingWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::training
