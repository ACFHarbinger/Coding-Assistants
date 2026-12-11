#include "ca_common.hpp"

#include <charconv>
#include <cmath>

namespace rp::dashboard::ca_overview_ops {

namespace {

std::string trim(const std::string& text) {
  const auto first = text.find_first_not_of(" \t\r\n");
  if (first == std::string::npos) return {};
  const auto last = text.find_last_not_of(" \t\r\n");
  return text.substr(first, last - first + 1);
}

// Fixed-point text with `decimals` decimals, the same under every LC_NUMERIC (QApplication
// adopts the user's locale, where snprintf may write a decimal comma).
std::string fixed(double value, int decimals) {
  char buf[64];
  const auto res = std::to_chars(buf, buf + sizeof(buf), value, std::chars_format::fixed, decimals);
  return res.ec == std::errc() ? std::string(buf, res.ptr) : std::string("-");
}

const json_util::JsonValue* field(const json_util::JsonValue& obj, const std::string& key) {
  const json_util::JsonValue* value = obj.find(key);
  return (value && !value->is_null()) ? value : nullptr;
}

}  // namespace

std::string error_text(const std::string& body) {
  json_util::JsonValue value;
  if (json_util::json_parse(body, value) && value.is_object()) {
    if (const auto* err = value.find("error"); err && err->is_string()) return err->as_string();
  }
  std::string text = trim(body);
  if (text.size() > 200) text = text.substr(0, 200) + "...";
  return text;
}

bool is_unknown_route(const CaReply& reply) {
  if (reply.status != 404) return false;
  const std::string server = error_text(reply.body);
  return server.empty() || server == "not found";
}

bool is_not_ported(const CaReply& reply) { return reply.status == 501; }

bool is_not_available(const CaReply& reply) { return is_unknown_route(reply) || is_not_ported(reply); }

std::string describe_failure(const CaReply& reply, const std::string& what) {
  if (reply.status <= 0) {
    return "CA control is not reachable" +
           (reply.transport_error.empty() ? std::string() : " (" + reply.transport_error + ")");
  }
  const std::string server = error_text(reply.body);
  if (reply.status == 403) {
    return what + " needs the overseer role" + (server.empty() ? "" : " (" + server + ")");
  }
  if (is_unknown_route(reply)) return what + " is not available from control yet";
  if (is_not_ported(reply)) {
    return what + " is not ready in control yet" + (server.empty() ? "" : " (" + server + ")");
  }
  return what + " failed: HTTP " + std::to_string(reply.status) +
         (server.empty() ? "" : ": " + server);
}

bool parse_json(const std::string& body, json_util::JsonValue& out) {
  return json_util::json_parse(body, out);
}

std::string str_at(const json_util::JsonValue& obj, const std::string& key,
                   const std::string& fallback) {
  const auto* value = field(obj, key);
  return value && value->is_string() ? value->as_string() : fallback;
}

double num_at(const json_util::JsonValue& obj, const std::string& key, double fallback) {
  const auto* value = field(obj, key);
  return value && value->is_number() ? value->as_double() : fallback;
}

int64_t int_at(const json_util::JsonValue& obj, const std::string& key, int64_t fallback) {
  const auto* value = field(obj, key);
  return value && value->is_number() ? value->as_int() : fallback;
}

bool bool_at(const json_util::JsonValue& obj, const std::string& key, bool fallback) {
  const auto* value = field(obj, key);
  return value && value->is_bool() ? value->as_bool() : fallback;
}

std::optional<double> opt_num_at(const json_util::JsonValue& obj, const std::string& key) {
  const auto* value = field(obj, key);
  if (value && value->is_number()) return value->as_double();
  return std::nullopt;
}

std::optional<bool> opt_bool_at(const json_util::JsonValue& obj, const std::string& key) {
  const auto* value = field(obj, key);
  if (value && value->is_bool()) return value->as_bool();
  return std::nullopt;
}

std::optional<std::string> opt_str_at(const json_util::JsonValue& obj, const std::string& key) {
  const auto* value = field(obj, key);
  if (value && value->is_string()) return value->as_string();
  return std::nullopt;
}

std::vector<std::string> strings_at(const json_util::JsonValue& obj, const std::string& key) {
  std::vector<std::string> out;
  for (const auto& item : array_at(obj, key.c_str())) {
    if (item.is_string()) out.push_back(item.as_string());
  }
  return out;
}

const json_util::JsonArray& array_at(const json_util::JsonValue& obj, const char* key) {
  static const json_util::JsonArray kEmpty;
  const auto* value = field(obj, key);
  if (value && value->is_array()) return *value->as_array();
  return kEmpty;
}

std::string group_digits(int64_t value) {
  const bool negative = value < 0;
  // Through uint64_t so INT64_MIN negates safely.
  uint64_t magnitude = negative ? 0 - static_cast<uint64_t>(value) : static_cast<uint64_t>(value);
  std::string digits = std::to_string(magnitude);
  std::string out;
  for (size_t i = 0; i < digits.size(); ++i) {
    if (i > 0 && (digits.size() - i) % 3 == 0) out.push_back(',');
    out.push_back(digits[i]);
  }
  return negative ? "-" + out : out;
}

std::string format_number(double value, int decimals) {
  if (!std::isfinite(value)) return "-";
  std::string text = fixed(value, decimals < 0 ? 0 : decimals);
  if (text.find('.') != std::string::npos) {
    while (!text.empty() && text.back() == '0') text.pop_back();
    if (!text.empty() && text.back() == '.') text.pop_back();
  }
  if (text == "-0") text = "0";
  return text;
}

std::string format_bytes(double bytes) {
  if (!std::isfinite(bytes) || bytes < 0) return "-";
  static const char* kUnits[] = {"B", "KiB", "MiB", "GiB", "TiB", "PiB"};
  int unit = 0;
  while (bytes >= 1024.0 && unit < 5) {
    bytes /= 1024.0;
    ++unit;
  }
  if (unit == 0) return format_number(bytes, 0) + " B";
  return fixed(bytes, 1) + " " + kUnits[unit];
}

std::string format_percent(double percent) {
  if (!std::isfinite(percent)) return "-";
  return format_number(std::round(percent), 0) + "%";
}

std::string query_value(const std::string& raw) { return json_util::url_encode(raw); }

std::string path_segment(const std::string& raw) {
  static const char* kHex = "0123456789ABCDEF";
  std::string out;
  for (size_t i = 0; i < raw.size(); ++i) {
    const char c = raw[i];
    const auto u = static_cast<unsigned char>(c);
    // A leading "." is encoded too, so "." and ".." never reach the URL as dot segments.
    if ((u >= 'A' && u <= 'Z') || (u >= 'a' && u <= 'z') || (u >= '0' && u <= '9') || u == '_' ||
        (u == '.' && i > 0) || u == ':' || u == '-') {
      out.push_back(c);
    } else {
      out.push_back('%');
      out.push_back(kHex[u >> 4]);
      out.push_back(kHex[u & 15]);
    }
  }
  return out;
}

}  // namespace rp::dashboard::ca_overview_ops
