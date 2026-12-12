#include "ca_board_core.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>

#include "core/json/json_util.hpp"
#include "screens/ca_tasks/ca_reply.hpp"

namespace rp::dashboard::ca_board {

using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;
using namespace rp::dashboard::ca_work;

namespace {

std::string lower(std::string s) {
  std::transform(s.begin(), s.end(), s.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return s;
}

std::string trimmed(const std::string& s) {
  const auto b = s.find_first_not_of(" \t\r\n");
  if (b == std::string::npos) return {};
  const auto e = s.find_last_not_of(" \t\r\n");
  return s.substr(b, e - b + 1);
}

JsonValue names_json(const std::vector<std::string>& names) {
  JsonArray out;
  for (const auto& n : names) out.emplace_back(n);
  return JsonValue(out);
}

JsonValue nullable(const std::string& text) {
  return text.empty() ? JsonValue(nullptr) : JsonValue(text);
}

bool parse_root(const std::string& body, JsonValue& out, std::string* error) {
  std::string why;
  if (!json_util::json_parse(body, out, &why) || !out.is_object()) {
    if (error) *error = why.empty() ? "reply is not a JSON object" : "reply is not JSON: " + why;
    return false;
  }
  return true;
}

BoardCard card_of(const JsonValue& c) {
  BoardCard card;
  card.id = str_field(c, "id");
  card.kind = str_field(c, "kind");
  card.title = str_field(c, "title");
  card.status = str_field(c, "status");
  card.issue_number = opt_int_field(c, "issue_number");
  card.url = str_field(c, "url");
  card.labels = str_list_field(c, "labels");
  card.github_assignees = str_list_field(c, "github_assignees");
  card.roster_assignees = str_list_field(c, "roster_assignees");
  card.deadline = str_field(c, "deadline");
  card.linked_branches = str_list_field(c, "linked_branches");
  card.size = str_field(c, "size");
  return card;
}

}  // namespace

bool parse_card_body(const std::string& body, BoardCard& out, std::string* error) {
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  out = card_of(root);
  if (out.id.empty() || out.kind.empty()) {
    if (error) *error = "reply is not a board card";
    return false;
  }
  return true;
}

bool parse_board(const std::string& body, ProjectBoard& out, std::string* error) {
  out = ProjectBoard{};
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  out.owner = str_field(root, "owner");
  out.project_number = int_field(root, "project_number");
  out.notice = str_field(root, "notice");
  const auto* columns = root.find("columns");
  if (!columns || !columns->is_array()) {
    if (error) *error = "reply has no columns";
    return false;
  }
  for (const auto& col : *columns->as_array()) {
    if (!col.is_object()) continue;
    BoardColumn column{str_field(col, "name"), {}};
    if (const auto* cards = col.find("cards"); cards && cards->is_array()) {
      for (const auto& c : *cards->as_array()) {
        if (c.is_object()) column.cards.push_back(card_of(c));
      }
    }
    out.columns.push_back(std::move(column));
  }
  return true;
}

bool parse_branch_list(const std::string& body, BranchList& out, std::string* error) {
  out = BranchList{};
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  out.notice = str_field(root, "notice");
  const auto* branches = root.find("branches");
  if (!branches || !branches->is_array()) {
    if (error) *error = "reply has no branches";
    return false;
  }
  for (const auto& b : *branches->as_array()) {
    if (!b.is_object()) continue;
    GitBranch branch;
    branch.name = str_field(b, "name");
    branch.kind = str_field(b, "kind");
    branch.tip = str_field(b, "tip");
    branch.committed_at = int_field(b, "committed_at");
    branch.subject = str_field(b, "subject");
    branch.ahead = int_field(b, "ahead");
    branch.behind = int_field(b, "behind");
    branch.issue_number = opt_int_field(b, "issue_number");
    branch.issue_title = str_field(b, "issue_title");
    branch.issue_state = str_field(b, "issue_state");
    branch.issue_url = str_field(b, "issue_url");
    branch.override_issue = bool_field(b, "override_issue");
    out.branches.push_back(std::move(branch));
  }
  return true;
}

std::string card_heading(const BoardCard& card) {
  return card.issue_number ? "#" + std::to_string(*card.issue_number) + " " + card.title
                           : card.title;
}

std::string card_assignees(const BoardCard& card) {
  std::vector<std::string> names = card.roster_assignees;
  names.insert(names.end(), card.github_assignees.begin(), card.github_assignees.end());
  return join(names, ", ", "unassigned");
}

bool card_matches(const BoardCard& card, const std::string& filter) {
  const std::string needle = lower(trimmed(filter));
  if (needle.empty()) return true;
  const std::string hay = lower(card_heading(card) + " " + card_assignees(card) + " " +
                                join(card.labels, " ") + " " + join(card.linked_branches, " "));
  return hay.find(needle) != std::string::npos;
}

std::string deadline_date(const std::string& raw) {
  const std::string text = trimmed(raw);
  size_t i = 0;
  // Reads 1..max digits at i; -1 when there are none.
  auto digits = [&](size_t max) -> int {
    const size_t start = i;
    int value = 0;
    while (i < text.size() && i - start < max && std::isdigit(static_cast<unsigned char>(text[i]))) {
      value = value * 10 + (text[i] - '0');
      ++i;
    }
    return i == start ? -1 : value;
  };
  const size_t year_start = i;
  const int year = digits(4);
  if (year < 0 || i - year_start != 4 || i >= text.size() || text[i] != '-') return {};
  ++i;
  const int month = digits(2);
  if (month < 1 || month > 12 || i >= text.size() || text[i] != '-') return {};
  ++i;
  const int day = digits(2);
  if (day < 1) return {};
  if (i < text.size()) {
    // A time must follow the separator: HH:MM[:SS[.fraction]][Z|+HH:MM|+HHMM|-...], hours
    // 00-23. Date.parse rejects "2024-01-05 garbage" and "2024-01-05T", so this does too.
    if (text[i] != 'T' && text[i] != 't' && text[i] != ' ') return {};
    ++i;
    auto two = [&](int max) {  // exactly two digits, at most `max`
      const size_t start = i;
      const int value = digits(2);
      return i - start == 2 && value <= max;
    };
    auto colon = [&] {
      if (i >= text.size() || text[i] != ':') return false;
      ++i;
      return true;
    };
    if (!two(23) || !colon() || !two(59)) return {};
    if (i < text.size() && text[i] == ':') {
      ++i;
      if (!two(59)) return {};
      if (i < text.size() && text[i] == '.') {  // a fraction of any length
        const size_t start = ++i;
        while (i < text.size() && std::isdigit(static_cast<unsigned char>(text[i]))) ++i;
        if (i == start) return {};
      }
    }
    if (i < text.size()) {
      if (text[i] == 'Z' || text[i] == 'z') {
        ++i;
      } else if (text[i] == '+' || text[i] == '-') {  // +HH:MM or +HHMM
        ++i;
        if (!two(23)) return {};
        if (i < text.size() && text[i] == ':') ++i;
        if (!two(59)) return {};
      } else {
        return {};
      }
    }
    if (i != text.size()) return {};
  }
  static const int kDays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  const bool leap = (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
  const int last = month == 2 && leap ? 29 : kDays[month - 1];
  if (day > last) return {};
  char out[40];  // room for any int, though year < 10000 and month, day < 100
  std::snprintf(out, sizeof out, "%04d-%02d-%02d", year, month, day);
  return out;
}

bool valid_deadline_input(const std::string& raw) {
  const std::string text = trimmed(raw);
  return text.empty() || (text.size() == 10 && deadline_date(text) == text);
}

bool is_overdue(const std::string& deadline, const std::string& today) {
  const std::string date = deadline_date(deadline);
  if (date.empty() || today.size() < 10) return false;
  return date < today.substr(0, 10);
}

bool is_done_column(const std::string& column_name) {
  const std::string name = lower(column_name);
  return name.find("done") != std::string::npos || name.find("closed") != std::string::npos ||
         name.find("complete") != std::string::npos;
}

bool card_overdue(const BoardCard& card, const std::string& column_name, const std::string& today) {
  return !is_done_column(column_name) && is_overdue(card.deadline, today);
}

BoardCounts count_board(const ProjectBoard& board, const std::string& today) {
  BoardCounts c;
  for (const auto& col : board.columns) {
    for (const auto& card : col.cards) {
      ++c.cards;
      if (card.kind == "internal") ++c.internal;
      if (card.kind == "github") ++c.github;
      if (card_overdue(card, col.name, today)) ++c.overdue;
    }
  }
  return c;
}

std::string ahead_behind(const GitBranch& branch) {
  return "+" + std::to_string(branch.ahead) + " / -" + std::to_string(branch.behind);
}

std::string commit_age(int64_t unix_seconds, int64_t now_seconds) {
  if (unix_seconds <= 0) return "unknown age";
  const int64_t secs = std::max<int64_t>(0, now_seconds - unix_seconds);
  if (secs < 60) return "just now";
  if (secs < 3600) return std::to_string(secs / 60) + "m ago";
  if (secs < 86400) return std::to_string(secs / 3600) + "h ago";
  return std::to_string(secs / 86400) + "d ago";
}

std::string branch_issue_text(const GitBranch& branch) {
  if (!branch.issue_number) return "No linked issue";
  std::string out = "#" + std::to_string(*branch.issue_number);
  if (!branch.issue_title.empty()) out += " " + branch.issue_title;
  if (!branch.issue_state.empty()) out += " [" + branch.issue_state + "]";
  if (branch.override_issue) out += " (set by hand)";
  return out;
}

bool branch_matches(const GitBranch& branch, const std::string& filter) {
  const std::string needle = lower(trimmed(filter));
  if (needle.empty()) return true;
  std::string hay = branch.name + " " + branch.subject + " " + branch.tip + " " + branch.issue_title;
  if (branch.issue_number) hay += " #" + std::to_string(*branch.issue_number);
  return lower(hay).find(needle) != std::string::npos;
}

BranchCounts count_branches(const BranchList& list) {
  BranchCounts c;
  for (const auto& b : list.branches) {
    ++c.total;
    if (b.ahead == 0 && b.behind == 0) ++c.in_sync;
    if (b.issue_number) ++c.linked;
  }
  c.diverged = c.total - c.in_sync;
  return c;
}

std::optional<int64_t> parse_issue_input(const std::string& raw, std::string* error) {
  if (error) error->clear();
  std::string text = trimmed(raw);
  if (!text.empty() && text[0] == '#') text = trimmed(text.substr(1));
  if (text.empty()) return std::nullopt;
  const bool digits = text.size() <= 18 && std::all_of(text.begin(), text.end(), [](unsigned char c) {
                        return std::isdigit(c) != 0;
                      });
  const int64_t value = digits ? std::stoll(text) : 0;
  if (value <= 0) {
    if (error) *error = "Linked issue must be a positive number, or empty to clear.";
    return std::nullopt;
  }
  return value;
}

std::vector<std::string> split_names(const std::string& raw) {
  std::vector<std::string> out;
  size_t start = 0;
  while (start <= raw.size()) {
    const size_t comma = raw.find(',', start);
    const std::string part = trimmed(raw.substr(start, comma == std::string::npos ? std::string::npos
                                                                                  : comma - start));
    if (!part.empty()) out.push_back(part);
    if (comma == std::string::npos) break;
    start = comma + 1;
  }
  return out;
}

std::string board_path(const std::string& workspace) {
  const std::string ws = trimmed(workspace);
  return ws.empty() ? "/ca/board" : "/ca/board?workspace=" + query_value(ws);
}

std::string branches_path(const std::string& workspace) {
  return "/ca/branches?workspace=" + query_value(trimmed(workspace));
}

bool is_absolute_workspace(const std::string& workspace) {
  const std::string ws = trimmed(workspace);
  return !ws.empty() && ws[0] == '/';
}

std::string move_body(const BoardCard& card, const std::string& status) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"kind", card.kind}, {"id", card.id}, {"url", nullable(card.url)}, {"status", status}}));
}

std::string create_card_body(const std::string& title, const std::string& status,
                             const std::vector<std::string>& assignees,
                             const std::string& deadline) {
  return json_util::json_stringify(JsonValue(JsonObject{{"title", title},
                                                        {"status", nullable(status)},
                                                        {"assignees", names_json(assignees)},
                                                        {"deadline", nullable(deadline)}}));
}

std::string overlay_body(const BoardCard& card, const std::vector<std::string>& assignees,
                         const std::string& deadline) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"kind", card.kind},
      {"id", card.id},
      {"issue_number", card.issue_number ? JsonValue(*card.issue_number) : JsonValue(nullptr)},
      {"assignees", names_json(assignees)},
      {"deadline", nullable(deadline)}}));
}

std::string branch_issue_body(const std::string& workspace, const std::string& branch,
                              std::optional<int64_t> issue_number) {
  return json_util::json_stringify(JsonValue(
      JsonObject{{"workspace", trimmed(workspace)},
                 {"branch", branch},
                 {"issue_number", issue_number ? JsonValue(*issue_number) : JsonValue(nullptr)}}));
}

}  // namespace rp::dashboard::ca_board
