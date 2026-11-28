#pragma once

#include <filesystem>
#include <map>
#include <string>
#include <string_view>

namespace rp::dashboard {

// Qt-free persistent JSON settings store (`<data_root>/dashboard/native_settings.json`).
// Writes atomically via a sibling `.tmp` file with mode 0600 and falls back
// cleanly to defaults when the file is missing or corrupt.
class SettingsStore {
 public:
  explicit SettingsStore(std::filesystem::path file_path);

  const std::filesystem::path& path() const { return path_; }

  // Loads settings from disk. Returns true if a valid file was loaded;
  // missing or corrupt files keep clean empty defaults and return false.
  bool load();

  // Atomically persists settings to disk.
  bool save() const;

  std::string get_string(const std::string& key, std::string_view fallback = "") const;
  int get_int(const std::string& key, int fallback = 0) const;
  bool get_bool(const std::string& key, bool fallback = false) const;

  void set_string(const std::string& key, std::string value);
  void set_int(const std::string& key, int value);
  void set_bool(const std::string& key, bool value);
  void remove(const std::string& key);
  bool contains(const std::string& key) const;
  size_t size() const { return values_.size(); }

  static std::filesystem::path default_path(const std::filesystem::path& data_root);

 private:
  std::filesystem::path path_;
  std::map<std::string, std::string> values_;
};

}  // namespace rp::dashboard
