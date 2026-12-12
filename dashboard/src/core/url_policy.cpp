#include "core/url_policy.hpp"

#include "core/server_config.hpp"

#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <sstream>

namespace rp::dashboard {

namespace {

std::string trim(std::string_view sv) {
  size_t start = 0;
  while (start < sv.size() && std::isspace(static_cast<unsigned char>(sv[start]))) ++start;
  size_t end = sv.size();
  while (end > start && std::isspace(static_cast<unsigned char>(sv[end - 1]))) --end;
  return std::string(sv.substr(start, end - start));
}

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

int hex_val(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
  if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
  return -1;
}

}  // namespace

ValidationResult validate_control_url(std::string_view raw) {
  ValidationResult res;
  std::string s = trim(raw);
  if (s.empty()) {
    res.error = "Control URL must not be empty";
    return res;
  }
  const size_t scheme_pos = s.find("://");
  if (scheme_pos == std::string::npos) {
    res.error = "Control URL must use http or https";
    return res;
  }
  const std::string scheme = to_lower(s.substr(0, scheme_pos));
  if (scheme != "http" && scheme != "https") {
    res.error = "Control URL must use http or https";
    return res;
  }
  std::string rest = s.substr(scheme_pos + 3);
  if (rest.find('?') != std::string::npos || rest.find('#') != std::string::npos) {
    res.error = "Control URL must not include a query or fragment";
    return res;
  }
  if (rest.find('@') != std::string::npos) {
    res.error = "Control URL must not include credentials";
    return res;
  }
  // Allow a single trailing slash, reject non-empty paths.
  const size_t slash = rest.find('/');
  if (slash != std::string::npos) {
    if (slash != rest.size() - 1) {
      res.error = "Control URL must be an origin without a path";
      return res;
    }
    rest = rest.substr(0, slash);
  }
  if (rest.empty()) {
    res.error = "Control URL host is missing";
    return res;
  }

  std::string host = rest;
  std::string port_str;
  bool has_explicit_port = false;
  if (!rest.empty() && rest.front() == '[') {
    // IPv6 literal: [addr] or [addr]:port.
    const size_t close = rest.find(']');
    if (close == std::string::npos) {
      res.error = "Control URL IPv6 host is missing ']'";
      return res;
    }
    host = rest.substr(1, close - 1);
    const std::string after = rest.substr(close + 1);
    if (!after.empty()) {
      if (after.front() != ':') {
        res.error = "Control URL port is invalid";
        return res;
      }
      port_str = after.substr(1);
      has_explicit_port = true;
    }
  } else {
    const size_t colon = rest.rfind(':');
    if (colon != std::string::npos) {
      host = rest.substr(0, colon);
      port_str = rest.substr(colon + 1);
      has_explicit_port = true;
    }
    if (host.find(':') != std::string::npos) {
      res.error = "Control URL IPv6 host must be in brackets, e.g. http://[::1]:8878";
      return res;
    }
  }
  int port = (scheme == "https") ? 443 : 80;
  if (has_explicit_port) {
    if (port_str.empty() || !std::all_of(port_str.begin(), port_str.end(),
                                         [](unsigned char c) { return std::isdigit(c); })) {
      res.error = "Control URL port is invalid";
      return res;
    }
    try {
      port = std::stoi(port_str);
    } catch (...) {
      res.error = "Control URL port is out of range";
      return res;
    }
    if (port < 1 || port > 65535) {
      res.error = "Control URL port must be in 1..65535";
      return res;
    }
  }

  // Any valid host is allowed (loopback is only the default); the Server
  // screen warns when the control server is not on loopback.
  const std::string host_lower = to_lower(host);
  if (!is_valid_bind_host(host_lower)) {
    res.error = "Control URL host is not a valid address or hostname: " + host;
    return res;
  }

  res.ok = true;
  res.url.scheme = scheme;
  res.url.host = host_lower;
  res.url.port = port;
  res.url.origin = scheme + "://" + url_host(host_lower);
  if (has_explicit_port) {
    res.url.origin += ":" + std::to_string(port);
  }
  return res;
}

ValidationResult resolve_control_url(std::optional<std::string_view> env_override) {
  if (env_override.has_value()) {
    std::string trimmed = trim(*env_override);
    if (!trimmed.empty()) return validate_control_url(trimmed);
  } else {
    for (const char* name : {"CA_CONTROL_URL", "ROGUE_PLAY_CONTROL_URL"}) {
      const char* env = std::getenv(name);
      if (env != nullptr && env[0] != '\0') return validate_control_url(env);
    }
  }
  return validate_control_url(kDefaultControlUrl);
}

std::string url_decode(std::string_view encoded) {
  std::string out;
  out.reserve(encoded.size());
  for (size_t i = 0; i < encoded.size(); ++i) {
    if (encoded[i] == '+') {
      out.push_back(' ');
    } else if (encoded[i] == '%' && i + 2 < encoded.size()) {
      int hi = hex_val(encoded[i + 1]);
      int lo = hex_val(encoded[i + 2]);
      if (hi >= 0 && lo >= 0) {
        out.push_back(static_cast<char>((hi << 4) | lo));
        i += 2;
      } else {
        out.push_back(encoded[i]);
      }
    } else {
      out.push_back(encoded[i]);
    }
  }
  return out;
}

std::string url_encode(std::string_view raw) {
  static constexpr char kHex[] = "0123456789ABCDEF";
  std::string out;
  out.reserve(raw.size());
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~' || c == ':' || c == ',') {
      out.push_back(static_cast<char>(c));
    } else {
      out.push_back('%');
      out.push_back(kHex[(c >> 4) & 0xF]);
      out.push_back(kHex[c & 0xF]);
    }
  }
  return out;
}

NavigationRequest parse_navigation_uri(std::string_view uri) {
  NavigationRequest req;
  std::string s = trim(uri);
  if (!s.empty() && s[0] == '#') s.erase(0, 1);
  if (!s.empty() && s[0] == '/') s.erase(0, 1);

  std::string path = s;
  std::string query;
  const size_t q = s.find('?');
  if (q != std::string::npos) {
    path = s.substr(0, q);
    query = s.substr(q + 1);
  }
  const size_t slash = path.find('/');
  req.screen_id = to_lower(slash == std::string::npos ? path : path.substr(0, slash));

  size_t pos = 0;
  while (pos < query.size()) {
    size_t amp = query.find('&', pos);
    if (amp == std::string::npos) amp = query.size();
    std::string_view pair = std::string_view(query).substr(pos, amp - pos);
    if (!pair.empty()) {
      size_t eq = pair.find('=');
      if (eq == std::string_view::npos) {
        req.params[url_decode(pair)] = "";
      } else {
        req.params[url_decode(pair.substr(0, eq))] = url_decode(pair.substr(eq + 1));
      }
    }
    pos = amp + 1;
  }
  return req;
}

std::string format_navigation_uri(const NavigationRequest& req) {
  std::ostringstream oss;
  oss << "#/" << req.screen_id;
  bool first = true;
  for (const auto& [k, v] : req.params) {
    oss << (first ? "?" : "&") << url_encode(k) << "=" << url_encode(v);
    first = false;
  }
  return oss.str();
}

std::string validate_output_dir(std::string_view out_dir) {
  std::string trimmed = trim(out_dir);
  if (trimmed.empty()) return "";
  std::string norm = to_lower(trimmed);
  std::replace(norm.begin(), norm.end(), '\\', '/');
  if (norm.find("..") != std::string::npos) {
    return "Output folder cannot contain '..' path segments.";
  }
  if (norm.find("/downloads/data") != std::string::npos || norm.rfind("~/downloads/data", 0) == 0) {
    return "Output folder cannot be under ~/Downloads/Data.";
  }
  if (norm.find("rogue-play-datasets") != std::string::npos) {
    return "Output folder cannot be under Rogue-Play-Datasets (read-only dataset root).";
  }
  // Reject any path segment equal to "game".
  std::string padded = "/" + norm + "/";
  if (padded.find("/game/") != std::string::npos) {
    return "Dashboard outputs must not be written into game/.";
  }
  return "";
}

}  // namespace rp::dashboard
