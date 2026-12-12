#include "core/ca_control.hpp"

#include <cctype>
#include <cstdlib>

#include "core/json/json_util.hpp"
#include "core/url_policy.hpp"

namespace rp::dashboard::ca {

namespace {

std::string trimmed(const std::string& raw) {
  const auto first = raw.find_first_not_of(" \t\r\n\f\v");
  if (first == std::string::npos) return {};
  const auto last = raw.find_last_not_of(" \t\r\n\f\v");
  return raw.substr(first, last - first + 1);
}

std::string env_or(const std::optional<std::string>& given, const char* name) {
  if (given.has_value()) return *given;
  const char* value = std::getenv(name);
  return value != nullptr ? std::string(value) : std::string();
}

std::filesystem::path home_dir() {
  const char* home = std::getenv("HOME");
  return (home != nullptr && home[0] != '\0') ? std::filesystem::path(home)
                                              : std::filesystem::path();
}

std::filesystem::path expand_home(const std::string& raw) {
  if (!raw.empty() && raw[0] == '~' && (raw.size() == 1 || raw[1] == '/')) {
    const std::filesystem::path home = home_dir();
    if (!home.empty()) return raw.size() == 1 ? home : home / raw.substr(2);
  }
  return std::filesystem::path(raw);
}

std::string lower(std::string text) {
  for (char& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return text;
}

// The value of header `name` (lower case) in the header block, or std::nullopt.
std::optional<std::string> header_value(const std::string& headers, const std::string& name) {
  size_t at = headers.find("\r\n");
  while (at != std::string::npos && at < headers.size()) {
    const size_t start = at + 2;
    size_t end = headers.find("\r\n", start);
    if (end == std::string::npos) end = headers.size();
    const std::string line = headers.substr(start, end - start);
    const size_t colon = line.find(':');
    if (colon != std::string::npos && lower(trimmed(line.substr(0, colon))) == name) {
      return trimmed(line.substr(colon + 1));
    }
    at = end;
  }
  return std::nullopt;
}

// Parses a whole hex number; std::nullopt for anything else (or more than 8 digits).
std::optional<size_t> parse_hex(const std::string& text) {
  if (text.empty() || text.size() > 8) return std::nullopt;
  size_t value = 0;
  for (char c : text) {
    const int digit = std::isdigit(static_cast<unsigned char>(c)) ? c - '0'
                      : std::isxdigit(static_cast<unsigned char>(c))
                          ? std::tolower(static_cast<unsigned char>(c)) - 'a' + 10
                          : -1;
    if (digit < 0) return std::nullopt;
    value = value * 16 + static_cast<size_t>(digit);
  }
  return value;
}

// Decodes a chunked body; std::nullopt until the last (zero-size) chunk has arrived.
std::optional<std::string> dechunk(const std::string& raw) {
  std::string out;
  size_t at = 0;
  while (true) {
    const size_t line_end = raw.find("\r\n", at);
    if (line_end == std::string::npos) return std::nullopt;
    std::string size_line = raw.substr(at, line_end - at);
    size_line = trimmed(size_line.substr(0, size_line.find(';')));  // drop chunk extensions
    const auto size = parse_hex(size_line);
    if (!size.has_value()) return std::nullopt;
    at = line_end + 2;
    if (*size == 0) return out;
    if (raw.size() < at + *size + 2) return std::nullopt;
    out.append(raw, at, *size);
    at += *size + 2;
  }
}

}  // namespace

std::filesystem::path resolve_data_root(std::optional<std::string> ca_home,
                                        std::optional<std::string> rogue_play_data) {
  const std::string ca = trimmed(env_or(ca_home, "CA_HOME"));
  if (!ca.empty()) return std::filesystem::path(ca);
  const std::string rp = trimmed(env_or(rogue_play_data, "ROGUE_PLAY_DATA"));
  const std::filesystem::path rp_root = rp.empty() ? home_dir() / "RoguePlay-Data" : expand_home(rp);
  return rp_root / "ca";
}

bool is_control_health(const std::string& body) {
  json_util::JsonValue value;
  if (!json_util::json_parse(body, value) || !value.is_object()) return false;
  const json_util::JsonValue* service = value.find("service");
  if (service == nullptr || !service->is_string() || service->as_string() != kControlService) {
    return false;
  }
  const json_util::JsonValue* ok = value.find("ok");
  return ok == nullptr || (ok->is_bool() && ok->as_bool());
}

std::string control_port_refusal(int port) {
  if (port == kRoguePlayControlPort) {
    return "port " + std::to_string(port) + " is Rogue Play's former control port and may be live";
  }
  return {};
}

bool control_url_pinned_by_env() {
  for (const char* name : {kControlUrlEnv, "ROGUE_PLAY_CONTROL_URL"}) {
    const char* value = std::getenv(name);
    if (value != nullptr && value[0] != '\0') return true;
  }
  return false;
}

std::string choose_control_url(const std::string& pinned, const std::string& form_url,
                               std::string* warning) {
  if (pinned.empty()) return form_url;
  const ValidationResult checked = validate_control_url(pinned);
  if (checked.ok) return pinned;
  if (warning != nullptr) *warning = std::string(kControlUrlEnv) + " ignored: " + checked.error;
  return form_url;
}

std::optional<std::string> http_body_if_complete(const std::string& reply, bool at_eof) {
  const size_t split = reply.find("\r\n\r\n");
  if (split == std::string::npos) return std::nullopt;
  const std::string headers = reply.substr(0, split);
  const std::string body = reply.substr(split + 4);
  if (const auto te = header_value(headers, "transfer-encoding");
      te.has_value() && lower(*te).find("chunked") != std::string::npos) {
    return dechunk(body);
  }
  if (const auto cl = header_value(headers, "content-length"); cl.has_value()) {
    if (cl->empty() || cl->size() > 9) return std::nullopt;
    size_t length = 0;
    for (char c : *cl) {
      if (!std::isdigit(static_cast<unsigned char>(c))) return std::nullopt;
      length = length * 10 + static_cast<size_t>(c - '0');
    }
    if (body.size() < length) return std::nullopt;
    return body.substr(0, length);
  }
  if (at_eof) return body;
  return std::nullopt;
}

}  // namespace rp::dashboard::ca
