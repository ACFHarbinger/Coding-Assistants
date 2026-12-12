// Qt-free ctest for the Agent Bus screen core.

#include <cstdlib>
#include <iostream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/bus/bus_model.hpp"

using namespace rp::dashboard::bus;
using rp::dashboard::json_lite::Value;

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
  expect(rp::dashboard::json_lite::parse(body, root), "parse body");
  Report r;
  expect(parse_report(root, r), "parse report");
  expect(r.bus_path_name == "AGENT_BUS.md" && r.posts == 235, "header fields");
  expect(r.open_claims.size() == 2 && r.stale.size() == 1 && r.gpu_slots.size() == 2, "list sizes");
  expect(r.open_claims[0].stale && r.open_claims[0].age_minutes == 245, "claim 0");
  expect(r.open_claims[0].gpu_slot_ids.size() == 2 && r.open_claims[0].gpu_slot_ids[1] == 1,
         "slot ids");
  expect(r.open_claims[1].age_minutes == -1 && !r.open_claims[1].time_known, "unknown time");
  expect(r.open_claims[1].ts.empty(), "null ts is empty");
  expect(r.gpu_slots[0].held && r.gpu_slots[0].holder == "rogueplay", "held slot");
  expect(!r.gpu_slots[1].held && r.gpu_slots[1].holder.empty(), "free slot");

  // JSONL claims format uses "gpu_slot_ids", "id", "task", and "files".
  const std::string jsonl_claims = R"({
    "bus_path_name": "events.jsonl", "posts": 14,
    "open_claims": [
      {"id": "ev-001", "line": 3, "ts": "2026-12-09T17:00", "agent": "gemini-3",
       "agent_label": "gemini-3", "title": "Bus Phase 3", "task": "T-0412",
       "files": ["dashboard/src/screens/bus/**"], "gpu_slot_ids": [1],
       "age_minutes": 5, "stale": false}
    ],
    "stale": [], "gpu_slots": []
  })";
  Value jr;
  Report jreport;
  expect(rp::dashboard::json_lite::parse(jsonl_claims, jr) && parse_report(jr, jreport),
         "parse jsonl claims");
  expect(jreport.open_claims.size() == 1 && jreport.open_claims[0].id == "ev-001", "claim id");
  expect(jreport.open_claims[0].task == "T-0412", "claim task");
  expect(jreport.open_claims[0].files.size() == 1 &&
             jreport.open_claims[0].files[0] == "dashboard/src/screens/bus/**",
         "claim files");
  expect(jreport.open_claims[0].gpu_slot_ids.size() == 1 &&
             jreport.open_claims[0].gpu_slot_ids[0] == 1,
         "jsonl gpu_slot_ids");

  expect(format_age(0) == "0m" && format_age(45) == "45m", "age minutes");
  expect(format_age(125) == "2h05" && format_age(600) == "10h00", "age hours");
  expect(format_age(-1) == "?", "age unknown");
  expect(slot_line(r.gpu_slots[1]) == "slot 1: free", "free line");
  expect(slot_line(r.gpu_slots[0]) ==
             "slot 0: held by rogueplay since 2026-12-02 08:00 (4h05) STALE - _agent_x run",
         "held line");
  expect(slots_text({0, 1}) == "slot 0, 1" && slots_text({}).empty(), "slots text");
  expect(summary_line(r) == "2 open claims, 1 stale; GPU: 1 held, 1 free", "summary");

  // Board report (/bus/board)
  const std::string board_json = R"({
    "bus_path_name": "events.jsonl", "posts": 14,
    "board": [
      {"task": "T-0412", "title": "Bus Phase 3", "status": "in_progress",
       "assignee": "gemini-3", "from": "gemini-1", "updated_at": "2026-12-09T17:30:00Z",
       "refs": {"branch": "agent/gemini-3-bus-ui"}, "last_event_id": "ev-009"},
      {"task": "T-0413", "title": "Provenance credits", "status": "review",
       "assignee": "claude", "from": "claude", "updated_at": "2026-12-09T17:24:00Z",
       "refs": {"branch": "agent/claude-provenance"}, "last_event_id": "ev-008"}
    ]
  })";
  Value bv;
  BoardReport board;
  expect(rp::dashboard::json_lite::parse(board_json, bv) && parse_board_report(bv, board),
         "parse board");
  expect(board.items.size() == 2 && board.items[0].branch == "agent/gemini-3-bus-ui",
         "board branch");
  expect(board_summary_line(board) == "2 tasks (1 in_progress, 1 review)", "board summary");

  // Questions report (/bus/questions)
  const std::string questions_json = R"({
    "bus_path_name": "events.jsonl", "posts": 14, "all_count": 2, "waiting_count": 1,
    "questions": [
      {"id": "ev-q1", "ts": "2026-12-09T16:56:00Z", "from": "gemini-1", "task": "T-0412",
       "title": "ROADMAP section 13?", "body": "Generate or drop?",
       "options": [{"key": "a", "label": "Generate"}, {"key": "b", "label": "Drop"}],
       "answered": false, "answers": []},
      {"id": "ev-q2", "ts": "2026-12-09T16:50:00Z", "from": "claude", "task": "T-0413",
       "title": "Salted hash?", "body": "Keep salt_sha256?",
       "options": [], "answered": true,
       "answers": [{"id": "ev-a2", "ts": "2026-12-09T16:52:00Z", "from": "overseer", "body": "yes"}]}
    ]
  })";
  Value qv;
  QuestionsReport qr;
  expect(rp::dashboard::json_lite::parse(questions_json, qv) && parse_questions_report(qv, qr),
         "parse questions");
  expect(qr.waiting_count == 1 && qr.all_count == 2 && qr.questions.size() == 2, "q counts");
  expect(qr.questions[0].options.size() == 2 && qr.questions[0].options[1].key == "b", "q opts");
  expect(qr.questions[1].answered && qr.questions[1].answers.size() == 1, "q answers");
  expect(questions_summary_line(qr) == "1 waiting on Cross (2 total)", "q summary");

  // Feed report (/bus/feed)
  const std::string feed_json = R"({
    "bus_path_name": "events.jsonl", "posts": 14,
    "events": [
      {"id": "ev-001", "line": 1, "when": "2026-12-09T17:21", "agent": "gemini-1",
       "kind": "RESULT", "task": "T-0412", "status": "review",
       "title": "Phase 1 + 2 complete", "body": "All 26 tests pass."}
    ]
  })";
  Value fv;
  FeedReport feed;
  expect(rp::dashboard::json_lite::parse(feed_json, fv) && parse_feed_report(fv, feed),
         "parse feed");
  expect(feed.events.size() == 1 && feed.events[0].body == "All 26 tests pass.", "feed body");
  expect(feed_summary_line(feed) == "1 event", "feed summary");

  Value minimal;
  expect(rp::dashboard::json_lite::parse(R"({"open_claims": []})", minimal), "parse minimal");
  Report m;
  expect(parse_report(minimal, m) && m.open_claims.empty() && m.stale_after_minutes == 120,
         "minimal");
  expect(summary_line(m) == "0 open claims, 0 stale; GPU: 0 held, 0 free", "empty summary");
  expect(!parse_report(Value::array(), m), "reject non-object");
  Value other;
  expect(rp::dashboard::json_lite::parse(R"({"nope": 1})", other) && !parse_report(other, m),
         "reject foreign object");
  expect(!parse_board_report(other, board), "reject foreign board");
  expect(!parse_questions_report(other, qr), "reject foreign questions");
  expect(!parse_feed_report(other, feed), "reject foreign feed");
  std::cout << "bus_core_test OK\n";
  return 0;
}
