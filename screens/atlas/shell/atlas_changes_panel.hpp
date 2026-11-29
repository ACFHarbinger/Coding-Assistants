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

  // Trigger an async fetch using the current "Since" input.
  void refresh();
  // Ensure we have fetched at least once when the user opens the tab.
  void ensure_loaded();

  // Direct filter control (persisted via LayoutStore unless restoring).
  void set_since_input(const QString& value, bool trigger_fetch = true);
  QString since_input() const;
  void reset_layout();

  // Direct injection / error simulation helpers for tests and offline verification.
  bool load_recent_changes_json(const std::string& json_text,
                                const QString& date_cutoff = {},
                                std::string* error_out = nullptr);
  void simulate_error(int http_status, const QString& message);

  // Inspection getters for tests.
  bool loaded_once() const { return loaded_once_; }
  int displayed_commit_count() const { return static_cast<int>(displayed_changes_.size()); }
  const std::vector<LoreChangeEntry>& displayed_changes() const { return displayed_changes_; }
  const std::string& raw_feed_json() const { return raw_feed_json_; }
  QString active_date_cutoff() const { return active_date_cutoff_; }
  QString active_since_label() const;
  QString selected_commit_sha() const { return selected_commit_sha_; }
  void set_selected_commit_sha(const QString& full_sha);
  void clear_selected_commit();
  QString feed_summary() const;
  QString last_copied_sha() const { return last_copied_sha_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void entity_selected(const QString& kind, const QString& id);
  void commit_selected(const QString& full_sha);
  void feed_changed();
  void commit_hash_copied(const QString& full_sha);
  void feed_load_completed(bool ok);

 private:
  void build_ui();
  void restore_persisted_filter();
  void fetch_with_plan(const SinceQueryPlan& plan, int fallback_step);
  void rebuild_cards();
  void clear_cards();
  void update_selected_commit_banner();
  void copy_sha_to_clipboard(const QString& full_sha);
  QString display_label_for_entity(const LoreChangedEntityRef& ref) const;

  rp::dashboard::ApiClient* api_ = nullptr;
  std::function<QString(const QString&, const QString&)> entity_resolver_;

  bool restoring_ = false;
  bool loaded_once_ = false;
  uint64_t fetch_generation_ = 0;

  LoreRecentChangesFeed last_feed_;
  std::string raw_feed_json_;
  QString active_date_cutoff_;
  QString selected_commit_sha_;
  SinceQueryPlan active_plan_;
  std::vector<LoreChangeEntry> displayed_changes_;
  QString last_copied_sha_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLineEdit* since_edit_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QLabel* summary_label_ = nullptr;
  QWidget* selected_commit_bar_ = nullptr;
  QLabel* selected_commit_label_ = nullptr;
  QPushButton* clear_commit_btn_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
