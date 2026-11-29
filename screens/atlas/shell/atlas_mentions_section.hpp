#pragma once

// Collapsible "Mentions (N)" Inspector section (#301, built from Codex Cross's read-only
// GET /lore/concordance #300).
//
// Features:
//   - Collapsible header showing total occurrence count + near-miss warning count badge.
//   - Shared ScreenStatusStrip inside the body for Loading, Empty, and Error/Server-down (+ Retry).
//   - Near-miss findings for the selected entity rendered as compact report-only amber warning rows
//     ("possible misspelling", no edit actions, read-only Open Source).
//   - Occurrences grouped by markdown file, showing section anchor + line + one-line context and
//     a read-only "Open Source" button on every row.

#include <QFrame>
#include <QSet>
#include <QString>

#include <cstddef>

#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QPushButton;
class QVBoxLayout;
class QWidget;

namespace rp::dashboard::atlas_shell {

class AtlasMentionsSection : public QFrame {
  Q_OBJECT

 public:
  explicit AtlasMentionsSection(QWidget* parent = nullptr);

  void set_loading();
  void set_error(const QString& message);
  void set_mentions(const ConcordanceEntityMentions& mentions);
  void clear_selection();

  void set_expanded(bool expanded);
  bool is_expanded() const { return expanded_; }
  void expand_all_files();

  QString header_text() const;
  size_t occurrence_count() const { return mentions_.total_occurrences; }
  size_t warning_count() const {
    return mentions_.near_miss_findings.size() + mentions_.other_findings.size();
  }
  size_t near_miss_count() const { return mentions_.near_miss_findings.size(); }
  size_t file_group_count() const { return mentions_.file_groups.size(); }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void open_source_requested(const QString& file_rel, const QString& anchor, int line);
  void retry_requested();
  void expanded_changed(bool expanded);

 private:
  void update_header();
  void rebuild_body();
  void clear_rows();

  bool expanded_ = false;
  bool loading_ = false;
  bool has_data_ = false;
  QString error_text_;
  ConcordanceEntityMentions mentions_;
  QSet<QString> expanded_files_;  // Files whose >kInitialRowsPerFile occurrences are all shown.

  QPushButton* header_btn_ = nullptr;
  QWidget* body_widget_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QVBoxLayout* rows_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
