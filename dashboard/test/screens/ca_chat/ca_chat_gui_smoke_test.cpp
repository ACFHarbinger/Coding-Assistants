// Offscreen smoke test for the ca-chat screen. No server and no API client: replies are
// fed straight to the widget, and every action that would send a request is a no-op.

#include <QApplication>

#include <iostream>
#include <string>

#include "screens/ca_chat/ca_chat_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using rp::dashboard::agents::chat::Message;

Message post(const std::string& id, const std::string& from, const std::string& subject, const std::string& body,
             const std::string& at, const std::string& to = "team") {
  Message m;
  m.id = id;
  m.from_agent = from;
  m.to_agent = to;
  m.subject = subject;
  m.body = body;
  m.created_at = at;
  m.status = "pending";
  return m;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::agents;

  CaChatScreen screen(nullptr);
  check(screen.descriptor().id == "ca-chat", "screen id is ca-chat");
  check(screen.descriptor().group == "Agents", "screen sits in the Agents group");
  screen.attach(rp::dashboard::ScreenContext{});  // no API client: refresh is a no-op
  screen.on_activated({"ca-chat", {}});

  CaChatWidget* w = screen.chat_widget();
  w->resize(1000, 700);
  w->show();
  app.processEvents();
  check(w->channel_list()->count() == 4, "built-in channels shown before any reply");
  check(w->active_channel() == "general" && w->channel_title()->text() == "#general", "#general first");
  check(w->message_list()->count() == 1 && !(w->message_list()->item(0)->flags() & Qt::ItemIsSelectable),
        "empty channel shows a hint row");
  check(!w->delete_channel_button()->isEnabled(), "built-in channel cannot be deleted");

  w->show_channels({{"general", "#general", "Team-wide", true, "t"}, {"design", "#design", "Look and feel", false, "t"}});
  check(w->channel_list()->count() == 2, "channels from the reply");

  w->show_channel_messages("design", {post("1", "claude", "channel:design:u1", "Palette draft is up", "2026-12-11T10:00:00Z"),
                                      post("2", "human", "channel:design:thread:1:u2", "Looks good", "2026-12-11T10:05:00Z"),
                                      post("3", "grok", "channel:design:u3", "Icons next", "2026-12-11T10:06:00Z")});
  check(w->unread_for("design") == 2, "two unread posts in #design before any marker");
  check(w->channel_list()->item(1)->text() == "#design  (2)", "unread badge in the channel list");
  w->show_read_markers("design", {{"human", "channel:design", "2026-12-11T10:05:00Z"}});
  check(w->unread_for("design") == 1, "the human's marker clears older posts");

  w->select_channel("design");
  app.processEvents();
  check(w->active_channel() == "design" && w->channel_title()->text() == "#design", "channel selected");
  check(w->message_list()->count() == 3, "three posts listed");
  check(w->message_list()->item(0)->text().startsWith("grok"), "newest first by default");
  check(w->message_list()->item(1)->text().contains("reply to 1"), "thread replies say so");

  w->sort_box()->setCurrentIndex(1);
  app.processEvents();
  check(w->message_list()->item(0)->text().startsWith("claude"), "oldest first after the toggle");

  w->search_edit()->setText("icons");
  app.processEvents();
  check(w->message_list()->count() == 1 && w->message_list()->item(0)->text().contains("Icons next"),
        "search filters the channel");
  w->search_edit()->clear();
  app.processEvents();

  w->message_list()->setCurrentRow(0);
  app.processEvents();
  check(w->reply_button()->isEnabled(), "reply enabled once a post is selected");
  w->reply_button()->click();
  check(w->reply_banner()->text().startsWith("Replying to claude"), "reply banner names the author");

  w->show_agents({{"human", "Human", true}, {"claude", "Claude", true}, {"gemini", "Gemini", false}});
  check(w->recipient_box()->count() == 2 && w->recipient_box()->itemText(1) == "claude", "recipients");

  w->composer()->setPlainText("hello");
  w->send_message();  // offline: nothing sent, composer kept
  check(w->composer()->toPlainText() == "hello", "offline send keeps the draft");

  w->show_error("Channels: connection refused");
  check(w->status_strip()->text().contains("connection refused"), "errors reach the status strip");

  const auto cmds = screen.commands();
  check(cmds.size() == 2 && cmds[0].id == "ca-chat.refresh", "palette commands");
  check(!screen.shortcuts().empty(), "shortcut hints");
  screen.on_deactivated();

  if (g_failures == 0) {
    std::cout << "ca_chat_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_chat_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
