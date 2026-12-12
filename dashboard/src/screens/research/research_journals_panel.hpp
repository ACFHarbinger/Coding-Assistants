#pragma once

// Research screen, "Journals" tab: journal list with status chips, the
// selected journal rendered by section, its experiment rows as a sortable and
// filterable table, and the "Add result" / "New session" append forms.

#include <QWidget>

#include <string>
#include <vector>

#include "research_model.hpp"

class QComboBox;
class QDateEdit;
class QLabel;
class QLineEdit;
class QListWidget;
class QPlainTextEdit;
class QPushButton;
class QSplitter;
class QTabWidget;
class QTableWidget;
class QTextBrowser;

namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::research {

class ResearchClient;

class JournalsPanel : public QWidget {
  Q_OBJECT

 public:
  explicit JournalsPanel(ResearchClient* client, QWidget* parent = nullptr);

  void reload();
  void set_journals(const std::vector<JournalSummary>& journals);
  void set_journal_detail(const JournalDetail& detail);
  bool select_journal(const QString& id);

  void focus_journal_list();
  void focus_add_result();
  void reset_layout_state();

  // Filters (the UI controls drive these; exposed for tests and deep links).
  void set_filter(const RowFilter& filter);
  RowFilter filter() const { return filter_; }
  void sort_by(RowColumn column, bool ascending);

  // Form submission (also bound to the buttons).
  void submit_add_result();
  void submit_new_session();

  // Inspection helpers for tests.
  const std::vector<JournalSummary>& journals() const { return journals_; }
  const JournalDetail& detail() const { return detail_; }
  const std::vector<ExperimentRow>& visible_rows() const { return visible_rows_; }
  QString selected_journal_id() const { return QString::fromStdString(selected_id_); }
  QTableWidget* table() const { return table_; }
  QTabWidget* inner_tabs() const { return inner_tabs_; }
  QComboBox* verdict_combo() const { return add_verdict_; }
  QLabel* locked_note() const { return locked_note_; }
  QString add_result_message() const;
  QString new_session_message() const;
  common::ScreenStatusStrip* status_strip() const { return status_strip_; }

  // Add-result form fields (tests fill these directly).
  void fill_add_result(const AddRowForm& form);
  AddRowForm add_result_form() const;  // what the form holds now
  void fill_new_session(const NewSessionForm& form);

 signals:
  void run_activated(const QString& run_name);
  void journals_loaded(int count);
  void journal_loaded(const QString& id);
  void row_appended(const QString& id);
  void session_appended(const QString& title);
  void status_message(const QString& text);

 private:
  void build_ui();
  void load_detail(const std::string& id);
  void rebuild_list();
  void rebuild_table();
  void rebuild_sections();
  void rebuild_session_combo();
  void rebuild_filter_choices();
  void show_session_narrative(int visible_row);
  void set_form_message(QLabel* label, const QString& text, bool error);
  std::vector<std::string> existing_ids() const;

  ResearchClient* client_ = nullptr;
  std::vector<JournalSummary> journals_;
  JournalDetail detail_;
  std::vector<ExperimentRow> all_rows_;
  std::vector<ExperimentRow> visible_rows_;
  std::string selected_id_;
  RowFilter filter_;
  RowColumn sort_column_ = RowColumn::Session;
  bool sort_ascending_ = false;
  bool sorted_by_user_ = false;
  bool updating_ = false;

  common::ScreenStatusStrip* status_strip_ = nullptr;
  QSplitter* splitter_ = nullptr;
  QListWidget* journal_list_ = nullptr;
  QLabel* header_title_ = nullptr;
  QLabel* header_meta_ = nullptr;
  QLabel* header_errors_ = nullptr;
  QTabWidget* inner_tabs_ = nullptr;

  QWidget* briefing_ = nullptr;

  // Experiments tab.
  QComboBox* verdict_filter_ = nullptr;
  QComboBox* shots_filter_ = nullptr;
  QComboBox* base_filter_ = nullptr;
  QLineEdit* text_filter_ = nullptr;
  QLabel* count_label_ = nullptr;
  QTableWidget* table_ = nullptr;
  QTextBrowser* narrative_ = nullptr;
  QSplitter* table_splitter_ = nullptr;

  // Sections tab.
  QListWidget* section_list_ = nullptr;
  QTextBrowser* section_view_ = nullptr;

  // Append tab.
  QComboBox* add_session_ = nullptr;
  QLineEdit* add_id_ = nullptr;
  QLineEdit* add_base_ = nullptr;
  QLineEdit* add_shots_ = nullptr;
  QLineEdit* add_change_ = nullptr;
  QLineEdit* add_dev_ = nullptr;
  QLineEdit* add_eval_ = nullptr;
  QComboBox* add_verdict_ = nullptr;
  QLabel* locked_note_ = nullptr;
  QLineEdit* add_run_ = nullptr;
  QPushButton* add_submit_ = nullptr;
  QLabel* add_message_ = nullptr;
  QDateEdit* sess_date_ = nullptr;
  QLineEdit* sess_title_ = nullptr;
  QPlainTextEdit* sess_narrative_ = nullptr;
  QPushButton* sess_submit_ = nullptr;
  QLabel* sess_message_ = nullptr;
};

}  // namespace rp::dashboard::research
