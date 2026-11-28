#pragma once

// Qt 6 Widgets Blind A/B screen (#230), ported from dashboard/src/screens/Blind.tsx:
// pack list, pair picker, per-pair choice + note, review save/submit, reveal CSV.

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QTextEdit>
#include <QVBoxLayout>
#include <QWidget>

#include <map>
#include <string>

#include "blind_model.hpp"
#include "../common/screen_status_strip.hpp"

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_BLIND_HAS_SCREEN_IFACE 1
#else
#define RP_DASHBOARD_BLIND_HAS_SCREEN_IFACE 0
#endif

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::blind {

class BlindWidget : public QWidget {
  Q_OBJECT

 public:
  explicit BlindWidget(QWidget* parent = nullptr);

  void set_api(ApiClient* api);
  void reload_packs();
  // Offline-test hooks.
  void set_packs(const std::vector<std::string>& packs, const std::string& selected);
  void set_info(const PackInfo& info);
  void set_reveal(const Reveal& reveal);
  const std::map<std::string, Pick>& picks() const { return picks_; }
  void set_pick(const std::string& pair, const Pick& pick);
  // Action triggers for command palette (#250).
  void trigger_save_draft();
  void trigger_submit();
  void trigger_reveal();

 private:
  void build_ui();
  void load_info(const std::string& pack);
  void save(bool submit);

  ApiClient* api_ = nullptr;
  std::string pack_;
  PackInfo info_{};
  std::map<std::string, Pick> picks_;
  bool sealed_ = false;

  QComboBox* packs_box_ = nullptr;
  QLineEdit* reviewer_edit_ = nullptr;
  QListWidget* pairs_list_ = nullptr;
  QComboBox* choice_box_ = nullptr;
  QLineEdit* note_edit_ = nullptr;
  QPushButton* save_btn_ = nullptr;
  QPushButton* submit_btn_ = nullptr;
  QPushButton* reveal_btn_ = nullptr;
  QLabel* status_label_ = nullptr;
  QLabel* error_label_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QTextEdit* reveal_view_ = nullptr;
};

#if RP_DASHBOARD_BLIND_HAS_SCREEN_IFACE
class BlindScreen : public rp::dashboard::Screen {
 public:
  explicit BlindScreen(QWidget* parent = nullptr);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

 private:
  BlindWidget* widget_ = nullptr;
  rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::blind
