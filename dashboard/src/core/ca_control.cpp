#include "core/ca_control.hpp"

#include <cstdlib>

#include "core/json/json_util.hpp"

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
  return ok == nullptr || !ok->is_bool() || ok->as_bool();
}

}  // namespace rp::dashboard::ca
