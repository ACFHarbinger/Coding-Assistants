#pragma once

// Native Qt 6 read-only "Decisions" drawer tab panel for the Lore Atlas (#319).
// Consumes Mistral Cross's GET /lore/decisions (#321) asynchronously via ApiClient.
// Lists every dated overseer decision (newest first) and lore_bible §1 canon rules,
// with entity filter chip from the current Atlas selection, ISO date-range filters,
// superseded/supersedes and retired marks, and read-only "Open Source" at exact line.

#include <QString>
#include <QWidget>

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_decisions_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QLabel;
class QLineEdit;
class QPushButton;
class QScrollArea;
class QVBoxLayout;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas_shell {

class AtlasDecisionsPanel : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasDecisionsPanel(QWidget* parent = nullptr);

  void set_api_client(rp::dashboard::ApiClient* api);
  void set_entity_display_resolver(std::function<QString(const QString& id)> resolver);

  // Syncs the current Atlas selection so the Decisions tab offers a one-click
  // entity filter chip from the active pin/building/character/faction.
  void set_current_selection(const QString& kind, const QString& id, const QString& display_label);

  // Syncs the Atlas top-bar search query into the Decisions filter.
  void set_search_query(const QString& query);

  // Async fetch controls.
  void refresh();
  void ensure_loaded();

  // Direct filter controls (persisted via LayoutStore unless restoring).
  void set_entity_filter(const QString& id);
  void clear_entity_filter();
  QString entity_filter_id() const { return QString::fromStdString(filter_opts_.entity_id); }

  void set_date_range(const QString& from_iso, const QString& to_iso);
  QString date_from() const { return QString::fromStdString(filter_opts_.date_from); }
  QString date_to() const { return QString::fromStdString(filter_opts_.date_to); }

  void set_canon_rules_only(bool enabled);
  bool canon_rules_only() const { return filter_opts_.canon_rules_only; }

  void clear_all_filters();
  void reset_layout();

  // Direct JSON injection for offline tests and fixture verification.
  bool load_decisions_json(const std::string& json_text, std::string* error_out = nullptr);

  // Inspection getters for smoke tests.
  bool loaded_once() const { return loaded_once_; }
  int total_decisions_count() const { return static_cast<int>(ledger_.decisions.size()); }
  int displayed_decisions_count() const { return static_cast<int>(displayed_.size()); }
  const std::vector<LoreDecision>& displayed_decisions() const { return displayed_; }
  QString current_selection_id() const { return current_selection_id_; }
  QString summary_text() const;
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void entity_selected(const QString& id);
  void open_source_requested(const QString& file_rel, const QString& anchor, int line);
  void decisions_load_completed(bool ok);

 private:
  void build_ui();
  void restore_persisted_filters();
  void save_persisted_filters();
  void apply_filters_and_rebuild();
  void refresh_filter_controls();
  void refresh_entity_chip_row();
  void rebuild_cards();
  void clear_cards();
  QString display_label_for_entity(const std::string& id) const;

  rp::dashboard::ApiClient* api_ = nullptr;
  std::function<QString(const QString&)> entity_resolver_;

  bool restoring_ = false;
  bool loaded_once_ = false;
  bool has_payload_ = false;
  uint64_t fetch_generation_ = 0;

  LoreDecisionsLedger ledger_;
  DecisionsFilterOptions filter_opts_;
  std::vector<LoreDecision> displayed_;
  size_t render_limit_ = 30;

  QString current_selection_kind_;
  QString current_selection_id_;
  QString current_selection_label_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLineEdit* date_from_edit_ = nullptr;
  QLineEdit* date_to_edit_ = nullptr;
  QPushButton* apply_dates_btn_ = nullptr;
  QPushButton* reload_btn_ = nullptr;
  QPushButton* preset_all_btn_ = nullptr;
  QPushButton* preset_7d_btn_ = nullptr;
  QPushButton* preset_30d_btn_ = nullptr;
  QPushButton* preset_rules_btn_ = nullptr;
  QPushButton* active_entity_chip_ = nullptr;
  QPushButton* selection_entity_chip_ = nullptr;
  QLabel* entity_hint_label_ = nullptr;
  QPushButton* clear_filters_btn_ = nullptr;
  QLabel* summary_label_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
