// Qt-free core for the Command Telemetry screen: route parsers + widget models.

#include "telemetry_model.hpp"

#include <algorithm>
#include <cctype>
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

// --- lane 27: read-only telemetry parsers -----------------------------------

void parse_gpu_usage(const json_lite::Value& root, Snapshot& s) {
  const auto* slots = root.find("slots");
  if (!slots || !slots->is_array()) return;
  for (const auto& sv : slots->arr_val) {
    if (!sv.is_object()) continue;
    const int index = static_cast<int>(sv.int_or("slot", 0));
    GpuSlot* existing = nullptr;
    for (auto& slot : s.gpu_slots)
      if (slot.index == index) existing = &slot;
    if (!existing) {
      s.gpu_slots.push_back(GpuSlot{});
      existing = &s.gpu_slots.back();
      existing->index = index;
    }
    existing->held = sv.string_or("lock", "free") == "held";
    existing->remote = sv.bool_or("remote", existing->remote);
    if (const auto* use = sv.find("gpu_use")) {
      if (use->is_number()) existing->gpu_use = number_of(use);
    }
    if (const auto* holder = sv.find("holder")) {
      if (holder->is_object()) {
        const std::string name = holder->string_or("holder");
        if (!name.empty()) existing->holder = name;
        existing->purpose = holder->string_or("purpose");
      }
    }
  }
}

void parse_bus_feed(const json_lite::Value& root, Snapshot& s) {
  const auto* events = root.find("events");
  if (!events || !events->is_array()) return;
  s.bus_events.clear();
  for (const auto& ev : events->arr_val) {
    if (!ev.is_object()) continue;
    BusEvent row;
    row.when = ev.string_or("when");
    row.agent = ev.string_or("agent");
    row.kind = ev.string_or("kind");
    row.title = ev.string_or("title");
    s.bus_events.push_back(std::move(row));
  }
}

void parse_hpo_detail(const json_lite::Value& root, Snapshot& s) {
  StudyDetail d;
  d.valid = root.is_object();
  if (!d.valid) return;
  d.name = root.string_or("name");
  d.strategy = root.string_or("strategy");
  d.evaluator = root.string_or("evaluator");
  d.budget = root.int_or("budget", 0);
  d.n_trials = root.int_or("n_trials", 0);
  d.n_failed = root.int_or("n_failed", 0);
  if (const auto* best = root.find("best"); best && best->is_object()) {
    if (const auto* obj = best->find("objective"); obj && obj->is_number()) {
      d.has_best = true;
      d.best = number_of(obj);
    }
  }
  if (const auto* pareto = root.find("pareto"); pareto && pareto->is_array()) {
    for (const auto& pv : pareto->arr_val)
      if (pv.is_number()) d.pareto.push_back(static_cast<int>(number_of(&pv)));
  }
  if (const auto* imp = root.find("importance"); imp && imp->is_array()) {
    for (const auto& iv : imp->arr_val) {
      if (!iv.is_object()) continue;
      ParamImportance row;
      row.param = iv.string_or("name");
      if (const auto* eta2 = iv.find("eta2"); eta2 && eta2->is_number()) row.eta2 = number_of(eta2);
      if (const auto* share = iv.find("share"); share && share->is_number()) row.share = number_of(share);
      d.importance.push_back(std::move(row));
    }
  }
  if (const auto* trials = root.find("trials"); trials && trials->is_array()) {
    for (const auto& tv : trials->arr_val) {
      if (!tv.is_object()) continue;
      TrialRow row;
      row.index = static_cast<int>(tv.int_or("index", d.trials.size()));
      row.status = tv.string_or("status");
      row.fidelity = static_cast<int>(tv.int_or("fidelity", 0));
      row.on_pareto = tv.bool_or("on_pareto", false);
      row.run_dir = tv.string_or("run_dir");
      row.error = tv.string_or("error");
      for (const char* key : {"objective", "mean", "se"}) {
        if (const auto* v = tv.find(key); v && v->is_number()) {
          const double value = number_of(v);
          if (std::string(key) == "objective") {
            row.objective = value;
            row.has_objective = true;
          } else if (std::string(key) == "mean") {
            row.mean = value;
          } else {
            row.se = value;
          }
        }
      }
      if (const auto* params = tv.find("params"); params && params->is_object()) {
        for (const auto& kv : params->obj_val) {
          ParamValue pv;
          pv.key = kv.first;
          if (kv.second.is_string()) pv.value = kv.second.str_val;
          else if (kv.second.is_bool()) pv.value = kv.second.bool_val ? "true" : "false";
          else if (kv.second.is_number()) {
            char buf[64];
            std::snprintf(buf, sizeof(buf), "%.4g", number_of(&kv.second));
            pv.value = buf;
          } else if (kv.second.is_null()) pv.value = "null";
          else pv.value = "…";
          row.params.push_back(std::move(pv));
        }
      }
      d.trials.push_back(std::move(row));
    }
  }
  s.study_detail = std::move(d);
}

void parse_workbench_runs(const json_lite::Value& root, Snapshot& s) {
  const auto* runs = root.find("runs");
  if (!runs || !runs->is_array()) return;
  s.runs.clear();
  for (const auto& rv : runs->arr_val) {
    if (!rv.is_object()) continue;
    RunRow row;
    row.id = rv.string_or("id");
    row.kind = rv.string_or("kind");
    row.status = rv.string_or("status");
    row.created_at = rv.string_or("created_at");
    row.name = rv.string_or("name");
    if (row.name.empty()) {
      if (const auto* request = rv.find("request"); request && request->is_object())
        row.name = request->string_or("name", request->string_or("run_name"));
    }
    if (const auto* progress = rv.find("progress"); progress && progress->is_number())
      row.progress = number_of(progress);
    s.runs.push_back(std::move(row));
  }
}

void parse_workbench_metrics(const json_lite::Value& root, Snapshot& s) {
  const auto* rows = root.find("metrics");
  if (!rows || !rows->is_array()) return;
  s.metrics.clear();
  for (const auto& rv : rows->arr_val) {
    if (!rv.is_object()) continue;
    MetricRow row;
    if (const auto* step = rv.find("step"); step && step->is_number()) row.step = number_of(step);
    if (const auto* values = rv.find("values"); values && values->is_object()) {
      for (const auto& kv : values->obj_val) {
        if (kv.second.is_number()) row.values.emplace_back(kv.first, number_of(&kv.second));
      }
    }
    s.metrics.push_back(std::move(row));
  }
}

void parse_playtests(const json_lite::Value& root, Snapshot& s) {
  const auto* sessions = root.find("sessions");
  if (!sessions || !sessions->is_array()) return;
  s.playtests.clear();
  for (const auto& sv : sessions->arr_val) {
    if (!sv.is_object()) continue;
    PlaytestRow row;
    row.id = sv.string_or("id");
    row.title = sv.string_or("title", row.id);
    row.status = sv.string_or("status");
    row.tester = sv.string_or("tester");
    row.prototype = sv.string_or("prototype");
    row.build = sv.string_or("build_commit", sv.string_or("build_version"));
    row.created_at = sv.string_or("created_at");
    if (const auto* score = sv.find("score_avg"); score && score->is_number()) {
      row.score = number_of(score);
      row.has_score = true;
    }
    s.playtests.push_back(std::move(row));
  }
}

void parse_datasets(const json_lite::Value& root, Snapshot& s) {
  const auto* lists = root.find("datasets");
  if (!lists || !lists->is_array()) return;
  s.datasets.clear();
  for (const auto& dv : lists->arr_val) {
    if (!dv.is_object()) continue;
    DatasetRow row;
    row.name = dv.string_or("name");
    row.path = dv.string_or("path");
    row.created_at = dv.string_or("created_at");
    row.total = dv.int_or("total", 0);
    row.pass = dv.int_or("pass", 0);
    row.review = dv.int_or("review", 0);
    row.excluded = dv.int_or("excluded", 0);
    row.manifest_rows = dv.int_or("manifest_rows", 0);
    s.datasets.push_back(std::move(row));
  }
}

// --- lane 27: analysis helpers ----------------------------------------------

namespace {

std::string lower_ascii(std::string text) {
  for (char& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return text;
}

}  // namespace

bool matches_query(const std::string& text, const std::string& query) {
  if (query.empty()) return true;
  return lower_ascii(text).find(lower_ascii(query)) != std::string::npos;
}

std::vector<StudyRow> filter_studies(const std::vector<StudyRow>& in, const std::string& query,
                                     const std::string& source) {
  std::vector<StudyRow> out;
  for (const auto& row : in) {
    if (!source.empty() && row.source != source) continue;
    if (!matches_query(row.name + " " + row.source, query)) continue;
    out.push_back(row);
  }
  return out;
}

std::vector<RunRow> filter_runs(const std::vector<RunRow>& in, const std::string& query) {
  std::vector<RunRow> out;
  for (const auto& row : in) {
    if (!matches_query(row.id + " " + row.name + " " + row.kind + " " + row.status, query)) continue;
    out.push_back(row);
  }
  return out;
}

std::vector<BusEvent> filter_events(const std::vector<BusEvent>& in, const std::string& query) {
  std::vector<BusEvent> out;
  for (const auto& row : in) {
    if (!matches_query(row.agent + " " + row.kind + " " + row.title, query)) continue;
    out.push_back(row);
  }
  return out;
}

std::vector<PlaytestRow> filter_playtests(const std::vector<PlaytestRow>& in,
                                          const std::string& query) {
  std::vector<PlaytestRow> out;
  for (const auto& row : in) {
    if (!matches_query(row.title + " " + row.tester + " " + row.status + " " + row.prototype,
                       query)) {
      continue;
    }
    out.push_back(row);
  }
  return out;
}

std::vector<ChartSeries> trial_history_series(const StudyDetail& detail) {
  ChartSeries series{"objective", {}, {}};
  for (const auto& trial : detail.trials) {
    if (!trial.has_objective) continue;
    series.xs.push_back(static_cast<double>(trial.index) + 1.0);
    series.ys.push_back(trial.objective);
  }
  if (series.xs.empty()) return {};
  return {std::move(series)};
}

std::vector<double> importance_values(const StudyDetail& detail) {
  std::vector<double> out;
  out.reserve(detail.importance.size());
  for (const auto& row : detail.importance) out.push_back(row.eta2);
  return out;
}

ChartSeries series_for_key(const std::vector<MetricRow>& rows, const std::string& key) {
  ChartSeries series{key, {}, {}};
  double fallback = 1.0;
  for (const auto& row : rows) {
    for (const auto& kv : row.values) {
      if (kv.first != key) continue;
      series.xs.push_back(row.step);
      series.ys.push_back(kv.second);
      fallback = row.step;
      break;
    }
  }
  (void)fallback;
  return series;
}

std::vector<std::string> metric_keys(const std::vector<MetricRow>& rows) {
  std::vector<std::string> keys;
  for (const auto& row : rows) {
    for (const auto& kv : row.values) {
      if (std::find(keys.begin(), keys.end(), kv.first) == keys.end()) keys.push_back(kv.first);
    }
  }
  return keys;
}

namespace {

std::vector<std::pair<double, double>> as_points(const ChartSeries& series) {
  std::vector<std::pair<double, double>> out;
  out.reserve(series.xs.size());
  for (std::size_t i = 0; i < series.xs.size() && i < series.ys.size(); ++i)
    out.emplace_back(series.xs[i], series.ys[i]);
  std::sort(out.begin(), out.end());
  return out;
}

double interpolate(const std::vector<std::pair<double, double>>& points, double x) {
  if (points.empty()) return 0.0;
  if (x <= points.front().first) return points.front().second;
  if (x >= points.back().first) return points.back().second;
  for (std::size_t i = 1; i < points.size(); ++i) {
    if (x > points[i].first) continue;
    const auto& lo = points[i - 1];
    const auto& hi = points[i];
    const double span = hi.first - lo.first;
    if (span <= 0.0) return hi.second;
    const double t = (x - lo.first) / span;
    return lo.second * (1.0 - t) + hi.second * t;
  }
  return points.back().second;
}

}  // namespace

SeriesDelta compare_series(const ChartSeries& a, const ChartSeries& b) {
  SeriesDelta delta;
  const auto pa = as_points(a);
  const auto pb = as_points(b);
  if (pa.empty() || pb.empty()) return delta;
  std::vector<double> steps;
  for (const auto& p : pa) steps.push_back(p.first);
  for (const auto& p : pb) steps.push_back(p.first);
  std::sort(steps.begin(), steps.end());
  steps.erase(std::unique(steps.begin(), steps.end()), steps.end());
  double sum_a = 0.0, sum_b = 0.0;
  for (double step : steps) {
    const double va = interpolate(pa, step);
    const double vb = interpolate(pb, step);
    sum_a += va;
    sum_b += vb;
    delta.deltas.push_back(vb - va);
  }
  delta.n = static_cast<int>(steps.size());
  delta.mean_a = sum_a / static_cast<double>(delta.n);
  delta.mean_b = sum_b / static_cast<double>(delta.n);
  delta.mean_delta = delta.mean_b - delta.mean_a;
  delta.last_delta = delta.deltas.back();
  delta.max_abs_delta = 0.0;
  for (double d : delta.deltas) delta.max_abs_delta = std::max(delta.max_abs_delta, std::fabs(d));
  return delta;
}

std::string csv_escape(const std::string& field) {
  const bool needs = field.find_first_of(",\"\r\n") != std::string::npos;
  if (!needs) return field;
  std::string out{"\""};
  for (char c : field) {
    if (c == '"') out.push_back('"');
    out.push_back(c);
  }
  out.push_back('"');
  return out;
}

std::string to_csv(const std::vector<std::string>& headers,
                   const std::vector<std::vector<std::string>>& rows) {
  std::string out;
  for (std::size_t i = 0; i < headers.size(); ++i) {
    if (i) out.push_back(',');
    out += csv_escape(headers[i]);
  }
  out += "\r\n";
  for (const auto& row : rows) {
    for (std::size_t i = 0; i < row.size(); ++i) {
      if (i) out.push_back(',');
      out += csv_escape(row[i]);
    }
    out += "\r\n";
  }
  return out;
}

}  // namespace rp::dashboard::telemetry
