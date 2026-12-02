// Command Telemetry screen: dense live view over read-only control routes.

#include "telemetry_screen.hpp"

#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonDocument>

#include <algorithm>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::telemetry {

namespace {

constexpr int kRefreshMs = 2000;
constexpr std::size_t kLogCap = 200;
constexpr std::size_t kSparkPoints = 120;

QLabel* panel_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

}  // namespace

TelemetryWidget::TelemetryWidget(QWidget* parent) : QWidget(parent) { build_ui(); }

void TelemetryWidget::build_ui() {
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);

  auto* top = new QHBoxLayout();
  summary_ = new QLabel(this);
  top->addWidget(summary_, 1);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), this);
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { reload(); });
  top->addWidget(refresh_btn_);
  layout->addLayout(top);

  error_label_ = new QLabel(this);
  layout->addWidget(error_label_);

  auto* grid = new QGridLayout();
  int row = 0;
  grid->addWidget(panel_title(this, QStringLiteral("GPU slots (age heat)")), row, 0);
  grid->addWidget(panel_title(this, QStringLiteral("Job queue progress")), row, 1);
  ++row;
  gpu_heat_ = new HeatStripWidget(this);
  jobs_sparkline_ = new SparklineWidget(this);
  grid->addWidget(gpu_heat_, row, 0);
  grid->addWidget(jobs_sparkline_, row, 1);
  ++row;
  grid->addWidget(panel_title(this, QStringLiteral("HPO studies (best-score fan)")), row, 0);
  grid->addWidget(panel_title(this, QStringLiteral("Bench composite DEV / EVAL")), row, 1);
  ++row;
  hpo_fan_ = new FanChartWidget(this);
  auto* bench_col = new QVBoxLayout();
  bench_dev_sparkline_ = new SparklineWidget(this);
  bench_eval_sparkline_ = new SparklineWidget(this);
  bench_col->addWidget(bench_dev_sparkline_);
  bench_col->addWidget(bench_eval_sparkline_);
  grid->addWidget(hpo_fan_, row, 0);
  grid->addLayout(bench_col, row, 1);
  ++row;
  grid->addWidget(panel_title(this, QStringLiteral("Study cloud (trials / failed / best)")), row, 0);
  grid->addWidget(panel_title(this, QStringLiteral("Event log (bus + slots)")), row, 1);
  ++row;
  cloud_ = new CloudWidget(this);
  log_ = new LiveLogWidget(this);
  grid->addWidget(cloud_, row, 0);
  grid->addWidget(log_, row, 1);
  layout->addLayout(grid, 1);

  timer_ = new QTimer(this);
  timer_->setInterval(kRefreshMs);
  connect(timer_, &QTimer::timeout, this, [this] { reload(); });
  timer_->start();
}

void TelemetryWidget::set_api(ApiClient* api) { api_ = api; }

void TelemetryWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Refreshing telemetry…"));
  // The five read-only routes; each merges into the shared snapshot.
  api_->get_json("/bus/claims", [this](const ApiResponse& resp) {
    if (!resp.ok) {
      status_strip_->set_error(resp.error.isEmpty() ? QStringLiteral("Cannot reach the control server")
                                                    : resp.error);
      error_label_->setText(QStringLiteral("bus/claims failed: ") + resp.error);
      return;
    }
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    snapshot_.gpu_slots.clear();
    parse_bus_claims(root, snapshot_);
    status_strip_->settle();
    error_label_->clear();
    render();
  });
  api_->get_json("/research/gpu-lock", [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    parse_gpu_lock(root, snapshot_);
    render();
  });
  api_->get_json("/research/runs/jobs", [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    snapshot_.jobs.clear();
    parse_jobs(root, snapshot_);
    render();
  });
  api_->get_json("/hpo/studies", [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    snapshot_.studies.clear();
    parse_studies(root, snapshot_);
    render();
  });
  api_->get_json("/bench-review/trends?metric=composite_score&split=both", [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    snapshot_.bench_dev.clear();
    snapshot_.bench_eval.clear();
    parse_bench_trends(root, snapshot_);
    render();
  });
#else
  status_strip_->settle();
#endif
}

void TelemetryWidget::set_snapshot(const Snapshot& snapshot) {
  snapshot_ = snapshot;
  loaded_ = true;
  render();
}

void TelemetryWidget::render() {
  if (!loaded_ && snapshot_.gpu_slots.empty() && snapshot_.jobs.empty() && snapshot_.studies.empty()) {
    summary_->setText(QStringLiteral("waiting for data…"));
  } else {
    const int held = static_cast<int>(std::count_if(snapshot_.gpu_slots.begin(), snapshot_.gpu_slots.end(),
                                                    [](const GpuSlot& s) { return s.held; }));
    summary_->setText(QString::fromStdString(
        "GPU " + std::to_string(held) + "/" + std::to_string(snapshot_.gpu_slots.size()) + " held · " +
        std::to_string(snapshot_.open_claims) + " open claims (" + std::to_string(snapshot_.stale_claims) +
        " stale) · " + std::to_string(snapshot_.jobs.size()) + " jobs · " +
        std::to_string(snapshot_.studies.size()) + " studies"));
  }

  // GPU slot ages as a heat strip (held = hot).
  std::vector<double> ages;
  for (const auto& s : snapshot_.gpu_slots) ages.push_back(s.held ? 1.0 : 0.15);
  gpu_heat_->set_bins(heat_bins(ages, std::max<std::size_t>(1, snapshot_.gpu_slots.size())));

  std::vector<double> progress;
  for (const auto& j : snapshot_.jobs) progress.push_back(j.progress);
  jobs_sparkline_->set_series(decimate_minmax(progress, kSparkPoints), "job progress");

  std::vector<double> bests;
  for (const auto& st : snapshot_.studies)
    if (st.has_best) bests.push_back(st.best);
  hpo_fan_->set_bands(fan_bands(bests, 5));

  bench_dev_sparkline_->set_series(decimate_minmax(snapshot_.bench_dev, kSparkPoints), "DEV composite");
  bench_eval_sparkline_->set_series(decimate_minmax(snapshot_.bench_eval, kSparkPoints), "EVAL composite");

  std::vector<std::array<double, 3>> cloud_pts;
  for (const auto& st : snapshot_.studies)
    cloud_pts.push_back({static_cast<double>(st.trials), static_cast<double>(st.failed),
                         st.has_best ? st.best : 0.0});
  cloud_->set_points(project_cloud(cloud_pts, 0.6, 0.5, 40.0));

  snapshot_.events.clear();
  for (const auto& s : snapshot_.gpu_slots) {
    append_event(snapshot_.events, kLogCap,
                 "GPU slot " + std::to_string(s.index) + (s.held ? " HELD by " + s.holder : " free"));
  }
  append_event(snapshot_.events, kLogCap,
               std::to_string(snapshot_.open_claims) + " open claims, " +
                   std::to_string(snapshot_.stale_claims) + " STALE");
  log_->set_events(snapshot_.events);
}

#if RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE
TelemetryScreen::TelemetryScreen(QWidget* parent) { widget_ = new TelemetryWidget(parent); }

rp::dashboard::ScreenDescriptor TelemetryScreen::descriptor() const {
  return {"telemetry", "Command Telemetry", "Command & Telemetry",
          "Dense live view: GPU slots, job queue, HPO studies, bench trends, agent bus (read-only)"};
}

void TelemetryScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void TelemetryScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::telemetry
