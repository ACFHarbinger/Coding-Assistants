#pragma once

// Qt-free core of the "ca-channels" screen (plan §5, lane S2; React Orchestrate ->
// Channels, for the hub's chat channels). Reads GET /ca/channels and
// GET /ca/channels/messages?channel=&limit=, and builds POST /ca/channels and
// DELETE /ca/channels?id=. All four routes are ANY. Built-in channels cannot be deleted
// (control/src/agents/store/channels.py).

#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::ca_channels {

inline constexpr const char* kScreenId = "ca-channels";
inline constexpr int kDefaultLimit = 100;  // the route's default; it clamps to 1..200

struct Channel {
  std::string id;    // slug, e.g. "design-review"
  std::string name;  // "#design-review"
  std::string topic;
  bool builtin = false;
  std::string created_at;
};

struct ChannelMessage {
  std::string id;
  std::string from_agent;
  std::string to_agent;
  std::string kind;
  std::string status;
  std::string subject;
  std::string body;
  std::string created_at;
  std::string task_id;
};

bool parse_channels(const std::string& body, std::vector<Channel>& out, std::string* error = nullptr);
bool parse_channel(const std::string& body, Channel& out, std::string* error = nullptr);
// Messages oldest first (the route answers newest first).
bool parse_messages(const std::string& body, std::vector<ChannelMessage>& out,
                    std::string* error = nullptr);

// For a reply posted in a thread ("channel:<id>:thread:<root>:..."), the root message id.
std::optional<std::string> thread_root(const ChannelMessage& message, const std::string& channel_id);
// "claude -> gemini" plus " (handoff)" for a kind other than message.
std::string message_header(const ChannelMessage& message);

std::string messages_path(const std::string& channel_id, int limit = kDefaultLimit);
std::string delete_path(const std::string& channel_id);
std::string create_body(const std::string& name, const std::string& topic);

}  // namespace rp::dashboard::ca_channels
