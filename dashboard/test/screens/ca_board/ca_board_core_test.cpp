// ca-board core: the Rust-recorded ProjectBoard (fixtures/golden/store_work/
// hub_list_project_board.json), a BranchList in the shape control/src/agents/github/
// branches.py returns, counts, filters, issue input and request bodies.

#include <iostream>
#include <string>

#include "screens/ca_board/ca_board_core.hpp"
#include "screens/ca_tasks/golden_output.hpp"

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

const char* kBranches = R"({"branches":[
 {"name":"agent/claude-42-port","kind":"local","tip":"abc1234","committed_at":1000,"subject":"Port it",
  "ahead":2,"behind":0,"inferred_issue":42,"issue_number":42,"issue_title":"Port the board",
  "issue_state":"OPEN","issue_url":"https://example.invalid/42","override_issue":false},
 {"name":"main","kind":"local","tip":"def5678","committed_at":0,"subject":"Initial",
  "ahead":0,"behind":0,"inferred_issue":null,"issue_number":null,"issue_title":null,
  "issue_state":null,"issue_url":null,"override_issue":false},
 {"name":"origin/feature/x","kind":"remote","tip":"0123abc","committed_at":500,"subject":"X",
  "ahead":0,"behind":3,"inferred_issue":null,"issue_number":7,"issue_title":null,
  "issue_state":null,"issue_url":null,"override_issue":true}],
 "notice":"gh is not available, so issue titles are missing."})";

}  // namespace

int main() {
  using namespace rp::dashboard::ca_board;
  using rp::dashboard::test::golden_output;

  // --- Golden boards ----------------------------------------------------------------
  ProjectBoard empty;
  std::string error;
  check(parse_board(golden_output("store_work", "hub_list_project_board", 0), empty, &error),
        "empty board parses: " + error);
  check(empty.columns.size() == 7 && empty.columns[0].name == "Backlog", "seven columns");
  check(empty.owner == "ACFHarbinger" && empty.project_number == 21, "owner and number");
  check(empty.notice.find("Showing Hub-only cards") != std::string::npos, "notice read");

  ProjectBoard board;
  check(parse_board(golden_output("store_work", "hub_list_project_board", 2), board, &error),
        "cached board parses: " + error);
  check(board.columns.size() == 3, "three columns");
  if (board.columns.size() == 3) {
    const BoardCard& gh = board.columns[0].cards.at(0);
    check(gh.kind == "github" && gh.issue_number && *gh.issue_number == 42, "github card");
    check(card_heading(gh) == "#42 Issue forty-two", "heading with issue");
    check(card_assignees(gh) == "claude, octo", "roster then GitHub assignees");
    check(gh.url == "https://example.invalid/issues/42" && gh.size == "S", "url and size");
    const BoardCard& internal = board.columns[1].cards.at(0);
    check(internal.kind == "internal" && !internal.issue_number, "internal card");
    check(card_heading(internal) == "Write fixtures", "heading without issue");
    check(board.columns[1].cards.at(1).linked_branches.at(0) == "agent/claude-43", "linked branch");
    check(card_matches(gh, "#42") && card_matches(gh, "OCTO") && card_matches(gh, "port"),
          "filter on issue, assignee and label");
    check(!card_matches(internal, "octo") && card_matches(internal, " "), "filter misses; blank");
    const BoardCounts c = count_board(board, "2030-03-15");
    check(c.cards == 4 && c.internal == 2 && c.github == 2, "card counts");
    check(c.overdue == 1, "only the in-progress card is overdue (Done cards never are)");
  }
  // The overdue rule follows React's getColumnAccent "done" kind, whatever the case.
  check(is_done_column("Done") && is_done_column("DONE") && is_done_column("done") &&
            is_done_column("Closed issues") && is_done_column("Completed") &&
            !is_done_column("In progress") && !is_done_column("Backlog"),
        "done columns");
  {
    BoardCard late;
    late.deadline = "2030-01-01";
    check(!card_overdue(late, "DONE", "2030-03-15") && !card_overdue(late, "closed", "2030-03-15") &&
              card_overdue(late, "Ready", "2030-03-15") && !card_overdue(late, "Ready", "2029-12-31"),
          "card_overdue skips done columns in any case");
    ProjectBoard shout;
    shout.columns = {{"DONE", {late}}, {"done", {late}}, {"Ready", {late}}};
    check(count_board(shout, "2030-03-15").overdue == 1, "count skips DONE and done");
  }

  // Deadlines: only a real leading Y-M-D date counts (verifier probe, today 2026-12-11).
  check(is_overdue("2026-12-10", "2026-12-11") && !is_overdue("2026-12-11", "2026-12-11"),
        "the day before is overdue, today is not");
  check(!is_overdue("01/02/2030", "2026-12-11") && !is_overdue("1 Jan 2030", "2026-12-11"),
        "free text in 2030 is not overdue (was: compared as strings)");
  check(is_overdue("2026-1-5", "2026-12-11"), "a one-digit month and day is read as a date");
  check(!is_overdue("2026-13-01", "2026-12-11") && !is_overdue("2026-02-30", "2026-12-11"),
        "an impossible date is not a date");
  check(is_overdue("2026-12-01T09:00:00Z", "2026-12-11") && is_overdue("2026-12-01 09:00", "2026-12-11"),
        "a date with a time");
  check(!is_overdue("2026-12-01x", "2026-12-11") && !is_overdue("", "2026-12-11"),
        "trailing junk or empty");
  check(deadline_date(" 2026-1-5 ") == "2026-01-05" && deadline_date("2024-02-29") == "2024-02-29" &&
            deadline_date("2023-02-29").empty() && deadline_date("Dec 1 2020").empty(),
        "deadline_date normalises and checks leap years");
  // A time after the date must be a real one, as Date.parse requires (node gives NaN for each
  // refused text below, and a number for each accepted one).
  for (const char* ok : {"2024-01-05T10:00", "2024-01-05 10:00", "2024-01-05t10:00", "2024-01-05T10:00:30",
                         "2024-01-05T10:00:30.123Z", "2024-01-05T10:00:00.1234567891", "2024-01-05T10:00Z",
                         "2024-01-05T10:00z", "2024-01-05T10:00+02:00", "2024-01-05T10:00+0200",
                         "2024-01-05T23:59:59.999-11:30", " 2024-1-5 10:00 "}) {
    check(deadline_date(ok) == "2024-01-05", std::string("a date and time: ") + ok);
  }
  for (const char* bad : {"2024-01-05 garbage", "2024-01-05T", "2024-01-05T10", "2024-01-05T9:00",
                          "2024-01-05T10:60", "2024-01-05T25:00", "2024-01-05T10:00:60", "2024-01-05T10:00.5",
                          "2024-01-05T10:00:00.", "2024-01-05T10:00:00,5", "2024-01-05T10:00+02",
                          "2024-01-05T10:00+24:00", "2024-01-05T10:00 Z", "2024-01-05T10:00:00Zjunk",
                          "2024-01-05X10:00"}) {
    check(deadline_date(bad).empty(), std::string("not a date and time: ") + bad);
  }
  check(is_overdue("2000-01-01T10:00:00Z", "2030-01-01") && !is_overdue("2000-01-01 garbage", "2030-01-01"),
        "only a real date and time can be overdue");
  check(valid_deadline_input("") && valid_deadline_input(" 2030-01-02 ") &&
            !valid_deadline_input("2030-1-2") && !valid_deadline_input("01/02/2030") &&
            !valid_deadline_input("2030-02-30") && !valid_deadline_input("2030-01-02T00:00"),
        "the deadline fields take empty or YYYY-MM-DD only");

  // The reply of POST /ca/board/cards is the new card (golden hub_create_internal_board_card).
  BoardCard created;
  check(parse_card_body(golden_output("store_work", "hub_create_internal_board_card", 0), created,
                        &error),
        "created card parses: " + error);
  check(created.kind == "internal" && created.id == "<uuid:1>" && created.status == "Backlog" &&
            created.roster_assignees == std::vector<std::string>({"claude"}) &&
            created.deadline == "2030-02-01",
        "created card fields (status null -> Backlog)");
  check(!parse_card_body(R"({"error":"x"})", created) && !parse_card_body("[]", created),
        "an error or a list is not a card");

  check(!parse_board("[]", board, &error), "a list is not a board");
  check(!parse_board("{\"owner\":\"x\"}", board, &error), "a board needs columns");

  // --- Branches ---------------------------------------------------------------------
  BranchList list;
  check(parse_branch_list(kBranches, list, &error), "branches parse: " + error);
  check(list.branches.size() == 3, "three branches");
  const BranchCounts bc = count_branches(list);
  check(bc.total == 3 && bc.in_sync == 1 && bc.diverged == 2 && bc.linked == 2, "branch counts");
  check(ahead_behind(list.branches[0]) == "+2 / -0", "ahead/behind");
  check(branch_issue_text(list.branches[0]) == "#42 Port the board [OPEN]", "issue text");
  check(branch_issue_text(list.branches[1]) == "No linked issue", "no issue");
  check(branch_issue_text(list.branches[2]) == "#7 (set by hand)", "override issue");
  check(branch_matches(list.branches[2], "#7") && !branch_matches(list.branches[1], "#7"),
        "filter on #issue");
  check(commit_age(0, 5000) == "unknown age" && commit_age(4990, 5000) == "just now" &&
            commit_age(1000, 1000 + 7200) == "2h ago" && commit_age(1, 1 + 3 * 86400) == "3d ago",
        "commit ages");

  // --- Input and bodies -------------------------------------------------------------
  check(!parse_issue_input("", &error) && error.empty(), "empty clears");
  check(parse_issue_input(" #12 ", &error).value_or(0) == 12 && error.empty(), "#12 reads");
  parse_issue_input("0", &error);
  check(error == "Linked issue must be a positive number, or empty to clear.", "0 refused");
  parse_issue_input("4x", &error);
  check(!error.empty(), "4x refused");
  check(split_names(" claude, ,gemini ,") == std::vector<std::string>({"claude", "gemini"}),
        "names split");
  check(board_path("") == "/ca/board", "board path");
  check(board_path(" /home/me/repo ") == "/ca/board?workspace=%2Fhome%2Fme%2Frepo", "workspace query");
  check(branches_path("/r") == "/ca/branches?workspace=%2Fr", "branches path");
  check(is_absolute_workspace("/r") && !is_absolute_workspace("repo") && !is_absolute_workspace(""),
        "absolute workspace");
  BoardCard card;
  card.kind = "internal";
  card.id = "c1";
  check(move_body(card, "Done") == R"({"id":"c1","kind":"internal","status":"Done","url":null})",
        "move body");
  check(overlay_body(card, {"claude"}, "") ==
            R"({"assignees":["claude"],"deadline":null,"id":"c1","issue_number":null,"kind":"internal"})",
        "overlay body");
  // A GitHub card: the move carries its url (gh item-edit), the overlay its issue number.
  BoardCard gh_card;
  gh_card.kind = "github";
  gh_card.id = "PVTI_1";
  gh_card.issue_number = 42;
  gh_card.url = "https://example.invalid/issues/42";
  check(move_body(gh_card, "In progress") ==
            R"({"id":"PVTI_1","kind":"github","status":"In progress","url":"https://example.invalid/issues/42"})",
        "GitHub move body carries the url");
  check(overlay_body(gh_card, {}, "2030-01-02") ==
            R"({"assignees":[],"deadline":"2030-01-02","id":"PVTI_1","issue_number":42,"kind":"github"})",
        "GitHub overlay body carries the issue number");
  check(create_card_body("T", "Ready", {}, "2030-01-01") ==
            R"({"assignees":[],"deadline":"2030-01-01","status":"Ready","title":"T"})",
        "create body");
  check(create_card_body("T", "", {"claude"}, "") ==
            R"({"assignees":["claude"],"deadline":null,"status":null,"title":"T"})",
        "create body without a status (the server picks Backlog)");
  check(branch_issue_body("/r", "b", std::nullopt) ==
            R"({"branch":"b","issue_number":null,"workspace":"/r"})",
        "unlink body");
  check(branch_issue_body("/r", "b", 9) == R"({"branch":"b","issue_number":9,"workspace":"/r"})",
        "link body");

  if (g_failures == 0) {
    std::cout << "ca_board_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "ca_board_core_tests: " << g_failures << " of " << g_checks << " failed\n";
  return 1;
}
