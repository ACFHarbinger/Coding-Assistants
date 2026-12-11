#include "ca_reply.hpp"

namespace rp::dashboard::ca_work {

bool is_role_refusal(int http_status, const std::string& server_error) {
  return http_status == 403 && server_error.size() > 14 &&
         server_error.compare(server_error.size() - 14, 14, " role required") == 0;
}

ReplyView describe_reply(int http_status, const std::string& server_error,
                         const std::string& transport_error) {
  ReplyView view;
  if (http_status >= 200 && http_status < 300) return view;
  const std::string said = server_error.empty() ? std::string() : ": " + server_error;
  const std::string code = "HTTP " + std::to_string(http_status);
  if (http_status <= 0) {
    view.problem = Problem::kUnreachable;
    view.text = "CA control is not reachable" +
                (transport_error.empty() ? std::string() : " (" + transport_error + ")") +
                ". Start or attach it on the Server screen.";
  } else if (http_status == 401) {
    view.problem = Problem::kUnauthorized;
    view.text = "CA control wants a valid token (" + code + said +
                "). Set CA_DASHBOARD_TOKEN or add an account.";
  } else if (http_status == 403) {
    view.problem = Problem::kRefused;
    view.text = "Refused by CA control (" + code + said + ").";
    if (is_role_refusal(http_status, server_error)) {
      view.text += " Only the overseer account may do this; the dashboard's account is not "
                   "the overseer.";
    }
  } else if (http_status < 500) {
    view.problem = Problem::kRejected;
    view.text = "CA control refused the request (" + code + said + ").";
  } else {
    view.problem = Problem::kServer;
    view.text = "CA control failed (" + code + said + ").";
  }
  return view;
}

std::string str_field(const json_util::JsonValue& obj, const std::string& key,
                      const std::string& fallback) {
  const auto* v = obj.find(key);
  return v && v->is_string() ? v->as_string() : fallback;
}

std::optional<std::string> opt_str_field(const json_util::JsonValue& obj, const std::string& key) {
  const auto* v = obj.find(key);
  if (v && v->is_string()) return v->as_string();
  return std::nullopt;
}

int64_t int_field(const json_util::JsonValue& obj, const std::string& key, int64_t fallback) {
  const auto* v = obj.find(key);
  return v && v->is_number() ? v->as_int(fallback) : fallback;
}

std::optional<int64_t> opt_int_field(const json_util::JsonValue& obj, const std::string& key) {
  const auto* v = obj.find(key);
  if (v && v->is_number()) return v->as_int();
  return std::nullopt;
}

std::optional<double> opt_num_field(const json_util::JsonValue& obj, const std::string& key) {
  const auto* v = obj.find(key);
  if (v && v->is_number()) return v->as_double();
  return std::nullopt;
}

bool bool_field(const json_util::JsonValue& obj, const std::string& key, bool fallback) {
  const auto* v = obj.find(key);
  return v && v->is_bool() ? v->as_bool(fallback) : fallback;
}

std::vector<std::string> str_list_field(const json_util::JsonValue& obj, const std::string& key) {
  std::vector<std::string> out;
  const auto* v = obj.find(key);
  if (!v || !v->is_array()) return out;
  for (const auto& item : *v->as_array()) {
    if (item.is_string()) out.push_back(item.as_string());
  }
  return out;
}

std::string join(const std::vector<std::string>& items, const std::string& sep,
                 const std::string& empty) {
  if (items.empty()) return empty;
  std::string out;
  for (size_t i = 0; i < items.size(); ++i) {
    if (i) out += sep;
    out += items[i];
  }
  return out;
}

std::string query_value(const std::string& raw) { return json_util::url_encode(raw); }

namespace {

// char::is_whitespace: Unicode White_Space. Not U+001C..U+001F (Python's isspace has them),
// not U+200B or U+FEFF.
bool is_white_space(uint32_t cp) {
  return (cp >= 0x09 && cp <= 0x0D) || cp == 0x20 || cp == 0x85 || cp == 0xA0 || cp == 0x1680 ||
         (cp >= 0x2000 && cp <= 0x200A) || cp == 0x2028 || cp == 0x2029 || cp == 0x202F ||
         cp == 0x205F || cp == 0x3000;
}

}  // namespace

bool is_rust_blank(const std::string& utf8) {
  size_t i = 0;
  while (i < utf8.size()) {
    const auto b0 = static_cast<unsigned char>(utf8[i]);
    uint32_t cp = 0;
    size_t len = 0;
    if (b0 < 0x80) {
      cp = b0;
      len = 1;
    } else if ((b0 & 0xE0) == 0xC0) {
      cp = b0 & 0x1F;
      len = 2;
    } else if ((b0 & 0xF0) == 0xE0) {
      cp = b0 & 0x0F;
      len = 3;
    } else if ((b0 & 0xF8) == 0xF0) {
      cp = b0 & 0x07;
      len = 4;
    } else {
      return false;
    }
    if (i + len > utf8.size()) return false;
    for (size_t k = 1; k < len; ++k) {
      const auto b = static_cast<unsigned char>(utf8[i + k]);
      if ((b & 0xC0) != 0x80) return false;
      cp = (cp << 6) | (b & 0x3F);
    }
    if (!is_white_space(cp)) return false;
    i += len;
  }
  return true;
}

std::string short_time(const std::string& rfc3339) {
  // YYYY-MM-DDTHH:MM:SS at least.
  if (rfc3339.size() < 19 || rfc3339[4] != '-' || rfc3339[7] != '-' || rfc3339[10] != 'T' ||
      rfc3339[13] != ':' || rfc3339[16] != ':') {
    return rfc3339;
  }
  return rfc3339.substr(0, 10) + " " + rfc3339.substr(11, 8);
}

}  // namespace rp::dashboard::ca_work
