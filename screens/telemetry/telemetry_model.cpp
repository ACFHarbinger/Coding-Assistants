// Qt-free core for the Command Telemetry screen: route parsers + widget models.

#include "telemetry_model.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace rp::dashboard::telemetry {

namespace {

double number_of(const json_lite::Value* v) {
  if (!v || !v->is_number()) return 0.0;
  return v->type == json_lite::Value::Type::Int ? static_cast<double>(v->int_val) : v->double_val;
}

}  // namespace

void parse_bus_claims(const json_lite::Value& root, Snapshot& s) {
  s.open_claims = root.int_or("open_claims", s.open_claims);
  s.stale_claims = root.int_or("stale", s.stale_claims);
  if (const auto* slots = root.find("gpu_slots")) {
    if (slots->is_array()) {
      for (const auto& sv : slots->arr_val) {
        GpuSlot slot;
        slot.index = static_cast<int>(sv.int_or("slot", sv.int_or("index", slot.index)));
        slot.held = sv.bool_or("held", false);
        slot.holder = sv.string_or("holder");
        slot.age_minutes = sv.int_or("age_minutes", -1);
        slot.stale = sv.bool_or("stale", false);
        s.gpu_slots.push_back(std::move(slot));
      }
    }
  }
}

void parse_gpu_lock(const json_lite::Value& root, Snapshot& s) {
  if (const auto* slots = root.find("slots")) {
    if (slots->is_array()) {
      for (const auto& sv : slots->arr_val) {
        const int index = static_cast<int>(sv.int_or("index", 0));
        const bool held = sv.bool_or("lock", false) || !sv.string_or("lock_holder").empty();
        const std::string holder = sv.string_or("lock_holder");
        GpuSlot* existing = nullptr;
        for (auto& slot : s.gpu_slots)
          if (slot.index == index) existing = &slot;
        if (existing) {
          existing->held = held;
          if (!holder.empty()) existing->holder = holder;
        } else {
          GpuSlot slot;
          slot.index = index;
          slot.held = held;
          slot.holder = holder;
          s.gpu_slots.push_back(std::move(slot));
        }
      }
    }
  }
}

void parse_jobs(const json_lite::Value& root, Snapshot& s) {
  const json_lite::Value* jobs = root.find("jobs");
  if (!jobs && root.is_array()) jobs = &root;
  if (!jobs || !jobs->is_array()) return;
  for (const auto& jv : jobs->arr_val) {
    JobRow row;
    row.id = jv.string_or("id", jv.string_or("job_id"));
    row.kind = jv.string_or("kind", jv.string_or("type"));
    row.state = jv.string_or("state", jv.string_or("status"));
    if (const auto* p = jv.find("progress")) row.progress = number_of(p);
    s.jobs.push_back(std::move(row));
  }
}

void parse_studies(const json_lite::Value& root, Snapshot& s) {
  const json_lite::Value* studies = root.find("studies");
  if (!studies || !studies->is_array()) return;
  for (const auto& sv : studies->arr_val) {
    StudyRow row;
    row.name = sv.string_or("name");
    row.source = sv.string_or("source", "hpo");
    row.trials = sv.int_or("trials", 0);
    row.failed = sv.int_or("failed", 0);
    if (const auto* best = sv.find("best")) {
      if (best->is_number()) {
        row.has_best = true;
        row.best = number_of(best);
      }
    }
    s.studies.push_back(std::move(row));
  }
}

void parse_bench_trends(const json_lite::Value& root, Snapshot& s) {
  auto read_series = [](const json_lite::Value* series, std::vector<double>& out) {
    if (!series || !series->is_array()) return;
    for (const auto& pv : series->arr_val) {
      if (const auto* v = pv.find("value")) out.push_back(number_of(v));
      else if (pv.is_number()) out.push_back(number_of(&pv));
    }
  };
  if (const auto* series = root.find("series")) {
    read_series(series->find("dev"), s.bench_dev);
    read_series(series->find("eval"), s.bench_eval);
  }
}

std::vector<double> decimate_minmax(const std::vector<double>& in, std::size_t max_points) {
  if (max_points == 0 || in.size() <= max_points) return in;
  std::vector<double> out;
  out.reserve(max_points);
  const double bucket = static_cast<double>(in.size()) / static_cast<double>(max_points);
  for (std::size_t i = 0; i < max_points; ++i) {
    const std::size_t begin = static_cast<std::size_t>(i * bucket);
    const std::size_t end = std::min(in.size(), static_cast<std::size_t>((i + 1) * bucket) + 1);
    if (begin >= in.size()) break;
    double lo = in[begin], hi = in[begin];
    for (std::size_t j = begin; j < end && j < in.size(); ++j) {
      lo = std::min(lo, in[j]);
      hi = std::max(hi, in[j]);
    }
    out.push_back((lo + hi) / 2.0);
  }
  return out;
}

std::vector<double> heat_bins(const std::vector<double>& in, std::size_t bins) {
  std::vector<double> out(bins, 0.0);
  if (in.empty() || bins == 0) return out;
  double lo = in.front(), hi = in.front();
  for (double v : in) {
    lo = std::min(lo, v);
    hi = std::max(hi, v);
  }
  const double span = hi - lo;
  if (span <= 0.0) {
    std::fill(out.begin(), out.end(), 0.5);
    return out;
  }
  for (double v : in) {
    const std::size_t bin = std::min(bins - 1, static_cast<std::size_t>((v - lo) / span * bins));
    out[bin] += 1.0;
  }
  const double max_count = *std::max_element(out.begin(), out.end());
  for (double& v : out) v /= max_count;
  return out;
}

std::vector<FanBand> fan_bands(const std::vector<double>& in, std::size_t bands) {
  std::vector<FanBand> out;
  if (in.empty() || bands == 0) return out;
  std::vector<double> sorted = in;
  std::sort(sorted.begin(), sorted.end());
  const double last = in.back();
  auto quantile = [&](double q) {
    if (q <= 0.0) return sorted.front();
    if (q >= 1.0) return sorted.back();
    const double pos = q * (sorted.size() - 1);
    const std::size_t i = static_cast<std::size_t>(pos);
    const double frac = pos - i;
    return sorted[i] * (1 - frac) + sorted[std::min(i + 1, sorted.size() - 1)] * frac;
  };
  for (std::size_t i = 0; i < bands; ++i) {
    const double w = 0.5 * std::pow(0.6, static_cast<double>(i));  // narrower per band
    FanBand band;
    band.mid = last;
    band.lo = std::min(last, quantile(0.5 - w));
    band.hi = std::max(last, quantile(0.5 + w));
    out.push_back(band);
  }
  return out;
}

std::vector<Point2> project_cloud(const std::vector<std::array<double, 3>>& pts, double yaw,
                                  double pitch, double scale) {
  std::vector<Point2> out;
  out.reserve(pts.size());
  const double cy = std::cos(yaw), sy = std::sin(yaw);
  const double cp = std::cos(pitch), sp = std::sin(pitch);
  for (const auto& p : pts) {
    // yaw around Y, then pitch around X
    const double x1 = p[0] * cy + p[2] * sy;
    const double z1 = -p[0] * sy + p[2] * cy;
    const double y2 = p[1] * cp - z1 * sp;
    const double z2 = p[1] * sp + z1 * cp;
    out.push_back({x1 * scale, -y2 * scale, z2});
  }
  return out;
}

void append_event(std::vector<std::string>& log, std::size_t cap, std::string line) {
  if (cap == 0) return;
  log.push_back(std::move(line));
  if (log.size() > cap) log.erase(log.begin(), log.begin() + (log.size() - cap));
}

std::string format_age(int64_t minutes) {
  if (minutes < 0) return "?";
  const int64_t h = minutes / 60;
  const int64_t m = minutes % 60;
  if (h == 0) return std::to_string(m) + "m";
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%lldh%02lld", static_cast<long long>(h),
                static_cast<long long>(m));
  return buf;
}

}  // namespace rp::dashboard::telemetry
