#pragma once

// Qt-free core of the "ca-board" screen (plan §5, lane S2; React Work -> Board and
// Branches). Reads GET /ca/board?workspace= (ProjectBoard) and GET /ca/branches?workspace=
// (BranchList), and builds the bodies of POST /ca/board/cards, POST /ca/board/cards/move,
// PATCH /ca/board/overlay and PATCH /ca/branches/issue. Listing the board, moving a card
// and both branch routes run gh / git in control, so they are OVERSEER; creating a
// Hub-only card and editing assignees or a deadline are ANY.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::ca_board {

inline constexpr const char* kScreenId = "ca-board";
// SettingsStore key of the workspace the board and branches are read for.
inline constexpr const char* kWorkspaceKey = "ca.board.workspace";

struct BoardCard {
  std::string id;
  std::string kind;  // "github" or "internal"
  std::string title;
  std::string status;
  std::optional<int64_t> issue_number;
  std::string url;  // "" when none
  std::vector<std::string> labels;
  std::vector<std::string> github_assignees;
  std::vector<std::string> roster_assignees;
  std::string deadline;  // "" when none
  std::vector<std::string> linked_branches;
  std::string size;  // "" when none
};

struct BoardColumn {
  std::string name;
  std::vector<BoardCard> cards;
};

struct ProjectBoard {
  std::string owner;
  int64_t project_number = 0;
  std::vector<BoardColumn> columns;
  std::string notice;  // "" when none
};

struct GitBranch {
  std::string name;
  std::string kind;  // "local" or "remote"
  std::string tip;
  int64_t committed_at = 0;  // unix seconds, 0 when unknown
  std::string subject;
  int64_t ahead = 0;
  int64_t behind = 0;
  std::optional<int64_t> issue_number;
  std::string issue_title;
  std::string issue_state;
  std::string issue_url;
  bool override_issue = false;
};

struct BranchList {
  std::vector<GitBranch> branches;
  std::string notice;
};

bool parse_board(const std::string& body, ProjectBoard& out, std::string* error = nullptr);
// One BoardCard object, as POST /ca/board/cards answers.
bool parse_card_body(const std::string& body, BoardCard& out, std::string* error = nullptr);
bool parse_branch_list(const std::string& body, BranchList& out, std::string* error = nullptr);

// Card text.
std::string card_heading(const BoardCard& card);    // "#42 Title" or "Title"
std::string card_assignees(const BoardCard& card);  // roster then GitHub, or "unassigned"
bool card_matches(const BoardCard& card, const std::string& filter);  // case-insensitive
// The calendar date of a deadline as YYYY-MM-DD: "YYYY-M-D" with one or two digit month and
// day, a real date, optionally followed by 'T' or a space and a real time
// HH:MM[:SS[.fraction]][Z|+HH:MM|+HHMM|-...] with hours 00-23 (Date.parse's "24:00" is
// refused). Empty for anything else, as React's Date.parse
// gives NaN for "2024-01-05 garbage" and "2024-01-05T" (Date.parse also reads free text
// such as "Dec 1 2020"; the dashboard does not, and its fields only accept YYYY-MM-DD).
std::string deadline_date(const std::string& deadline);
// What the deadline fields accept: empty (no deadline) or exactly YYYY-MM-DD, a real date.
bool valid_deadline_input(const std::string& text);
// A deadline whose date (deadline_date) is before `today` (YYYY-MM-DD). React BoardTab's
// isOverdue: parsed < the start of today.
bool is_overdue(const std::string& deadline, const std::string& today);
// React BoardTab's getColumnAccent "done" kind: the lowercased name contains "done",
// "closed" or "complete". Cards there are never overdue.
bool is_done_column(const std::string& column_name);
// is_overdue outside a done column: the rule for both the Overdue count and the card text.
bool card_overdue(const BoardCard& card, const std::string& column_name, const std::string& today);

struct BoardCounts {
  int cards = 0;
  int internal = 0;
  int github = 0;
  int overdue = 0;
};
BoardCounts count_board(const ProjectBoard& board, const std::string& today);

// Branch text.
std::string ahead_behind(const GitBranch& branch);  // "+2 / -0"
std::string commit_age(int64_t unix_seconds, int64_t now_seconds);  // "3h ago"
std::string branch_issue_text(const GitBranch& branch);  // "#12 Title [OPEN] (set by hand)"
bool branch_matches(const GitBranch& branch, const std::string& filter);

struct BranchCounts {
  int total = 0;
  int in_sync = 0;
  int diverged = 0;
  int linked = 0;
};
BranchCounts count_branches(const BranchList& list);

// "" -> nullopt (clear); a positive whole number -> that; else `error` is set.
std::optional<int64_t> parse_issue_input(const std::string& raw, std::string* error);
// "a, b ,,c" -> {"a", "b", "c"}.
std::vector<std::string> split_names(const std::string& raw);

// Paths and bodies.
std::string board_path(const std::string& workspace);
std::string branches_path(const std::string& workspace);
bool is_absolute_workspace(const std::string& workspace);
std::string move_body(const BoardCard& card, const std::string& status);
std::string create_card_body(const std::string& title, const std::string& status,
                             const std::vector<std::string>& assignees,
                             const std::string& deadline);
std::string overlay_body(const BoardCard& card, const std::vector<std::string>& assignees,
                         const std::string& deadline);
std::string branch_issue_body(const std::string& workspace, const std::string& branch,
                              std::optional<int64_t> issue_number);

}  // namespace rp::dashboard::ca_board
