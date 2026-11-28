#pragma once

// Qt 6 Widgets Presets screen (#229): local model presets from GET /presets
// and the dashboard rules from GET /bible. Ports dashboard/src/screens/Presets.tsx.

#include <QLabel>
#include <QNetworkAccessManager>
#include <QWidget>

#include <string>
#include <vector>

#include "presets_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_PRESETS_HAS_SCREEN_IFACE 1
#else
#define RP_PRESETS_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::presets {

class PresetsWidget : public QWidget {
  Q_OBJECT

 public:
  explicit PresetsWidget(QWidget* parent = nullptr);

  void set_control_endpoint(const QString& base_url);
  void reload();

  const std::vector<Preset>& presets() const { return presets_; }
  const Bible& bible() const { return bible_; }

 signals:
  void presets_loaded(int count);
  void bible_loaded(int rule_count);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_presets_cards();
  void rebuild_rules();
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager nam_;
  std::vector<Preset> presets_;
  Bible bible_;

  QWidget* presets_host_ = nullptr;
  QWidget* rules_host_ = nullptr;
  QLabel* status_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
};

#if RP_PRESETS_HAS_SCREEN_IFACE
class PresetsScreen : public rp::dashboard::Screen {
 public:
  explicit PresetsScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  PresetsWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::presets
