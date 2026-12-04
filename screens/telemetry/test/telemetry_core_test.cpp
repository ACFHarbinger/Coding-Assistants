// Qt-free core tests for the Command Telemetry screen: route parsers and the
// reusable widget models (decimation, heat strip, fan chart, cloud, live log).

#include <cmath>
#include <iostream>
#include <string>

#include "../telemetry_model.hpp"

using rp::dashboard::telemetry::Snapshot;
using rp::dashboard::telemetry::json_lite::Value;

namespace {

int failures = 0;
void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "CORE FAIL: " << msg << "\n";
    ++failures;
  }
}

Value parse(const char* text) {
  Value v;
  if (!rp::dashboard::telemetry::json_lite::parse(text, v)) {
    std::cerr << "CORE FAIL: synthetic JSON did not parse: " << text << "\n";
    ++failures;
  }
  return v;
}

}  // namespace

int main() {
  using namespace rp::dashboard::telemetry;

  // --- parsers ---
  {
    Snapshot s;
    parse_bus_claims(parse(R"({"open_claims": 3, "stale": 1,
      "gpu_slots": [{"slot": 0, "held": true, "holder": "claude", "age_minutes": 30, "stale": false},
                    {"slot": 1, "held": false, "age_minutes": -1}]})"),
                     s);
    check(s.open_claims == 3, "open_claims parsed");
    check(s.stale_claims == 1, "stale parsed");
    check(s.gpu_slots.size() == 2, "two slots");
    check(s.gpu_slots[0].held && s.gpu_slots[0].holder == "claude", "slot 0 held by claude");
    check(!s.gpu_slots[1].held, "slot 1 free");
  }
  {
    Snapshot s;
    parse_bus_claims(parse(R"({"gpu_slots": [{"slot": 0, "held": true, "holder": "claude"}]})"), s);
    parse_gpu_lock(parse(R"({"lock": true, "slots": [{"index": 0, "lock": true, "lock_holder": "claude"},
                                                      {"index": 1, "lock": false}]})"),
                     s);
    check(s.gpu_slots.size() == 2, "gpu-lock merges by index, no duplicate");
    check(s.gpu_slots[0].held && s.gpu_slots[0].holder == "claude", "slot 0 merged");
    check(!s.gpu_slots[1].held, "slot 1 appended free");
  }
  {
    Snapshot s;
    parse_jobs(parse(R"({"jobs": [{"id": "abc", "kind": "comfy", "state": "running", "progress": 0.5},
                                  {"id": "def", "kind": "train", "state": "queued"}]})"),
               s);
    check(s.jobs.size() == 2, "two jobs");
    check(s.jobs[0].progress == 0.5, "job progress");
    check(s.jobs[1].progress == 0.0, "missing progress defaults to 0");
  }
  {
    Snapshot s;
    parse_studies(parse(R"({"studies": [{"name": "cast_ipa", "trials": 30, "failed": 0, "best": 0.71},
                                        {"name": "wb-x", "source": "workbench", "trials": 1}]})"),
                  s);
    check(s.studies.size() == 2, "two studies");
    check(s.studies[0].has_best && std::fabs(s.studies[0].best - 0.71) < 1e-9, "best parsed");
    check(!s.studies[1].has_best, "missing best stays unknown");
    check(s.studies[1].source == "workbench", "source parsed");
  }
  {
    Snapshot s;
    parse_bench_trends(parse(R"({"series": {"dev": [{"value": 0.72}, {"value": 0.75}],
                                             "eval": [{"value": 0.60}]}})"),
                       s);
    check(s.bench_dev.size() == 2 && std::fabs(s.bench_dev[1] - 0.75) < 1e-9, "dev series");
    check(s.bench_eval.size() == 1, "eval series");
  }
  {
    // Defensive: wrong shapes degrade to empty, never crash.
    Snapshot s;
    parse_bus_claims(parse(R"({"gpu_slots": "nope", "open_claims": "x"})"), s);
    parse_jobs(parse(R"({"jobs": 42})"), s);
    parse_studies(parse(R"({"studies": {}})"), s);
    check(s.gpu_slots.empty() && s.jobs.empty() && s.studies.empty(), "bad shapes -> empty");
    check(s.open_claims == 0, "non-int open_claims -> 0");
  }

  // --- widget models ---
  {
    std::vector<double> in(1000);
    for (std::size_t i = 0; i < in.size(); ++i) in[i] = std::sin(i * 0.1) + (i == 500 ? 5.0 : 0.0);
    auto out = decimate_minmax(in, 100);
    check(out.size() == 100, "decimate to exactly max_points");
    auto same = decimate_minmax(in, 2000);
    check(same.size() == 1000, "no upscale when under the cap");
    check(decimate_minmax({}, 10).empty(), "empty in -> empty out");
  }
  {
    auto bins = heat_bins({0.0, 1.0, 1.0, 1.0, 2.0}, 2);
    check(bins.size() == 2, "heat bins count");
    check(std::fabs(bins[1] - 1.0) < 1e-9 && bins[0] < 1.0, "hot bin normalized to 1");
    auto flat = heat_bins({3.0, 3.0}, 4);
    check(flat.size() == 4 && std::fabs(flat[0] - 0.5) < 1e-9, "constant series -> mid intensity");
  }
  {
    std::vector<double> samples;
    for (int i = 0; i < 100; ++i) samples.push_back(i * 0.01);
    auto bands = fan_bands(samples, 5);
    check(bands.size() == 5, "five fan bands");
    check(bands[0].lo <= bands[0].mid && bands[0].mid <= bands[0].hi, "band ordering");
    check(bands[0].hi - bands[0].lo >= bands[4].hi - bands[4].lo, "outer band widest");
    check(std::fabs(bands.back().mid - 0.99) < 1e-9, "fan centred on last value");
  }
  {
    std::vector<std::array<double, 3>> pts = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {-1, -1, -1}};
    auto proj = project_cloud(pts, 0.0, 0.0, 10.0);
    check(proj.size() == 4, "cloud projects all points");
    check(std::fabs(proj[0].x - 10.0) < 1e-9 && std::fabs(proj[0].y) < 1e-9, "x axis projects to x");
    check(std::fabs(proj[1].y + 10.0) < 1e-9, "y axis projects to -y (screen up)");
    auto rot = project_cloud(pts, M_PI / 2, 0.0, 10.0);
    check(std::fabs(rot[0].x) < 1e-9, "yaw rotates x into z");
  }
  {
    std::vector<std::string> log;
    for (int i = 0; i < 300; ++i) append_event(log, 200, "line " + std::to_string(i));
    check(log.size() == 200, "log capped at 200");
    check(log.front() == "line 100" && log.back() == "line 299", "log keeps newest");
  }
  {
    check(format_age(-1) == "?", "unknown age");
    check(format_age(45) == "45m", "minutes");
    check(format_age(125) == "2h05", "hours");
  }

  // --- lane 27: HPO study detail, GPU usage, feed, training runs, CSV --------
  {
    Snapshot s;
    parse_hpo_detail(parse(R"({"name": "cast_x", "strategy": "optuna_nsga2", "evaluator": "benchmark",
      "budget": 4, "n_trials": 2, "n_failed": 1, "best": {"index": 0, "objective": 0.71},
      "pareto": [0, 1],
      "importance": [{"name": "cfg", "eta2": 0.4, "share": 0.8}, {"name": "steps", "eta2": 0.1, "share": 0.2}],
      "trials": [
        {"index": 0, "status": "ok", "objective": 0.71, "mean": 0.70, "se": 0.01, "fidelity": 4,
         "on_pareto": true, "run_dir": "runs/t1", "params": {"cfg": 3.5, "sampler": "euler"}},
        {"index": 1, "status": "failed", "error": "boom", "params": {"cfg": 4.0}}]})"),
                     s);
    check(s.study_detail.valid && s.study_detail.name == "cast_x", "hpo detail name");
    check(s.study_detail.has_best && std::fabs(s.study_detail.best - 0.71) < 1e-9, "hpo best");
    check(s.study_detail.pareto.size() == 2, "hpo pareto indices");
    check(s.study_detail.importance.size() == 2 && s.study_detail.importance[0].param == "cfg",
          "hpo importance order kept");
    check(s.study_detail.trials.size() == 2, "hpo trials");
    const auto& t0 = s.study_detail.trials[0];
    check(t0.has_objective && std::fabs(t0.objective - 0.71) < 1e-9 && t0.on_pareto, "trial 0 fields");
    check(t0.params.size() == 2 && t0.params[0].key == "cfg" && t0.params[0].value == "3.5",
          "trial params rendered");
    check(!s.study_detail.trials[1].has_objective && s.study_detail.trials[1].error == "boom",
          "failed trial has no objective");
    auto history = trial_history_series(s.study_detail);
    check(history.size() == 1 && history[0].xs.size() == 1 && std::fabs(history[0].ys[0] - 0.71) < 1e-9,
          "trial history series skips failed trials");
    auto importances = importance_values(s.study_detail);
    check(importances.size() == 2 && std::fabs(importances[1] - 0.1) < 1e-9, "importance values");
  }
  {
    Snapshot s;
    parse_bus_claims(parse(R"({"open_claims": 2, "stale": 0,
      "gpu_slots": [{"slot": 0, "held": true, "holder": "claude"}]})"), s);
    parse_gpu_usage(parse(R"({"slots": [
      {"slot": 0, "lock": "held", "gpu_use": 37.5,
       "holder": {"holder": "claude", "pid": 9, "purpose": "render"}},
      {"slot": 1, "lock": "free", "gpu_use": null}]})"), s);
    check(s.gpu_slots.size() == 2, "gpu-usage appends the free slot");
    check(std::fabs(s.gpu_slots[0].gpu_use - 37.5) < 1e-9, "gpu use merged by slot");
    check(s.gpu_slots[0].purpose == "render", "holder purpose merged");
    check(s.gpu_slots[1].gpu_use < 0.0 && !s.gpu_slots[1].held, "unknown use stays -1");
  }
  {
    Snapshot s;
    parse_bus_feed(parse(R"({"events": [
      {"when": "2026-12-02T13:47", "agent": "rogueplay", "kind": "REQUEST", "title": "NEW LANES 27-30"},
      {"when": "2026-12-02T14:10", "agent": "deepseek", "kind": "CLAIM", "title": "lane 27"}]})"), s);
    check(s.bus_events.size() == 2, "bus feed events");
    check(filter_events(s.bus_events, "deepseek").size() == 1, "event filter by agent");
    check(filter_events(s.bus_events, "lanes").size() == 1, "event filter case-insensitive title");
    check(filter_events(s.bus_events, "").size() == 2, "empty query keeps all");
  }
  {
    Snapshot s;
    parse_workbench_runs(parse(R"({"runs": [
      {"id": "abc", "kind": "train", "status": "running", "created_at": "2026-12-02T10:00:00Z",
       "request": {"name": "cast run 1"}, "progress": 0.25},
      {"id": "def", "kind": "solver", "status": "done", "created_at": "2026-12-02T09:00:00Z"}]})"), s);
    check(s.runs.size() == 2 && s.runs[0].name == "cast run 1", "runs parsed with request name");
    check(std::fabs(s.runs[0].progress - 0.25) < 1e-9, "run progress");
    check(filter_runs(s.runs, "solver").size() == 1, "run filter by kind");
    check(filter_runs(s.runs, "cast").size() == 1, "run filter by name");
  }
  {
    Snapshot s;
    parse_workbench_metrics(parse(R"({"metrics": [
      {"step": 0, "values": {"loss": 1.0, "acc": 0.1}},
      {"step": 10, "values": {"loss": 0.5, "acc": 0.2}},
      {"step": 20, "values": {"loss": 0.4}}]})"), s);
    check(s.metrics.size() == 3, "metric rows");
    auto keys = metric_keys(s.metrics);
    check(keys.size() == 2 && keys[0] == "loss" && keys[1] == "acc", "metric keys in first-seen order");
    auto loss = series_for_key(s.metrics, "loss");
    check(loss.xs.size() == 3 && std::fabs(loss.ys[2] - 0.4) < 1e-9, "series for key");
    ChartSeries base{"loss", {0, 10, 20}, {1.0, 0.5, 0.4}};
    ChartSeries other{"loss", {0, 10, 20}, {1.2, 0.7, 0.6}};
    auto delta = compare_series(base, other);
    check(delta.n == 3 && std::fabs(delta.mean_delta - 0.2) < 1e-9, "compare mean delta");
    check(std::fabs(delta.last_delta - 0.2) < 1e-9, "compare last delta");
    check(std::fabs(delta.max_abs_delta - 0.2) < 1e-9, "compare max abs delta");
    ChartSeries sparse{"loss", {5, 15}, {1.1, 0.6}};
    auto interp = compare_series(base, sparse);
    check(interp.n == 5 && std::fabs(interp.deltas[0] - 0.1) < 1e-9 &&
              std::fabs(interp.deltas[1] - 0.35) < 1e-9,
          "compare interpolates at missing steps");
  }
  {
    Snapshot s;
    parse_playtests(parse(R"({"sessions": [
      {"id": "p1", "status": "done", "tester": "afonso", "prototype": "A", "score_avg": 3.5,
       "created_at": "2026-12-02T08:00:00Z", "build_commit": "abc"},
      {"id": "p2", "status": "needs_review", "tester": "kim", "prototype": "B"}]})"), s);
    check(s.playtests.size() == 2 && s.playtests[0].has_score, "playtests parsed");
    check(filter_playtests(s.playtests, "kim").size() == 1, "playtest filter by tester");
  }
  {
    Snapshot s;
    parse_datasets(parse(R"({"datasets": [
      {"name": "e8_smoke", "path": "sandbox/e8_smoke", "created_at": "2026-12-02T10:00:00Z",
       "total": 4, "pass": 2, "review": 1, "excluded": 1, "manifest_rows": 2}]})"), s);
    check(s.datasets.size() == 1 && s.datasets[0].pass == 2 && s.datasets[0].review == 1,
          "datasets parsed");
  }
  {
    std::vector<StudyRow> studies = {{"cast_ipa", "hpo", 30, 2, 0.71, true},
                                     {"_agent_x", "workbench", 4, 0, 0.5, true}};
    check(filter_studies(studies, "cast").size() == 1, "study filter by name");
    check(filter_studies(studies, "", "workbench").size() == 1, "study filter by source");
    check(filter_studies(studies, "hpo").size() == 1, "study filter matches text");
    check(!matches_query("Cast IPA", "ipa2"), "query is a substring, not fuzzy");
    check(matches_query("cast_ipa", "IPA"), "query is case-insensitive");
  }
  {
    check(csv_escape("plain") == "plain", "csv plain field");
    check(csv_escape("a,b") == "\"a,b\"", "csv comma quoted");
    check(csv_escape("q\"uote") == "\"q\"\"uote\"", "csv quote doubled");
    auto csv = to_csv({"run", "note"}, {{"r1", "a,b"}, {"r2", "q\"x"}});
    check(csv == "run,note\r\nr1,\"a,b\"\r\nr2,\"q\"\"x\"\r\n", "csv document shape");
  }

  if (failures == 0) std::cout << "telemetry_core_tests: all passed\n";
  return failures == 0 ? 0 : 1;
}
