#pragma once

// CA-only (not in Rogue Play): what makes this dashboard the Coding-Assistants one.
// Its data root, the CA control port, and how a /health reply is recognised as CA
// control. Kept Qt-free so the core tests and the core-only build cover it.

#include <filesystem>
#include <optional>
#include <string>

namespace rp::dashboard::ca {

// CA control listens here until the two apps merge (plan Q1, ADR 0004).
inline constexpr int kDefaultControlPort = 8878;
// Rogue Play's control server. The CA dashboard never launches or attaches here.
inline constexpr int kRoguePlayControlPort = 8877;
// The "service" value CA control's GET /health returns.
inline constexpr const char* kControlService = "ca-control";

// QApplication / QSettings names and the single-instance socket prefix. They differ
// from Rogue Play's ("RoguePlay", "rogue-play-dashboard") so the two dashboards never
// share settings or block each other.
inline constexpr const char* kOrganizationName = "CodingAssistants";
inline constexpr const char* kApplicationName = "ca-dashboard";

// Pins the control URL the dashboard polls (Rogue Play's is ROGUE_PLAY_CONTROL_URL,
// which the CA dashboard ignores so it never polls RP's control server by accident).
inline constexpr const char* kControlUrlEnv = "CA_CONTROL_URL";

// Home screen of the Agents group.
inline constexpr const char* kHomeScreenId = "ca-home";

// The CA data root, as control/src/agents/paths.py resolves it: CA_HOME when set and
// not blank (used as given, no ~ expansion), else <ROGUE_PLAY_DATA>/ca with
// ROGUE_PLAY_DATA defaulting to ~/RoguePlay-Data. The arguments stand in for the two
// environment variables (tests); std::nullopt reads the environment.
std::filesystem::path resolve_data_root(std::optional<std::string> ca_home = std::nullopt,
                                        std::optional<std::string> rogue_play_data = std::nullopt);

// True when `body` is a JSON object whose "service" is "ca-control" and whose "ok",
// if present, is not false.
bool is_control_health(const std::string& body);

}  // namespace rp::dashboard::ca
