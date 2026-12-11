// Offscreen smoke test for the ca-journal screen. No server and no API client: replies are
// fed straight to the widget.

#include <QApplication>

#include <iostream>
#include <string>

#include "screens/ca_journal/ca_journal_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::agents;

journal::AuditEvent event(const std::string& id, const std::string& op, const std::string& status) {
  journal::AuditEvent e;
  e.id = id;
  e.operation = op;
  e.status = status;
  e.path = "/work/" + id + ".txt";
  e.root_path = "/work";
  e.observed_at = "2026-12-11T10:00:00.123Z";
  e.event_hash = "abcdef0123456789";
  return e;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  CaJournalScreen screen(nullptr);
  check(screen.descriptor().id == "ca-journal", "screen id is ca-journal");
  check(screen.descriptor().group == "Agents", "screen sits in the Agents group");
  screen.attach(rp::dashboard::ScreenContext{});
  screen.on_activated({"ca-journal", {{"all", "1"}}});

  CaJournalWidget* w = screen.journal_widget();
  w->resize(1000, 700);
  w->show();
  app.processEvents();
  check(w->show_all_check()->isChecked(), "all=1 shows every event");
  check(w->event_tree()->topLevelItemCount() == 0, "no events before a reply");
  check(!w->approve_button()->isEnabled() && !w->quarantine_button()->isEnabled(), "nothing to review");

  w->show_events({event("e1", "fs.write", "pending"), event("e2", "os_tool.proposed", "pending"),
                  event("e3", "budget.exceeded", "quarantined")});
  check(w->event_tree()->topLevelItemCount() == 3, "events listed");
  check(w->pending_label()->text() == "2 pending", "pending count");
  check(w->event_tree()->topLevelItem(0)->text(1) == "os_tool" &&
            w->event_tree()->topLevelItem(2)->text(1) == "budget",
        "categories");
  check(w->event_tree()->topLevelItem(0)->text(6) == "abcdef0123", "hash snippet");
  check(w->event_tree()->topLevelItem(0)->text(5) == "2026-12-11 10:00:00", "observed time");

  check(w->event_tree()->currentItem() == w->event_tree()->topLevelItem(0),
        "the first reviewable event is selected");
  w->event_tree()->setCurrentItem(w->event_tree()->topLevelItem(0));
  app.processEvents();
  check(w->approve_button()->isEnabled() && w->quarantine_button()->isEnabled(), "pending fs event reviewable");
  w->event_tree()->setCurrentItem(w->event_tree()->topLevelItem(1));
  app.processEvents();
  check(!w->approve_button()->isEnabled(), "proposed OS tool runs are not approved here");
  check(w->review_hint()->text().contains("tool approval dialog"), "hint points to the approval dialog");
  w->event_tree()->setCurrentItem(w->event_tree()->topLevelItem(2));
  app.processEvents();
  check(!w->quarantine_button()->isEnabled() && w->review_hint()->text() == "Already quarantined.",
        "reviewed events are final here");

  w->approve_selected();  // offline: a no-op
  check(w->event_tree()->topLevelItemCount() == 3, "offline review changes nothing");

  w->agent_edit()->setText("claude");
  w->entry_edit()->setPlainText("Learned the sync lock rule.");
  w->append_entry();  // offline: a no-op
  check(w->entry_edit()->toPlainText() == "Learned the sync lock rule.", "offline append keeps the entry");
  w->show_appended("/data/journals/claude/journal.md");
  check(w->appended_label()->text() == "Appended to /data/journals/claude/journal.md", "appended path shown");

  w->show_error("The audit chain is the overseer's record: this account may not read it.");
  check(w->status_strip()->text().contains("overseer"), "403 explained");

  const auto cmds = screen.commands();
  check(cmds.size() == 3 && cmds[1].id == "ca-journal.approve", "palette commands");

  if (g_failures == 0) {
    std::cout << "ca_journal_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_journal_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
