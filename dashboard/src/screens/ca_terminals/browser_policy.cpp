#include "browser_policy.hpp"

#include <arpa/inet.h>

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <vector>

namespace rp::dashboard::ca_terminals {

namespace {

bool is_special(const std::string& scheme) {
  return scheme == "https" || scheme == "http" || scheme == "ws" || scheme == "wss" ||
         scheme == "ftp" || scheme == "file";
}

std::string lower(std::string s) {
  for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return s;
}

int hex_value(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

std::string percent_decode(const std::string& s) {
  std::string out;
  for (std::size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '%' && i + 2 < s.size() && hex_value(s[i + 1]) >= 0 && hex_value(s[i + 2]) >= 0) {
      out += static_cast<char>(hex_value(s[i + 1]) * 16 + hex_value(s[i + 2]));
      i += 2;
    } else {
      out += s[i];
    }
  }
  return out;
}

// WHATWG IPv4 number: decimal, 0x hex or 0-prefixed octal. nullopt when invalid.
std::optional<uint64_t> ipv4_number(const std::string& part) {
  std::string digits = part;
  int base = 10;
  if (digits.size() >= 2 && digits[0] == '0' && (digits[1] == 'x' || digits[1] == 'X')) {
    digits = digits.substr(2);
    base = 16;
  } else if (digits.size() >= 2 && digits[0] == '0') {
    digits = digits.substr(1);
    base = 8;
  }
  if (digits.empty()) return 0;
  uint64_t value = 0;
  for (char c : digits) {
    const int d = hex_value(c);
    if (d < 0 || d >= base) return std::nullopt;
    value = value * static_cast<uint64_t>(base) + static_cast<uint64_t>(d);
    if (value > 0xFFFFFFFFFFull) return std::nullopt;  // far past any valid address
  }
  return value;
}

std::vector<std::string> split(const std::string& s, char sep) {
  std::vector<std::string> out;
  std::size_t start = 0;
  while (true) {
    const std::size_t at = s.find(sep, start);
    out.push_back(s.substr(start, at == std::string::npos ? std::string::npos : at - start));
    if (at == std::string::npos) return out;
    start = at + 1;
  }
}

bool ends_in_number(const std::string& host) {
  std::vector<std::string> parts = split(host, '.');
  if (parts.back().empty()) {
    if (parts.size() == 1) return false;
    parts.pop_back();
  }
  const std::string& last = parts.back();
  if (!last.empty() && std::all_of(last.begin(), last.end(), [](char c) { return c >= '0' && c <= '9'; })) {
    return true;
  }
  return last.size() >= 2 && last[0] == '0' && (last[1] == 'x' || last[1] == 'X') &&
         std::all_of(last.begin() + 2, last.end(), [](char c) { return hex_value(c) >= 0; });
}

bool parse_ipv4(const std::string& host, unsigned char out[4]) {
  std::vector<std::string> parts = split(host, '.');
  if (parts.back().empty() && parts.size() > 1) parts.pop_back();
  if (parts.size() > 4) return false;
  std::vector<uint64_t> numbers;
  for (const std::string& part : parts) {
    if (part.empty()) return false;
    auto n = ipv4_number(part);
    if (!n) return false;
    numbers.push_back(*n);
  }
  for (std::size_t i = 0; i + 1 < numbers.size(); ++i) {
    if (numbers[i] > 255) return false;
  }
  const uint64_t limit = 1ull << (8 * (5 - numbers.size()));
  if (numbers.back() >= limit) return false;
  uint64_t value = numbers.back();
  for (std::size_t i = 0; i + 1 < numbers.size(); ++i) value += numbers[i] << (8 * (3 - i));
  for (int i = 0; i < 4; ++i) out[i] = static_cast<unsigned char>((value >> (8 * (3 - i))) & 0xFF);
  return true;
}

bool ipv4_blocked(const unsigned char a[4]) {
  if (a[0] == 127) return true;                                        // loopback
  if (a[0] == 10 || (a[0] == 172 && (a[1] & 0xF0) == 16) ||            // private
      (a[0] == 192 && a[1] == 168)) {
    return true;
  }
  if (a[0] == 169 && a[1] == 254) return true;                         // link-local
  if (a[0] == 0 && a[1] == 0 && a[2] == 0 && a[3] == 0) return true;   // unspecified
  if (a[0] >= 224 && a[0] <= 239) return true;                         // multicast
  if (a[0] == 255 && a[1] == 255 && a[2] == 255 && a[3] == 255) return true;  // broadcast
  if ((a[0] == 192 && a[1] == 0 && a[2] == 2) || (a[0] == 198 && a[1] == 51 && a[2] == 100) ||
      (a[0] == 203 && a[1] == 0 && a[2] == 113)) {
    return true;                                                       // documentation
  }
  return false;
}

bool ipv6_blocked(const unsigned char b[16]) {
  const bool first80_zero = std::all_of(b, b + 10, [](unsigned char x) { return x == 0; });
  if (first80_zero && b[10] == 0xFF && b[11] == 0xFF) return true;  // IPv4-mapped
  const bool first120_zero = std::all_of(b, b + 15, [](unsigned char x) { return x == 0; });
  if (first120_zero && (b[15] == 1 || b[15] == 0)) return true;      // loopback, unspecified
  if (b[0] == 0xFF) return true;                                     // multicast
  if ((b[0] & 0xFE) == 0xFC) return true;                            // unique local
  if (b[0] == 0xFE && (b[1] & 0xC0) == 0x80) return true;            // unicast link-local
  return false;
}

}  // namespace

std::optional<ParsedUrl> parse_url(const std::string& raw_in) {
  std::string raw;
  for (char c : raw_in) {
    if (c != '\t' && c != '\n' && c != '\r') raw += c;
  }
  const auto not_space = [](char c) { return static_cast<unsigned char>(c) > 0x20; };
  const auto begin = std::find_if(raw.begin(), raw.end(), not_space);
  const auto end = std::find_if(raw.rbegin(), raw.rend(), not_space).base();
  raw = begin < end ? std::string(begin, end) : std::string();

  const std::size_t colon = raw.find(':');
  if (colon == std::string::npos || colon == 0 || !std::isalpha(static_cast<unsigned char>(raw[0]))) {
    return std::nullopt;
  }
  for (std::size_t i = 1; i < colon; ++i) {
    const char c = raw[i];
    if (!std::isalnum(static_cast<unsigned char>(c)) && c != '+' && c != '-' && c != '.') {
      return std::nullopt;
    }
  }
  ParsedUrl url;
  url.scheme = lower(raw.substr(0, colon));
  if (!is_special(url.scheme)) return url;  // opaque: only the scheme matters to the rules

  std::size_t pos = colon + 1;
  while (pos < raw.size() && (raw[pos] == '/' || raw[pos] == '\\')) ++pos;
  const std::size_t auth_end = raw.find_first_of("/\\?#", pos);
  std::string authority = raw.substr(pos, auth_end == std::string::npos ? std::string::npos
                                                                         : auth_end - pos);
  if (const std::size_t at = authority.rfind('@'); at != std::string::npos) {
    const std::string userinfo = authority.substr(0, at);
    const std::size_t sep = userinfo.find(':');
    const std::string user = userinfo.substr(0, sep);
    const std::string pass = sep == std::string::npos ? std::string() : userinfo.substr(sep + 1);
    url.has_credentials = !user.empty() || !pass.empty();
    authority = authority.substr(at + 1);
  }

  std::string host;
  std::string port;
  if (!authority.empty() && authority[0] == '[') {
    const std::size_t close = authority.find(']');
    if (close == std::string::npos) return std::nullopt;
    host = authority.substr(0, close + 1);
    const std::string rest = authority.substr(close + 1);
    if (!rest.empty()) {
      if (rest[0] != ':') return std::nullopt;
      port = rest.substr(1);
    }
    const std::string inside = host.substr(1, host.size() - 2);
    if (::inet_pton(AF_INET6, inside.c_str(), url.ipv6) != 1) return std::nullopt;
    url.host_is_ipv6 = true;
    char text[INET6_ADDRSTRLEN] = {0};
    ::inet_ntop(AF_INET6, url.ipv6, text, sizeof text);
    host = std::string("[") + text + "]";
  } else {
    const std::size_t pc = authority.rfind(':');
    host = authority.substr(0, pc);
    if (pc != std::string::npos) port = authority.substr(pc + 1);
    host = lower(percent_decode(host));
    for (char c : host) {
      const auto u = static_cast<unsigned char>(c);
      if (u >= 0x80) return std::nullopt;  // IDNA is not done here: refuse
      if (u <= 0x20 || u == 0x7F || std::string("#%/:<>?@[\\]^|").find(c) != std::string::npos) {
        return std::nullopt;
      }
    }
    if (host.empty()) return std::nullopt;
    if (ends_in_number(host)) {
      if (!parse_ipv4(host, url.ipv4)) return std::nullopt;
      url.host_is_ipv4 = true;
      host = std::to_string(url.ipv4[0]) + "." + std::to_string(url.ipv4[1]) + "." +
             std::to_string(url.ipv4[2]) + "." + std::to_string(url.ipv4[3]);
    }
  }
  if (!port.empty()) {
    if (!std::all_of(port.begin(), port.end(), [](char c) { return c >= '0' && c <= '9'; })) {
      return std::nullopt;
    }
    if (port.size() > 5 || std::stoul(port) > 65535) return std::nullopt;
  }
  url.host = host;
  return url;
}

bool host_blocked(const ParsedUrl& url) {
  std::string host = url.host;
  while (!host.empty() && host.back() == '.') host.pop_back();
  host.erase(std::remove_if(host.begin(), host.end(), [](char c) { return c == '[' || c == ']'; }),
             host.end());
  host = lower(host);
  const auto ends_with = [&](const std::string& suffix) {
    return host.size() >= suffix.size() &&
           host.compare(host.size() - suffix.size(), suffix.size(), suffix) == 0;
  };
  if (host.empty() || host == "localhost" || ends_with(".localhost") || host == "tauri.localhost" ||
      ends_with(".tauri.localhost")) {
    return true;
  }
  if (url.host_is_ipv4) return ipv4_blocked(url.ipv4);
  if (url.host_is_ipv6) return ipv6_blocked(url.ipv6);
  return false;
}

bool navigation_allowed(const ParsedUrl& url) {
  return url.scheme == "https" && !url.has_credentials && !url.host.empty() && !host_blocked(url);
}

bool navigation_allowed(const std::string& url) {
  auto parsed = parse_url(url);
  return parsed && navigation_allowed(*parsed);
}

std::optional<std::string> browser_url_error(const std::string& raw) {
  const auto not_space = [](char c) { return !std::isspace(static_cast<unsigned char>(c)); };
  const auto begin = std::find_if(raw.begin(), raw.end(), not_space);
  const auto end = std::find_if(raw.rbegin(), raw.rend(), not_space).base();
  const std::string trimmed = begin < end ? std::string(begin, end) : std::string();
  if (trimmed.empty() || trimmed.size() > 2048) return std::string(kBrowserPaneUrlError);
  if (!navigation_allowed(trimmed)) return std::string(kBrowserPaneUrlError);
  return std::nullopt;
}

std::optional<std::string> pane_label_error(const std::string& leaf_id) {
  const bool ok = !leaf_id.empty() && leaf_id.size() <= 64 &&
                  std::all_of(leaf_id.begin(), leaf_id.end(), [](char c) {
                    return std::isalnum(static_cast<unsigned char>(c)) || c == '-' || c == '_';
                  });
  if (ok) return std::nullopt;
  return std::string("browser pane id is invalid");
}

BrowserUrlPolicy default_browser_policy() {
  return {[](const std::string& url) { return browser_url_error(url); },
          [](const std::string& url) { return navigation_allowed(url); }};
}

bool host_is_loopback(const ParsedUrl& url) {
  std::string host = url.host;
  while (!host.empty() && host.back() == '.') host.pop_back();
  host.erase(std::remove_if(host.begin(), host.end(), [](char c) { return c == '[' || c == ']'; }),
             host.end());
  host = lower(host);
  const auto ends_with = [&](const std::string& suffix) {
    return host.size() >= suffix.size() &&
           host.compare(host.size() - suffix.size(), suffix.size(), suffix) == 0;
  };
  if (host == "localhost" || ends_with(".localhost")) return true;
  if (url.host_is_ipv4 && url.ipv4[0] == 127) return true;
  if (url.host_is_ipv6) {
    const bool first120_zero = std::all_of(url.ipv6, url.ipv6 + 15, [](unsigned char x) { return x == 0; });
    if (first120_zero && url.ipv6[15] == 1) return true;
  }
  return false;
}

bool web_harness_navigation_allowed(const std::string& raw) {
  auto parsed = parse_url(raw);
  if (!parsed) return false;
  if (parsed->has_credentials) return false;
  if (parsed->scheme != "http" && parsed->scheme != "https") return false;
  return host_is_loopback(*parsed);
}

std::optional<std::string> web_harness_url_error(const std::string& raw) {
  const auto not_space = [](char c) { return !std::isspace(static_cast<unsigned char>(c)); };
  const auto begin = std::find_if(raw.begin(), raw.end(), not_space);
  const auto end = std::find_if(raw.rbegin(), raw.rend(), not_space).base();
  const std::string trimmed = begin < end ? std::string(begin, end) : std::string();
  if (trimmed.empty() || trimmed.size() > 2048) return std::string(kWebHarnessUrlError);
  if (!web_harness_navigation_allowed(trimmed)) return std::string(kWebHarnessUrlError);
  return std::nullopt;
}

BrowserUrlPolicy web_harness_policy() {
  return {[](const std::string& url) { return web_harness_url_error(url); },
          [](const std::string& url) { return web_harness_navigation_allowed(url); }};
}

std::optional<std::string> page_navigation_error(const BrowserUrlPolicy& policy, const std::string& url) {
  if (policy.follow && policy.follow(url)) return std::nullopt;
  if (policy.open) {
    if (auto error = policy.open(url)) return error;
  }
  return std::string(kBrowserPaneUrlError);
}

}  // namespace rp::dashboard::ca_terminals
