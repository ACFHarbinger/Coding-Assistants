// Qt-free ctest for the Board tab kanban model (GET /board/project, POST /board/project/move).

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/bus/kanban_model.hpp"

using namespace rp::dashboard::bus;
using rp::dashboard::json_lite::Value;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

Value fixture(const char* name) {
  std::ifstream in(std::string(BUS_FIXTURE_DIR) + "/" + name);
  if (!in) {
    std::cerr << "missing fixture " << name << "\n";
    std::exit(1);
  }
  std::stringstream ss;
  ss << in.rdbuf();
  Value v;
  expect(rp::dashboard::json_lite::parse(ss.str(), v), "fixture parses");
  return v;
}

}  // namespace

int main() {
  ProjectBoard b;
  expect(parse_project_board(fixture("project_board_live.json"), b), "parse live board");
  expect(b.owner == "example-org" && b.number == 7, "project");
  expect(b.source == "live" && b.fetched_at == "2026-12-11T03:40:00Z" && b.notice.empty(),
         "live header");
  expect(b.columns.size() == 7, "7 columns, in order");
  expect(b.columns[0].name == "Backlog" && b.columns[5].name == "Done", "column order");
  expect(b.columns[6].name == "Icebox" && b.columns[6].cards[0].status == "Icebox",
         "unknown status column trails");

  const KanbanCard& c = b.columns[0].cards[0];
  expect(c.id == "PVTI_item01" && c.kind == "github" && c.title == "Sample lane: colour map",
         "card id/kind/title");
  expect(c.status == "Backlog" && c.issue_number == 101, "card status/issue");
  expect(c.url == "https://example.invalid/issues/101", "card url");
  expect(c.labels.size() == 2 && c.labels[1] == "lane:D1", "card labels");
  expect(c.agent == "Claude" && c.lane == "D1" && c.priority == "P1" && c.size == "M",
         "card agent/lane/priority/size");
  expect(c.updated_at == "2026-12-11T03:10:00Z" && !c.stale && c.movable, "card updated/flags");

  const KanbanCard& empty = b.columns[0].cards[1];
  expect(empty.issue_number == -1 && empty.url.empty() && empty.agent.empty() &&
             empty.lane.empty() && empty.updated_at.empty(),
         "nulls become empty");

  const KanbanCard* bus = find_card(b, "bus:T-0902");
  expect(bus && bus->kind == "bus" && !bus->movable && bus->stale, "stale bus card");
  expect(find_card(b, "nope") == nullptr, "unknown id");

  // Drop rules: github cards to another existing column only.
  expect(can_drop(b, "PVTI_item01", "Done"), "github card can move");
  expect(!can_drop(b, "PVTI_item01", "Backlog"), "same column is no move");
  expect(!can_drop(b, "PVTI_item01", "Nowhere"), "unknown column");
  expect(!can_drop(b, "bus:T-0901", "Done"), "bus card never moves");
  expect(!can_drop(b, "nope", "Done"), "unknown card never moves");

  // Move request body.
  expect(move_request_body("PVTI_item01", "In progress") ==
             R"({"id":"PVTI_item01","status":"In progress"})",
         "move body");
  Value body;
  expect(rp::dashboard::json_lite::parse(move_request_body("a\"b", "Done"), body) &&
             body.string_or("id") == "a\"b",
         "move body escapes");

  // Move replies.
  Value ok_root = Value::object({{"ok", Value::boolean(true)},
                                 {"board", fixture("project_board_cache.json")}});
  MoveReply ok = parse_move_reply(200, ok_root);
  expect(ok.ok && ok.has_board && ok.board.columns.size() == 2, "200 with board");
  Value refused;
  expect(rp::dashboard::json_lite::parse(
             R"({"error": "only GitHub cards move here; bus tasks move on the bus"})", refused),
         "parse 400");
  MoveReply r400 = parse_move_reply(400, refused);
  expect(!r400.ok && r400.error == "only GitHub cards move here; bus tasks move on the bus",
         "400 error text");
  Value gh;
  expect(rp::dashboard::json_lite::parse(R"({"error": "GitHub: HTTP 401"})", gh), "parse 502");
  expect(parse_move_reply(502, gh).error == "GitHub: HTTP 401", "502 error text");
  expect(parse_move_reply(500, Value()).error == "move failed (HTTP 500)", "bare 500");
  expect(parse_move_reply(0, Value()).error == "move failed (no reply)", "no reply");

  // Formatting.
  expect(card_meta_line(c) == "#101 · lane D1 · P1 · M", "meta line");
  expect(card_meta_line(empty).empty(), "empty meta");
  expect(board_notice_line(b).empty(), "no notice when live");
  expect(kanban_summary_line(b) == "10 cards (3 bus) · live · fetched 2026-12-11T03:40:00Z",
         "summary");

  ProjectBoard cache;
  expect(parse_project_board(fixture("project_board_cache.json"), cache), "parse cache board");
  expect(cache.source == "cache" &&
             board_notice_line(cache) == "GitHub unreachable: error connecting to api.example.invalid",
         "cache notice");

  ProjectBoard none;
  expect(parse_project_board(fixture("project_board_none.json"), none), "parse none board");
  expect(none.source == "none" && none.fetched_at.empty() && none.columns.size() == 6,
         "none header and default columns");
  expect(board_notice_line(none) == "GitHub not read yet: showing bus tasks only",
         "none fallback notice");

  Value foreign;
  expect(rp::dashboard::json_lite::parse(R"({"board": []})", foreign) &&
             !parse_project_board(foreign, none),
         "reject foreign shape");
  std::cout << "kanban_core_test OK\n";
  return 0;
}
