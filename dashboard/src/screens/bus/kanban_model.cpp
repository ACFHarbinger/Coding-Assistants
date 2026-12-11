#include "kanban_model.hpp"

#include <utility>

namespace rp::dashboard::bus {

namespace {

KanbanCard parse_card(const json_lite::Value& v, const std::string& column) {
  KanbanCard c;
  c.id = v.string_or("id");
  c.kind = v.string_or("kind", "github");
  c.title = v.string_or("title");
  c.status = v.string_or("status", column);
  c.issue_number = v.opt_int("issue_number").value_or(-1);
  c.url = v.string_or("url");
  if (const auto* labels = v.find("labels"); labels && labels->is_array()) {
    for (const auto& l : labels->arr_val) {
      if (l.is_string()) c.labels.push_back(l.str_val);
    }
  }
  c.agent = v.string_or("agent");
  c.lane = v.string_or("lane");
  c.priority = v.string_or("priority");
  c.size = v.string_or("size");
  c.updated_at = v.string_or("updated_at");
  c.stale = v.bool_or("stale");
  // Bus cards never move here, whatever the payload says.
  c.movable = c.kind == "github" && v.bool_or("movable", true);
  return c;
}

}  // namespace

bool parse_project_board(const json_lite::Value& root, ProjectBoard& out) {
  if (!root.is_object()) return false;
  const auto* cols = root.find("columns");
  if (!cols || !cols->is_array()) return false;
  out = ProjectBoard{};
  if (const auto* project = root.find("project"); project && project->is_object()) {
    out.owner = project->string_or("owner");
    out.number = project->int_or("number");
  }
  out.fetched_at = root.string_or("fetched_at");
  out.source = root.string_or("source", "none");
  out.notice = root.string_or("notice");
  for (const auto& col : cols->arr_val) {
    if (!col.is_object()) continue;
    KanbanColumn column;
    column.name = col.string_or("name");
    if (const auto* cards = col.find("cards"); cards && cards->is_array()) {
      for (const auto& card : cards->arr_val) {
        if (card.is_object()) column.cards.push_back(parse_card(card, column.name));
      }
    }
    out.columns.push_back(std::move(column));
  }
  return true;
}

std::string move_request_body(const std::string& id, const std::string& status) {
  return json_lite::dump(json_lite::Value::object(
      {{"id", json_lite::Value::string(id)}, {"status", json_lite::Value::string(status)}}));
}

const KanbanCard* find_card(const ProjectBoard& board, const std::string& id) {
  for (const auto& col : board.columns) {
    for (const auto& card : col.cards) {
      if (card.id == id) return &card;
    }
  }
  return nullptr;
}

bool can_drop(const ProjectBoard& board, const std::string& id, const std::string& status) {
  const KanbanCard* card = find_card(board, id);
  if (!card || !card->movable || card->status == status) return false;
  for (const auto& col : board.columns) {
    if (col.name == status) return true;
  }
  return false;
}

MoveReply parse_move_reply(int http_status, const json_lite::Value& root) {
  MoveReply reply;
  const std::string error = root.is_object() ? root.string_or("error") : std::string();
  if (http_status < 200 || http_status >= 300 || !root.is_object() || !root.bool_or("ok")) {
    reply.error = !error.empty() ? error
                                 : (http_status > 0 ? "move failed (HTTP " +
                                                          std::to_string(http_status) + ")"
                                                    : std::string("move failed (no reply)"));
    return reply;
  }
  reply.ok = true;
  if (const auto* board = root.find("board")) {
    reply.has_board = parse_project_board(*board, reply.board);
  }
  return reply;
}

std::string card_meta_line(const KanbanCard& card) {
  std::vector<std::string> parts;
  if (card.issue_number >= 0) parts.push_back("#" + std::to_string(card.issue_number));
  if (!card.lane.empty()) parts.push_back("lane " + card.lane);
  if (!card.priority.empty()) parts.push_back(card.priority);
  if (!card.size.empty()) parts.push_back(card.size);
  std::string out;
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i) out += " · ";
    out += parts[i];
  }
  return out;
}

std::string board_notice_line(const ProjectBoard& board) {
  if (board.source == "live") return "";
  if (!board.notice.empty()) return board.notice;
  if (board.source == "cache") return "GitHub unreachable: showing the last good board";
  return "GitHub not read yet: showing bus tasks only";
}

std::string kanban_summary_line(const ProjectBoard& board) {
  size_t total = 0;
  size_t bus_n = 0;
  for (const auto& col : board.columns) {
    for (const auto& card : col.cards) {
      ++total;
      if (card.kind == "bus") ++bus_n;
    }
  }
  std::string out = std::to_string(total) + (total == 1 ? " card" : " cards");
  if (bus_n) out += " (" + std::to_string(bus_n) + " bus)";
  out += " · " + board.source;
  if (!board.fetched_at.empty()) out += " · fetched " + board.fetched_at;
  return out;
}

}  // namespace rp::dashboard::bus
