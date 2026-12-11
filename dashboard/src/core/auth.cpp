#include "core/auth.hpp"

#include "core/ca_control.hpp"

#include <cstdlib>
#include <fstream>
#include <sstream>
#include <sys/stat.h>

namespace rp::dashboard {

namespace {

std::filesystem::path expand_home(const std::string& raw) {
  if (!raw.empty() && raw[0] == '~' && (raw.size() == 1 || raw[1] == '/')) {
    const char* home = std::getenv("HOME");
    if (home != nullptr && home[0] != '\0') {
      if (raw.size() == 1) return std::filesystem::path(home);
      return std::filesystem::path(home) / raw.substr(2);
    }
  }
  return std::filesystem::path(raw);
}

// Minimal JSON scanner for `accounts.json` (`{ "<name>": { "role": ..., "enabled": ..., "token": ... } }`).
struct JsonCursor {
  const std::string& s;
  size_t i = 0;

  void skip_ws() {
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i;
  }

  bool consume(char c) {
    skip_ws();
    if (i < s.size() && s[i] == c) {
      ++i;
      return true;
    }
    return false;
  }

  bool parse_string(std::string& out) {
    skip_ws();
    if (i >= s.size() || s[i] != '"') return false;
    ++i;
    out.clear();
    while (i < s.size()) {
      char c = s[i++];
      if (c == '"') return true;
      if (c == '\\' && i < s.size()) {
        char esc = s[i++];
        switch (esc) {
          case '"': out.push_back('"'); break;
          case '\\': out.push_back('\\'); break;
          case '/': out.push_back('/'); break;
          case 'n': out.push_back('\n'); break;
          case 'r': out.push_back('\r'); break;
          case 't': out.push_back('\t'); break;
          default: out.push_back(esc); break;
        }
      } else {
        out.push_back(c);
      }
    }
    return false;
  }

  bool skip_value() {
    skip_ws();
    if (i >= s.size()) return false;
    char c = s[i];
    if (c == '"') {
      std::string dummy;
      return parse_string(dummy);
    }
    if (c == '{') {
      ++i;
      if (consume('}')) return true;
      while (true) {
        std::string key;
        if (!parse_string(key) || !consume(':') || !skip_value()) return false;
        if (consume('}')) return true;
        if (!consume(',')) return false;
      }
    }
    if (c == '[') {
      ++i;
      if (consume(']')) return true;
      while (true) {
        if (!skip_value()) return false;
        if (consume(']')) return true;
        if (!consume(',')) return false;
      }
    }
    while (i < s.size() && s[i] != ',' && s[i] != '}' && s[i] != ']' &&
           s[i] != ' ' && s[i] != '\t' && s[i] != '\n' && s[i] != '\r') {
      ++i;
    }
    return true;
  }

  bool parse_bool(bool& out) {
    skip_ws();
    if (s.compare(i, 4, "true") == 0) {
      i += 4;
      out = true;
      return true;
    }
    if (s.compare(i, 5, "false") == 0) {
      i += 5;
      out = false;
      return true;
    }
    return false;
  }
};

}  // namespace

std::filesystem::path resolve_data_root(std::optional<std::string> env_override) {
  if (env_override.has_value() && !env_override->empty()) {
    return expand_home(*env_override);
  }
  const char* env = std::getenv("ROGUE_PLAY_DATA");
  if (env != nullptr && env[0] != '\0') {
    return expand_home(env);
  }
  return expand_home("~/RoguePlay-Data");
}

AuthResolution resolve_auth(const std::filesystem::path& data_root,
                            std::optional<std::string> token_env_override) {
  AuthResolution out;
  const std::filesystem::path acct_path = data_root / ca::kAccountsDir / ca::kAccountsFile;
  std::error_code ec;
  if (!std::filesystem::exists(acct_path, ec)) {
    out.accounts_initialized = false;
    out.account_name = "local";
    return out;
  }

  out.accounts_initialized = true;

  std::string env_token;
  if (token_env_override.has_value()) {
    env_token = *token_env_override;
  } else if (const char* env = std::getenv(ca::kDashboardTokenEnv); env != nullptr) {
    env_token = env;
  }
  if (!env_token.empty()) {
    out.authorization_header = "Bearer " + env_token;
    out.account_name = "env-token";
    return out;
  }

  struct stat st {};
  if (::stat(acct_path.c_str(), &st) != 0) {
    out.error = "Could not stat accounts.json";
    return out;
  }
  if ((st.st_mode & 0777) != 0600) {
    out.error = "accounts.json must have mode 0600";
    return out;
  }

  std::ifstream in(acct_path);
  if (!in) {
    out.error = "Could not open accounts.json";
    return out;
  }
  std::ostringstream buf;
  buf << in.rdbuf();
  const std::string text = buf.str();

  JsonCursor cur{text, 0};
  if (!cur.consume('{')) {
    out.error = "Invalid accounts.json format";
    return out;
  }
  if (cur.consume('}')) {
    out.error = "No enabled overseer account in accounts.json";
    return out;
  }

  while (true) {
    std::string acct_name;
    if (!cur.parse_string(acct_name) || !cur.consume(':') || !cur.consume('{')) {
      out.error = "Invalid accounts.json entry";
      return out;
    }
    std::string role;
    std::string token;
    bool enabled = false;
    if (!cur.consume('}')) {
      while (true) {
        std::string field;
        if (!cur.parse_string(field) || !cur.consume(':')) {
          out.error = "Invalid accounts.json field";
          return out;
        }
        if (field == "role") {
          if (!cur.parse_string(role)) {
            out.error = "Invalid role field";
            return out;
          }
        } else if (field == "token") {
          if (!cur.parse_string(token)) {
            out.error = "Invalid token field";
            return out;
          }
        } else if (field == "enabled") {
          if (!cur.parse_bool(enabled)) {
            out.error = "Invalid enabled field";
            return out;
          }
        } else {
          if (!cur.skip_value()) {
            out.error = "Invalid value in accounts.json";
            return out;
          }
        }
        if (cur.consume('}')) break;
        if (!cur.consume(',')) {
          out.error = "Malformed account object";
          return out;
        }
      }
    }

    if (role == "overseer" && enabled && !token.empty()) {
      out.account_name = acct_name;
      out.authorization_header = "Bearer " + token;
      return out;
    }

    if (cur.consume('}')) break;
    if (!cur.consume(',')) {
      out.error = "Malformed accounts.json";
      return out;
    }
  }

  out.error = "No enabled overseer account in accounts.json";
  return out;
}

}  // namespace rp::dashboard
