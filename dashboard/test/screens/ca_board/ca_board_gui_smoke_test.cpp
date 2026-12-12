// Offscreen smoke test for the ca-board screen against a canned CA control on 127.0.0.1
// port 0: an overseer-only board refused with 403 while a partner still adds a Hub-only
// card and edits it, then a board and branches that load, keyboard selection, a card move
// (and a refused one), an assignee edit with their bodies, branch links (a bad issue number
// stays in the dashboard; a 403 shows the server's message; unlinking sends null), a
// refresh asked for while one is out, the overdue rule, the deadline's date in the card text,
// and unsaved card edits that survive filter keystrokes and refreshes.

#include <QApplication>
#include <QElapsedTimer>
#include <QTemporaryDir>

#include <filesystem>
#include <functional>
#include <iostream>
#include <string>

#include "core/settings_store.hpp"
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

// The reply of POST /ca/board/cards (golden hub_create_internal_board_card, case 0).
const char* kCreated = R"({"deadline":null,"github_assignees":[],"id":"c-new","issue_number":null,
 "kind":"internal","labels":[],"linked_branches":[],"roster_assignees":["claude"],"size":null,
 "status":"Backlog","title":"Partner card","url":null})";

const char* kBranches = R"({"branches":[
 {"name":"agent/claude-42","kind":"local","tip":"abc1234","committed_at":1000,"subject":"Port it",
  "ahead":2,"behind":0,"inferred_issue":42,"issue_number":42,"issue_title":"Issue forty-two",
  "issue_state":"OPEN","issue_url":"https://example.invalid/42","override_issue":false},
 {"name":"main","kind":"local","tip":"def5678","committed_at":0,"subject":"Initial",
  "ahead":0,"behind":0,"inferred_issue":null,"issue_number":null,"issue_title":null,
  "issue_state":null,"issue_url":null,"override_issue":false}],"notice":null})";

// The branches of another workspace, for the stale-reply check.
const char* kBranchesA = R"({"branches":[
 {"name":"only-on-a","kind":"local","tip":"aaa1111","committed_at":0,"subject":"A",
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

  // A partner cannot list the board (OVERSEER) but POST /ca/board/cards and PATCH
  // /ca/board/overlay are ANY: Add card works without columns, then the new card is edited.
  fake.reply("POST /ca/board/cards", 200, kCreated);
  fake.reply("PATCH /ca/board/overlay", 200, "null");
  check(w->column_count() == 0, "no columns for the partner");
  check(w->add_card_button()->isEnabled(), "Add card offered without a board");
  check(w->new_status_combo()->isEditable() && w->new_status_combo()->currentText().isEmpty(),
        "status left empty (server default)");
  w->new_title_edit()->setText(QStringLiteral("Partner card"));
  // A deadline that is not YYYY-MM-DD stays local.
  w->new_deadline_edit()->setText(QStringLiteral("01/02/2030"));
  w->add_card_button()->click();
  check(w->problem_text().contains("YYYY-MM-DD"), "a bad new-card deadline is refused locally");
  check(fake.count("POST", "/ca/board/cards") == 0, "nothing sent for a bad deadline");
  w->new_deadline_edit()->clear();
  // A refused card keeps the typed title.
  fake.reply("POST /ca/board/cards", 400, R"({"error":"invalid argument: title too long"})");
  w->add_card_button()->click();
  check(wait_for([&] { return w->problem_text().contains("title too long"); }), "card refusal shown");
  check(w->new_title_edit()->text() == "Partner card", "a refused card keeps its title");
  fake.reply("POST /ca/board/cards", 200, kCreated);
  w->add_card_button()->click();
  check(wait_for([&] { return fake.count("POST", "/ca/board/cards") == 2; }), "card POST sent");
  check(body_of(fake, "/ca/board/cards") ==
            R"({"assignees":[],"deadline":null,"status":null,"title":"Partner card"})",
        "create body with a null status");
  check(wait_for([&] { return w->selected_card() && w->selected_card()->id == "c-new"; }),
        "the created card is selected");
  check(w->save_meta_button()->isEnabled() && w->assignees_edit()->text() == "claude",
        "the created card can be edited");
  check(w->new_title_edit()->text().isEmpty(), "the title clears once the card is created");
  // No columns (GET /ca/board refused): Move is off and says why, instead of a dead click.
  check(!w->move_button()->isEnabled() && !w->move_combo()->isEnabled(),
        "Move is off without the board's columns");
  check(w->move_button()->toolTip().contains("overseer"), "Move's tooltip names the overseer");
  // The refresh after the write is refused again; the result line stays.
  check(wait_for([&] { return fake.count("GET", "/ca/board?workspace=%2Fw") == 2; }),
        "board refreshed after the write");
  check(wait_for([&] { return w->problem_text().contains("overseer role required"); }),
        "the board is still refused");
  check(w->result_text() == "Added \"Partner card\"", "result kept after the refused refresh");
  w->deadline_edit()->setText("1 Jan 2030");
  w->save_meta_button()->click();
  check(w->problem_text().contains("YYYY-MM-DD"), "a free-text deadline is refused locally");
  check(fake.count("PATCH", "/ca/board/overlay") == 0, "no overlay sent for it");
  w->deadline_edit()->setText("2030-06-01");
  w->save_meta_button()->click();
  check(wait_for([&] { return fake.count("PATCH", "/ca/board/overlay") == 1; }),
        "partner overlay sent");
  check(body_of(fake, "/ca/board/overlay") ==
            R"({"assignees":["claude"],"deadline":"2030-06-01","id":"c-new","issue_number":null,"kind":"internal"})",
        "partner overlay body");
  check(wait_for([&] { return w->result_text() == "Saved assignees and deadline"; }),
        "partner overlay saved");
  check(w->selected_card() && w->selected_card()->deadline == "2030-06-01",
        "the shown card keeps the saved deadline");

  // Now the overseer's view.
  fake.reply("GET /ca/board?workspace=%2Fw", 200, kBoard);
  fake.reply("GET /ca/branches?workspace=%2Fw", 200, kBranches);
  fake.reply("POST /ca/board/cards/move", 200, "null");
  fake.reply("PATCH /ca/branches/issue", 403, R"({"error":"overseer role required"})");
  w->refresh();
  check(wait_for([&] { return w->column_count() == 3; }), "three columns");
  check(w->problem_text().isEmpty(), "banner cleared");
  check(w->move_combo()->count() == 3, "columns offered as move targets");
  check(w->column_header(0)->text() == "Backlog (1)", "column header with count");
  check(w->column_list(1)->item(0)->text().startsWith("#42 Issue forty-two"), "github card text");
  check(w->stat_text(0) == "2", "card count");
  check(w->notice_label()->text().contains("Showing Hub-only cards"), "notice shown");
  check(wait_for([&] { return w->branch_table()->rowCount() == 2; }), "branches listed");
  check(w->branch_stat_text(3) == "1", "one linked branch");

  // A deep link to a card selects it once the board holds it.
  screen.on_activated({"ca-board", {{"card", "PVTI_42"}}});
  check(wait_for([&] { return w->selected_card() && w->selected_card()->id == "PVTI_42"; }),
        "the card from the deep link is selected");
  check(w->selected_label()->text().contains("GitHub card"), "its detail is shown");

  // Filter.
  w->card_filter()->setText("octo");
  check(w->column_list(0)->count() == 0 && w->column_list(1)->count() == 1, "filter by assignee");
  w->card_filter()->clear();

  // The keyboard moves the selection (currentItemChanged), not only a click.
  w->column_list(1)->setCurrentRow(0);
  check(w->selected_card() && w->selected_card()->id == "PVTI_42", "keyboard selects a card");

  // Move a card.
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
  // Moving is OVERSEER: a partner's move shows the server's 403.
  fake.reply("POST /ca/board/cards/move", 403, R"({"error":"overseer role required"})");
  w->move_button()->click();
  check(wait_for([&] { return w->problem_text().contains("overseer role required"); }),
        "move 403 shown");
  check(w->problem_text().contains("not the overseer") && w->result_text().isEmpty(),
        "move 403 names the account; no result");
  fake.reply("POST /ca/board/cards/move", 200, "null");

  // A GitHub card: the move carries its url, the overlay its issue number.
  w->select_card(QStringLiteral("PVTI_42"));
  check(w->move_button()->isEnabled(), "Move on once the columns are loaded");
  w->move_combo()->setCurrentIndex(2);
  w->move_button()->click();
  check(wait_for([&] { return fake.count("POST", "/ca/board/cards/move") == 3; }), "GitHub move sent");
  check(body_of(fake, "/ca/board/cards/move") ==
            R"({"id":"PVTI_42","kind":"github","status":"Done","url":"https://example.invalid/42"})",
        "GitHub move body carries the url");
  check(wait_for([&] { return w->result_text() == "Moved to Done"; }), "GitHub move result");
  w->select_card(QStringLiteral("PVTI_42"));
  w->deadline_edit()->setText("2030-04-01");
  w->save_meta_button()->click();
  check(wait_for([&] { return fake.count("PATCH", "/ca/board/overlay") == 2; }), "GitHub overlay sent");
  check(body_of(fake, "/ca/board/overlay") ==
            R"({"assignees":[],"deadline":"2030-04-01","id":"PVTI_42","issue_number":42,"kind":"github"})",
        "GitHub overlay body carries the issue number");
  check(wait_for([&] { return w->result_text() == "Saved assignees and deadline"; }),
        "GitHub overlay saved");

  w->select_card(QStringLiteral("c1"));
  w->assignees_edit()->setText("claude, gemini");
  w->deadline_edit()->setText("2030-05-01");
  w->save_meta_button()->click();
  check(wait_for([&] { return fake.count("PATCH", "/ca/board/overlay") == 3; }), "overlay sent");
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
  // A branch GET still out when the link's 403 lands must not wipe the 403.
  check(wait_for([&] { return !w->refreshing(); }), "the overlay's refresh landed");
  fake.delay("GET /ca/branches?workspace=%2Fw", 300);
  const int branch_gets = fake.count("GET", "/ca/branches?workspace=%2Fw");
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/branches?workspace=%2Fw") >= branch_gets + 1; }),
        "slow branch GET out");
  w->link_button()->click();
  check(wait_for([&] { return w->branch_problem_text().contains("overseer role required"); }),
        "branch 403 shown");
  {
    QElapsedTimer settle;
    settle.start();
    while (settle.elapsed() < 600) QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  fake.delay("GET /ca/branches?workspace=%2Fw", 0);
  check(w->branch_problem_text().contains("overseer role required"),
        "the branch GET that was out does not wipe the 403");
  check(body_of(fake, "/ca/branches/issue") ==
            R"({"branch":"main","issue_number":12,"workspace":"/w"})",
        "link body");
  // Removing a link sends issue_number null; the reply is the new branch list.
  fake.reply("PATCH /ca/branches/issue", 200, kBranches);
  w->select_branch(QStringLiteral("agent/claude-42"));
  w->unlink_button()->click();
  check(wait_for([&] { return w->result_text() == "Removed the link of agent/claude-42"; }),
        "unlink result");
  check(body_of(fake, "/ca/branches/issue") ==
            R"({"branch":"agent/claude-42","issue_number":null,"workspace":"/w"})",
        "unlink body");
  check(w->branch_problem_text().isEmpty(), "branch banner cleared");
  // A link goes to the workspace the shown branches came from, not to text typed since.
  w->workspace_edit()->setText(QStringLiteral("/other"));
  w->select_branch(QStringLiteral("main"));
  w->issue_edit()->setText("5");
  const int patches = fake.count("PATCH", "/ca/branches/issue");
  w->link_button()->click();
  check(wait_for([&] { return fake.count("PATCH", "/ca/branches/issue") == patches + 1; }),
        "link sent");
  check(body_of(fake, "/ca/branches/issue") == R"({"branch":"main","issue_number":5,"workspace":"/w"})",
        "the link names the listed workspace");
  w->workspace_edit()->setText(QStringLiteral("/w"));

  // A stored deadline another client wrote with a time does not block an assignee change.
  {
    ProjectBoard timed;
    timed.owner = "o";
    BoardCard card;
    card.id = "timed";
    card.kind = "internal";
    card.title = "Timed";
    card.deadline = "2030-01-02T10:00:00Z";
    timed.columns = {{"Ready", {card}}};
    w->tabs()->setCurrentIndex(0);
    w->show_board(timed);
    w->select_card(QStringLiteral("timed"));
    w->assignees_edit()->setText(QStringLiteral("codex"));
    const int overlays = fake.count("PATCH", "/ca/board/overlay");
    w->save_meta_button()->click();
    check(wait_for([&] { return fake.count("PATCH", "/ca/board/overlay") == overlays + 1; }),
          "assignee-only save sent");
    check(body_of(fake, "/ca/board/overlay") ==
              R"({"assignees":["codex"],"deadline":"2030-01-02T10:00:00Z","id":"timed","issue_number":null,"kind":"internal"})",
          "the stored deadline goes back unchanged");
    check(wait_for([&] { return w->result_text() == "Saved assignees and deadline"; }),
          "timed save result");
  }

  // Two refreshes in a row: the second is not dropped, it runs when the first lands.
  // (Wait out the refresh the overlay save started, so the count below is exact.)
  check(wait_for([&] { return !w->refreshing(); }), "earlier refresh landed");
  const int before = fake.count("GET", "/ca/board?workspace=%2Fw");
  w->refresh();
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/board?workspace=%2Fw") == before + 2; }),
        "a refresh asked for during another one still runs");

  // A slow branch list for an older workspace must not land over the newer one.
  fake.reply("GET /ca/board?workspace=%2Fa", 200, kBoard);
  fake.reply("GET /ca/branches?workspace=%2Fa", 200, kBranchesA);
  fake.delay("GET /ca/branches?workspace=%2Fa", 400);
  w->set_workspace(QStringLiteral("/a"));
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/branches?workspace=%2Fa") == 1; }),
        "branches of /a asked for");
  check(wait_for([&] { return !w->refreshing(); }), "the /a board GET landed");
  const int w_branches = fake.count("GET", "/ca/branches?workspace=%2Fw");
  w->set_workspace(QStringLiteral("/w"));
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/branches?workspace=%2Fw") >= w_branches + 1; }),
        "branches of /w asked for");
  QElapsedTimer settle;
  settle.start();
  while (settle.elapsed() < 700) QApplication::processEvents(QEventLoop::AllEvents, 20);
  check(w->branch_table()->rowCount() == 2 && w->branch_table()->item(0, 0)->text() != "only-on-a",
        "the late /a branch list is dropped");

  // Overdue: one rule for the count and the card text; "DONE" counts as done in any case.
  ProjectBoard late;
  late.owner = "o";
  BoardCard old_card;
  old_card.id = "late";
  old_card.kind = "internal";
  old_card.title = "Late";
  old_card.deadline = "2000-01-01";
  late.columns = {{"DONE", {old_card}}, {"Ready", {old_card}}};
  late.columns[1].cards[0].id = "late2";
  w->show_board(late);
  check(w->stat_text(3) == "1", "one overdue card (not the DONE one)");
  check(!w->column_list(0)->item(0)->text().contains("overdue"), "no overdue mark in DONE");
  check(w->column_list(1)->item(0)->text().contains("(overdue)"), "overdue mark in Ready");
  late.columns[1].cards[0].deadline = "01/02/2000";  // free text from another client
  w->show_board(late);
  check(w->stat_text(3) == "0" && !w->column_list(1)->item(0)->text().contains("overdue"),
        "a deadline that is no date is never overdue");

  // Card text shows deadline_date(), and unsaved edits in the card detail survive filter
  // keystrokes and refreshes (React BoardTab keeps per-card drafts the same way).
  {
    ProjectBoard board;
    board.owner = "o";
    BoardCard first;
    first.id = "ed1";
    first.kind = "internal";
    first.title = "Editable";
    first.roster_assignees = {"claude"};
    first.deadline = "2030-1-5T10:00:00Z";
    BoardCard second = first;
    second.id = "ed2";
    second.title = "Other";
    second.roster_assignees = {"grok"};
    second.deadline = "Dec 1 2020";
    board.columns = {{"Ready", {first, second}}};
    w->card_filter()->clear();
    w->show_board(board);
    check(w->column_list(0)->item(0)->text().contains("due 2030-01-05") &&
              !w->column_list(0)->item(0)->text().contains("T10"),
          "card text shows the deadline's date: " + w->column_list(0)->item(0)->text().toStdString());
    check(w->column_list(0)->item(1)->text().contains("due Dec 1 2020"), "a free-text deadline as written");
    w->select_card(QStringLiteral("ed1"));
    check(w->assignees_edit()->text() == "claude" && w->deadline_edit()->text() == "2030-1-5T10:00:00Z",
          "the editors start from the card");
    w->assignees_edit()->setText(QStringLiteral("claude, gemini"));
    w->deadline_edit()->setText(QStringLiteral("2030-02-0"));
    for (const char* typed : {"e", "ed", "edi", ""}) w->card_filter()->setText(QString::fromLatin1(typed));
    check(w->assignees_edit()->text() == "claude, gemini" && w->deadline_edit()->text() == "2030-02-0",
          "filter keystrokes keep unsaved edits");
    w->show_board(board);  // a refresh with the same server data
    check(w->assignees_edit()->text() == "claude, gemini" && w->deadline_edit()->text() == "2030-02-0",
          "a refresh keeps unsaved edits");
    board.columns[0].cards[0].roster_assignees = {"codex"};  // another client changed the card
    w->show_board(board);
    check(w->assignees_edit()->text() == "claude, gemini", "unsaved edits win over a changed card");
    w->select_card(QStringLiteral("ed2"));
    check(w->assignees_edit()->text() == "grok" && w->deadline_edit()->text() == "Dec 1 2020",
          "another card shows its own values");
    w->select_card(QStringLiteral("ed1"));
    check(w->assignees_edit()->text() == "codex" && w->deadline_edit()->text() == "2030-1-5T10:00:00Z",
          "picking a card again shows the server's values");
    board.columns[0].cards[0].roster_assignees = {"codex", "kimi"};
    w->show_board(board);
    check(w->assignees_edit()->text() == "codex, kimi", "unedited editors follow the server");
  }

  // The workspace is kept in the settings store.
  {
    QTemporaryDir dir;
    const std::filesystem::path file = dir.filePath(QStringLiteral("settings.json")).toStdString();
    rp::dashboard::SettingsStore store(file);
    CaBoardWidget first;
    first.set_settings(&store);
    first.set_workspace(QStringLiteral(" /kept "));
    check(store.get_string(kWorkspaceKey, "") == "/kept", "workspace stored trimmed");
    rp::dashboard::SettingsStore reread(file);
    check(reread.load() && reread.get_string(kWorkspaceKey, "") == "/kept", "workspace saved to disk");
    CaBoardWidget second;
    second.set_settings(&reread);
    check(second.workspace_edit()->text() == "/kept", "workspace restored from the store");
  }

  if (g_failures == 0) {
    std::cout << "ca_board_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_board_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
