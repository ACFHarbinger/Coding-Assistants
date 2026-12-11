// Offscreen smoke test for the ca-board screen against a canned CA control on 127.0.0.1
// port 0: an overseer-only board refused with 403, then a board and branches that load,
// a card move and an assignee edit with their bodies, and branch links (a bad issue
// number stays in the dashboard; a 403 shows the server's message).

#include <QApplication>
#include <QElapsedTimer>

#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_board/ca_board_screen.hpp"
#include "screens/ca_tasks/fake_control.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(const std::function<bool()>& done, int ms = 5000) {
  QElapsedTimer timer;
  timer.start();
  while (!done() && timer.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
  return done();
}

const char* kBoard = R"({"owner":"example-org","project_number":7,"notice":"GitHub project unavailable (gh failed). Showing Hub-only cards.",
 "columns":[{"name":"Backlog","cards":[{"id":"c1","kind":"internal","title":"Write fixtures","status":"Backlog",
   "issue_number":null,"url":null,"labels":[],"github_assignees":[],"roster_assignees":["claude"],
   "deadline":"2030-02-01","linked_branches":[],"size":null}]},
  {"name":"In progress","cards":[{"id":"PVTI_42","kind":"github","title":"Issue forty-two","status":"In progress",
   "issue_number":42,"url":"https://example.invalid/42","labels":["port"],"github_assignees":["octo"],
   "roster_assignees":[],"deadline":null,"linked_branches":["agent/claude-42"],"size":"S"}]},
  {"name":"Done","cards":[]}]})";

const char* kBranches = R"({"branches":[
 {"name":"agent/claude-42","kind":"local","tip":"abc1234","committed_at":1000,"subject":"Port it",
  "ahead":2,"behind":0,"inferred_issue":42,"issue_number":42,"issue_title":"Issue forty-two",
  "issue_state":"OPEN","issue_url":"https://example.invalid/42","override_issue":false},
 {"name":"main","kind":"local","tip":"def5678","committed_at":0,"subject":"Initial",
  "ahead":0,"behind":0,"inferred_issue":null,"issue_number":null,"issue_title":null,
  "issue_state":null,"issue_url":null,"override_issue":false}],"notice":null})";

QByteArray body_of(const rp::dashboard::test::FakeControl& fake, const QByteArray& target) {
  QByteArray last;
  for (const auto& s : fake.seen()) {
    if (s.target == target) last = s.body;
  }
  return last;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_board;

  rp::dashboard::test::FakeControl fake;
  fake.reply("GET /ca/board?workspace=%2Fw", 403, R"({"error":"overseer role required"})");

  CaBoardScreen screen(nullptr);
  check(screen.descriptor().id == "ca-board" && screen.descriptor().group == "Agents", "descriptor");
  screen.attach(rp::dashboard::ScreenContext{});  // no client, no settings: nothing sent
  screen.on_activated({"ca-board", {}});
  CaBoardWidget* w = screen.board_widget();
  check(w->column_count() == 0 && w->problem_text().isEmpty(), "idle without a client");
  check(w->tabs()->count() == 2, "Board and Branches tabs");
  check(screen.commands().size() == 1, "one palette command");

  w->set_api(fake.make_client(w));
  w->resize(1200, 760);
  w->show();
  screen.on_activated({"ca-board", {{"workspace", "/w"}}});
  check(w->workspace_edit()->text() == "/w", "workspace from the deep link");
  check(wait_for([&] { return !w->problem_text().isEmpty(); }), "403 shown");
  check(w->problem_text().contains("overseer role required") &&
            w->problem_text().contains("not the overseer"),
        "board 403 names the overseer account");
  check(wait_for([&] { return !w->branch_problem_text().isEmpty(); }), "branches 404 shown");

  // Now the overseer's view.
  fake.reply("GET /ca/board?workspace=%2Fw", 200, kBoard);
  fake.reply("GET /ca/branches?workspace=%2Fw", 200, kBranches);
  fake.reply("POST /ca/board/cards/move", 200, "null");
  fake.reply("PATCH /ca/board/overlay", 200, "null");
  fake.reply("PATCH /ca/branches/issue", 403, R"({"error":"overseer role required"})");
  w->refresh();
  check(wait_for([&] { return w->column_count() == 3; }), "three columns");
  check(w->problem_text().isEmpty(), "banner cleared");
  check(w->column_header(0)->text() == "Backlog (1)", "column header with count");
  check(w->column_list(1)->item(0)->text().startsWith("#42 Issue forty-two"), "github card text");
  check(w->stat_text(0) == "2", "card count");
  check(w->notice_label()->text().contains("Showing Hub-only cards"), "notice shown");
  check(wait_for([&] { return w->branch_table()->rowCount() == 2; }), "branches listed");
  check(w->branch_stat_text(3) == "1", "one linked branch");

  // Filter.
  w->card_filter()->setText("octo");
  check(w->column_list(0)->count() == 0 && w->column_list(1)->count() == 1, "filter by assignee");
  w->card_filter()->clear();

  // Move a card.
  check(!w->move_button()->isEnabled(), "move needs a card");
  w->select_card(QStringLiteral("c1"));
  check(w->selected_card() && w->selected_card()->id == "c1", "card selected");
  check(w->assignees_edit()->text() == "claude", "assignees prefilled");
  w->move_combo()->setCurrentIndex(2);
  w->move_button()->click();
  check(wait_for([&] { return fake.count("POST", "/ca/board/cards/move") == 1; }), "move sent");
  check(body_of(fake, "/ca/board/cards/move") ==
            R"({"id":"c1","kind":"internal","status":"Done","url":null})",
        "move body");
  check(wait_for([&] { return w->result_text() == "Moved to Done"; }), "move result");

  w->assignees_edit()->setText("claude, gemini");
  w->deadline_edit()->setText("2030-05-01");
  w->save_meta_button()->click();
  check(wait_for([&] { return fake.count("PATCH", "/ca/board/overlay") == 1; }), "overlay sent");
  check(body_of(fake, "/ca/board/overlay") ==
            R"({"assignees":["claude","gemini"],"deadline":"2030-05-01","id":"c1","issue_number":null,"kind":"internal"})",
        "overlay body");

  // Branch links.
  w->tabs()->setCurrentIndex(1);
  w->select_branch(QStringLiteral("main"));
  w->issue_edit()->setText("zero");
  w->link_button()->click();
  check(w->branch_problem_text().contains("positive number"), "bad issue stays local");
  check(fake.count("PATCH", "/ca/branches/issue") == 0, "nothing sent for a bad issue");
  w->issue_edit()->setText("12");
  w->link_button()->click();
  check(wait_for([&] { return w->branch_problem_text().contains("overseer role required"); }),
        "branch 403 shown");
  check(body_of(fake, "/ca/branches/issue") ==
            R"({"branch":"main","issue_number":12,"workspace":"/w"})",
        "link body");

  if (g_failures == 0) {
    std::cout << "ca_board_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_board_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
