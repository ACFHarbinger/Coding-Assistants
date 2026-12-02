// Command Telemetry screen: dense read-only view over the control server's telemetry routes.
// Lane 24 built the first generation; lane 27 adds the analysis suite (filters, cross-run
// comparison, drill-down, CSV/PNG export) and the extra read-only sources (GPU usage, bus feed,
// dataset stats). Every panel renders from a Snapshot, so the offscreen tests drive it with a
// fixture and the live path just fills the same Snapshot from the API.

#include "telemetry_screen.hpp"

#include <QDir>
#include <QFileDialog>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QPixmap>
#include <QSignalBlocker>
#include <QStringList>
#include <QVBoxLayout>
#include <QUrl>
#include <QFont>

#include <algorithm>
#include <cmath>
#include <fstream>

#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

namespace rp::dashboard::telemetry {

namespace {

constexpr int kRefreshMs = 2000;
constexpr int kAnimationMs = 120;
constexpr std::size_t kLogCap = 200;
constexpr std::size_t kSparkPoints = 120;

QLabel* panel_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

QTableWidget* make_table(QWidget* parent, const QStringList& headers) {
  auto* table = new QTableWidget(parent);
  table->setColumnCount(headers.size());
  table->setHorizontalHeaderLabels(headers);
  table->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table->setSelectionBehavior(QAbstractItemView::SelectRows);
  table->setSelectionMode(QAbstractItemView::SingleSelection);
  table->setAlternatingRowColors(true);
  table->horizontalHeader()->setStretchLastSection(true);
  table->verticalHeader()->setVisible(false);
  table->setShowGrid(false);
  return table;
}

QString num(double value, int decimals = 4) { return QString::number(value, 'f', decimals); }

void add_row(QTableWidget* table, int row, const QStringList& cells) {
  for (int col = 0; col < cells.size(); ++col) {
    auto* item = new QTableWidgetItem(cells[col]);
    table->setItem(row, col, item);
  }
}

}  // namespace

TelemetryWidget::TelemetryWidget(QWidget* parent) : QWidget(parent) {
  build_ui();
  timer_ = new QTimer(this);
  timer_->setInterval(kRefreshMs);
  connect(timer_, &QTimer::timeout, this, [this] { reload(); });
  timer_->start();
  animation_timer_ = new QTimer(this);
  animation_timer_->setInterval(kAnimationMs);
  connect(animation_timer_, &QTimer::timeout, this, [this] {
    pulse_phase_ = std::fmod(pulse_phase_ + 0.05, 1.0);
    gpu_cards_->set_pulse(0.5 + 0.5 * std::sin(pulse_phase_ * 2.0 * M_PI));
    live_dot_->set_phase(pulse_phase_);
    const double scan = loaded_ ? std::fmod(pulse_phase_ * 3.0, 1.0) : -1.0;
    hpo_history_->set_scan(scan);
    training_chart_->set_scan(scan);
  });
  animation_timer_->start();
}

void TelemetryWidget::build_ui() {
  // Local dense-terminal palette (lane-24 look, lane-27 pass): the panels paint their own
  // dark navy, so the surrounding widgets must not fall back to the light app palette.
  setStyleSheet(QStringLiteral(R"(
    QWidget { background: #0d1117; color: #d6e2f5; }
    QTabWidget::pane { border: 1px solid #2a3449; }
    QTabBar::tab { background: #161c28; color: #d6e2f5; padding: 5px 12px;
                   border: 1px solid #2a3449; }
    QTabBar::tab:selected { background: #2a3449; color: #38e0ff; }
    QTableWidget { background: #161c28; alternate-background-color: #1a2232;
                   gridline-color: #2a3449; color: #d6e2f5;
                   selection-background-color: #2a3449; selection-color: #38e0ff; }
    QTableWidget::item { padding: 2px 4px; }
    QHeaderView::section { background: #222a3c; color: #d6e2f5;
                           border: 1px solid #2a3449; padding: 3px 4px; }
    QLineEdit, QComboBox { background: #161c28; color: #d6e2f5;
                           border: 1px solid #2a3449; padding: 2px 4px; }
    QComboBox QAbstractItemView { background: #161c28; color: #d6e2f5;
                                  selection-background-color: #2a3449; }
    QPushButton { background: #222a3c; color: #d6e2f5; border: 1px solid #2a3449;
                  padding: 3px 9px; }
    QPushButton:hover { background: #2a3449; color: #38e0ff; }
    QLabel, QCheckBox { background: transparent; color: #d6e2f5; }
  )"));
  auto* layout = new QVBoxLayout(this);
  status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
  layout->addWidget(status_strip_);

  auto* header = new QHBoxLayout();
  auto* title = new QLabel(QStringLiteral("COMMAND TELEMETRY"), this);
  QFont title_font = title->font();
  title_font.setBold(true);
  title_font.setPointSize(title_font.pointSize() + 2);
  title->setFont(title_font);
  header->addWidget(title);
  live_dot_ = new PulseDot(this);
  header->addWidget(live_dot_);
  summary_ = new QLabel(this);
  summary_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  header->addWidget(summary_, 1);
  error_label_ = new QLabel(this);
  error_label_->setStyleSheet(QStringLiteral("color: #ff6060;"));
  header->addWidget(error_label_);
  refresh_btn_ = new QPushButton(QStringLiteral("Refresh"), this);
  connect(refresh_btn_, &QPushButton::clicked, this, [this] { reload(); });
  header->addWidget(refresh_btn_);
  export_png_btn_ = new QPushButton(QStringLiteral("Export PNG"), this);
  connect(export_png_btn_, &QPushButton::clicked, this, [this] { export_png_dialog(); });
  header->addWidget(export_png_btn_);
  layout->addLayout(header);

  tabs_ = new QTabWidget(this);
  tabs_->addTab(build_overview(), QStringLiteral("Overview"));
  tabs_->addTab(build_hpo(), QStringLiteral("HPO analysis"));
  tabs_->addTab(build_training(), QStringLiteral("Training runs"));
  tabs_->addTab(build_benchmarks(), QStringLiteral("Benchmarks"));
  tabs_->addTab(build_playtests(), QStringLiteral("Playtests"));
  tabs_->addTab(build_datasets(), QStringLiteral("Datasets"));
  layout->addWidget(tabs_, 1);
}

QWidget* TelemetryWidget::build_overview() {
  auto* page = new QWidget(this);
  auto* grid = new QGridLayout(page);
  grid->addWidget(panel_title(page, QStringLiteral("GPU slots · utilisation")), 0, 0, 1, 2);
  grid->addWidget(panel_title(page, QStringLiteral("Agent bus · live feed")), 0, 2);
  gpu_cards_ = new SlotCardsWidget(page);
  grid->addWidget(gpu_cards_, 1, 0, 1, 2);
  auto* bus_col = new QVBoxLayout();
  bus_search_ = new QLineEdit(page);
  bus_search_->setPlaceholderText(QStringLiteral("filter bus events…"));
  connect(bus_search_, &QLineEdit::textChanged, this, [this] { render_overview(); });
  bus_col->addWidget(bus_search_);
  bus_log_ = new LiveLogWidget(page);
  bus_col->addWidget(bus_log_, 1);
  grid->addLayout(bus_col, 1, 2, 2, 1);
  grid->addWidget(panel_title(page, QStringLiteral("DEV composite trend")), 4, 0);
  grid->addWidget(panel_title(page, QStringLiteral("EVAL composite trend")), 4, 1);
  overview_bench_dev_ = new SparklineWidget(page);
  overview_bench_eval_ = new SparklineWidget(page);
  grid->addWidget(overview_bench_dev_, 5, 0);
  grid->addWidget(overview_bench_eval_, 5, 1);
  playtest_summary_ = new QLabel(page);
  dataset_summary_ = new QLabel(page);
  grid->addWidget(playtest_summary_, 6, 0);
  grid->addWidget(dataset_summary_, 6, 1);
  grid->setRowStretch(5, 1);
  grid->setColumnStretch(0, 3);
  grid->setColumnStretch(1, 3);
  grid->setColumnStretch(2, 4);
  gpu_cards_->setMinimumWidth(480);
  return page;
}

QWidget* TelemetryWidget::build_hpo() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* filters = new QHBoxLayout();
  study_search_ = new QLineEdit(page);
  study_search_->setPlaceholderText(QStringLiteral("filter studies…"));
  connect(study_search_, &QLineEdit::textChanged, this, [this] {
    refresh_study_combo();
    render_hpo();
  });
  filters->addWidget(study_search_);
  study_combo_ = new QComboBox(page);
  connect(study_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this] {
    if (api_) load_study_detail();
    render_hpo();
  });
  filters->addWidget(study_combo_, 1);
  auto* csv = new QPushButton(QStringLiteral("Export CSV"), page);
  connect(csv, &QPushButton::clicked, this, [this] { export_csv("hpo"); });
  filters->addWidget(csv);
  layout->addLayout(filters);

  auto* grid = new QGridLayout();
  grid->addWidget(panel_title(page, QStringLiteral("Trial history")), 0, 0, 1, 2);
  grid->addWidget(panel_title(page, QStringLiteral("Parameter importance")), 0, 2);
  hpo_history_ = new LineChartWidget(page);
  hpo_importance_ = new BarChartWidget(page);
  grid->addWidget(hpo_history_, 1, 0, 1, 2);
  grid->addWidget(hpo_importance_, 1, 2);
  grid->addWidget(panel_title(page, QStringLiteral("Pareto front")), 2, 0);
  grid->addWidget(panel_title(page, QStringLiteral("Trials (drill-down: select a row)")), 2, 1, 1, 2);
  hpo_pareto_ = new ScatterWidget(page);
  hpo_trials_ = make_table(page, {QStringLiteral("trial"), QStringLiteral("status"),
                                  QStringLiteral("objective"), QStringLiteral("fidelity"),
                                  QStringLiteral("pareto"), QStringLiteral("params")});
  grid->addWidget(hpo_pareto_, 3, 0);
  grid->addWidget(hpo_trials_, 3, 1, 1, 2);
  connect(hpo_trials_, &QTableWidget::itemSelectionChanged, this, [this] {
    trial_detail_->setText(selected_trial_text());
  });
  trial_detail_ = new QLabel(page);
  trial_detail_->setWordWrap(true);
  layout->addLayout(grid, 1);
  layout->addWidget(trial_detail_);
  return page;
}

QWidget* TelemetryWidget::build_training() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* filters = new QHBoxLayout();
  run_search_ = new QLineEdit(page);
  run_search_->setPlaceholderText(QStringLiteral("filter runs…"));
  connect(run_search_, &QLineEdit::textChanged, this, [this] {
    refresh_run_combo();
    render_training();
  });
  filters->addWidget(run_search_);
  run_combo_ = new QComboBox(page);
  connect(run_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this] {
    if (api_) load_run_metrics();
    render_training();
  });
  filters->addWidget(run_combo_, 1);
  compare_combo_ = new QComboBox(page);
  compare_combo_->setToolTip(QStringLiteral("compare with…"));
  connect(compare_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this] {
    if (api_) load_run_metrics();
    render_training();
  });
  filters->addWidget(compare_combo_, 1);
  metric_combo_ = new QComboBox(page);
  connect(metric_combo_, QOverload<int>::of(&QComboBox::currentIndexChanged), this,
          [this] { render_training(); });
  filters->addWidget(metric_combo_, 1);
  auto* csv = new QPushButton(QStringLiteral("Export CSV"), page);
  connect(csv, &QPushButton::clicked, this, [this] { export_csv("runs"); });
  filters->addWidget(csv);
  layout->addLayout(filters);

  training_chart_ = new LineChartWidget(page);
  delta_label_ = new QLabel(page);
  delta_label_->setWordWrap(true);
  layout->addWidget(training_chart_, 1);
  layout->addWidget(delta_label_);
  runs_table_ = make_table(page, {QStringLiteral("id"), QStringLiteral("name"),
                                  QStringLiteral("kind"), QStringLiteral("status"),
                                  QStringLiteral("created"), QStringLiteral("progress")});
  layout->addWidget(runs_table_, 1);
  return page;
}

QWidget* TelemetryWidget::build_benchmarks() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* grid = new QGridLayout();
  grid->addWidget(panel_title(page, QStringLiteral("DEV composite trend")), 0, 0);
  grid->addWidget(panel_title(page, QStringLiteral("EVAL composite trend")), 0, 1);
  bench_dev_sparkline_ = new SparklineWidget(page);
  bench_eval_sparkline_ = new SparklineWidget(page);
  grid->addWidget(bench_dev_sparkline_, 1, 0);
  grid->addWidget(bench_eval_sparkline_, 1, 1);
  grid->addWidget(panel_title(page, QStringLiteral("Best-score fan (studies)")), 2, 0);
  grid->addWidget(panel_title(page, QStringLiteral("Study cloud (trials/failed/best)")), 2, 1);
  bench_fan_ = new FanChartWidget(page);
  bench_cloud_ = new CloudWidget(page);
  grid->addWidget(bench_fan_, 3, 0);
  grid->addWidget(bench_cloud_, 3, 1);
  layout->addLayout(grid, 1);
  auto* csv = new QPushButton(QStringLiteral("Export CSV"), page);
  connect(csv, &QPushButton::clicked, this, [this] { export_csv("studies"); });
  layout->addWidget(csv);
  return page;
}

QWidget* TelemetryWidget::build_playtests() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* filters = new QHBoxLayout();
  playtest_search_ = new QLineEdit(page);
  playtest_search_->setPlaceholderText(QStringLiteral("filter sessions…"));
  connect(playtest_search_, &QLineEdit::textChanged, this, [this] { render_playtests(); });
  filters->addWidget(playtest_search_);
  auto* csv = new QPushButton(QStringLiteral("Export CSV"), page);
  connect(csv, &QPushButton::clicked, this, [this] { export_csv("playtests"); });
  filters->addWidget(csv);
  layout->addLayout(filters);
  playtest_summary_ = new QLabel(page);
  layout->addWidget(playtest_summary_);
  playtest_table_ = make_table(page, {QStringLiteral("id"), QStringLiteral("status"),
                                      QStringLiteral("tester"), QStringLiteral("prototype"),
                                      QStringLiteral("score"), QStringLiteral("created")});
  layout->addWidget(playtest_table_, 1);
  return page;
}

QWidget* TelemetryWidget::build_datasets() {
  auto* page = new QWidget(this);
  auto* layout = new QVBoxLayout(page);
  auto* filters = new QHBoxLayout();
  dataset_search_ = new QLineEdit(page);
  dataset_search_->setPlaceholderText(QStringLiteral("filter datasets…"));
  connect(dataset_search_, &QLineEdit::textChanged, this, [this] { render_datasets(); });
  filters->addWidget(dataset_search_);
  auto* csv = new QPushButton(QStringLiteral("Export CSV"), page);
  connect(csv, &QPushButton::clicked, this, [this] { export_csv("datasets"); });
  filters->addWidget(csv);
  layout->addLayout(filters);
  dataset_summary_ = new QLabel(page);
  layout->addWidget(dataset_summary_);
  dataset_table_ = make_table(page, {QStringLiteral("dataset"), QStringLiteral("path"),
                                     QStringLiteral("total"), QStringLiteral("pass"),
                                     QStringLiteral("review"), QStringLiteral("excluded"),
                                     QStringLiteral("updated")});
  layout->addWidget(dataset_table_, 1);
  return page;
}

void TelemetryWidget::set_api(ApiClient* api) { api_ = api; }

void TelemetryWidget::set_snapshot(const Snapshot& snapshot) {
  snapshot_ = snapshot;
  loaded_ = true;
  render();
}

void TelemetryWidget::reload() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_) return;
  status_strip_->set_loading(QStringLiteral("Refreshing telemetry…"));
  auto get = [this](const QString& path, void (*parse)(const json_lite::Value&, Snapshot&)) {
    api_->get_json(path, [this, path, parse](const ApiResponse& resp) {
      if (!resp.ok) {
        error_label_->setText(path + QStringLiteral(": ") +
                              (resp.error.isEmpty() ? QStringLiteral("unreachable") : resp.error));
        return;
      }
      json_lite::Value root;
      const std::string text = resp.json.toJson(QJsonDocument::Compact).toStdString();
      if (!json_lite::parse(text, root)) {
        error_label_->setText(path + QStringLiteral(": bad JSON"));
        return;
      }
      parse(root, snapshot_);
      error_label_->clear();
      render();
    });
  };
  get(QStringLiteral("/bus/feed"), &parse_bus_feed);
  get(QStringLiteral("/research/gpu-usage"), &parse_gpu_usage);
  get(QStringLiteral("/research/runs/jobs"), &parse_jobs);
  get(QStringLiteral("/bench-review/trends?metric=composite_score&split=both"), &parse_bench_trends);
  get(QStringLiteral("/hpo/studies"), &parse_studies);
  get(QStringLiteral("/workbench/runs"), &parse_workbench_runs);
  get(QStringLiteral("/playtests/sessions"), &parse_playtests);
  get(QStringLiteral("/research/datasets"), &parse_datasets);
  QTimer::singleShot(200, this, [this] {
    status_strip_->settle();
    if (api_) {
      load_study_detail();
      load_run_metrics();
    }
  });
#else
  status_strip_->settle();
#endif
}

void TelemetryWidget::load_study_detail() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_ || !study_combo_ || study_combo_->count() == 0) return;
  const QString name = study_combo_->currentData().toString();
  if (name.isEmpty()) return;
  const QString path = QStringLiteral("/hpo/studies/") +
                       QString::fromLatin1(QUrl::toPercentEncoding(name));
  api_->get_json(path, [this](const ApiResponse& resp) {
    if (!resp.ok) return;
    json_lite::Value root;
    if (!json_lite::parse(resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) return;
    parse_hpo_detail(root, snapshot_);
    render_hpo();
  });
#endif
}

void TelemetryWidget::load_run_metrics() {
#if defined(RP_DASHBOARD_HAS_API_CLIENT) && RP_DASHBOARD_HAS_API_CLIENT
  if (!api_ || !run_combo_ || run_combo_->count() == 0) return;
  const QString id = run_combo_->currentData().toString();
  if (!id.isEmpty()) {
    api_->get_json(QStringLiteral("/workbench/runs/") + id + QStringLiteral("/metrics"),
                   [this](const ApiResponse& resp) {
                     if (!resp.ok) return;
                     json_lite::Value root;
                     if (!json_lite::parse(
                             resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
                       return;
                     }
                     parse_workbench_metrics(root, snapshot_);
                     render_training();
                   });
  }
  const QString other = compare_combo_ ? compare_combo_->currentData().toString() : QString();
  if (!other.isEmpty()) {
    api_->get_json(QStringLiteral("/workbench/runs/") + other + QStringLiteral("/metrics"),
                   [this](const ApiResponse& resp) {
                     if (!resp.ok) return;
                     json_lite::Value root;
                     if (!json_lite::parse(
                             resp.json.toJson(QJsonDocument::Compact).toStdString(), root)) {
                       return;
                     }
                     Snapshot tmp;
                     parse_workbench_metrics(root, tmp);
                     snapshot_.compare_metrics = std::move(tmp.metrics);
                     render_training();
                   });
  }
#endif
}

void TelemetryWidget::select_study(const std::string& name) {
  for (int i = 0; i < study_combo_->count(); ++i) {
    if (study_combo_->itemData(i).toString().toStdString() == name) {
      study_combo_->setCurrentIndex(i);
      return;
    }
  }
}

void TelemetryWidget::select_run(const std::string& id) {
  for (int i = 0; i < run_combo_->count(); ++i) {
    if (run_combo_->itemData(i).toString().toStdString() == id) {
      run_combo_->setCurrentIndex(i);
      return;
    }
  }
}

void TelemetryWidget::select_metric(const std::string& key) {
  for (int i = 0; i < metric_combo_->count(); ++i) {
    if (metric_combo_->itemText(i).toStdString() == key) {
      metric_combo_->setCurrentIndex(i);
      return;
    }
  }
}

void TelemetryWidget::render() {
  if (!loaded_ && snapshot_.gpu_slots.empty() && snapshot_.studies.empty() &&
      snapshot_.runs.empty()) {
    summary_->setText(QStringLiteral("waiting for data…"));
    live_dot_->set_active(false);
  } else {
    const int held = static_cast<int>(std::count_if(
        snapshot_.gpu_slots.begin(), snapshot_.gpu_slots.end(),
        [](const GpuSlot& s) { return s.held; }));
    int util = 0;
    for (const auto& s : snapshot_.gpu_slots)
      if (s.gpu_use >= 0.0) util = std::max(util, static_cast<int>(std::lround(s.gpu_use)));
    summary_->setText(QStringLiteral("GPU %1/%2 held · max util %3% · %4 open claims (%5 stale) · %6 jobs")
                          .arg(held)
                          .arg(static_cast<int>(snapshot_.gpu_slots.size()))
                          .arg(util)
                          .arg(snapshot_.open_claims)
                          .arg(snapshot_.stale_claims)
                          .arg(static_cast<int>(snapshot_.jobs.size())) +
                      QStringLiteral(" · %1 studies · %2 runs · %3 playtests · %4 datasets")
                          .arg(static_cast<int>(snapshot_.studies.size()))
                          .arg(static_cast<int>(snapshot_.runs.size()))
                          .arg(static_cast<int>(snapshot_.playtests.size()))
                          .arg(static_cast<int>(snapshot_.datasets.size())));
    live_dot_->set_active(true);
  }
  gpu_cards_->set_slots(snapshot_.gpu_slots);
  render_overview();
  render_hpo();
  render_training();
  render_benchmarks();
  render_playtests();
  render_datasets();
}

void TelemetryWidget::render_overview() {
  std::vector<std::string> lines;
  const std::string query = bus_search_->text().toStdString();
  for (const auto& ev : filter_events(snapshot_.bus_events, query)) {
    lines.push_back(ev.when + " · " + ev.agent + " · " + ev.kind + " · " + ev.title);
  }
  bus_log_->set_events(lines);
  overview_bench_dev_->set_series(decimate_minmax(snapshot_.bench_dev, kSparkPoints),
                                  "DEV composite");
  overview_bench_eval_->set_series(decimate_minmax(snapshot_.bench_eval, kSparkPoints),
                                   "EVAL composite");
  int with_score = 0;
  double score_sum = 0.0;
  for (const auto& pt : snapshot_.playtests) {
    if (!pt.has_score) continue;
    with_score += 1;
    score_sum += pt.score;
  }
  playtest_summary_->setText(
      QStringLiteral("Playtests: %1 sessions, %2 scored, avg %3")
          .arg(static_cast<int>(snapshot_.playtests.size()))
          .arg(with_score)
          .arg(with_score ? num(score_sum / with_score, 2) : QStringLiteral("—")));
  int64_t total = 0;
  for (const auto& ds : snapshot_.datasets) total += ds.total;
  dataset_summary_->setText(QStringLiteral("Datasets: %1 manifests, %2 screened images")
                                .arg(static_cast<int>(snapshot_.datasets.size()))
                                .arg(static_cast<qlonglong>(total)));
}

void TelemetryWidget::refresh_study_combo() {
  const std::string selected = study_combo_->currentData().toString().toStdString();
  const std::string query = study_search_->text().toStdString();
  QSignalBlocker block(study_combo_);
  study_combo_->clear();
  const auto filtered = filter_studies(snapshot_.studies, query);
  for (const auto& row : filtered)
    study_combo_->addItem(QString::fromStdString(row.name), QString::fromStdString(row.name));
  for (int i = 0; i < study_combo_->count(); ++i) {
    if (study_combo_->itemData(i).toString().toStdString() == selected) {
      study_combo_->setCurrentIndex(i);
      break;
    }
  }
}

void TelemetryWidget::refresh_run_combo() {
  const std::string selected = run_combo_->currentData().toString().toStdString();
  const std::string compare = compare_combo_->currentData().toString().toStdString();
  const auto filtered = filter_runs(snapshot_.runs, run_search_->text().toStdString());
  auto fill = [&](QComboBox* box, const std::string& keep, bool add_none) {
    QSignalBlocker block(box);
    box->clear();
    if (add_none) box->addItem(QStringLiteral("compare: none"), QString());
    for (const auto& row : filtered)
      box->addItem(QString::fromStdString(row.id.empty() ? row.name : row.id),
                   QString::fromStdString(row.id));
    for (int i = 0; i < box->count(); ++i) {
      if (box->itemData(i).toString().toStdString() == keep) {
        box->setCurrentIndex(i);
        break;
      }
    }
  };
  fill(run_combo_, selected, false);
  fill(compare_combo_, compare, true);
}

void TelemetryWidget::refresh_metric_combo() {
  const std::string selected = metric_combo_->currentText().toStdString();
  QSignalBlocker block(metric_combo_);
  metric_combo_->clear();
  for (const auto& key : metric_keys(snapshot_.metrics))
    metric_combo_->addItem(QString::fromStdString(key));
  for (int i = 0; i < metric_combo_->count(); ++i) {
    if (metric_combo_->itemText(i).toStdString() == selected) {
      metric_combo_->setCurrentIndex(i);
      break;
    }
  }
}

void TelemetryWidget::render_hpo() {
  refresh_study_combo();
  const auto& detail = snapshot_.study_detail;
  const auto history = trial_history_series(detail);
  std::vector<PlotSeries> plot;
  for (const auto& series : history) plot.push_back({"objective", series.xs, series.ys, theme::kCyan});
  hpo_history_->set_series(plot, QStringLiteral("trial index").toStdString(),
                           QStringLiteral("objective").toStdString());
  std::vector<BarChartWidget::Bar> bars;
  for (const auto& row : detail.importance) bars.push_back({row.param, row.eta2});
  hpo_importance_->set_bars(bars);
  std::vector<ScatterWidget::Point> points;
  for (const auto& trial : detail.trials) {
    if (!trial.has_objective) continue;
    ScatterWidget::Point point;
    point.x = trial.index + 1;
    point.y = trial.objective;
    point.highlight = trial.on_pareto;
    point.label = "#" + std::to_string(trial.index);
    points.push_back(point);
  }
  hpo_pareto_->set_points(points, QStringLiteral("trial").toStdString(),
                           QStringLiteral("objective").toStdString());
  hpo_trials_->setRowCount(static_cast<int>(detail.trials.size()));
  for (int row = 0; row < static_cast<int>(detail.trials.size()); ++row) {
    const auto& trial = detail.trials[static_cast<std::size_t>(row)];
    QString params;
    for (const auto& p : trial.params) {
      if (!params.isEmpty()) params += QStringLiteral(", ");
      params += QString::fromStdString(p.key + "=" + p.value);
    }
    add_row(hpo_trials_, row,
            {QString::number(trial.index), QString::fromStdString(trial.status),
             trial.has_objective ? num(trial.objective) : QStringLiteral("—"),
             QString::number(trial.fidelity), trial.on_pareto ? QStringLiteral("yes") : QString(),
             params});
  }
  trial_detail_->setText(selected_trial_text());
}

QString TelemetryWidget::selected_trial_text() const {
  const int row = hpo_trials_ ? hpo_trials_->currentRow() : -1;
  const auto& trials = snapshot_.study_detail.trials;
  if (row < 0 || row >= static_cast<int>(trials.size())) {
    return QStringLiteral("Select a trial to see its parameters and run directory.");
  }
  const auto& trial = trials[static_cast<std::size_t>(row)];
  QString params;
  for (const auto& p : trial.params) {
    if (!params.isEmpty()) params += QStringLiteral(" · ");
    params += QString::fromStdString(p.key + "=" + p.value);
  }
  QString text = QStringLiteral("Trial #%1 · %2 · objective %3 · fidelity %4")
                     .arg(trial.index)
                     .arg(QString::fromStdString(trial.status.empty() ? "?" : trial.status))
                     .arg(trial.has_objective ? num(trial.objective) : QStringLiteral("—"))
                     .arg(trial.fidelity);
  if (!params.isEmpty()) text += QStringLiteral(" · %1").arg(params);
  if (!trial.run_dir.empty()) text += QStringLiteral(" · runs: %1").arg(QString::fromStdString(trial.run_dir));
  if (!trial.error.empty()) text += QStringLiteral(" · error: %1").arg(QString::fromStdString(trial.error));
  return text;
}

void TelemetryWidget::render_training() {
  refresh_run_combo();
  refresh_metric_combo();
  const QString key = metric_combo_->count() ? metric_combo_->currentText() : QString();
  std::vector<PlotSeries> plot;
  if (!key.isEmpty()) {
    auto first = series_for_key(snapshot_.metrics, key.toStdString());
    if (!first.xs.empty()) plot.push_back({first.key, first.xs, first.ys, theme::kCyan});
    auto second = series_for_key(snapshot_.compare_metrics, key.toStdString());
    if (!second.xs.empty()) plot.push_back({"compare", second.xs, second.ys, theme::kMagenta});
  }
  training_chart_->set_series(plot, QStringLiteral("step").toStdString(), key.toStdString());
  if (plot.size() == 2) {
    ChartSeries a{plot[0].label, plot[0].xs, plot[0].ys};
    ChartSeries b{plot[1].label, plot[1].xs, plot[1].ys};
    auto delta = compare_series(a, b);
    delta_label_->setText(QStringLiteral("Compare: %1 aligned steps · mean Δ %2 · last Δ %3 · max |Δ| %4")
                              .arg(delta.n)
                              .arg(num(delta.mean_delta))
                              .arg(num(delta.last_delta))
                              .arg(num(delta.max_abs_delta)));
  } else {
    delta_label_->setText(QStringLiteral("Pick a metric and a second run to compare; "
                                         "curves share the step axis."));
  }
  runs_table_->setRowCount(static_cast<int>(snapshot_.runs.size()));
  for (int row = 0; row < static_cast<int>(snapshot_.runs.size()); ++row) {
    const auto& run = snapshot_.runs[static_cast<std::size_t>(row)];
    add_row(runs_table_, row,
            {QString::fromStdString(run.id), QString::fromStdString(run.name),
             QString::fromStdString(run.kind), QString::fromStdString(run.status),
             QString::fromStdString(run.created_at), num(run.progress, 2)});
  }
}

void TelemetryWidget::render_benchmarks() {
  bench_dev_sparkline_->set_series(decimate_minmax(snapshot_.bench_dev, kSparkPoints),
                                   "DEV composite");
  bench_eval_sparkline_->set_series(decimate_minmax(snapshot_.bench_eval, kSparkPoints),
                                    "EVAL composite");
  std::vector<double> bests;
  for (const auto& study : snapshot_.studies)
    if (study.has_best) bests.push_back(study.best);
  bench_fan_->set_bands(fan_bands(bests, 5));
  std::vector<std::array<double, 3>> cloud;
  for (const auto& study : snapshot_.studies)
    cloud.push_back({static_cast<double>(study.trials), static_cast<double>(study.failed),
                     study.has_best ? study.best : 0.0});
  bench_cloud_->set_points(project_cloud(cloud, 0.6, 0.5, 40.0));
}

void TelemetryWidget::render_playtests() {
  const auto filtered = filter_playtests(snapshot_.playtests, playtest_search_->text().toStdString());
  playtest_table_->setRowCount(static_cast<int>(filtered.size()));
  for (int row = 0; row < static_cast<int>(filtered.size()); ++row) {
    const auto& session = filtered[static_cast<std::size_t>(row)];
    add_row(playtest_table_, row,
            {QString::fromStdString(session.id), QString::fromStdString(session.status),
             QString::fromStdString(session.tester), QString::fromStdString(session.prototype),
             session.has_score ? num(session.score, 2) : QStringLiteral("—"),
             QString::fromStdString(session.created_at)});
  }
  playtest_summary_->setText(QStringLiteral("%1 of %2 sessions shown")
                                 .arg(static_cast<int>(filtered.size()))
                                 .arg(static_cast<int>(snapshot_.playtests.size())));
}

void TelemetryWidget::render_datasets() {
  const std::string query = dataset_search_->text().toStdString();
  std::vector<DatasetRow> filtered;
  for (const auto& row : snapshot_.datasets)
    if (matches_query(row.name + " " + row.path, query)) filtered.push_back(row);
  dataset_table_->setRowCount(static_cast<int>(filtered.size()));
  for (int row = 0; row < static_cast<int>(filtered.size()); ++row) {
    const auto& ds = filtered[static_cast<std::size_t>(row)];
    add_row(dataset_table_, row,
            {QString::fromStdString(ds.name), QString::fromStdString(ds.path),
             QString::number(ds.total), QString::number(ds.pass), QString::number(ds.review),
             QString::number(ds.excluded), QString::fromStdString(ds.created_at)});
  }
  dataset_summary_->setText(QStringLiteral("%1 of %2 datasets shown")
                                .arg(static_cast<int>(filtered.size()))
                                .arg(static_cast<int>(snapshot_.datasets.size())));
}

std::string TelemetryWidget::csv_for(const std::string& panel) const {
  std::vector<std::vector<std::string>> rows;
  if (panel == "hpo") {
    for (const auto& trial : snapshot_.study_detail.trials) {
      std::string params;
      for (const auto& p : trial.params) {
        if (!params.empty()) params += "; ";
        params += p.key + "=" + p.value;
      }
      rows.push_back({std::to_string(trial.index), trial.status,
                      trial.has_objective ? std::to_string(trial.objective) : "",
                      std::to_string(trial.fidelity), trial.on_pareto ? "yes" : "", params,
                      trial.run_dir, trial.error});
    }
    return to_csv({"trial", "status", "objective", "fidelity", "pareto", "params", "run_dir", "error"},
                  rows);
  }
  if (panel == "runs") {
    for (const auto& run : snapshot_.runs)
      rows.push_back({run.id, run.name, run.kind, run.status, run.created_at,
                      std::to_string(run.progress)});
    return to_csv({"id", "name", "kind", "status", "created", "progress"}, rows);
  }
  if (panel == "playtests") {
    for (const auto& session : snapshot_.playtests)
      rows.push_back({session.id, session.title, session.status, session.tester,
                      session.prototype, session.build, session.created_at,
                      session.has_score ? std::to_string(session.score) : ""});
    return to_csv({"id", "title", "status", "tester", "prototype", "build", "created", "score"},
                  rows);
  }
  if (panel == "datasets") {
    for (const auto& ds : snapshot_.datasets)
      rows.push_back({ds.name, ds.path, std::to_string(ds.total), std::to_string(ds.pass),
                      std::to_string(ds.review), std::to_string(ds.excluded),
                      std::to_string(ds.manifest_rows), ds.created_at});
    return to_csv({"dataset", "path", "total", "pass", "review", "excluded", "manifest_rows",
                   "created"},
                  rows);
  }
  if (panel == "bus") {
    for (const auto& ev : snapshot_.bus_events)
      rows.push_back({ev.when, ev.agent, ev.kind, ev.title});
    return to_csv({"when", "agent", "kind", "title"}, rows);
  }
  if (panel == "studies") {
    for (const auto& study : snapshot_.studies)
      rows.push_back({study.name, study.source, std::to_string(study.trials),
                      std::to_string(study.failed), study.has_best ? std::to_string(study.best) : ""});
    return to_csv({"study", "source", "trials", "failed", "best"}, rows);
  }
  return {};
}

void TelemetryWidget::export_csv(const std::string& panel) {
  const QString path = QFileDialog::getSaveFileName(
      this, QStringLiteral("Export CSV"),
      QDir::homePath() + QStringLiteral("/RoguePlay-Data/screenshots/telemetry_") +
          QString::fromStdString(panel) + QStringLiteral(".csv"),
      QStringLiteral("CSV (*.csv)"));
  if (path.isEmpty()) return;
  std::ofstream out(path.toStdString(), std::ios::binary);
  out << csv_for(panel);
}

bool TelemetryWidget::export_png(const QString& path) {
  if (path.isEmpty()) return false;
  const QPixmap shot = grab();
  return shot.save(path);
}

void TelemetryWidget::export_png_dialog() {
  const QString path = QFileDialog::getSaveFileName(
      this, QStringLiteral("Export PNG"),
      QDir::homePath() + QStringLiteral("/RoguePlay-Data/screenshots/telemetry.png"),
      QStringLiteral("PNG (*.png)"));
  if (!path.isEmpty()) export_png(path);
}

#if RP_DASHBOARD_TELEMETRY_HAS_SCREEN_IFACE
TelemetryScreen::TelemetryScreen(QWidget* parent) { widget_ = new TelemetryWidget(parent); }

rp::dashboard::ScreenDescriptor TelemetryScreen::descriptor() const {
  return {"telemetry", "Command Telemetry", "Command & Telemetry",
          "Dense live view with analysis: GPU slots/utilisation, HPO studies, training runs, "
          "benchmarks, playtests, datasets, agent bus (read-only)"};
}

void TelemetryScreen::attach(const rp::dashboard::ScreenContext& ctx) {
  ctx_ = ctx;
  widget_->set_api(ctx.api);
}

void TelemetryScreen::on_activated(const rp::dashboard::NavigationRequest&) { widget_->reload(); }
#endif

}  // namespace rp::dashboard::telemetry
