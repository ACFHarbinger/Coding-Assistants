// ca-overview: the React Work -> Dashboard view (overview, timeline, activity) over CA control.

#include "ca_overview_screen.hpp"

#include <algorithm>

#include <QDateTime>
#include <QFont>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QScrollArea>
#include <QSplitter>
#include <QVBoxLayout>

#include "screens/ca_overview/ca_api_transport.hpp"
#include "screens/ca_overview/ca_tone.hpp"
#include "screens/ca_overview/ca_widgets.hpp"

namespace rp::dashboard::ca_overview_ops {

struct CaOverviewWidget::Batch {
  int remaining = 0;
  bool failed = false;
  std::string error;
  std::vector<AgentRow> agents;
  std::vector<MetricRow> metrics;
  std::vector<TaskRow> tasks;
  SendCounts sends;
  int64_t pending_wakes = -1;
};

CaOverviewWidget::CaOverviewWidget(QWidget* parent, CaTransport* transport) : QWidget(parent) {
  if (transport) {
    transport_ = transport;
  } else {
    own_transport_ = std::make_unique<ApiTransport>(this);
    transport_ = own_transport_.get();
  }
  now_ = [] { return static_cast<int64_t>(QDateTime::currentSecsSinceEpoch()); };
  build_ui();
}

CaOverviewWidget::~CaOverviewWidget() = default;

void CaOverviewWidget::set_api(rp::dashboard::ApiClient* api) {
  if (own_transport_) own_transport_->use(api);
}

// ---------------------------------------------------------------------------- layout

void CaOverviewWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);

  auto* header = new QHBoxLayout();
  auto* title_col = new QVBoxLayout();
  title_col->addWidget(card_title(this, QStringLiteral("Work dashboard")));
  title_col->addWidget(muted_label(this, QStringLiteral(
      "Local cumulative usage from CA control. Token counts are whitespace estimates.")));
  header->addLayout(title_col, 1);
  updated_label_ = muted_label(this, QString());
  updated_label_->setObjectName("caOverviewUpdated");
  updated_label_->setWordWrap(false);
  header->addWidget(updated_label_);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn_->setObjectName("caOverviewRefresh");
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  header->addWidget(refresh_btn_);
  layout->addLayout(header);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { refresh(); });
  layout->addWidget(status_strip_);

  error_label_ = new QLabel(this);
  error_label_->setObjectName("caOverviewError");
  error_label_->setWordWrap(true);
  error_label_->hide();
  layout->addWidget(error_label_);

  tabs_ = new QTabWidget(this);
  tabs_->setObjectName("caOverviewTabs");
  tabs_->addTab(build_overview_tab(), QStringLiteral("Overview"));
  tabs_->addTab(build_timeline_tab(), QStringLiteral("Task timeline"));
  tabs_->addTab(build_activity_tab(), QStringLiteral("Activity"));
  connect(tabs_, &QTabWidget::currentChanged, this, [this](int index) {
    if (index == 2 && !activity_loaded_) refresh_activity();
  });
  layout->addWidget(tabs_, 1);
}

QWidget* CaOverviewWidget::build_overview_tab() {
  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto* page = new QWidget(scroll);
  auto* layout = new QVBoxLayout(page);

  auto* kpi_row = new QHBoxLayout();
  for (int i = 0; i < 4; ++i) {
    auto* card = new QFrame(page);
    card->setObjectName("statCard");
    card->setFrameShape(QFrame::StyledPanel);
    auto* card_layout = new QVBoxLayout(card);
    auto* title = new QLabel(card);
    title->setObjectName("statCaption");
    auto* value = new QLabel(QStringLiteral("-"), card);
    value->setObjectName("statValue");
    QFont f = value->font();
    f.setBold(true);
    f.setPointSizeF(f.pointSizeF() * 1.6);
    value->setFont(f);
    auto* caption = new QLabel(card);
    caption->setObjectName("statSub");
    caption->setWordWrap(true);
    card_layout->addWidget(title);
    card_layout->addWidget(value);
    card_layout->addWidget(caption);
    kpi_titles_.push_back(title);
    kpi_values_.push_back(value);
    kpi_captions_.push_back(caption);
    kpi_row->addWidget(card, 1);
  }
  layout->addLayout(kpi_row);

  auto* middle = new QHBoxLayout();
  QVBoxLayout* collab_layout = nullptr;
  auto* collab_card = make_card(page, QStringLiteral("Collaboration overview"), &collab_layout);
  collab_layout->addWidget(muted_label(collab_card, QStringLiteral(
      "Accepted tagged sends (tasks, wakes, goals) and the workflow tasks control lists.")));
  collab_table_ = make_table(collab_card, {QStringLiteral("Item"), QStringLiteral("Count")},
                             "caOverviewCollab");
  collab_table_->setMinimumHeight(170);
  collab_layout->addWidget(collab_table_);
  status_summary_ = muted_label(collab_card, QString());
  status_summary_->setObjectName("caOverviewStatusSummary");
  collab_layout->addWidget(status_summary_);
  middle->addWidget(collab_card, 2);

  QVBoxLayout* recent_layout = nullptr;
  auto* recent_card = make_card(page, QStringLiteral("Recent workflow tasks"), &recent_layout);
  recent_layout->addWidget(muted_label(recent_card, QStringLiteral(
      "The five most recently updated tasks. Double-click one to open its timeline.")));
  recent_table_ = make_table(recent_card, {QStringLiteral("Status"), QStringLiteral("Updated"),
                                           QStringLiteral("Title")},
                             "caOverviewRecent");
  recent_table_->setMinimumHeight(170);
  connect(recent_table_, &QTableWidget::cellDoubleClicked, this, [this](int row, int) {
    auto* item = recent_table_->item(row, 2);
    if (!item) return;
    select_tab("timeline");
    show_timeline(item->data(Qt::UserRole).toString().toStdString());
  });
  recent_layout->addWidget(recent_table_);
  middle->addWidget(recent_card, 3);
  layout->addLayout(middle);

  QVBoxLayout* roster_layout = nullptr;
  auto* roster_card = make_card(page, QStringLiteral("Agent roster"), &roster_layout);
  roster_layout->addWidget(muted_label(roster_card, QStringLiteral(
      "Every registered agent with its cumulative metrics. \"Team\" marks agents enrolled on "
      "the team.")));
  roster_table_ = make_table(roster_card,
                             {QStringLiteral("Agent"), QStringLiteral("Id"), QStringLiteral("Oversight"),
                              QStringLiteral("Team"), QStringLiteral("Provider calls"),
                              QStringLiteral("Lines"), QStringLiteral("Tokens (est.)"),
                              QStringLiteral("Cached"), QStringLiteral("Updated")},
                             "caOverviewRoster");
  roster_table_->setMinimumHeight(220);
  roster_layout->addWidget(roster_table_);
  layout->addWidget(roster_card, 1);

  scroll->setWidget(page);
  return scroll;
}

QWidget* CaOverviewWidget::build_timeline_tab() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* row = new QHBoxLayout();
  row->addWidget(new QLabel(QStringLiteral("Task:"), page));
  timeline_task_box_ = new QComboBox(page);
  timeline_task_box_->setObjectName("caOverviewTimelineTask");
  timeline_task_box_->setMinimumContentsLength(40);
  timeline_task_box_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  connect(timeline_task_box_, QOverload<int>::of(&QComboBox::activated), this, [this](int index) {
    const QString id = timeline_task_box_->itemData(index).toString();
    if (!id.isEmpty()) show_timeline(id.toStdString());
  });
  row->addWidget(timeline_task_box_, 1);
  auto* reload = new QPushButton(QStringLiteral("Load timeline"), page);
  reload->setObjectName("caOverviewTimelineLoad");
  connect(reload, &QPushButton::clicked, this, [this] {
    const QString id = timeline_task_box_->currentData().toString();
    if (!id.isEmpty()) show_timeline(id.toStdString());
  });
  row->addWidget(reload);
  layout->addLayout(row);

  timeline_header_ = new QLabel(QStringLiteral("Pick a task to see its events."), page);
  timeline_header_->setObjectName("caOverviewTimelineHeader");
  timeline_header_->setWordWrap(true);
  layout->addWidget(timeline_header_);

  auto* split = new QSplitter(Qt::Vertical, page);
  timeline_table_ = make_table(split,
                               {QStringLiteral("Time"), QStringLiteral("Event"), QStringLiteral("Step"),
                                QStringLiteral("Actor"), QStringLiteral("Target"),
                                QStringLiteral("Status"), QStringLiteral("Summary")},
                               "caOverviewTimelineTable");
  connect(timeline_table_, &QTableWidget::currentCellChanged, this, [this](int row, int, int, int) {
    if (row >= 0 && row < static_cast<int>(timeline_events_.size())) {
      timeline_detail_->setPlainText(qs(timeline_events_[static_cast<size_t>(row)].detail));
    }
  });
  timeline_detail_ = new QPlainTextEdit(split);
  timeline_detail_->setObjectName("caOverviewTimelineDetail");
  timeline_detail_->setReadOnly(true);
  timeline_detail_->setPlaceholderText(QStringLiteral("Select an event to read its detail."));
  split->addWidget(timeline_table_);
  split->addWidget(timeline_detail_);
  split->setStretchFactor(0, 3);
  split->setStretchFactor(1, 1);
  layout->addWidget(split, 1);
  return page;
}

QWidget* CaOverviewWidget::build_activity_tab() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* row = new QHBoxLayout();
  row->addWidget(new QLabel(QStringLiteral("Agent:"), page));
  activity_agent_box_ = new QComboBox(page);
  activity_agent_box_->setObjectName("caOverviewActivityAgent");
  activity_agent_box_->addItem(QStringLiteral("All agents"), QString());
  row->addWidget(activity_agent_box_);
  row->addWidget(new QLabel(QStringLiteral("Kind:"), page));
  activity_kind_box_ = new QComboBox(page);
  activity_kind_box_->setObjectName("caOverviewActivityKind");
  for (const auto& kind : activity_kinds()) activity_kind_box_->addItem(qs(kind), qs(kind));
  row->addWidget(activity_kind_box_);
  row->addWidget(new QLabel(QStringLiteral("Range:"), page));
  activity_range_box_ = new QComboBox(page);
  activity_range_box_->setObjectName("caOverviewActivityRange");
  for (const auto& [id, label] : activity_ranges()) activity_range_box_->addItem(qs(label), qs(id));
  row->addWidget(activity_range_box_);
  row->addStretch(1);
  auto* load = new QPushButton(QStringLiteral("Load activity"), page);
  load->setObjectName("caOverviewActivityLoad");
  connect(load, &QPushButton::clicked, this, [this] { refresh_activity(); });
  row->addWidget(load);
  layout->addLayout(row);
  for (QComboBox* box : {activity_agent_box_, activity_kind_box_, activity_range_box_}) {
    connect(box, QOverload<int>::of(&QComboBox::activated), this, [this](int) { refresh_activity(); });
  }

  activity_note_ = muted_label(page, QStringLiteral(
      "Tasks, work sessions and workspaces with the files they touched and the commands they "
      "ran (at most 100 items)."));
  activity_note_->setObjectName("caOverviewActivityNote");
  layout->addWidget(activity_note_);

  activity_tree_ = new QTreeWidget(page);
  activity_tree_->setObjectName("caOverviewActivityTree");
  activity_tree_->setColumnCount(7);
  activity_tree_->setHeaderLabels({QStringLiteral("Title"), QStringLiteral("Kind"),
                                   QStringLiteral("Status"), QStringLiteral("Agents"),
                                   QStringLiteral("Messages"), QStringLiteral("Captures"),
                                   QStringLiteral("Updated")});
  activity_tree_->setUniformRowHeights(true);
  // The title column (file paths and commands) takes the spare width; the others fit.
  activity_tree_->header()->setStretchLastSection(false);
  activity_tree_->header()->setSectionResizeMode(0, QHeaderView::Stretch);
  for (int col = 1; col < 7; ++col) {
    activity_tree_->header()->setSectionResizeMode(col, QHeaderView::ResizeToContents);
  }
  layout->addWidget(activity_tree_, 1);
  return page;
}

// ---------------------------------------------------------------------------- fetching

void CaOverviewWidget::show_error(const std::string& text) {
  error_label_->setText(qs(text));
  error_label_->setVisible(!text.empty());
  set_label_tone(error_label_, Tone::kError);
}

void CaOverviewWidget::refresh() {
  switch (tabs_->currentIndex()) {
    case 1: {
      const QString id = timeline_task_box_->currentData().toString();
      refresh_overview();  // keeps the task list fresh
      if (!id.isEmpty()) show_timeline(id.toStdString());
      break;
    }
    case 2:
      refresh_activity();
      break;
    default:
      refresh_overview();
  }
}

void CaOverviewWidget::refresh_overview() {
  auto batch = std::make_shared<Batch>();
  batch->remaining = 5;
  batch_ = batch;
  status_strip_->set_loading(QStringLiteral("Loading the work dashboard..."));

  auto finish = [this, batch](const char* what, const CaReply& reply,
                              const std::function<bool(const std::string&)>& parse) {
    if (batch != batch_) return;  // a newer refresh replaced this one
    if (!reply.ok()) {
      if (!batch->failed) batch->error = describe_failure(reply, what);
      batch->failed = true;
    } else if (!parse(reply.body)) {
      if (!batch->failed) batch->error = std::string(what) + " sent a reply this screen cannot read";
      batch->failed = true;
    }
    if (--batch->remaining > 0) return;
    status_strip_->clear();
    show_error(batch->failed ? batch->error : std::string());
    agents_ = batch->agents;
    tasks_ = batch->tasks;
    show_overview(build_overview(batch->agents, batch->metrics, batch->tasks, batch->sends,
                                 batch->pending_wakes));
    fill_task_box();
    fill_agent_box();
    updated_label_->setText(QStringLiteral("Updated %1").arg(
        QDateTime::currentDateTime().toString(QStringLiteral("HH:mm:ss"))));
  };

  // Each GET captures only `batch` (shared) and the widget (the transport drops replies
  // once the widget is gone).
  transport_->send("GET", "/ca/agents", {}, [finish, batch](const CaReply& r) {
    finish("Agents (/ca/agents)", r, [&](const std::string& b) { return parse_agents(b, batch->agents); });
  });
  transport_->send("GET", "/ca/metrics", {}, [finish, batch](const CaReply& r) {
    finish("Metrics (/ca/metrics)", r, [&](const std::string& b) { return parse_metrics(b, batch->metrics); });
  });
  transport_->send("GET", "/ca/tasks", {}, [finish, batch](const CaReply& r) {
    finish("Tasks (/ca/tasks)", r, [&](const std::string& b) { return parse_tasks(b, batch->tasks); });
  });
  transport_->send("GET", "/ca/messages/counts", {}, [finish, batch](const CaReply& r) {
    finish("Send counts (/ca/messages/counts)", r,
           [&](const std::string& b) { return parse_send_counts(b, batch->sends); });
  });
  transport_->send("GET", "/ca/wakes?pending_only=true", {}, [finish, batch](const CaReply& r) {
    finish("Pending wakes (/ca/wakes)", r, [&](const std::string& b) {
      batch->pending_wakes = count_array(b);
      return batch->pending_wakes >= 0;
    });
  });
}

void CaOverviewWidget::show_overview(const OverviewModel& model) {
  for (size_t i = 0; i < kpi_values_.size(); ++i) {
    if (i < model.kpis.size()) {
      kpi_titles_[i]->setText(qs(model.kpis[i].title));
      kpi_values_[i]->setText(qs(model.kpis[i].value));
      kpi_captions_[i]->setText(qs(model.kpis[i].caption));
    }
  }

  collab_table_->setRowCount(static_cast<int>(model.collaboration.size()));
  int row = 0;
  for (const auto& [label, count] : model.collaboration) {
    collab_table_->setItem(row, 0, cell(label));
    auto* value = num_cell(group_digits(count));
    if (label == "Pending wakes" && count > 0) set_item_tone(value, this, Tone::kWarn);
    collab_table_->setItem(row, 1, value);
    ++row;
  }
  fit_columns(collab_table_);
  // Tall enough for every count without a scroll bar (5 or 6 rows).
  collab_table_->setMinimumHeight(std::max(170, collab_table_->horizontalHeader()->sizeHint().height() +
                                                    collab_table_->verticalHeader()->length() +
                                                    2 * collab_table_->frameWidth() + 2));

  QStringList parts;
  for (const auto& [status, count] : model.task_statuses) {
    parts << QStringLiteral("%1 %2").arg(qs(group_digits(count)), qs(status));
  }
  status_summary_->setText(parts.isEmpty() ? QStringLiteral("No workflow tasks yet.")
                                           : QStringLiteral("Tasks by status: ") + parts.join(", "));

  recent_table_->setRowCount(static_cast<int>(model.recent_tasks.size()));
  row = 0;
  for (const auto& task : model.recent_tasks) {
    auto* status = cell(task.status);
    set_item_tone(status, this, task_status_tone(task.status));
    recent_table_->setItem(row, 0, status);
    recent_table_->setItem(row, 1, cell(task.updated_at));
    auto* title = cell(task.title.empty() ? task.id : task.title);
    title->setData(Qt::UserRole, qs(task.id));
    recent_table_->setItem(row, 2, title);
    ++row;
  }
  fit_columns(recent_table_);

  roster_table_->setRowCount(static_cast<int>(model.roster.size()));
  row = 0;
  for (const auto& agent : model.roster) {
    roster_table_->setItem(row, 0, cell(agent.display_name));
    auto* id = cell(agent.agent_id);
    set_item_tone(id, this, Tone::kMuted);
    roster_table_->setItem(row, 1, id);
    roster_table_->setItem(row, 2, cell(agent.oversight_role.empty() ? "-" : agent.oversight_role));
    auto* team = cell(agent.team_member ? "Team" : "Roster only");
    set_item_tone(team, this, agent.team_member ? Tone::kOk : Tone::kMuted);
    roster_table_->setItem(row, 3, team);
    const MetricRow& m = agent.metrics;
    roster_table_->setItem(row, 4, num_cell(agent.has_metrics ? group_digits(m.provider_calls) : "-"));
    roster_table_->setItem(row, 5, num_cell(agent.has_metrics ? group_digits(m.lines_written) : "-"));
    roster_table_->setItem(row, 6, num_cell(agent.has_metrics ? group_digits(m.tokens_used) : "-"));
    roster_table_->setItem(row, 7, num_cell(agent.has_metrics ? group_digits(m.tokens_cached) : "-"));
    roster_table_->setItem(row, 8, cell(agent.has_metrics ? m.updated_at : ""));
    ++row;
  }
  fit_columns(roster_table_);
}

void CaOverviewWidget::fill_task_box() {
  const QString current = timeline_task_box_->currentData().toString();
  timeline_task_box_->clear();
  for (const auto& task : tasks_) {
    timeline_task_box_->addItem(
        QStringLiteral("%1  [%2]").arg(qs(task.title.empty() ? task.id : task.title), qs(task.status)),
        qs(task.id));
  }
  const int keep = timeline_task_box_->findData(
      pending_timeline_task_.empty() ? current : qs(pending_timeline_task_));
  if (keep >= 0) timeline_task_box_->setCurrentIndex(keep);
  if (tasks_.empty()) timeline_header_->setText(QStringLiteral("No workflow tasks yet."));
}

void CaOverviewWidget::fill_agent_box() {
  const QString current = activity_agent_box_->currentData().toString();
  activity_agent_box_->clear();
  activity_agent_box_->addItem(QStringLiteral("All agents"), QString());
  for (const auto& agent : agents_) {
    activity_agent_box_->addItem(qs(agent.display_name + " (" + agent.id + ")"), qs(agent.id));
  }
  const int keep = activity_agent_box_->findData(current);
  activity_agent_box_->setCurrentIndex(keep >= 0 ? keep : 0);
}

void CaOverviewWidget::show_timeline(const std::string& task_id) {
  if (task_id.empty()) return;
  pending_timeline_task_ = task_id;
  const int index = timeline_task_box_->findData(qs(task_id));
  if (index >= 0) timeline_task_box_->setCurrentIndex(index);
  const int generation = ++timeline_generation_;
  timeline_header_->setText(QStringLiteral("Loading the timeline..."));
  transport_->send("GET", timeline_path(task_id), {}, [this, generation](const CaReply& reply) {
    if (generation != timeline_generation_) return;
    if (!reply.ok()) {
      timeline_events_.clear();
      timeline_table_->setRowCount(0);
      timeline_detail_->clear();
      timeline_header_->setText(qs(describe_failure(reply, "The task timeline")));
      set_label_tone(timeline_header_, Tone::kError);
      return;
    }
    TaskTimeline timeline;
    if (!parse_timeline(reply.body, timeline)) {
      timeline_header_->setText(QStringLiteral("The task timeline sent a reply this screen cannot read."));
      set_label_tone(timeline_header_, Tone::kError);
      return;
    }
    show_timeline_model(timeline);
  });
}

void CaOverviewWidget::show_timeline_model(const TaskTimeline& timeline) {
  QString header = QStringLiteral("%1 | status %2 | %3 events | duration %4")
                       .arg(qs(timeline.title.empty() ? timeline.task_id : timeline.title),
                            qs(timeline.status), QString::number(timeline.events.size()),
                            qs(format_duration(timeline.duration_seconds)));
  if (!timeline.involved_agents.empty()) {
    QStringList agents;
    for (const auto& a : timeline.involved_agents) agents << qs(a);
    header += QStringLiteral(" | agents ") + agents.join(", ");
  }
  if (timeline.is_paused) header += QStringLiteral(" | paused");
  if (!timeline.failure_reason.empty()) header += QStringLiteral("\n") + qs(timeline.failure_reason);
  timeline_header_->setText(header);
  set_label_tone(timeline_header_, task_status_tone(timeline.status));

  timeline_events_ = timeline.events;
  timeline_detail_->clear();
  timeline_table_->setRowCount(static_cast<int>(timeline_events_.size()));
  int row = 0;
  for (const auto& ev : timeline_events_) {
    timeline_table_->setItem(row, 0, cell(ev.timestamp));
    timeline_table_->setItem(row, 1, cell(ev.event_type));
    timeline_table_->setItem(row, 2, num_cell(ev.step_index ? std::to_string(*ev.step_index + 1) : ""));
    timeline_table_->setItem(row, 3, cell(ev.actor));
    timeline_table_->setItem(row, 4, cell(ev.target));
    auto* status = cell(ev.status);
    set_item_tone(status, this, timeline_status_tone(ev.status));
    timeline_table_->setItem(row, 5, status);
    timeline_table_->setItem(row, 6, cell(ev.summary));
    ++row;
  }
  fit_columns(timeline_table_, 260);
  if (!timeline_events_.empty()) {
    // selectRow does not signal currentCellChanged when row 0 was already current (a reload
    // of the same task), so the detail is set here too.
    timeline_table_->selectRow(0);
    timeline_detail_->setPlainText(qs(timeline_events_.front().detail));
  }
}

void CaOverviewWidget::refresh_activity() {
  activity_loaded_ = true;
  const std::string path = activity_path(
      activity_agent_box_->currentData().toString().toStdString(),
      activity_kind_box_->currentData().toString().toStdString(),
      activity_range_box_->currentData().toString().toStdString(), now_ ? now_() : 0);
  const int generation = ++activity_generation_;
  activity_note_->setText(QStringLiteral("Loading activity..."));
  set_label_tone(activity_note_, Tone::kNormal);
  transport_->send("GET", path, {}, [this, generation](const CaReply& reply) {
    if (generation != activity_generation_) return;
    if (!reply.ok()) {
      activity_tree_->clear();
      activity_note_->setText(qs(describe_failure(reply, "Activity (/ca/activity)")));
      set_label_tone(activity_note_, Tone::kError);
      return;
    }
    std::vector<ActivityItem> items;
    if (!parse_activity(reply.body, items)) {
      activity_note_->setText(QStringLiteral("Activity sent a reply this screen cannot read."));
      set_label_tone(activity_note_, Tone::kError);
      return;
    }
    show_activity(items);
  });
}

void CaOverviewWidget::show_activity(const std::vector<ActivityItem>& items) {
  activity_tree_->clear();
  size_t files = 0, commands = 0;
  for (const auto& item : items) {
    auto* top = new QTreeWidgetItem(activity_tree_);
    top->setText(0, qs(item.title.empty() ? item.id : item.title));
    top->setToolTip(0, qs(item.workspace_path.empty() ? item.id : item.id + "\n" + item.workspace_path));
    top->setText(1, qs(item.kind));
    top->setText(2, qs(item.status));
    const QColor tone = tone_color(this, task_status_tone(item.status));
    if (tone.isValid()) top->setForeground(2, tone);
    QStringList agents;
    for (const auto& a : item.agents) agents << qs(a);
    top->setText(3, agents.join(", "));
    top->setText(4, QString::number(item.message_count));
    top->setText(5, QString::number(item.capture_count));
    top->setText(6, qs(item.updated_at));
    for (const auto& f : item.files) {
      auto* child = new QTreeWidgetItem(top);
      child->setText(0, QStringLiteral("file  ") + qs(f.path));
      child->setToolTip(0, qs(f.path));
      child->setText(1, qs(f.operation));
      child->setText(2, qs(f.status));
      child->setText(6, qs(f.observed_at));
      ++files;
    }
    for (const auto& c : item.commands) {
      auto* child = new QTreeWidgetItem(top);
      child->setText(0, QStringLiteral("command  ") + qs(c.raw));
      child->setToolTip(0, qs(c.raw));
      child->setText(1, qs(c.source));
      child->setText(3, qs(c.attribution));
      child->setText(6, qs(c.observed_at));
      ++commands;
    }
  }
  activity_tree_->expandToDepth(0);
  activity_note_->setText(
      items.empty() ? QStringLiteral("No activity matches these filters.")
                    : QStringLiteral("%1 items, %2 file touches, %3 commands.")
                          .arg(items.size())
                          .arg(files)
                          .arg(commands));
  set_label_tone(activity_note_, items.empty() ? Tone::kMuted : Tone::kNormal);
}

void CaOverviewWidget::select_tab(const std::string& id) {
  if (id == "overview") tabs_->setCurrentIndex(0);
  else if (id == "timeline") tabs_->setCurrentIndex(1);
  else if (id == "activity") tabs_->setCurrentIndex(2);
}

// ---------------------------------------------------------------------------- screen

CaOverviewScreen::CaOverviewScreen(QWidget* parent, CaTransport* transport) {
  widget_ = new CaOverviewWidget(parent, transport);
}

rp::dashboard::ScreenDescriptor CaOverviewScreen::descriptor() const {
  return {kOverviewScreenId, "Overview", "Agents",
          "Work dashboard: usage KPIs, collaboration counts, task timeline and activity"};
}

void CaOverviewScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaOverviewScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  const auto tab = request.params.find("tab");
  if (tab != request.params.end()) widget_->select_tab(tab->second);
  widget_->refresh_overview();
  const auto task = request.params.find("task_id");
  if (task != request.params.end() && !task->second.empty()) {
    widget_->select_tab("timeline");
    widget_->show_timeline(task->second);
  } else if (widget_->tabs()->currentIndex() == 2) {
    widget_->refresh_activity();
  }
}

std::vector<rp::dashboard::ScreenCommand> CaOverviewScreen::commands() {
  return {
      {"ca-overview.refresh", "Refresh the work dashboard", "Agents", "", "overview dashboard ca refresh",
       [w = widget_]() { w->refresh(); }},
      {"ca-overview.timeline", "Show the task timeline", "Agents", "", "timeline task ca",
       [w = widget_]() { w->select_tab("timeline"); }},
      {"ca-overview.activity", "Show agent activity", "Agents", "", "activity files commands ca",
       [w = widget_]() {
         w->select_tab("activity");
         w->refresh_activity();
       }},
  };
}

}  // namespace rp::dashboard::ca_overview_ops
