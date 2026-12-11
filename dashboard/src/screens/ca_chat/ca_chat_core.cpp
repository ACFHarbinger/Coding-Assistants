#include "ca_chat_core.hpp"

#include <algorithm>
#include <cctype>
#include <map>

#include "core/json/json_util.hpp"

namespace rp::dashboard::agents::chat {

namespace ju = rp::dashboard::json_util;

namespace {

std::string field(const ju::JsonValue& object, const char* key) {
  const ju::JsonValue* value = object.find(key);
  return value && value->is_string() ? value->as_string() : std::string();
}

bool flag(const ju::JsonValue& object, const char* key) {
  const ju::JsonValue* value = object.find(key);
  return value && value->is_bool() && value->as_bool();
}

// Parses `body` as a JSON array and calls `each` for every object in it.
template <typename Fn>
bool parse_array(const std::string& body, std::string* error, Fn each) {
  ju::JsonValue root;
  std::string parse_error;
  if (!ju::json_parse(body, root, &parse_error)) {
    if (error) *error = "reply is not JSON: " + parse_error;
    return false;
  }
  const ju::JsonArray* items = root.as_array();
  if (!items) {
    if (error) *error = "reply is not a JSON array";
    return false;
  }
  for (const ju::JsonValue& item : *items) {
    if (item.is_object()) each(item);
  }
  return true;
}

std::string lower(std::string text) {
  for (char& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return text;
}

bool starts_with(const std::string& text, const std::string& prefix) {
  return text.size() >= prefix.size() && text.compare(0, prefix.size(), prefix) == 0;
}

std::vector<std::string> split_recipients(const std::string& to) {
  std::vector<std::string> out;
  if (to.empty() || to == "team") return out;
  size_t pos = 0;
  while (pos <= to.size()) {
    size_t comma = to.find(',', pos);
    if (comma == std::string::npos) comma = to.size();
    std::string part = to.substr(pos, comma - pos);
    const size_t first = part.find_first_not_of(" \t");
    const size_t last = part.find_last_not_of(" \t");
    if (first != std::string::npos) out.push_back(part.substr(first, last - first + 1));
    pos = comma + 1;
  }
  return out;
}

// messager/utils.ts channelDedupeKey: the subject when it is unique to one post, else
// author + body + created_at to the second.
std::string dedupe_key(const Message& message, const std::string& channel_id) {
  const std::string prefix = channel_scope(channel_id);
  if (starts_with(message.subject, prefix + ":") && message.subject.size() > prefix.size() + 1) {
    return message.subject;
  }
  return message.from_agent + "|" + message.body + "|" + message.created_at.substr(0, 19);
}

std::string json_text(const std::string& text) { return ju::json_stringify(ju::JsonValue(text)); }

}  // namespace

bool parse_channels(const std::string& body, std::vector<Channel>& out, std::string* error) {
  out.clear();
  return parse_array(body, error, [&](const ju::JsonValue& item) {
    Channel channel;
    channel.id = field(item, "id");
    channel.name = field(item, "name");
    channel.topic = field(item, "topic");
    channel.builtin = flag(item, "builtin");
    channel.created_at = field(item, "created_at");
    if (!channel.id.empty()) out.push_back(std::move(channel));
  });
}

bool parse_messages(const std::string& body, std::vector<Message>& out, std::string* error) {
  out.clear();
  return parse_array(body, error, [&](const ju::JsonValue& item) {
    Message message;
    message.id = field(item, "id");
    message.from_agent = field(item, "from_agent");
    message.to_agent = field(item, "to_agent");
    message.workspace_path = field(item, "workspace_path");
    message.task_id = field(item, "task_id");
    message.kind = field(item, "kind");
    message.status = field(item, "status");
    message.subject = field(item, "subject");
    message.body = field(item, "body");
    message.created_at = field(item, "created_at");
    message.acked_at = field(item, "acked_at");
    if (!message.id.empty()) out.push_back(std::move(message));
  });
}

bool parse_read_markers(const std::string& body, std::vector<ReadMarker>& out, std::string* error) {
  out.clear();
  return parse_array(body, error, [&](const ju::JsonValue& item) {
    out.push_back({field(item, "agent_id"), field(item, "scope"), field(item, "last_read_at")});
  });
}

bool parse_agents(const std::string& body, std::vector<AgentEntry>& out, std::string* error) {
  out.clear();
  return parse_array(body, error, [&](const ju::JsonValue& item) {
    AgentEntry agent{field(item, "id"), field(item, "display_name"), flag(item, "team_member")};
    if (!agent.id.empty()) out.push_back(std::move(agent));
  });
}

std::string reply_id(const std::string& body) {
  ju::JsonValue root;
  if (!ju::json_parse(body, root) || !root.is_object()) return {};
  return field(root, "id");
}

std::vector<Channel> default_channels() {
  return {
      {"general", "#general", "Team-wide coordination and announcement hub", true, ""},
      {"team-coordination", "#team-coordination", "Inter-agent task claims, handoffs, and bus updates",
       true, ""},
      {"agent-memory", "#agent-memory", "Shared memory insights, context tags, and audit events", true,
       ""},
      {"wakes-alerts", "#wakes-alerts", "System wake requests and human approval gates", true, ""},
  };
}

std::string channel_scope(const std::string& channel_id) { return "channel:" + channel_id; }

bool belongs_to_channel(const Message& message, const std::string& channel_id) {
  if (message.status == "cancelled") return false;
  if (channel_id == "general" && !starts_with(message.subject, "channel:")) return true;
  const std::string scope = channel_scope(channel_id);
  return message.subject == scope || starts_with(message.subject, scope + ":");
}

std::string thread_root_id(const Message& message, const std::string& channel_id) {
  const std::string prefix = channel_scope(channel_id) + ":thread:";
  if (!starts_with(message.subject, prefix)) return {};
  const std::string rest = message.subject.substr(prefix.size());
  return rest.substr(0, rest.find(':'));
}

std::vector<Message> unique_channel_posts(const std::vector<Message>& messages,
                                          const std::string& channel_id) {
  std::vector<Message> posts;
  std::map<std::string, size_t> by_key;
  for (const Message& message : messages) {
    if (!belongs_to_channel(message, channel_id)) continue;
    const std::string key = dedupe_key(message, channel_id);
    if (auto it = by_key.find(key); it != by_key.end()) {
      Message& existing = posts[it->second];
      if (message.to_agent == "team") {
        existing.to_team = true;
      } else {
        for (const std::string& r : split_recipients(message.to_agent)) {
          if (std::find(existing.recipients.begin(), existing.recipients.end(), r) ==
              existing.recipients.end()) {
            existing.recipients.push_back(r);
          }
        }
      }
      continue;
    }
    Message post = message;
    post.to_team = message.to_agent == "team";
    post.recipients = split_recipients(message.to_agent);
    by_key.emplace(key, posts.size());
    posts.push_back(std::move(post));
  }
  return posts;
}

std::vector<Message> visible_messages(const std::vector<Message>& channel_rows,
                                      const std::vector<Message>& all_rows,
                                      const std::string& channel_id, const std::string& search,
                                      bool newest_first) {
  std::vector<Message> pool = channel_rows;
  if (channel_id == "general") {
    for (const Message& message : all_rows) {
      if (!starts_with(message.subject, "channel:")) pool.push_back(message);
    }
  }
  const std::string needle = lower(search);
  std::vector<Message> matches;
  for (const Message& message : pool) {
    if (!needle.empty() && lower(message.body).find(needle) == std::string::npos &&
        lower(message.subject).find(needle) == std::string::npos) {
      continue;
    }
    matches.push_back(message);
  }
  std::vector<Message> posts = unique_channel_posts(matches, channel_id);
  std::stable_sort(posts.begin(), posts.end(), [newest_first](const Message& a, const Message& b) {
    return newest_first ? a.created_at > b.created_at : a.created_at < b.created_at;
  });
  return posts;
}

int unread_count(const std::vector<Message>& rows, const std::string& channel_id,
                 const std::string& watermark) {
  int count = 0;
  for (const Message& post : unique_channel_posts(rows, channel_id)) {
    if (post.from_agent != kHumanAgent && post.created_at > watermark) ++count;
  }
  return count;
}

std::string latest_created_at(const std::vector<Message>& rows) {
  std::string latest;
  for (const Message& message : rows) latest = std::max(latest, message.created_at);
  return latest;
}

std::string human_watermark(const std::vector<ReadMarker>& markers) {
  for (const ReadMarker& marker : markers) {
    if (marker.agent_id == kHumanAgent) return marker.last_read_at;
  }
  return {};
}

std::vector<std::string> readers_of(const Message& message, const std::vector<ReadMarker>& markers) {
  std::vector<std::string> readers;
  for (const ReadMarker& marker : markers) {
    if (marker.agent_id != message.from_agent && marker.last_read_at >= message.created_at) {
      readers.push_back(marker.agent_id);
    }
  }
  return readers;
}

std::vector<std::string> recipient_choices(const std::vector<AgentEntry>& agents) {
  std::vector<std::string> out{"team"};
  for (const AgentEntry& agent : agents) {
    if (agent.team_member && agent.id != kHumanAgent && agent.id != "system") out.push_back(agent.id);
  }
  return out;
}

std::string channel_messages_path(const std::string& channel_id, int limit) {
  return "/ca/channels/messages?channel=" + ju::url_encode(channel_id) +
         "&limit=" + std::to_string(limit);
}

std::string read_markers_path(const std::string& channel_id) {
  return "/ca/messages/read?scope=" + ju::url_encode(channel_scope(channel_id));
}

std::string delete_channel_path(const std::string& channel_id) {
  return "/ca/channels?id=" + ju::url_encode(channel_id);
}

std::string send_body(const std::string& channel_id, const std::string& text,
                      const std::string& recipient, const std::string& reply_root,
                      const std::string& uuid) {
  std::string subject = channel_scope(channel_id) + ":";
  if (!reply_root.empty()) subject += "thread:" + reply_root + ":";
  subject += uuid;
  ju::JsonObject body;
  body["from"] = kHumanAgent;
  body["to"] = recipient.empty() ? std::string("team") : recipient;
  body["kind"] = "message";
  body["subject"] = subject;
  body["body"] = text;
  return ju::json_stringify(ju::JsonValue(std::move(body)));
}

std::string mark_read_body(const std::string& channel_id) {
  return "{\"agent\":" + json_text(kHumanAgent) + ",\"scope\":" + json_text(channel_scope(channel_id)) +
         "}";
}

std::string create_channel_body(const std::string& name) {
  return "{\"name\":" + json_text(name) + ",\"topic\":null}";
}

std::string short_time(const std::string& rfc3339) {
  if (rfc3339.size() < 16) return rfc3339;
  std::string out = rfc3339.substr(0, 16);
  if (out[10] == 'T') out[10] = ' ';
  return out;
}

std::string recipients_label(const Message& message) {
  if (message.to_team || message.recipients.empty()) {
    return message.to_agent.empty() || message.to_team ? "to team" : "to " + message.to_agent;
  }
  std::string out = "to ";
  for (size_t i = 0; i < message.recipients.size(); ++i) {
    if (i) out += ", ";
    out += message.recipients[i];
  }
  return out;
}

std::string channel_label(const Channel& channel, int unread) {
  std::string label = channel.name.empty() ? "#" + channel.id : channel.name;
  if (unread > 0) label += "  (" + std::to_string(unread) + ")";
  return label;
}

}  // namespace rp::dashboard::agents::chat
