// Qt-free tests for the Bench Lab model, on fixtures generated from the real control
// code (control/src/dashboard/bench_runs.py and bench_launch.py over a synthetic runs
// root; see control/test/test_bench_runs.py).

#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "benchlab/bench_model.hpp"
#include "json_lite.hpp"

#ifndef RP_BENCH_FIXTURE_DIR
#error "RP_BENCH_FIXTURE_DIR must point at dashboard/screens/research/benchlab/test/fixtures"
#endif

using namespace rp::dashboard::research::bench;

namespace {

int g_failures = 0;
int g_checks = 0;

void check(bool cond, const std::string& msg) {
  ++g_checks;
  if (!cond) {
    ++g_failures;
    std::cerr << "FAIL: " << msg << "\n";
  }
}

std::string fixture(const std::string& name) {
  std::ifstream in(std::string(RP_BENCH_FIXTURE_DIR) + "/" + name, std::ios::binary);
  std::stringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

void test_compare() {
  BenchCompare child;
  std::string err;
  check(parse_compare(fixture("bench_compare_child.json"), child, &err), "parse child: " + err);
  check(child.kind == "benchmark" && child.base == "_agent_claude_bench_base", "kind + base");
  check(child.tier == "t2" && child.ref_split == "dev", "split/tier");
  check(child.seeds.size() == 2 && child.seeds[0] == 101, "seeds");
  check(child.shots.size() == 2 && child.shots[0].shot == "dev1_cap", "shot order");
  check(child.shots[0].og == "dev/t1/dev_t1_01.png", "og ref");
  check(!child.shots[1].variants[1].exists, "missing variant still listed");
  std::string key;
  const auto head = headline_composite(child.scores, &key);
  check(head && std::fabs(*head - 0.74) < 1e-9 && key == "dev_t2", "headline composite from dev_t2");
  check(child.shots[0].variants[0].scores.at("dev_t2").at("dino_cos") == 0.6, "per-image score");

  const auto rows = grid_rows(child);
  check(rows.size() == 2, "one grid row per shot");
  for (const auto& row : rows) {
    check(row.size() == 3 && row[0].kind == Tile::Kind::Og, "OG first + every variant in " + row[0].shot);
  }
  check(rows[0][0].label == "OG dev1_cap" && rows[0][0].available, "OG label");
  check(rows[0][1].label == "dev1_cap s101", "variant label");
  check(!rows[1][2].available && rows[1][2].label == "dev2_bucket s202 (missing)", "missing tile labelled, not dropped");

  BenchCompare no_og = child;
  no_og.shots[0].og.clear();
  const auto rows2 = grid_rows(no_og);
  check(rows2[0][0].kind == Tile::Kind::Og && !rows2[0][0].available &&
            rows2[0][0].label == "OG dev1_cap (no OG frame)",
        "OG placeholder tile when the run has no OG frame");

  BenchCompare base;
  check(parse_compare(fixture("bench_compare_base.json"), base, &err), "parse base");
  const auto pairs = ab_pairs(child, base);
  check(pairs.size() == 4, "4 A/B pairs on shared shot/seed");
  check(pairs[3].label() == "dev2_bucket s202" && !pairs[3].a_exists && pairs[3].b_exists, "B-side only pair");
  BenchCompare b_extra = base;
  b_extra.shots.push_back({"dev9_new", "", {{303, "dev9_new_s303.png", true, {}}}});
  check(ab_pairs(child, b_extra).size() == 5 && ab_pairs(child, b_extra)[4].a_file.empty(), "B-only shot appended");

  check(parse_compare("{}", child) == false, "missing shots refused");
  check(parse_compare("not json", child) == false, "bad json refused");
}

void test_routes() {
  check(gen_image_route("_agent_x", "a b.png") == "/research/bench/runs/_agent_x/image?kind=gen&file=a%20b.png",
        "gen route encoded");
  check(og_image_route("r", "dev1_cap") == "/research/bench/runs/r/image?kind=og&shot=dev1_cap", "og route");
  check(sheet_route("r") == "/research/bench/runs/r/image?kind=sheet", "sheet route");
  check(url_encode("../x&y=1") == "..%2Fx%26y%3D1", "url encode");
}

void test_diff() {
  // 4x2 RGBA: left all 10, right differs at one pixel by 40 in R.
  std::vector<uint8_t> a(4 * 2 * 4, 10), b(4 * 2 * 4, 10);
  b[0] = 50;
  b[4 * 4 + 5] = 12;  // pixel (1,1) G off by 2 (not > 2)
  std::vector<uint8_t> out;
  const auto st = abs_diff({a.data(), 4, 2, 16}, {b.data(), 4, 2, 16}, 3, &out);
  check(st.width == 4 && st.height == 2, "diff size");
  check(st.max == 40, "diff max");
  check(std::fabs(st.mean - 42.0 / 24.0) < 1e-9, "diff mean over RGB");
  check(std::fabs(st.pct_over_2 - 12.5) < 1e-9 && std::fabs(st.pct_over_10 - 12.5) < 1e-9, "pct over thresholds");
  check(st.p99 == 40, "p99 picks the worst pixel at n=8");
  check(out.size() == 32 && out[0] == 120 && out[3] == 255 && out[4] == 0, "amplified diff buffer");
  // Different sizes: overlap only.
  std::vector<uint8_t> c(2 * 1 * 4, 10);
  const auto st2 = abs_diff({a.data(), 4, 2, 16}, {c.data(), 2, 1, 8});
  check(st2.width == 2 && st2.height == 1 && st2.max == 0, "overlap only");
  check(abs_diff({}, {}).width == 0, "empty input");
}

void test_runs_and_configs() {
  std::string err;
  const auto rows = parse_run_rows(fixture("bench_runs.json"), &err);
  check(rows.size() == 2 && err.empty(), "two runs listed");
  check(rows[1].kind == "benchmark" && rows[1].base == "_agent_claude_bench_base", "run row kind + base");
  check(rows[1].dev && std::fabs(*rows[1].dev - 0.74) < 1e-9, "dev composite from t2 score file");
  BenchConfigs cfgs;
  check(parse_configs(fixture("bench_configs.json"), cfgs, &err), "configs parse");
  check(cfgs.configs.size() == 1 && cfgs.configs[0].name == "cfg_a" && cfgs.configs[0].shots.size() == 2, "configs");
  check(cfgs.splits.size() == 2 && cfgs.tiers.size() == 3, "splits/tiers");
}

void test_launch_form() {
  BenchLaunchForm f;
  check(!f.validate().empty(), "empty name refused");
  f.name = "cfg45";
  f.config = "cfg_a";
  check(f.validate().empty(), "minimal form valid: " + f.validate());
  check(f.run_name() == "_agent_claude_cfg45", "run name");
  f.seeds = "101";
  check(!f.validate().empty(), "one seed refused");
  f.seeds = "101, 101";
  check(!f.validate().empty(), "duplicate seeds refused");
  f.seeds = "7,x";
  check(!f.validate().empty(), "non-numeric seed refused");
  f.seeds = "101, 202,303";
  f.cfg = 4.5;
  f.steps = 24;
  f.base = "_agent_claude_bench_base";
  check(f.validate().empty(), "overrides valid");
  rp::dashboard::research::json_lite::Value v;
  check(rp::dashboard::research::json_lite::parse(f.to_json(), v), "to_json parses");
  check(v.string_or("kind") == "benchmark" && v.string_or("base") == "_agent_claude_bench_base", "json kind/base");
  const auto* seeds = v.find("seeds");
  check(seeds && seeds->arr_val.size() == 3 && seeds->arr_val[2].int_val == 303, "json seeds");
  const auto* ov = v.find("overrides");
  check(ov && ov->find("cfg") && std::fabs(ov->find("cfg")->double_val - 4.5) < 1e-9 && ov->int_or("steps") == 24,
        "json overrides");
  check(v.find("positive") == nullptr, "no prompt field");
  f.cfg = 0;
  check(!f.validate().empty(), "cfg 0 refused");
}

}  // namespace

int main() {
  test_compare();
  test_routes();
  test_diff();
  test_runs_and_configs();
  test_launch_form();
  std::cout << "bench_core_tests: " << g_checks << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
