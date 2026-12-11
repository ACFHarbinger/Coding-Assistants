// Qt-free ctest for the Stats screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/stats/stats_model.hpp"

using namespace rp::dashboard::stats;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string body = R"({
    "events": 120, "runs": 6, "wins": 5, "losses": 1, "fights": 40,
    "win_rate": 0.8333, "rejected_lines": 3, "source": "local",
    "cards": [{"id": "strike", "count": 9}, {"id": "block", "count": 4}],
    "bands": [{"band": 1, "count": 7}],
    "encounters": [{"id": "annex-gate", "wins": 5, "losses": 1}],
    "benchmarks": [{"name": "rp_sim", "games_per_min": 12.5, "lines": 300, "verdict": "pass", "source": "ci"}],
    "disclaimer": "advisory only"
  })";
  rp::dashboard::json_lite::Value root;
  expect(rp::dashboard::json_lite::parse(body, root), "parse body");
  StatsReport r;
  expect(parse_stats_report(root, r), "parse report");
  expect(r.runs == 6 && r.wins == 5 && r.losses == 1 && r.fights == 40, "counts");
  expect(r.win_rate.has_value() && *r.win_rate > 0.833 && *r.win_rate < 0.834, "win_rate");
  expect(format_win_rate(r.win_rate) == "83.3%", "win rate format");
  expect(format_win_rate(std::nullopt) == "no finished runs", "null win rate");
  expect(r.cards.size() == 2 && r.cards[0].id == "strike" && r.cards[0].count == 9, "cards");
  expect(r.bands.size() == 1 && r.bands[0].band == 1, "bands");
  expect(r.encounters.size() == 1 && format_encounter_rate(5, 1) == "83%", "encounter rate");
  expect(format_encounter_rate(0, 0) == "—", "empty encounter rate");
  expect(r.benchmarks.size() == 1 && r.benchmarks[0].games_per_min == 12.5, "benchmarks");
  expect(r.disclaimer == "advisory only" && r.source == "local", "strings");

  expect(!parse_stats_report(rp::dashboard::json_lite::Value::array(), r), "reject non-object");

  const auto ingest = build_ingest_payload("{\"a\":1}", "");
  expect(ingest.find("text") && ingest.find("text")->is_string(), "ingest text");
  expect(ingest.find("path") == nullptr, "ingest omits empty path");
  const auto both = build_ingest_payload("", "/tmp/x.jsonl");
  expect(both.find("text") == nullptr && both.find("path"), "ingest path only");
  expect(rp::dashboard::json_lite::dump(build_ingest_payload("", "")) == "{}", "ingest empty object");

  std::cout << "stats_core_test OK\n";
  return 0;
}
