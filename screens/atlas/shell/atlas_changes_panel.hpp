#pragma once

// Native Qt 6 "Recent changes" drawer panel for the Lore Atlas (#296).
//
// Consumes GET /lore/changes?since=<rev> asynchronously via ApiClient (read-only).
// Supports git revision presets (HEAD~5, HEAD~20, HEAD~50), custom revisions/SHAs,
// and ISO calendar dates (YYYY-MM-DD) filtered client-side over a wide revision
// window with automatic short-repo fallback.

#include <QString>
#include <QWidget>

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_changes_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QComboBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QScrollArea;
class QVBoxLayout;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas_shell {

class AtlasChangesPanel : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasChangesPanel(QWidget* parent = nullptr);

  void set_api_client(rp::dashboard::ApiClient* api);
  void set_entity_display_resolver(
      std::function<QString(const QString& kind, const QString& id)> resolver);

  // Syncs the current Atlas selection so the Changes tab can offer a one-click
  // entity filter chip from the active pin/building/character/faction (#308).
  void set_current_selection(const QString& kind, const QString& id, const QString& display_label);

  // Trigger an async fetch using the current "Since" input.
  void refresh();
  // Ensure we have fetched at least once when the user opens the tab.
  void ensure_loaded();

  // Direct filter control (persisted via LayoutStore unless restoring).
  void set_since_input(const QString& value, bool trigger_fetch = true);
  QString since_input() const;
  void set_show_entityless(bool show);
  bool show_entityless() const { return filter_opts_.show_entityless; }
  void set_entity_filter(const QString& kind, const QString& id);
  void clear_entity_filter();
  QString entity_filter_id() const { return QString::fromStdString(filter_opts_.entity_id); }
  QString entity_filter_kind() const { return QString::fromStdString(filter_opts_.entity_kind); }
  void set_author_filter(const QString& author);
  QString author_filter() const { return QString::fromStdString(filter_opts_.author); }
  void set_file_category_filter(ChangeFileCategory category);
  ChangeFileCategory file_category_filter() const { return filter_opts_.file_category; }
  void clear_all_filters();
  void reset_layout();

  // Direct injection / error simulation helpers for tests and offline verification.
  bool load_recent_changes_json(const std::string& json_text,
                                const QString& date_cutoff = {},
                                std::string* error_out = nullptr);
  void simulate_error(int http_status, const QString& message);

  // Inspection getters for tests and #303 map highlight integration.
  bool loaded_once() const { return loaded_once_; }
  int displayed_commit_count() const { return static_cast<int>(displayed_changes_.size()); }
  int entityless_in_window_count() const { return static_cast<int>(entityless_in_window_); }
  int hidden_entityless_count() const { return static_cast<int>(hidden_entityless_); }
  const std::vector<LoreChangeEntry>& displayed_changes() const { return displayed_changes_; }
  const std::string& raw_feed_json() const { return raw_feed_json_; }
  const std::string& filtered_feed_json() const { return filtered_feed_json_; }
  QString active_date_cutoff() const { return active_date_cutoff_; }
  QString active_since_label() const;
  QString active_highlight_label() const;
  QString current_selection_id() const { return current_selection_id_; }
  QString current_selection_kind() const { return current_selection_kind_; }
  QString selected_commit_sha() const { return selected_commit_sha_; }
  void set_selected_commit_sha(const QString& full_sha);
  void clear_selected_commit();
  QString feed_summary() const;
  QString last_copied_sha() const { return last_copied_sha_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void entity_selected(const QString& kind, const QString& id);
  void commit_selected(const QString& full_sha);
  void commit_diff_requested(const QString& full_sha,
                             const QString& date_iso,
                             const QString& author,
                             const QString& subject);
  void feed_changed();
  void commit_hash_copied(const QString& full_sha);
  void feed_load_completed(bool ok);

 private:
  void build_ui();
  void restore_persisted_filter();
  void save_persisted_filters();
  void fetch_with_plan(const SinceQueryPlan& plan, int fallback_step);
  void apply_filters_and_rebuild();
  void refresh_filter_controls();
  void refresh_author_combo();
  void refresh_entity_chip_row();
  void rebuild_cards();
  void clear_cards();
  void update_selected_commit_banner();
  void copy_sha_to_clipboard(const QString& full_sha);
  QString display_label_for_entity(const LoreChangedEntityRef& ref) const;
  QString display_label_for_entity_filter() const;

  rp::dashboard::ApiClient* api_ = nullptr;
  std::function<QString(const QString&, const QString&)> entity_resolver_;

  bool restoring_ = false;
  bool loaded_once_ = false;
  uint64_t fetch_generation_ = 0;

  LoreRecentChangesFeed last_feed_;
  std::string raw_feed_json_;
  std::string filtered_feed_json_;
  QString active_date_cutoff_;
  QString selected_commit_sha_;
  SinceQueryPlan active_plan_;
  ChangesFilterOptions filter_opts_;
  size_t total_in_window_ = 0;
  size_t entityless_in_window_ = 0;
  size_t hidden_entityless_ = 0;
  std::vector<LoreChangeEntry> displayed_changes_;
  QString last_copied_sha_;

  QString current_selection_kind_;
  QString current_selection_id_;
  QString current_selection_label_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLineEdit* since_edit_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QPushButton* file_all_btn_ = nullptr;
  QPushButton* file_bible_btn_ = nullptr;
  QPushButton* file_briefs_btn_ = nullptr;
  QPushButton* file_wmap_btn_ = nullptr;
  QComboBox* author_combo_ = nullptr;
  QPushButton* show_entityless_btn_ = nullptr;
  QWidget* entity_filter_bar_ = nullptr;
  QPushButton* active_entity_chip_ = nullptr;
  QPushButton* selection_entity_chip_ = nullptr;
  QPushButton* clear_filters_btn_ = nullptr;
  QLabel* entity_hint_label_ = nullptr;
  QLabel* summary_label_ = nullptr;
  QWidget* selected_commit_bar_ = nullptr;
  QLabel* selected_commit_label_ = nullptr;
  QPushButton* clear_commit_btn_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
