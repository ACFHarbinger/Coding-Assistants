#pragma once

// Native Qt 6 "Open questions" sub-list widget for the Lore Atlas Gaps tab (#302).
//
// Renders Kimi Cross's read-only GET /lore/open-questions report grouped by entity,
// oldest first, with age ("17 days"), marker kind pills, and quote. Clicking a row
// selects/focuses the owning entity on the map/graph and offers read-only Open Source.

#include <QSet>
#include <QString>
#include <QWidget>

#include <string>

#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QFrame;
class QLabel;
class QPushButton;
class QScrollArea;
class QVBoxLayout;

namespace rp::dashboard::atlas_shell {

class AtlasOpenQuestionsPanel : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasOpenQuestionsPanel(QWidget* parent = nullptr);

  void set_loading(const QString& message = {});
  void set_error(const QString& message);
  void set_report(const OpenQuestionsReport& report);
  void clear_report();

  void set_search_query(const QString& query);
  void focus_entity_group(const QString& group_id);
  void clear_entity_focus();
  QString focused_group_id() const { return focused_group_id_; }

  void set_reference_date_override(const QString& iso_yyyy_mm_dd);
  QString effective_reference_date() const;

  // Inspection getters for tests.
  int visible_group_count() const { return visible_group_count_; }
  int visible_question_row_count() const { return visible_question_row_count_; }
  QString summary_text() const;
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }

 signals:
  void retry_requested();
  void question_row_clicked(const QString& group_id, const QString& group_label,
                            const QString& anchor);
  void open_source_requested(const QString& file_rel, const QString& anchor,
                             const QString& quote, int line);

 private:
  void build_ui();
  void rebuild_cards();
  void clear_cards();

  OpenQuestionsReport report_;
  bool has_report_ = false;
  QString search_query_;
  QString focused_group_id_;
  QString ref_date_override_;

  QSet<QString> expanded_groups_;
  QSet<QString> show_all_groups_;
  int visible_group_count_ = 0;
  int visible_question_row_count_ = 0;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* header_label_ = nullptr;
  QPushButton* show_all_btn_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QScrollArea* scroll_area_ = nullptr;
  QWidget* cards_host_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
