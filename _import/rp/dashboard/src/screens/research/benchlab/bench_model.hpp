#pragma once

// Bench Lab, Qt-free model (step 1): the compare view's data, grid rows, A/B pairing,
// image routes, abs-diff statistics and the benchmark launch form.
//
// Data comes from the control server:
//   GET /research/bench/runs/<name>          -> BenchCompare (parse_compare)
//   GET /research/bench/runs/<name>/image    -> kind=gen&file= | kind=og&shot= | kind=sheet
//   GET /research/bench/configs              -> BenchConfigs (parse_configs)
//   GET /research/runs                       -> BenchRunRow list (parse_run_rows)
//   POST /research/runs {"kind":"benchmark",...} -> launch (BenchLaunchForm::to_json)

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::research::bench {

// metric -> value, keyed by "<split>_<tier>" (e.g. "dev_t1").
using ScoreMap = std::map<std::string, std::map<std::string, double>>;

struct BenchVariant {
  std::optional<int64_t> seed;
  std::string file;  // png name inside the run's image folder ("" when unknown)
  bool exists = false;
  ScoreMap scores;
  int annotations = 0;  // step 2: defect annotations on this image
};

struct BenchShot {
  std::string shot;
  std::string og;  // "<split>/<tier>/<anon>.png" or "" when the run has none
  std::vector<BenchVariant> variants;
  int og_annotations = 0;
};

struct BenchCompare {
  std::string name;
  std::string kind;  // "benchmark" | "style_lab"
  std::string base;
  std::string ref_split;
  std::string tier;
  std::vector<int64_t> seeds;
  ScoreMap scores;
  std::vector<BenchShot> shots;
  bool has_sheet = false;
};

bool parse_compare(std::string_view json, BenchCompare& out, std::string* error = nullptr);

// One tile of the grid. Every row starts with the OG tile (a placeholder when the run
// has no OG frame for the shot), followed by every variant, missing files included.
struct Tile {
  enum class Kind { Og, Gen };
  Kind kind = Kind::Gen;
  std::string shot;
  std::optional<int64_t> seed;
  std::string file;
  bool available = false;  // false: draw a labelled placeholder, never drop the tile
  std::string label;       // "OG <shot>", "<shot> s<seed>", "+ missing" suffix
};

std::vector<std::vector<Tile>> grid_rows(const BenchCompare& run);

// A/B between two runs on the same shot and seed: A's order first, then B-only pairs.
struct ABPair {
  std::string shot;
  std::optional<int64_t> seed;
  std::string a_file;
  std::string b_file;
  bool a_exists = false;
  bool b_exists = false;
  bool a_has_og = false;
  std::string og;  // A's OG ref, else B's
  std::string label() const;
};

std::vector<ABPair> ab_pairs(const BenchCompare& a, const BenchCompare& b);

std::string url_encode(std::string_view s);
std::string compare_route(const std::string& run);
std::string gen_image_route(const std::string& run, const std::string& file);
std::string og_image_route(const std::string& run, const std::string& shot);
std::string sheet_route(const std::string& run);

// Headline score for a run: "dev_t1" composite first, else the first composite found.
std::optional<double> headline_composite(const ScoreMap& scores, std::string* key = nullptr);

// ------------------------------------------------------------------ pixel diff

// A read-only 8-bit RGBA (or BGRA/ARGB32 — the channel order only matters for the
// per-channel helpers) image view. `stride` is bytes per row.
struct RgbaView {
  const uint8_t* data = nullptr;
  int width = 0;
  int height = 0;
  int stride = 0;
};

struct DiffStats {
  int width = 0;
  int height = 0;
  double mean = 0;     // mean |a-b| over RGB, 0..255
  int max = 0;         // max |a-b| over RGB
  int p99 = 0;         // 99th percentile of the per-pixel max channel diff
  double pct_over_2 = 0;   // % pixels whose max channel diff > 2
  double pct_over_10 = 0;  // % pixels whose max channel diff > 10
};

// Per-pixel absolute difference of the overlap of two images. When `out` is given it
// receives a width*height*4 RGBA buffer: the diff times `amplify`, clamped, alpha 255.
// Set `include_alpha` to include channel A in mean/max/p99/threshold stats (RGBA diff).
DiffStats abs_diff(const RgbaView& a, const RgbaView& b, int amplify = 1, std::vector<uint8_t>* out = nullptr,
                   bool include_alpha = false);

// ------------------------------------------------------------------ run list + launch

struct BenchRunRow {
  std::string name;
  std::string kind;  // "benchmark" | "style_lab"
  std::string base;
  std::optional<double> dev;
  int n_images = 0;
};

std::vector<BenchRunRow> parse_run_rows(std::string_view json, std::string* error = nullptr);

struct BenchConfigs {
  struct Config {
    std::string name;
    std::vector<std::string> shots;
  };
  std::vector<Config> configs;
  std::vector<std::string> suites;
  std::vector<std::string> splits;
  std::vector<std::string> tiers;
};

bool parse_configs(std::string_view json, BenchConfigs& out, std::string* error = nullptr);

struct BenchLaunchForm {
  std::string name;
  std::string agent = "claude";
  std::string config;  // saved config name, or "run:<name>"
  std::string base;    // optional base run (its config.json becomes --base-config)
  std::string shots = "all";
  std::string seeds = "101,202";
  std::string split = "dev";
  std::string tier = "t1";
  std::string suite;
  std::string score_device = "cpu";
  std::optional<double> cfg;  // optional workflow_defaults overrides
  std::optional<int64_t> steps;
  std::optional<std::string> sampler;
  std::optional<std::string> scheduler;

  // Empty when the form can be posted; else a plain-language reason.
  std::string validate() const;
  std::string to_json() const;
  std::string run_name() const { return "_agent_" + agent + "_" + name; }
};

std::vector<int64_t> parse_seed_list(const std::string& text, bool* ok = nullptr);

}  // namespace rp::dashboard::research::bench
