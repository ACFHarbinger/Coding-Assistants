#include "screens/ca_orchestrate/ca_orchestrate_remote.hpp"

#include <stdexcept>

#include "core/json/json_util.hpp"

namespace rp::dashboard::ca_orchestrate {

namespace ov = ca_overview_ops;
using json_util::JsonObject;
using json_util::JsonValue;

namespace {

std::string stringify(JsonObject object) { return json_util::json_stringify(JsonValue(std::move(object))); }

std::optional<int64_t> opt_int(const JsonValue& obj, const std::string& key) {
  if (const auto n = ov::opt_num_at(obj, key)) return static_cast<int64_t>(*n);
  return std::nullopt;
}

void read_listener(const JsonValue* value, ListenerState& out) {
  if (!value || !value->is_object()) return;
  out.running = ov::bool_at(*value, "running");
  out.address = ov::str_at(*value, "address");
  out.connections = ov::int_at(*value, "connections");
}

// A decimal id from a string (Discord) or an integer (Telegram); "" for anything else.
std::string id_text(const JsonValue& obj, const std::string& key) {
  const JsonValue* v = obj.find(key);
  if (!v) return {};
  if (v->is_string()) return v->as_string();
  if (v->is_int()) return std::to_string(v->as_int());
  return {};
}

}  // namespace

const std::vector<RouteRow>& remote_routes() {
  static const std::vector<RouteRow> rows = {
      {"GET", kListenersPath, "(remote-status, never emitted)", false},
      {"GET", kListenersIpPath, "get_server_ip", false},
      {"POST", kTcpStartPath, "start_tcp_server", false},
      {"POST", kTcpStopPath, "stop_tcp_server", false},
      {"POST", kA2aStartPath, "start_a2a_server", false},
      {"POST", kA2aStopPath, "stop_a2a_server", false},
      {"POST", kEndpointConnectPath, "endpoint_link_connect", false},
      {"POST", kEndpointDisconnectPath, "endpoint_link_disconnect", false},
      {"GET", kEndpointHealthPath, "endpoint_link_health", false},
      {"GET", kEndpointCredentialPath, "endpoint_credential_status", true},
      {"POST", kEndpointCredentialSetPath, "endpoint_credential_set", true},
      {"POST", kEndpointCredentialClearPath, "endpoint_credential_clear", true},
      {"GET", "/ca/remote/{platform}/status", "ca telegram|discord status", false},
      {"POST", "/ca/remote/{platform}/start", "ca telegram|discord run", false},
      {"POST", "/ca/remote/{platform}/stop", "(Ctrl-C on ca telegram|discord run)", false},
      {"POST", "/ca/remote/{platform}/pair", "ca telegram|discord pair", false},
      {"POST", "/ca/remote/{platform}/unbind", "ca telegram|discord unbind", false},
  };
  return rows;
}

// ---- Listeners -------------------------------------------------------------------------

bool parse_listeners(const std::string& body, ListenersView& out) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return false;
  out = ListenersView();
  read_listener(value.find("tcp"), out.tcp);
  read_listener(value.find("a2a"), out.a2a);
  return true;
}

std::string parse_address(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value)) return {};
  return value.is_string() ? value.as_string() : std::string();
}

std::string a2a_start_body(const std::string& bind, std::optional<int> port) {
  return stringify(JsonObject{
      {"bind", bind.empty() ? JsonValue(nullptr) : JsonValue(bind)},
      {"port", port ? JsonValue(static_cast<int64_t>(*port)) : JsonValue(nullptr)},
  });
}

std::string listener_status(const ListenerState& state) {
  if (!state.running) return "Server not started";
  return state.address.empty() ? "Server listening" : "Server listening on " + state.address;
}

// ---- Endpoint link ---------------------------------------------------------------------

std::string endpoint_body(const std::string& endpoint) {
  return stringify(JsonObject{{"endpoint", JsonValue(endpoint)}});
}

std::string credential_set_body(const std::string& endpoint, const std::string& api_key) {
  return stringify(JsonObject{{"endpoint", JsonValue(endpoint)}, {"api_key", JsonValue(api_key)}});
}

std::string health_path(const std::string& endpoint, const std::string& endpoint_state) {
  return std::string(kEndpointHealthPath) + "?endpoint=" + ov::query_value(endpoint) +
         "&endpoint_state=" + ov::query_value(endpoint_state == "disconnected" ? "disconnected" : "connected");
}

std::string credential_status_path(const std::string& endpoint) {
  return std::string(kEndpointCredentialPath) + "?endpoint=" + ov::query_value(endpoint);
}

bool parse_endpoint_link(const std::string& body, EndpointLink& out) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object() || !value.find("endpoint")) return false;
  out.endpoint = ov::str_at(value, "endpoint");
  out.state = ov::str_at(value, "state", "connected");
  out.owns_process = ov::bool_at(value, "owns_process");
  return true;
}

bool parse_endpoint_health(const std::string& body, EndpointHealth& out) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object() || !value.find("kind")) return false;
  out.kind = ov::str_at(value, "kind");
  out.status = opt_int(value, "status");
  out.message = ov::str_at(value, "message");
  return true;
}

std::optional<bool> parse_credential_status(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return std::nullopt;
  return ov::opt_bool_at(value, "is_set");
}

std::string health_label(const EndpointHealth& health) {
  if (health.kind == "reachable") return "Reachable";
  if (health.kind == "authentication_required") return "Key required";
  if (health.kind == "unexpected") return "Unexpected reply";
  if (health.kind == "unreachable") return "Unreachable";
  if (health.kind == "not_probed") return "Not checked";
  return health.kind.empty() ? "Unknown" : health.kind;
}

ov::Tone health_tone(const EndpointHealth& health) {
  if (health.kind == "reachable") return ov::Tone::kOk;
  if (health.kind == "authentication_required" || health.kind == "unexpected") return ov::Tone::kWarn;
  if (health.kind == "unreachable") return ov::Tone::kError;
  return ov::Tone::kMuted;
}

// ---- Remote chat clients ---------------------------------------------------------------

std::string remote_status_path(const std::string& platform) { return "/ca/remote/" + platform + "/status"; }
std::string remote_start_path(const std::string& platform) { return "/ca/remote/" + platform + "/start"; }
std::string remote_stop_path(const std::string& platform) { return "/ca/remote/" + platform + "/stop"; }
std::string remote_pair_path(const std::string& platform) { return "/ca/remote/" + platform + "/pair"; }
std::string remote_unbind_path(const std::string& platform) { return "/ca/remote/" + platform + "/unbind"; }

bool is_snowflake(const std::string& text) {
  if (text.empty() || text.size() > 20) return false;
  for (const char c : text) {
    if (c < '0' || c > '9') return false;
  }
  // 18446744073709551615 is the largest u64; a 20-digit id compares as text.
  return text.size() < 20 || text <= "18446744073709551615";
}

std::optional<std::string> remote_pair_body(const std::string& platform, const std::string& channel) {
  if (platform != kDiscord) return std::string("{}");
  if (!is_snowflake(channel)) return std::nullopt;
  return stringify(JsonObject{{"channel", JsonValue(channel)}});
}

std::optional<std::string> remote_unbind_body(const std::string& platform, const std::string& user_id) {
  if (platform == kDiscord) {
    if (!is_snowflake(user_id)) return std::nullopt;
    return stringify(JsonObject{{"user_id", JsonValue(user_id)}});
  }
  // Telegram ids are signed 64-bit integers.
  if (user_id.empty() || user_id.size() > 20) return std::nullopt;
  if (user_id[0] != '-' && (user_id[0] < '0' || user_id[0] > '9')) return std::nullopt;
  size_t used = 0;
  try {
    const long long id = std::stoll(user_id, &used);
    if (used != user_id.size()) return std::nullopt;
    return stringify(JsonObject{{"user_id", JsonValue(static_cast<int64_t>(id))}});
  } catch (const std::exception&) {
    return std::nullopt;
  }
}

bool parse_remote_status(const std::string& platform, const std::string& body, RemoteStatus& out) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return false;
  out = RemoteStatus();
  out.platform = platform;
  out.token_set = ov::opt_bool_at(value, "token_set");
  if (!out.token_set) {
    const std::string token = ov::str_at(value, "token");
    if (token == "set") out.token_set = true;
    if (token == "missing") out.token_set = false;
  }
  for (const JsonValue& item : ov::array_at(value, "bound")) {
    if (!item.is_object()) continue;
    BoundUser user;
    user.user_id = id_text(item, "user_id");
    user.target_id = id_text(item, platform == kDiscord ? "channel_id" : "chat_id");
    user.username = ov::str_at(item, "username");
    user.bound_at = ov::str_at(item, "bound_at");
    out.bound.push_back(std::move(user));
  }
  if (const JsonValue* pairing = value.find("pairing"); pairing && pairing->is_object()) {
    out.pairing_code = ov::str_at(*pairing, "code");
    out.pairing_expires_at = ov::str_at(*pairing, "expires_at");
  }
  out.running = ov::opt_bool_at(value, "running");
  out.started_at = ov::str_at(value, "started_at");
  out.stopped_at = ov::str_at(value, "stopped_at");
  out.error = ov::str_at(value, "error");
  return true;
}

std::string parse_pairing_code(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value)) return {};
  if (value.is_string()) return value.as_string();
  return ov::str_at(value, "code");
}

std::string pairing_hint(const std::string& platform, const std::string& code, const std::string& channel) {
  if (platform == kDiscord) {
    return "pairing code " + code + " (10 minutes). In channel " + (channel.empty() ? "<channel>" : channel) +
           ", post: /start " + code;
  }
  return "pairing code " + code + " (10 minutes). DM the bot: /start " + code;
}

std::string runner_label(const RemoteStatus& status) {
  if (!status.running) return {};
  if (*status.running) {
    return status.started_at.empty() ? "Bot running" : "Bot running since " + status.started_at;
  }
  return status.error.empty() ? "Bot stopped" : "Bot stopped: " + status.error;
}

}  // namespace rp::dashboard::ca_orchestrate
