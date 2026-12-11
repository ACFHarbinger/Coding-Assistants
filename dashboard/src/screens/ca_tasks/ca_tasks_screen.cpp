// Tasks: CA workflow tasks, their stages, timeline and actions.

#include "ca_tasks_screen.hpp"

#include <algorithm>

#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonObject>
#include <QSplitter>
#include <QVBoxLayout>

#include "net/api_client.hpp"

namespace rp::dashboard::ca_tasks {

using namespace rp::dashboard::ca_work;

namespace {

QString q(const std::string& s) { return QString::fromStdString(s); }

QString server_error_of(const rp::dashboard::ApiResponse& res) {
  return res.json.object().value(QStringLiteral("error")).toString();
}

}  // namespace

CaTasksWidget::CaTasksWidget(QWidget* parent) : QWidget(parent), banner_(this) { build_ui(); }

void CaTasksWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);

  // --- Toolbar -------------------------------------------------------------
  auto* top = new QHBoxLayout();
  top->addWidget(bold_label(this, QStringLiteral("Workflow tasks")));
  top->addWidget(muted_label(this, QStringLiteral("Multi-agent pipelines recorded in the hub")), 1);
  top->addWidget(muted_label(this, QStringLiteral("Status:")));
  status_filter_ = new QComboBox(this);
  status_filter_->setObjectName(QStringLiteral("caTasksStatusFilter"));
  for (const auto& status : status_filters()) {
    status_filter_->addItem(q(status_label(status)), q(status));
  }
  connect(status_filter_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this](int) { refresh(); });
  top->addWidget(status_filter_);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn_->setObjectName(QStringLiteral("caTasksRefresh"));
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { refresh(); });
  top->addWidget(refresh_btn_);
  layout->addLayout(top);
  layout->addWidget(banner_.frame());

  // --- Counts --------------------------------------------------------------
  auto* stats_row = new QHBoxLayout();
  for (const char* caption : {"Tasks", "Active", "Waiting on a gate", "Done", "Failed",
                              "Cancelled"}) {
    stats_.push_back(make_stat(this, QString::fromLatin1(caption)));
    stats_row->addWidget(stats_.back().frame, 1);
  }
  layout->addLayout(stats_row);

  // --- List | detail -------------------------------------------------------
  auto* split = new QSplitter(Qt::Horizontal, this);
  task_table_ = new QTableWidget(0, 4, split);
  task_table_->setObjectName(QStringLiteral("caTasksTable"));
  task_table_->setHorizontalHeaderLabels({QStringLiteral("Title"), QStringLiteral("Status"),
                                          QStringLiteral("Stage"), QStringLiteral("Updated")});
  task_table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  for (int col = 1; col < 4; ++col) {
    task_table_->horizontalHeader()->setSectionResizeMode(col, QHeaderView::ResizeToContents);
  }
  task_table_->verticalHeader()->setVisible(false);
  task_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  task_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  task_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  connect(task_table_, &QTableWidget::itemSelectionChanged, this, [this] {
    const auto rows = task_table_->selectionModel()->selectedRows();
    if (rows.isEmpty()) return;
    const auto* item = task_table_->item(rows.first().row(), 0);
    if (item) select_task(item->data(Qt::UserRole).toString());
  });

  auto* detail = new QWidget(split);
  auto* dl = new QVBoxLayout(detail);
  dl->setContentsMargins(6, 0, 0, 0);
  auto* head = new QHBoxLayout();
  title_label_ = bold_label(detail, QStringLiteral("No task selected"));
  title_label_->setObjectName(QStringLiteral("caTasksTitle"));
  title_label_->setWordWrap(true);
  head->addWidget(title_label_, 1);
  status_pill_ = make_pill(detail);
  status_pill_->hide();
  head->addWidget(status_pill_);
  dl->addLayout(head);
  meta_label_ = muted_label(detail, QString());
  meta_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  dl->addWidget(meta_label_);

  step_tree_ = new QTreeWidget(detail);
  step_tree_->setObjectName(QStringLiteral("caTasksSteps"));
  step_tree_->setRootIsDecorated(false);
  step_tree_->setHeaderLabels({QStringLiteral("Stage"), QStringLiteral("Agent"),
                               QStringLiteral("State"), QStringLiteral("Instruction")});
  step_tree_->setMaximumHeight(150);
  dl->addWidget(step_tree_);

  // Actions.
  auto* actions = new QFrame(detail);
  actions->setObjectName(QStringLiteral("pipelineRow"));
  auto* grid = new QGridLayout(actions);
  grid->setContentsMargins(8, 6, 8, 6);
  grid->addWidget(muted_label(actions, QStringLiteral("From")), 0, 0);
  from_edit_ = new QLineEdit(actions);
  from_edit_->setObjectName(QStringLiteral("caTasksFrom"));
  from_edit_->setPlaceholderText(QStringLiteral("human"));
  grid->addWidget(from_edit_, 0, 1);
  grid->addWidget(muted_label(actions, QStringLiteral("Note")), 0, 2);
  note_edit_ = new QLineEdit(actions);
  note_edit_->setObjectName(QStringLiteral("caTasksNote"));
  note_edit_->setPlaceholderText(QStringLiteral("Passed on with the handoff (optional)"));
  grid->addWidget(note_edit_, 0, 3, 1, 3);
  advance_btn_ = new QPushButton(QStringLiteral("Advance"), actions);
  advance_btn_->setObjectName(QStringLiteral("caTasksAdvance"));
  retry_btn_ = new QPushButton(QStringLiteral("Retry stage"), actions);
  retry_btn_->setObjectName(QStringLiteral("caTasksRetry"));
  cancel_btn_ = new QPushButton(QStringLiteral("Cancel task"), actions);
  cancel_btn_->setObjectName(QStringLiteral("caTasksCancel"));
  member_combo_ = new QComboBox(actions);
  member_combo_->setObjectName(QStringLiteral("caTasksMember"));
  member_combo_->setMinimumContentsLength(10);
  complete_btn_ = new QPushButton(QStringLiteral("Complete member"), actions);
  complete_btn_->setObjectName(QStringLiteral("caTasksComplete"));
  grid->addWidget(advance_btn_, 1, 0, 1, 2);
  grid->addWidget(retry_btn_, 1, 2);
  grid->addWidget(cancel_btn_, 1, 3);
  grid->addWidget(member_combo_, 1, 4);
  grid->addWidget(complete_btn_, 1, 5);
  grid->setColumnStretch(3, 1);
  dl->addWidget(actions);
  result_label_ = muted_label(detail, QString());
  dl->addWidget(result_label_);

  connect(advance_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_) return;
    run_action(QStringLiteral("Advanced"), QStringLiteral("/ca/tasks/advance"),
               advance_body(selected_->id, from_edit_->text().trimmed().toStdString(),
                            note_edit_->text().toStdString()));
  });
  connect(retry_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_) return;
    run_action(QStringLiteral("Retried"), QStringLiteral("/ca/tasks/retry"),
               retry_body(selected_->id, from_edit_->text().trimmed().toStdString(),
                          note_edit_->text().toStdString()));
  });
  connect(cancel_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_) return;
    run_action(QStringLiteral("Cancelled"), QStringLiteral("/ca/tasks/cancel"),
               cancel_body(selected_->id));
  });
  connect(complete_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_ || member_combo_->currentText().isEmpty()) return;
    run_action(QStringLiteral("Completed ") + member_combo_->currentText(),
               QStringLiteral("/ca/tasks/complete-member"),
               complete_member_body(selected_->id, member_combo_->currentText().toStdString(),
                                    note_edit_->text().toStdString()));
  });

  timeline_label_ = bold_label(detail, QStringLiteral("Timeline"));
  dl->addWidget(timeline_label_);
  timeline_tree_ = new QTreeWidget(detail);
  timeline_tree_->setObjectName(QStringLiteral("caTasksTimeline"));
  timeline_tree_->setRootIsDecorated(false);
  timeline_tree_->setHeaderLabels({QStringLiteral("Time"), QStringLiteral("Event"),
                                   QStringLiteral("Summary"), QStringLiteral("Status")});
  dl->addWidget(timeline_tree_, 1);

  split->addWidget(task_table_);
  split->addWidget(detail);
  task_table_->setMinimumWidth(380);
  split->setStretchFactor(0, 2);
  split->setStretchFactor(1, 3);
  split->setSizes({460, 700});
  layout->addWidget(split, 1);
  show_detail();
}

QString CaTasksWidget::stat_text(int index) const {
  if (index < 0 || index >= static_cast<int>(stats_.size())) return {};
  return stats_[static_cast<size_t>(index)].value->text();
}

void CaTasksWidget::set_api(rp::dashboard::ApiClient* api) { api_ = api; }

void CaTasksWidget::refresh() { refresh_from(banner_.mark()); }

void CaTasksWidget::refresh_from(int mark) {
  if (!api_) return;
  if (in_flight_) {  // one list GET at a time; run again when it lands
    again_mark_ = refresh_again_ ? std::min(again_mark_, mark) : mark;
    refresh_again_ = true;
    return;
  }
  in_flight_ = true;
  const std::string filter = status_filter_->currentData().toString().toStdString();
  api_->send(rp::dashboard::ApiRequest{"GET", q(list_path(filter)), {}, {}, {}, 10000, true}, this,
             [this, mark](const rp::dashboard::ApiResponse& res) {
               in_flight_ = false;
               if (refresh_again_) {  // a newer refresh was asked for: this reply is stale
                 refresh_again_ = false;
                 refresh_from(again_mark_);
                 return;
               }
               if (!res.ok) {
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               std::vector<TaskRecord> tasks;
               std::string error;
               if (!parse_task_list(res.raw_body.toStdString(), tasks, &error)) {
                 banner_.show_text(QStringLiteral("CA control sent an unexpected reply: ") +
                                   q(error));
                 return;
               }
               banner_.clear_since(mark);  // keeps a write's refusal that landed meanwhile
               show_tasks(tasks);
             });
}

void CaTasksWidget::show_problem(int status, const QString& server_error,
                                 const QString& transport_error) {
  banner_.show_reply(status, server_error, transport_error);
}

void CaTasksWidget::show_tasks(const std::vector<TaskRecord>& tasks) {
  tasks_ = tasks;
  const Counts c = count_tasks(tasks_);
  const int values[] = {c.total, c.active, c.waiting, c.done, c.failed, c.cancelled};
  for (size_t i = 0; i < stats_.size(); ++i) stats_[i].value->setText(QString::number(values[i]));

  if (wanted_id_.isEmpty() && selected_) wanted_id_ = q(selected_->id);
  const bool listed = std::any_of(tasks_.begin(), tasks_.end(),
                                  [this](const TaskRecord& t) { return q(t.id) == wanted_id_; });
  QString off_list;  // a navigated-to task the filter hides: read on its own
  if (!listed) {
    if (!wanted_id_.isEmpty() && wanted_id_ == pinned_id_) off_list = wanted_id_;
    wanted_id_.clear();  // gone or filtered out
  }
  if (wanted_id_.isEmpty() && off_list.isEmpty()) {  // first open task, else the newest
    for (const auto& t : tasks_) {
      if (!is_terminal(t.status)) {
        wanted_id_ = q(t.id);
        break;
      }
    }
    if (wanted_id_.isEmpty() && !tasks_.empty()) wanted_id_ = q(tasks_.front().id);
  }

  task_table_->blockSignals(true);
  task_table_->setRowCount(static_cast<int>(tasks_.size()));
  int wanted_row = -1;
  for (size_t i = 0; i < tasks_.size(); ++i) {
    const auto& t = tasks_[i];
    const int row = static_cast<int>(i);
    auto* title = new QTableWidgetItem(q(t.title));
    title->setData(Qt::UserRole, q(t.id));
    title->setToolTip(q(t.title) + "\n" + q(t.id));
    task_table_->setItem(row, 0, title);
    task_table_->setItem(row, 1, new QTableWidgetItem(q(status_label(t.status))));
    task_table_->setItem(row, 2, new QTableWidgetItem(q(stage_fraction(t))));
    task_table_->setItem(row, 3, new QTableWidgetItem(q(short_time(t.updated_at))));
    if (q(t.id) == wanted_id_) wanted_row = row;
  }
  task_table_->blockSignals(false);

  if (!off_list.isEmpty()) {
    // Keep showing the off-list task until its own reply replaces it.
    task_table_->clearSelection();
    wanted_id_.clear();
    if (!selected_ || q(selected_->id) != off_list) {
      selected_.reset();
      show_detail();
      title_label_->setText(QStringLiteral("Loading task %1...").arg(off_list));
    }
    load_task(off_list);
    return;
  }
  selected_.reset();
  if (wanted_row >= 0) {
    task_table_->blockSignals(true);
    task_table_->selectRow(wanted_row);
    task_table_->blockSignals(false);
    selected_ = tasks_[static_cast<size_t>(wanted_row)];
  }
  wanted_id_.clear();
  show_detail();
  load_timeline();
}

void CaTasksWidget::load_task(const QString& id) {
  if (!api_) return;
  const int gen = ++detail_gen_;
  api_->send(rp::dashboard::ApiRequest{"GET", q(task_path(id.toStdString())), {}, {}, {}, 10000, true},
             this, [this, id, gen](const rp::dashboard::ApiResponse& res) {
               if (gen != detail_gen_ || pinned_id_ != id) return;  // a newer choice won
               if (!res.ok) {
                 pinned_id_.clear();
                 show_tasks(tasks_);  // fall back to the list's own choice
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               TaskRecord task;
               std::string error;
               if (!parse_task_body(res.raw_body.toStdString(), task, &error)) {
                 pinned_id_.clear();
                 show_tasks(tasks_);
                 banner_.show_text(QStringLiteral("CA control sent an unexpected reply: ") + q(error));
                 return;
               }
               const bool same = selected_ && selected_->id == task.id;
               selected_ = task;
               if (!same) result_label_->clear();
               show_detail();
               meta_label_->setText(meta_label_->text() +
                                    QStringLiteral("\nNot in the list: the status filter hides it."));
               load_timeline();
             });
}

void CaTasksWidget::open_task(const QString& id) {
  pinned_id_ = id;
  if (selected_ && q(selected_->id) == id) return;
  wanted_id_ = id;  // picked up by the next list reply (on_activated refreshes)
}

void CaTasksWidget::select_task(const QString& id) {
  for (const auto& t : tasks_) {
    if (q(t.id) == id) {
      pinned_id_.clear();  // a row of the list was picked
      ++detail_gen_;
      if (selected_ && selected_->id == t.id) return;
      selected_ = t;
      result_label_->clear();
      show_detail();
      load_timeline();
      return;
    }
  }
  wanted_id_ = id;  // picked up by the next list reply
}

void CaTasksWidget::show_detail() {
  const bool has = selected_.has_value();
  status_pill_->setVisible(has);
  for (QWidget* w : {static_cast<QWidget*>(from_edit_), static_cast<QWidget*>(note_edit_)}) {
    w->setEnabled(has);
  }
  step_tree_->clear();
  member_combo_->clear();
  if (!has) {
    title_label_->setText(tasks_.empty() ? QStringLiteral("No workflow tasks yet")
                                         : QStringLiteral("No task selected"));
    meta_label_->setText(tasks_.empty()
                             ? QStringLiteral("Tasks are created by agents and the orchestrator "
                                              "(POST /ca/tasks); they show here once recorded.")
                             : QString());
    for (auto* b : {advance_btn_, retry_btn_, cancel_btn_, complete_btn_}) b->setEnabled(false);
    member_combo_->setEnabled(false);
    timeline_tree_->clear();
    timeline_label_->setText(QStringLiteral("Timeline"));
    return;
  }
  const TaskRecord& t = *selected_;
  title_label_->setText(q(t.title));
  set_pill(status_pill_, q(status_label(t.status)), q(status_tone(t.status)));
  meta_label_->setText(
      QStringLiteral("%1  ·  %2  ·  max parallel %3%4\nworkspace: %5  ·  created %6")
          .arg(q(t.id), q(stage_text(t)))
          .arg(t.max_parallel)
          .arg(t.require_human_approval ? QStringLiteral("  ·  human approval") : QString())
          .arg(t.workspace_path.empty() ? QStringLiteral("none") : q(t.workspace_path),
               q(short_time(t.created_at))));

  const auto views = step_views(t);
  for (size_t i = 0; i < t.steps.size(); ++i) {
    const auto& step = t.steps[i];
    auto* item = new QTreeWidgetItem(step_tree_);
    QString stage = QString::number(views[i].stage + 1);
    if (!step.parallel_group.empty()) stage += QStringLiteral(" (%1)").arg(q(step.parallel_group));
    item->setText(0, stage);
    item->setText(1, q(step.agent) + (step.role.empty() ? QString() : " · " + q(step.role)));
    item->setText(2, q(views[i].state));
    item->setText(3, q(step.instruction));
    item->setToolTip(3, q(step.instruction));
  }
  for (int col = 0; col < 3; ++col) step_tree_->resizeColumnToContents(col);

  const Actions a = actions_for(t);
  advance_btn_->setEnabled(a.advance);
  advance_btn_->setToolTip(a.advance ? QStringLiteral("Start the task or move it to its next stage")
                                     : q(a.why_not_advance));
  retry_btn_->setEnabled(a.retry);
  retry_btn_->setToolTip(a.retry ? QStringLiteral("Re-dispatch the current stage")
                                 : QStringLiteral("Only an in-progress task can be retried"));
  cancel_btn_->setEnabled(a.cancel);
  for (const auto& agent : t.open_agents) member_combo_->addItem(q(agent));
  member_combo_->setEnabled(a.complete_member);
  complete_btn_->setEnabled(a.complete_member);
  complete_btn_->setToolTip(a.complete_member
                                ? QStringLiteral("Mark one open parallel member finished")
                                : QStringLiteral("Needs a running parallel stage with open members"));
}

void CaTasksWidget::load_timeline() {
  timeline_tree_->clear();
  if (!selected_ || !api_) return;
  timeline_label_->setText(QStringLiteral("Timeline"));
  const std::string id = selected_->id;
  api_->send(rp::dashboard::ApiRequest{"GET", q(timeline_path(id)), {}, {}, {}, 10000, true}, this,
             [this, id](const rp::dashboard::ApiResponse& res) {
               if (!selected_ || selected_->id != id) return;  // a newer selection won
               // Timeline problems stay in the timeline header: the main banner belongs to
               // the list and the actions, and a missing timeline must not hide their result.
               if (!res.ok) {
                 timeline_label_->setText(
                     QStringLiteral("Timeline  ·  ") +
                     q(describe_reply(res.status, server_error_of(res).toStdString(),
                                      res.transport_error.toStdString())
                           .text));
                 return;
               }
               Timeline timeline;
               std::string error;
               if (!parse_timeline(res.raw_body.toStdString(), timeline, &error)) {
                 timeline_label_->setText(QStringLiteral("Timeline  ·  unexpected reply: ") + q(error));
                 return;
               }
               show_timeline(timeline);
             });
}

void CaTasksWidget::show_timeline(const Timeline& timeline) {
  timeline_tree_->clear();
  QString head = QStringLiteral("Timeline  ·  %1 events  ·  %2 s").arg(timeline.events.size())
                     .arg(timeline.duration_seconds);
  if (!timeline.involved_agents.empty()) head += "  ·  " + q(join(timeline.involved_agents));
  if (timeline.is_paused) head += QStringLiteral("  ·  paused");
  if (!timeline.failure_reason.empty()) head += "  ·  " + q(timeline.failure_reason);
  timeline_label_->setText(head);
  for (const auto& e : timeline.events) {
    auto* item = new QTreeWidgetItem(timeline_tree_);
    item->setText(0, q(short_time(e.timestamp)));
    item->setText(1, q(e.event_type));
    item->setText(2, q(e.summary));
    item->setText(3, q(e.status));
    QString tip = q(e.actor);
    if (!e.target.empty()) tip += " -> " + q(e.target);
    if (!e.detail.empty()) tip += "\n\n" + q(e.detail);
    for (int col = 0; col < 4; ++col) item->setToolTip(col, tip);
  }
  for (int col = 0; col < 2; ++col) timeline_tree_->resizeColumnToContents(col);
  timeline_tree_->setColumnWidth(2, std::max(timeline_tree_->columnWidth(2), 260));
}

void CaTasksWidget::run_action(const QString& label, const QString& path, const std::string& body) {
  if (!api_) return;
  result_label_->setText(label + QStringLiteral("..."));
  api_->send(rp::dashboard::ApiRequest{"POST", path, QByteArray::fromStdString(body),
                                       "application/json", {}, 15000, true},
             this, [this, label](const rp::dashboard::ApiResponse& res) {
               if (!res.ok) {
                 result_label_->clear();
                 reload_after_refusal();
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               banner_.clear();
               TaskRecord updated;
               if (parse_task_body(res.raw_body.toStdString(), updated)) {
                 result_label_->setText(label + QStringLiteral(": now ") +
                                        q(status_label(updated.status)) + ", " +
                                        q(stage_text(updated)));
                 wanted_id_ = q(updated.id);
               } else {
                 result_label_->setText(label);
               }
               note_edit_->clear();
               refresh();
             });
}

void CaTasksWidget::reload_after_refusal() {
  if (!pinned_id_.isEmpty() && selected_ && q(selected_->id) == pinned_id_) {
    load_task(pinned_id_);  // the task the filter hides: read on its own
    return;
  }
  refresh();  // the list, which keeps the selected task (show_tasks) when it still matches
}

CaTasksScreen::CaTasksScreen(QWidget* parent) { widget_ = new CaTasksWidget(parent); }

rp::dashboard::ScreenDescriptor CaTasksScreen::descriptor() const {
  return {kScreenId, "Tasks", "Agents",
          "Workflow tasks: stages, timeline, advance, retry and cancel"};
}

void CaTasksScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaTasksScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  if (auto it = request.params.find("task"); it != request.params.end()) {
    widget_->open_task(QString::fromStdString(it->second));
  }
  widget_->refresh();
}

std::vector<rp::dashboard::ScreenCommand> CaTasksScreen::commands() {
  return {{"ca-tasks.refresh", "Refresh workflow tasks", "Tasks", "", "tasks workflow refresh",
           [w = widget_]() { w->refresh(); }}};
}

}  // namespace rp::dashboard::ca_tasks
