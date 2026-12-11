#include "ca_channels_core.hpp"

#include <algorithm>

#include "core/json/json_util.hpp"
#include "screens/ca_tasks/ca_reply.hpp"

namespace rp::dashboard::ca_channels {

using json_util::JsonObject;
using json_util::JsonValue;
using namespace rp::dashboard::ca_screens;

namespace {

bool parse_root(const std::string& body, JsonValue& out, std::string* error) {
  std::string why;
  if (!json_util::json_parse(body, out, &why)) {
    if (error) *error = "reply is not JSON: " + why;
    return false;
  }
  return true;
}

bool channel_of(const JsonValue& v, Channel& c) {
  if (!v.is_object()) return false;
  c = Channel{str_field(v, "id"), str_field(v, "name"), str_field(v, "topic"),
              bool_field(v, "builtin"), str_field(v, "created_at")};
  return !c.id.empty();
}

}  // namespace

bool parse_channels(const std::string& body, std::vector<Channel>& out, std::string* error) {
  out.clear();
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a list of channels";
    return false;
  }
  for (const auto& item : *root.as_array()) {
    Channel c;
    if (channel_of(item, c)) out.push_back(std::move(c));
  }
  return true;
}

bool parse_channel(const std::string& body, Channel& out, std::string* error) {
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!channel_of(root, out)) {
    if (error) *error = "reply is not a channel";
    return false;
  }
  return true;
}

bool parse_messages(const std::string& body, std::vector<ChannelMessage>& out, std::string* error) {
  out.clear();
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a list of messages";
    return false;
  }
  for (const auto& m : *root.as_array()) {
    if (!m.is_object()) continue;
    out.push_back({str_field(m, "id"), str_field(m, "from_agent"), str_field(m, "to_agent"),
                   str_field(m, "kind"), str_field(m, "status"), str_field(m, "subject"),
                   str_field(m, "body"), str_field(m, "created_at"), str_field(m, "task_id")});
  }
  std::stable_sort(out.begin(), out.end(), [](const ChannelMessage& a, const ChannelMessage& b) {
    return a.created_at < b.created_at;
  });
  return true;
}

std::optional<std::string> thread_root(const ChannelMessage& message, const std::string& channel_id) {
  const std::string prefix = "channel:" + channel_id + ":thread:";
  if (message.subject.rfind(prefix, 0) != 0) return std::nullopt;
  const std::string rest = message.subject.substr(prefix.size());
  const auto colon = rest.find(':');
  const std::string root = rest.substr(0, colon);
  if (root.empty()) return std::nullopt;
  return root;
}

std::string message_header(const ChannelMessage& message) {
  std::string out = message.from_agent + " -> " + message.to_agent;
  if (!message.kind.empty() && message.kind != "message") out += " (" + message.kind + ")";
  return out;
}

std::string messages_path(const std::string& channel_id, int limit) {
  return "/ca/channels/messages?channel=" + query_value(channel_id) +
         "&limit=" + std::to_string(std::clamp(limit, 1, 200));
}

std::string delete_path(const std::string& channel_id) {
  return "/ca/channels?id=" + query_value(channel_id);
}

std::string create_body(const std::string& name, const std::string& topic) {
  const auto b = topic.find_first_not_of(" \t\r\n");
  return json_util::json_stringify(
      JsonValue(JsonObject{{"name", name},
                           {"topic", b == std::string::npos ? JsonValue(nullptr) : JsonValue(topic)}}));
}

}  // namespace rp::dashboard::ca_channels
