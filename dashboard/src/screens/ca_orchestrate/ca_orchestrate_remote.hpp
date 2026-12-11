#pragma once

// Qt-free core of ca-orchestrate's Remote tab (React RemotePanel, EndpointLinkField and the
// `ca telegram` / `ca discord` commands).
//
// Only the endpoint credential rows are in control on this branch. The listener and endpoint
// link rows follow lane P14 (control/src/agents/routes/listeners.py and endpoint_link.py as
// read from its worktree) and the remote chat rows follow lane P15 (routes/remote.py on
// agent/claude-ca-p15-remote). Every route is listed in remote_routes(). Until a route is
// merged control answers 404 "not found", which the screen shows as "not available from
// control yet".

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_orchestrate {

struct RouteRow {
  const char* verb;
  const char* path;
  const char* rust;  // the Tauri command or `ca` subcommand it replaces
  bool in_control;   // false: a guess at a route another lane is writing
};

// Every route the Remote tab calls, in the order the tab shows them.
const std::vector<RouteRow>& remote_routes();

// ---- Listeners: TCP 5555 and A2A (lib.rs start/stop_tcp_server, start/stop_a2a_server) ----

inline constexpr const char* kListenersPath = "/ca/listeners";
inline constexpr const char* kTcpStartPath = "/ca/listeners/tcp/start";
inline constexpr const char* kTcpStopPath = "/ca/listeners/tcp/stop";
inline constexpr const char* kA2aStartPath = "/ca/listeners/a2a/start";
inline constexpr const char* kA2aStopPath = "/ca/listeners/a2a/stop";
inline constexpr const char* kListenersIpPath = "/ca/listeners/ip";  // get_server_ip

struct ListenerState {
  bool running = false;
  std::string address;  // "192.168.1.4:5555" while running
  int64_t connections = 0;  // TCP only
};

struct ListenersView {
  ListenerState tcp;
  ListenerState a2a;
};

// GET /ca/listeners: {tcp: {running, address, bind, connections, running_tasks},
// a2a: {running, address}}. False when not an object.
bool parse_listeners(const std::string& body, ListenersView& out);
// The address a start answers and GET /ca/listeners/ip: a JSON string (Rust's
// Result<String>). "" for anything else.
std::string parse_address(const std::string& body);
// start_a2a_server(bind?, port?): {bind, port}, null when not given.
std::string a2a_start_body(const std::string& bind, std::optional<int> port);
// The status line RemotePanel showed: "Server listening on <address>" or "Server not started".
std::string listener_status(const ListenerState& state);
// Shown while the listener state is not known (the status read failed or has not answered).
inline constexpr const char* kListenerUnknown = "Status unknown";

// ---- Endpoint link (client/endpoint_link.rs, endpoint_health.rs, endpoint_auth.rs) --------

inline constexpr const char* kEndpointConnectPath = "/ca/endpoint/connect";
inline constexpr const char* kEndpointDisconnectPath = "/ca/endpoint/disconnect";
inline constexpr const char* kEndpointHealthPath = "/ca/endpoint/health";
inline constexpr const char* kEndpointCredentialPath = "/ca/endpoint/credential";
inline constexpr const char* kEndpointCredentialSetPath = "/ca/endpoint/credential/set";
inline constexpr const char* kEndpointCredentialClearPath = "/ca/endpoint/credential/clear";

struct EndpointLink {
  std::string endpoint;
  std::string state;  // "connected" or "disconnected"
  bool owns_process = false;
};

struct EndpointHealth {
  std::string kind;  // reachable, authentication_required, unexpected, unreachable, not_probed
  std::optional<int64_t> status;
  std::string message;
};

std::string endpoint_body(const std::string& endpoint);
std::string credential_set_body(const std::string& endpoint, const std::string& api_key);
// GET /ca/endpoint/health?endpoint=&endpoint_state= (endpoint_link_health). A disconnected
// endpoint is answered "not_probed" without a request.
std::string health_path(const std::string& endpoint, const std::string& endpoint_state);
// GET /ca/endpoint/health with no query: control refuses it (400) before it sends anything,
// or answers 404 while the route is not merged. The screen asks it to learn which.
inline constexpr const char* kEndpointProbePath = "/ca/endpoint/health";
std::string credential_status_path(const std::string& endpoint);

bool parse_endpoint_link(const std::string& body, EndpointLink& out);
bool parse_endpoint_health(const std::string& body, EndpointHealth& out);
// {"is_set": bool}; nullopt when the body is not that.
std::optional<bool> parse_credential_status(const std::string& body);
// "Reachable", "Key required", ... and its tone.
std::string health_label(const EndpointHealth& health);
ca_overview_ops::Tone health_tone(const EndpointHealth& health);

// ---- Remote chat clients (crates/hub/src/remote; `ca telegram|discord status|pair|unbind`) --

inline constexpr const char* kTelegram = "telegram";
inline constexpr const char* kDiscord = "discord";

// Ids are text: Discord snowflakes go past 2^53, so control sends them as strings; Telegram
// ids are numbers, kept here as their decimal text.
struct BoundUser {
  std::string user_id;
  std::string target_id;  // telegram chat_id, discord channel_id
  std::string username;   // "" when none
  std::string bound_at;
};

struct RemoteStatus {
  std::string platform;
  std::optional<bool> token_set;
  std::vector<BoundUser> bound;
  std::string pairing_code;
  std::string pairing_expires_at;
  std::optional<bool> running;  // the control-owned bot runner (`ca <platform> run`)
  std::string started_at;
  std::string stopped_at;
  std::string error;
};

// "/ca/remote/<platform>/status", ".../start", ".../stop", ".../pair", ".../unbind".
std::string remote_status_path(const std::string& platform);
std::string remote_start_path(const std::string& platform);
std::string remote_stop_path(const std::string& platform);
std::string remote_pair_path(const std::string& platform);
std::string remote_unbind_path(const std::string& platform);
// A Discord id: 1 to 20 ASCII digits that fit an unsigned 64-bit integer.
bool is_snowflake(const std::string& text);
// Telegram pairs with no argument; Discord names the channel as a decimal string
// ({"channel":"<id>"}). nullopt when the Discord channel is not a snowflake.
std::optional<std::string> remote_pair_body(const std::string& platform, const std::string& channel);
// {"user_id": <id>}: a number for Telegram (control reads an integer), a string for Discord.
// nullopt when the id is not one; never null, which control reads as "unbind everyone".
std::optional<std::string> remote_unbind_body(const std::string& platform, const std::string& user_id);

// {token: "set"|"missing" (or token_set), bound: [BoundUser], pairing: {code, expires_at},
// running, started_at, stopped_at, error}.
bool parse_remote_status(const std::string& platform, const std::string& body, RemoteStatus& out);
// The pairing code a pair answers: {code} or a JSON string.
std::string parse_pairing_code(const std::string& body);
// Pairing instructions as the CLI prints them.
std::string pairing_hint(const std::string& platform, const std::string& code, const std::string& channel);
// "Bot running since <started_at>", "Bot stopped", "Bot stopped: <error>", "" when unknown.
std::string runner_label(const RemoteStatus& status);

}  // namespace rp::dashboard::ca_orchestrate
