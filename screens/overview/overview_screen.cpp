#include "overview_screen.hpp"

#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QKeySequence>
#include <QLayout>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QScrollArea>
#include <QShortcut>
#include <QStyle>
#include <QTime>
#include <QUrl>

#include <algorithm>
#include <vector>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::overview {

namespace {

class FlowLayout final : public QLayout {
 public:
  explicit FlowLayout(int h_spacing = 6, int v_spacing = 6, QWidget* parent = nullptr)
      : QLayout(parent), h_space_(h_spacing), v_space_(v_spacing) {}

  ~FlowLayout() override {
    for (QLayoutItem* item : items_) delete item;
    items_.clear();
  }

  void addItem(QLayoutItem* item) override { items_.push_back(item); }
  Qt::Orientations expandingDirections() const override { return {}; }
  bool hasHeightForWidth() const override { return true; }

  int heightForWidth(int width) const override {
    return do_layout(QRect(0, 0, width, 0), true);
  }

  int count() const override { return static_cast<int>(items_.size()); }

  QLayoutItem* itemAt(int index) const override {
    if (index < 0 || index >= static_cast<int>(items_.size())) return nullptr;
    return items_[static_cast<size_t>(index)];
  }

  QLayoutItem* takeAt(int index) override {
    if (index < 0 || index >= static_cast<int>(items_.size())) return nullptr;
    QLayoutItem* item = items_[static_cast<size_t>(index)];
    items_.erase(items_.begin() + index);
    return item;
  }

  QSize minimumSize() const override {
    QSize size;
    for (const QLayoutItem* item : items_) {
      size = size.expandedTo(item->minimumSize());
    }
    const QMargins m = contentsMargins();
    size += QSize(m.left() + m.right(), m.top() + m.bottom());
    return size;
  }

  QSize sizeHint() const override { return minimumSize(); }

  void setGeometry(const QRect& rect) override {
    QLayout::setGeometry(rect);
    do_layout(rect, false);
  }

 private:
  int do_layout(const QRect& rect, bool test_only) const {
    const QMargins m = contentsMargins();
    const QRect effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom());
    int x = effective.x();
    int y = effective.y();
    int line_height = 0;

    for (QLayoutItem* item : items_) {
      const QSize hint = item->sizeHint();
      int next_x = x + hint.width() + h_space_;
      if (next_x - h_space_ > effective.right() && line_height > 0) {
        x = effective.x();
        y += line_height + v_space_;
        next_x = x + hint.width() + h_space_;
        line_height = 0;
      }
      if (!test_only) {
        item->setGeometry(QRect(QPoint(x, y), hint));
      }
      x = next_x;
      line_height = std::max(line_height, hint.height());
    }
    return y + line_height - rect.y() + m.bottom();
  }

  std::vector<QLayoutItem*> items_;
  int h_space_ = 6;
  int v_space_ = 6;
};

void apply_actionable_card_style(QPushButton* card,
                                 bool active,
                                 const QString& border_hex,
                                 const QString& tint_rgba) {
  if (!card) return;
  card->setProperty("actionableActive", active);
  if (active) {
    card->setStyleSheet(
        QString("QPushButton#statCard { background: %1; border: 1px solid %2; "
                "border-left: 4px solid %2; border-radius: 6px; padding: 0px; text-align: left; "
                "font-weight: normal; }"
                "QPushButton#statCard:hover { border: 1px solid %2; border-left: 4px solid %2; }")
            .arg(tint_rgba, border_hex));
  } else {
    card->setStyleSheet(QString());
  }
  if (QStyle* s = card->style()) {
    s->unpolish(card);
    s->polish(card);
  }
  card->update();
}

#if RP_OVERVIEW_HAS_SCREEN_IFACE
rp::dashboard::NavigationRequest parse_local_nav_uri(const std::string& raw) {
  rp::dashboard::NavigationRequest req;
  std::string s = raw;
  if (s.rfind("#/", 0) == 0) s.erase(0, 2);
  else if (!s.empty() && s[0] == '/') s.erase(0, 1);
  const size_t qpos = s.find('?');
  req.screen_id = (qpos == std::string::npos) ? s : s.substr(0, qpos);
  if (qpos != std::string::npos) {
    const std::string qs = s.substr(qpos + 1);
    size_t start = 0;
    while (start <= qs.size()) {
      size_t amp = qs.find('&', start);
      const std::string part =
          (amp == std::string::npos) ? qs.substr(start) : qs.substr(start, amp - start);
      if (!part.empty()) {
        size_t eq = part.find('=');
        if (eq == std::string::npos) req.params[part] = "";
        else req.params[part.substr(0, eq)] = part.substr(eq + 1);
      }
      if (amp == std::string::npos) break;
      start = amp + 1;
    }
  }
  return req;
}
#endif

QString tone_color(BadgeTone tone) {
  switch (tone) {
    case BadgeTone::Ok: return "#26de81";
    case BadgeTone::Warn: return "#feca57";
    case BadgeTone::Error: return "#eb3b5a";
    case BadgeTone::Accent: return "#4b7bec";
  }
  return "#4b7bec";
}

}  // namespace

OverviewWidget::OverviewWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  render_data();
}

void OverviewWidget::build_ui() {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);

  auto* scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  auto* host = new QWidget(scroll);
  auto* root = new QVBoxLayout(host);
  root->setContentsMargins(10, 10, 10, 10);
  root->setSpacing(10);

  auto* top = new QHBoxLayout();
  auto* subtitle = new QLabel("Home — pipeline health, review counters, and where to go next", host);
  subtitle->setObjectName("mutedLabel");
  subtitle->setWordWrap(true);
  top->addWidget(subtitle, 1);
  last_updated_label_ = new QLabel("Last updated: —", host);
  last_updated_label_->setObjectName("mutedLabel");
  top->addWidget(last_updated_label_);
  refresh_btn_ = new QPushButton("Refresh", host);
  refresh_btn_->setToolTip("Refresh overview (F5 / Ctrl+R)");
  top->addWidget(refresh_btn_);
  root->addLayout(top);

  keyboard_hint_ = new QLabel(QString::fromStdString(home_keyboard_hint()), host);
  keyboard_hint_->setObjectName("mutedLabel");
  keyboard_hint_->setWordWrap(true);
  root->addWidget(keyboard_hint_);

  auto* jumps = new FlowLayout(6, 6);
  jumps->setContentsMargins(0, 0, 0, 0);
  for (const auto& j : default_quick_jumps()) {
    auto* jb = new QPushButton(QString::fromStdString(j.label), host);
    const std::string uri = j.route_uri;
    connect(jb, &QPushButton::clicked, this, [this, uri]() { emit_nav(uri); });
    jumps->addWidget(jb);
    ++jump_count_;
  }
  root->addLayout(jumps);

  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  {
      auto* top_lay = qobject_cast<QVBoxLayout*>(layout());
      if (top_lay) top_lay->insertWidget(0, status_strip_);
  }
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  error_label_ = new QLabel(host);
  error_label_->setStyleSheet("color: #eb3b5a;");
  error_label_->setWordWrap(true);
  error_label_->hide();
  root->addWidget(error_label_);

  // 8 summary stat cards (clickable), 4 per row so the last row is full.
  auto* stat_grid = new QGridLayout();
  stat_grid->setSpacing(10);
  auto make_stat = [&](int col, const QString& label, const QString& sub,
                       const std::string& route, QLabel*& out_val) -> QPushButton* {
    auto* btn = new QPushButton(host);
    btn->setObjectName("statCard");
    btn->setFlat(false);
    btn->setMinimumHeight(84);
    btn->setCursor(Qt::PointingHandCursor);
    auto* vl = new QVBoxLayout(btn);
    vl->setContentsMargins(12, 8, 12, 8);
    vl->setSpacing(2);
    auto* l1 = new QLabel(label, btn);
    l1->setObjectName("statCaption");
    l1->setWordWrap(true);
    out_val = new QLabel("0", btn);
    out_val->setObjectName("statValue");
    auto* l2 = new QLabel(sub, btn);
    l2->setObjectName("statSub");
    l2->setWordWrap(true);
    vl->addWidget(l1);
    vl->addWidget(out_val);
    vl->addWidget(l2);
    connect(btn, &QPushButton::clicked, this, [this, route]() { emit_nav(route); });
    stat_grid->addWidget(btn, col / 4, col % 4);
    return btn;
  };

  pending_card_ = make_stat(0, "Pending jobs", "Awaiting human review", "#/jobs", stat_pending_);
  ready_card_ = make_stat(1, "Ready for batch", "Probed & command ready", "#/jobs", stat_ready_);
  make_stat(2, "Kept assets", "Approved by overseer", "#/jobs", stat_kept_);
  make_stat(3, "Rejected", "Filtered out", "#/jobs", stat_rejected_);
  make_stat(4, "Curation sets", "Inbox / kept / rejected", "#/review", stat_sets_);
  make_stat(5, "Scratch drafts", "Unqueued prompt ideas", "#/library", stat_drafts_);
  make_stat(6, "Prompt files", "Checked-in recipes", "#/library", stat_prompts_);
  make_stat(7, "Workflows", "ComfyUI graphs on disk", "#/jobs", stat_workflows_);
  root->addLayout(stat_grid);

  // Two-column body: Pipeline checklist + Review queue bars.
  auto* cols = new QHBoxLayout();
  cols->setSpacing(10);

  auto* pipe_box = new QGroupBox("Pipeline", host);
  pipeline_layout_ = new QVBoxLayout(pipe_box);
  pipeline_layout_->setSpacing(6);
  cols->addWidget(pipe_box, 1);

  auto* queue_box = new QGroupBox("Review queue", host);
  auto* ql = new QVBoxLayout(queue_box);
  ql->setSpacing(8);
  queue_summary_label_ = new QLabel(queue_box);
  queue_summary_label_->setWordWrap(true);
  assets_summary_label_ = new QLabel(queue_box);
  assets_summary_label_->setWordWrap(true);
  ql->addWidget(queue_summary_label_);
  ql->addWidget(assets_summary_label_);

  auto make_bar = [&](const QString& label, QProgressBar*& out_bar) {
    auto* row = new QHBoxLayout();
    auto* lbl = new QLabel(label, queue_box);
    lbl->setFixedWidth(72);
    out_bar = new QProgressBar(queue_box);
    out_bar->setRange(0, 100);
    out_bar->setTextVisible(true);
    row->addWidget(lbl);
    row->addWidget(out_bar, 1);
    ql->addLayout(row);
  };
  make_bar("Pending", bar_pending_);
  make_bar("Ready", bar_ready_);
  make_bar("Kept", bar_kept_);
  make_bar("Rejected", bar_rejected_);

  auto* note = new QLabel(
      "Generation stays your run. Probe records a command. It does not start ComfyUI, "
      "and a model does not approve an image.",
      queue_box);
  note->setWordWrap(true);
  note->setObjectName("mutedLabel");
  ql->addWidget(note);
  models_label_ = new QLabel(queue_box);
  models_label_->setObjectName("mutedLabel");
  models_label_->setWordWrap(true);
  ql->addWidget(models_label_);
  ql->addStretch(1);

  cols->addWidget(queue_box, 1);
  root->addLayout(cols, 1);

  scroll->setWidget(host);
  outer->addWidget(scroll);

  auto* f5_sc = new QShortcut(QKeySequence(Qt::Key_F5), this);
  f5_sc->setContext(Qt::WidgetWithChildrenShortcut);
  connect(f5_sc, &QShortcut::activated, this, &OverviewWidget::reload);

  auto* ctrl_r_sc = new QShortcut(QKeySequence(Qt::CTRL | Qt::Key_R), this);
  ctrl_r_sc->setContext(Qt::WidgetWithChildrenShortcut);
  connect(ctrl_r_sc, &QShortcut::activated, this, &OverviewWidget::reload);

  connect(refresh_btn_, &QPushButton::clicked, this, &OverviewWidget::reload);
}

void OverviewWidget::set_control_endpoint(const QString& base_url, const QString& auth_header) {
  base_url_ = base_url;
  auth_header_ = auth_header;
}

void OverviewWidget::set_navigate_callback(std::function<void(const std::string&)> cb) {
  navigate_cb_ = std::move(cb);
}

void OverviewWidget::emit_nav(const std::string& uri) {
  if (navigate_cb_) navigate_cb_(uri);
  emit navigate_requested(QString::fromStdString(uri));
}

void OverviewWidget::set_overview_data(const OverviewData& data) {
  data_ = data;
  error_label_->hide();
  if (last_updated_label_) {
    last_updated_label_->setText(
        QString("Last updated: %1").arg(QTime::currentTime().toString("HH:mm:ss")));
  }
  render_data();
  emit overview_loaded(data_.jobs.total(), static_cast<int>(data_.pipeline.size()));
}

void OverviewWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the overview…"));
  ++in_flight_;
  error_label_->hide();
  refresh_btn_->setEnabled(false);
  QString base = base_url_;
  while (base.endsWith('/')) base.chop(1);
  QNetworkRequest req(QUrl(base + "/overview"));
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setRawHeader("Cache-Control", "no-store");
  if (!auth_header_.isEmpty()) {
    req.setRawHeader("Authorization", auth_header_.toUtf8());
  }
  QNetworkReply* reply = nam_.get(req);
  connect(reply, &QNetworkReply::finished, this, [this, reply]() {
    refresh_btn_->setEnabled(true);
    const QByteArray body = reply->readAll();
    const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->error() == QNetworkReply::NoError && status >= 200 && status < 300) {
      OverviewData parsed;
      std::string err;
      if (parse_overview_json(std::string_view(body.constData(), body.size()), parsed, &err)) {
        set_overview_data(parsed);
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
      } else {
        in_flight_ = 0;
        status_strip_->set_error(QString::fromStdString(err));
        error_label_->setText(QString::fromStdString(err));
        error_label_->show();
        emit error_occurred(QString::fromStdString(err));
      }
    } else {
      const QString msg = status > 0 ? QString("HTTP %1: %2").arg(status).arg(reply->errorString())
                                     : reply->errorString();
      in_flight_ = 0;
      status_strip_->set_error(msg);
      error_label_->setText(msg);
      error_label_->show();
      emit error_occurred(msg);
    }
    reply->deleteLater();
  });
}

void OverviewWidget::render_data() {
  stat_pending_->setText(QString::number(data_.jobs.pending));
  stat_ready_->setText(QString::number(data_.jobs.ready_for_batch));
  stat_kept_->setText(QString::number(data_.jobs.kept));
  stat_rejected_->setText(QString::number(data_.jobs.rejected));
  stat_sets_->setText(QString::number(data_.sets));
  stat_drafts_->setText(QString::number(data_.drafts));
  stat_prompts_->setText(QString::number(data_.prompts));
  stat_workflows_->setText(QString::number(static_cast<int>(data_.workflows.size())));

  apply_actionable_card_style(pending_card_, data_.jobs.pending > 0, QStringLiteral("#d99316"),
                              QStringLiteral("rgba(217, 147, 22, 0.12)"));
  apply_actionable_card_style(ready_card_, data_.jobs.ready_for_batch > 0, QStringLiteral("#22a06b"),
                              QStringLiteral("rgba(34, 160, 107, 0.12)"));

  while (QLayoutItem* item = pipeline_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) w->deleteLater();
    delete item;
  }

  for (size_t i = 0; i < data_.pipeline.size(); ++i) {
    const auto& step = data_.pipeline[i];
    auto* row_frame = new QFrame(this);
    row_frame->setObjectName("pipelineRow");
    row_frame->setFrameShape(QFrame::StyledPanel);
    row_frame->setStyleSheet(QString());
    auto* rl = new QVBoxLayout(row_frame);
    rl->setContentsMargins(10, 7, 10, 7);
    rl->setSpacing(3);

    auto* top = new QHBoxLayout();
    const QString num = QString("%1").arg(i + 1, 2, 10, QChar('0'));
    auto* num_lbl = new QLabel(num, row_frame);
    num_lbl->setObjectName("mutedLabel");
    auto* title_lbl = new QLabel(
        QString("<b>%1</b>").arg(QString::fromStdString(step.label).toHtmlEscaped()), row_frame);
    title_lbl->setStyleSheet("background: transparent; border: none;");
    top->addWidget(num_lbl);
    top->addWidget(title_lbl);
    top->addStretch(1);
    auto* badge = new QLabel(QString::fromStdString(step.state), row_frame);
    badge->setStyleSheet(QString("background: transparent; border: none; color: %1; font-weight: bold;")
                             .arg(tone_color(classify_step_badge(step.state))));
    top->addWidget(badge);
    rl->addLayout(top);

    auto* detail = new QLabel(QString::fromStdString(step.detail), row_frame);
    detail->setObjectName("mutedLabel");
    detail->setWordWrap(true);
    rl->addWidget(detail);
    pipeline_layout_->addWidget(row_frame);
  }
  pipeline_layout_->addStretch(1);

  const int total = data_.jobs.total();
  queue_summary_label_->setText(
      QString("%1 total jobs: %2 pending, %3 ready for a batch, %4 kept, %5 rejected.")
          .arg(total)
          .arg(data_.jobs.pending)
          .arg(data_.jobs.ready_for_batch)
          .arg(data_.jobs.kept)
          .arg(data_.jobs.rejected));
  assets_summary_label_->setText(
      QString("%1 curation sets, %2 drafts, %3 prompt files, %4 workflows.")
          .arg(data_.sets)
          .arg(data_.drafts)
          .arg(data_.prompts)
          .arg(static_cast<int>(data_.workflows.size())));
  if (models_label_) {
    if (data_.models_root.empty()) {
      models_label_->setText("Models root is not set.");
    } else {
      models_label_->setText(
          QString("Models root: %1").arg(QString::fromStdString(data_.models_root)));
    }
  }

  bar_pending_->setValue(compute_job_pct(data_.jobs.pending, total));
  bar_ready_->setValue(compute_job_pct(data_.jobs.ready_for_batch, total));
  bar_kept_->setValue(compute_job_pct(data_.jobs.kept, total));
  bar_rejected_->setValue(compute_job_pct(data_.jobs.rejected, total));
}

QString OverviewWidget::keyboard_hint_text() const {
  return keyboard_hint_ ? keyboard_hint_->text() : QString();
}

QString OverviewWidget::last_updated_text() const {
  return last_updated_label_ ? last_updated_label_->text() : QString();
}

bool OverviewWidget::is_pending_card_emphasized() const {
  return pending_card_ && pending_card_->property("actionableActive").toBool();
}

bool OverviewWidget::is_ready_card_emphasized() const {
  return ready_card_ && ready_card_->property("actionableActive").toBool();
}

#if RP_OVERVIEW_HAS_SCREEN_IFACE
OverviewScreen::OverviewScreen(QWidget* parent) : widget_(new OverviewWidget(parent)) {}

rp::dashboard::ScreenDescriptor OverviewScreen::descriptor() const {
  return {"overview", "Overview", "Command & Telemetry",
          "Home: pipeline health, review counters, and where to go next"};
}

void OverviewScreen::attach(const rp::dashboard::ScreenContext& ctx) {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (ctx.api) {
    widget_->set_control_endpoint(
        QString::fromStdString(ctx.api->base_url().origin),
        QString::fromStdString(ctx.api->auth().authorization_header));
  }
#endif
  if (ctx.navigate) {
    widget_->set_navigate_callback([nav = ctx.navigate](const std::string& uri) {
      nav(parse_local_nav_uri(uri));
    });
  }
}

void OverviewScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }

std::vector<rp::dashboard::ScreenCommand> OverviewScreen::commands() {
  if (!widget_) return {};
  return {
      {"overview.refresh", "Refresh Overview", "Overview", "F5", "reload stats pipeline health",
       [this]() { if (widget_) widget_->reload(); }},
      {"overview.jump.tasks", "Go to Tasks", "Overview", "", "home jump tasks",
       [this]() { if (widget_) widget_->jump_to("#/tasks"); }},
      {"overview.jump.jobs", "Go to Job Queue", "Overview", "", "home jump jobs queue",
       [this]() { if (widget_) widget_->jump_to("#/jobs"); }},
  };
}
#endif

}  // namespace rp::dashboard::overview
