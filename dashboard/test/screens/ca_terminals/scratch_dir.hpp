#pragma once

// A temp dir for one ca_terminals test program, removed when the guard goes out of scope:
// on every return path, a skip included. Declare it first in main() so it is removed last,
// after QApplication and the PTY children that may still have it as their cwd.

#include <stdlib.h>

#include <filesystem>
#include <string>
#include <system_error>

namespace rp::dashboard::test {

class ScratchDir {
 public:
  // <tmp>/<prefix>XXXXXX, made by mkdtemp (mode 0700). path() is empty when that failed.
  explicit ScratchDir(const std::string& prefix) {
    std::string pattern = (std::filesystem::temp_directory_path() / (prefix + "XXXXXX")).string();
    if (::mkdtemp(pattern.data()) != nullptr) path_ = pattern;
  }
  ~ScratchDir() {
    if (path_.empty()) return;
    std::error_code ignored;
    std::filesystem::remove_all(path_, ignored);
  }
  ScratchDir(const ScratchDir&) = delete;
  ScratchDir& operator=(const ScratchDir&) = delete;

  bool ok() const { return !path_.empty(); }
  const std::filesystem::path& path() const { return path_; }

 private:
  std::filesystem::path path_;
};

}  // namespace rp::dashboard::test
