// atlas_perf_bench.cpp — Qt-free performance benchmark over atlas_core (#298).
//
// Synthetic indexes of 100 / 1k / 10k pins (+ buildings + character pips,
// deterministic splitmix64) measured through the real atlas_core entry points:
// layout_pins, layout_buildings, hit_test_layout, hit_test_buildings at
// 1x/2x/4x zoom, plus the JSON parser. `--index-file <json>` benches a real
// index dump (e.g. `python3 -m src.main lore-index > /tmp/idx.json`).
// `--budget-1k-layout-ms <ms>` exits 1 if the 1k-pin worst-zoom layout_pins mean
// exceeds the budget (wired into `just ci dashboard`).
//
// Output: one `BENCH ...` line per scenario (key=value, greppable), then a
// `BUDGET ...` line when a budget was given. Reproduce: build dashboard
// (core-only is enough) and run the binary, or `just ci dashboard`.

#include "screens/atlas/map/atlas_model.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace rp::dashboard::atlas;

namespace {

// Deterministic PRNG (splitmix64) — same stream on every machine.
struct Rng {
  std::uint64_t s;
  explicit Rng(std::uint64_t seed) : s(seed) {}
  std::uint64_t next() {
    std::uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
  }
  double next01() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
  int next_int(int lo, int hi) { return lo + (int)(next() % (std::uint64_t)(hi - lo + 1)); }
};

constexpr int kPlateW = 1672;
constexpr int kPlateH = 941;
constexpr double kViewportW = 1280.0;
constexpr double kViewportH = 720.0;

AtlasMapModel make_synthetic(std::size_t n_pins, std::uint64_t seed) {
  Rng rng(seed);
  AtlasMapModel m;
  m.index_version = 0;
  m.plate.asset_id = "world_map.plate.base_map_locked";
  m.plate.path = "game/art/concepts/world-map/base-map-locked.png";
  m.plate.width = kPlateW;
  m.plate.height = kPlateH;
  for (int c = 0; c < 36; ++c) {
    MapCharacterInfo info;
    info.id = "char_" + std::to_string(c);
    info.name = "Character " + std::to_string(c);
    info.kind = "playable";
    info.confidence = "doc";
    m.characters[info.id] = info;
  }
  m.pins.reserve(n_pins);
  for (std::size_t i = 0; i < n_pins; ++i) {
    MapPin p;
    p.id = "pin_" + std::to_string(i);
    p.region_id = "region_" + std::to_string(i % 50);
    p.title = "Synthetic Pin " + std::to_string(i);
    p.description = "benchmark pin";
    p.source = "synthetic (#298)";
    p.u = rng.next01();
    p.v = rng.next01();
    p.zoom_band = static_cast<ZoomBand>(i % 3);
    p.priority = rng.next_int(0, 100);
    p.placement_confidence = static_cast<PlacementConfidence>(i % 3);
    p.coord_confidence = static_cast<CoordConfidence>(i % 3);
    if (i % 3 == 0) {  // character pips on a third of the pins
      int n_links = rng.next_int(1, 4);
      for (int k = 0; k < n_links; ++k) {
        CharacterLink link;
        link.id = "char_" + std::to_string(rng.next_int(0, 35));
        link.role = "origin";
        link.confidence = "overseer";
        p.characters.push_back(link);
      }
    }
    if (i % 10 == 0) {  // a tenth of the pins carry buildings
      int n_b = rng.next_int(1, 3);
      for (int k = 0; k < n_b; ++k) {
        MapBuilding b;
        b.id = "bld_" + std::to_string(i) + "_" + std::to_string(k);
        b.region_id = p.region_id;
        b.title = "Building " + std::to_string(i);
        b.kind = static_cast<BuildingKind>(rng.next_int(0, 12));
        b.u = std::min(1.0, std::max(0.0, p.u + rng.next01() * 0.01));
        b.v = std::min(1.0, std::max(0.0, p.v + rng.next01() * 0.01));
        b.placement_confidence = static_cast<PlacementConfidence>(i % 3);
        b.coord_confidence = static_cast<CoordConfidence>(i % 3);
        p.buildings.push_back(b);
      }
    }
    m.pins.push_back(std::move(p));
  }
  return m;
}

// Renders a synthetic world_map.json-shaped text (for parser timing).
std::string synthetic_world_map_json(std::size_t n_pins, std::uint64_t seed) {
  Rng rng(seed);
  std::ostringstream ss;
  ss << "{\"schema_version\":1,\"continent\":{\"plate_path\":\"game/art/concepts/world-map/base-map-locked.png\",\"plate_size\":[1672,941],\"plate_sha256\":\"";
  for (int i = 0; i < 64; ++i) ss << "0123456789abcdef"[rng.next() % 16];
  ss << "\",\"regions\":[]},\"pins\":[";
  for (std::size_t i = 0; i < n_pins; ++i) {
    if (i) ss << ',';
    ss << "{\"id\":\"pin_" << i << "\",\"region_id\":\"region_" << (i % 50)
       << "\",\"title\":\"Synthetic Pin " << i << "\",\"world_uv\":[" << rng.next01() << "," << rng.next01()
       << "],\"zoom_band\":\"world\",\"priority\":" << rng.next_int(0, 100) << "}";
  }
  ss << "]}";
  return ss.str();
}

struct Stats {
  double mean_ms = 0.0;
  double p95_ms = 0.0;
  double total_ms = 0.0;
  int reps = 0;
};

template <typename Fn>
Stats measure(Fn&& fn, int reps) {
  std::vector<double> samples;
  samples.reserve(reps);
  for (int r = 0; r < reps; ++r) {
    auto t0 = std::chrono::steady_clock::now();
    fn();
    auto t1 = std::chrono::steady_clock::now();
    samples.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
  }
  std::sort(samples.begin(), samples.end());
  double sum = 0.0;
  for (double s : samples) sum += s;
  Stats st;
  st.reps = reps;
  st.total_ms = sum;
  st.mean_ms = sum / reps;
  st.p95_ms = samples[(std::size_t)(0.95 * (reps - 1))];
  return st;
}

void bench_scenario(const char* label, const AtlasMapModel& m, double zoom, int reps) {
  MapView view;
  view.zoom = zoom;
  view.pan_x = (kViewportW - kPlateW * zoom) / 2.0;
  view.pan_y = (kViewportH - kPlateH * zoom) / 2.0;
  LayoutOptions opts;

  Stats lay = measure([&] { layout_pins(m.pins, view, kViewportW, kViewportH, kPlateW, kPlateH, opts); }, reps);
  std::printf("BENCH scenario=layout_pins label=%s pins=%zu zoom=%.2f reps=%d mean_ms=%.3f p95_ms=%.3f\n",
              label, m.pins.size(), zoom, lay.reps, lay.mean_ms, lay.p95_ms);

  Stats layb = measure([&] { layout_buildings(m.pins, view, kViewportW, kViewportH, kPlateW, kPlateH); }, reps);
  std::printf("BENCH scenario=layout_buildings label=%s pins=%zu zoom=%.2f reps=%d mean_ms=%.3f p95_ms=%.3f\n",
              label, m.pins.size(), zoom, layb.reps, layb.mean_ms, layb.p95_ms);

  // Hit testing: 160x90 screen grid at this zoom, one pass over the layout.
  auto items = layout_pins(m.pins, view, kViewportW, kViewportH, kPlateW, kPlateH, opts);
  auto buildings = layout_buildings(m.pins, view, kViewportW, kViewportH, kPlateW, kPlateH);
  const int gw = 160, gh = 90;
  Stats hit = measure([&] {
    std::size_t hits = 0;
    for (int gy = 0; gy < gh; ++gy)
      for (int gx = 0; gx < gw; ++gx) {
        double sx = (gx + 0.5) * kViewportW / gw, sy = (gy + 0.5) * kViewportH / gh;
        if (hit_test_layout(items, sx, sy)) ++hits;
        if (hit_test_buildings(buildings, sx, sy)) ++hits;
      }
  }, 1);
  std::printf("BENCH scenario=hit_test label=%s pins=%zu zoom=%.2f points=%d total_ms=%.3f\n",
              label, m.pins.size(), zoom, gw * gh, hit.total_ms);
  std::fflush(stdout);
}

int run_all(const std::string& live_index_file, double budget_1k_ms) {
  const std::size_t scales[] = {100, 1000, 10000};
  double layout_1k_worst_mean = -1.0;
  double layout_1k_worst_zoom = 0.0;
  for (std::size_t n : scales) {
    AtlasMapModel m = make_synthetic(n, 0xC0FFEE + n);
    int reps = n <= 100 ? 50 : (n <= 1000 ? 20 : 5);
    char label[32];
    std::snprintf(label, sizeof label, "syn%zu", n);
    for (double zoom : {1.0, 2.0, 4.0}) {
      // capture the layout_pins mean for the 1k scale to enforce the budget on
      MapView view; view.zoom = zoom;
      view.pan_x = (kViewportW - kPlateW * zoom) / 2.0;
      view.pan_y = (kViewportH - kPlateH * zoom) / 2.0;
      Stats s = measure([&] { layout_pins(m.pins, view, kViewportW, kViewportH, kPlateW, kPlateH, LayoutOptions{}); }, reps);
      if (n == 1000 && s.mean_ms > layout_1k_worst_mean) {
        layout_1k_worst_mean = s.mean_ms;
        layout_1k_worst_zoom = zoom;
      }
      bench_scenario(label, m, zoom, reps);
    }
    // parser timing on the synthetic world_map-shaped JSON
    std::string json = synthetic_world_map_json(n, 0xBEEF + n);
    Stats ps = measure([&] {
      AtlasMapModel out;
      if (!parse_world_map_json(json, out)) std::cerr << "parse failed\n";
    }, n <= 1000 ? 20 : 5);
    std::printf("BENCH scenario=parse_world_map_json pins=%zu reps=%d mean_ms=%.3f p95_ms=%.3f json_kb=%.0f\n",
                n, ps.reps, ps.mean_ms, ps.p95_ms, json.size() / 1024.0);
    std::fflush(stdout);
  }

  if (!live_index_file.empty()) {
    std::ifstream in(live_index_file);
    std::ostringstream ss;
    ss << in.rdbuf();
    std::string text = ss.str();
    AtlasMapModel live;
    if (!parse_atlas_json(text, live)) {
      std::cerr << "live index parse failed\n";
      return 1;
    }
    for (double zoom : {1.0, 2.0, 4.0}) bench_scenario("live", live, zoom, 20);
  }

  if (budget_1k_ms > 0.0) {
    if (layout_1k_worst_mean < 0.0) {
      std::printf("BUDGET FAIL: 1k scenario did not run\n");
      return 1;
    }
    bool ok = layout_1k_worst_mean <= budget_1k_ms;
    std::printf("BUDGET scenario=layout_pins pins=1000 zoom=%.2f(worst) mean_ms=%.3f budget_ms=%.3f result=%s\n",
                layout_1k_worst_zoom, layout_1k_worst_mean, budget_1k_ms, ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
  }
  return 0;
}

}  // namespace

int main(int argc, char** argv) {
  std::string index_file;
  double budget_1k_ms = -1.0;
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--index-file") == 0 && i + 1 < argc) index_file = argv[++i];
    else if (std::strcmp(argv[i], "--budget-1k-layout-ms") == 0 && i + 1 < argc) budget_1k_ms = std::atof(argv[++i]);
    else {
      std::cerr << "usage: atlas_perf_bench [--index-file live_index.json] [--budget-1k-layout-ms MS]\n";
      return 2;
    }
  }
  return run_all(index_file, budget_1k_ms);
}
