#include "dashboard/core/layout_keys.hpp"

#include <algorithm>
#include <cctype>
#include <set>

#include "dashboard/core/url_policy.hpp"

namespace rp::dashboard {

namespace {

std::string to_lower_ascii(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

bool has_control_char(std::string_view sv) {
  for (unsigned char c : sv) {
    if (c < 0x20 || c == 0x7f) return true;
  }
  return false;
}

bool is_valid_screen_id(std::string_view id) {
  if (id.empty() || id.size() > 64) return false;
  for (unsigned char c : id) {
    if (!std::isalnum(c) && c != '-' && c != '_') return false;
  }
  return true;
}

bool is_sensitive_key(const std::string& lower_key) {
  static constexpr const char* kSensitive[] = {
      "token", "auth", "secret", "password", "passwd", "cookie", "credential", "apikey", "api_key",
      "session",
  };
  for (const char* s : kSensitive) {
    if (lower_key.find(s) != std::string::npos) return true;
  }
  return false;
}

bool is_allowlisted_route_key(const std::string& lower_key) {
  static const std::set<std::string> kAllowed = {
      "a",      "b",      "board",  "dir",  "filter", "inputs", "library", "mode",
      "open",   "pack",   "path",   "pin",  "q",      "query",  "root",    "run",
      "set",    "sort",   "source", "status", "tab",  "view",   "who",     "worktree",
  };
  return kAllowed.count(lower_key) > 0;
}

bool looks_like_absolute_fs_path(std::string_view value) {
  if (value.empty()) return false;
  if (value[0] == '/' || value[0] == '\\' || value[0] == '~') return true;
  // Windows drive-letter path, e.g. C:\ or C:/
  if (value.size() >= 3 && std::isalpha(static_cast<unsigned char>(value[0])) && value[1] == ':' &&
      (value[2] == '/' || value[2] == '\\')) {
    return true;
  }
  // file:// URI
  if (value.size() >= 7 && to_lower_ascii(value.substr(0, 7)) == "file://") {
    return true;
  }
  return false;
}

bool has_parent_traversal(std::string_view value) {
  if (value.find("..") == std::string_view::npos) return false;
  // Reject ".." as the whole value or any path segment separated by / or \.
  size_t pos = 0;
  while (pos <= value.size()) {
    size_t sep = value.find_first_of("/\\", pos);
    if (sep == std::string_view::npos) sep = value.size();
    if (value.substr(pos, sep - pos) == "..") return true;
    if (sep == value.size()) break;
    pos = sep + 1;
  }
  return false;
}

}  // namespace

std::string sanitize_layout_segment(std::string_view raw) {
  std::string out;
  out.reserve(raw.size());
  bool prev_sep = false;
  for (unsigned char c : raw) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
      prev_sep = false;
    } else if (c == '-') {
      if (!out.empty() && !prev_sep) {
        out.push_back('-');
        prev_sep = true;
      }
    } else if (c == '_' || std::isspace(c) || c == '.' || c == ':') {
      if (!out.empty() && !prev_sep) {
        out.push_back('_');
        prev_sep = true;
      }
    } else {
      // Slashes, backslashes, punctuation: separate tokens without leaking path separators.
      if (!out.empty() && !prev_sep) {
        out.push_back('_');
        prev_sep = true;
      }
    }
  }
  while (!out.empty() && (out.back() == '_' || out.back() == '-')) {
    out.pop_back();
  }
  if (out.empty()) return "default";
  if (out.size() > 64) out.resize(64);
  return out;
}

std::string layout_root_group() { return "layout"; }
std::string window_geometry_key() { return "layout/window/geometry"; }
std::string window_state_key() { return "layout/window/state"; }
std::string last_route_key() { return "layout/nav/last_route"; }
std::string nav_filter_key() { return "layout/nav/filter"; }

std::string splitter_key(std::string_view screen_id, std::string_view splitter_name) {
  return "layout/splitters/" + sanitize_layout_segment(screen_id) + "/" +
         sanitize_layout_segment(splitter_name);
}

std::string screen_filter_key(std::string_view screen_id, std::string_view filter_name) {
  return "layout/screens/" + sanitize_layout_segment(screen_id) + "/filter/" +
         sanitize_layout_segment(filter_name);
}

std::string screen_sort_key(std::string_view screen_id, std::string_view sort_name) {
  return "layout/screens/" + sanitize_layout_segment(screen_id) + "/sort/" +
         sanitize_layout_segment(sort_name);
}

std::string screen_pref_key(std::string_view screen_id, std::string_view pref_name) {
  return "layout/screens/" + sanitize_layout_segment(screen_id) + "/pref/" +
         sanitize_layout_segment(pref_name);
}

bool is_safe_route_param(std::string_view key, std::string_view value) {
  if (key.empty() || key.size() > 64 || value.size() > 512) return false;
  if (has_control_char(key) || has_control_char(value)) return false;

  const std::string lower_key = to_lower_ascii(key);
  if (is_sensitive_key(lower_key)) return false;
  if (!is_allowlisted_route_key(lower_key)) return false;
  if (has_parent_traversal(value)) return false;

  // Never persist raw local filesystem paths on path-like route arguments;
  // root-scoped relative paths or "root:rel/path" media refs are allowed.
  if (lower_key == "path" || lower_key == "dir" || lower_key == "a" || lower_key == "b" ||
      lower_key == "source" || lower_key == "inputs") {
    if (looks_like_absolute_fs_path(value)) return false;
  }
  return true;
}

std::optional<NavigationRequest> sanitize_persisted_route(const NavigationRequest& req) {
  if (!is_valid_screen_id(req.screen_id)) return std::nullopt;
  NavigationRequest clean;
  clean.screen_id = to_lower_ascii(req.screen_id);
  for (const auto& [k, v] : req.params) {
    if (is_safe_route_param(k, v) && !v.empty()) {
      clean.params[to_lower_ascii(k)] = v;
    }
  }
  return clean;
}

std::string format_persisted_route(const NavigationRequest& req) {
  const auto safe = sanitize_persisted_route(req);
  if (!safe.has_value()) return {};
  return format_navigation_uri(*safe);
}

std::optional<NavigationRequest> parse_persisted_route(std::string_view raw) {
  if (raw.empty() || raw.size() > 2048 || has_control_char(raw)) return std::nullopt;
  const NavigationRequest parsed = parse_navigation_uri(raw);
  return sanitize_persisted_route(parsed);
}

}  // namespace rp::dashboard
