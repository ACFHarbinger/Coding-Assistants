#pragma once

// Qt 6 Widgets Provenance screen (#229): read-only table of the art runner's
// provenance log (GET /provenance?limit=N). Ports
// dashboard/src/screens/Provenance.tsx.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QTableWidget>
#include <QWidget>

#include <string>
#include <vector>

#include "provenance_model.hpp"
#include "../common/screen_status_strip.hpp"
#include "dashboard/core/api/api_link.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_PROVENANCE_HAS_SCREEN_IFACE 1
#else
#define RP_PROVENANCE_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard::provenance {

class ProvenanceWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ProvenanceWidget(QWidget* parent = nullptr);

  void set_api_client(rp::dashboard::ApiClient* api) { api_.use(api); }
  void reload(int limit);

  int limit() const { return limit_; }
  const ProvenanceData& data() const { return data_; }
  std::vector<size_t> filtered_indices() const;

 signals:
  void rows_loaded(int count);
  void error_occurred(const QString& message);

 private:
  void build_ui();
  void rebuild_table();
  void get_json(const QString& path, std::function<void(const QByteArray&)> on_ok);

  rp::dashboard::ApiLink api_{this};
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  ProvenanceData data_;
  int limit_ = 40;

  QLineEdit* filter_edit_ = nullptr;
  QComboBox* limit_combo_ = nullptr;
  QLabel* count_label_ = nullptr;
  QLabel* notice_label_ = nullptr;
  QTableWidget* table_ = nullptr;
};

#if RP_PROVENANCE_HAS_SCREEN_IFACE
class ProvenanceScreen : public rp::dashboard::Screen {
 public:
  explicit ProvenanceScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  ProvenanceWidget* widget_ = nullptr;
};
#endif

}  // namespace rp::dashboard::provenance
