#include "report_screen.hpp"

#include <QClipboard>
#include <QGuiApplication>
#include <QHBoxLayout>
#include <QJsonDocument>

#include "json_lite.hpp"

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::report {

ReportWidget::ReportWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void ReportWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);
  connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
          [this] { reload(); });
  auto* top = new QHBoxLayout();
  auto* reload_btn = new QPushButton("Reload", this);
  connect(reload_btn, &QPushButton::clicked, this, [this] { reload(); });
  auto* copy_btn = new QPushButton("Copy markdown", this);
  connect(copy_btn, &QPushButton::clicked, this, [this] {
    if (loaded_) {
      QGuiApplication::clipboard()->setText(QString::fromStdString(metrics_.markdown));
    }
  });
  top->addWidget(reload_btn);
  top->addWidget(copy_btn);
  top->addStretch();
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);
  summary_ = new QLabel(this);
  summary_->setWordWrap(true);
  layout->addWidget(summary_);
  ledger_line_ = new QLabel(this);
  layout->addWidget(ledger_line_);
  markdown_ = new QTextBrowser(this);
  layout->addWidget(markdown_);

  check_badge_ = new QLabel(this);
  layout->addWidget(check_badge_);
  workflows_list_ = new QListWidget(this);
  layout->addWidget(workflows_list_);
}

void ReportWidget::set_api(ApiClient* api) { api_ = api; }

void ReportWidget::reload() {
  status_strip_->set_loading(QStringLiteral("Loading the report…"));
  ++in_flight_;
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  api_->get_json("/metrics", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      in_flight_ = 0;
      status_strip_->set_error(resp.error.isEmpty() ?
          QStringLiteral("Cannot reach the control server") : resp.error);
      error_label_->setText("metrics failed: " + resp.error);
      return;
    }
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      error_label_->setText("metrics: invalid JSON");
      return;
    }
    Metrics m;
    if (parse_metrics(root, m)) set_metrics(m);
  });
  api_->get_json("/workflows/check", [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    rp::dashboard::json_lite::Value root;
    if (!rp::dashboard::json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
      return;
    }
    WorkflowCheck c;
    if (parse_workflow_check(root, c)) set_workflow_check(c);
  });
#endif
}

void ReportWidget::set_metrics(const Metrics& m) {
  metrics_ = m;
  loaded_ = true;
  render();
}

void ReportWidget::set_workflow_check(const WorkflowCheck& c) {
  check_ = c;
  render();
}

void ReportWidget::render() {
  if (loaded_) {
    if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
    error_label_->clear();
    summary_->setText(QString::fromStdString(summarize_telemetry(metrics_.telemetry)));
    ledger_line_->setText(QString::fromStdString(summarize_ledger(metrics_.ledger)));
    markdown_->setPlainText(QString::fromStdString(metrics_.markdown));
  }
  check_badge_->setText(check_.ok ? "All clean" : "Issues found");
  workflows_list_->clear();
  for (const auto& w : check_.workflows) {
    const QString issues = QString::fromStdString(
        w.issues.empty() ? std::string("ok") : std::to_string(w.issues.size()) + " issue(s)");
    workflows_list_->addItem(QString::fromStdString(w.name + " · " + w.format) + " — " + issues);
  }
}

#if RP_DASHBOARD_REPORT_HAS_SCREEN_IFACE
ReportScreen::ReportScreen(QWidget* parent) { widget_ = new ReportWidget(parent); }

rp::dashboard::ScreenDescriptor ReportScreen::descriptor() const {
  return {"report", "Report", "Command & Telemetry",
          "Weekly report: telemetry + ledger markdown and pinned-workflow check"};
}

void ReportScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void ReportScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::report
