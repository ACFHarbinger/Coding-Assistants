#pragma once

// Qt 6 Widgets Economy screen (#230), ported from dashboard/src/screens/Economy.tsx:
// GET /economy ledger view + POST /economy/entries form.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>

#include "economy_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_ECONOMY_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_ECONOMY_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::economy {

class EconomyWidget : public QWidget {
  Q_OBJECT

 public:
  explicit EconomyWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload();
  void set_ledger(const Ledger& ledger);
  const Ledger& ledger() const { return ledger_; }

 private:
  void build_ui();
  void render();

  ApiClient* api_ = nullptr;
  Ledger ledger_{};
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  bool loaded_ = false;

  QLabel* summary_ = nullptr;
  QLabel* error_label_ = nullptr;
  QTableWidget* entries_table_ = nullptr;
  QComboBox* sku_box_ = nullptr;
  QComboBox* kind_box_ = nullptr;
  QLineEdit* date_edit_ = nullptr;
  QLineEdit* units_edit_ = nullptr;
  QLineEdit* dollars_edit_ = nullptr;
  QLineEdit* note_edit_ = nullptr;
  QLabel* form_message_ = nullptr;
};

#if RP_DASHBOARD_ECONOMY_HAS_SCREEN_IFACE
class EconomyScreen : public rp::dashboard::Screen {
 public:
  explicit EconomyScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;

 private:
  EconomyWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::economy
