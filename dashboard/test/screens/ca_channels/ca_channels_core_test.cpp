// ca-channels core: the Rust-recorded channel list, channel and channel messages
// (fixtures/golden/store_memory), thread replies, paths and the create body.

#include <iostream>
#include <string>

#include "screens/ca_channels/ca_channels_core.hpp"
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

std::string golden(const std::string& command, size_t index) {
  return rp::dashboard::test::golden_output("store_memory", command, index);
}

}  // namespace

int main() {
  using namespace rp::dashboard::ca_channels;
  std::string error;

  std::vector<Channel> channels;
  check(parse_channels(golden("hub_list_channels", 0), channels, &error), "channels parse: " + error);
  check(channels.size() >= 4, "the four built-ins at least");
  bool all_builtin = !channels.empty();
  for (size_t i = 0; i < 4 && i < channels.size(); ++i) all_builtin = all_builtin && channels[i].builtin;
  check(all_builtin, "built-ins first");
  check(!channels.empty() && channels[0].name == "#" + channels[0].id, "name is #id");

  Channel created;
  check(parse_channel(golden("hub_create_channel", 0), created, &error), "created channel parses");
  check(created.id == "ops-room" && created.name == "#ops-room" && created.topic == "Incidents" &&
            !created.builtin,
        "created channel fields");
  check(!parse_channel(golden("hub_create_channel", 2), created), "an error object is not a channel");

  std::vector<ChannelMessage> messages;
  check(parse_messages(golden("hub_list_channel_messages", 0), messages, &error), "messages parse");
  check(messages.size() >= 2, "general has posts");
  bool sorted = true;
  for (size_t i = 1; i < messages.size(); ++i) sorted = sorted && messages[i - 1].created_at <= messages[i].created_at;
  check(sorted, "oldest first");
  check(parse_messages(golden("hub_list_channel_messages", 3), messages) && messages.empty(), "no posts");

  ChannelMessage reply;
  reply.subject = "channel:general:thread:abc-123:0f0f";
  check(thread_root(reply, "general").value_or("") == "abc-123", "thread root");
  reply.subject = "channel:general:0f0f";
  check(!thread_root(reply, "general"), "a plain post is not a reply");
  reply.subject = "channel:general-2:thread:x:y";
  check(!thread_root(reply, "general"), "another channel's thread");
  reply.from_agent = "claude";
  reply.to_agent = "gemini";
  reply.kind = "message";
  check(message_header(reply) == "claude -> gemini", "header");
  reply.kind = "handoff";
  check(message_header(reply) == "claude -> gemini (handoff)", "header with kind");

  check(messages_path("design review") == "/ca/channels/messages?channel=design%20review&limit=100",
        "messages path");
  check(messages_path("g", 999) == "/ca/channels/messages?channel=g&limit=200", "limit clamped");
  check(delete_path("#Design Review") == "/ca/channels?id=%23Design%20Review", "delete path");
  check(create_body("Ops Room", "  ") == R"({"name":"Ops Room","topic":null})", "blank topic is null");
  check(create_body("Ops", "Incidents") == R"({"name":"Ops","topic":"Incidents"})", "create body");

  if (g_failures == 0) {
    std::cout << "ca_channels_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "ca_channels_core_tests: " << g_failures << " of " << g_checks << " failed\n";
  return 1;
}
