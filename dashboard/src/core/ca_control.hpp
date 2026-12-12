#pragma once

// CA-only (not in Rogue Play): what makes this dashboard the Coding-Assistants one.
// Its data root, the CA control port, and how a /health reply is recognised as CA
// control. Kept Qt-free so the core tests and the core-only build cover it.

#include <filesystem>
#include <optional>
#include <string>

namespace rp::dashboard::ca {

// The one control server's default port (plan Q1, ADR 0004). Rogue Play's old port is
// reachable only through the setting (Server form port or CA_CONTROL_URL), never by default.
inline constexpr int kDefaultControlPort = 8878;
// Rogue Play's former control port. Only the screenshot and live-test programs refuse it
// (control_port_refusal), so a tool run never touches a live server there.
inline constexpr int kRoguePlayControlPort = 8877;
// The "service" value CA control's GET /health returns.
inline constexpr const char* kControlService = "ca-control";

// QApplication / QSettings names and the single-instance socket prefix. They differ
// from Rogue Play's ("RoguePlay", "rogue-play-dashboard") so the two dashboards never
// share settings or block each other.
inline constexpr const char* kOrganizationName = "CodingAssistants";
inline constexpr const char* kApplicationName = "ca-dashboard";

// Pins the control URL the dashboard polls (ROGUE_PLAY_CONTROL_URL, Rogue Play's older name
// for the same setting, is still read by core/url_policy when this one is not set).
inline constexpr const char* kControlUrlEnv = "CA_CONTROL_URL";

// The control server's account store, relative to the CA data root
// (control/src/server/accounts.py), and the env var that overrides its token. Rogue Play's
// older names (accounts/accounts.json, ROGUE_PLAY_DASHBOARD_TOKEN) are not read: there is
// one control server and one store.
inline constexpr const char* kAccountsDir = "control";
inline constexpr const char* kAccountsFile = "accounts.json";
inline constexpr const char* kDashboardTokenEnv = "CA_DASHBOARD_TOKEN";

// Home screen of the Agents group.
inline constexpr const char* kHomeScreenId = "ca-home";

// The CA data root, as control/src/agents/paths.py resolves it: CA_HOME when set and
// not blank (used as given, no ~ expansion), else <ROGUE_PLAY_DATA>/ca with
// ROGUE_PLAY_DATA defaulting to ~/RoguePlay-Data. The arguments stand in for the two
// environment variables (tests); std::nullopt reads the environment.
std::filesystem::path resolve_data_root(std::optional<std::string> ca_home = std::nullopt,
                                        std::optional<std::string> rogue_play_data = std::nullopt);

// True when `body` is a JSON object whose "service" is "ca-control" and whose "ok",
// if present, is the boolean true.
bool is_control_health(const std::string& body);

// Why a screenshot or live-test program must not use this port, or "" when it may: 8877
// (Rogue Play's former control port) may be a live server. The dashboard itself does not
// refuse it; the setting decides.
std::string control_port_refusal(int port);

// True when CA_CONTROL_URL (or Rogue Play's older ROGUE_PLAY_CONTROL_URL) is set and not blank:
// the operator pinned the URL, and the Server form then only controls what gets launched.
bool control_url_pinned_by_env();

// The control URL the dashboard uses: `pinned` (CA_CONTROL_URL) when set and valid
// (control URL policy: http, a host and a port); else `form_url` (the Server screen's host
// and port). When a non-empty `pinned` is passed over, `warning` says why.
std::string choose_control_url(const std::string& pinned, const std::string& form_url,
                               std::string* warning = nullptr);

// The body of a raw HTTP reply once it is complete: Content-Length bytes after the
// headers, or a chunked body up to its last chunk. std::nullopt while more is to come
// (or the reply is malformed). A reply with neither header is complete only at EOF,
// so `at_eof` says the peer has closed.
std::optional<std::string> http_body_if_complete(const std::string& reply, bool at_eof);

}  // namespace rp::dashboard::ca
