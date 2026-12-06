#include "research_journals_panel.hpp"

#include <QBrush>
#include <QColor>
#include <QComboBox>
#include <QDate>
#include <QDateEdit>
#include <QFont>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include "paper_briefing.hpp"
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextBrowser>
#include <QVBoxLayout>

#include <algorithm>

#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"
#include "research_net.hpp"

namespace rp::dashboard::research {

namespace {

constexpr const char* kScreenId = "research";
constexpr int kRoleId = Qt::UserRole + 1;

QString qs(const std::string& s) { return QString::fromStdString(s); }

QString chip_style(StatusTone tone) {
  switch (tone) {
    case StatusTone::Active:
      return "background:#1e7d4f; color:white; border-radius:8px; padding:1px 8px; font-size:11px;";
    case StatusTone::Paused:
      return "background:#b7791f; color:white; border-radius:8px; padding:1px 8px; font-size:11px;";
    case StatusTone::Closed:
      return "background:#5a6478; color:white; border-radius:8px; padding:1px 8px; font-size:11px;";
    case StatusTone::Other: break;
  }
  return "background:#3d4b66; color:white; border-radius:8px; padding:1px 8px; font-size:11px;";
}

QColor tone_color(DeltaTone tone) {
  switch (tone) {
    case DeltaTone::Positive: return QColor("#26a65b");
    case DeltaTone::Negative: return QColor("#e0435e");
    default: return QColor();
  }
}

QColor highlight_color(RowHighlight h) {
  // Translucent so the tint reads on both the dark and the light theme.
  switch (h) {
    case RowHighlight::Keep: return QColor(38, 166, 91, 48);
    case RowHighlight::Candidate: return QColor(240, 173, 40, 56);
    case RowHighlight::Locked: return QColor(91, 120, 230, 64);
    case RowHighlight::None: break;
  }
  return QColor();
}

QString session_label(const JournalSession& s) {
  return qs(s.date) + " · " + qs(s.title);
}

std::string score_md(const ScoreCell& c) {
  if (!c.present) return "—";
  return c.text.empty() ? (c.value ? format_score(*c.value) : "—") : c.text;
}

}  // namespace

JournalsPanel::JournalsPanel(ResearchClient* client, QWidget* parent)
    : QWidget(parent), client_(client) {
  build_ui();
}

void JournalsPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(6);

  status_strip_ = new common::ScreenStatusStrip(this);
  root->addWidget(status_strip_);
  connect(status_strip_, &common::ScreenStatusStrip::retry_clicked, this, &JournalsPanel::reload);

  splitter_ = new QSplitter(Qt::Horizontal, this);
  root->addWidget(splitter_, 1);

  // --- left: journal list -----------------------------------------------------
  auto* left = new QWidget(splitter_);
  auto* left_layout = new QVBoxLayout(left);
  left_layout->setContentsMargins(0, 0, 0, 0);
  auto* list_title = new QLabel(tr("Journals"), left);
  QFont lf = list_title->font();
  lf.setBold(true);
  list_title->setFont(lf);
  left_layout->addWidget(list_title);
  journal_list_ = new QListWidget(left);
  journal_list_->setObjectName("researchJournalList");
  left_layout->addWidget(journal_list_, 1);
  connect(journal_list_, &QListWidget::currentRowChanged, this, [this](int row) {
    if (updating_ || row < 0) return;
    auto* item = journal_list_->item(row);
    if (!item) return;
    const std::string id = item->data(kRoleId).toString().toStdString();
    if (id == selected_id_ && detail_.id == id) return;
    selected_id_ = id;
    load_detail(id);
  });

  // --- right: journal view ----------------------------------------------------
  auto* right = new QWidget(splitter_);
  auto* right_layout = new QVBoxLayout(right);
  right_layout->setContentsMargins(4, 0, 0, 0);
  header_title_ = new QLabel(tr("Select a journal"), right);
  QFont hf = header_title_->font();
  hf.setPointSize(hf.pointSize() + 3);
  hf.setBold(true);
  header_title_->setFont(hf);
  header_title_->setWordWrap(true);
  right_layout->addWidget(header_title_);
  header_meta_ = new QLabel(right);
  header_meta_->setStyleSheet("color: #8f9bb3;");
  header_meta_->setWordWrap(true);
  header_meta_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  right_layout->addWidget(header_meta_);
  header_errors_ = new QLabel(right);
  header_errors_->setStyleSheet("color: #f39c12;");
  header_errors_->setWordWrap(true);
  header_errors_->hide();
  right_layout->addWidget(header_errors_);

  inner_tabs_ = new QTabWidget(right);
  right_layout->addWidget(inner_tabs_, 1);

  // Experiments.
  auto* exp = new QWidget(inner_tabs_);
  auto* exp_layout = new QVBoxLayout(exp);
  auto* filter_row = new QHBoxLayout();
  verdict_filter_ = new QComboBox(exp);
  verdict_filter_->addItem(tr("Any verdict"), QString());
  for (const auto& v : allowed_verdicts()) verdict_filter_->addItem(qs(v), qs(v));
  shots_filter_ = new QComboBox(exp);
  shots_filter_->setEditable(true);
  shots_filter_->addItem(QString());
  shots_filter_->addItem("all");
  for (const auto& s : dev_shots()) shots_filter_->addItem(qs(s.substr(0, s.find('_'))));
  shots_filter_->lineEdit()->setPlaceholderText(tr("Any shots"));
  shots_filter_->setMinimumWidth(110);
  base_filter_ = new QComboBox(exp);
  base_filter_->addItem(tr("Any base"), QString());
  text_filter_ = new QLineEdit(exp);
  text_filter_->setPlaceholderText(tr("Search ID, change, run, verdict, session…"));
  text_filter_->setClearButtonEnabled(true);
  filter_row->addWidget(new QLabel(tr("Verdict"), exp));
  filter_row->addWidget(verdict_filter_);
  filter_row->addWidget(new QLabel(tr("Shots"), exp));
  filter_row->addWidget(shots_filter_);
  filter_row->addWidget(new QLabel(tr("Base"), exp));
  filter_row->addWidget(base_filter_);
  filter_row->addWidget(text_filter_, 1);
  count_label_ = new QLabel(exp);
  count_label_->setStyleSheet("color: #8f9bb3;");
  filter_row->addWidget(count_label_);
  exp_layout->addLayout(filter_row);

  table_splitter_ = new QSplitter(Qt::Vertical, exp);
  table_ = new QTableWidget(table_splitter_);
  table_->setObjectName("researchExperimentTable");
  table_->setColumnCount(static_cast<int>(RowColumn::Count));
  QStringList headers;
  for (int c = 0; c < static_cast<int>(RowColumn::Count); ++c) {
    headers << QString::fromUtf8(row_column_label(static_cast<RowColumn>(c)));
  }
  table_->setHorizontalHeaderLabels(headers);
  table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  table_->setSelectionMode(QAbstractItemView::SingleSelection);
  table_->setWordWrap(true);
  table_->verticalHeader()->hide();
  table_->horizontalHeader()->setSectionResizeMode(QHeaderView::Interactive);
  table_->horizontalHeader()->setStretchLastSection(true);
  table_->horizontalHeader()->setSortIndicatorShown(true);
  table_->horizontalHeader()->setSectionsClickable(true);
  table_->setColumnWidth(static_cast<int>(RowColumn::Session), 96);
  table_->setColumnWidth(static_cast<int>(RowColumn::Id), 70);
  table_->setColumnWidth(static_cast<int>(RowColumn::Base), 56);
  table_->setColumnWidth(static_cast<int>(RowColumn::Shots), 90);
  table_->setColumnWidth(static_cast<int>(RowColumn::Change), 320);
  table_->setColumnWidth(static_cast<int>(RowColumn::Dev), 130);
  table_->setColumnWidth(static_cast<int>(RowColumn::Eval), 130);
  table_->setColumnWidth(static_cast<int>(RowColumn::Verdict), 120);
  narrative_ = new QTextBrowser(table_splitter_);
  narrative_->setOpenExternalLinks(false);
  narrative_->setPlaceholderText(tr("Select a row to read its session notes."));
  exp_layout->addWidget(table_splitter_, 1);
  inner_tabs_->addTab(exp, tr("Experiments"));

  connect(table_->horizontalHeader(), &QHeaderView::sectionClicked, this, [this](int col) {
    const auto c = static_cast<RowColumn>(col);
    const bool asc = (c == sort_column_ && sorted_by_user_) ? !sort_ascending_
                     : !(c == RowColumn::Dev || c == RowColumn::Eval || c == RowColumn::Session);
    sort_by(c, asc);
  });
  connect(table_, &QTableWidget::cellClicked, this, [this](int row, int col) {
    show_session_narrative(row);
    if (col == static_cast<int>(RowColumn::Run) && row >= 0 &&
        row < static_cast<int>(visible_rows_.size()) && !visible_rows_[row].run.empty()) {
      emit run_activated(qs(visible_rows_[row].run));
    }
  });
  connect(table_, &QTableWidget::currentCellChanged, this,
          [this](int row, int, int, int) { show_session_narrative(row); });

  auto refilter = [this]() {
    if (updating_) return;
    filter_.verdict = verdict_filter_->currentData().toString().toStdString();
    filter_.shots = shots_filter_->currentText().trimmed().toStdString();
    filter_.base = base_filter_->currentData().toString().toStdString();
    filter_.text = text_filter_->text().trimmed().toStdString();
    common::LayoutStore::save_filter_string(kScreenId, "journal_verdict", qs(filter_.verdict));
    common::LayoutStore::save_filter_string(kScreenId, "journal_shots", qs(filter_.shots));
    common::LayoutStore::save_filter_string(kScreenId, "journal_text", qs(filter_.text));
    rebuild_table();
  };
  connect(verdict_filter_, &QComboBox::currentIndexChanged, this, refilter);
  connect(shots_filter_, &QComboBox::currentTextChanged, this, refilter);
  connect(base_filter_, &QComboBox::currentIndexChanged, this, refilter);
  connect(text_filter_, &QLineEdit::textChanged, this, refilter);

  // Sections.
  auto* secs = new QSplitter(Qt::Horizontal, inner_tabs_);
  section_list_ = new QListWidget(secs);
  section_view_ = new QTextBrowser(secs);
  section_view_->setOpenExternalLinks(false);
  secs->setStretchFactor(0, 0);
  secs->setStretchFactor(1, 1);
  secs->setSizes({200, 700});
  inner_tabs_->addTab(secs, tr("Sections"));
  connect(section_list_, &QListWidget::currentRowChanged, this, [this](int) { rebuild_sections(); });

  // Append forms.
  auto* append_scroll = new QScrollArea(inner_tabs_);
  append_scroll->setWidgetResizable(true);
  auto* append = new QWidget(append_scroll);
  auto* append_layout = new QVBoxLayout(append);

  auto* add_box = new QGroupBox(tr("Add result"), append);
  auto* add_form = new QFormLayout(add_box);
  add_session_ = new QComboBox(add_box);
  add_id_ = new QLineEdit(add_box);
  add_id_->setObjectName("researchAddId");
  add_id_->setPlaceholderText(tr("unique ID, e.g. g_cfg30b"));
  add_base_ = new QLineEdit(add_box);
  add_base_->setPlaceholderText(tr("ID or name of the config the change applies to, e.g. c3"));
  add_shots_ = new QLineEdit(add_box);
  add_shots_->setPlaceholderText(tr("all, or a comma list (dev4, dev5)"));
  add_change_ = new QLineEdit(add_box);
  add_change_->setPlaceholderText(tr("one atomic change, e.g. `cfg` 5.0 → 3.0"));
  add_dev_ = new QLineEdit(add_box);
  add_dev_->setPlaceholderText(tr("0.7546 (−0.0003) — blank = —"));
  add_eval_ = new QLineEdit(add_box);
  add_eval_->setPlaceholderText(tr("0.6868 (+0.0200) — blank = —"));
  add_verdict_ = new QComboBox(add_box);
  add_verdict_->setObjectName("researchAddVerdict");
  for (const auto& v : allowed_verdicts()) {
    if (v == "locked") {
      add_verdict_->addItem(tr("locked — overseer decides"), qs(v));
    } else {
      add_verdict_->addItem(qs(v), qs(v));
    }
  }
  add_verdict_->setCurrentIndex(add_verdict_->findData(QStringLiteral("pending")));
  locked_note_ = new QLabel(
      tr("Overseer decides: only Overseer Cross turns a candidate into locked."), add_box);
  locked_note_->setStyleSheet("color: #f39c12;");
  locked_note_->setWordWrap(true);
  locked_note_->hide();
  connect(add_verdict_, &QComboBox::currentIndexChanged, this, [this](int) {
    locked_note_->setVisible(add_verdict_->currentData().toString() == "locked");
  });
  add_run_ = new QLineEdit(add_box);
  add_run_->setPlaceholderText(tr("run folder, e.g. _agent_claude_g_cfg30b"));
  add_submit_ = new QPushButton(tr("Append row"), add_box);
  add_message_ = new QLabel(add_box);
  add_message_->setWordWrap(true);
  add_message_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  add_message_->hide();
  add_form->addRow(tr("Session"), add_session_);
  add_form->addRow(tr("ID"), add_id_);
  add_form->addRow(tr("Base"), add_base_);
  add_form->addRow(tr("Shots"), add_shots_);
  add_form->addRow(tr("Change"), add_change_);
  add_form->addRow(tr("DEV"), add_dev_);
  add_form->addRow(tr("EVAL"), add_eval_);
  add_form->addRow(tr("Verdict"), add_verdict_);
  add_form->addRow(QString(), locked_note_);
  add_form->addRow(tr("Run"), add_run_);
  add_form->addRow(QString(), add_submit_);
  add_form->addRow(QString(), add_message_);
  append_layout->addWidget(add_box);
  connect(add_submit_, &QPushButton::clicked, this, &JournalsPanel::submit_add_result);

  auto* sess_box = new QGroupBox(tr("New session"), append);
  auto* sess_form = new QFormLayout(sess_box);
  sess_date_ = new QDateEdit(QDate::currentDate(), sess_box);
  sess_date_->setDisplayFormat("yyyy-MM-dd");
  sess_date_->setCalendarPopup(true);
  sess_title_ = new QLineEdit(sess_box);
  sess_title_->setPlaceholderText(tr("short title, e.g. Seed re-check on c3 (Claude Cross)"));
  sess_narrative_ = new QPlainTextEdit(sess_box);
  sess_narrative_->setPlaceholderText(tr("A few lines of narrative (markdown)."));
  sess_narrative_->setMaximumHeight(120);
  sess_submit_ = new QPushButton(tr("Insert session at the top of the log"), sess_box);
  sess_message_ = new QLabel(sess_box);
  sess_message_->setWordWrap(true);
  sess_message_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  sess_message_->hide();
  sess_form->addRow(tr("Date"), sess_date_);
  sess_form->addRow(tr("Title"), sess_title_);
  sess_form->addRow(tr("Narrative"), sess_narrative_);
  sess_form->addRow(QString(), sess_submit_);
  sess_form->addRow(QString(), sess_message_);
  append_layout->addWidget(sess_box);
  append_layout->addStretch(1);
  connect(sess_submit_, &QPushButton::clicked, this, &JournalsPanel::submit_new_session);
  append_scroll->setWidget(append);
  inner_tabs_->addTab(append_scroll, tr("Append"));

  splitter_->setStretchFactor(0, 0);
  splitter_->setStretchFactor(1, 1);
  common::LayoutStore::bind_splitter(kScreenId, "journals", splitter_, {240, 960});
  common::LayoutStore::bind_splitter(kScreenId, "journal_table", table_splitter_, {420, 160});

  // Restore persisted filters.
  {
    QSignalBlocker b1(verdict_filter_);
    QSignalBlocker b2(shots_filter_);
    QSignalBlocker b3(text_filter_);
    filter_.verdict =
        common::LayoutStore::load_filter_string(kScreenId, "journal_verdict").toStdString();
    filter_.shots = common::LayoutStore::load_filter_string(kScreenId, "journal_shots").toStdString();
    filter_.text = common::LayoutStore::load_filter_string(kScreenId, "journal_text").toStdString();
    if (int i = verdict_filter_->findData(qs(filter_.verdict)); i >= 0) {
      verdict_filter_->setCurrentIndex(i);
    }
    shots_filter_->setCurrentText(qs(filter_.shots));
    text_filter_->setText(qs(filter_.text));
  }
  rebuild_table();
}

void JournalsPanel::reset_layout_state() {
  splitter_->setSizes({240, 960});
  table_splitter_->setSizes({420, 160});
  set_filter(RowFilter{});
  sorted_by_user_ = false;
  sort_column_ = RowColumn::Session;
  sort_ascending_ = false;
  rebuild_table();
}

void JournalsPanel::reload() {
  if (!client_) return;
  status_strip_->set_loading(tr("Loading research journals…"));
  client_->get("/research/journals", this, [this](const HttpResult& r) {
    if (!r.ok) {
      status_strip_->set_error(tr("Could not load journals: %1").arg(r.error));
      emit status_message(r.error);
      return;
    }
    std::vector<JournalSummary> list;
    std::string err;
    if (!parse_journals_json(r.body_str(), list, &err)) {
      status_strip_->set_error(tr("Journal list is malformed: %1").arg(qs(err)));
      return;
    }
    set_journals(list);
  });
}

void JournalsPanel::set_journals(const std::vector<JournalSummary>& journals) {
  journals_ = journals;
  if (journals_.empty()) {
    status_strip_->set_empty(tr("No research journals yet"),
                             tr("Journals live in docs/design/journals/ and docs/moon/research/ (see the journal README for "
                                "the format)."));
  } else {
    status_strip_->settle();
  }
  rebuild_list();
  emit journals_loaded(static_cast<int>(journals_.size()));
  // Keep the current journal if it still exists, else open the first.
  std::string want = selected_id_;
  bool found = false;
  for (const auto& j : journals_) found = found || j.id == want;
  if (!found && !journals_.empty()) want = journals_.front().id;
  if (!want.empty() && found) {
    selected_id_ = want;
    load_detail(want);  // refresh
  } else if (!want.empty()) {
    select_journal(qs(want));
  }
}

void JournalsPanel::rebuild_list() {
  updating_ = true;
  journal_list_->clear();
  int select_row = -1;
  for (size_t i = 0; i < journals_.size(); ++i) {
    const auto& j = journals_[i];
    auto* item = new QListWidgetItem(journal_list_);
    item->setData(kRoleId, qs(j.id));
    item->setToolTip(qs(j.path));
    auto* w = new QWidget(journal_list_);
    auto* v = new QVBoxLayout(w);
    v->setContentsMargins(6, 4, 6, 4);
    v->setSpacing(2);
    auto* title = new QLabel(qs(j.title.empty() ? j.id : j.title), w);
    title->setWordWrap(true);
    QFont tf = title->font();
    tf.setBold(true);
    title->setFont(tf);
    v->addWidget(title);
    auto* chips = new QHBoxLayout();
    chips->setSpacing(4);
    auto* status = new QLabel(qs(j.status.empty() ? std::string("unknown") : j.status), w);
    status->setObjectName("researchStatusChip");
    status->setStyleSheet(chip_style(journal_status_tone(j.status)));
    chips->addWidget(status);
    if (!j.pipeline.empty()) {
      auto* pipe = new QLabel(qs(j.pipeline), w);
      pipe->setStyleSheet(chip_style(StatusTone::Other));
      chips->addWidget(pipe);
    }
    if (j.errors > 0) {
      auto* errs = new QLabel(tr("%n parse error(s)", nullptr, j.errors), w);
      errs->setStyleSheet(
          "background:#c0392b; color:white; border-radius:8px; padding:1px 8px; font-size:11px;");
      chips->addWidget(errs);
    }
    chips->addStretch(1);
    v->addLayout(chips);
    auto* meta = new QLabel(tr("%n row(s) · updated %1", nullptr, j.rows).arg(qs(j.updated)), w);
    meta->setStyleSheet("color: #8f9bb3; font-size: 11px;");
    v->addWidget(meta);
    item->setSizeHint(w->sizeHint());
    journal_list_->setItemWidget(item, w);
    if (j.id == selected_id_) select_row = static_cast<int>(i);
  }
  if (select_row >= 0) journal_list_->setCurrentRow(select_row);
  updating_ = false;
}

bool JournalsPanel::select_journal(const QString& id) {
  for (int i = 0; i < journal_list_->count(); ++i) {
    if (journal_list_->item(i)->data(kRoleId).toString() == id) {
      selected_id_ = id.toStdString();
      {
        QSignalBlocker block(journal_list_);
        journal_list_->setCurrentRow(i);
      }
      load_detail(selected_id_);
      return true;
    }
  }
  // Not listed (yet): remember it and fetch directly.
  selected_id_ = id.toStdString();
  if (!selected_id_.empty()) load_detail(selected_id_);
  return false;
}

void JournalsPanel::load_detail(const std::string& id) {
  if (!client_ || id.empty()) return;
  status_strip_->set_loading(tr("Loading journal %1…").arg(qs(id)));
  const QString path = "/research/journals/" + qs(url_encode_component(id));
  client_->get(path, this, [this, id](const HttpResult& r) {
    if (id != selected_id_) return;  // stale
    if (!r.ok) {
      status_strip_->set_error(tr("Could not load journal %1: %2").arg(qs(id), r.error));
      return;
    }
    JournalDetail d;
    std::string err;
    if (!parse_journal_detail_json(r.body_str(), d, &err)) {
      status_strip_->set_error(tr("Journal %1 is malformed: %2").arg(qs(id), qs(err)));
      return;
    }
    if (d.id.empty()) d.id = id;
    status_strip_->settle();
    const bool open_briefing = detail_.id != id || inner_tabs_->currentWidget() == briefing_;
    const auto data = QJsonDocument::fromJson(r.body).object().value("briefing");
    set_journal_detail(d);
    if (data.isObject()) {
      briefing_ = make_paper_briefing(data.toObject(), qs(id), client_, inner_tabs_);
      inner_tabs_->addTab(briefing_, tr("Paper briefing"));
      if (open_briefing) inner_tabs_->setCurrentWidget(briefing_);
    }
  });
}

void JournalsPanel::set_journal_detail(const JournalDetail& detail) {
  if (briefing_) {
    inner_tabs_->removeTab(inner_tabs_->indexOf(briefing_));
    delete briefing_;
    briefing_ = nullptr;
  }
  detail_ = detail;
  if (selected_id_.empty()) selected_id_ = detail_.id;
  all_rows_ = detail_.all_rows();
  const std::string title = detail_.front("title");
  header_title_->setText(qs(title.empty() ? detail_.id : title));
  QStringList meta;
  if (!detail_.front("status").empty()) meta << tr("status: %1").arg(qs(detail_.front("status")));
  if (!detail_.front("pipeline").empty()) meta << tr("pipeline: %1").arg(qs(detail_.front("pipeline")));
  if (!detail_.front("updated").empty()) meta << tr("updated %1").arg(qs(detail_.front("updated")));
  QString meta_text = meta.join("  ·  ");
  if (!detail_.front("baseline").empty()) {
    meta_text += "\n" + tr("baseline: %1").arg(qs(detail_.front("baseline")));
  }
  if (!detail_.front("candidate").empty() && detail_.front("candidate") != "null") {
    meta_text += "\n" + tr("candidate: %1").arg(qs(detail_.front("candidate")));
  }
  meta_text += "\n" + qs(detail_.path);
  header_meta_->setText(meta_text);
  if (!detail_.errors.empty()) {
    QStringList lines;
    for (const auto& e : detail_.errors) {
      lines << tr("line %1: %2").arg(e.line).arg(qs(e.message));
    }
    header_errors_->setText(tr("Parse problems in this journal:\n") + lines.join("\n"));
    header_errors_->show();
  } else {
    header_errors_->hide();
  }
  rebuild_filter_choices();
  rebuild_table();
  {
    QSignalBlocker b(section_list_);
    section_list_->clear();
    section_list_->addItem(tr("All sections"));
    for (const auto& s : detail_.sections) section_list_->addItem(qs(s.heading));
    section_list_->setCurrentRow(0);
  }
  rebuild_sections();
  rebuild_session_combo();
  narrative_->clear();
  emit journal_loaded(qs(detail_.id));
}

void JournalsPanel::rebuild_filter_choices() {
  QSignalBlocker b(base_filter_);
  const QString prev = qs(filter_.base);
  base_filter_->clear();
  base_filter_->addItem(tr("Any base"), QString());
  for (const auto& b2 : distinct_bases(all_rows_)) base_filter_->addItem(qs(b2), qs(b2));
  const int idx = base_filter_->findData(prev);
  base_filter_->setCurrentIndex(idx >= 0 ? idx : 0);
  if (idx < 0) filter_.base.clear();
}

void JournalsPanel::set_filter(const RowFilter& filter) {
  updating_ = true;
  filter_ = filter;
  verdict_filter_->setCurrentIndex(std::max(0, verdict_filter_->findData(qs(filter.verdict))));
  shots_filter_->setCurrentText(qs(filter.shots));
  int bi = base_filter_->findData(qs(filter.base));
  if (bi < 0 && !filter.base.empty()) {
    base_filter_->addItem(qs(filter.base), qs(filter.base));
    bi = base_filter_->count() - 1;
  }
  base_filter_->setCurrentIndex(std::max(0, bi));
  text_filter_->setText(qs(filter.text));
  updating_ = false;
  rebuild_table();
}

void JournalsPanel::sort_by(RowColumn column, bool ascending) {
  sort_column_ = column;
  sort_ascending_ = ascending;
  sorted_by_user_ = true;
  rebuild_table();
}

void JournalsPanel::rebuild_table() {
  visible_rows_ = filter_rows(all_rows_, filter_);
  if (sorted_by_user_) sort_rows(visible_rows_, sort_column_, sort_ascending_);
  table_->horizontalHeader()->setSortIndicator(
      sorted_by_user_ ? static_cast<int>(sort_column_) : -1,
      sort_ascending_ ? Qt::AscendingOrder : Qt::DescendingOrder);
  table_->setRowCount(static_cast<int>(visible_rows_.size()));
  for (int r = 0; r < static_cast<int>(visible_rows_.size()); ++r) {
    const auto& row = visible_rows_[r];
    const QColor tint = highlight_color(row_highlight(row.verdict));
    auto set = [&](RowColumn col, const QString& text, const QString& tip = QString()) {
      auto* item = new QTableWidgetItem(text);
      if (!tip.isEmpty()) item->setToolTip(tip);
      if (tint.isValid()) item->setBackground(tint);
      table_->setItem(r, static_cast<int>(col), item);
      return item;
    };
    set(RowColumn::Session, qs(row.session_date), qs(row.session_title));
    auto* id_item = set(RowColumn::Id, qs(row.id));
    if (row_highlight(row.verdict) != RowHighlight::None) {
      QFont f = id_item->font();
      f.setBold(true);
      id_item->setFont(f);
    }
    set(RowColumn::Base, qs(row.base));
    set(RowColumn::Shots, qs(strip_markdown_inline(row.shots)));
    const QString change = qs(strip_markdown_inline(row.change));
    set(RowColumn::Change, change, change);
    for (RowColumn col : {RowColumn::Dev, RowColumn::Eval}) {
      const ScoreCell& cell = col == RowColumn::Dev ? row.dev : row.eval;
      QString text = cell.present ? qs(strip_markdown_inline(cell.text)) : QStringLiteral("—");
      if (cell.present && text.isEmpty() && cell.value) {
        text = qs(format_score(*cell.value));
        if (cell.delta) text += " (" + qs(format_delta(*cell.delta)) + ")";
      }
      auto* item = set(col, text, cell.present ? qs(cell.text) : tr("not scored"));
      const QColor c = tone_color(delta_tone(cell));
      if (c.isValid()) item->setForeground(c);
      if (is_bold_cell(cell.text)) {
        QFont f = item->font();
        f.setBold(true);
        item->setFont(f);
      }
    }
    set(RowColumn::Verdict, qs(strip_markdown_inline(row.verdict_text)), qs(row.verdict_text));
    auto* run = set(RowColumn::Run, qs(row.run),
                    row.run.empty() ? QString() : tr("Open %1 in the Runs tab").arg(qs(row.run)));
    if (!row.run.empty()) {
      QFont f = run->font();
      f.setUnderline(true);
      run->setFont(f);
      run->setForeground(QColor("#4f8fe6"));
    }
  }
  table_->resizeRowsToContents();
  const int total = static_cast<int>(all_rows_.size());
  const int shown = static_cast<int>(visible_rows_.size());
  count_label_->setText(shown == total ? tr("%n row(s)", nullptr, total)
                                       : tr("%1 of %2 rows").arg(shown).arg(total));
  if (!detail_.id.empty() && total == 0) {
    narrative_->setPlainText(tr("This journal has no experiment rows yet. Use Append → Add result."));
  } else if (total > 0 && shown == 0) {
    narrative_->setPlainText(tr("No rows match the filters."));
  }
}

void JournalsPanel::show_session_narrative(int visible_row) {
  if (visible_row < 0 || visible_row >= static_cast<int>(visible_rows_.size())) return;
  const auto& row = visible_rows_[visible_row];
  for (const auto& s : detail_.sessions) {
    if (s.anchor == row.session_anchor && s.date == row.session_date) {
      narrative_->setMarkdown(QStringLiteral("### ") + session_label(s) + "\n\n" +
                              qs(s.narrative));
      return;
    }
  }
}

void JournalsPanel::rebuild_sections() {
  const int sel = section_list_->currentRow();  // 0 = all
  std::string md;
  auto log_md = [this]() {
    std::string out;
    for (const auto& s : detail_.sessions) {
      out += "### " + s.date + " · " + s.title + "\n\n";
      if (!s.rows.empty()) {
        out += "| ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |\n";
        out += "| --- | --- | --- | --- | --- | --- | --- | --- |\n";
        for (const auto& r : s.rows) {
          out += "| " + r.id + " | " + r.base + " | " + r.shots + " | " + r.change + " | " +
                 score_md(r.dev) + " | " + score_md(r.eval) + " | " + r.verdict_text + " | `" +
                 r.run + "` |\n";
        }
        out += "\n";
      }
      out += s.narrative + "\n\n";
    }
    return out;
  };
  for (int i = 0; i < static_cast<int>(detail_.sections.size()); ++i) {
    if (sel > 0 && sel - 1 != i) continue;
    const auto& s = detail_.sections[i];
    md += std::string(static_cast<size_t>(std::max(1, std::min(6, s.level))), '#') + " " +
          s.heading + "\n\n" + s.markdown + "\n\n";
    if (s.heading == "Log") md += log_md();
  }
  if (detail_.sections.empty() && !detail_.sessions.empty()) md = log_md();
  section_view_->setMarkdown(qs(md));
}

void JournalsPanel::rebuild_session_combo() {
  add_session_->clear();
  for (const auto& s : detail_.sessions) {
    add_session_->addItem(session_label(s), qs(s.anchor));
  }
  if (detail_.sessions.empty()) add_session_->addItem(tr("(newest session)"), QString());
}

std::vector<std::string> JournalsPanel::existing_ids() const {
  std::vector<std::string> ids;
  for (const auto& r : all_rows_) ids.push_back(r.id);
  return ids;
}

void JournalsPanel::set_form_message(QLabel* label, const QString& text, bool error) {
  label->setText(text);
  label->setStyleSheet(error ? "color: #eb3b5a; font-weight: bold;" : "color: #26a65b;");
  label->setVisible(!text.isEmpty());
}

QString JournalsPanel::add_result_message() const {
  return add_message_->isVisible() ? add_message_->text() : QString();
}

QString JournalsPanel::new_session_message() const {
  return sess_message_->isVisible() ? sess_message_->text() : QString();
}

void JournalsPanel::fill_add_result(const AddRowForm& form) {
  if (!form.session_anchor.empty()) {
    const int i = add_session_->findData(qs(form.session_anchor));
    if (i >= 0) add_session_->setCurrentIndex(i);
  }
  add_id_->setText(qs(form.id));
  add_base_->setText(qs(form.base));
  add_shots_->setText(qs(form.shots));
  add_change_->setText(qs(form.change));
  add_dev_->setText(qs(form.dev));
  add_eval_->setText(qs(form.eval));
  const int v = add_verdict_->findData(qs(form.verdict));
  if (v >= 0) add_verdict_->setCurrentIndex(v);
  else if (form.verdict.empty()) add_verdict_->setCurrentIndex(-1);  // the user picks
  add_run_->setText(qs(form.run));
}

void JournalsPanel::fill_new_session(const NewSessionForm& form) {
  const QDate d = QDate::fromString(qs(form.date), "yyyy-MM-dd");
  if (d.isValid()) sess_date_->setDate(d);
  sess_title_->setText(qs(form.title));
  sess_narrative_->setPlainText(qs(form.narrative));
}

AddRowForm JournalsPanel::add_result_form() const {
  AddRowForm f;
  f.session_anchor = add_session_->currentData().toString().toStdString();
  f.id = add_id_->text().toStdString();
  f.base = add_base_->text().toStdString();
  f.shots = add_shots_->text().toStdString();
  f.change = add_change_->text().toStdString();
  f.dev = add_dev_->text().toStdString();
  f.eval = add_eval_->text().toStdString();
  f.verdict = add_verdict_->currentData().toString().toStdString();
  f.run = add_run_->text().toStdString();
  return f;
}

void JournalsPanel::submit_add_result() {
  if (detail_.id.empty()) {
    set_form_message(add_message_, tr("Open a journal first."), true);
    return;
  }
  const AddRowForm f = add_result_form();
  const std::string err = validate_add_row(f, existing_ids());
  if (!err.empty()) {
    set_form_message(add_message_, qs(err), true);
    return;
  }
  if (!client_) return;
  add_submit_->setEnabled(false);
  set_form_message(add_message_, tr("Appending…"), false);
  const std::string jid = detail_.id;
  const QString path = "/research/journals/" + qs(url_encode_component(jid)) + "/rows";
  const QString row_id = qs(f.id).trimmed();
  client_->post(path, add_row_body_json(f), this, [this, jid, row_id](const HttpResult& r) {
    add_submit_->setEnabled(true);
    if (!r.ok) {
      QString msg = r.error;
      if (r.status == 409) msg = tr("Duplicate ID (409): %1").arg(r.error);
      set_form_message(add_message_, msg, true);
      return;
    }
    set_form_message(add_message_, tr("Row %1 appended.").arg(row_id), false);
    add_id_->clear();
    add_change_->clear();
    add_dev_->clear();
    add_eval_->clear();
    add_run_->clear();
    emit row_appended(row_id);
    emit status_message(tr("Research: row %1 appended to %2").arg(row_id, qs(jid)));
    if (jid == selected_id_) load_detail(jid);
  });
}

void JournalsPanel::submit_new_session() {
  if (detail_.id.empty()) {
    set_form_message(sess_message_, tr("Open a journal first."), true);
    return;
  }
  NewSessionForm f;
  f.date = sess_date_->date().toString("yyyy-MM-dd").toStdString();
  f.title = sess_title_->text().toStdString();
  f.narrative = sess_narrative_->toPlainText().toStdString();
  const std::string err = validate_new_session(f);
  if (!err.empty()) {
    set_form_message(sess_message_, qs(err), true);
    return;
  }
  if (!client_) return;
  sess_submit_->setEnabled(false);
  set_form_message(sess_message_, tr("Inserting…"), false);
  const std::string jid = detail_.id;
  const QString path = "/research/journals/" + qs(url_encode_component(jid)) + "/sessions";
  const QString title = qs(f.title).trimmed();
  client_->post(path, new_session_body_json(f), this, [this, jid, title](const HttpResult& r) {
    sess_submit_->setEnabled(true);
    if (!r.ok) {
      set_form_message(sess_message_, r.error, true);
      return;
    }
    set_form_message(sess_message_, tr("Session “%1” inserted at the top of the log.").arg(title),
                     false);
    sess_title_->clear();
    sess_narrative_->clear();
    emit session_appended(title);
    if (jid == selected_id_) load_detail(jid);
  });
}

void JournalsPanel::focus_journal_list() {
  inner_tabs_->setCurrentIndex(0);
  if (journal_list_->currentRow() < 0 && journal_list_->count() > 0) {
    journal_list_->setCurrentRow(0);
  }
  journal_list_->setFocus();
}

void JournalsPanel::focus_add_result() {
  inner_tabs_->setCurrentIndex(2);
  add_id_->setFocus();
}

}  // namespace rp::dashboard::research
