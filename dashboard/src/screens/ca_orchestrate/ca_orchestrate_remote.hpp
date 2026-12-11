#pragma once

// Qt-free core of ca-orchestrate's Remote tab (React RemotePanel, EndpointLinkField and the
// `ca telegram` / `ca discord` commands).
//
// Only the endpoint credential rows exist in control today. The listener routes (lane P14),
// the endpoint link and health rows (P14) and the remote chat rows (P15) are being written
// at the same time as this screen, so their paths below follow the plan's naming rule
// (`/ca/<family>/<noun>`, actions `POST .../<verb>`) and the Rust parameter names, and every
// one is listed in remote_routes(). Until a route exists control answers 404 "not found",
// which the screen shows as "not available from control yet".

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

struct ListenerState {
  bool running = false;
  std::string address;               // "0.0.0.0:5555" while running
  std::optional<bool> enabled;       // A2A: orchestration.a2a_enabled
  std::string detail;
};

struct ListenersView {
  ListenerState tcp;
  ListenerState a2a;
  std::string server_ip;
};

// GET /ca/listeners. Accepts {tcp: {...}, a2a: {...}, server_ip|ip}, each listener with
// running|listening, address|addr, enabled and detail|status. False when not an object.
bool parse_listeners(const std::string& body, ListenersView& out);
// The address a start answers: a JSON string (Rust's Result<String>) or {address}.
std::string parse_address(const std::string& body);
// start_a2a_server(bind?, port?): {bind, port}, null when not given.
std::string a2a_start_body(const std::string& bind, std::optional<int> port);
// The status line RemotePanel showed: "Server listening on <address>" or "Server not started".
std::string listener_status(const ListenerState& state);

// ---- Endpoint link (client/endpoint_link.rs, endpoint_health.rs, endpoint_auth.rs) --------

inline constexpr const char* kEndpointConnectPath = "/ca/endpoint/link/connect";
inline constexpr const char* kEndpointDisconnectPath = "/ca/endpoint/link/disconnect";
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
// GET /ca/endpoint/health?endpoint=&endpoint_state=connected (endpoint_link_health).
std::string health_path(const std::string& endpoint);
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

struct BoundUser {
  int64_t user_id = 0;
  int64_t target_id = 0;  // telegram chat_id, discord channel_id
  std::string username;   // "" when none
  std::string bound_at;
};

struct RemoteStatus {
  std::string platform;
  std::optional<bool> token_set;
  std::vector<BoundUser> bound;
  std::string pairing_code;
  std::string pairing_expires_at;
};

// "/ca/remote/<platform>", ".../pair", ".../unbind".
std::string remote_status_path(const std::string& platform);
std::string remote_pair_path(const std::string& platform);
std::string remote_unbind_path(const std::string& platform);
// Telegram pairs with no argument; Discord names the channel ({channel}).
std::string remote_pair_body(const std::string& platform, std::optional<int64_t> channel);
std::string remote_unbind_body(int64_t user_id);

// {token_set|token, bound: [BoundUser], pairing: {code, expires_at}}. `token` may also be
// "set" / "missing" as the CLI prints it.
bool parse_remote_status(const std::string& platform, const std::string& body, RemoteStatus& out);
// The pairing code a pair answers: {code} or a JSON string.
std::string parse_pairing_code(const std::string& body);
// Pairing instructions as the CLI prints them.
std::string pairing_hint(const std::string& platform, const std::string& code,
                         std::optional<int64_t> channel);

}  // namespace rp::dashboard::ca_orchestrate
