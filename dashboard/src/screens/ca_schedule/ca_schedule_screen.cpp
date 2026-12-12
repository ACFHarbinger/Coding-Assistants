// Schedule: scheduled goals, the manual tick and the systemd trigger.

#include "ca_schedule_screen.hpp"

#include <algorithm>

#include <QDateTime>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonObject>
#include <QSplitter>
#include <QVBoxLayout>

#include "net/api_client.hpp"

namespace rp::dashboard::ca_schedule {

using namespace rp::dashboard::ca_work;

namespace {

QString q(const std::string& s) { return QString::fromStdString(s); }

QString server_error_of(const rp::dashboard::ApiResponse& res) {
  return res.json.object().value(QStringLiteral("error")).toString();
}

QLineEdit* line(QWidget* parent, const char* name, const QString& placeholder) {
  auto* edit = new QLineEdit(parent);
  edit->setObjectName(QString::fromLatin1(name));
  edit->setPlaceholderText(placeholder);
  return edit;
}

QString or_dash(const std::string& s) { return s.empty() ? QStringLiteral("-") : q(short_time(s)); }

}  // namespace

CaScheduleWidget::CaScheduleWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void CaScheduleWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  auto* top = new QHBoxLayout();
  top->addWidget(bold_label(this, QStringLiteral("Scheduled goals")));
  top->addWidget(muted_label(this, QStringLiteral(
                     "Instructions that fire at a time, once or on repeat, behind optional gates")),
                 1);
  tick_btn_ = new QPushButton(QStringLiteral("Run tick now"), this);
  tick_btn_->setObjectName(QStringLiteral("caScheduleTick"));
  tick_btn_->setToolTip(QStringLiteral("Overseer only: fires what is due (a gate may run a command)"));
  top->addWidget(tick_btn_);
  auto* refresh_btn = new QPushButton(QStringLiteral("Refresh"), this);
  refresh_btn->setObjectName(QStringLiteral("caScheduleRefresh"));
  connect(refresh_btn, &QPushButton::clicked, this, [this] { refresh(); });
  top->addWidget(refresh_btn);
  layout->addLayout(top);
  banner_ = ProblemBanner(this);
  layout->addWidget(banner_.frame());

  // --- Trigger -------------------------------------------------------------
  auto* trigger = new QFrame(this);
  trigger->setObjectName(QStringLiteral("pipelineRow"));
  auto* tl = new QGridLayout(trigger);
  tl->setContentsMargins(8, 6, 8, 6);
  auto* head = new QHBoxLayout();
  head->addWidget(bold_label(trigger, QStringLiteral("Schedule trigger (systemd user timer)")));
  trigger_pill_ = make_pill(trigger);
  set_pill(trigger_pill_, QStringLiteral("Not checked"), QStringLiteral("muted"));
  head->addWidget(trigger_pill_);
  head->addStretch(1);
  tl->addLayout(head, 0, 0, 1, 8);
  trigger_detail_ = muted_label(trigger, QString());
  trigger_detail_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  tl->addWidget(trigger_detail_, 1, 0, 1, 8);
  trigger_detail_->hide();  // shown with a status
  trigger_banner_ = ProblemBanner(trigger);
  tl->addWidget(trigger_banner_.frame(), 2, 0, 1, 8);
  tl->addWidget(muted_label(trigger, QStringLiteral("Every (min)")), 3, 0);
  interval_edit_ = line(trigger, "caTriggerInterval", QStringLiteral("15"));
  interval_edit_->setText(QStringLiteral("15"));
  interval_edit_->setMaximumWidth(70);
  tl->addWidget(interval_edit_, 3, 1);
  tl->addWidget(muted_label(trigger, QStringLiteral("Workspace")), 3, 2);
  trigger_ws_edit_ = line(trigger, "caTriggerWorkspace", QStringLiteral("Absolute workspace path"));
  tl->addWidget(trigger_ws_edit_, 3, 3);
  tl->addWidget(muted_label(trigger, QStringLiteral("ca binary")), 3, 4);
  ca_bin_edit_ = line(trigger, "caTriggerBin", QStringLiteral("Found on PATH when empty"));
  tl->addWidget(ca_bin_edit_, 3, 5);
  install_btn_ = new QPushButton(QStringLiteral("Install"), trigger);
  install_btn_->setObjectName(QStringLiteral("caTriggerInstall"));
  remove_btn_ = new QPushButton(QStringLiteral("Remove"), trigger);
  remove_btn_->setObjectName(QStringLiteral("caTriggerRemove"));
  remove_btn_->setEnabled(false);  // until the status says the units are installed
  remove_btn_->setToolTip(QStringLiteral("Overseer only: stops and removes the timer units"));
  connect(trigger_ws_edit_, &QLineEdit::textChanged, this, [this] { update_install(); });
  tl->addWidget(install_btn_, 3, 6);
  tl->addWidget(remove_btn_, 3, 7);
  tl->setColumnStretch(3, 2);
  tl->setColumnStretch(5, 1);
  layout->addWidget(trigger);

  // --- Counts --------------------------------------------------------------
  auto* stats_row = new QHBoxLayout();
  for (const char* caption : {"Goals", "Scheduled", "Paused", "Completed", "Cancelled or failed"}) {
    stats_.push_back(make_stat(this, QString::fromLatin1(caption)));
    stats_row->addWidget(stats_.back().frame, 1);
  }
  layout->addLayout(stats_row);

  // --- List | detail and create --------------------------------------------
  auto* split = new QSplitter(Qt::Horizontal, this);
  task_table_ = new QTableWidget(0, 5, split);
  task_table_->setObjectName(QStringLiteral("caScheduleTable"));
  task_table_->setHorizontalHeaderLabels({QStringLiteral("Name"), QStringLiteral("Target"),
                                          QStringLiteral("Status"), QStringLiteral("Next fire"),
                                          QStringLiteral("Cadence")});
  task_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  task_table_->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
  task_table_->verticalHeader()->setVisible(false);
  task_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
  task_table_->setSelectionMode(QAbstractItemView::SingleSelection);
  task_table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  connect(task_table_, &QTableWidget::itemSelectionChanged, this, [this] {
    const auto rows = task_table_->selectionModel()->selectedRows();
    if (rows.isEmpty()) return;
    if (const auto* item = task_table_->item(rows.first().row(), 0)) {
      select_task(item->data(Qt::UserRole).toString());
    }
  });

  auto* right = new QWidget(split);
  auto* rl = new QVBoxLayout(right);
  rl->setContentsMargins(6, 0, 0, 0);
  auto* dhead = new QHBoxLayout();
  detail_title_ = bold_label(right, QStringLiteral("No goal selected"));
  detail_title_->setWordWrap(true);
  dhead->addWidget(detail_title_, 1);
  status_pill_ = make_pill(right);
  status_pill_->hide();
  dhead->addWidget(status_pill_);
  cancel_btn_ = new QPushButton(QStringLiteral("Cancel goal"), right);
  cancel_btn_->setObjectName(QStringLiteral("caScheduleCancel"));
  dhead->addWidget(cancel_btn_);
  rl->addLayout(dhead);
  detail_label_ = muted_label(right, QString());
  detail_label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  detail_label_->setAlignment(Qt::AlignTop | Qt::AlignLeft);
  rl->addWidget(detail_label_, 1);

  auto* form = new QFrame(right);
  form->setObjectName(QStringLiteral("pipelineRow"));
  auto* fl = new QGridLayout(form);
  fl->setContentsMargins(8, 6, 8, 6);
  fl->addWidget(bold_label(form, QStringLiteral("New scheduled goal")), 0, 0, 1, 4);
  name_edit_ = line(form, "caScheduleName", QStringLiteral("Name, e.g. Nightly review"));
  fl->addWidget(name_edit_, 1, 0, 1, 2);
  target_combo_ = new QComboBox(form);
  target_combo_->setObjectName(QStringLiteral("caScheduleTarget"));
  target_combo_->addItem(QStringLiteral("One agent"), QStringLiteral("agent"));
  target_combo_->addItem(QStringLiteral("The team"), QStringLiteral("team"));
  fl->addWidget(target_combo_, 1, 2);
  agent_edit_ = line(form, "caScheduleAgent", QStringLiteral("Agent id"));
  fl->addWidget(agent_edit_, 1, 3);
  connect(target_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this](int) { agent_edit_->setEnabled(target_combo_->currentData().toString() == "agent"); });
  instruction_edit_ = new QPlainTextEdit(form);
  instruction_edit_->setObjectName(QStringLiteral("caScheduleInstruction"));
  instruction_edit_->setPlaceholderText(QStringLiteral("Instruction sent to the agent or team"));
  instruction_edit_->setMaximumHeight(60);
  fl->addWidget(instruction_edit_, 2, 0, 1, 4);
  workspace_edit_ = line(form, "caScheduleWorkspace", QStringLiteral("Workspace (absolute path)"));
  fl->addWidget(workspace_edit_, 3, 0, 1, 2);
  fire_at_edit_ = line(form, "caScheduleFireAt", QStringLiteral("Fire at (RFC 3339, UTC)"));
  fire_at_edit_->setText(QDateTime::currentDateTimeUtc().addSecs(600).toString(Qt::ISODate));
  fl->addWidget(fire_at_edit_, 3, 2, 1, 2);
  repeat_edit_ = line(form, "caScheduleRepeat", QStringLiteral("Repeat (min)"));
  repeat_edit_->setToolTip(QStringLiteral("Repeat every N minutes; empty fires once"));
  fl->addWidget(repeat_edit_, 4, 0);
  attempts_edit_ = line(form, "caScheduleAttempts", QStringLiteral("Max attempts"));
  attempts_edit_->setText(QStringLiteral("1"));
  attempts_edit_->setToolTip(QStringLiteral("Max attempts"));
  fl->addWidget(attempts_edit_, 4, 1);
  deadline_edit_ = line(form, "caScheduleDeadline", QStringLiteral("Deadline"));
  fl->addWidget(deadline_edit_, 4, 2);
  create_btn_ = new QPushButton(QStringLiteral("Schedule"), form);
  create_btn_->setObjectName(QStringLiteral("caScheduleCreate"));
  fl->addWidget(create_btn_, 4, 3);
  rl->addWidget(form);

  split->addWidget(task_table_);
  split->addWidget(right);
  task_table_->setMinimumWidth(420);
  split->setStretchFactor(0, 3);
  split->setStretchFactor(1, 2);
  split->setSizes({620, 540});
  layout->addWidget(split, 1);
  result_label_ = muted_label(this, QString());
  layout->addWidget(result_label_);

  connect(tick_btn_, &QPushButton::clicked, this, [this] {
    post(QStringLiteral("/ca/schedule/tick"), "{}", QStringLiteral("Tick"), false);
  });
  connect(cancel_btn_, &QPushButton::clicked, this, [this] {
    if (!selected_) return;
    post(q(cancel_path(selected_->id)), "{}", QStringLiteral("Cancelled ") + q(selected_->name), false);
  });
  connect(create_btn_, &QPushButton::clicked, this, [this] {
    CreateForm form;
    form.name = name_edit_->text().toStdString();
    form.instruction = instruction_edit_->toPlainText().toStdString();
    form.target_kind = target_combo_->currentData().toString().toStdString();
    form.agent_id = agent_edit_->text().toStdString();
    form.workspace = workspace_edit_->text().toStdString();
    form.fire_at = fire_at_edit_->text().toStdString();
    form.repeat_minutes = repeat_edit_->text().toStdString();
    form.max_attempts = attempts_edit_->text().toStdString();
    form.deadline = deadline_edit_->text().toStdString();
    std::string error;
    const std::string body = create_body(form, &error);
    if (body.empty()) {
      banner_.show_text(q(error));
      return;
    }
    post(QStringLiteral("/ca/schedule/tasks"), body, QStringLiteral("Scheduled ") + name_edit_->text(),
         false);
  });
  connect(install_btn_, &QPushButton::clicked, this, [this] {
    std::string error;
    const std::string body = install_body(ca_bin_edit_->text().toStdString(),
                                          interval_edit_->text().toStdString(),
                                          trigger_ws_edit_->text().toStdString(), &error);
    if (body.empty()) {
      trigger_banner_.show_text(q(error));
      return;
    }
    post(QStringLiteral("/ca/schedule/trigger/install"), body, QStringLiteral("Trigger installed"), true);
  });
  connect(remove_btn_, &QPushButton::clicked, this, [this] {
    post(QStringLiteral("/ca/schedule/trigger/remove"), "{}", QStringLiteral("Trigger removed"), true);
  });
  show_detail();
  update_install();
}

QString CaScheduleWidget::stat_text(int index) const {
  if (index < 0 || index >= static_cast<int>(stats_.size())) return {};
  return stats_[static_cast<size_t>(index)].value->text();
}

void CaScheduleWidget::set_api(rp::dashboard::ApiClient* api) { api_ = api; }

void CaScheduleWidget::refresh() {
  if (!api_) return;
  if (in_flight_) {  // one list GET at a time; run again when it lands
    refresh_again_ = true;
    return;
  }
  in_flight_ = true;
  const int mark = banner_.mark();
  api_->send(rp::dashboard::ApiRequest{"GET", QStringLiteral("/ca/schedule/tasks"), {}, {}, {}, 10000, true},
             this, [this, mark](const rp::dashboard::ApiResponse& res) {
               in_flight_ = false;
               if (refresh_again_) {  // a newer refresh was asked for: this reply is stale
                 refresh_again_ = false;
                 refresh();
                 return;
               }
               if (!res.ok) {
                 show_problem(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               std::vector<ScheduledTask> tasks;
               std::string error;
               if (!parse_schedule_list(res.raw_body.toStdString(), tasks, &error)) {
                 banner_.show_text(QStringLiteral("CA control sent an unexpected reply: ") + q(error));
                 return;
               }
               banner_.clear_since(mark);  // keeps a write's refusal that landed meanwhile
               show_tasks(tasks);
             });
  load_trigger();
}

void CaScheduleWidget::load_trigger() {
  // No single-flight, but only the newest status may land: a GET still out must not
  // overwrite the status an install or remove reply just showed.
  const int gen = ++trigger_gen_;
  const int mark = trigger_banner_.mark();
  api_->send(rp::dashboard::ApiRequest{"GET", QStringLiteral("/ca/schedule/trigger"), {}, {}, {}, 30000, true},
             this, [this, gen, mark](const rp::dashboard::ApiResponse& res) {
               if (gen != trigger_gen_) return;  // stale
               if (!res.ok) {
                 show_trigger_unknown();
                 trigger_banner_.show_reply(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               TriggerStatus status;
               std::string error;
               if (!parse_trigger(res.raw_body.toStdString(), status, &error)) {
                 show_trigger_unknown();
                 trigger_banner_.show_text(QStringLiteral("Unexpected reply: ") + q(error));
                 return;
               }
               trigger_banner_.clear_since(mark);
               show_trigger(status);
             });
}

void CaScheduleWidget::show_problem(int status, const QString& server_error,
                                    const QString& transport_error) {
  banner_.show_reply(status, server_error, transport_error);
}

void CaScheduleWidget::show_trigger_unknown() {
  set_pill(trigger_pill_, QStringLiteral("Unknown"), QStringLiteral("muted"));
  trigger_detail_->clear();
  trigger_detail_->hide();  // no empty row above the banner
  remove_btn_->setEnabled(false);  // nothing known to be installed
  trigger_available_ = false;
  update_install();
}

void CaScheduleWidget::update_install() {
  const bool has_workspace = !trigger_ws_edit_->text().trimmed().isEmpty();
  install_btn_->setEnabled(trigger_available_ && has_workspace);
  install_btn_->setToolTip(
      !trigger_available_ ? QStringLiteral("Needs a trigger status that says systemd is available (reading it needs the overseer account)")
      : !has_workspace    ? QStringLiteral("Set the workspace the timer ticks for")
                          : QStringLiteral("Overseer only: writes and enables the timer units"));
}

void CaScheduleWidget::show_trigger(const TriggerStatus& s) {
  set_pill(trigger_pill_, q(trigger_headline(s)), q(trigger_tone(s)));
  QString text = s.exec_start.empty() ? QStringLiteral("Runs: (not installed)")
                                      : QStringLiteral("Runs: ") + q(s.exec_start);
  text += QStringLiteral("\nUnits: ") + q(s.timer_path) + ", " + q(s.service_path);
  if (!s.detail.empty()) text += "\n" + q(s.detail);
  trigger_detail_->setText(text);
  trigger_detail_->show();
  remove_btn_->setEnabled(s.installed);
  trigger_available_ = s.available;
  update_install();
}

void CaScheduleWidget::show_tasks(const std::vector<ScheduledTask>& tasks) {
  tasks_ = tasks;
  const ScheduleCounts c = count_schedule(tasks_);
  const int values[] = {c.total, c.live, c.paused, c.completed, c.ended};
  for (size_t i = 0; i < stats_.size(); ++i) stats_[i].value->setText(QString::number(values[i]));
  std::string keep = selected_ ? selected_->id : std::string();
  const bool listed = std::any_of(tasks_.begin(), tasks_.end(),
                                  [&keep](const ScheduledTask& t) { return t.id == keep; });
  if (!listed) keep.clear();  // the selected goal is gone: fall back below
  for (const auto& t : tasks_) {  // else the first live goal, else the newest
    if (keep.empty() && can_cancel(t.status)) keep = t.id;
  }
  if (keep.empty() && !tasks_.empty()) keep = tasks_.front().id;
  selected_.reset();
  task_table_->blockSignals(true);
  task_table_->setRowCount(static_cast<int>(tasks_.size()));
  for (size_t i = 0; i < tasks_.size(); ++i) {
    const auto& t = tasks_[i];
    const int row = static_cast<int>(i);
    auto* name = new QTableWidgetItem(q(t.name));
    name->setData(Qt::UserRole, q(t.id));
    name->setToolTip(q(t.instruction));
    task_table_->setItem(row, 0, name);
    task_table_->setItem(row, 1, new QTableWidgetItem(q(target_text(t))));
    task_table_->setItem(row, 2, new QTableWidgetItem(q(t.status)));
    task_table_->setItem(row, 3, new QTableWidgetItem(or_dash(t.next_fire_at)));
    task_table_->setItem(row, 4, new QTableWidgetItem(q(cadence_text(t.repeat_interval_secs))));
    if (t.id == keep) {
      task_table_->selectRow(row);
      selected_ = t;
    }
  }
  task_table_->blockSignals(false);
  show_detail();
}

void CaScheduleWidget::select_task(const QString& id) {
  for (const auto& t : tasks_) {
    if (q(t.id) == id) {
      selected_ = t;
      show_detail();
      return;
    }
  }
}

void CaScheduleWidget::show_detail() {
  status_pill_->setVisible(selected_.has_value());
  if (!selected_) {
    detail_title_->setText(tasks_.empty() ? QStringLiteral("No scheduled goals yet")
                                          : QStringLiteral("No goal selected"));
    detail_label_->setText(tasks_.empty() ? QStringLiteral("Create one below.") : QString());
    cancel_btn_->setEnabled(false);
    return;
  }
  const ScheduledTask& t = *selected_;
  detail_title_->setText(q(t.name));
  set_pill(status_pill_, q(t.status), q(status_tone(t.status)));
  cancel_btn_->setEnabled(can_cancel(t.status));
  QStringList lines;
  lines << q(t.instruction) << QString();
  lines << QStringLiteral("Target: %1  ·  workspace: %2").arg(q(target_text(t)), q(t.workspace));
  lines << QStringLiteral("Fires at: %1  ·  next: %2  ·  last: %3")
               .arg(or_dash(t.fire_at), or_dash(t.next_fire_at), or_dash(t.last_fired_at));
  lines << QStringLiteral("Cadence: %1  ·  attempts %2 of %3  ·  reply within %4 s")
               .arg(q(cadence_text(t.repeat_interval_secs)))
               .arg(t.attempts)
               .arg(t.max_attempts)
               .arg(t.response_timeout_secs);
  lines << QStringLiteral("Deadline: %1  ·  budget: %2").arg(or_dash(t.deadline), q(budget_text(t)));
  if (t.gates.empty()) {
    lines << QStringLiteral("Gates: none");
  } else {
    lines << QStringLiteral("Gates (%1 of):").arg(t.gate_combinator == "any" ? "any" : "all");
    for (const auto& g : t.gates) lines << QStringLiteral("  - ") + q(g);
  }
  lines << QStringLiteral("Created by %1 at %2  ·  %3").arg(q(t.created_by), or_dash(t.created_at), q(t.id));
  detail_label_->setText(lines.join('\n'));
}

void CaScheduleWidget::post(const QString& path, const std::string& body, const QString& label,
                            bool trigger) {
  if (!api_) return;
  result_label_->setText(label + QStringLiteral("..."));
  api_->send(rp::dashboard::ApiRequest{"POST", path, QByteArray::fromStdString(body),
                                       "application/json", {}, 60000, true},
             this, [this, path, label, trigger](const rp::dashboard::ApiResponse& res) {
               ProblemBanner& target = trigger ? trigger_banner_ : banner_;
               if (!res.ok) {
                 result_label_->clear();
                 target.show_reply(res.status, server_error_of(res), res.transport_error);
                 return;
               }
               target.clear();
               if (trigger) {
                 TriggerStatus status;
                 if (parse_trigger(res.raw_body.toStdString(), status)) {
                   ++trigger_gen_;  // newer than any status GET still out
                   show_trigger(status);
                 }
                 result_label_->setText(label);
                 return;
               }
               std::vector<TickOutcome> outcomes;
               if (path.endsWith(QStringLiteral("/tick")) &&
                   parse_tick(res.raw_body.toStdString(), outcomes)) {
                 result_label_->setText(q(tick_summary(outcomes)));
               } else {
                 result_label_->setText(label);
               }
               refresh();
             });
}

CaScheduleScreen::CaScheduleScreen(QWidget* parent) { widget_ = new CaScheduleWidget(parent); }

rp::dashboard::ScreenDescriptor CaScheduleScreen::descriptor() const {
  return {kScreenId, "Schedule", "Agents", "Scheduled goals, the manual tick and the systemd trigger"};
}

void CaScheduleScreen::attach(const rp::dashboard::ScreenContext& ctx) { widget_->set_api(ctx.api); }

void CaScheduleScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->refresh(); }

std::vector<rp::dashboard::ScreenCommand> CaScheduleScreen::commands() {
  return {{"ca-schedule.refresh", "Refresh scheduled goals", "Schedule", "",
           "schedule goals trigger timer refresh", [w = widget_]() { w->refresh(); }}};
}

}  // namespace rp::dashboard::ca_schedule
