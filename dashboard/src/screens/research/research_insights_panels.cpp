#include "research_insights_panels.hpp"

#include <QBrush>
#include <QColor>
#include <QComboBox>
#include <QDateTime>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QSignalBlocker>
#include <QTableWidget>
#include <QTimer>
#include <QTreeWidget>
#include <QTreeWidgetItemIterator>
#include <QVBoxLayout>

#include "research_net.hpp"

namespace rp::dashboard::research {

namespace {

constexpr int kRoleName = Qt::UserRole + 1;
constexpr int kPollMs = 2000;

QString qs(const std::string& s) { return QString::fromStdString(s); }

QColor tone_color(DeltaTone tone) {
  switch (tone) {
    case DeltaTone::Positive: return QColor("#26a65b");
    case DeltaTone::Negative: return QColor("#e0435e");
    default: return QColor();
  }
}

QString split_text(const SplitScore& s) {
  if (!s.present) return QStringLiteral("—");
  QString out = qs(format_score(s.value));
  if (s.delta) out += " (" + qs(format_delta(*s.delta)) + ")";
  return out;
}

QString delta_text(const SplitScore& s) {
  return s.present && s.delta ? qs(format_delta(*s.delta)) : QStringLiteral("—");
}

QString delta_tip(const SplitScore& s, const LineageNode& n) {
  if (!s.present || !s.delta) return {};
  if (s.delta_from == "parent") {
    return QObject::tr("Δ against the parent run's score (%1)").arg(qs(n.parent));
  }
  return QObject::tr("Δ against the base recorded in summary.json");
}

QColor verdict_color(const std::string& verdict) {
  const char* hex = verdict_tone_hex(verdict_tone(verdict));
  return *hex ? QColor(hex) : QColor();
}

QString short_name(const std::string& name) {
  const std::string id = run_short_id(name);
  return qs(id);
}

QString sig_cell_tip(const LineageNode& n) {
  return qs(sig_chip_tip(n.sig, n.sig_dev, n.sig_eval));
}

QString slot_cell_text(const LineageNode& n) {
  if (!n.slot.known) return QStringLiteral("–");
  QString t = n.slot.index ? QString::number(*n.slot.index) : QStringLiteral("?");
  switch (slot_compare(n)) {
    case SlotCompare::Mismatch: return t + QStringLiteral(" ⚠");
    case SlotCompare::Rebased: return t + QObject::tr(" rebased");
    default: break;
  }
  return t;
}

QString slot_cell_tip(const LineageNode& n) {
  QString tip = qs(slot_tip(n.slot));
  switch (slot_compare(n)) {
    case SlotCompare::Mismatch:
      tip += "\n" + QObject::tr("Its base came from another or an unknown slot and was not rebased: "
                                "a small delta can be the render-state offset, not the change.");
      break;
    case SlotCompare::Rebased:
      tip += "\n" + QObject::tr("Compared against a re-render of the base on this slot (%1).").arg(qs(n.base_rebased));
      break;
    default: break;
  }
  return tip;
}

QString seeds_tip(const LineageNode& n) {
  switch (seed_class(n)) {
    case SeedClass::Standard: return QObject::tr("Scored on the standard seeds 101 and 202");
    case SeedClass::Other:
      return QObject::tr("Scored on other seeds (%1): not comparable 1:1 with 101/202 runs")
          .arg(qs(seeds_text(n)));
    case SeedClass::Unknown: break;
  }
  return QObject::tr("No workflow_defaults.seeds in the run's config");
}

}  // namespace

// ---------------------------------------------------------------------------
// LineageView
// ---------------------------------------------------------------------------

LineageView::LineageView(QWidget* parent) : QWidget(parent) {
  setObjectName("researchLineageView");
  auto* v = new QVBoxLayout(this);
  v->setContentsMargins(0, 4, 0, 0);
  summary_ = new QLabel(tr("Loading lineage…"), this);
  summary_->setWordWrap(true);
  summary_->setStyleSheet("color: #8f9bb3;");
  v->addWidget(summary_);
  tree_ = new QTreeWidget(this);
  tree_->setObjectName("researchLineageTree");
  tree_->setColumnCount(6);
  tree_->setHeaderLabels(
      {tr("Run"), tr("Change"), tr("DEV (Δ base)"), tr("EVAL (Δ base)"), tr("Verdict"), tr("Noise")});
  tree_->setUniformRowHeights(true);
  tree_->setAlternatingRowColors(false);
  tree_->setExpandsOnDoubleClick(true);
  tree_->header()->setSectionResizeMode(QHeaderView::Interactive);
  tree_->header()->setStretchLastSection(false);
  tree_->header()->setSectionResizeMode(1, QHeaderView::Stretch);
  tree_->setColumnWidth(0, 230);
  tree_->setColumnWidth(2, 120);
  tree_->setColumnWidth(3, 120);
  tree_->setColumnWidth(4, 90);
  tree_->setColumnWidth(5, 60);
  // Shown right after the run name, so a narrow pane does not cut it off.
  tree_->header()->moveSection(5, 1);
  tree_->headerItem()->setToolTip(5, tr("Is the delta outside the noise floor? real / noise / mixed "
                                        "(significance.json). Deltas inside the floor are not coloured."));
  v->addWidget(tree_, 1);
  auto* legend = new QLabel(this);
  QStringList parts;
  for (const char* verdict : {"locked", "keep", "candidate", "drop", "pending", "superseded", "invalid"}) {
    parts << QStringLiteral("<span style='color:%1'>■</span> %2")
                 .arg(QString::fromLatin1(verdict_tone_hex(verdict_tone(verdict))), QString::fromLatin1(verdict));
  }
  legend->setText(parts.join("&nbsp;&nbsp;") + tr("&nbsp;&nbsp;· <i>italic</i> = base taken from the journal"));
  legend->setWordWrap(true);
  legend->setStyleSheet("color: #8f9bb3; font-size: 11px;");
  v->addWidget(legend);
  connect(tree_, &QTreeWidget::itemClicked, this, [this](QTreeWidgetItem* item, int) {
    if (item) emit run_activated(item->data(0, kRoleName).toString());
  });
}

void LineageView::set_error(const QString& text) {
  summary_->setText(text);
  summary_->setStyleSheet("color: #eb3b5a;");
}

void LineageView::set_nodes(const std::vector<LineageNode>& nodes) {
  nodes_ = nodes;
  const QString selected = tree_->currentItem() ? tree_->currentItem()->data(0, kRoleName).toString()
                                                : QString();
  tree_->clear();
  std::vector<QTreeWidgetItem*> items(nodes_.size(), nullptr);
  int roots = 0;
  int via_journal = 0;
  for (const auto& row : lineage_order(nodes_)) {
    const LineageNode& n = nodes_[row.node];
    QTreeWidgetItem* parent_item = nullptr;
    if (row.depth > 0) {
      for (size_t i = 0; i < nodes_.size(); ++i) {
        if (nodes_[i].name == n.parent) {
          parent_item = items[i];
          break;
        }
      }
    }
    auto* item = parent_item ? new QTreeWidgetItem(parent_item) : new QTreeWidgetItem(tree_);
    items[row.node] = item;
    if (!parent_item) ++roots;
    if (n.parent_via == "journal") ++via_journal;
    item->setData(0, kRoleName, qs(n.name));
    QString label = short_name(n.name);
    if (row.children > 0) label += QStringLiteral("  (%1)").arg(row.children);
    item->setText(0, label);
    QString tip = qs(n.name);
    if (!n.parent.empty()) {
      tip += "\n" + (n.parent_via == "journal"
                         ? tr("parent %1 (from the journal's Base cell “%2”)").arg(qs(n.parent), qs(n.base_label))
                         : tr("parent %1 (recorded base)").arg(qs(n.parent)));
    } else if (!n.base_label.empty()) {
      tip += "\n" + tr("base “%1” is not a run in this root").arg(qs(n.base_label));
    }
    item->setToolTip(0, tip);
    if (n.parent_via == "journal") {
      QFont f = item->font(0);
      f.setItalic(true);
      item->setFont(0, f);
    }
    QString change = qs(n.change).simplified();
    item->setText(1, change);
    item->setToolTip(1, qs(n.change));
    item->setText(2, split_text(n.dev));
    item->setToolTip(2, delta_tip(n.dev, n));
    item->setText(3, split_text(n.eval));
    item->setToolTip(3, delta_tip(n.eval, n));
    // A delta inside the noise floor is not a win or a loss: it keeps the default colour.
    const QColor dc = tone_color(noise_aware_tone(n.dev.delta, n.sig_dev));
    const QColor ec = tone_color(noise_aware_tone(n.eval.delta, n.sig_eval));
    if (dc.isValid()) item->setForeground(2, dc);
    if (ec.isValid()) item->setForeground(3, ec);
    item->setText(5, qs(sig_chip_text(n.sig)));
    item->setToolTip(5, sig_cell_tip(n));
    item->setTextAlignment(5, Qt::AlignCenter);
    if (*sig_chip_hex(n.sig)) item->setForeground(5, QColor(sig_chip_hex(n.sig)));
    if (slot_compare(n) == SlotCompare::Mismatch) {
      item->setToolTip(0, item->toolTip(0) + "\n⚠ " + slot_cell_tip(n));
    } else if (n.slot.known) {
      item->setToolTip(0, item->toolTip(0) + "\n" + slot_cell_tip(n));
    }
    item->setText(4, n.verdict.empty() ? QString() : qs(n.verdict));
    if (!n.verdict.empty()) {
      item->setToolTip(4, tr("%1 · row %2 in %3").arg(qs(n.verdict_text), qs(n.row_id), qs(n.journal)));
    }
    const QColor vc = verdict_color(n.verdict);
    if (vc.isValid()) {
      item->setForeground(4, vc);
      QFont f = item->font(4);
      f.setBold(true);
      item->setFont(4, f);
      QColor bg = vc;
      bg.setAlpha(38);
      for (int c = 0; c < tree_->columnCount(); ++c) item->setBackground(c, bg);
    }
    if (seed_class(n) == SeedClass::Other) {
      item->setText(0, label + QStringLiteral("  ·  seeds ") + qs(seeds_text(n)));
    }
  }
  tree_->expandAll();
  summary_->setStyleSheet("color: #8f9bb3;");
  summary_->setText(nodes_.empty() ? tr("No runs.")
                                   : tr("%1 runs in %2 trees · %3 links resolved through the journal")
                                         .arg(nodes_.size())
                                         .arg(roots)
                                         .arg(via_journal));
  if (!selected.isEmpty()) mark_selected(selected);
}

QTreeWidgetItem* LineageView::item_for(const QString& run) const {
  for (QTreeWidgetItemIterator it(tree_); *it; ++it) {
    if ((*it)->data(0, kRoleName).toString() == run) return *it;
  }
  return nullptr;
}

void LineageView::mark_selected(const QString& run) {
  QTreeWidgetItem* item = item_for(run);
  if (!item) return;
  QSignalBlocker b(tree_);
  tree_->setCurrentItem(item);
  tree_->scrollToItem(item);
}

// ---------------------------------------------------------------------------
// LeaderboardView
// ---------------------------------------------------------------------------

LeaderboardView::LeaderboardView(QWidget* parent) : QWidget(parent) {
  setObjectName("researchLeaderboard");
  auto* v = new QVBoxLayout(this);
  v->setContentsMargins(0, 4, 0, 0);
  auto* filters = new QHBoxLayout();
  text_ = new QLineEdit(this);
  text_->setPlaceholderText(tr("Filter runs…"));
  text_->setClearButtonEnabled(true);
  agent_ = new QComboBox(this);
  agent_->setObjectName("researchBoardAgent");
  verdict_ = new QComboBox(this);
  verdict_->setObjectName("researchBoardVerdict");
  seeds_ = new QComboBox(this);
  seeds_->setObjectName("researchBoardSeeds");
  seeds_->addItem(tr("Any seeds"), 0);
  seeds_->addItem(tr("Only 101/202"), 1);
  seeds_->addItem(tr("Other seeds"), 2);
  seeds_->setToolTip(tr("Runs scored on seeds other than 101/202 are not comparable 1:1"));
  sig_ = new QComboBox(this);
  sig_->setObjectName("researchBoardSig");
  sig_->addItem(tr("Any noise label"), QString());
  for (const auto& choice : sig_filter_choices()) {
    sig_->addItem(choice == "(none)" ? tr("(not analysed)") : qs(choice), qs(choice));
  }
  sig_->setToolTip(tr("real = the delta clears the noise floor · noise = inside it · mixed = one split of each"));
  filters->addWidget(text_, 1);
  filters->addWidget(agent_);
  filters->addWidget(verdict_);
  filters->addWidget(seeds_);
  filters->addWidget(sig_);
  v->addLayout(filters);

  table_ = new QTableWidget(this);
  table_->setObjectName("researchLeaderboardTable");
  table_->setColumnCount(static_cast<int>(BoardColumn::Count));
  QStringList headers;
  for (int c = 0; c < static_cast<int>(BoardColumn::Count); ++c) {
    headers << tr(board_column_label(static_cast<BoardColumn>(c)));
  }
  table_->setHorizontalHeaderLabels(headers);
  table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  table_->setSelectionMode(QAbstractItemView::SingleSelection);
  table_->verticalHeader()->setDefaultSectionSize(22);
  table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  // Shown right after the run name, so the verdict on the numbers is not scrolled away.
  // The logical columns (BoardColumn) keep their numbers.
  table_->horizontalHeader()->moveSection(static_cast<int>(BoardColumn::Sig), 1);
  table_->horizontalHeader()->moveSection(static_cast<int>(BoardColumn::Slot), 2);
  table_->horizontalHeader()->setSortIndicatorShown(true);
  table_->horizontalHeader()->setSectionsClickable(true);
  v->addWidget(table_, 1);
  count_ = new QLabel(this);
  count_->setStyleSheet("color: #8f9bb3;");
  v->addWidget(count_);

  connect(table_->horizontalHeader(), &QHeaderView::sectionClicked, this, [this](int section) {
    const auto col = static_cast<BoardColumn>(section);
    const bool numeric = col == BoardColumn::Dev || col == BoardColumn::Eval || col == BoardColumn::DevDelta ||
                         col == BoardColumn::EvalDelta;
    sort_by(col, col == sort_column_ ? !sort_ascending_ : !numeric);
  });
  connect(table_, &QTableWidget::cellClicked, this, [this](int row, int) {
    if (auto* item = table_->item(row, 0)) emit run_activated(item->data(kRoleName).toString());
  });
  auto refilter = [this]() {
    if (updating_) return;
    filter_.text = text_->text().trimmed().toStdString();
    filter_.agent = agent_->currentData().toString().toStdString();
    filter_.verdict = verdict_->currentData().toString().toStdString();
    const int s = seeds_->currentData().toInt();
    filter_.seeds = s == 1   ? LeaderboardFilter::Seeds::StandardOnly
                    : s == 2 ? LeaderboardFilter::Seeds::OtherOnly
                             : LeaderboardFilter::Seeds::Any;
    filter_.sig = sig_->currentData().toString().toStdString();
    rebuild();
  };
  connect(text_, &QLineEdit::textChanged, this, refilter);
  connect(agent_, &QComboBox::currentIndexChanged, this, refilter);
  connect(verdict_, &QComboBox::currentIndexChanged, this, refilter);
  connect(seeds_, &QComboBox::currentIndexChanged, this, refilter);
  connect(sig_, &QComboBox::currentIndexChanged, this, refilter);
  rebuild_choices();
}

void LeaderboardView::rebuild_choices() {
  updating_ = true;
  agent_->clear();
  agent_->addItem(tr("All agents"), QString());
  for (const auto& a : lineage_agents(nodes_)) {
    agent_->addItem(a == "(other)" ? tr("(no agent)") : qs(a), qs(a));
  }
  agent_->setCurrentIndex(std::max(0, agent_->findData(qs(filter_.agent))));
  verdict_->clear();
  verdict_->addItem(tr("Any verdict"), QString());
  for (const auto& v : lineage_verdicts(nodes_)) {
    verdict_->addItem(v == "(none)" ? tr("(not in a journal)") : qs(v), qs(v));
  }
  verdict_->setCurrentIndex(std::max(0, verdict_->findData(qs(filter_.verdict))));
  const int s = filter_.seeds == LeaderboardFilter::Seeds::StandardOnly ? 1
                : filter_.seeds == LeaderboardFilter::Seeds::OtherOnly  ? 2
                                                                         : 0;
  seeds_->setCurrentIndex(seeds_->findData(s));
  sig_->setCurrentIndex(std::max(0, sig_->findData(qs(filter_.sig))));
  text_->setText(qs(filter_.text));
  updating_ = false;
}

void LeaderboardView::set_nodes(const std::vector<LineageNode>& nodes) {
  nodes_ = nodes;
  rebuild_choices();
  rebuild();
}

void LeaderboardView::set_filter(const LeaderboardFilter& filter) {
  filter_ = filter;
  rebuild_choices();
  rebuild();
}

void LeaderboardView::sort_by(BoardColumn column, bool ascending) {
  sort_column_ = column;
  sort_ascending_ = ascending;
  rebuild();
}

void LeaderboardView::rebuild() {
  visible_ = leaderboard(nodes_, filter_);
  sort_leaderboard(visible_, sort_column_, sort_ascending_);
  table_->horizontalHeader()->setSortIndicator(static_cast<int>(sort_column_),
                                               sort_ascending_ ? Qt::AscendingOrder : Qt::DescendingOrder);
  table_->setRowCount(static_cast<int>(visible_.size()));
  for (int i = 0; i < static_cast<int>(visible_.size()); ++i) {
    const auto& n = visible_[i];
    auto set = [&](BoardColumn col, const QString& text, const QString& tip = QString()) {
      auto* item = new QTableWidgetItem(text);
      if (!tip.isEmpty()) item->setToolTip(tip);
      if (col != BoardColumn::Run) item->setTextAlignment(Qt::AlignCenter);
      table_->setItem(i, static_cast<int>(col), item);
      return item;
    };
    auto* name = set(BoardColumn::Run, short_name(n.name), qs(n.name) + "\n" + qs(n.change));
    name->setData(kRoleName, qs(n.name));
    set(BoardColumn::Agent, qs(lineage_agent(n)));
    set(BoardColumn::Dev, n.dev.present ? qs(format_score(n.dev.value)) : QStringLiteral("—"));
    auto* dd = set(BoardColumn::DevDelta, delta_text(n.dev), delta_tip(n.dev, n));
    set(BoardColumn::Eval, n.eval.present ? qs(format_score(n.eval.value)) : QStringLiteral("—"));
    auto* ed = set(BoardColumn::EvalDelta, delta_text(n.eval), delta_tip(n.eval, n));
    // Deltas inside the noise floor are not coloured as wins or losses.
    const QColor dc = tone_color(noise_aware_tone(n.dev.present ? n.dev.delta : std::nullopt, n.sig_dev));
    const QColor ec = tone_color(noise_aware_tone(n.eval.present ? n.eval.delta : std::nullopt, n.sig_eval));
    if (dc.isValid()) dd->setForeground(dc);
    if (ec.isValid()) ed->setForeground(ec);
    if (n.sig_dev == SigLabel::Noise && n.dev.delta) dd->setToolTip(dd->toolTip() + "\n" + tr("Within noise: not coloured."));
    if (n.sig_eval == SigLabel::Noise && n.eval.delta) ed->setToolTip(ed->toolTip() + "\n" + tr("Within noise: not coloured."));
    auto* sig = set(BoardColumn::Sig, qs(sig_chip_text(n.sig)), sig_cell_tip(n));
    if (*sig_chip_hex(n.sig)) {
      sig->setForeground(QColor(sig_chip_hex(n.sig)));
      QFont f = sig->font();
      f.setBold(true);
      sig->setFont(f);
    }
    auto* slot = set(BoardColumn::Slot, slot_cell_text(n), slot_cell_tip(n));
    if (slot_compare(n) == SlotCompare::Mismatch) slot->setForeground(QColor("#f39c12"));
    else if (!n.slot.known) slot->setForeground(QColor("#8f9bb3"));
    auto* seeds = set(BoardColumn::Seeds, qs(seeds_text(n)), seeds_tip(n));
    if (seed_class(n) == SeedClass::Other) {
      seeds->setForeground(QColor("#f39c12"));
      QFont f = seeds->font();
      f.setBold(true);
      seeds->setFont(f);
    } else if (seed_class(n) == SeedClass::Unknown) {
      seeds->setForeground(QColor("#8f9bb3"));
    }
    auto* verdict = set(BoardColumn::Verdict, qs(n.verdict),
                        n.verdict.empty() ? QString() : qs(n.verdict_text + "  (" + n.row_id + ")"));
    const QColor vc = verdict_color(n.verdict);
    if (vc.isValid()) {
      verdict->setForeground(vc);
      QColor bg = vc;
      bg.setAlpha(38);
      for (int c = 0; c < static_cast<int>(BoardColumn::Count); ++c) table_->item(i, c)->setBackground(bg);
    }
  }
  int other = 0;
  for (const auto& n : visible_) other += seed_class(n) == SeedClass::Other ? 1 : 0;
  QString text = visible_.size() == nodes_.size()
                     ? tr("%n run(s)", nullptr, static_cast<int>(nodes_.size()))
                     : tr("%1 of %2 runs").arg(visible_.size()).arg(nodes_.size());
  if (other > 0) text += tr(" · %n on other seeds (amber)", nullptr, other);
  count_->setText(text);
}

// ---------------------------------------------------------------------------
// QueueWatcher
// ---------------------------------------------------------------------------

QueueWatcher::QueueWatcher(ResearchClient* client, QWidget* parent) : QWidget(parent), client_(client) {
  setObjectName("researchQueueWatcher");
  auto* v = new QVBoxLayout(this);
  v->setContentsMargins(0, 4, 0, 0);
  auto make_row = [this, v](const QString& title, QLabel*& value) {
    auto* h = new QHBoxLayout();
    auto* t = new QLabel(title, this);
    QFont f = t->font();
    f.setBold(true);
    t->setFont(f);
    t->setMinimumWidth(90);
    h->addWidget(t);
    value = new QLabel(tr("…"), this);
    value->setWordWrap(true);
    value->setTextInteractionFlags(Qt::TextSelectableByMouse);
    h->addWidget(value, 1);
    v->addLayout(h);
  };
  make_row(tr("GPU slots"), gpu_);
  // One line per slot of the pool, filled from GET /research/gpu-lock.
  slots_layout_ = new QVBoxLayout();
  slots_layout_->setContentsMargins(96, 0, 0, 2);
  slots_layout_->setSpacing(1);
  v->addLayout(slots_layout_);
  make_row(tr("ComfyUI"), comfy_);
  make_row(tr("Launcher"), launcher_);
  jobs_ = new QTableWidget(this);
  jobs_->setObjectName("researchQueueJobs");
  jobs_->setColumnCount(5);
  jobs_->setHorizontalHeaderLabels({tr("Run"), tr("Status"), tr("Elapsed"), tr("Result"), tr("Slot")});
  jobs_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  jobs_->setSelectionBehavior(QAbstractItemView::SelectRows);
  jobs_->setSelectionMode(QAbstractItemView::SingleSelection);
  jobs_->verticalHeader()->hide();
  jobs_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  jobs_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  v->addWidget(jobs_, 1);
  auto* bottom = new QHBoxLayout();
  auto* hint = new QLabel(tr("Refreshes every 2 s while this view is open."), this);
  hint->setStyleSheet("color: #8f9bb3; font-size: 11px;");
  bottom->addWidget(hint, 1);
  cancel_ = new QPushButton(tr("Cancel job"), this);
  cancel_->setObjectName("researchQueueCancel");
  cancel_->setEnabled(false);
  bottom->addWidget(cancel_);
  v->addLayout(bottom);

  timer_ = new QTimer(this);
  timer_->setInterval(kPollMs);
  connect(timer_, &QTimer::timeout, this, &QueueWatcher::poll);
  connect(cancel_, &QPushButton::clicked, this, &QueueWatcher::cancel_selected);
  connect(jobs_, &QTableWidget::itemSelectionChanged, this, &QueueWatcher::update_cancel);
  connect(jobs_, &QTableWidget::cellDoubleClicked, this, [this](int row, int) {
    if (row >= 0 && row < static_cast<int>(jobs_data_.size())) emit run_activated(qs(jobs_data_[row].name));
  });
}

bool QueueWatcher::is_polling() const { return timer_->isActive(); }
int QueueWatcher::poll_interval_ms() const { return timer_->interval(); }
QString QueueWatcher::comfy_text() const { return comfy_->text(); }
QString QueueWatcher::gpu_text() const { return gpu_->text(); }

QStringList QueueWatcher::slot_texts() const {
  QStringList out;
  for (const auto& s : slots_) out << qs(s.text);
  return out;
}

void QueueWatcher::refresh_slots() {
  if (!lock_replied_) return;  // nothing to say before the first lock reply
  slots_ = lock_known_ ? slot_statuses(lock_state_, jobs_data_) : std::vector<SlotStatus>{};
  const bool pool = lock_known_ && !lock_state_.pool.empty();
  if (!lock_known_) {
    gpu_->setText(tr("unknown (%1)").arg(lock_error_));
    gpu_->setStyleSheet("color: #8f9bb3;");
  } else if (pool) {
    gpu_->setText(qs(slot_summary_text(slots_, jobs_data_)));
    gpu_->setStyleSheet("");
  } else if (lock_state_.lock == "held") {  // a server that reports one lock only
    gpu_->setText(tr("held — a render or score is using the GPU"));
    gpu_->setStyleSheet("color: #f39c12; font-weight: bold;");
  } else {
    gpu_->setText(tr("free"));
    gpu_->setStyleSheet("color: #26a65b;");
  }
  const size_t want = pool ? slots_.size() : 0;
  while (slot_labels_.size() > want) {
    slot_labels_.back()->deleteLater();
    slot_labels_.pop_back();
  }
  while (slot_labels_.size() < want) {
    auto* l = new QLabel(this);
    l->setObjectName("researchQueueSlot");
    l->setTextFormat(Qt::RichText);
    l->setWordWrap(true);
    slots_layout_->addWidget(l);
    slot_labels_.push_back(l);
  }
  for (size_t i = 0; i < want; ++i) {
    const SlotStatus& st = slots_[i];
    const char* hex = st.tone == SlotTone::Free   ? "#26a65b"
                      : st.tone == SlotTone::Job  ? "#3d8fe0"
                      : st.tone == SlotTone::Held ? "#f39c12"
                                                  : "#8f9bb3";
    slot_labels_[i]->setText(
        QStringLiteral("<span style='color:%1'>●</span> %2").arg(QString::fromLatin1(hex), qs(st.text).toHtmlEscaped()));
    slot_labels_[i]->setToolTip(qs(slot_tip(st.slot)) +
                                (st.job.empty() ? QString() : "\n" + qs(st.job) + " — " + qs(st.job_status)));
  }
}

void QueueWatcher::showEvent(QShowEvent* event) {
  QWidget::showEvent(event);
  poll();
  timer_->start();
}

void QueueWatcher::hideEvent(QHideEvent* event) {
  QWidget::hideEvent(event);
  timer_->stop();
}

void QueueWatcher::poll() {
  if (!client_) return;
  // Never stack requests on a slow server, but do not wait for ever either: a round
  // still open after the client's transfer timeout (plus two ticks) is abandoned.
  const int max_skips = client_->transfer_timeout_ms() / std::max(1, timer_->interval()) + 2;
  const int gen = gate_.begin(3, max_skips);
  if (gen < 0) return;
  auto done = [this, gen]() {
    if (gate_.finish(gen)) emit polled();
  };
  auto stale = [this, gen]() { return gen != gate_.generation; };
  client_->get("/research/runs/jobs", this, [this, done, stale](const HttpResult& r) {
    if (stale()) return;
    std::vector<LaunchJob> jobs;
    if (r.ok && parse_jobs_json(r.body_str(), jobs)) {
      set_jobs(jobs);
    } else {
      launcher_->setText(tr("job list unavailable: %1").arg(r.ok ? tr("unreadable reply") : r.error));
      launcher_->setStyleSheet("color: #eb3b5a;");
    }
    done();
  });
  client_->get("/research/comfy/queue", this, [this, done, stale](const HttpResult& r) {
    if (stale()) return;
    if (r.ok) {
      ComfyQueue q;
      if (parse_comfy_queue_json(r.body_str(), q)) {
        comfy_->setText(qs(comfy_queue_text(q)));
        comfy_->setStyleSheet(q.running > 0 ? "color: #26a65b;" : "");
        QStringList tip;
        for (const auto& it : q.items) {
          tip << QStringLiteral("%1 %2%3 · %4 nodes")
                     .arg(qs(it.state), qs(it.prompt_id),
                          it.number ? QStringLiteral(" #%1").arg(*it.number) : QString(),
                          QString::number(it.nodes));
        }
        comfy_->setToolTip(tip.join("\n"));
      } else {
        comfy_->setText(tr("unreadable queue reply"));
      }
    } else if (r.status == 503) {
      comfy_->setText(tr("not answering (is ComfyUI running?)"));
      comfy_->setStyleSheet("color: #eb3b5a;");
      comfy_->setToolTip(qs(server_error_message(r.body_str())));
    } else {
      comfy_->setText(tr("queue unavailable: %1").arg(r.error));
      comfy_->setStyleSheet("color: #8f9bb3;");
    }
    done();
  });
  client_->get("/research/gpu-lock", this, [this, done, stale](const HttpResult& r) {
    if (stale()) return;
    lock_replied_ = true;
    lock_known_ = r.ok && parse_gpu_lock_state_json(r.body_str(), lock_state_);
    lock_error_ = r.ok ? tr("unreadable reply") : r.error;
    refresh_slots();
    done();
  });
}

void QueueWatcher::set_jobs(const std::vector<LaunchJob>& jobs) {
  QString keep;
  if (auto* item = jobs_->currentItem(); item && item->row() < static_cast<int>(jobs_data_.size())) {
    keep = qs(jobs_data_[item->row()].id);
  }
  jobs_data_ = jobs;
  int active = 0;
  for (const auto& j : jobs) active += job_is_terminal(j.status) ? 0 : 1;
  launcher_->setStyleSheet("");
  launcher_->setText(jobs.empty() ? tr("no jobs this session")
                                  : tr("%1 active, %2 total").arg(active).arg(jobs.size()));
  const qint64 now = QDateTime::currentSecsSinceEpoch();
  QSignalBlocker b(jobs_);
  jobs_->setRowCount(static_cast<int>(jobs.size()));
  int select = -1;
  for (int i = 0; i < static_cast<int>(jobs.size()); ++i) {
    const auto& j = jobs[i];
    auto* name = new QTableWidgetItem(qs(j.name));
    name->setToolTip(qs(j.id));
    jobs_->setItem(i, 0, name);
    QString status = qs(j.status);
    if (j.status == "waiting_gpu") status = tr("waiting for GPU");
    auto* st = new QTableWidgetItem(status);
    if (j.status == "failed") st->setForeground(QColor("#eb3b5a"));
    else if (j.status == "done") st->setForeground(QColor("#26a65b"));
    else if (j.status == "running" || j.status == "scoring") st->setForeground(QColor("#3d8fe0"));
    else if (j.status == "cancelled") st->setForeground(QColor("#8f9bb3"));
    jobs_->setItem(i, 1, st);
    QString elapsed = QStringLiteral("—");
    if (j.started) {
      const qint64 secs = std::max<qint64>(0, (j.ended ? *j.ended : now) - *j.started);
      elapsed = QStringLiteral("%1:%2").arg(secs / 60).arg(secs % 60, 2, 10, QLatin1Char('0'));
    }
    jobs_->setItem(i, 2, new QTableWidgetItem(elapsed));
    QString result;
    if (j.has_result && j.result_dev.value) {
      result = tr("DEV %1").arg(qs(format_score(*j.result_dev.value)));
      if (j.result_dev.delta) result += " (" + qs(format_delta(*j.result_dev.delta)) + ")";
    }
    jobs_->setItem(i, 3, new QTableWidgetItem(result));
    QString slot = QStringLiteral("–");
    if (j.slot.known) slot = j.slot.index ? QString::number(*j.slot.index) : QStringLiteral("?");
    auto* slot_item = new QTableWidgetItem(slot);
    slot_item->setTextAlignment(Qt::AlignCenter);
    slot_item->setToolTip(j.slot.known ? qs(slot_tip(j.slot))
                                       : tr("No slot yet: the job takes the first free one."));
    if (!j.slot.known) slot_item->setForeground(QColor("#8f9bb3"));
    jobs_->setItem(i, 4, slot_item);
    QStringList flags;
    if (j.rebase) flags << tr("rebase");
    if (j.extra) flags << tr("extra diagnostics");
    if (!flags.isEmpty()) name->setToolTip(qs(j.id) + "\n" + flags.join(" · "));
    if (!keep.isEmpty() && qs(j.id) == keep) select = i;
  }
  if (select >= 0) jobs_->selectRow(select);
  update_cancel();
  refresh_slots();  // a slot's row names the job that holds it
}

void QueueWatcher::update_cancel() {
  const auto* item = jobs_->currentItem();
  const bool selected = item && jobs_->selectionModel()->hasSelection();
  const int row = selected ? item->row() : -1;
  cancel_->setEnabled(row >= 0 && row < static_cast<int>(jobs_data_.size()) &&
                      !job_is_terminal(jobs_data_[row].status));
}

void QueueWatcher::cancel_selected() {
  const auto* item = jobs_->currentItem();
  if (!client_ || !item) return;
  const int row = item->row();
  if (row < 0 || row >= static_cast<int>(jobs_data_.size())) return;
  const LaunchJob job = jobs_data_[row];
  if (job_is_terminal(job.status)) return;
  cancel_->setEnabled(false);
  client_->post("/research/runs/jobs/" + qs(url_encode_component(job.id)) + "/cancel", "{}", this,
                [this, id = job.id](const HttpResult& r) {
                  if (!r.ok) {
                    launcher_->setText(tr("cancel failed: %1").arg(qs(launch_error_text(r.status, r.body_str()))));
                    launcher_->setStyleSheet("color: #eb3b5a;");
                    update_cancel();
                    return;
                  }
                  emit job_cancelled(qs(id));
                  poll();
                });
}

}  // namespace rp::dashboard::research
