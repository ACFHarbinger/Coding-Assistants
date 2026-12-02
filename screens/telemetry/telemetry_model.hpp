#pragma once

// Qt-free core for the "Command Telemetry" screen (TASKS lane 24): parses the
// read-only control routes into one Snapshot and provides the reusable widget
// models (sparkline decimation, heat strip, fan chart, 3D cloud projection,
// capped live log). No Qt here, so ctest exercises everything except painting.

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
  int64_t age_minutes = -1;  // -1 unknown
  bool stale = false;
};

struct JobRow {
  std::string id;
  std::string kind;
  std::string state;
  double progress = 0.0;  // 0..1 when known
};

struct StudyRow {
  std::string name;
  std::string source;  // "hpo" | "workbench"
  int64_t trials = 0;
  int64_t failed = 0;
  double best = 0.0;
  bool has_best = false;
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
};

// Route parsers — all defensive: unknown/missing fields keep defaults, so a
// control-server version skew degrades to empty panels instead of errors.
void parse_bus_claims(const json_lite::Value& root, Snapshot& s);
void parse_gpu_lock(const json_lite::Value& root, Snapshot& s);
void parse_jobs(const json_lite::Value& root, Snapshot& s);
void parse_studies(const json_lite::Value& root, Snapshot& s);
void parse_bench_trends(const json_lite::Value& root, Snapshot& s);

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
