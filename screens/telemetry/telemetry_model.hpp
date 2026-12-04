#pragma once

// Qt-free core for the "Command Telemetry" screen (TASKS lane 24, extended by lane 27):
// parses the read-only control routes into one Snapshot plus reusable analysis models
// (filtering, cross-run comparison, CSV, chart series). No Qt here, so ctest exercises
// everything except painting.

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "json_lite.hpp"

namespace rp::dashboard::telemetry {

// json_lite.hpp is the shared per-screen copy (currently namespaced under `bus`).
namespace json_lite = rp::dashboard::bus::json_lite;

struct GpuSlot {
  int index = 0;
  bool held = false;
  std::string holder;
  std::string purpose;      // holder purpose from /research/gpu-usage
  int64_t age_minutes = -1;  // -1 unknown
  bool stale = false;
  double gpu_use = -1.0;    // percent, -1 unknown
  bool remote = false;
};

struct JobRow {
  std::string id;
  std::string kind;
  std::string state;
  double progress = 0.0;  // 0..1 when known
};

struct ParamValue {
  std::string key;
  std::string value;
};

struct TrialRow {
  int index = 0;
  std::string status;
  double objective = 0.0;
  double mean = 0.0;
  double se = 0.0;
  int fidelity = 0;
  bool on_pareto = false;
  bool has_objective = false;
  std::string run_dir;
  std::string error;
  std::vector<ParamValue> params;
};

struct ParamImportance {
  std::string param;
  double eta2 = 0.0;
  double share = 0.0;
};

struct StudyDetail {
  bool valid = false;
  std::string name;
  std::string strategy;
  std::string evaluator;
  int64_t budget = 0;
  int64_t n_trials = 0;
  int64_t n_failed = 0;
  double best = 0.0;
  bool has_best = false;
  std::vector<TrialRow> trials;
  std::vector<ParamImportance> importance;
  std::vector<int> pareto;
};

struct StudyRow {
  std::string name;
  std::string source;  // "hpo" | "workbench"
  int64_t trials = 0;
  int64_t failed = 0;
  double best = 0.0;
  bool has_best = false;
};

struct MetricRow {
  double step = 0.0;
  std::vector<std::pair<std::string, double>> values;
};

struct RunRow {
  std::string id;
  std::string name;
  std::string kind;
  std::string status;
  std::string created_at;
  double progress = 0.0;
};

struct PlaytestRow {
  std::string id;
  std::string title;
  std::string status;
  std::string tester;
  std::string prototype;
  std::string build;
  std::string created_at;
  double score = 0.0;
  bool has_score = false;
};

struct DatasetRow {
  std::string name;
  std::string path;
  std::string created_at;
  int64_t total = 0;
  int64_t pass = 0;
  int64_t review = 0;
  int64_t excluded = 0;
  int64_t manifest_rows = 0;
};

struct BusEvent {
  std::string when;
  std::string agent;
  std::string kind;
  std::string title;
};

struct Snapshot {
  std::string fetched_at;
  std::vector<GpuSlot> gpu_slots;
  int64_t open_claims = 0;
  int64_t stale_claims = 0;
  std::vector<JobRow> jobs;
  std::vector<StudyRow> studies;
  std::vector<double> bench_dev;    // composite_score per run, DEV split
  std::vector<double> bench_eval;   // EVAL split
  std::vector<std::string> events;  // live log, newest last
  // Lane 27 sources.
  std::vector<BusEvent> bus_events;
  std::vector<RunRow> runs;
  std::vector<MetricRow> metrics;  // selected run's /metrics rows (oldest first)
  std::vector<MetricRow> compare_metrics;  // second run's /metrics rows, for the compare overlay
  std::vector<PlaytestRow> playtests;
  std::vector<DatasetRow> datasets;
  StudyDetail study_detail;  // selected study's /hpo/studies/<name>
};

// Route parsers — all defensive: unknown/missing fields keep defaults, so a
// control-server version skew degrades to empty panels instead of errors.
void parse_bus_claims(const json_lite::Value& root, Snapshot& s);
void parse_gpu_lock(const json_lite::Value& root, Snapshot& s);
void parse_jobs(const json_lite::Value& root, Snapshot& s);
void parse_studies(const json_lite::Value& root, Snapshot& s);
void parse_bench_trends(const json_lite::Value& root, Snapshot& s);
// Lane 27 parsers.
void parse_gpu_usage(const json_lite::Value& root, Snapshot& s);
void parse_bus_feed(const json_lite::Value& root, Snapshot& s);
void parse_hpo_detail(const json_lite::Value& root, Snapshot& s);
void parse_workbench_runs(const json_lite::Value& root, Snapshot& s);
void parse_workbench_metrics(const json_lite::Value& root, Snapshot& s);
void parse_playtests(const json_lite::Value& root, Snapshot& s);
void parse_datasets(const json_lite::Value& root, Snapshot& s);

// --- analysis helpers (pure, testable) ---------------------------------------

// Case-insensitive substring match; an empty query matches everything.
bool matches_query(const std::string& text, const std::string& query);
std::vector<StudyRow> filter_studies(const std::vector<StudyRow>& in, const std::string& query,
                                     const std::string& source = "");
std::vector<RunRow> filter_runs(const std::vector<RunRow>& in, const std::string& query);
std::vector<BusEvent> filter_events(const std::vector<BusEvent>& in, const std::string& query);
std::vector<PlaytestRow> filter_playtests(const std::vector<PlaytestRow>& in,
                                          const std::string& query);

// Trial objectives in trial-index order (x = index + 1) for the history chart.
struct ChartSeries {
  std::string key;
  std::vector<double> xs;
  std::vector<double> ys;
};
std::vector<ChartSeries> trial_history_series(const StudyDetail& detail);
std::vector<double> importance_values(const StudyDetail& detail);

// A metric series for one key of the parsed metrics rows.
ChartSeries series_for_key(const std::vector<MetricRow>& rows, const std::string& key);
std::vector<std::string> metric_keys(const std::vector<MetricRow>& rows);

struct SeriesDelta {
  int n = 0;
  double mean_a = 0.0;
  double mean_b = 0.0;
  double mean_delta = 0.0;
  double last_delta = 0.0;
  double max_abs_delta = 0.0;
  std::vector<double> deltas;  // b - a per aligned step
};
// Align two series on their step union (linear interpolation between neighbours) and summarise.
SeriesDelta compare_series(const ChartSeries& a, const ChartSeries& b);

// CSV: RFC 4180 quoting (quotes doubled, fields with commas/quotes/newlines wrapped).
std::string csv_escape(const std::string& field);
std::string to_csv(const std::vector<std::string>& headers,
                   const std::vector<std::vector<std::string>>& rows);

// --- widget models -----------------------------------------------------------

// Min/max decimation to at most ``max_points`` buckets (keeps peaks visible).
std::vector<double> decimate_minmax(const std::vector<double>& in, std::size_t max_points);

// Normalized (0..1) mean intensity per bin for a heat strip.
std::vector<double> heat_bins(const std::vector<double>& in, std::size_t bins);

struct FanBand {
  double lo = 0, mid = 0, hi = 0;  // expanding percentile band around the last value
};
// Fan chart bands: band i spans [q(0.5 - w), q(0.5 + w)] around the median with
// width w shrinking per band, centred on the final value.
std::vector<FanBand> fan_bands(const std::vector<double>& in, std::size_t bands);

struct Point2 {
  double x = 0, y = 0, depth = 0;  // depth for size/alpha falloff
};
// Rotate (yaw, pitch) and orthographically project 3D points to 2D, scaled to fit.
std::vector<Point2> project_cloud(const std::vector<std::array<double, 3>>& pts, double yaw,
                                  double pitch, double scale);

// Append one line to the capped live log (newest last, max ``cap`` entries).
void append_event(std::vector<std::string>& log, std::size_t cap, std::string line);

// "0h45" / "2h05" / "?".
std::string format_age(int64_t minutes);

}  // namespace rp::dashboard::telemetry
