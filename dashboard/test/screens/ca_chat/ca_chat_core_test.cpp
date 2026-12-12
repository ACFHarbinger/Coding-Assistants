// Qt-free tests for the ca-chat core: parsing, the React view's channel filtering and
// dedupe (messager/utils.ts), unread counts, and the request bodies and paths.

#include <iostream>
#include <string>

#include "screens/ca_chat/ca_chat_core.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::agents::chat;

Message msg(const std::string& id, const std::string& from, const std::string& to, const std::string& subject,
            const std::string& body, const std::string& at, const std::string& status = "pending") {
  Message m;
  m.id = id;
  m.from_agent = from;
  m.to_agent = to;
  m.subject = subject;
  m.body = body;
  m.created_at = at;
  m.status = status;
  return m;
}

void test_parsing() {
  std::vector<Channel> channels;
  check(parse_channels(R"([{"id":"general","name":"#general","topic":"Team","builtin":true,"created_at":"t"},
                          {"id":"x","name":"#x","topic":null,"builtin":false,"created_at":"t2"}])",
                       channels),
        "channels parse");
  check(channels.size() == 2 && channels[0].builtin && !channels[1].builtin && channels[1].topic.empty(),
        "channel fields and null topic");
  std::string error;
  check(!parse_channels("{\"error\":\"x\"}", channels, &error) && !error.empty(), "an object is not a list");
  check(!parse_channels("not json", channels, &error), "garbage is refused");

  std::vector<Message> rows;
  check(parse_messages(R"([{"id":"m1","from_agent":"claude","to_agent":"team","workspace_path":null,
      "task_id":null,"kind":"message","status":"pending","subject":"channel:general:u1","body":"hi",
      "created_at":"2026-12-11T10:00:00.000Z","acked_at":null}])",
                       rows),
        "messages parse");
  check(rows.size() == 1 && rows[0].from_agent == "claude" && rows[0].workspace_path.empty() &&
            rows[0].subject == "channel:general:u1",
        "message fields");

  std::vector<ReadMarker> markers;
  check(parse_read_markers(R"([{"agent_id":"human","scope":"channel:general","last_read_at":"t5"}])", markers),
        "markers parse");
  check(human_watermark(markers) == "t5", "human watermark");
  check(human_watermark({}) == "", "no marker, no watermark");

  std::vector<AgentEntry> agents;
  check(parse_agents(R"([{"id":"human","display_name":"Human","team_member":true},
                        {"id":"claude","display_name":"Claude","team_member":true},
                        {"id":"system","display_name":"System","team_member":true},
                        {"id":"grok","display_name":"Grok","team_member":false}])",
                     agents),
        "agents parse");
  const auto choices = recipient_choices(agents);
  check(choices.size() == 2 && choices[0] == "team" && choices[1] == "claude",
        "recipients: team then members other than human/system");
  check(reply_id(R"({"id":"abc","x":1})") == "abc" && reply_id("[]").empty(), "reply id");
}

void test_channel_membership() {
  check(belongs_to_channel(msg("1", "a", "b", "channel:general", "x", "t"), "general"), "exact subject");
  check(belongs_to_channel(msg("1", "a", "b", "channel:dev:u", "x", "t"), "dev"), "post subject");
  check(!belongs_to_channel(msg("1", "a", "b", "channel:dev-ops:u", "x", "t"), "dev"), "prefix is not a match");
  check(belongs_to_channel(msg("1", "a", "b", "", "x", "t"), "general"), "legacy post lands in #general");
  check(!belongs_to_channel(msg("1", "a", "b", "", "x", "t"), "dev"), "legacy post only in #general");
  check(!belongs_to_channel(msg("1", "a", "b", "channel:dev:u", "x", "t", "cancelled"), "dev"),
        "cancelled rows are hidden");
  check(thread_root_id(msg("1", "a", "b", "channel:dev:thread:root1:u9", "x", "t"), "dev") == "root1",
        "thread root");
  check(thread_root_id(msg("1", "a", "b", "channel:dev:u9", "x", "t"), "dev").empty(), "not a reply");
}

void test_dedupe_and_order() {
  // A team send fans out into one row per member with the same subject.
  std::vector<Message> rows = {
      msg("1", "human", "claude", "channel:dev:u1", "hello", "2026-12-11T10:00:00Z"),
      msg("2", "human", "grok", "channel:dev:u1", "hello", "2026-12-11T10:00:00Z"),
      msg("3", "claude", "team", "channel:dev:u2", "ack", "2026-12-11T10:01:00Z"),
      msg("4", "claude", "team", "channel:dev:u2", "ack", "2026-12-11T10:01:00Z"),
  };
  const auto posts = unique_channel_posts(rows, "dev");
  check(posts.size() == 2, "fan-out copies collapse");
  check(posts[0].recipients.size() == 2 && recipients_label(posts[0]) == "to claude, grok",
        "recipients gathered from the copies");
  check(posts[1].to_team && recipients_label(posts[1]) == "to team", "team post");

  const auto newest = visible_messages(rows, {}, "dev", "", true);
  check(newest.size() == 2 && newest[0].id == "3", "newest first");
  const auto oldest = visible_messages(rows, {}, "dev", "", false);
  check(oldest[0].id == "1", "oldest first");
  check(visible_messages(rows, {}, "dev", "HELLO", true).size() == 1, "search is case-insensitive");
  check(visible_messages(rows, {}, "dev", "nothing", true).empty(), "search with no match");

  const std::vector<Message> all = {msg("9", "grok", "human", "", "legacy note", "2026-12-10T09:00:00Z"),
                                    msg("8", "grok", "human", "channel:dev:u7", "elsewhere", "t")};
  const auto general = visible_messages({}, all, "general", "", true);
  check(general.size() == 1 && general[0].id == "9", "#general adds legacy posts only");
  check(visible_messages({}, all, "dev", "", true).empty(), "other channels ignore the all-messages list");
}

void test_unread_and_readers() {
  std::vector<Message> rows = {
      msg("1", "claude", "team", "channel:dev:u1", "a", "2026-12-11T10:00:00Z"),
      msg("2", "human", "team", "channel:dev:u2", "b", "2026-12-11T10:05:00Z"),
      msg("3", "grok", "team", "channel:dev:u3", "c", "2026-12-11T10:06:00Z"),
  };
  check(unread_count(rows, "dev", "") == 2, "everything not from human is unread with no marker");
  check(unread_count(rows, "dev", "2026-12-11T10:00:00Z") == 1, "the marker hides older posts");
  check(unread_count(rows, "dev", "2026-12-11T11:00:00Z") == 0, "all read");
  check(latest_created_at(rows) == "2026-12-11T10:06:00Z", "latest");
  const std::vector<ReadMarker> markers = {{"grok", "channel:dev", "2026-12-11T10:06:00Z"},
                                           {"claude", "channel:dev", "2026-12-11T10:00:00Z"}};
  const auto readers = readers_of(rows[1], markers);
  check(readers.size() == 1 && readers[0] == "grok", "readers are agents past the post");
  check(readers_of(rows[2], markers).empty(), "the author is not its own reader");
}

void test_requests() {
  check(send_body("dev", "hi \"there\"", "team", "", "u-1") ==
            R"({"body":"hi \"there\"","from":"human","kind":"message","subject":"channel:dev:u-1","to":"team"})",
        "send body");
  check(send_body("dev", "re", "claude", "root", "u-2") ==
            R"({"body":"re","from":"human","kind":"message","subject":"channel:dev:thread:root:u-2","to":"claude"})",
        "reply body");
  check(send_body("dev", "x", "", "", "u").find(R"("to":"team")") != std::string::npos, "empty recipient is team");
  check(mark_read_body("dev") == R"({"agent":"human","scope":"channel:dev"})", "mark read body");
  check(create_channel_body("Design Review") == R"({"name":"Design Review","topic":null})", "create body");
  check(channel_messages_path("a b") == "/ca/channels/messages?channel=a%20b&limit=200", "messages path");
  check(read_markers_path("dev") == "/ca/messages/read?scope=channel%3Adev", "markers path");
  check(delete_channel_path("x/y") == "/ca/channels?id=x%2Fy", "delete path");
}

void test_display() {
  check(short_time("2026-12-11T10:06:00.123Z") == "2026-12-11 10:06", "short time");
  check(short_time("bad") == "bad", "short time keeps odd values");
  check(channel_label({"dev", "#dev", "", false, ""}, 3) == "#dev  (3)", "unread badge");
  check(channel_label({"dev", "", "", false, ""}, 0) == "#dev", "name falls back to the id");
  check(default_channels().size() == 4 && default_channels()[0].id == "general", "built-in channels");
}

}  // namespace

int main() {
  test_parsing();
  test_channel_membership();
  test_dedupe_and_order();
  test_unread_and_readers();
  test_requests();
  test_display();
  if (g_failures == 0) {
    std::cout << "ca_chat_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_chat_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
