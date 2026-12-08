// Offscreen GUI smoke for the native Command Telemetry screen (lane 27 analysis suite).

#include <QApplication>
#include <QDir>
#include <QTemporaryDir>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/telemetry/register.hpp"
#include "screens/telemetry/telemetry_screen.hpp"

namespace {

int failures = 0;

void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
    ++failures;
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::telemetry::create_telemetry_screen();
  check(screen->descriptor().id == "telemetry", "descriptor id");
  check(screen->descriptor().group == "Command & Telemetry", "descriptor group");
  check(screen->widget() != nullptr, "widget exists");

  auto* widget = dynamic_cast<rp::dashboard::telemetry::TelemetryWidget*>(screen->widget());
  check(widget != nullptr, "widget type");
  if (!widget) return 1;

  // --- live refresh + animation are wired -----------------------------------
  check(widget->refresh_button() && widget->refresh_button()->text() == "Refresh", "refresh button");
  check(widget->refresh_timer() && widget->refresh_timer()->isActive(), "live refresh timer on");
  check(widget->animation_timer() && widget->animation_timer()->isActive(), "animation timer on");
  check(widget->tabs() && widget->tabs()->count() == 6, "six analysis tabs");
  check(widget->live_dot() != nullptr, "live pulse dot");

  // --- fixture: every panel gets data ---------------------------------------
  using namespace rp::dashboard::telemetry;
  Snapshot snap;
  GpuSlot held;
  held.index = 0;
  held.held = true;
  held.holder = "claude";
  held.purpose = "render cast";
  held.gpu_use = 73.0;
  held.age_minutes = 12;
  GpuSlot free;
  free.index = 1;
  free.gpu_use = 4.0;
  snap.gpu_slots = {held, free};
  snap.open_claims = 2;
  snap.stale_claims = 1;
  BusEvent ev;
  ev.when = "2026-12-02T14:10";
  ev.agent = "deepseek";
  ev.kind = "CLAIM";
  ev.title = "lane 27 telemetry";
  snap.bus_events = {ev};

  StudyRow study;
  study.name = "cast_ipa";
  study.source = "hpo";
  study.trials = 30;
  study.failed = 2;
  study.has_best = true;
  study.best = 0.71;
  StudyRow study2;
  study2.name = "_agent_x";
  study2.source = "workbench";
  study2.trials = 4;
  study2.has_best = true;
  study2.best = 0.4;
  snap.studies = {study, study2};

  snap.study_detail.valid = true;
  snap.study_detail.name = "cast_ipa";
  snap.study_detail.strategy = "optuna_nsga2";
  snap.study_detail.budget = 4;
  snap.study_detail.has_best = true;
  snap.study_detail.best = 0.71;
  for (int i = 0; i < 2; ++i) {
    TrialRow trial;
    trial.index = i;
    trial.status = i == 1 ? "failed" : "ok";
    trial.fidelity = 4;
    trial.on_pareto = i == 0;
    trial.has_objective = i == 0;
    trial.objective = 0.71;
    trial.params.push_back({"workflow_defaults.cfg", "3.5"});
    trial.run_dir = "runs/trial_000";
    snap.study_detail.trials.push_back(trial);
  }
  snap.study_detail.importance = {{"cfg", 0.4, 0.8}, {"steps", 0.1, 0.2}};
  snap.study_detail.pareto = {0};

  RunRow run;
  run.id = "abc123";
  run.name = "cast run";
  run.kind = "train";
  run.status = "running";
  run.created_at = "2026-12-02T10:00:00Z";
  run.progress = 0.25;
  RunRow run2;
  run2.id = "def456";
  run2.name = "cast run 2";
  run2.kind = "train";
  run2.status = "done";
  snap.runs = {run, run2};
  MetricRow m0;
  m0.step = 0;
  m0.values = {{"loss", 1.0}};
  MetricRow m1;
  m1.step = 10;
  m1.values = {{"loss", 0.5}};
  snap.metrics = {m0, m1};
  MetricRow c0;
  c0.step = 0;
  c0.values = {{"loss", 1.2}};
  MetricRow c1;
  c1.step = 10;
  c1.values = {{"loss", 0.6}};
  snap.compare_metrics = {c0, c1};

  PlaytestRow playtest;
  playtest.id = "p1";
  playtest.title = "playtest 1";
  playtest.status = "done";
  playtest.tester = "afonso";
  playtest.prototype = "A";
  playtest.has_score = true;
  playtest.score = 3.5;
  PlaytestRow playtest2;
  playtest2.id = "p2";
  playtest2.status = "needs_review";
  playtest2.tester = "kim";
  snap.playtests = {playtest, playtest2};

  DatasetRow dataset;
  dataset.name = "e8_smoke";
  dataset.path = "sandbox/e8_smoke";
  dataset.total = 4;
  dataset.pass = 2;
  dataset.review = 1;
  dataset.excluded = 1;
  dataset.manifest_rows = 2;
  snap.datasets = {dataset};

  snap.bench_dev = {0.72, 0.75};
  snap.bench_eval = {0.60, 0.62};

  widget->set_snapshot(snap);
  widget->resize(1400, 900);
  widget->show();
  widget->repaint();

  check(widget->gpu_cards()->slot_list().size() == 2, "gpu cards got both slots");
  check(!widget->summary_label()->text().isEmpty(), "summary rendered");
  check(widget->study_combo()->count() == 2, "study combo lists studies");
  check(widget->hpo_history()->series().size() == 1, "hpo history series");
  check(widget->hpo_importance()->bars().size() == 2, "importance bars");
  check(widget->hpo_pareto()->points().size() == 1, "pareto points");
  check(widget->hpo_trials_table()->rowCount() == 2, "trial table rows");

  // Drill-down: select trial 0 and read the detail line.
  widget->hpo_trials_table()->selectRow(0);
  check(widget->selected_trial_text().contains("cfg=3.5"), "trial drill-down shows params");
  check(widget->trial_detail_label()->text().contains("Trial #0"), "detail label updated");

  // Filtering.
  widget->study_search()->setText(QStringLiteral("nomatch"));
  check(widget->study_combo()->count() == 0, "study search filters the combo");
  widget->study_search()->clear();
  check(widget->study_combo()->count() == 2, "clearing the study search restores");

  // Training: metric + compare overlay.
  check(widget->run_combo()->count() == 2, "run combo lists runs");
  check(widget->metric_combo()->count() == 1, "metric combo lists the loss key");
  check(widget->compare_combo()->count() == 3, "compare combo has none + runs");
  widget->compare_combo()->setCurrentIndex(2);  // first run after "none"
  check(widget->training_chart()->series().size() == 2, "compare overlay drawn");
  check(widget->delta_label()->text().contains("Compare"), "delta label rendered");

  // Playtests + datasets tables.
  check(widget->playtest_table()->rowCount() == 2, "playtest table rows");
  widget->playtest_search()->setText(QStringLiteral("kim"));
  check(widget->playtest_table()->rowCount() == 1, "playtest filter");
  check(widget->dataset_table()->rowCount() == 1, "dataset table rows");
  widget->dataset_search()->setText(QStringLiteral("nomatch"));
  check(widget->dataset_table()->rowCount() == 0, "dataset filter");
  widget->dataset_search()->clear();

  // Exports: CSV for every panel and PNG for every tab.
  for (const auto* panel : {"hpo", "runs", "playtests", "datasets", "bus", "studies"}) {
    const std::string csv = widget->csv_for(panel);
    check(!csv.empty() && csv.find(',') != std::string::npos, panel);
  }
  const QByteArray shot_dir = qgetenv("RP_LANE27_SHOT_DIR");
  if (!shot_dir.isEmpty()) {
    QDir().mkpath(QString::fromLocal8Bit(shot_dir));
    for (int tab = 0; tab < widget->tabs()->count(); ++tab) {
      widget->tabs()->setCurrentIndex(tab);
      widget->repaint();
      const QString path = QString::fromLocal8Bit(shot_dir) +
                           QStringLiteral("/telemetry_lane27_tab%1.png").arg(tab);
      check(widget->export_png(path), "export png per tab");
    }
  }

  if (failures == 0) std::cout << "telemetry_gui_smoke_test: all passed\n";
  return failures == 0 ? 0 : 1;
}
