// Qt 6 Widgets Training screen (#229).
#include "training_screen.hpp"

#include <QApplication>
#include <QClipboard>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidgetItem>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QScrollArea>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <utility>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::training {

TrainingWidget::TrainingWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void TrainingWidget::set_control_endpoint(const QString& base_url) {
  base_url_ = base_url.endsWith(QLatin1Char('/')) ? base_url.left(base_url.size() - 1) : base_url;
}

QString TrainingWidget::dataset_dir() const { return dataset_edit_->text(); }

void TrainingWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the pinned training plan…"));
  ++in_flight_;
  get_json(QStringLiteral("/training"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    TrainingPlan parsed;
    if (!parse_training_plan_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /training"));
      return;
    }
    plan_ = std::move(parsed);
    rebuild_plan_card();
    dataset_edit_->setText(QString::fromStdString(plan_.dataset_dir));
    load_browse(dataset_edit_->text());
    emit plan_loaded();
  });
  ++in_flight_;
  get_json(QStringLiteral("/training/networks"), [this](const QByteArray& body) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    std::vector<NetworkVariant> parsed;
    if (!parse_networks_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /training/networks"));
      return;
    }
    networks_ = std::move(parsed);
    rebuild_network_cards();
    emit networks_loaded(static_cast<int>(networks_.size()));
    if (plan_.output_name.empty() && networks_.empty()) {
      status_strip_->set_empty(QStringLiteral("No pinned training plan"),
                               QStringLiteral("The plan comes from pipeline/src/train/lora; run a "
                                              "training setup to populate it."));
    }
  });
  load_workbench_runs();
}

void TrainingWidget::build_ui() {
  auto* root = new QVBoxLayout(this);
  auto* intro = new QLabel(
      QStringLiteral("Pinned LoRA plans, dataset browser, and Workbench L2 train / fine-tune launch & live monitor."),
      this);
  root->addWidget(intro);

  auto* columns = new QHBoxLayout();
  root->addLayout(columns, /*stretch*/ 1);

  auto* left_scroll = new QScrollArea(this);
  left_scroll->setWidgetResizable(true);
  auto* left = new QWidget(left_scroll);
  left->setLayout(new QVBoxLayout(left));
  networks_host_ = left;
  left_scroll->setWidget(left);
  columns->addWidget(left_scroll, /*stretch*/ 2);

  auto* right = new QWidget(this);
  auto* right_layout = new QVBoxLayout(right);
  plan_host_ = new QWidget(right);
  plan_host_->setLayout(new QVBoxLayout(plan_host_));
  right_layout->addWidget(plan_host_, /*stretch*/ 1);

  auto* dataset_group = new QFrame(right);
  dataset_group->setFrameShape(QFrame::StyledPanel);
  auto* dataset_layout = new QVBoxLayout(dataset_group);
  dataset_layout->addWidget(new QLabel(QStringLiteral("Dataset"), dataset_group));
  auto* dataset_row = new QHBoxLayout();
  dataset_edit_ = new QLineEdit(dataset_group);
  auto* browse_button = new QPushButton(QStringLiteral("Browse"), dataset_group);
  dataset_row->addWidget(dataset_edit_, /*stretch*/ 1);
  dataset_row->addWidget(browse_button);
  dataset_layout->addLayout(dataset_row);
  browse_path_label_ = new QLabel(dataset_group);
  browse_path_label_->setStyleSheet(QStringLiteral("color: #8a8078;"));
  dataset_layout->addWidget(browse_path_label_);
  directories_list_ = new QListWidget(dataset_group);
  dataset_layout->addWidget(directories_list_, /*stretch*/ 1);
  right_layout->addWidget(dataset_group, /*stretch*/ 1);
  columns->addWidget(right, /*stretch*/ 1);

  // Workbench L2 Live Runs (train / finetune launch + log/metric/checkpoint stream).
  auto* wb_group = new QFrame(this);
  wb_group->setFrameShape(QFrame::StyledPanel);
  auto* wb_layout = new QVBoxLayout(wb_group);
  auto* wb_title = new QLabel(QStringLiteral("<b>Workbench L2 Runs</b> (train / finetune launch & live stream)"), wb_group);
  wb_layout->addWidget(wb_title);

  auto* wb_controls = new QHBoxLayout();
  wb_kind_combo_ = new QComboBox(wb_group);
  wb_kind_combo_->addItems({QStringLiteral("train"), QStringLiteral("finetune")});
  wb_name_edit_ = new QLineEdit(wb_group);
  wb_name_edit_->setPlaceholderText(QStringLiteral("run-name"));
  wb_name_edit_->setText(QStringLiteral("train-run"));
  wb_gpu_check_ = new QCheckBox(QStringLiteral("GPU"), wb_group);
  wb_gpu_check_->setChecked(false);
  wb_slot_spin_ = new QSpinBox(wb_group);
  wb_slot_spin_->setRange(0, 7);
  wb_slot_spin_->setPrefix(QStringLiteral("slot "));
  wb_dry_run_check_ = new QCheckBox(QStringLiteral("Dry-run"), wb_group);
  wb_dry_run_check_->setChecked(true);
  wb_overrides_edit_ = new QLineEdit(wb_group);
  wb_overrides_edit_->setPlaceholderText(QStringLiteral("Hydra overrides (space-separated)"));
  wb_launch_btn_ = new QPushButton(QStringLiteral("Launch"), wb_group);
  wb_stop_btn_ = new QPushButton(QStringLiteral("Stop"), wb_group);
  auto* wb_refresh_btn = new QPushButton(QStringLiteral("Refresh"), wb_group);
  wb_controls->addWidget(wb_kind_combo_);
  wb_controls->addWidget(wb_name_edit_, 1);
  wb_controls->addWidget(wb_gpu_check_);
  wb_controls->addWidget(wb_slot_spin_);
  wb_controls->addWidget(wb_dry_run_check_);
  wb_controls->addWidget(wb_overrides_edit_, 2);
  wb_controls->addWidget(wb_launch_btn_);
  wb_controls->addWidget(wb_stop_btn_);
  wb_controls->addWidget(wb_refresh_btn);
  wb_layout->addLayout(wb_controls);

  auto* wb_body = new QHBoxLayout();
  wb_runs_list_ = new QListWidget(wb_group);
  wb_runs_list_->setMaximumHeight(150);
  wb_body->addWidget(wb_runs_list_, 1);

  auto* wb_tabs = new QTabWidget(wb_group);
  wb_tabs->setMaximumHeight(160);
  wb_logs_view_ = new QPlainTextEdit(wb_tabs);
  wb_logs_view_->setReadOnly(true);
  wb_metrics_list_ = new QListWidget(wb_tabs);
  wb_ckpts_list_ = new QListWidget(wb_tabs);
  wb_tabs->addTab(wb_logs_view_, QStringLiteral("Logs"));
  wb_tabs->addTab(wb_metrics_list_, QStringLiteral("Metrics"));
  wb_tabs->addTab(wb_ckpts_list_, QStringLiteral("Checkpoints"));
  wb_body->addWidget(wb_tabs, 2);
  wb_layout->addLayout(wb_body);
  root->addWidget(wb_group);

  wb_poll_timer_ = new QTimer(this);
  wb_poll_timer_->setInterval(1500);
  connect(wb_poll_timer_, &QTimer::timeout, this, [this] { poll_selected_workbench_run(false); });
  connect(wb_launch_btn_, &QPushButton::clicked, this, [this] { launch_workbench_run(); });
  connect(wb_stop_btn_, &QPushButton::clicked, this, [this] { stop_selected_workbench_run(); });
  connect(wb_refresh_btn, &QPushButton::clicked, this, [this] { load_workbench_runs(); });
  connect(wb_runs_list_, &QListWidget::currentRowChanged, this, [this](int row) {
    if (row < 0 || row >= static_cast<int>(wb_runs_.size())) return;
    selected_wb_run_id_ = wb_runs_[static_cast<size_t>(row)].id;
    poll_selected_workbench_run(true);
  });

  status_label_ = new QLabel(this);
  root->addWidget(status_label_);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  root->insertWidget(0, status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });

  connect(browse_button, &QPushButton::clicked, this, [this] {
    const QString path = dataset_edit_->text().isEmpty() ? browse_path_label_->text()
                                                         : dataset_edit_->text();
    load_browse(path);
  });
  connect(directories_list_, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
    const QString next =
        QString::fromStdString(join_browse_path(browse_path_label_->text().toStdString(),
                                                item->text().toStdString()));
    dataset_edit_->setText(next);
    load_browse(next);
  });
  connect(this, &TrainingWidget::error_occurred, this,
          [this](const QString& msg) { status_label_->setText(msg); });
}

void TrainingWidget::rebuild_network_cards() {
  QLayout* layout = networks_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Network plans"), networks_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  for (const NetworkVariant& variant : networks_) {
    auto* card = new QFrame(networks_host_);
    card->setFrameShape(QFrame::StyledPanel);
    auto* card_layout = new QVBoxLayout(card);
    auto* header = new QLabel(
        QStringLiteral("<b>%1</b> — %2")
            .arg(QString::fromStdString(variant.id),
                 variant.available ? QStringLiteral("available")
                                   : QStringLiteral("unavailable")),
        card);
    card_layout->addWidget(header);
    card_layout->addWidget(new QLabel(QStringLiteral("%1 · dim %2 / alpha %3")
                                          .arg(QString::fromStdString(variant.module))
                                          .arg(variant.dim)
                                          .arg(variant.alpha),
                                      card));
    if (!variant.available)
      card_layout->addWidget(new QLabel(QString::fromStdString(variant.reason), card));
    auto* command = new QPlainTextEdit(QString::fromStdString(variant.command), card);
    command->setReadOnly(true);
    command->setMaximumHeight(56);
    card_layout->addWidget(command);
    auto* copy = new QPushButton(QStringLiteral("Copy command"), card);
    card_layout->addWidget(copy);
    connect(copy, &QPushButton::clicked, this, [this, variant] {
      QApplication::clipboard()->setText(QString::fromStdString(variant.command));
      status_label_->setText(QStringLiteral("Copied %1 command.").arg(QString::fromStdString(variant.id)));
    });
    card_layout->addWidget(new QLabel(QString::fromStdString(variant.note), card));
    layout->addWidget(card);
  }
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
}

void TrainingWidget::rebuild_plan_card() {
  QLayout* layout = plan_host_->layout();
  while (QLayoutItem* item = layout->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  auto* title = new QLabel(QStringLiteral("Plan"), plan_host_);
  title->setStyleSheet(QStringLiteral("font-weight: bold;"));
  layout->addWidget(title);
  layout->addWidget(new QLabel(
      QStringLiteral("<b>%1</b> · %2px · %3 epochs · %4 repeats")
          .arg(QString::fromStdString(plan_.output_name))
          .arg(plan_.resolution)
          .arg(plan_.epochs)
          .arg(plan_.repeats),
      plan_host_));
  auto* badges = new QLabel(
      QStringLiteral("checkpoint: %1 · trainer: %2 · dataset: %3 · sd-scripts %4")
          .arg(plan_.checkpoint_present ? QStringLiteral("on disk")
                                        : QStringLiteral("missing"))
          .arg(plan_.trainer_present ? QStringLiteral("present") : QStringLiteral("missing"))
          .arg(plan_.dataset_present ? QStringLiteral("present") : QStringLiteral("missing"))
          .arg(QString::fromStdString(plan_.sd_scripts_commit.substr(0, 12))),
      plan_host_);
  layout->addWidget(badges);
  auto* command = new QPlainTextEdit(QString::fromStdString(plan_.command), plan_host_);
  command->setReadOnly(true);
  command->setMaximumHeight(56);
  layout->addWidget(command);
  auto* copy = new QPushButton(QStringLiteral("Copy plan command"), plan_host_);
  layout->addWidget(copy);
  connect(copy, &QPushButton::clicked, this, [this] {
    QApplication::clipboard()->setText(QString::fromStdString(plan_.command));
    status_label_->setText(QStringLiteral("Copied pinned plan command."));
  });
  for (const std::string& note : plan_.notes) {
    auto* row = new QLabel(QStringLiteral("• ") + QString::fromStdString(note), plan_host_);
    row->setWordWrap(true);
    layout->addWidget(row);
  }
  layout->addWidget(new QLabel(QStringLiteral("This screen does not start training."), plan_host_));
  qobject_cast<QBoxLayout*>(layout)->addStretch(1);
}

void TrainingWidget::rebuild_browse_list() {
  directories_list_->clear();
  for (const std::string& directory : browse_.directories)
    directories_list_->addItem(QString::fromStdString(directory));
  browse_path_label_->setText(QString::fromStdString(browse_.path));
}

void TrainingWidget::load_browse(const QString& path) {
  get_json(QString::fromStdString(browse_url(path.toStdString())), [this](const QByteArray& body) {
    BrowseResult parsed;
    if (!parse_browse_json(QString::fromUtf8(body).toStdString(), parsed)) {
      emit error_occurred(QStringLiteral("could not parse /browse"));
      return;
    }
    browse_ = std::move(parsed);
    rebuild_browse_list();
    emit browse_loaded(static_cast<int>(browse_.directories.size()));
  });
}

void TrainingWidget::get_json(const QString& path, std::function<void(const QByteArray&)> on_ok,
                              bool optional) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  QNetworkReply* reply = nam_.get(request);
  connect(reply, &QNetworkReply::finished, this,
          [this, reply, path, optional, on_ok = std::move(on_ok)] {
            const QByteArray body = reply->readAll();
            const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            reply->deleteLater();
            if (status >= 200 && status < 300) {
              on_ok(body);
            } else if (!optional) {
              in_flight_ = 0;
              const QString msg = status > 0
                  ? QStringLiteral("GET %1 failed (HTTP %2)").arg(path).arg(status)
                  : QStringLiteral("Cannot reach the control server (%1)").arg(reply->errorString());
              // Connection-level failures and 5xx paint the strip; plain 4xx on an
              // optional resource stays a local notice only (#252).
              if (status == 0 || status >= 500) status_strip_->set_error(msg);
              emit error_occurred(msg);
            }
          });
}

void TrainingWidget::post_json(const QString& path, const std::string& json_body,
                               std::function<void(const QByteArray&)> on_ok) {
  QNetworkRequest request{QUrl(base_url_ + path)};
  request.setHeader(QNetworkRequest::ContentTypeHeader,
                    QStringLiteral("application/json; charset=utf-8"));
  QNetworkReply* reply = nam_.post(request, QByteArray::fromStdString(json_body));
  connect(reply, &QNetworkReply::finished, this,
          [this, reply, path, on_ok = std::move(on_ok)] {
            const QByteArray body = reply->readAll();
            const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            reply->deleteLater();
            if (status >= 200 && status < 300) {
              on_ok(body);
            } else {
              const QString msg = status > 0
                  ? QStringLiteral("POST %1 failed (HTTP %2)").arg(path).arg(status)
                  : QStringLiteral("Cannot reach the control server (%1)").arg(reply->errorString());
              status_label_->setText(msg);
              emit error_occurred(msg);
            }
          });
}

void TrainingWidget::rebuild_wb_runs_list() {
  wb_runs_list_->blockSignals(true);
  wb_runs_list_->clear();
  int select_row = -1;
  for (size_t i = 0; i < wb_runs_.size(); ++i) {
    const auto& r = wb_runs_[i];
    const QString gpu_tag = r.gpu
        ? QStringLiteral(" [GPU:%1]").arg(r.gpu_slot)
        : QStringLiteral(" [CPU]");
    wb_runs_list_->addItem(
        QStringLiteral("[%1] %2 · %3%4 (ckpts: %5)")
            .arg(QString::fromStdString(r.status),
                 QString::fromStdString(r.kind),
                 QString::fromStdString(r.name),
                 gpu_tag)
            .arg(r.checkpoint_count));
    if (r.id == selected_wb_run_id_) select_row = static_cast<int>(i);
  }
  if (select_row >= 0) {
    wb_runs_list_->setCurrentRow(select_row);
  } else if (!wb_runs_.empty() && selected_wb_run_id_.empty()) {
    selected_wb_run_id_ = wb_runs_[0].id;
    wb_runs_list_->setCurrentRow(0);
  }
  wb_runs_list_->blockSignals(false);
}

void TrainingWidget::load_workbench_runs() {
  get_json(QStringLiteral("/workbench/runs?kind=train,finetune"),
           [this](const QByteArray& body) {
             std::vector<WorkbenchRunSummary> parsed;
             if (!parse_workbench_runs_json(QString::fromUtf8(body).toStdString(), parsed)) return;
             wb_runs_ = std::move(parsed);
             rebuild_wb_runs_list();
             emit workbench_runs_loaded(static_cast<int>(wb_runs_.size()));
             if (!selected_wb_run_id_.empty()) {
               poll_selected_workbench_run(true);
             }
           },
           /*optional=*/true);
}

void TrainingWidget::poll_selected_workbench_run(bool reset_cursors) {
  if (selected_wb_run_id_.empty()) return;
  if (reset_cursors) {
    wb_log_seq_ = 0;
    wb_metric_seq_ = 0;
    wb_ckpt_seq_ = 0;
    wb_logs_view_->clear();
    wb_metrics_list_->clear();
    wb_ckpts_list_->clear();
  }
  const QString path =
      QStringLiteral("/workbench/runs/%1?since_log=%2&since_metric=%3&since_checkpoint=%4")
          .arg(QString::fromStdString(selected_wb_run_id_))
          .arg(wb_log_seq_)
          .arg(wb_metric_seq_)
          .arg(wb_ckpt_seq_);
  get_json(path,
           [this](const QByteArray& body) {
             WorkbenchRunDetail detail;
             if (!parse_workbench_run_detail_json(QString::fromUtf8(body).toStdString(), detail)) {
               return;
             }
             wb_log_seq_ = detail.next_log_seq;
             wb_metric_seq_ = detail.next_metric_seq;
             wb_ckpt_seq_ = detail.next_checkpoint_seq;
             for (const auto& l : detail.logs) {
               wb_logs_view_->appendPlainText(QString::fromStdString(l.line));
             }
             for (const auto& m : detail.metrics) {
               const QString prefix = m.step >= 0
                   ? QStringLiteral("step %1: ").arg(m.step)
                   : QString();
               wb_metrics_list_->addItem(prefix + QString::fromStdString(m.summary));
             }
             for (const auto& c : detail.checkpoints) {
               const QString prefix = c.step >= 0
                   ? QStringLiteral("step %1 · ").arg(c.step)
                   : QString();
               wb_ckpts_list_->addItem(prefix + QString::fromStdString(c.path));
             }
             if (is_terminal_run_status(detail.summary.status)) {
               wb_poll_timer_->stop();
             } else if (!wb_poll_timer_->isActive()) {
               wb_poll_timer_->start();
             }
           },
           /*optional=*/true);
}

void TrainingWidget::launch_workbench_run() {
  const std::string kind = wb_kind_combo_->currentText().toStdString();
  const std::string name = wb_name_edit_->text().trimmed().isEmpty()
      ? (kind + "-run")
      : wb_name_edit_->text().trimmed().toStdString();
  std::vector<std::string> overrides;
  for (const QString& tok :
       wb_overrides_edit_->text().split(QLatin1Char(' '), Qt::SkipEmptyParts)) {
    overrides.push_back(tok.toStdString());
  }
  const std::string payload = build_workbench_launch_payload(
      kind, name, wb_gpu_check_->isChecked(), wb_slot_spin_->value(),
      wb_dry_run_check_->isChecked(), overrides);
  post_json(QStringLiteral("/workbench/runs"), payload, [this](const QByteArray& body) {
    WorkbenchRunDetail detail;
    if (parse_workbench_run_detail_json(QString::fromUtf8(body).toStdString(), detail)) {
      selected_wb_run_id_ = detail.summary.id;
      status_label_->setText(
          QStringLiteral("Launched workbench run %1 (%2).")
              .arg(QString::fromStdString(detail.summary.name),
                   QString::fromStdString(detail.summary.id)));
      load_workbench_runs();
    }
  });
}

void TrainingWidget::stop_selected_workbench_run() {
  if (selected_wb_run_id_.empty()) return;
  const QString path =
      QStringLiteral("/workbench/runs/%1/stop").arg(QString::fromStdString(selected_wb_run_id_));
  post_json(path, "{}", [this](const QByteArray&) {
    status_label_->setText(QStringLiteral("Requested stop for run %1.")
                               .arg(QString::fromStdString(selected_wb_run_id_)));
    load_workbench_runs();
  });
}

#if RP_TRAINING_HAS_SCREEN_IFACE
TrainingScreen::TrainingScreen(QWidget* parent) : widget_(new TrainingWidget(parent)) {}

rp::dashboard::ScreenDescriptor TrainingScreen::descriptor() const {
  return {"training", "Training", "Creation & Pipeline",
          "Pinned LoRA training plan and network variants; the dashboard never starts a run."};
}

void TrainingScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  (void)ctx;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(QString::fromStdString(ctx.api->base_url().origin));
  }
#endif
}

void TrainingScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
  (void)request;
  widget_->reload();
}
#endif

}  // namespace rp::dashboard::training
