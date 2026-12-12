#pragma once

#include <optional>
#include <string>
#include <string_view>

#include "core/screen.h"

namespace rp::dashboard {

inline constexpr const char* kDefaultControlUrl = "http://127.0.0.1:8878";
inline constexpr const char* kDefaultControlHost = "127.0.0.1";
inline constexpr int kDefaultControlPort = 8878;

struct ParsedControlUrl {
  std::string scheme;  // "http" or "https"
  std::string host;    // "127.0.0.1" by default; IPv6 without brackets
  int port = 8878;
  std::string origin;  // e.g. "http://127.0.0.1:8878"
};

struct ValidationResult {
  bool ok = false;
  std::string error;
  ParsedControlUrl url;
};

// Control URL policy: http/https to any valid host (IPv4, [IPv6] or a
// hostname; loopback is the default), with no credentials, path, query, or
// fragment.
ValidationResult validate_control_url(std::string_view raw);

// Resolves the CA_CONTROL_URL env var (else Rogue Play's older ROGUE_PLAY_CONTROL_URL) or
// falls back to kDefaultControlUrl (port 8878).
ValidationResult resolve_control_url(std::optional<std::string_view> env_override = std::nullopt);

// Parses dashboard-style deep links such as "#/stitch?inputs=run42:0,2&mode=panorama"
// or "extract?source=/tmp/a.mkv" into a NavigationRequest.
NavigationRequest parse_navigation_uri(std::string_view uri);

// Formats a NavigationRequest back into "#/id?k=v".
std::string format_navigation_uri(const NavigationRequest& req);

// Rejects forbidden output directories per docs/planning/extract-tab.md:
// never ~/Downloads/Data, Rogue-Play-Datasets, or game/. Returns empty string if allowed.
std::string validate_output_dir(std::string_view out_dir);

std::string url_decode(std::string_view encoded);
std::string url_encode(std::string_view raw);

}  // namespace rp::dashboard
