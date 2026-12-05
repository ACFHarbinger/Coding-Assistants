#include "jobs_screen.hpp"

#include <QEvent>
#include <QFile>
#include <QFileDialog>
#include <QFont>
#include <QFormLayout>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPixmap>
#include <QRandomGenerator>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QSplitter>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::jobs {

namespace {

QNetworkRequest make_req(const QString& base_url,
                         const QString& path,
                         const QString& auth_header,
                         const QByteArray& content_type = {}) {
  QString base = base_url;
  while (base.endsWith('/')) base.chop(1);
  const QString clean = path.startsWith('/') ? path : ("/" + path);
  QNetworkRequest req(QUrl(base + clean));
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setRawHeader("Cache-Control", "no-store");
  if (!content_type.isEmpty()) {
    req.setHeader(QNetworkRequest::ContentTypeHeader, content_type);
  }
  if (!auth_header.isEmpty()) {
    req.setRawHeader("Authorization", auth_header.toUtf8());
  }
  return req;
}

QString reply_error(QNetworkReply* reply, const QByteArray& body) {
  json_lite::Value v;
  if (!body.isEmpty() && json_lite::parse(std::string_view(body.constData(), body.size()), v) &&
      v.is_object()) {
    const std::string err = v.string_or("error");
    if (!err.empty()) return QString::fromStdString(err);
  }
  const int st = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
  return st > 0 ? QString("HTTP %1: %2").arg(st).arg(reply->errorString()) : reply->errorString();
}

}  // namespace

JobQueueWidget::JobQueueWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  refresh_list();
  refresh_selected_panel();
}

void JobQueueWidget::build_ui() {
  auto* outer = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  outer->insertWidget(0, status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  outer->setContentsMargins(8, 8, 8, 8);
  outer->setSpacing(6);

  auto* top = new QHBoxLayout();
  auto* subtitle = new QLabel("Queue ComfyUI jobs, attach PNGs, crop/rotate, rate, and Keep/Reject", this);
  subtitle->setObjectName("mutedLabel");
  subtitle->setWordWrap(true);
  top->addWidget(subtitle, 1);
  auto* reload_btn = new QPushButton("Reload", this);
  reload_btn->setToolTip(QStringLiteral("Reload the job queue (F5)"));
  top->addWidget(reload_btn);
  outer->addLayout(top);

  feedback_label_ = new QLabel(this);
  feedback_label_->setWordWrap(true);
  feedback_label_->hide();
  outer->addWidget(feedback_label_);

  splitter_ = new QSplitter(Qt::Horizontal, this);
  auto* split = splitter_;

  // 1. Left column: Queue new job.
  auto* left_box = new QGroupBox("Queue job", split);
  left_box->setMinimumWidth(180);
  auto* lf = new QVBoxLayout(left_box);
  auto* form = new QFormLayout();
  form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);
  workflow_combo_ = new QComboBox(left_box);
  workflow_combo_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  workflow_combo_->setMinimumContentsLength(18);
  workflow_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  asset_edit_ = new QLineEdit(left_box);
  asset_edit_->setPlaceholderText("card.advance.art");

  auto* seed_row = new QHBoxLayout();
  seed_spin_ = new QSpinBox(left_box);
  seed_spin_->setRange(0, 2147483647);
  seed_spin_->setValue(1);
  auto* rand_btn = new QPushButton("Randomize", left_box);
  seed_row->addWidget(seed_spin_, 1);
  seed_row->addWidget(rand_btn);

  prompt_edit_ = new QPlainTextEdit(left_box);
  prompt_edit_->setPlaceholderText("masterpiece, anime style, cel shaded…");
  prompt_edit_->setMaximumHeight(120);

  form->addRow("Workflow", workflow_combo_);
  form->addRow("Asset id", asset_edit_);
  form->addRow("Seed", seed_row);
  form->addRow("Prompt", prompt_edit_);
  lf->addLayout(form);

  queue_btn_ = new QPushButton("Queue job", left_box);
  lf->addWidget(queue_btn_);
  lf->addStretch(1);

  // 2. Middle column: Jobs list + filters.
  auto* mid_box = new QGroupBox("Jobs", split);
  mid_box->setMinimumWidth(200);
  auto* ml = new QVBoxLayout(mid_box);
  auto* filter_row = new QHBoxLayout();
  jobs_count_label_ = new QLabel(QString::fromStdString(format_showing_count(0, 0)), mid_box);
  jobs_count_label_->setObjectName(QStringLiteral("mutedLabel"));
  filter_combo_ = new QComboBox(mid_box);
  filter_combo_->addItem("All", static_cast<int>(JobFilter::All));
  filter_combo_->addItem("Pending", static_cast<int>(JobFilter::Pending));
  filter_combo_->addItem("Kept", static_cast<int>(JobFilter::Kept));
  filter_combo_->addItem("Rejected", static_cast<int>(JobFilter::Rejected));
  filter_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  filter_combo_->setMinimumContentsLength(8);
  sort_combo_ = new QComboBox(mid_box);
  sort_combo_->addItem("Newest", "newest");
  sort_combo_->addItem("Oldest", "oldest");
  sort_combo_->addItem("Rating (high)", "rating_desc");
  sort_combo_->addItem("Title (A–Z)", "title_asc");
  sort_combo_->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  sort_combo_->setMinimumContentsLength(10);
  filter_row->addWidget(filter_combo_);
  filter_row->addWidget(sort_combo_);
  filter_row->addStretch(1);
  filter_row->addWidget(jobs_count_label_);
  ml->addLayout(filter_row);

  search_edit_ = new QLineEdit(mid_box);
  search_edit_->setPlaceholderText("Filter jobs by asset id, workflow, or hash…");
  search_edit_->setClearButtonEnabled(true);
  ml->addWidget(search_edit_);

  jobs_list_ = new QListWidget(mid_box);
  jobs_list_->setTextElideMode(Qt::ElideRight);
  jobs_list_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  jobs_list_->setToolTip(QStringLiteral("j and k, or Up and Down, move the selection. F5 reloads."));
  ml->addWidget(jobs_list_, 1);

  // 3. Right column: Selected job detail & actions.
  auto* right_scroll = new QScrollArea(split);
  right_scroll->setMinimumWidth(220);
  right_scroll->setFrameShape(QFrame::NoFrame);
  right_scroll->setWidgetResizable(true);
  auto* right_box = new QGroupBox("Selected", right_scroll);
  auto* rl = new QVBoxLayout(right_box);

  empty_detail_label_ = new QLabel(
      "Select a job from the list to attach a PNG, crop, rate, or record a decision.", right_box);
  empty_detail_label_->setWordWrap(true);
  empty_detail_label_->setObjectName("mutedLabel");
  rl->addWidget(empty_detail_label_);

  detail_panel_ = new QWidget(right_box);
  auto* dl = new QVBoxLayout(detail_panel_);
  dl->setContentsMargins(0, 0, 0, 0);
  dl->setSpacing(6);

  selected_header_ = new QLabel(detail_panel_);
  selected_header_->setWordWrap(true);
  selected_meta_ = new QLabel(detail_panel_);
  selected_meta_->setObjectName(QStringLiteral("mutedLabel"));
  selected_meta_->setWordWrap(true);
  {
    QFont meta_font = selected_meta_->font();
    meta_font.setPixelSize(11);
    selected_meta_->setFont(meta_font);
  }
  preview_label_ = new QLabel(detail_panel_);
  preview_label_->setAlignment(Qt::AlignCenter);
  preview_label_->setMinimumHeight(140);
  preview_label_->setStyleSheet("background: #0d1017; border: 1px solid #2c3446;");
  preview_label_->hide();

  upload_btn_ = new QPushButton("Attach PNG…", detail_panel_);

  auto* crop_row = new QHBoxLayout();
  crop_x_ = new QLineEdit(detail_panel_); crop_x_->setPlaceholderText("x");
  crop_y_ = new QLineEdit(detail_panel_); crop_y_->setPlaceholderText("y");
  crop_w_ = new QLineEdit(detail_panel_); crop_w_->setPlaceholderText("w");
  crop_h_ = new QLineEdit(detail_panel_); crop_h_->setPlaceholderText("h");
  crop_row->addWidget(crop_x_);
  crop_row->addWidget(crop_y_);
  crop_row->addWidget(crop_w_);
  crop_row->addWidget(crop_h_);

  rotate_combo_ = new QComboBox(detail_panel_);
  rotate_combo_->addItem("No rotation", -1);
  rotate_combo_->addItem("0", 0);
  rotate_combo_->addItem("90", 90);
  rotate_combo_->addItem("180", 180);
  rotate_combo_->addItem("270", 270);

  auto* edit_row = new QHBoxLayout();
  auto* apply_edit_btn = new QPushButton("Apply edit", detail_panel_);
  auto* undo_btn = new QPushButton("Undo", detail_panel_);
  edit_row->addWidget(apply_edit_btn);
  edit_row->addWidget(undo_btn);

  auto* rate_row = new QHBoxLayout();
  rate_row->addWidget(new QLabel("Overseer rating (1-5):", detail_panel_));
  rating_spin_ = new QSpinBox(detail_panel_);
  rating_spin_->setRange(1, 5);
  rating_spin_->setValue(3);
  rate_row->addWidget(rating_spin_);
  rate_row->addStretch(1);

  note_edit_ = new QPlainTextEdit(detail_panel_);
  note_edit_->setPlaceholderText("Note");
  note_edit_->setMaximumHeight(72);

  auto* decision_row = new QHBoxLayout();
  keep_btn_ = new QPushButton("Keep", detail_panel_);
  reject_btn_ = new QPushButton("Reject", detail_panel_);
  probe_btn_ = new QPushButton("Probe ComfyUI", detail_panel_);
  decision_row->addWidget(keep_btn_);
  decision_row->addWidget(reject_btn_);
  decision_row->addWidget(probe_btn_);

  comfy_output_ = new QLabel(detail_panel_);
  comfy_output_->setWordWrap(true);
  comfy_output_->setObjectName("mutedLabel");
  {
    QFont mono = comfy_output_->font();
    mono.setFamily("monospace");
    comfy_output_->setFont(mono);
  }

  dl->addWidget(selected_header_);
  dl->addWidget(selected_meta_);
  dl->addWidget(preview_label_);
  dl->addWidget(upload_btn_);
  dl->addLayout(crop_row);
  dl->addWidget(rotate_combo_);
  dl->addLayout(edit_row);
  dl->addLayout(rate_row);
  dl->addWidget(note_edit_);
  dl->addLayout(decision_row);
  dl->addWidget(comfy_output_);
  dl->addStretch(1);

  rl->addWidget(detail_panel_);
  right_scroll->setWidget(right_box);

  split->setChildrenCollapsible(true);
  split->setStretchFactor(0, 1);
  split->setStretchFactor(1, 1);
  split->setStretchFactor(2, 2);
  rp::dashboard::common::LayoutStore::bind_splitter("jobs", "main", split, {310, 330, 460});
  outer->addWidget(split, 1);

  // Workbench L2 Runs monitor (solver, comfyui, train, finetune).
  auto* wb_box = new QGroupBox("Workbench L2 Runs (Solver / ComfyUI / Train)", this);
  auto* wb_l = new QVBoxLayout(wb_box);
  wb_l->setSpacing(6);
  auto* wb_bar = new QHBoxLayout();
  wb_kind_combo_ = new QComboBox(wb_box);
  wb_kind_combo_->addItems({"solver", "comfyui", "train", "finetune"});
  wb_name_edit_ = new QLineEdit(wb_box);
  wb_name_edit_->setPlaceholderText("run-name");
  wb_name_edit_->setText("solver-run");
  wb_name_edit_->setMinimumWidth(72);
  wb_name_edit_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
  wb_gpu_check_ = new QCheckBox("GPU", wb_box);
  wb_gpu_check_->setChecked(false);
  wb_slot_spin_ = new QSpinBox(wb_box);
  wb_slot_spin_->setRange(0, 7);
  wb_slot_spin_->setPrefix("slot ");
  wb_dry_run_check_ = new QCheckBox("Dry-run", wb_box);
  wb_dry_run_check_->setChecked(true);
  auto* wb_launch_btn = new QPushButton("Launch", wb_box);
  auto* wb_stop_btn = new QPushButton("Stop", wb_box);
  auto* wb_refresh_btn = new QPushButton("Refresh", wb_box);
  wb_bar->addWidget(wb_kind_combo_);
  wb_bar->addWidget(wb_name_edit_, 1);
  wb_bar->addWidget(wb_gpu_check_);
  wb_bar->addWidget(wb_slot_spin_);
  wb_bar->addWidget(wb_dry_run_check_);
  wb_bar->addWidget(wb_launch_btn);
  wb_bar->addWidget(wb_stop_btn);
  wb_bar->addWidget(wb_refresh_btn);
  wb_l->addLayout(wb_bar);

  auto* wb_body = new QHBoxLayout();
  wb_runs_list_ = new QListWidget(wb_box);
  wb_runs_list_->setMaximumHeight(130);
  wb_body->addWidget(wb_runs_list_, 1);

  auto* wb_tabs = new QTabWidget(wb_box);
  wb_tabs->setMaximumHeight(140);
  wb_logs_view_ = new QPlainTextEdit(wb_tabs);
  wb_logs_view_->setReadOnly(true);
  wb_metrics_list_ = new QListWidget(wb_tabs);
  wb_ckpts_list_ = new QListWidget(wb_tabs);
  wb_tabs->addTab(wb_logs_view_, "Logs");
  wb_tabs->addTab(wb_metrics_list_, "Metrics");
  wb_tabs->addTab(wb_ckpts_list_, "Checkpoints");
  wb_body->addWidget(wb_tabs, 2);
  wb_l->addLayout(wb_body);
  outer->addWidget(wb_box);

  wb_poll_timer_ = new QTimer(this);
  wb_poll_timer_->setInterval(1500);
  connect(wb_poll_timer_, &QTimer::timeout, this,
          [this]() { poll_selected_workbench_job(false); });
  connect(wb_launch_btn, &QPushButton::clicked, this, &JobQueueWidget::launch_workbench_job);
  connect(wb_stop_btn, &QPushButton::clicked, this, &JobQueueWidget::stop_selected_workbench_job);
  connect(wb_refresh_btn, &QPushButton::clicked, this, &JobQueueWidget::load_workbench_jobs);
  connect(wb_runs_list_, &QListWidget::currentRowChanged, this, [this](int row) {
    if (row < 0 || row >= static_cast<int>(wb_jobs_.size())) return;
    selected_wb_id_ = wb_jobs_[static_cast<size_t>(row)].id;
    poll_selected_workbench_job(true);
  });

  restoring_layout_ = true;
  {
    using rp::dashboard::common::LayoutStore;
    const int saved_f = LayoutStore::load_filter_int("jobs", "status", static_cast<int>(JobFilter::All));
    if (int idx = filter_combo_->findData(saved_f); idx >= 0) {
      filter_combo_->setCurrentIndex(idx);
      filter_ = static_cast<JobFilter>(saved_f);
    }
    search_edit_->setText(LayoutStore::load_filter_string("jobs", "search", ""));
    const QString saved_sort = LayoutStore::load_sort_string("jobs", "order", "newest");
    if (int idx = sort_combo_->findData(saved_sort); idx >= 0) {
      sort_combo_->setCurrentIndex(idx);
    }
  }
  restoring_layout_ = false;

  // Wiring.
  connect(reload_btn, &QPushButton::clicked, this, &JobQueueWidget::reload);
  connect(rand_btn, &QPushButton::clicked, this, [this]() {
    seed_spin_->setValue(static_cast<int>(QRandomGenerator::global()->bounded(100000000, 999999999)));
  });
  connect(queue_btn_, &QPushButton::clicked, this, &JobQueueWidget::queue_job);
  connect(filter_combo_, &QComboBox::currentIndexChanged, this, [this](int idx) {
    filter_ = static_cast<JobFilter>(filter_combo_->itemData(idx).toInt());
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_int("jobs", "status", static_cast<int>(filter_));
    }
    refresh_list();
  });
  connect(sort_combo_, &QComboBox::currentIndexChanged, this, [this](int) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_sort_string("jobs", "order",
                                                           sort_combo_->currentData().toString());
    }
    refresh_list();
  });
  connect(search_edit_, &QLineEdit::textChanged, this, [this](const QString& text) {
    if (!restoring_layout_) {
      rp::dashboard::common::LayoutStore::save_filter_string("jobs", "search", text);
    }
    refresh_list();
  });
  connect(jobs_list_, &QListWidget::currentRowChanged, this, [this](int row) {
    if (row < 0) return;
    QListWidgetItem* item = jobs_list_->item(row);
    if (!item) return;
    select_job(item->data(Qt::UserRole).toString().toStdString());
  });
  connect(upload_btn_, &QPushButton::clicked, this, &JobQueueWidget::upload_png_file);
  connect(apply_edit_btn, &QPushButton::clicked, this, &JobQueueWidget::apply_edit);
  connect(undo_btn, &QPushButton::clicked, this, &JobQueueWidget::undo_edit);
  connect(keep_btn_, &QPushButton::clicked, this, &JobQueueWidget::keep_selected);
  connect(reject_btn_, &QPushButton::clicked, this, &JobQueueWidget::reject_selected);
  connect(probe_btn_, &QPushButton::clicked, this, &JobQueueWidget::probe_comfy);

  // F5 is delivered here when this widget is shown on its own. Inside the
  // dashboard shell the window shortcut calls reload() and consumes the key,
  // so a second QShortcut would make that shell binding ambiguous.
  installEventFilter(this);
  const auto watched = findChildren<QWidget*>();
  for (QWidget* child : watched) child->installEventFilter(this);
}

void JobQueueWidget::set_control_endpoint(const QString& base_url, const QString& auth_header) {
  base_url_ = base_url;
  auth_header_ = auth_header;
}

void JobQueueWidget::set_status_callback(std::function<void(const std::string&)> cb) {
  status_cb_ = std::move(cb);
}

void JobQueueWidget::set_feedback(const QString& msg, bool is_error) {
  feedback_label_->setText(msg);
  feedback_label_->setStyleSheet(is_error ? "color: #eb3b5a;" : "color: #26de81;");
  feedback_label_->setVisible(!msg.isEmpty());
  if (is_error) emit error_occurred(msg);
  else if (status_cb_ && !msg.isEmpty()) status_cb_(msg.toStdString());
}

void JobQueueWidget::set_workflows(const std::vector<std::string>& workflows) {
  workflows_ = workflows;
  const QString prev = workflow_combo_->currentText();
  workflow_combo_->clear();
  for (const auto& wf : workflows_) {
    workflow_combo_->addItem(QString::fromStdString(wf));
  }
  const int idx = workflow_combo_->findText(prev);
  if (idx >= 0) workflow_combo_->setCurrentIndex(idx);
  emit workflows_loaded(static_cast<int>(workflows_.size()));
}

void JobQueueWidget::set_jobs(const std::vector<JobRecord>& jobs) {
  jobs_ = jobs;
  refresh_list();
  refresh_selected_panel();
  emit jobs_loaded(static_cast<int>(jobs_.size()));
}

void JobQueueWidget::select_job(const std::string& job_id) {
  selected_id_ = job_id;
  refresh_selected_panel();
  load_selected_image();
}

const JobRecord* JobQueueWidget::find_selected() const {
  for (const auto& j : jobs_) {
    if (j.id == selected_id_) return &j;
  }
  return nullptr;
}

QSize JobQueueWidget::minimumSizeHint() const {
  QSize hint = QWidget::minimumSizeHint();
  if (hint.width() > 1080) hint.setWidth(1080);
  return hint;
}

void JobQueueWidget::move_job_selection(int delta) {
  if (!jobs_list_ || jobs_list_->count() == 0 || delta == 0) return;
  int row = jobs_list_->currentRow();
  if (row < 0) {
    row = delta > 0 ? 0 : jobs_list_->count() - 1;
  } else {
    row = std::clamp(row + delta, 0, jobs_list_->count() - 1);
  }
  jobs_list_->setCurrentRow(row);
}

void JobQueueWidget::sync_queue_status(int shown, int total) {
  if (!status_strip_) return;
  using State = rp::dashboard::common::ScreenStatusStrip::State;
  const State state = status_strip_->state();
  if (state == State::Loading || state == State::Error) return;
  if (total <= 0) {
    status_strip_->set_empty(
        QStringLiteral("No jobs in the queue"),
        QStringLiteral("Queue a job on the left, or press F5 to reload from the control server."));
    return;
  }
  if (shown <= 0) {
    status_strip_->set_empty(
        QStringLiteral("No jobs match this filter"),
        QStringLiteral("Clear the filter or choose another status to see the rest of the queue."));
    return;
  }
  if (state == State::Empty) status_strip_->clear();
}

void JobQueueWidget::complete_fetch_leg() {
  if (!status_strip_ || in_flight_ <= 0) return;
  if (--in_flight_ != 0) return;
  if (status_strip_->state() == rp::dashboard::common::ScreenStatusStrip::State::Loading) {
    status_strip_->settle();
  }
  const int shown = jobs_list_ ? jobs_list_->count() : 0;
  sync_queue_status(shown, static_cast<int>(jobs_.size()));
}

bool JobQueueWidget::eventFilter(QObject* watched, QEvent* event) {
  if (event->type() != QEvent::KeyPress) return QWidget::eventFilter(watched, event);
  const auto* key = static_cast<const QKeyEvent*>(event);
  const Qt::KeyboardModifiers mods = key->modifiers() & ~Qt::KeypadModifier;
  if (mods != Qt::NoModifier) return QWidget::eventFilter(watched, event);
  if (key->key() == Qt::Key_F5) {
    reload();
    return true;
  }
  if (watched == jobs_list_) {
    if (key->key() == Qt::Key_J || key->key() == Qt::Key_Down) {
      move_job_selection(1);
      return true;
    }
    if (key->key() == Qt::Key_K || key->key() == Qt::Key_Up) {
      move_job_selection(-1);
      return true;
    }
  }
  return QWidget::eventFilter(watched, event);
}

void JobQueueWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the job queue…"));
  ++in_flight_;
  ++in_flight_;
  if (feedback_label_->isVisible() &&
      feedback_label_->styleSheet().contains("#eb3b5a")) {
    feedback_label_->hide();
  }
  QNetworkReply* wf_rep = nam_.get(make_req(base_url_, "/workflows", auth_header_));
  connect(wf_rep, &QNetworkReply::finished, this, [this, wf_rep]() {
    const QByteArray body = wf_rep->readAll();
    const int st = wf_rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (wf_rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      std::vector<std::string> wfs;
      if (parse_workflows_json(std::string_view(body.constData(), body.size()), wfs)) {
        set_workflows(wfs);
        complete_fetch_leg();
      }
    } else {
      in_flight_ = 0;
      const QString err = reply_error(wf_rep, body);
      set_feedback(err, true);
      status_strip_->set_error(err);
    }
    wf_rep->deleteLater();
  });

  QNetworkReply* jobs_rep = nam_.get(make_req(base_url_, "/jobs", auth_header_));
  load_workbench_jobs();
  connect(jobs_rep, &QNetworkReply::finished, this, [this, jobs_rep]() {
    const QByteArray body = jobs_rep->readAll();
    const int st = jobs_rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (jobs_rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      std::vector<JobRecord> list;
      if (parse_jobs_list_json(std::string_view(body.constData(), body.size()), list)) {
        set_jobs(list);
        complete_fetch_leg();
      }
    } else {
      in_flight_ = 0;
      const QString err = reply_error(jobs_rep, body);
      set_feedback(err, true);
      status_strip_->set_error(err);
    }
    jobs_rep->deleteLater();
  });
}

void JobQueueWidget::refresh_list() {
  auto filtered = filter_jobs(jobs_, filter_, search_edit_->text().toStdString());
  const QString sort_order = sort_combo_ ? sort_combo_->currentData().toString()
                                         : QStringLiteral("newest");
  if (sort_order == "oldest") {
    std::reverse(filtered.begin(), filtered.end());
  } else if (sort_order == "rating_desc") {
    std::stable_sort(filtered.begin(), filtered.end(), [](const JobRecord& a, const JobRecord& b) {
      const int ra = a.overseer_rating.value_or(-1);
      const int rb = b.overseer_rating.value_or(-1);
      return ra > rb;
    });
  } else if (sort_order == "title_asc") {
    std::stable_sort(filtered.begin(), filtered.end(), [](const JobRecord& a, const JobRecord& b) {
      return QString::fromStdString(a.display_title()).toLower() <
             QString::fromStdString(b.display_title()).toLower();
    });
  }
  jobs_count_label_->setText(QString::fromStdString(
      format_showing_count(filtered.size(), jobs_.size())));
  sync_queue_status(static_cast<int>(filtered.size()), static_cast<int>(jobs_.size()));

  jobs_list_->blockSignals(true);
  jobs_list_->clear();
  int select_row = -1;
  for (size_t i = 0; i < filtered.size(); ++i) {
    const auto& j = filtered[i];
    QString line = QString("[%1] %2 · %3")
                       .arg(QString::fromStdString(j.status),
                            QString::fromStdString(j.display_title()),
                            QString::fromStdString(j.short_id()));
    if (j.has_image) line += " · PNG";
    if (j.overseer_rating.has_value()) line += QString(" · ★%1").arg(*j.overseer_rating);
    auto* item = new QListWidgetItem(line, jobs_list_);
    item->setData(Qt::UserRole, QString::fromStdString(j.id));
    if (j.id == selected_id_) select_row = static_cast<int>(i);
  }
  if (select_row >= 0) jobs_list_->setCurrentRow(select_row);
  jobs_list_->blockSignals(false);
}

void JobQueueWidget::refresh_selected_panel() {
  const JobRecord* job = find_selected();
  empty_detail_label_->setVisible(job == nullptr);
  detail_panel_->setVisible(job != nullptr);
  if (!job) {
    if (jobs_.empty()) {
      empty_detail_label_->setText(QStringLiteral(
          "Queue a job on the left, or press F5 to reload the queue."));
    } else if (jobs_list_ && jobs_list_->count() == 0) {
      empty_detail_label_->setText(QStringLiteral(
          "Clear the filter or choose another status to see jobs in this list."));
    } else {
      empty_detail_label_->setText(QStringLiteral(
          "Select a job from the list to attach a PNG, crop, rate, or record a decision."));
    }
    return;
  }

  QString head = QString("<b>%1</b> · seed <code>%2</code> · %3")
                     .arg(QString::fromStdString(job->workflow).toHtmlEscaped())
                     .arg(job->seed)
                     .arg(QString::fromStdString(job->status).toHtmlEscaped());
  if (job->overseer_rating.has_value()) {
    head += QString(" · rated %1/5").arg(*job->overseer_rating);
  }
  selected_header_->setText(head);

  QStringList meta;
  if (job->width > 0 && job->height > 0) meta << QString("%1×%2 px").arg(job->width).arg(job->height);
  if (!job->image_sha256.empty()) {
    meta << QString("sha256 %1…").arg(QString::fromStdString(job->image_sha256.substr(0, 10)));
  }
  if (job->edit_count > 0) meta << QString("%1 edits").arg(job->edit_count);
  selected_meta_->setText(meta.join(" · "));

  if (!job->has_image) {
    preview_label_->hide();
    preview_label_->clear();
  }
  if (job->overseer_rating.has_value()) rating_spin_->setValue(*job->overseer_rating);
  note_edit_->setPlainText(QString::fromStdString(job->note));

  if (job->comfy.has_value()) {
    comfy_output_->setText(
        QString("%1%2")
            .arg(job->comfy->reachable ? "ComfyUI answered. " : "ComfyUI did not answer. ")
            .arg(QString::fromStdString(job->comfy->batch_command)));
  } else {
    comfy_output_->setText("Probe records the batch command. It does not start generation.");
  }
}

void JobQueueWidget::load_selected_image() {
  const JobRecord* job = find_selected();
  if (!job || !job->has_image) {
    preview_label_->hide();
    return;
  }
  const QString path = QString("/jobs/%1/image").arg(QString::fromStdString(job->id));
  QNetworkReply* rep = nam_.get(make_req(base_url_, path, auth_header_));
  const std::string expected_id = job->id;
  connect(rep, &QNetworkReply::finished, this, [this, rep, expected_id]() {
    if (selected_id_ == expected_id && rep->error() == QNetworkReply::NoError) {
      QPixmap pm;
      if (pm.loadFromData(rep->readAll())) {
        preview_label_->setPixmap(pm.scaled(320, 240, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        preview_label_->show();
      }
    }
    rep->deleteLater();
  });
}

void JobQueueWidget::post_json(const QString& path,
                               const std::string& json_body,
                               std::function<void(const QByteArray&)> on_ok) {
  QNetworkReply* rep =
      nam_.post(make_req(base_url_, path, auth_header_, "application/json"),
                QByteArray::fromStdString(json_body));
  connect(rep, &QNetworkReply::finished, this, [this, rep, cb = std::move(on_ok)]() {
    const QByteArray body = rep->readAll();
    const int st = rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      if (cb) cb(body);
    } else {
      set_feedback(reply_error(rep, body), true);
    }
    rep->deleteLater();
  });
}

void JobQueueWidget::queue_job() {
  const std::string payload = build_create_job_payload(
      workflow_combo_->currentText().toStdString(),
      prompt_edit_->toPlainText().toStdString(),
      seed_spin_->value(),
      asset_edit_->text().toStdString());
  post_json("/jobs", payload, [this](const QByteArray& body) {
    JobRecord created;
    if (parse_job_json(std::string_view(body.constData(), body.size()), created)) {
      selected_id_ = created.id;
      set_feedback(QString("Queued %1.").arg(QString::fromStdString(created.short_id())), false);
    }
    reload();
  });
}

void JobQueueWidget::upload_png_file() {
  const JobRecord* job = find_selected();
  if (!job) return;
  const QString file_path = QFileDialog::getOpenFileName(this, "Attach PNG", QString(), "PNG (*.png)");
  if (file_path.isEmpty()) return;
  QFile f(file_path);
  if (!f.open(QIODevice::ReadOnly)) {
    set_feedback("Could not read PNG file.", true);
    return;
  }
  const QByteArray bytes = f.readAll();
  const QString path = QString("/jobs/%1/image").arg(QString::fromStdString(job->id));
  QNetworkReply* rep = nam_.post(make_req(base_url_, path, auth_header_, "image/png"), bytes);
  connect(rep, &QNetworkReply::finished, this, [this, rep]() {
    const QByteArray body = rep->readAll();
    const int st = rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      set_feedback("PNG attached.", false);
      reload();
      load_selected_image();
    } else {
      set_feedback(reply_error(rep, body), true);
    }
    rep->deleteLater();
  });
}

void JobQueueWidget::apply_edit() {
  const JobRecord* job = find_selected();
  if (!job) return;
  CropEditParams p;
  bool ok_w = false;
  bool ok_h = false;
  const int w = crop_w_->text().toInt(&ok_w);
  const int h = crop_h_->text().toInt(&ok_h);
  if (ok_w && ok_h && w > 0 && h > 0) {
    p.x = crop_x_->text().toInt();
    p.y = crop_y_->text().toInt();
    p.w = w;
    p.h = h;
  }
  const int rot = rotate_combo_->currentData().toInt();
  if (rot >= 0) p.rotate = rot;

  const QString path = QString("/jobs/%1/edit").arg(QString::fromStdString(job->id));
  post_json(path, build_edit_job_payload(p), [this](const QByteArray&) {
    set_feedback("Edit applied.", false);
    reload();
    load_selected_image();
  });
}

void JobQueueWidget::undo_edit() {
  const JobRecord* job = find_selected();
  if (!job) return;
  const QString path = QString("/jobs/%1/undo").arg(QString::fromStdString(job->id));
  post_json(path, "{}", [this](const QByteArray&) {
    set_feedback("Restored the original PNG.", false);
    reload();
    load_selected_image();
  });
}

void JobQueueWidget::keep_selected() {
  const JobRecord* job = find_selected();
  if (!job) return;
  const std::string jid = job->id;
  const std::string note = note_edit_->toPlainText().toStdString();
  const int rate = rating_spin_->value();
  post_json(QString("/jobs/%1/rating").arg(QString::fromStdString(jid)),
            build_rating_payload(rate, note),
            [this, jid, note](const QByteArray&) {
              post_json(QString("/jobs/%1/decision").arg(QString::fromStdString(jid)),
                        build_decision_payload("keep", note),
                        [this](const QByteArray&) {
                          set_feedback("Kept under the data directory.", false);
                          reload();
                        });
            });
}

void JobQueueWidget::reject_selected() {
  const JobRecord* job = find_selected();
  if (!job) return;
  const QString path = QString("/jobs/%1/decision").arg(QString::fromStdString(job->id));
  post_json(path, build_decision_payload("reject", note_edit_->toPlainText().toStdString()),
            [this](const QByteArray&) {
              set_feedback("Rejected.", false);
              reload();
            });
}

void JobQueueWidget::probe_comfy() {
  const JobRecord* job = find_selected();
  if (!job) return;
  const QString path = QString("/jobs/%1/comfy").arg(QString::fromStdString(job->id));
  post_json(path, "{}", [this](const QByteArray& body) {
    JobRecord updated;
    if (parse_job_json(std::string_view(body.constData(), body.size()), updated) &&
        updated.comfy.has_value()) {
      set_feedback(updated.comfy->reachable
                       ? "ComfyUI answered."
                       : "ComfyUI did not answer. The command is recorded.",
                   false);
    }
    reload();
  });
}

void JobQueueWidget::reset_layout_state() {
  restoring_layout_ = true;
  {
    const QSignalBlocker b1(filter_combo_);
    const QSignalBlocker b2(sort_combo_);
    const QSignalBlocker b3(search_edit_);
    filter_ = JobFilter::All;
    filter_combo_->setCurrentIndex(0);
    sort_combo_->setCurrentIndex(0);
    search_edit_->clear();
  }
  if (splitter_) splitter_->setSizes({310, 330, 460});
  restoring_layout_ = false;
  refresh_list();
}

QString JobQueueWidget::current_search_filter() const {
  return search_edit_ ? search_edit_->text() : QString();
}
QString JobQueueWidget::current_sort_order() const {
  return sort_combo_ ? sort_combo_->currentData().toString() : QStringLiteral("newest");
}
void JobQueueWidget::set_filters_and_sort(JobFilter filter, const QString& search,
                                          const QString& sort_order) {
  if (int idx = filter_combo_->findData(static_cast<int>(filter)); idx >= 0) {
    filter_combo_->setCurrentIndex(idx);
  }
  search_edit_->setText(search);
  if (int idx = sort_combo_->findData(sort_order); idx >= 0) sort_combo_->setCurrentIndex(idx);
}

void JobQueueWidget::load_workbench_jobs() {
  QNetworkReply* rep = nam_.get(make_req(base_url_, "/workbench/runs", auth_header_));
  connect(rep, &QNetworkReply::finished, this, [this, rep]() {
    const QByteArray body = rep->readAll();
    const int st = rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      std::vector<WorkbenchJobRecord> parsed;
      if (parse_workbench_jobs_json(std::string_view(body.constData(), body.size()), parsed)) {
        wb_jobs_ = std::move(parsed);
        refresh_workbench_list();
        if (!selected_wb_id_.empty()) poll_selected_workbench_job(true);
      }
    }
    rep->deleteLater();
  });
}

void JobQueueWidget::refresh_workbench_list() {
  wb_runs_list_->blockSignals(true);
  wb_runs_list_->clear();
  int select_row = -1;
  for (size_t i = 0; i < wb_jobs_.size(); ++i) {
    const auto& r = wb_jobs_[i];
    const QString gpu_tag =
        r.gpu ? QStringLiteral(" [GPU:%1]").arg(r.gpu_slot) : QStringLiteral(" [CPU]");
    wb_runs_list_->addItem(
        QStringLiteral("[%1] %2 · %3%4 (ckpts: %5)")
            .arg(QString::fromStdString(r.status),
                 QString::fromStdString(r.kind),
                 QString::fromStdString(r.name),
                 gpu_tag)
            .arg(r.checkpoint_count));
    if (r.id == selected_wb_id_) select_row = static_cast<int>(i);
  }
  if (select_row >= 0) {
    wb_runs_list_->setCurrentRow(select_row);
  } else if (!wb_jobs_.empty() && selected_wb_id_.empty()) {
    selected_wb_id_ = wb_jobs_[0].id;
    wb_runs_list_->setCurrentRow(0);
  }
  wb_runs_list_->blockSignals(false);
}

void JobQueueWidget::poll_selected_workbench_job(bool reset_cursors) {
  if (selected_wb_id_.empty()) return;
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
          .arg(QString::fromStdString(selected_wb_id_))
          .arg(wb_log_seq_)
          .arg(wb_metric_seq_)
          .arg(wb_ckpt_seq_);
  QNetworkReply* rep = nam_.get(make_req(base_url_, path, auth_header_));
  connect(rep, &QNetworkReply::finished, this, [this, rep]() {
    const QByteArray body = rep->readAll();
    const int st = rep->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (rep->error() == QNetworkReply::NoError && st >= 200 && st < 300) {
      WorkbenchJobRecord rec;
      WorkbenchJobStream stream;
      if (parse_workbench_job_detail_json(std::string_view(body.constData(), body.size()),
                                          rec, stream)) {
        wb_log_seq_ = stream.next_log_seq;
        wb_metric_seq_ = stream.next_metric_seq;
        wb_ckpt_seq_ = stream.next_checkpoint_seq;
        for (const auto& line : stream.log_lines) {
          wb_logs_view_->appendPlainText(QString::fromStdString(line));
        }
        for (const auto& m : stream.metric_lines) {
          wb_metrics_list_->addItem(QString::fromStdString(m));
        }
        for (const auto& c : stream.checkpoint_paths) {
          wb_ckpts_list_->addItem(QString::fromStdString(c));
        }
        if (rec.is_terminal()) {
          wb_poll_timer_->stop();
        } else if (!wb_poll_timer_->isActive()) {
          wb_poll_timer_->start();
        }
      }
    }
    rep->deleteLater();
  });
}

void JobQueueWidget::launch_workbench_job() {
  const std::string kind = wb_kind_combo_->currentText().toStdString();
  const std::string name = wb_name_edit_->text().trimmed().isEmpty()
      ? (kind + "-run")
      : wb_name_edit_->text().trimmed().toStdString();
  const std::string payload = build_workbench_job_payload(
      kind, name, wb_gpu_check_->isChecked(), wb_slot_spin_->value(),
      wb_dry_run_check_->isChecked(), {});
  post_json("/workbench/runs", payload, [this](const QByteArray& body) {
    WorkbenchJobRecord rec;
    WorkbenchJobStream stream;
    if (parse_workbench_job_detail_json(std::string_view(body.constData(), body.size()),
                                        rec, stream)) {
      selected_wb_id_ = rec.id;
      set_feedback(QStringLiteral("Launched workbench %1 run %2.")
                       .arg(QString::fromStdString(rec.kind),
                            QString::fromStdString(rec.name)),
                   false);
      load_workbench_jobs();
    }
  });
}

void JobQueueWidget::stop_selected_workbench_job() {
  if (selected_wb_id_.empty()) return;
  const QString path =
      QStringLiteral("/workbench/runs/%1/stop").arg(QString::fromStdString(selected_wb_id_));
  post_json(path, "{}", [this](const QByteArray&) {
    set_feedback(QStringLiteral("Requested stop for workbench run %1.")
                     .arg(QString::fromStdString(selected_wb_id_)),
                 false);
    load_workbench_jobs();
  });
}

#if RP_JOBS_HAS_SCREEN_IFACE
JobQueueScreen::JobQueueScreen(QWidget* parent) : widget_(new JobQueueWidget(parent)) {}

rp::dashboard::ScreenDescriptor JobQueueScreen::descriptor() const {
  return {"jobs", "Job Queue", "Art Review",
          "Art jobs, PNG edits, overseer rating, Keep/Reject decisions, and ComfyUI probe"};
}

void JobQueueScreen::attach(const rp::dashboard::ScreenContext& ctx) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(
        QString::fromStdString(ctx.api->base_url().origin),
        QString::fromStdString(ctx.api->auth().authorization_header));
  }
#endif
  if (ctx.set_status) {
    widget_->set_status_callback(ctx.set_status);
  }
}

void JobQueueScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }

std::vector<rp::dashboard::ScreenCommand> JobQueueScreen::commands() {
  if (!widget_) return {};
  return {
      {"jobs.reload", "Reload Job Queue", "Job Queue", "F5", "refresh jobs queue art",
       [this]() { if (widget_) widget_->reload(); }},
      {"jobs.probe_comfy", "Probe ComfyUI for Selected Job", "Job Queue", "", "comfyui probe",
       [this]() { if (widget_) widget_->probe_comfy_now(); }},
  };
}

void JobQueueScreen::on_layout_reset() {
  if (widget_) widget_->reset_layout_state();
}
#endif

}  // namespace rp::dashboard::jobs
