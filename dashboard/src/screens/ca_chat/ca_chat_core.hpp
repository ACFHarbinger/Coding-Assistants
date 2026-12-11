#pragma once

// Qt-free core of the "ca-chat" screen (lane S1): the Chat tab of the Tauri app's
// Chat & Memory view (src/components/panels/MessagerPanel.tsx and messager/utils.ts).
// Parses the replies of /ca/channels, /ca/channels/messages, /ca/messages,
// /ca/messages/read and /ca/agents, filters and dedupes a channel's posts as the React
// view did, and builds the bodies of the send, mark-read and channel calls.

#include <string>
#include <vector>

namespace rp::dashboard::agents::chat {

struct Channel {
  std::string id;
  std::string name;
  std::string topic;
  bool builtin = false;
  std::string created_at;
};

// One `messages` row (control/src/agents/store/messages.py). `recipients` is filled by
// unique_channel_posts from the copies of a team fan-out.
struct Message {
  std::string id;
  std::string from_agent;
  std::string to_agent;
  std::string workspace_path;
  std::string task_id;
  std::string kind;
  std::string status;
  std::string subject;
  std::string body;
  std::string created_at;
  std::string acked_at;
  std::vector<std::string> recipients;
  bool to_team = false;
};

struct ReadMarker {
  std::string agent_id;
  std::string scope;
  std::string last_read_at;
};

struct AgentEntry {
  std::string id;
  std::string display_name;
  bool team_member = false;
};

// The sender every dashboard post uses, as the React view did.
inline constexpr const char* kHumanAgent = "human";
// GET /ca/channels/messages caps `limit` at 200.
inline constexpr int kChannelMessageLimit = 200;

// Parsers return false (with `error`) when the body is not the expected JSON array.
bool parse_channels(const std::string& body, std::vector<Channel>& out, std::string* error = nullptr);
bool parse_messages(const std::string& body, std::vector<Message>& out, std::string* error = nullptr);
bool parse_read_markers(const std::string& body, std::vector<ReadMarker>& out,
                        std::string* error = nullptr);
bool parse_agents(const std::string& body, std::vector<AgentEntry>& out, std::string* error = nullptr);
// The `id` of a POSTed message or channel reply; empty when absent.
std::string reply_id(const std::string& body);

// The four built-in channels, shown until /ca/channels answers.
std::vector<Channel> default_channels();

std::string channel_scope(const std::string& channel_id);  // "channel:<id>"
bool belongs_to_channel(const Message& message, const std::string& channel_id);
// The thread root of a reply (`channel:<id>:thread:<root>:<uuid>`), else "".
std::string thread_root_id(const Message& message, const std::string& channel_id);
// Team fan-out copies of one post collapse into one, keeping every recipient.
std::vector<Message> unique_channel_posts(const std::vector<Message>& messages,
                                          const std::string& channel_id);

// What the message list shows: the channel's own rows plus, in #general only, older posts
// with no channel subject (from GET /ca/messages); cancelled rows dropped; `search`
// (case-insensitive) on body or subject; deduped; sorted by created_at, ties kept in order.
std::vector<Message> visible_messages(const std::vector<Message>& channel_rows,
                                      const std::vector<Message>& all_rows,
                                      const std::string& channel_id, const std::string& search,
                                      bool newest_first);

// Posts by anyone but `human` newer than `watermark` (the human's read marker).
int unread_count(const std::vector<Message>& rows, const std::string& channel_id,
                 const std::string& watermark);
std::string latest_created_at(const std::vector<Message>& rows);
// The human's last_read_at in `markers`, else "".
std::string human_watermark(const std::vector<ReadMarker>& markers);
// Agents (not the author) whose marker is at or past the message.
std::vector<std::string> readers_of(const Message& message, const std::vector<ReadMarker>& markers);

// Recipients offered by the composer: "team", then team members other than human/system.
std::vector<std::string> recipient_choices(const std::vector<AgentEntry>& agents);

// Request paths (query values percent-encoded).
std::string channel_messages_path(const std::string& channel_id, int limit = kChannelMessageLimit);
std::string read_markers_path(const std::string& channel_id);
std::string delete_channel_path(const std::string& channel_id);

// Request bodies (compact JSON). `uuid` makes the subject unique per post, as in React.
std::string send_body(const std::string& channel_id, const std::string& text,
                      const std::string& recipient, const std::string& reply_root,
                      const std::string& uuid);
std::string mark_read_body(const std::string& channel_id);
std::string create_channel_body(const std::string& name);

// Display helpers.
std::string short_time(const std::string& rfc3339);  // "2026-12-11 12:00"
std::string recipients_label(const Message& message);  // "to team", "to claude, grok"
std::string channel_label(const Channel& channel, int unread);  // "#general  (3)"

}  // namespace rp::dashboard::agents::chat
