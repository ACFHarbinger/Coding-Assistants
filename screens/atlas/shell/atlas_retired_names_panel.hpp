#pragma once

// Native Qt 6 "Retired Names" sub-list widget for the Lore Atlas Gaps tab (#320, parent #269).
//
// Consumes /lore/index `retired_names` and /lore/concordance `kind: "retired"` rows (#305):
//   - Groups retired occurrences by name ("Lady Séraphine → now Aster Kensington").
//   - Provides a jump button to the current live entity (never resolves as a live alias).
//   - Displays each document occurrence with file, exact line, context excerpt, and read-only
//     "Open Source" at file:line.
//   - Uses shared ScreenStatusStrip for Loading, Empty, and Error (+ Retry) states.

#include <QSet>
#include <QString>
#include <QWidget>

#include "dashboard/screens/atlas/shell/atlas_retired_names_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QLabel;
class QPushButton;
class QScrollArea;
class QVBoxLayout;

namespace rp::dashboard::atlas_shell {

class AtlasRetiredNamesPanel : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasRetiredNamesPanel(QWidget* parent = nullptr);

  void set_loading(const QString& message = {});
  void set_error(const QString& message);
  void set_summary(const RetiredNamesSummary& summary);
  void clear_summary();
  void set_search_query(const QString& query);

  // Inspection getters for tests and live verification.
  int visible_group_count() const { return visible_group_count_; }
  int visible_occurrence_count() const { return visible_occurrence_count_; }
  QString header_text() const;
  QStringList group_titles() const { return visible_group_titles_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void retry_requested();
  void open_source_requested(const QString& file_rel, const QString& anchor, int line);
  void entity_jump_requested(const QString& entity_kind, const QString& entity_id);

 private:
  void build_ui();
  void rebuild_cards();
  void clear_cards();

  RetiredNamesSummary summary_;
  bool has_summary_ = false;
  bool loading_ = false;
  QString error_text_;
  QString search_query_;

  QSet<QString> collapsed_groups_;
  QSet<QString> expanded_long_groups_;
  int visible_group_count_ = 0;
  int visible_occurrence_count_ = 0;
  QStringList visible_group_titles_;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* header_label_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
