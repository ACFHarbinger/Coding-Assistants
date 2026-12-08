#include "research_runs_panel.hpp"

#include <QCheckBox>
#include <QColor>
#include <QComboBox>
#include <QDateTime>
#include <QDialogButtonBox>
#include <QFont>
#include <QFormLayout>
#include <QFrame>
#include <QGridLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QMouseEvent>
#include <QPixmap>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QRegularExpression>
#include <QUrl>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>

#include <algorithm>

#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"
#include "research_insights_panels.hpp"
#include "research_net.hpp"

namespace rp::dashboard::research {

namespace {

constexpr const char* kScreenId = "research";
constexpr int kRoleName = Qt::UserRole + 1;
const QSize kThumb(232, 131);

QString qs(const std::string& s) { return QString::fromStdString(s); }

QColor tone_color(DeltaTone tone) {
  switch (tone) {
    case DeltaTone::Positive: return QColor("#26a65b");
    case DeltaTone::Negative: return QColor("#e0435e");
    default: return QColor();
  }
}

QString tone_css(DeltaTone tone) {
  const QColor c = tone_color(tone);
  return c.isValid() ? QStringLiteral("color: %1;").arg(c.name()) : QStringLiteral("color: #8f9bb3;");
}

QString triple_text(const ScoreTriple& t) {
  if (!t.present || !t.value) return QStringLiteral("—");
  QString s = qs(format_score(*t.value));
  if (t.delta) s += " (" + qs(format_delta(*t.delta)) + ")";
  return s;
}

QString short_run(const std::string& name) {
  static const std::string prefix = "_agent_";
  if (name.compare(0, prefix.size(), prefix) == 0) {
    const size_t us = name.find('_', prefix.size());
    if (us != std::string::npos) return qs(name.substr(us + 1));
  }
  return qs(name);
}

QString slot_cell(const SlotInfo& slot, SlotCompare cmp) {
  if (!slot.known) return QStringLiteral("–");
  const QString t = slot.index ? QString::number(*slot.index) : QStringLiteral("?");
  if (cmp == SlotCompare::Mismatch) return t + QStringLiteral(" ⚠");
  if (cmp == SlotCompare::Rebased) return t + QObject::tr(" rebased");
  return t;
}

QTableWidgetItem* centered(const QString& text) {
  auto* it = new QTableWidgetItem(text);
  it->setTextAlignment(Qt::AlignCenter);
  return it;
}

// Height that shows every row of a small table without its own scroll bar.
void fit_table_height(QTableWidget* t) {
  int h = t->horizontalHeader()->sizeHint().height() + 2 * t->frameWidth() + 2;
  for (int r = 0; r < t->rowCount(); ++r) h += t->rowHeight(r);
  t->setFixedHeight(h);
}

// Clickable image tile: thumbnail, caption, optional delta line and T1 box.
class ImageTile : public QFrame {
 public:
  explicit ImageTile(QWidget* parent) : QFrame(parent) {
    setFrameShape(QFrame::StyledPanel);
    setCursor(Qt::PointingHandCursor);
    auto* v = new QVBoxLayout(this);
    v->setContentsMargins(4, 4, 4, 4);
    v->setSpacing(2);
    image = new QLabel(this);
    image->setObjectName("researchTileImage");
    image->setFixedSize(kThumb);
    image->setAlignment(Qt::AlignCenter);
    image->setStyleSheet("background: rgba(127,127,127,0.12); color: #8f9bb3;");
    v->addWidget(image);
    caption = new QLabel(this);
    caption->setStyleSheet("color: #8f9bb3; font-size: 11px;");
    caption->setWordWrap(true);
    caption->setMaximumWidth(kThumb.width());
    v->addWidget(caption);
  }
  std::function<void()> on_click;
  QLabel* image = nullptr;
  QLabel* caption = nullptr;

 protected:
  void mouseReleaseEvent(QMouseEvent* e) override {
    if (e->button() == Qt::LeftButton && on_click) on_click();
    QFrame::mouseReleaseEvent(e);
  }
};

}  // namespace

// ---------------------------------------------------------------------------
// LaunchDialog
// ---------------------------------------------------------------------------

LaunchDialog::LaunchDialog(QWidget* parent) : QDialog(parent) {
  setWindowTitle(tr("Launch experiment"));
  setObjectName("researchLaunchDialog");
  auto* root = new QVBoxLayout(this);
  auto* intro = new QLabel(
      tr("Runs one atomic change on the base's seeds with the lab helper, then scores the full "
         "set. One job per GPU slot; a job waits for a free slot."),
      this);
  intro->setWordWrap(true);
  intro->setStyleSheet("color: #8f9bb3;");
  root->addWidget(intro);

  auto* form = new QFormLayout();
  base_ = new QComboBox(this);
  base_->setEditable(true);
  base_->setMinimumWidth(320);
  form->addRow(tr("Base run"), base_);

  auto* shots_host = new QWidget(this);
  auto* shots_grid = new QGridLayout(shots_host);
  shots_grid->setContentsMargins(0, 0, 0, 0);
  all_shots_ = new QCheckBox(tr("All shots (full re-render)"), shots_host);
  all_shots_->setChecked(true);
  shots_grid->addWidget(all_shots_, 0, 0, 1, 4);
  int i = 0;
  for (const auto& s : dev_shots()) {
    auto* box = new QCheckBox(qs(s), shots_host);
    box->setEnabled(false);
    shots_grid->addWidget(box, 1 + i / 4, i % 4);
    shot_boxes_.push_back(box);
    connect(box, &QCheckBox::toggled, this, [this]() { update_preview(); });
    ++i;
  }
  connect(all_shots_, &QCheckBox::toggled, this, [this](bool all) {
    for (auto* b : shot_boxes_) b->setEnabled(!all);
    update_preview();
  });
  form->addRow(tr("Shots"), shots_host);

  edit_ = new QPlainTextEdit(this);
  edit_->setPlaceholderText(
      tr("Python edit on the base config, e.g.  w['cfg']=3.0\n"
         "Names: d (config), w (workflow_defaults), add_pos, add_neg, rep"));
  edit_->setMaximumHeight(110);
  QFont mono("monospace");
  mono.setStyleHint(QFont::Monospace);
  edit_->setFont(mono);
  form->addRow(tr("Edit"), edit_);

  sweep_ = new QCheckBox(tr("Sweep: run the edit once per value, with {v} replaced"), this);
  sweep_->setObjectName("researchSweepToggle");
  form->addRow(QString(), sweep_);
  values_row_ = new QWidget(this);
  auto* values_layout = new QHBoxLayout(values_row_);
  values_layout->setContentsMargins(0, 0, 0, 0);
  values_layout->addWidget(new QLabel(tr("Values"), values_row_));
  values_ = new QLineEdit(values_row_);
  values_->setObjectName("researchSweepValues");
  values_->setPlaceholderText(tr("3.0, 3.5, 4.0   (up to %1; jobs are named <name>_1, _2, …)").arg(kSweepMax));
  values_layout->addWidget(values_, 1);
  values_row_->hide();
  form->addRow(QString(), values_row_);
  connect(sweep_, &QCheckBox::toggled, this, [this](bool on) {
    values_row_->setVisible(on);
    edit_->setPlaceholderText(on ? tr("Edit template with {v}, e.g.  w['cfg']={v}")
                                 : tr("Python edit on the base config, e.g.  w['cfg']=3.0\n"
                                      "Names: d (config), w (workflow_defaults), add_pos, add_neg, rep"));
    launch_->setText(on ? tr("Queue sweep") : tr("Launch"));
    update_preview();
  });
  connect(values_, &QLineEdit::textChanged, this, [this]() { update_preview(); });
  connect(edit_, &QPlainTextEdit::textChanged, this, [this]() {
    if (sweep_->isChecked()) update_preview();
  });

  rebase_ = new QCheckBox(tr("Rebase: when the base came from another slot, re-render it on this "
                             "job's slot first and compare against that"),
                          this);
  rebase_->setObjectName("researchLaunchRebase");
  rebase_->setToolTip(tr("exp.py --rebase. Without it a run on another slot is compared with images from a "
                         "different render state and carries a slot warning."));
  form->addRow(QString(), rebase_);
  extra_ = new QCheckBox(tr("Extra diagnostics: also score CSD, DreamSim, Gram, face-crop DINO and lineart edges"),
                         this);
  extra_->setObjectName("researchLaunchExtra");
  extra_->setToolTip(tr("exp.py --extra. Slower: scores the run and its base once more on the same slot."));
  form->addRow(QString(), extra_);

  name_ = new QLineEdit(this);
  name_->setPlaceholderText(tr("short experiment name, e.g. g_cfg30b"));
  form->addRow(tr("Name"), name_);
  agent_ = new QLineEdit(QStringLiteral("claude"), this);
  form->addRow(tr("Agent"), agent_);
  root->addLayout(form);

  preview_ = new QLabel(this);
  preview_->setStyleSheet("color: #8f9bb3;");
  preview_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  root->addWidget(preview_);
  error_ = new QLabel(this);
  error_->setObjectName("researchLaunchError");
  error_->setWordWrap(true);
  error_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  error_->setStyleSheet(
      "color: #eb3b5a; font-weight: bold; border: 1px solid #eb3b5a; border-radius: 4px; "
      "padding: 6px;");
  error_->hide();
  root->addWidget(error_);

  auto* buttons = new QDialogButtonBox(this);
  launch_ = buttons->addButton(tr("Launch"), QDialogButtonBox::AcceptRole);
  buttons->addButton(QDialogButtonBox::Cancel);
  connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
  connect(launch_, &QPushButton::clicked, this, [this]() { submit(); });
  root->addWidget(buttons);

  connect(name_, &QLineEdit::textChanged, this, [this]() { update_preview(); });
  connect(agent_, &QLineEdit::textChanged, this, [this]() { update_preview(); });
  update_preview();
}

void LaunchDialog::set_runs(const std::vector<std::string>& run_names, const QString& preferred) {
  existing_ = run_names;
  const QString prev = base_->currentText();
  base_->clear();
  for (const auto& n : run_names) base_->addItem(qs(n));
  const QString want = preferred.isEmpty() ? prev : preferred;
  if (!want.isEmpty()) base_->setCurrentText(want);
}

void LaunchDialog::set_form(const LaunchForm& f) {
  name_->setText(qs(f.name));
  if (!f.agent.empty()) agent_->setText(qs(f.agent));
  if (!f.base.empty()) base_->setCurrentText(qs(f.base));
  const std::string shots = normalize_shots(f.shots);
  all_shots_->setChecked(shots == "all");
  for (auto* b : shot_boxes_) {
    b->setChecked(shots != "all" &&
                  ("," + shots + ",").find("," + b->text().toStdString() + ",") != std::string::npos);
  }
  edit_->setPlainText(qs(f.edit));
  rebase_->setChecked(f.rebase);
  extra_->setChecked(f.extra);
  update_preview();
}

LaunchForm LaunchDialog::form() const {
  LaunchForm f;
  f.name = name_->text().trimmed().toStdString();
  f.agent = agent_->text().trimmed().toStdString();
  f.base = base_->currentText().trimmed().toStdString();
  if (all_shots_->isChecked()) {
    f.shots = "all";
  } else {
    std::string s;
    for (auto* b : shot_boxes_) {
      if (!b->isChecked()) continue;
      if (!s.empty()) s += ",";
      s += b->text().toStdString();
    }
    f.shots = s;
  }
  f.edit = edit_->toPlainText().trimmed().toStdString();
  f.rebase = rebase_ && rebase_->isChecked();
  f.extra = extra_ && extra_->isChecked();
  return f;
}

void LaunchDialog::update_preview() {
  const LaunchForm f = form();
  if (sweep_ && sweep_->isChecked()) {
    const auto values = sweep_values();
    if (f.name.empty() || values.empty()) {
      preview_->setText(tr("Sweep: one job per value, named <name>_1, <name>_2, …"));
      return;
    }
    const auto jobs = expand_sweep(f, values);
    QStringList lines;
    lines << tr("Queues %n job(s), one at a time:", nullptr, static_cast<int>(jobs.size()));
    for (size_t i = 0; i < jobs.size() && i < 4; ++i) {
      lines << QStringLiteral("  %1   %2").arg(qs(launch_run_dir(jobs[i])), qs(jobs[i].edit).simplified());
    }
    if (jobs.size() > 4) lines << QStringLiteral("  …");
    preview_->setText(lines.join("\n"));
    return;
  }
  preview_->setText(f.name.empty() ? tr("Output: temp/ref-frames/runs/<run dir>")
                                   : tr("Output: temp/ref-frames/runs/%1/").arg(qs(launch_run_dir(f))));
}

void LaunchDialog::set_sweep(bool on) { sweep_->setChecked(on); }
bool LaunchDialog::is_sweep() const { return sweep_->isChecked(); }
void LaunchDialog::set_sweep_values(const QString& values) { values_->setText(values); }
std::vector<std::string> LaunchDialog::sweep_values() const {
  return split_sweep_values(values_->text().toStdString());
}
QString LaunchDialog::preview_text() const { return preview_->text(); }

void LaunchDialog::show_error(const QString& text) {
  error_->setText(text);
  error_->setVisible(!text.isEmpty());
}

QString LaunchDialog::error_text() const { return error_->isVisible() ? error_->text() : QString(); }

void LaunchDialog::set_busy(bool busy) {
  launch_->setEnabled(!busy);
  const bool sweep = sweep_ && sweep_->isChecked();
  launch_->setText(busy ? tr("Launching…") : (sweep ? tr("Queue sweep") : tr("Launch")));
}

void LaunchDialog::submit() {
  LaunchForm f = form();
  if (!all_shots_->isChecked() && f.shots.empty()) {
    show_error(tr("Tick at least one shot, or All shots."));
    return;
  }
  if (sweep_->isChecked()) {
    const auto values = sweep_values();
    const std::string err = validate_sweep(f, values, existing_);
    if (!err.empty()) {
      show_error(qs(err));
      return;
    }
    show_error(QString());
    if (on_submit_sweep) on_submit_sweep(f, values);
    return;
  }
  const std::string err = validate_launch(f, existing_);
  if (!err.empty()) {
    show_error(qs(err));
    return;
  }
  show_error(QString());
  if (on_submit) on_submit(f);
}

// ---------------------------------------------------------------------------
// RunsPanel
// ---------------------------------------------------------------------------

RunsPanel::RunsPanel(ResearchClient* client, QWidget* parent) : QWidget(parent), client_(client) {
  build_ui();
}

void RunsPanel::build_ui() {
  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(6);
  status_strip_ = new common::ScreenStatusStrip(this);
  root->addWidget(status_strip_);
  connect(status_strip_, &common::ScreenStatusStrip::retry_clicked, this, &RunsPanel::reload);

  splitter_ = new QSplitter(Qt::Horizontal, this);
  root->addWidget(splitter_, 1);

  // --- left: run list + job, lineage, leaderboard, queue ---------------------
  side_tabs_ = new QTabWidget(splitter_);
  side_tabs_->setObjectName("researchRunsSideTabs");
  side_tabs_->setDocumentMode(true);
  auto* left = new QWidget(side_tabs_);
  auto* lv = new QVBoxLayout(left);
  lv->setContentsMargins(0, 0, 0, 0);
  auto* filters = new QHBoxLayout();
  search_ = new QLineEdit(left);
  search_->setPlaceholderText(tr("Search runs (name, change, base)…"));
  search_->setClearButtonEnabled(true);
  agent_ = new QComboBox(left);
  agent_->addItem(tr("All agents"), QString());
  sig_filter_ = new QComboBox(left);
  sig_filter_->setObjectName("researchRunSigFilter");
  sig_filter_->addItem(tr("Any noise label"), QString());
  for (const auto& choice : sig_filter_choices()) {
    sig_filter_->addItem(choice == "(none)" ? tr("(not analysed)") : qs(choice), qs(choice));
  }
  sig_filter_->setToolTip(tr("real = the delta clears the noise floor · noise = inside it · "
                             "mixed = one split of each · not analysed = no significance.json"));
  filters->addWidget(search_, 1);
  filters->addWidget(agent_);
  filters->addWidget(sig_filter_);
  lv->addLayout(filters);

  run_table_ = new QTableWidget(left);
  run_table_->setObjectName("researchRunTable");
  run_table_->setColumnCount(10);
  run_table_->setHorizontalHeaderLabels({tr("Name"), tr("Agent"), tr("Change"), tr("DEV"), tr("EVAL"), tr("Imgs"),
                                         tr("T1"), QString(), tr("Noise"), tr("Slot")});
  run_table_->horizontalHeaderItem(NoiseColumn)->setToolTip(
      tr("Is the delta outside the noise floor? real / noise / mixed (significance.json)"));
  run_table_->horizontalHeaderItem(SlotColumn)->setToolTip(
      tr("GPU slot the run rendered on. ⚠ = its base came from another slot and was not rebased"));
  run_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  run_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  run_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  run_table_->verticalHeader()->hide();
  run_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::Interactive);
  run_table_->horizontalHeader()->setSectionResizeMode(2, QHeaderView::Stretch);
  run_table_->setColumnWidth(0, 170);
  run_table_->setColumnWidth(1, 60);
  run_table_->setColumnWidth(3, 120);
  run_table_->setColumnWidth(4, 120);
  run_table_->setColumnWidth(5, 40);
  run_table_->setColumnWidth(6, 50);
  run_table_->setColumnWidth(7, 28);
  run_table_->setColumnWidth(NoiseColumn, 56);
  run_table_->setColumnWidth(SlotColumn, 74);
  // Shown order: Name, Noise, DEV, EVAL, Slot, then the rest, so the verdict on the
  // numbers sits next to them in a narrow pane. The logical columns keep their numbers.
  run_table_->horizontalHeader()->moveSection(NoiseColumn, 1);
  run_table_->horizontalHeader()->moveSection(run_table_->horizontalHeader()->visualIndex(3), 2);
  run_table_->horizontalHeader()->moveSection(run_table_->horizontalHeader()->visualIndex(4), 3);
  run_table_->horizontalHeader()->moveSection(run_table_->horizontalHeader()->visualIndex(SlotColumn), 4);
  run_table_->horizontalHeader()->setSectionResizeMode(2, QHeaderView::Interactive);
  run_table_->setColumnWidth(2, 220);
  run_table_->horizontalHeader()->setStretchLastSection(false);
  lv->addWidget(run_table_, 1);

  auto* bottom = new QHBoxLayout();
  count_label_ = new QLabel(left);
  count_label_->setStyleSheet("color: #8f9bb3;");
  bottom->addWidget(count_label_, 1);
  launch_button_ = new QPushButton(tr("Launch experiment…"), left);
  launch_button_->setObjectName("researchLaunchButton");
  bottom->addWidget(launch_button_);
  lv->addLayout(bottom);

  job_box_ = new QGroupBox(tr("Experiment job"), left);
  auto* jv = new QVBoxLayout(job_box_);
  job_status_ = new QLabel(job_box_);
  job_status_->setWordWrap(true);
  job_status_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  jv->addWidget(job_status_);
  job_log_ = new QPlainTextEdit(job_box_);
  job_log_->setReadOnly(true);
  job_log_->setMaximumHeight(130);
  QFont mono("monospace");
  mono.setStyleHint(QFont::Monospace);
  job_log_->setFont(mono);
  jv->addWidget(job_log_);
  job_cancel_ = new QPushButton(tr("Cancel job"), job_box_);
  jv->addWidget(job_cancel_, 0, Qt::AlignRight);
  job_box_->hide();
  lv->addWidget(job_box_);
  job_timer_ = new QTimer(this);
  job_timer_->setInterval(1500);
  connect(job_timer_, &QTimer::timeout, this, &RunsPanel::poll_job);
  connect(job_cancel_, &QPushButton::clicked, this, &RunsPanel::cancel_job);

  side_tabs_->addTab(left, tr("Runs"));
  lineage_ = new LineageView(side_tabs_);
  side_tabs_->addTab(lineage_, tr("Lineage"));
  leaderboard_ = new LeaderboardView(side_tabs_);
  side_tabs_->addTab(leaderboard_, tr("Leaderboard"));
  queue_ = new QueueWatcher(client_, side_tabs_);
  side_tabs_->addTab(queue_, tr("Queue"));
  connect(lineage_, &LineageView::run_activated, this, [this](const QString& run) { select_run(run); });
  connect(leaderboard_, &LeaderboardView::run_activated, this, [this](const QString& run) { select_run(run); });
  connect(queue_, &QueueWatcher::run_activated, this, [this](const QString& run) { select_run(run); });
  connect(queue_, &QueueWatcher::job_cancelled, this, [this](const QString& id) {
    if (id.toStdString() == job_.id) poll_job();
  });
  connect(side_tabs_, &QTabWidget::currentChanged, this, [this](int index) {
    // The tree and the leaderboard want room; widen the side pane once if it is narrow.
    if (index != ListView && index != QueueSide) {
      const QList<int> sizes = splitter_->sizes();
      const int total = sizes.value(0) + sizes.value(1);
      if (sizes.size() == 2 && sizes[0] < 640 && total > 1200) splitter_->setSizes({640, total - 640});
    }
    common::LayoutStore::save_filter_string(kScreenId, "runs_side_view", QString::number(index));
  });

  // --- right: detail ----------------------------------------------------------
  // The header row (title, compare, graph, journal) stays above the scroll area so
  // its buttons remain reachable when the image grid is wider than the pane.
  auto* right = new QWidget(splitter_);
  auto* rv = new QVBoxLayout(right);
  rv->setContentsMargins(0, 0, 0, 0);
  rv->setSpacing(2);
  auto* head_host = new QWidget(right);
  rv->addWidget(head_host);
  detail_scroll_ = new QScrollArea(right);
  detail_scroll_->setWidgetResizable(true);
  rv->addWidget(detail_scroll_, 1);
  auto* detail = new QWidget(detail_scroll_);
  auto* dv = new QVBoxLayout(detail);
  detail_empty_ = new QLabel(tr("Select a run to see its images and scores."), detail);
  detail_empty_->setStyleSheet("color: #8f9bb3;");
  dv->addWidget(detail_empty_);
  auto* head = new QHBoxLayout(head_host);
  head->setContentsMargins(9, 4, 9, 0);
  title_ = new QLabel(detail);
  QFont tf = title_->font();
  tf.setPointSize(tf.pointSize() + 2);
  tf.setBold(true);
  title_->setFont(tf);
  title_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  // Long run names must not push the compare / graph / journal controls off screen.
  title_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
  title_->setMinimumWidth(120);
  head->addWidget(title_, 1);
  head->addWidget(new QLabel(tr("Compare with"), detail));
  compare_combo_ = new QComboBox(detail);
  compare_combo_->setObjectName("researchCompareCombo");
  compare_combo_->setMinimumWidth(220);
  compare_combo_->addItem(tr("— base images —"), QString());
  head->addWidget(compare_combo_);
  graph_combo_ = new QComboBox(detail);
  graph_combo_->setObjectName("researchGraphCombo");
  graph_combo_->setToolTip(tr("The exact ComfyUI graph the runner sent for this shot and seed"));
  head->addWidget(graph_combo_);
  graph_btn_ = new QPushButton(tr("Open graph"), detail);
  graph_btn_->setObjectName("researchOpenGraph");
  head->addWidget(graph_btn_);
  connect(graph_btn_, &QPushButton::clicked, this, &RunsPanel::open_selected_graph);
  journal_btn_ = new QPushButton(tr("Add to journal…"), detail);
  journal_btn_->setObjectName("researchAddToJournal");
  journal_btn_->setToolTip(tr("Open the journal's Add result form prefilled from this run "
                              "(ID, base, shots, change, DEV/EVAL); you pick the verdict"));
  head->addWidget(journal_btn_);
  connect(journal_btn_, &QPushButton::clicked, this, &RunsPanel::request_add_to_journal);
  undo_t1_btn_ = new QPushButton(tr("Undo last T1 batch"), detail);
  undo_t1_btn_->setObjectName("researchUndoT1Batch");
  undo_t1_btn_->setToolTip(tr("Restore the T1 checks from the last shot+seed batch marked in this session"));
  undo_t1_btn_->setEnabled(false);
  undo_t1_btn_->hide();
  head->addWidget(undo_t1_btn_);
  connect(undo_t1_btn_, &QPushButton::clicked, this, &RunsPanel::undo_last_t1_batch);
  meta_ = new QLabel(detail);
  meta_->setWordWrap(true);
  meta_->setStyleSheet("color: #8f9bb3;");
  meta_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  dv->addWidget(meta_);
  notes_ = new QLabel(detail);
  notes_->setWordWrap(true);
  notes_->setStyleSheet(
      "color: #f39c12; border: 1px solid #f39c12; border-radius: 4px; padding: 6px;");
  notes_->hide();
  dv->addWidget(notes_);
  alerts_ = new QLabel(detail);
  alerts_->setObjectName("researchRunAlerts");
  alerts_->setWordWrap(true);
  alerts_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  alerts_->setStyleSheet(
      "color: #f39c12; font-weight: bold; border: 1px solid #f39c12; border-radius: 4px; padding: 6px;");
  alerts_->hide();
  dv->addWidget(alerts_);

  metrics_ = new QTableWidget(detail);
  metrics_->setObjectName("researchMetricsTable");
  metrics_->setColumnCount(6);
  metrics_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  metrics_->verticalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  metrics_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  metrics_->setMinimumHeight(190);
  metrics_->setMaximumHeight(230);
  dv->addWidget(metrics_);

  // Noise floor: is each delta real, and how wide is its interval over shots?
  sig_box_ = new QGroupBox(tr("Noise floor and significance"), detail);
  sig_box_->setObjectName("researchSigBox");
  auto* sv = new QVBoxLayout(sig_box_);
  sig_lines_ = new QLabel(sig_box_);
  sig_lines_->setObjectName("researchSigLines");
  sig_lines_->setWordWrap(true);
  sig_lines_->setTextFormat(Qt::RichText);
  sig_lines_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  sv->addWidget(sig_lines_);
  sig_table_ = new QTableWidget(sig_box_);
  sig_table_->setObjectName("researchSigTable");
  sig_table_->setColumnCount(4);
  sig_table_->setHorizontalHeaderLabels({tr("Δ DEV"), tr("DEV 95% CI"), tr("Δ EVAL"), tr("EVAL 95% CI")});
  sig_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  sig_table_->setSelectionMode(QAbstractItemView::NoSelection);
  sig_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  sig_table_->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
  sig_table_->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  sig_table_->setToolTip(tr("Paired run − base per metric, with a bootstrap 95% interval over shots "
                            "(would it hold on other shots?). A split inside the noise floor is not coloured."));
  sv->addWidget(sig_table_);
  sig_footer_ = new QLabel(sig_box_);
  sig_footer_->setWordWrap(true);
  sig_footer_->setStyleSheet("color: #8f9bb3;");
  sig_footer_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  sv->addWidget(sig_footer_);
  sig_box_->hide();
  dv->addWidget(sig_box_);

  // Extra style diagnostics (exp.py --extra / score_extra.py).
  extra_box_ = new QGroupBox(tr("Diagnostics (extra style metrics)"), detail);
  extra_box_->setObjectName("researchExtraBox");
  auto* ev = new QVBoxLayout(extra_box_);
  extra_table_ = new QTableWidget(extra_box_);
  extra_table_->setObjectName("researchExtraTable");
  extra_table_->setColumnCount(7);
  extra_table_->setHorizontalHeaderLabels({tr("Better"), tr("DEV base"), tr("DEV run"), tr("Δ DEV"),
                                           tr("EVAL base"), tr("EVAL run"), tr("Δ EVAL")});
  extra_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  extra_table_->setSelectionMode(QAbstractItemView::NoSelection);
  extra_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  extra_table_->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  ev->addWidget(extra_table_);
  extra_note_ = new QLabel(extra_box_);
  extra_note_->setWordWrap(true);
  extra_note_->setStyleSheet("color: #8f9bb3;");
  ev->addWidget(extra_note_);
  extra_box_->hide();
  dv->addWidget(extra_box_);

  grid_host_ = new QWidget(detail);
  grid_ = new QGridLayout(grid_host_);
  grid_->setContentsMargins(0, 0, 0, 0);
  grid_->setHorizontalSpacing(6);
  grid_->setVerticalSpacing(6);
  dv->addWidget(grid_host_);

  auto* cfg_toggle = new QToolButton(detail);
  cfg_toggle->setText(tr("Show config"));
  cfg_toggle->setCheckable(true);
  dv->addWidget(cfg_toggle, 0, Qt::AlignLeft);
  config_view_ = new QPlainTextEdit(detail);
  config_view_->setReadOnly(true);
  config_view_->setFont(mono);
  config_view_->setMinimumHeight(220);
  config_view_->hide();
  dv->addWidget(config_view_);
  connect(cfg_toggle, &QToolButton::toggled, this, [this, cfg_toggle](bool on) {
    config_view_->setVisible(on);
    cfg_toggle->setText(on ? tr("Hide config") : tr("Show config"));
  });
  dv->addStretch(1);
  detail_scroll_->setWidget(detail);

  splitter_->setStretchFactor(0, 0);
  splitter_->setStretchFactor(1, 1);
  common::LayoutStore::bind_splitter(kScreenId, "runs", splitter_, {430, 1100});

  connect(search_, &QLineEdit::textChanged, this, [this](const QString& t) {
    if (updating_) return;
    filter_.text = t.trimmed().toStdString();
    common::LayoutStore::save_filter_string(kScreenId, "runs_search", t);
    rebuild_run_table();
  });
  connect(agent_, &QComboBox::currentIndexChanged, this, [this](int) {
    if (updating_) return;
    filter_.agent = agent_->currentData().toString().toStdString();
    common::LayoutStore::save_filter_string(kScreenId, "runs_agent", qs(filter_.agent));
    rebuild_run_table();
  });
  connect(sig_filter_, &QComboBox::currentIndexChanged, this, [this](int) {
    if (updating_) return;
    filter_.sig = sig_filter_->currentData().toString().toStdString();
    common::LayoutStore::save_filter_string(kScreenId, "runs_sig", qs(filter_.sig));
    rebuild_run_table();
  });
  connect(run_table_, &QTableWidget::currentCellChanged, this, [this](int row, int, int, int) {
    if (updating_ || row < 0) return;
    auto* item = run_table_->item(row, 0);
    if (!item) return;
    const std::string name = item->data(kRoleName).toString().toStdString();
    if (name == selected_) return;
    selected_ = name;
    load_detail(name, false);
  });
  connect(compare_combo_, &QComboBox::currentIndexChanged, this, [this](int) {
    if (updating_) return;
    set_compare(compare_combo_->currentData().toString());
  });
  connect(launch_button_, &QPushButton::clicked, this, &RunsPanel::open_launch_dialog);

  {
    QSignalBlocker b(search_);
    filter_.text = common::LayoutStore::load_filter_string(kScreenId, "runs_search").toStdString();
    filter_.agent = common::LayoutStore::load_filter_string(kScreenId, "runs_agent").toStdString();
    search_->setText(qs(filter_.text));
    QSignalBlocker bs(sig_filter_);
    const int si = sig_filter_->findData(common::LayoutStore::load_filter_string(kScreenId, "runs_sig"));
    if (si > 0) {
      sig_filter_->setCurrentIndex(si);
      filter_.sig = sig_filter_->currentData().toString().toStdString();
    }
  }
  {
    bool ok = false;
    const int view = common::LayoutStore::load_filter_string(kScreenId, "runs_side_view").toInt(&ok);
    QSignalBlocker b(side_tabs_);
    if (ok && view >= 0 && view < side_tabs_->count()) side_tabs_->setCurrentIndex(view);
  }
  rebuild_detail();
}

void RunsPanel::show_side_view(SideView view) { side_tabs_->setCurrentIndex(static_cast<int>(view)); }

RunsPanel::SideView RunsPanel::side_view() const {
  return static_cast<SideView>(side_tabs_->currentIndex());
}

void RunsPanel::request_add_to_journal() {
  if (!has_detail_ || detail_.name.empty()) return;
  emit add_to_journal_requested(qs(detail_.name));
}

void RunsPanel::reload_lineage() {
  if (!client_) return;
  client_->get("/research/runs/lineage", this, [this](const HttpResult& r) {
    if (!r.ok) {
      lineage_->set_error(r.status == 404 ? tr("Lineage needs a newer control server (GET /research/runs/lineage).")
                                          : tr("Could not load lineage: %1").arg(r.error));
      return;
    }
    std::vector<LineageNode> nodes;
    std::string err;
    if (!parse_lineage_json(r.body_str(), nodes, &err)) {
      lineage_->set_error(tr("Lineage reply is malformed: %1").arg(qs(err)));
      return;
    }
    lineage_nodes_ = nodes;
    lineage_->set_nodes(nodes);
    leaderboard_->set_nodes(nodes);
    if (!selected_.empty()) lineage_->mark_selected(qs(selected_));
    emit lineage_loaded(static_cast<int>(nodes.size()));
  });
}

void RunsPanel::reset_layout_state() {
  splitter_->setSizes({430, 1100});
  set_filter(RunFilter{});
  show_side_view(ListView);
}

void RunsPanel::reload() {
  if (!client_) return;
  status_strip_->set_loading(tr("Loading experiment runs…"));
  client_->get("/research/runs", this, [this](const HttpResult& r) {
    if (!r.ok) {
      status_strip_->set_error(tr("Could not load runs: %1").arg(r.error));
      emit status_message(r.error);
      return;
    }
    std::vector<RunSummary> list;
    std::string err;
    if (!parse_runs_json(r.body_str(), list, nullptr, &err)) {
      status_strip_->set_error(tr("Run list is malformed: %1").arg(qs(err)));
      return;
    }
    set_runs(list);
  });
  fetch_jobs();
  reload_lineage();
}

void RunsPanel::fetch_jobs() {
  if (!client_ || job_timer_->isActive()) return;
  client_->get("/research/runs/jobs", this, [this](const HttpResult& r) {
    if (!r.ok) return;  // optional: older servers have no job route
    std::vector<LaunchJob> jobs;
    if (!parse_jobs_json(r.body_str(), jobs)) return;
    for (auto it = jobs.rbegin(); it != jobs.rend(); ++it) {
      if (!job_is_terminal(it->status)) {
        show_job(*it);
        return;
      }
    }
  });
}

void RunsPanel::set_runs(const std::vector<RunSummary>& runs) {
  runs_ = runs;
  sort_runs_newest_first(runs_);
  if (runs_.empty()) {
    status_strip_->set_empty(tr("No experiment runs found"),
                             tr("Runs live under the research runs root "
                                "(ROGUE_PLAY_RESEARCH_RUNS). Launch one with “Launch experiment…”."));
  } else {
    status_strip_->settle();
  }
  // Agent combo.
  updating_ = true;
  const QString want_agent = qs(filter_.agent);
  agent_->clear();
  agent_->addItem(tr("All agents"), QString());
  for (const auto& a : run_agents(runs_)) {
    agent_->addItem(a == "(other)" ? tr("(no agent)") : qs(a), qs(a));
  }
  const int ai = agent_->findData(want_agent);
  agent_->setCurrentIndex(ai >= 0 ? ai : 0);
  if (ai < 0) filter_.agent.clear();
  // Compare combo.
  const QString want_cmp = qs(compare_name_);
  compare_combo_->clear();
  compare_combo_->addItem(tr("— base images —"), QString());
  for (const auto& r : runs_) compare_combo_->addItem(qs(r.name), qs(r.name));
  const int ci = compare_combo_->findData(want_cmp);
  compare_combo_->setCurrentIndex(ci >= 0 ? ci : 0);
  updating_ = false;

  rebuild_run_table();
  emit runs_loaded(static_cast<int>(runs_.size()));
  if (!pending_select_.empty()) {
    const std::string p = pending_select_;
    pending_select_.clear();
    select_run(qs(p));
  } else if (!selected_.empty()) {
    load_detail(selected_, false);
  }
}

void RunsPanel::set_filter(const RunFilter& filter) {
  updating_ = true;
  filter_ = filter;
  search_->setText(qs(filter.text));
  agent_->setCurrentIndex(std::max(0, agent_->findData(qs(filter.agent))));
  sig_filter_->setCurrentIndex(std::max(0, sig_filter_->findData(qs(filter.sig))));
  updating_ = false;
  rebuild_run_table();
}

void RunsPanel::rebuild_run_table() {
  visible_ = filter_runs(runs_, filter_);
  updating_ = true;
  run_table_->setRowCount(static_cast<int>(visible_.size()));
  int select_row = -1;
  for (int i = 0; i < static_cast<int>(visible_.size()); ++i) {
    const auto& r = visible_[i];
    auto set = [&](int col, const QString& text, const QString& tip = QString()) {
      auto* item = new QTableWidgetItem(text);
      if (!tip.isEmpty()) item->setToolTip(tip);
      run_table_->setItem(i, col, item);
      return item;
    };
    auto* name = set(0, qs(r.name), qs(r.name));
    name->setData(kRoleName, qs(r.name));
    const std::string agent = run_agent_of(r);
    set(1, qs(agent));
    set(2, qs(r.change), qs(r.change) + (r.base.empty() ? QString() : "\nbase: " + qs(r.base)));
    auto* dev = set(3, triple_text(r.dev));
    auto* ev = set(4, triple_text(r.eval));
    // A delta inside the noise floor is not a win or a loss: no colour.
    const QColor dc = tone_color(noise_aware_tone(r.dev.delta, r.sig_dev));
    const QColor ec = tone_color(noise_aware_tone(r.eval.delta, r.sig_eval));
    if (dc.isValid()) dev->setForeground(dc);
    if (ec.isValid()) ev->setForeground(ec);
    if (r.sig_dev == SigLabel::Noise && r.dev.delta) dev->setToolTip(tr("DEV delta is within noise: not coloured"));
    if (r.sig_eval == SigLabel::Noise && r.eval.delta) ev->setToolTip(tr("EVAL delta is within noise: not coloured"));
    auto* chip = set(NoiseColumn, qs(sig_chip_text(r.sig)), qs(sig_chip_tip(r.sig, r.sig_dev, r.sig_eval)));
    chip->setTextAlignment(Qt::AlignCenter);
    if (*sig_chip_hex(r.sig)) {
      chip->setForeground(QColor(sig_chip_hex(r.sig)));
      QFont cf = chip->font();
      cf.setBold(true);
      chip->setFont(cf);
    }
    const SlotCompare slot_cmp = slot_compare(r);
    QString slot_why = qs(slot_tip(r.slot));
    if (slot_cmp == SlotCompare::Mismatch) {
      slot_why += "\n" + tr("Base from another or an unknown slot, not rebased: a small delta can be the "
                            "render-state offset, not the change.");
    } else if (slot_cmp == SlotCompare::Rebased) {
      slot_why += "\n" + tr("Compared against a re-render of the base on this slot (%1).").arg(qs(r.base_rebased));
    }
    auto* slot = set(SlotColumn, slot_cell(r.slot, slot_cmp), slot_why);
    slot->setTextAlignment(Qt::AlignCenter);
    if (slot_cmp == SlotCompare::Mismatch) slot->setForeground(QColor("#f39c12"));
    else if (!r.slot.known) slot->setForeground(QColor("#8f9bb3"));
    set(5, QString::number(r.n_images));
    auto* t1 = set(6, QStringLiteral("%1/%2").arg(r.t1_checked).arg(r.t1_total),
                    tr("T1 checked %1 of %2 images").arg(r.t1_checked).arg(r.t1_total));
    if (r.t1_checked < r.t1_total) t1->setForeground(QColor("#f39c12"));
    if (run_needs_attention(r) || slot_cmp == SlotCompare::Mismatch) {
      QStringList why;
      if (slot_cmp == SlotCompare::Mismatch) why << tr("base from a different slot, not rebased");
      if (r.t1_checked < r.t1_total) {
        why << tr("%n image(s) not T1-checked", nullptr, r.t1_total - r.t1_checked);
      }
      if (r.has_t1_note) why << tr("has an T1 note (T1_NOTE.txt)");
      auto* badge = set(7, QStringLiteral("⚠"), why.join("\n"));
      badge->setForeground(QColor("#f39c12"));
      badge->setTextAlignment(Qt::AlignCenter);
    } else {
      set(7, QString());
    }
    if (r.name == selected_) select_row = i;
  }
  if (select_row >= 0) run_table_->setCurrentCell(select_row, 0);
  updating_ = false;
  count_label_->setText(visible_.size() == runs_.size()
                            ? tr("%n run(s)", nullptr, static_cast<int>(runs_.size()))
                            : tr("%1 of %2 runs").arg(visible_.size()).arg(runs_.size()));
}

void RunsPanel::select_run(const QString& name) {
  const std::string n = name.toStdString();
  if (n.empty()) return;
  if (runs_.empty()) pending_select_ = n;
  // Make sure the run is visible: clear filters that hide it.
  bool visible = false;
  for (const auto& r : visible_) visible = visible || r.name == n;
  bool known = false;
  for (const auto& r : runs_) known = known || r.name == n;
  if (known && !visible) set_filter(RunFilter{});
  selected_ = n;
  lineage_->mark_selected(name);
  for (int i = 0; i < run_table_->rowCount(); ++i) {
    auto* item = run_table_->item(i, 0);
    if (item && item->data(kRoleName).toString() == name) {
      QSignalBlocker b(run_table_);
      run_table_->setCurrentCell(i, 0);
      run_table_->scrollToItem(item);
      break;
    }
  }
  load_detail(n, false);
}

void RunsPanel::load_detail(const std::string& name, bool compare) {
  if (!client_ || name.empty()) return;
  if (!compare) status_strip_->set_loading(tr("Loading run %1…").arg(qs(name)));
  client_->get("/research/runs/" + qs(url_encode_component(name)), this,
               [this, name, compare](const HttpResult& r) {
                 if (compare ? name != compare_name_ : name != selected_) return;  // stale
                 if (!r.ok) {
                   if (r.status == 404) {
                     status_strip_->set_error(
                         tr("Run %1 was not found under the runs root (it may not have been "
                            "scored yet).").arg(qs(name)));
                   } else {
                     status_strip_->set_error(tr("Could not load run %1: %2").arg(qs(name), r.error));
                   }
                   return;
                 }
                 RunDetail d;
                 std::string err;
                 if (!parse_run_detail_json(r.body_str(), d, &err)) {
                   status_strip_->set_error(tr("Run %1 is malformed: %2").arg(qs(name), qs(err)));
                   return;
                 }
                 if (d.name.empty()) d.name = name;
                 status_strip_->settle();
                 if (compare) set_compare_detail(d);
                 else set_run_detail(d);
               });
}

void RunsPanel::set_run_detail(const RunDetail& detail) {
  detail_ = detail;
  has_detail_ = true;
  selected_ = detail.name;
  rebuild_detail();
  emit run_loaded(qs(detail.name));
}

void RunsPanel::open_selected_graph() {
  if (!client_ || !has_detail_ || graph_combo_->count() == 0) return;
  const QString run = qs(detail_.name);
  const QString file = graph_combo_->currentData().toString();
  const QString path = QStringLiteral("/research/runs/%1/graph?file=%2")
                           .arg(QString::fromUtf8(QUrl::toPercentEncoding(run)),
                                QString::fromUtf8(QUrl::toPercentEncoding(file)));
  client_->get(path, this, [this, run, file](const HttpResult& r) {
    if (!r.ok) {
      emit status_message(tr("Could not load graph %1 (HTTP %2)").arg(file, QString::number(r.status)));
      return;
    }
    emit graph_requested(r.body, run + QStringLiteral(" · ") + file);
  });
}

void RunsPanel::set_compare(const QString& other_run) {
  compare_name_ = other_run.toStdString();
  has_compare_ = false;
  {
    QSignalBlocker b(compare_combo_);
    const int i = compare_combo_->findData(other_run);
    if (i >= 0) compare_combo_->setCurrentIndex(i);
    else if (!other_run.isEmpty()) {
      compare_combo_->addItem(other_run, other_run);
      compare_combo_->setCurrentIndex(compare_combo_->count() - 1);
    } else compare_combo_->setCurrentIndex(0);
  }
  if (compare_name_.empty()) {
    rebuild_detail();
  } else {
    load_detail(compare_name_, true);
  }
}

void RunsPanel::set_compare_detail(const RunDetail& detail) {
  compare_ = detail;
  compare_name_ = detail.name;
  has_compare_ = true;
  rebuild_detail();
}

void RunsPanel::rebuild_detail() {
  detail_empty_->setVisible(!has_detail_);
  title_->setVisible(has_detail_);
  meta_->setVisible(has_detail_);
  metrics_->setVisible(has_detail_);
  grid_host_->setVisible(has_detail_);
  compare_combo_->setEnabled(has_detail_);
  graph_combo_->clear();
  if (has_detail_) {
    for (const auto& g : detail_.graphs) graph_combo_->addItem(qs(g), qs(g));
  }
  const bool has_graphs = graph_combo_->count() > 0;
  graph_combo_->setVisible(has_graphs);
  graph_btn_->setVisible(has_graphs);
  journal_btn_->setVisible(has_detail_);
  undo_t1_btn_->setVisible(has_detail_);
  undo_t1_btn_->setEnabled(has_detail_ && !last_t1_batch_id_.isEmpty());
  if (!has_detail_) {
    notes_->hide();
    alerts_->hide();
    sig_box_->hide();
    extra_box_->hide();
    return;
  }
  title_->setText(qs(detail_.name));
  title_->setToolTip(qs(detail_.name));
  QStringList meta;
  if (!detail_.change.empty()) meta << tr("Change: %1").arg(qs(detail_.change));
  meta << qs(base_text(detail_));
  if (detail_.slot.known) {
    QString where = tr("Rendered on %1").arg(qs(slot_badge(detail_.slot)));
    QStringList how;
    if (!detail_.slot.cuda.empty()) how << tr("cuda %1").arg(qs(detail_.slot.cuda));
    if (!detail_.slot.render_mode.empty()) how << qs(detail_.slot.render_mode);
    if (!how.isEmpty()) where += " (" + how.join(", ") + ")";
    meta << where;
  }
  const std::string rebased = slot_rebased_text(detail_);
  if (!rebased.empty()) meta << qs(rebased);
  meta << tr("%n new image(s)", nullptr, static_cast<int>(detail_.images.size()));
  int checked = 0;
  for (const auto& f : detail_.images) {
    auto it = detail_.t1.find(f);
    if (it != detail_.t1.end() && it->second) ++checked;
  }
  meta << tr("T1 checked %1/%2").arg(checked).arg(detail_.images.size());
  meta_->setText(meta.join("   ·   "));
  if (!detail_.notes.empty()) {
    QStringList n;
    for (const auto& s : detail_.notes) n << qs(s).trimmed();
    notes_->setText(tr("T1 note:\n") + n.join("\n"));
    notes_->show();
  } else {
    notes_->hide();
  }
  // What makes this run's numbers less than they look: a base from another slot,
  // images an T1 check removed, and scores that cover a different set of images.
  QStringList alerts;
  for (const std::string& line : {slot_warning_text(detail_), missing_images_text(detail_), coverage_text(detail_)}) {
    if (!line.empty()) alerts << QStringLiteral("⚠ ") + qs(line);
  }
  alerts_->setText(alerts.join("\n"));
  alerts_->setVisible(!alerts.isEmpty());
  config_view_->setPlainText(qs(detail_.config_json));
  rebuild_metrics();
  rebuild_evidence();
  rebuild_grid();
}

void RunsPanel::rebuild_evidence() {
  // --- noise floor ---
  const Significance& sig = detail_.significance;
  sig_box_->show();
  sig_box_->setTitle(has_compare_ ? tr("Noise floor and significance — %1 against its base").arg(short_run(detail_.name))
                                  : tr("Noise floor and significance"));
  if (!sig.present) {
    sig_lines_->setText(
        tr("<b>Not analysed.</b> This run has no significance.json, so its deltas were not checked against the "
           "noise floor and are coloured by sign only. "
           "<span style='color:#8f9bb3'>(significance.py run &lt;run&gt; --write)</span>"));
    sig_table_->hide();
    sig_footer_->hide();
  } else {
    QStringList lines;
    const auto text = significance_lines(sig);
    for (size_t i = 0; i < text.size(); ++i) {
      if (i == 0) {
        lines << QStringLiteral("<span style='color:%1; font-weight:bold'>%2</span> &nbsp;<b>%3</b>")
                     .arg(QString::fromLatin1(sig_chip_hex(sig.sig)), qs(sig_chip_text(sig.sig)).toHtmlEscaped(),
                          qs(text[i]).toHtmlEscaped());
      } else {
        lines << qs(text[i]).toHtmlEscaped();
      }
    }
    sig_lines_->setText(lines.join("<br>"));
    const auto rows = significance_rows(sig);
    sig_table_->setRowCount(static_cast<int>(rows.size()));
    QStringList labels;
    for (int r = 0; r < static_cast<int>(rows.size()); ++r) {
      labels << qs(rows[r].metric);
      int col = 0;
      for (const SigCell* cell : {&rows[r].dev, &rows[r].eval}) {
        auto* d = centered(cell->present ? qs(cell->delta) : QStringLiteral("—"));
        const QColor c = tone_color(cell->tone);
        if (c.isValid()) d->setForeground(c);
        else if (cell->tone == DeltaTone::Neutral) d->setToolTip(tr("Within noise: not coloured"));
        auto* ci = centered(cell->present && !cell->ci.empty() ? qs(cell->ci) : QStringLiteral("—"));
        if (rows[r].metric == "composite") {
          QFont f = d->font();
          f.setBold(true);
          d->setFont(f);
          ci->setFont(f);
        }
        sig_table_->setItem(r, col++, d);
        sig_table_->setItem(r, col++, ci);
      }
    }
    sig_table_->setVerticalHeaderLabels(labels);
    sig_table_->resizeRowsToContents();
    fit_table_height(sig_table_);
    sig_table_->show();
    sig_footer_->setText(qs(significance_footer(sig)));
    sig_footer_->show();
  }

  // --- extra diagnostics ---
  const auto extra = extra_rows(detail_.extra);
  extra_box_->setVisible(!extra.empty());
  if (extra.empty()) return;
  extra_table_->setRowCount(static_cast<int>(extra.size()));
  QStringList labels;
  bool any_pair = false;
  for (int r = 0; r < static_cast<int>(extra.size()); ++r) {
    const ExtraRow& row = extra[r];
    labels << qs(row.label);
    auto* better = centered(row.lower_is_better ? tr("lower ↓") : tr("higher ↑"));
    better->setForeground(QColor("#8f9bb3"));
    extra_table_->setItem(r, 0, better);
    int col = 1;
    for (const ExtraCell* cell : {&row.dev, &row.eval}) {
      extra_table_->setItem(r, col++, centered(cell->base ? qs(format_score(*cell->base)) : QStringLiteral("—")));
      extra_table_->setItem(r, col++, centered(cell->value ? qs(format_score(*cell->value)) : QStringLiteral("—")));
      auto* d = centered(cell->delta ? qs(format_delta(*cell->delta)) : QStringLiteral("—"));
      // Green = better for this metric: a drop where lower is better, a rise otherwise.
      const QColor c = tone_color(cell->tone);
      if (c.isValid()) d->setForeground(c);
      any_pair = any_pair || cell->delta.has_value();
      extra_table_->setItem(r, col++, d);
    }
  }
  extra_table_->setVerticalHeaderLabels(labels);
  for (int r = 0; r < static_cast<int>(extra.size()); ++r) {
    if (auto* h = extra_table_->verticalHeaderItem(r)) h->setToolTip(qs(extra[r].name));
  }
  extra_table_->resizeRowsToContents();
  fit_table_height(extra_table_);
  QStringList note;
  auto split_note = [&note](const QString& name, const ExtraSplit& s) {
    if (!s.present) return;
    QString t = name;
    if (s.n_images) t += tr(": mean over %n image(s)", nullptr, *s.n_images);
    if (!s.image_dir.empty()) t += tr(" of %1/").arg(qs(s.image_dir));
    note << t;
  };
  split_note(tr("DEV"), detail_.extra.dev);
  split_note(tr("EVAL"), detail_.extra.eval);
  note << (any_pair ? tr("Δ = run − base; green is better for that metric (see “Better”). "
                         "These metrics have no measured noise floor yet.")
                    : tr("No base values: launch with “Extra diagnostics” to get base and Δ."));
  extra_note_->setText(note.join("   ·   "));
}

QString RunsPanel::significance_text() const {
  if (!sig_box_ || sig_box_->isHidden()) return QString();
  QString t = sig_lines_->text();
  t.replace("<br>", "\n");
  t.remove(QRegularExpression("<[^>]*>"));
  t.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&");
  return t;
}

QString RunsPanel::alerts_text() const { return alerts_->isHidden() ? QString() : alerts_->text(); }
QString RunsPanel::meta_text() const { return meta_->text(); }

QStringList RunsPanel::tile_placeholders() const {
  QStringList out;
  // Through the layout, not findChildren: tiles of the previous run may still await deletion.
  for (int i = 0; i < grid_->count(); ++i) {
    QWidget* tile = grid_->itemAt(i)->widget();
    auto* label = tile ? tile->findChild<QLabel*>("researchTileImage") : nullptr;
    if (label && label->pixmap().isNull() && !label->text().isEmpty() && label->text() != tr("loading…")) {
      out << label->text();
    }
  }
  return out;
}

void RunsPanel::rebuild_metrics() {
  const bool cmp = has_compare_;
  const QString a = cmp ? short_run(detail_.name) : tr("base");
  const QString b = cmp ? short_run(compare_.name) : tr("run");
  metrics_->setHorizontalHeaderLabels({tr("DEV %1").arg(a), tr("DEV %1").arg(b), tr("Δ DEV"),
                                       tr("EVAL %1").arg(a), tr("EVAL %1").arg(b), tr("Δ EVAL")});
  std::vector<std::string> order = metric_order(detail_);
  if (cmp) {
    for (const auto& m : metric_order(compare_)) {
      if (std::find(order.begin(), order.end(), m) == order.end()) order.push_back(m);
    }
  }
  metrics_->setRowCount(static_cast<int>(order.size()));
  QStringList vlabels;
  for (int row = 0; row < static_cast<int>(order.size()); ++row) {
    const std::string& m = order[row];
    vlabels << (m == "composite_score" ? tr("composite") : qs(m));
    int col = 0;
    for (const char* split : {"dev", "eval"}) {
      std::optional<double> left;
      std::optional<double> right;
      const auto pa = detail_.metric(split, m);
      if (cmp) {
        const auto pb = compare_.metric(split, m);
        if (pa) left = pa->value;
        if (pb) right = pb->value;
      } else if (pa) {
        left = pa->base;
        right = pa->value;
      }
      std::optional<double> delta;
      if (left && right) delta = *right - *left;
      auto cell = [&](const QString& text) {
        auto* it = new QTableWidgetItem(text);
        it->setTextAlignment(Qt::AlignCenter);
        metrics_->setItem(row, col++, it);
        return it;
      };
      cell(left ? qs(format_score(*left)) : QStringLiteral("—"));
      cell(right ? qs(format_score(*right)) : QStringLiteral("—"));
      auto* d = cell(delta ? qs(format_delta(*delta)) : QStringLiteral("—"));
      // Against its base, a split inside the noise floor is not coloured. Two runs put
      // side by side were never analysed as a pair: those keep the sign's colour.
      const SigLabel label = cmp ? SigLabel::None : detail_.significance.split(split).label;
      const QColor c = tone_color(noise_aware_metric_tone(m, delta, label));
      if (c.isValid()) d->setForeground(c);
      else if (label == SigLabel::Noise && delta) d->setToolTip(tr("Within noise: not coloured"));
      if (m == "composite_score") {
        for (int k = col - 3; k < col; ++k) {
          QFont f = metrics_->item(row, k)->font();
          f.setBold(true);
          metrics_->item(row, k)->setFont(f);
        }
      }
    }
  }
  metrics_->setVerticalHeaderLabels(vlabels);
  metrics_->setToolTip(cmp ? tr("Δ = %1 − %2. This pair was not checked against the noise floor.").arg(b, a)
                           : tr("Δ = run − base. cel_low_zdist is subtracted in the composite, "
                                "so a drop there is green. Deltas inside the noise floor are not coloured."));
}

void RunsPanel::clear_grid() {
  t1_boxes_.clear();
  while (QLayoutItem* item = grid_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }
}

QWidget* RunsPanel::make_tile(const QString& caption, const std::string& run_name,
                              const ImageRef& ref, const RunDetail* owner, bool with_delta,
                              bool with_t1, const QString& placeholder) {
  auto* tile = new ImageTile(grid_host_);
  tile->caption->setText(caption);
  if (ref.set == ImageSet::None) {
    tile->image->setText(placeholder.isEmpty() ? tr("no image") : placeholder);
    if (!placeholder.isEmpty()) {
      // An image that should be here and is not: say so, do not look like a blank tile.
      tile->image->setStyleSheet(
          "background: rgba(243,156,18,0.10); color: #f39c12; border: 1px dashed #f39c12;");
    }
    tile->setCursor(Qt::ArrowCursor);
    return tile;
  }
  tile->image->setText(tr("loading…"));
  const QString path = qs(image_route(run_name, ref));
  const QString key = qs(run_name + "/" + image_set_param(ref.set) + "/" + ref.file);
  tile->setToolTip(qs(ref.file) + "  [" + qs(image_set_param(ref.set)) + "]");
  QPointer<QLabel> label(tile->image);
  if (client_) {
    client_->load_image(path, kThumb, tile->image,
                        [this, label, key](const QImage& img, const QString& err) {
                          if (!label) return;
                          if (img.isNull()) {
                            label->setText(tr("image failed\n%1").arg(err));
                            return;
                          }
                          label->setPixmap(QPixmap::fromImage(img));
                          ++loaded_images_;
                          emit image_loaded(key);
                        });
  }
  const QString title = qs(run_name) + " — " + qs(ref.file);
  tile->on_click = [this, title, path]() { open_zoom(title, path); };

  auto* v = static_cast<QVBoxLayout*>(tile->layout());
  if (with_delta && owner) {
    const std::string file = ref.file;
    const auto dd = owner->shot_delta("dev", file);
    const auto de = owner->shot_delta("eval", file);
    if (dd || de) {
      auto* delta = new QLabel(tile);
      QStringList parts;
      if (dd) {
        parts << QStringLiteral("<span style='%1'>dino dev %2</span>")
                     .arg(tone_css(noise_aware_tone(dd, owner->significance.dev.label)), qs(format_delta(*dd, 3)));
      }
      if (de) {
        parts << QStringLiteral("<span style='%1'>eval %2</span>")
                     .arg(tone_css(noise_aware_tone(de, owner->significance.eval.label)), qs(format_delta(*de, 3)));
      }
      delta->setText(parts.join(" · "));
      delta->setToolTip(tr("Per-shot dino_cos delta against the base (grey when the split is within noise)"));
      v->addWidget(delta);
    }
  }
  if (with_t1 && owner && ref.set == ImageSet::Run) {
    auto* box = new QCheckBox(tr("T1 checked"), tile);
    auto it = owner->t1.find(ref.file);
    box->setChecked(it != owner->t1.end() && it->second);
    const std::string file = ref.file;
    connect(box, &QCheckBox::toggled, this, [this, file](bool on) { put_t1(file, on); });
    t1_boxes_[file] = box;
    v->addWidget(box);
    if (const auto ss = parse_shot_file(file)) {
      auto* mark = new QPushButton(tr("Mark this shot + seed T1-checked across runs"), tile);
      mark->setObjectName("researchMarkShotSeedT1");
      mark->setProperty("file", qs(file));
      mark->setProperty("shot", qs(ss->shot));
      mark->setProperty("seed", ss->seed);
      mark->setMaximumWidth(kThumb.width());
      mark->setToolTip(tr("After a confirm dialog, mark this shot and seed T1-checked in every run that rendered it"));
      const std::string shot = ss->shot;
      const int seed = ss->seed;
      connect(mark, &QPushButton::clicked, this, [this, shot, seed] { open_t1_batch(shot, seed); });
      v->addWidget(mark);
    }
  }
  return tile;
}

void RunsPanel::rebuild_grid() {
  clear_grid();
  loaded_images_ = 0;
  const bool cmp = has_compare_;
  const RunDetail& a = detail_;
  std::vector<std::string> shots = shots_for(a);
  // Seeds come from the images themselves, so a run on 303/404/… shows (and can
  // T1-check) every image it rendered, not only seeds 101 and 202.
  std::vector<int> seeds = seeds_for(a);
  if (cmp) {
    for (const auto& s : shots_for(compare_)) {
      if (std::find(shots.begin(), shots.end(), s) == shots.end()) shots.push_back(s);
    }
    for (int seed : seeds_for(compare_)) {
      if (std::find(seeds.begin(), seeds.end(), seed) == seeds.end()) seeds.push_back(seed);
    }
    std::sort(seeds.begin(), seeds.end());
  }
  const std::vector<MissingImage> missing_a = missing_images(a);
  const std::vector<MissingImage> missing_b = cmp ? missing_images(compare_) : missing_a;
  // Caption and placeholder for a run's own tile: reused base image, new render,
  // or an image that is gone (deleted after an T1 check, or just not there).
  struct TileText {
    QString caption;
    QString placeholder;
  };
  auto describe = [this](const ImageRef& ref, const std::vector<MissingImage>& missing, const std::string& shot,
                         int seed, bool label_new) {
    TileText out;
    if (ref.set == ImageSet::Full16) out.caption = tr("s%1 · base image reused").arg(seed);
    else if (ref.set == ImageSet::Run) out.caption = label_new ? tr("s%1 · new render").arg(seed) : tr("s%1").arg(seed);
    else out.caption = tr("s%1").arg(seed);
    if (ref.set != ImageSet::None) return out;
    const std::string file = shot_file(shot, seed);
    for (const auto& m : missing) {
      if (m.file != file) continue;
      out.caption = m.in_note ? tr("s%1 · deleted").arg(seed) : tr("s%1 · missing").arg(seed);
      out.placeholder = m.in_note ? tr("deleted\n(see the T1 note)") : tr("missing\n(not in the run folder)");
    }
    return out;
  };
  QStringList headers;
  headers << tr("Shot") << tr("OG");
  const QString left_name = cmp ? short_run(a.name) : tr("base");
  const QString right_name = cmp ? short_run(compare_.name) : tr("run");
  // Against the base, only the seeds the base has get a column (a run on extra seeds
  // would otherwise show a wall of empty base tiles).
  std::vector<int> left_seeds = seeds;
  if (!cmp) {
    std::vector<int> base_seeds;
    for (const auto& f : a.base_images) {
      const auto ss = parse_shot_file(f);
      if (ss && std::find(base_seeds.begin(), base_seeds.end(), ss->seed) == base_seeds.end()) {
        base_seeds.push_back(ss->seed);
      }
    }
    if (!base_seeds.empty()) {
      left_seeds.clear();
      for (int seed : seeds) {
        if (std::find(base_seeds.begin(), base_seeds.end(), seed) != base_seeds.end()) left_seeds.push_back(seed);
      }
      for (int seed : base_seeds) {  // a base on seeds the run does not have
        if (std::find(seeds.begin(), seeds.end(), seed) == seeds.end()) left_seeds.push_back(seed);
      }
      std::sort(left_seeds.begin(), left_seeds.end());
    }
  }
  for (int seed : left_seeds) headers << QStringLiteral("%1 s%2").arg(left_name, QString::number(seed));
  for (int seed : seeds) headers << QStringLiteral("%1 s%2").arg(right_name, QString::number(seed));
  for (int c = 0; c < headers.size(); ++c) {
    auto* h = new QLabel(headers[c], grid_host_);
    QFont f = h->font();
    f.setBold(true);
    h->setFont(f);
    grid_->addWidget(h, 0, c, Qt::AlignLeft | Qt::AlignBottom);
  }
  int row = 1;
  for (const auto& shot : shots) {
    auto* shot_label = new QLabel(qs(shot), grid_host_);
    shot_label->setWordWrap(true);
    shot_label->setMaximumWidth(130);
    grid_->addWidget(shot_label, row, 0, Qt::AlignTop);
    const ImageRef og = og_image_for(a, shot);
    grid_->addWidget(make_tile(tr("OVA frame"), a.name, og, nullptr, false, false), row, 1);
    int col = 2;
    for (int seed : left_seeds) {
      if (cmp) {
        const ImageRef ref = run_image_for(a, shot, seed);
        const TileText d = describe(ref, missing_a, shot, seed, false);
        grid_->addWidget(make_tile(d.caption, a.name, ref, &a, true, true, d.placeholder), row, col++);
      } else if (std::find(left_seeds.begin(), left_seeds.end(), seed) != left_seeds.end()) {
        const ImageRef ref = base_image_for(a, shot, seed);
        grid_->addWidget(make_tile(tr("base s%1").arg(seed), a.name, ref, nullptr, false, false),
                         row, col++);
      }
    }
    const RunDetail& b = cmp ? compare_ : a;
    for (int seed : seeds) {
      const ImageRef ref = run_image_for(b, shot, seed);
      const TileText d = describe(ref, missing_b, shot, seed, true);
      grid_->addWidget(make_tile(d.caption, b.name, ref, &b, true, !cmp, d.placeholder), row, col++);
    }
    ++row;
  }
  // Images that are not named <shot>_s<seed>.png have no cell above: list them below,
  // so they can be looked at and T1-checked too.
  const RunDetail& b = cmp ? compare_ : a;
  const std::vector<std::string> others = other_images(b);
  if (!others.empty()) {
    auto* h = new QLabel(tr("Other images of %1 (%2)").arg(right_name, QString::number(others.size())), grid_host_);
    QFont f = h->font();
    f.setBold(true);
    h->setFont(f);
    const int span = std::max(1, static_cast<int>(headers.size()) - 1);
    grid_->addWidget(h, row++, 1, 1, span, Qt::AlignLeft | Qt::AlignBottom);
    int col = 1;
    for (const auto& file : others) {
      const bool own = std::find(b.images.begin(), b.images.end(), file) != b.images.end();
      const ImageRef ref{own ? ImageSet::Run : ImageSet::Full16, file};
      grid_->addWidget(make_tile(qs(file), b.name, ref, &b, true, !cmp), row, col++);
      if (col > span) {
        col = 1;
        ++row;
      }
    }
  }
}

int RunsPanel::image_tile_count() const {
  int n = 0;
  for (int i = 0; i < grid_->count(); ++i) {
    if (grid_->itemAt(i)->widget() && dynamic_cast<QFrame*>(grid_->itemAt(i)->widget()) &&
        grid_->itemAt(i)->widget()->findChild<QLabel*>("researchTileImage")) {
      ++n;
    }
  }
  return n;
}

int RunsPanel::t1_checkbox_count() const { return static_cast<int>(t1_boxes_.size()); }

int RunsPanel::t1_batch_button_count() const {
  return static_cast<int>(findChildren<QPushButton*>("researchMarkShotSeedT1").size());
}

bool RunsPanel::trigger_t1_batch(const QString& file) {
  for (auto* button : findChildren<QPushButton*>("researchMarkShotSeedT1")) {
    if (button->property("file").toString() == file) {
      button->click();
      return true;
    }
  }
  return false;
}


bool RunsPanel::toggle_t1(const QString& file, bool checked) {
  auto it = t1_boxes_.find(file.toStdString());
  if (it == t1_boxes_.end()) return false;
  it->second->setChecked(checked);
  return true;
}

QString RunsPanel::notes_text() const { return notes_->isVisible() ? notes_->text() : QString(); }

void RunsPanel::put_t1(const std::string& file, bool checked) {
  if (!client_ || detail_.name.empty()) return;
  const std::string run = detail_.name;
  const QString path = "/research/runs/" + qs(url_encode_component(run)) + "/t1";
  client_->put(path, t1_put_body_json({{file, checked}}), this,
               [this, run, file, checked](const HttpResult& r) {
                 auto box = t1_boxes_.find(file);
                 if (!r.ok) {
                   if (run == detail_.name && box != t1_boxes_.end()) {
                     QSignalBlocker b(box->second);
                     box->second->setChecked(!checked);
                     box->second->setToolTip(tr("Not saved: %1").arg(r.error));
                   }
                   status_strip_->set_error(tr("T1 check not saved: %1").arg(r.error));
                   return;
                 }
                 if (run == detail_.name) {
                   detail_.t1[file] = checked;
                   if (box != t1_boxes_.end()) box->second->setToolTip(QString());
                 }
                 for (auto& s : runs_) {
                   if (s.name != run) continue;
                   int c = 0;
                   for (const auto& f : detail_.images) {
                     auto it = detail_.t1.find(f);
                     if (it != detail_.t1.end() && it->second) ++c;
                   }
                   if (run == detail_.name) s.t1_checked = c;
                 }
                 rebuild_run_table();
                 emit t1_saved(qs(file), checked);
               });
}

void RunsPanel::open_t1_batch(const std::string& shot, int seed) {
  if (!client_) {
    status_strip_->set_error(tr("Control server is offline."));
    return;
  }
  const QString path = qs(t1_batch_preview_path(shot, seed));
  status_strip_->set_loading(tr("Listing images for this shot and seed…"));
  client_->get(path, this, [this, shot, seed](const HttpResult& r) {
    if (!r.ok) {
      status_strip_->set_error(tr("Could not list this shot and seed: %1").arg(r.error));
      return;
    }
    T1BatchPreview preview;
    std::string err;
    if (!parse_t1_batch_preview(r.body_str(), preview, &err) || preview.shot != shot ||
        preview.seed != seed) {
      status_strip_->set_error(tr("Could not read the shot+seed list."));
      return;
    }
    status_strip_->clear();
    if (t1_batch_dialog_) {
      t1_batch_dialog_->close();
      t1_batch_dialog_ = nullptr;
    }
    auto* dlg = new QDialog(this);
    t1_batch_dialog_ = dlg;
    dlg->setObjectName("researchT1BatchDialog");
    dlg->setAttribute(Qt::WA_DeleteOnClose);
    dlg->setWindowTitle(tr("Mark this shot + seed T1-checked across runs"));
    dlg->setModal(true);
    auto* layout = new QVBoxLayout(dlg);
    auto* summary = new QLabel(qs(t1_batch_summary(preview)), dlg);
    summary->setObjectName("researchT1BatchSummary");
    summary->setWordWrap(true);
    layout->addWidget(summary);
    auto* hint = new QLabel(tr("Shot %1, seed %2. Confirm only after you have looked at every thumbnail.")
                                .arg(qs(preview.shot), QString::number(preview.seed)),
                            dlg);
    hint->setWordWrap(true);
    hint->setStyleSheet("color: #8f9bb3;");
    layout->addWidget(hint);
    auto* scroll = new QScrollArea(dlg);
    scroll->setWidgetResizable(true);
    scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
    scroll->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    scroll->setMinimumHeight(110);
    auto* strip = new QWidget(scroll);
    auto* row = new QHBoxLayout(strip);
    row->setContentsMargins(0, 0, 0, 0);
    const QSize thumb(120, 68);
    std::vector<T1BatchImage> shown;
    for (const auto& image : preview.images) {
      if (preview.would_mark > 0 && image.checked) continue;
      shown.push_back(image);
    }
    if (shown.empty()) shown = preview.images;
    for (const auto& image : shown) {
      auto* cell = new QWidget(strip);
      auto* col = new QVBoxLayout(cell);
      col->setContentsMargins(0, 0, 0, 0);
      auto* pic = new QLabel(tr("loading…"), cell);
      pic->setFixedSize(thumb);
      pic->setAlignment(Qt::AlignCenter);
      pic->setStyleSheet("background: #1b1f2a; color: #8f9bb3;");
      auto* cap = new QLabel(qs(image.run), cell);
      cap->setMaximumWidth(thumb.width());
      cap->setWordWrap(true);
      if (image.checked) cap->setText(cap->text() + tr("\n(already checked)"));
      col->addWidget(pic);
      col->addWidget(cap);
      row->addWidget(cell);
      if (client_) {
        const QString img = qs(image_route(image.run, ImageRef{ImageSet::Run, image.file}));
        QPointer<QLabel> hold(pic);
        client_->load_image(img, thumb, pic, [hold](const QImage& loaded, const QString& error) {
          if (!hold) return;
          if (loaded.isNull()) {
            hold->setText(error.isEmpty() ? tr("image failed") : error);
            return;
          }
          hold->setPixmap(QPixmap::fromImage(loaded));
        });
      }
    }
    row->addStretch();
    scroll->setWidget(strip);
    layout->addWidget(scroll);
    auto* buttons = new QDialogButtonBox(dlg);
    auto* confirm = buttons->addButton(tr("Mark %n image(s) T1-checked", nullptr, preview.would_mark),
                                       QDialogButtonBox::AcceptRole);
    confirm->setObjectName("researchT1BatchConfirm");
    confirm->setEnabled(preview.would_mark > 0);
    auto* undo = buttons->addButton(tr("Undo this batch"), QDialogButtonBox::ActionRole);
    undo->setObjectName("researchT1BatchUndo");
    undo->setEnabled(false);
    auto* close = buttons->addButton(QDialogButtonBox::Close);
    layout->addWidget(buttons);
    connect(close, &QPushButton::clicked, dlg, &QDialog::reject);
    connect(dlg, &QDialog::finished, this, [this, dlg](int) {
      if (t1_batch_dialog_ == dlg) t1_batch_dialog_ = nullptr;
    });
    QPointer<QLabel> summary_hold(summary);
    QPointer<QPushButton> confirm_hold(confirm);
    QPointer<QPushButton> undo_hold(undo);
    connect(confirm, &QPushButton::clicked, this, [this, shot, seed, dlg, summary_hold, confirm_hold, undo_hold] {
      if (!client_) return;
      if (confirm_hold) confirm_hold->setEnabled(false);
      const std::string body = std::string("{\"shot\":\"") + shot + "\",\"seed\":" + std::to_string(seed) + "}";
      client_->post("/research/runs/t1-batch", body, this,
                    [this, dlg, summary_hold, confirm_hold, undo_hold](const HttpResult& r) {
                      if (!r.ok) {
                        if (confirm_hold) confirm_hold->setEnabled(true);
                        if (summary_hold) summary_hold->setText(tr("Could not mark T1: %1").arg(r.error));
                        status_strip_->set_error(tr("T1 batch was not saved: %1").arg(r.error));
                        return;
                      }
                      T1BatchResult applied;
                      if (!parse_t1_batch_result(r.body_str(), applied)) {
                        if (confirm_hold) confirm_hold->setEnabled(true);
                        if (summary_hold) summary_hold->setText(tr("Could not read the batch result."));
                        return;
                      }
                      if (!applied.batch_id.empty()) last_t1_batch_id_ = qs(applied.batch_id);
                      undo_t1_btn_->setEnabled(has_detail_ && !last_t1_batch_id_.isEmpty());
                      if (summary_hold) {
                        summary_hold->setText(tr("Marked %n image(s) T1-checked. You can undo this batch.",
                                                 nullptr, applied.marked));
                      }
                      if (undo_hold) undo_hold->setEnabled(!applied.batch_id.empty());
                      if (!selected_.empty()) load_detail(selected_, false);
                      if (!compare_name_.empty()) load_detail(compare_name_, true);
                      status_strip_->settle();
                      emit status_message(tr("Marked %n image(s) T1-checked.", nullptr, applied.marked));
                    });
    });
    connect(undo, &QPushButton::clicked, this, [this, dlg, summary_hold, undo_hold] {
      undo_last_t1_batch();
      Q_UNUSED(dlg);
      Q_UNUSED(summary_hold);
      Q_UNUSED(undo_hold);
    });
    dlg->show();
  });
}

void RunsPanel::undo_last_t1_batch() {
  if (!client_ || last_t1_batch_id_.isEmpty()) return;
  const std::string body = std::string("{\"batch_id\":\"") + last_t1_batch_id_.toStdString() + "\"}";
  undo_t1_btn_->setEnabled(false);
  if (auto* undo = t1_batch_dialog_ ? t1_batch_dialog_->findChild<QPushButton*>("researchT1BatchUndo") : nullptr) {
    undo->setEnabled(false);
  }
  client_->post("/research/runs/t1-batch/undo", body, this, [this](const HttpResult& r) {
    if (!r.ok) {
      undo_t1_btn_->setEnabled(!last_t1_batch_id_.isEmpty());
      if (auto* undo = t1_batch_dialog_ ? t1_batch_dialog_->findChild<QPushButton*>("researchT1BatchUndo") : nullptr) {
        undo->setEnabled(true);
      }
      status_strip_->set_error(tr("T1 batch was not undone: %1").arg(r.error));
      return;
    }
    T1BatchUndo undone;
    if (!parse_t1_batch_undo(r.body_str(), undone)) {
      status_strip_->set_error(tr("Could not read the undo result."));
      return;
    }
    last_t1_batch_id_.clear();
    undo_t1_btn_->setEnabled(false);
    if (t1_batch_dialog_) {
      if (auto* summary = t1_batch_dialog_->findChild<QLabel*>("researchT1BatchSummary")) {
        summary->setText(tr("Restored %n previous T1 check(s).", nullptr, undone.restored));
      }
    }
    if (!selected_.empty()) load_detail(selected_, false);
    if (!compare_name_.empty()) load_detail(compare_name_, true);
    status_strip_->settle();
    emit status_message(tr("Restored %n previous T1 check(s).", nullptr, undone.restored));
  });
}

void RunsPanel::open_zoom(const QString& title, const QString& path) {

  auto* dlg = new QDialog(this);
  dlg->setAttribute(Qt::WA_DeleteOnClose);
  dlg->setWindowTitle(title);
  dlg->resize(1240, 760);
  auto* v = new QVBoxLayout(dlg);
  auto* scroll = new QScrollArea(dlg);
  scroll->setAlignment(Qt::AlignCenter);
  auto* label = new QLabel(tr("loading…"), scroll);
  label->setAlignment(Qt::AlignCenter);
  scroll->setWidget(label);
  scroll->setWidgetResizable(true);
  v->addWidget(scroll, 1);
  auto* hint = new QLabel(tr("Full resolution. Esc closes."), dlg);
  hint->setStyleSheet("color: #8f9bb3;");
  v->addWidget(hint);
  if (client_) {
    QPointer<QLabel> lp(label);
    client_->load_image(path, QSize(), label, [lp](const QImage& img, const QString& err) {
      if (!lp) return;
      if (img.isNull()) lp->setText(QObject::tr("image failed: %1").arg(err));
      else lp->setPixmap(QPixmap::fromImage(img));
    });
  }
  dlg->show();
}

// --- launch & job -------------------------------------------------------------

void RunsPanel::open_launch_dialog() {
  if (!launch_dialog_) {
    launch_dialog_ = new LaunchDialog(this);
    launch_dialog_->on_submit = [this](const LaunchForm& f) { submit_launch(f); };
    launch_dialog_->on_submit_sweep = [this](const LaunchForm& f, const std::vector<std::string>& values) {
      submit_sweep(f, values);
    };
  }
  std::vector<std::string> names;
  for (const auto& r : runs_) names.push_back(r.name);
  launch_dialog_->set_runs(names, qs(selected_));
  launch_dialog_->show_error(QString());
  launch_dialog_->set_busy(false);
  launch_dialog_->show();
  launch_dialog_->raise();
  launch_dialog_->activateWindow();
}

void RunsPanel::submit_launch(const LaunchForm& form) {
  if (!client_) return;
  // No "one job at a time" refusal here: the launcher runs one job per GPU slot and
  // queues the rest, so a launch while another job runs is fine.
  launch_dialog_->set_busy(true);
  client_->post("/research/runs", launch_body_json(form), this, [this](const HttpResult& r) {
    if (launch_dialog_) launch_dialog_->set_busy(false);
    if (!r.ok) {
      const QString msg = qs(launch_error_text(r.status, r.body_str()));
      if (launch_dialog_) launch_dialog_->show_error(msg);
      emit status_message(msg);
      return;
    }
    LaunchJob job;
    std::string err;
    if (!parse_job_json(r.body_str(), job, &err)) {
      if (launch_dialog_) {
        launch_dialog_->show_error(tr("Launched, but the job reply was unreadable: %1").arg(qs(err)));
      }
      return;
    }
    if (launch_dialog_) launch_dialog_->accept();
    // The job box keeps following a job that is still going; the Queue view shows them all.
    if (job_.id.empty() || job_is_terminal(job_.status)) show_job(job);
    else if (queue_->isVisible()) queue_->poll();
    emit status_message(tr("Research: experiment %1 %2").arg(qs(job.name), qs(job.status)));
  });
}

void RunsPanel::submit_sweep(const LaunchForm& form, const std::vector<std::string>& values) {
  if (!client_) return;
  launch_dialog_->set_busy(true);
  client_->post("/research/runs/sweep", sweep_body_json(form, values), this, [this](const HttpResult& r) {
    if (launch_dialog_) launch_dialog_->set_busy(false);
    if (!r.ok) {
      const QString msg = qs(launch_error_text(r.status, r.body_str()));
      if (launch_dialog_) launch_dialog_->show_error(msg);
      emit status_message(msg);
      return;
    }
    std::vector<LaunchJob> jobs;
    std::string err;
    if (!parse_jobs_json(r.body_str(), jobs, &err) || jobs.empty()) {
      if (launch_dialog_) {
        launch_dialog_->show_error(tr("Queued, but the sweep reply was unreadable: %1").arg(qs(err)));
      }
      return;
    }
    if (launch_dialog_) launch_dialog_->accept();
    // The job box follows the first job; the Queue view shows them all.
    if (job_.id.empty() || job_is_terminal(job_.status)) show_job(jobs.front());
    emit status_message(tr("Research: sweep queued %n job(s)", nullptr, static_cast<int>(jobs.size())));
    if (queue_->isVisible()) queue_->poll();
  });
}

QString RunsPanel::job_status_text() const {
  return job_box_->isVisible() ? job_status_->text() : QString();
}

void RunsPanel::show_job(const LaunchJob& job) {
  const bool was_terminal = job_is_terminal(job_.status);
  const std::string prev_id = job_.id;
  job_ = job;
  job_box_->show();
  QString status = tr("%1 — %2").arg(qs(job.name.empty() ? job.id : job.name), qs(job.status));
  if (job.status == "waiting_gpu") status += tr(" (waiting for a free GPU slot)");
  if (job.slot.known) status += tr(" on %1").arg(qs(slot_badge(job.slot)));
  if (job.has_result) {
    status += "\n" + tr("DEV %1   EVAL %2").arg(triple_text(job.result_dev), triple_text(job.result_eval));
  }
  QString css = "font-weight: bold;";
  if (job.status == "failed") css += "color: #eb3b5a;";
  else if (job.status == "done") css += "color: #26a65b;";
  else if (job.status == "cancelled") css += "color: #8f9bb3;";
  job_status_->setStyleSheet(css);
  job_status_->setText(status);
  QStringList lines;
  for (const auto& l : job.log_tail) lines << qs(l);
  job_log_->setPlainText(lines.join("\n"));
  job_log_->moveCursor(QTextCursor::End);
  const bool terminal = job_is_terminal(job.status);
  job_cancel_->setEnabled(!terminal);
  if (terminal) {
    job_timer_->stop();
    if (job.status == "done" && (!was_terminal || prev_id != job.id)) {
      pending_select_ = job.name;
      reload();  // also picks up the next queued job (a sweep)
    } else if (!was_terminal || prev_id != job.id) {
      fetch_jobs();  // follow the next queued job, if any
    }
  } else if (!job_timer_->isActive()) {
    job_timer_->start();
  }
  emit job_updated(qs(job.status));
}

void RunsPanel::poll_job() {
  if (!client_ || job_.id.empty()) {
    job_timer_->stop();
    return;
  }
  client_->get("/research/runs/jobs/" + qs(url_encode_component(job_.id)), this,
               [this](const HttpResult& r) {
                 if (!r.ok) {
                   job_status_->setText(tr("Job status unavailable: %1").arg(r.error));
                   return;
                 }
                 LaunchJob job;
                 if (parse_job_json(r.body_str(), job)) show_job(job);
               });
}

void RunsPanel::cancel_job() {
  if (!client_ || job_.id.empty() || job_is_terminal(job_.status)) return;
  job_cancel_->setEnabled(false);
  client_->post("/research/runs/jobs/" + qs(url_encode_component(job_.id)) + "/cancel", "{}", this,
                [this](const HttpResult& r) {
                  if (!r.ok) {
                    job_cancel_->setEnabled(true);
                    job_status_->setText(tr("Cancel failed: %1").arg(r.error));
                    return;
                  }
                  LaunchJob job;
                  if (parse_job_json(r.body_str(), job)) show_job(job);
                  else poll_job();
                });
}

}  // namespace rp::dashboard::research
