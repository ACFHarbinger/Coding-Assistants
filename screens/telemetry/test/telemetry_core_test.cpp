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

  if (failures == 0) std::cout << "telemetry_core_tests: all passed\n";
  return failures == 0 ? 0 : 1;
}
