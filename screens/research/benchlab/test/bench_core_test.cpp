// Qt-free tests for the Bench Lab model, on fixtures generated from the real control
// code (control/src/dashboard/bench_runs.py and bench_launch.py over a synthetic runs
// root; see control/test/test_bench_runs.py).

#include <clocale>
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "benchlab/bench_annotate_model.hpp"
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

void test_annotations() {
  AnnotationSet set;
  std::string err;
  check(parse_annotations(fixture("bench_annotations.json"), set, &err), "annotations parse: " + err);
  check(set.items.size() == 3 && set.labels.size() == 14, "3 items, default vocabulary");
  const ImageRef gen{ImageRef::Kind::Gen, "dev1_cap_s101.png"};
  const ImageRef og{ImageRef::Kind::Og, "dev2_bucket"};
  check(set.count_for(gen) == 2 && set.count_for(og) == 1, "per-image counts");
  check(set.items[0].shape == Annotation::Shape::BBox && set.items[0].severity == 3 && set.items[0].defect == "extra finger",
        "bbox fields");
  check(set.items[2].note == "wobbly \"contour\"", "escaped note");
  // Hits: inside the box, on the polyline, on the point; topmost wins.
  check(set.hit(gen, 0.25, 0.35) == 0, "hit inside bbox");
  check(set.hit(gen, 0.3, 0.8) == 2, "hit on polyline segment");
  check(set.hit(gen, 0.7, 0.3) == -1, "miss");
  check(set.hit(og, 0.505, 0.5) == 1, "hit point");
  check(set.hit(og, 0.25, 0.35) == -1, "other image's box not hit");
  check(set.next_id() == "a4", "next id unique");

  AnnotationSet round;
  check(parse_annotations("{\"run\":\"r\"," + annotations_put_json(set).substr(1), round, &err), "PUT body round-trips");
  check(round.items.size() == 3 && round.items[2].points.size() == 3 && round.items[1].image == og &&
            std::fabs(round.items[0].points[1].first - 0.4) < 1e-9 && round.items[2].note == set.items[2].note,
        "round-trip fields");

  Annotation a;
  a.image = gen;
  a.label = "hands";
  a.shape = Annotation::Shape::BBox;
  a.points = {{0.6, 0.7}, {0.2, 1.4}};
  a = normalised(a);
  check(a.points[0] == Point(0.2, 0.7) && a.points[1] == Point(0.6, 1.0), "bbox normalised + clamped");
  check(validate_annotation(a).empty(), "valid bbox");
  a.points = {{0.2, 0.7}, {0.2, 0.9}};
  check(!validate_annotation(a).empty(), "empty bbox refused");
  a.shape = Annotation::Shape::Polyline;
  a.points = {{0.1, 0.1}};
  check(!validate_annotation(a).empty(), "1-point polyline refused");
  a.shape = Annotation::Shape::Point;
  check(validate_annotation(a).empty(), "point valid");
  a.label.clear();
  check(!validate_annotation(a).empty(), "label required");
  a.label = "x";
  a.severity = 4;
  check(!validate_annotation(a).empty(), "severity range");
  // A comma-decimal LC_NUMERIC (Qt applies the user's locale) must not leak into JSON.
  if (std::setlocale(LC_NUMERIC, "pt_PT.UTF-8") || std::setlocale(LC_NUMERIC, "de_DE.UTF-8")) {
    const std::string body = annotations_put_json(set);
    check(body.find("0.40000") != std::string::npos && body.find("0,40000") == std::string::npos,
          "PUT body uses '.' decimals under a comma locale");
    BenchLaunchForm f;
    f.name = "n";
    f.config = "c";
    f.cfg = 4.5;
    check(f.to_json().find("\"cfg\":4.5") != std::string::npos, "launch overrides use '.' decimals");
    std::setlocale(LC_NUMERIC, "C");
  }
  check(std::fabs(distance_to_segment({0.5, 1}, {0, 0}, {1, 0}) - 1.0) < 1e-12, "segment distance");
  check(label_colour(set.labels, "hands") != label_colour(set.labels, "anatomy"), "distinct label colours");

  BenchCompare child;
  check(parse_compare(fixture("bench_compare_child.json"), child), "compare parse (annotation counts default 0)");
  check(child.shots[0].variants[0].annotations == 0, "no counts without a sidecar");
}

}  // namespace

int main() {
  test_compare();
  test_routes();
  test_diff();
  test_runs_and_configs();
  test_launch_form();
  test_annotations();
  std::cout << "bench_core_tests: " << g_checks << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
