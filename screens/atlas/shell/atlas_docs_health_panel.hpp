#pragma once

// Native Qt 6 "Docs health" sub-list widget for the Lore Atlas Gaps tab (#307).
//
// Consumes Codex Cross's read-only GET /lore/docs-links (#312):
//   - Displays broken links, anchors, and art citations in docs/design/ and docs/planning/.
//   - Archive findings (docs/archive/) are hidden by default behind an "Archive" toggle.
//   - Grouped by file with read-only "Open Source" at the exact line on every row.
//   - When an entity is selected, filters to docs mentioning that entity (using the #301
//     concordance cache), with a clear filter chip and one-click "Show all" override.

#include <QSet>
#include <QString>
#include <QWidget>

#include <string>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_docs_health_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QLabel;
class QPushButton;
class QScrollArea;
class QVBoxLayout;

namespace rp::dashboard::atlas_shell {

class AtlasDocsHealthPanel : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasDocsHealthPanel(QWidget* parent = nullptr);

  void set_loading(const QString& message = {});
  void set_error(const QString& message);
  void set_report(const DocsHealthReport& report);
  void clear_report();

  void set_include_archive(bool include);
  bool include_archive() const { return include_archive_; }

  void set_search_query(const QString& query);

  // Filters Docs health to the docs mentioning the selected entity (from #301 concordance cache).
  void set_entity_filter(const QString& entity_id, const QString& entity_label,
                         const std::vector<std::string>& mentioned_files);
  void clear_entity_filter();
  bool entity_filter_active() const { return entity_filter_active_; }
  QString entity_filter_id() const { return entity_filter_id_; }

  // Inspection getters for tests and demos.
  int visible_file_count() const { return visible_file_count_; }
  int visible_finding_count() const { return visible_finding_count_; }
  int hidden_archive_count() const { return hidden_archive_count_; }
  QString header_text() const;
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void retry_requested();
  void open_source_requested(const QString& file_rel, int line);
  void include_archive_changed(bool include);

 private:
  void build_ui();
  void rebuild_cards();
  void clear_cards();
  void sync_header_controls();

  DocsHealthReport report_;
  bool has_report_ = false;
  bool loading_ = false;
  QString error_text_;

  bool include_archive_ = false;
  QString search_query_;
  bool entity_filter_active_ = false;
  QString entity_filter_id_;
  QString entity_filter_label_;
  std::vector<std::string> entity_mentioned_files_;

  QSet<QString> collapsed_files_;
  QSet<QString> expanded_long_files_;
  bool show_all_archive_files_ = false;
  int visible_file_count_ = 0;
  int visible_finding_count_ = 0;
  int hidden_archive_count_ = 0;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* header_label_ = nullptr;
  QPushButton* archive_toggle_btn_ = nullptr;
  QPushButton* show_all_btn_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
