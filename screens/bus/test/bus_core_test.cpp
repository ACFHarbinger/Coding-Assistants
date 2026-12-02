// Qt-free ctest for the Agent Bus screen core.

#include <cstdlib>
#include <iostream>
#include <string>

#include "../bus_model.hpp"
#include "../json_lite.hpp"

using namespace rp::dashboard::bus;
using rp::dashboard::bus::json_lite::Value;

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
    "bus_path_name": "AGENT_BUS.md", "posts": 235, "stale_after_minutes": 120,
    "open_claims": [
      {"line": 10, "ts": "2026-12-02T08:00", "time_known": true, "agent": "rogueplay",
       "agent_label": "rogueplay", "title": "_agent_x run", "gpu_slots": [0, 1],
       "age_minutes": 245, "stale": true},
      {"line": 20, "ts": null, "time_known": false, "agent": "claude", "agent_label": "Claude Cross",
       "title": "Lane 6", "gpu_slots": [], "age_minutes": null, "stale": false}
    ],
    "stale": [
      {"line": 10, "ts": "2026-12-02T08:00", "agent": "rogueplay", "title": "_agent_x run",
       "gpu_slots": [0, 1], "age_minutes": 245, "stale": true}
    ],
    "gpu_slots": [
      {"slot": 0, "state": "held", "holder": "rogueplay", "since": "2026-12-02T08:00",
       "age_minutes": 245, "title": "_agent_x run", "stale": true},
      {"slot": 1, "state": "free", "holder": null, "since": null, "age_minutes": null,
       "title": null, "stale": false}
    ]
  })";
  Value root;
  expect(rp::dashboard::bus::json_lite::parse(body, root), "parse body");
  Report r;
  expect(parse_report(root, r), "parse report");
  expect(r.bus_path_name == "AGENT_BUS.md" && r.posts == 235, "header fields");
  expect(r.open_claims.size() == 2 && r.stale.size() == 1 && r.gpu_slots.size() == 2, "list sizes");
  expect(r.open_claims[0].stale && r.open_claims[0].age_minutes == 245, "claim 0");
  expect(r.open_claims[0].gpu_slot_ids.size() == 2 && r.open_claims[0].gpu_slot_ids[1] == 1, "slot ids");
  expect(r.open_claims[1].age_minutes == -1 && !r.open_claims[1].time_known, "unknown time");
  expect(r.open_claims[1].ts.empty(), "null ts is empty");
  expect(r.gpu_slots[0].held && r.gpu_slots[0].holder == "rogueplay", "held slot");
  expect(!r.gpu_slots[1].held && r.gpu_slots[1].holder.empty(), "free slot");

  expect(format_age(0) == "0m" && format_age(45) == "45m", "age minutes");
  expect(format_age(125) == "2h05" && format_age(600) == "10h00", "age hours");
  expect(format_age(-1) == "?", "age unknown");
  expect(slot_line(r.gpu_slots[1]) == "slot 1: free", "free line");
  expect(slot_line(r.gpu_slots[0]) ==
             "slot 0: held by rogueplay since 2026-12-02 08:00 (4h05) STALE - _agent_x run",
         "held line");
  expect(slots_text({0, 1}) == "slot 0, 1" && slots_text({}).empty(), "slots text");
  expect(summary_line(r) == "2 open claims, 1 stale; GPU: 1 held, 1 free", "summary");

  Value minimal;
  expect(rp::dashboard::bus::json_lite::parse(R"({"open_claims": []})", minimal), "parse minimal");
  Report m;
  expect(parse_report(minimal, m) && m.open_claims.empty() && m.stale_after_minutes == 120, "minimal");
  expect(summary_line(m) == "0 open claims, 0 stale; GPU: 0 held, 0 free", "empty summary");
  expect(!parse_report(Value::array(), m), "reject non-object");
  Value other;
  expect(rp::dashboard::bus::json_lite::parse(R"({"nope": 1})", other) && !parse_report(other, m),
         "reject foreign object");
  std::cout << "bus_core_test OK\n";
  return 0;
}
