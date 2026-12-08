#pragma once

#include <filesystem>
#include <optional>
#include <string>

namespace rp::dashboard {

struct AuthResolution {
  bool accounts_initialized = false;
  // Empty when accounts.json does not exist (implicit local overseer per accounts.py).
  // Otherwise "Bearer <token>".
  std::string authorization_header;
  std::string account_name;
  std::string error;  // Non-empty if accounts.json exists but cannot be read / no enabled overseer.
};

// Resolves $ROGUE_PLAY_DATA (default ~/RoguePlay-Data).
std::filesystem::path resolve_data_root(
    std::optional<std::string> env_override = std::nullopt);

// Resolves control server auth matching `control/src/server/accounts.py`:
// - If `<data_root>/accounts/accounts.json` does NOT exist: sends NO Authorization
//   header (sending one before bootstrap causes HTTP 401 on the control server).
// - If `accounts.json` exists: uses `token_env_override` (or ROGUE_PLAY_DASHBOARD_TOKEN)
//   if non-empty, otherwise reads the first enabled `"overseer"` token from
//   `accounts.json` (verifying mode 0600).
AuthResolution resolve_auth(
    const std::filesystem::path& data_root,
    std::optional<std::string> token_env_override = std::nullopt);

}  // namespace rp::dashboard
