#include "dashboard/core/settings_store.hpp"

#include <chrono>
#include <cstdio>
#include <fcntl.h>
#include <fstream>
#include <sstream>
#include <sys/stat.h>
#include <unistd.h>

namespace rp::dashboard {

namespace {

std::string json_escape(std::string_view raw) {
  std::string out;
  out.reserve(raw.size() + 2);
  out.push_back('"');
  for (unsigned char c : raw) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned int>(c));
          out += buf;
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  out.push_back('"');
  return out;
}

bool parse_flat_json_object(const std::string& text, std::map<std::string, std::string>& out) {
  size_t i = 0;
  auto skip_ws = [&]() {
    while (i < text.size() &&
           (text[i] == ' ' || text[i] == '\t' || text[i] == '\n' || text[i] == '\r')) {
      ++i;
    }
  };
  auto parse_str = [&](std::string& dst) -> bool {
    skip_ws();
    if (i >= text.size() || text[i] != '"') return false;
    ++i;
    dst.clear();
    while (i < text.size()) {
      char c = text[i++];
      if (c == '"') return true;
      if (c == '\\' && i < text.size()) {
        char esc = text[i++];
        switch (esc) {
          case '"': dst.push_back('"'); break;
          case '\\': dst.push_back('\\'); break;
          case '/': dst.push_back('/'); break;
          case 'n': dst.push_back('\n'); break;
          case 'r': dst.push_back('\r'); break;
          case 't': dst.push_back('\t'); break;
          default: dst.push_back(esc); break;
        }
      } else {
        dst.push_back(c);
      }
    }
    return false;
  };

  skip_ws();
  if (i >= text.size() || text[i] != '{') return false;
  ++i;
  skip_ws();
  if (i < text.size() && text[i] == '}') {
    ++i;
    return true;
  }

  std::map<std::string, std::string> parsed;
  while (true) {
    std::string key;
    if (!parse_str(key)) return false;
    skip_ws();
    if (i >= text.size() || text[i] != ':') return false;
    ++i;
    std::string val;
    if (!parse_str(val)) return false;
    parsed[std::move(key)] = std::move(val);
    skip_ws();
    if (i >= text.size()) return false;
    if (text[i] == '}') {
      ++i;
      out = std::move(parsed);
      return true;
    }
    if (text[i] != ',') return false;
    ++i;
  }
}

}  // namespace

SettingsStore::SettingsStore(std::filesystem::path file_path) : path_(std::move(file_path)) {}

std::filesystem::path SettingsStore::default_path(const std::filesystem::path& data_root) {
  return data_root / "dashboard" / "native_settings.json";
}

bool SettingsStore::load() {
  std::error_code ec;
  if (!std::filesystem::exists(path_, ec)) {
    values_.clear();
    return false;
  }
  std::ifstream in(path_);
  if (!in) {
    values_.clear();
    return false;
  }
  std::ostringstream buf;
  buf << in.rdbuf();
  std::map<std::string, std::string> parsed;
  if (!parse_flat_json_object(buf.str(), parsed)) {
    values_.clear();
    return false;
  }
  values_ = std::move(parsed);
  return true;
}

bool SettingsStore::save() const {
  std::error_code ec;
  if (path_.has_parent_path()) {
    std::filesystem::create_directories(path_.parent_path(), ec);
    if (ec) return false;
  }

  std::ostringstream oss;
  oss << "{\n";
  bool first = true;
  for (const auto& [k, v] : values_) {
    if (!first) oss << ",\n";
    first = false;
    oss << "  " << json_escape(k) << ": " << json_escape(v);
  }
  oss << "\n}\n";
  const std::string payload = oss.str();

  const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
  const std::filesystem::path tmp_path =
      path_.string() + "." + std::to_string(::getpid()) + "." + std::to_string(stamp) + ".tmp";

  const int fd = ::open(tmp_path.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
  if (fd < 0) return false;
  ::fchmod(fd, 0600);

  const char* ptr = payload.data();
  size_t remaining = payload.size();
  bool write_ok = true;
  while (remaining > 0) {
    const ssize_t n = ::write(fd, ptr, remaining);
    if (n <= 0) {
      write_ok = false;
      break;
    }
    ptr += n;
    remaining -= static_cast<size_t>(n);
  }
  if (write_ok && ::fsync(fd) != 0) write_ok = false;
  ::close(fd);

  if (!write_ok) {
    ::unlink(tmp_path.c_str());
    return false;
  }
  if (::rename(tmp_path.c_str(), path_.c_str()) != 0) {
    ::unlink(tmp_path.c_str());
    return false;
  }
  return true;
}

std::string SettingsStore::get_string(const std::string& key, std::string_view fallback) const {
  const auto it = values_.find(key);
  return it == values_.end() ? std::string(fallback) : it->second;
}

int SettingsStore::get_int(const std::string& key, int fallback) const {
  const auto it = values_.find(key);
  if (it == values_.end()) return fallback;
  try {
    size_t consumed = 0;
    int val = std::stoi(it->second, &consumed);
    return consumed == it->second.size() ? val : fallback;
  } catch (...) {
    return fallback;
  }
}

bool SettingsStore::get_bool(const std::string& key, bool fallback) const {
  const auto it = values_.find(key);
  if (it == values_.end()) return fallback;
  if (it->second == "true" || it->second == "1") return true;
  if (it->second == "false" || it->second == "0") return false;
  return fallback;
}

void SettingsStore::set_string(const std::string& key, std::string value) {
  values_[key] = std::move(value);
}

void SettingsStore::set_int(const std::string& key, int value) {
  values_[key] = std::to_string(value);
}

void SettingsStore::set_bool(const std::string& key, bool value) {
  values_[key] = value ? "true" : "false";
}

void SettingsStore::remove(const std::string& key) {
  values_.erase(key);
}

bool SettingsStore::contains(const std::string& key) const {
  return values_.find(key) != values_.end();
}

}  // namespace rp::dashboard
