#include "web_harness.hpp"

#include <cstdint>

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_terminals {

namespace {

using json_util::JsonObject;
using json_util::JsonValue;
namespace ov = ca_overview_ops;

}  // namespace

std::string web_start_body(const std::string& harness, const std::string& workspace) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"harness", JsonValue(harness)}, {"workspace", JsonValue(workspace)}}));
}

std::string web_stop_body(const std::string& harness, const std::string& workspace) {
  return web_start_body(harness, workspace);
}

std::string web_status_path(const std::string& harness, const std::string& workspace) {
  return std::string(kWebStatusPath) + "?harness=" + json_util::url_encode(harness) +
         "&workspace=" + json_util::url_encode(workspace);
}

std::optional<WebHarnessSession> parse_web_session(const std::string& body) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return std::nullopt;
  if (value.find("url") == nullptr) return std::nullopt;
  WebHarnessSession out;
  out.harness = ov::str_at(value, "harness");
  out.workspace = ov::str_at(value, "workspace");
  out.url = ov::str_at(value, "url");
  out.detail = ov::str_at(value, "detail");
  out.port = static_cast<int>(ov::int_at(value, "port"));
  const int64_t pid = ov::int_at(value, "pid");
  out.pid = pid > 0 ? static_cast<long>(pid) : -1;
  if (out.url.empty()) return std::nullopt;
  return out;
}

}  // namespace rp::dashboard::ca_terminals
