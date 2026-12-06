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
#include "best_of_four_widget.hpp"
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
  void select_prev_pair();
  void select_next_pair();
  int current_pair_row() const;
  std::string current_pair_id() const;
  QString progress_text() const;
  // Action triggers for command palette (#250).
  void trigger_save_draft();
  void trigger_submit();
  void trigger_reveal();
  BestOfFourWidget* best_of_four() const { return best_of_four_; }

 private:
  void build_ui();
  void load_info(const std::string& pack);
  void save(bool submit);
  std::string pair_id_for_item(const QListWidgetItem* item) const;
  void refresh_pair_item(QListWidgetItem* item);
  void refresh_all_pair_items();
  void sync_current_pair_controls();
  void update_progress();
  void update_nav_buttons();
  void set_error_text(const QString& text);

  ApiClient* api_ = nullptr;
  std::string pack_;
  PackInfo info_{};
  std::map<std::string, Pick> picks_;
  bool sealed_ = false;
  bool syncing_pair_ui_ = false;

  QComboBox* packs_box_ = nullptr;
  QLineEdit* reviewer_edit_ = nullptr;
  QPushButton* prev_pair_btn_ = nullptr;
  QPushButton* next_pair_btn_ = nullptr;
  QLabel* progress_label_ = nullptr;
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
  BestOfFourWidget* best_of_four_ = nullptr;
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
