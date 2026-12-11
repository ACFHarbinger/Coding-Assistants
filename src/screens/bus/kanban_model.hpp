#pragma once

// Qt-free model for the Board tab's kanban (lane D2): parses GET /board/project,
// builds the POST /board/project/move body and reads its reply. GitHub cards
// move; bus cards never do (they move on the bus).

#include <cstdint>
#include <string>
#include <vector>

#include "core/json/json_lite.hpp"

namespace rp::dashboard::bus {

struct KanbanCard {
  std::string id;    // GitHub Project item id, or "bus:<task id>"
  std::string kind;  // "github" | "bus"
  std::string title;
  std::string status;  // its column name
  int64_t issue_number = -1;  // -1 = none
  std::string url;
  std::vector<std::string> labels;
  std::string agent;  // normalized agent id, empty = nobody
  std::string lane;
  std::string priority;
  std::string size;
  std::string updated_at;
  bool stale = false;
  bool movable = false;
};

struct KanbanColumn {
  std::string name;
  std::vector<KanbanCard> cards;
};

struct ProjectBoard {
  std::string owner;
  int64_t number = 0;
  std::vector<KanbanColumn> columns;
  std::string fetched_at;  // empty when GitHub was never read
  std::string source = "none";  // "live" | "cache" | "none"
  std::string notice;           // empty when null
};

bool parse_project_board(const json_lite::Value& root, ProjectBoard& out);

// {"id": "...", "status": "..."}
std::string move_request_body(const std::string& id, const std::string& status);

// The card with this id, or nullptr.
const KanbanCard* find_card(const ProjectBoard& board, const std::string& id);

// True when `id` is a movable (GitHub) card on the board and `status` is another
// column of it. Bus cards and unknown ids are never droppable.
bool can_drop(const ProjectBoard& board, const std::string& id, const std::string& status);

struct MoveReply {
  bool ok = false;
  std::string error;   // the server's "error", or a summary when it sent none
  ProjectBoard board;  // the returned board when ok
  bool has_board = false;
};

// Reads a POST /board/project/move reply. 200 {"ok": true, "board": {...}} is ok;
// 4xx/5xx carry {"error": "..."}.
MoveReply parse_move_reply(int http_status, const json_lite::Value& root);

// "#12 · lane D1 · P1 · M" (only the parts present).
std::string card_meta_line(const KanbanCard& card);

// "" when source is live; otherwise the server's notice, or a fallback.
std::string board_notice_line(const ProjectBoard& board);

// "9 cards (3 bus) · live · fetched 2026-12-11T03:40:00Z"
std::string kanban_summary_line(const ProjectBoard& board);

}  // namespace rp::dashboard::bus
