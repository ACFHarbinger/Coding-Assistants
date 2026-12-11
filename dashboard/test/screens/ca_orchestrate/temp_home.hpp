#pragma once

// A throwaway HOME for one ca_orchestrate test or tool main. It makes <tmp>/<prefix>XXXXXX
// (mkdtemp, mode 0700) and points HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME and
// XDG_STATE_HOME at subdirs of it, so a bare QSettings or QStandardPaths never reaches the
// user's ~/.config. Declare it first in main(), before QApplication.
//
// The dir is removed on every path: by the destructor (returns, exceptions), by an atexit
// handler (std::exit), and on SIGABRT/SIGSEGV/SIGBUS/SIGFPE/SIGILL/SIGTERM/SIGINT (qFatal,
// a crash, ctest's timeout) before the signal is raised again. The signal path only calls
// rmdir(), which is async-signal-safe and enough for the empty dirs a passing run leaves;
// a crash that wrote files there leaves them. SIGKILL cannot be caught.
// Qt-free, so the core test can use it too.

#include <signal.h>
#include <stdlib.h>
#include <unistd.h>

#include <cstdio>
#include <cstring>
#include <filesystem>
#include <string>
#include <system_error>

namespace rp::dashboard::ca_orchestrate::test {

class TempHome {
 public:
  explicit TempHome(const std::string& prefix) {
    std::string pattern = (std::filesystem::temp_directory_path() / (prefix + "XXXXXX")).string();
    if (::mkdtemp(pattern.data()) == nullptr) return;
    root_ = pattern;
    std::error_code ec;
    for (const char* sub : kSubdirs) std::filesystem::create_directory(root_ / sub, ec);
    ::setenv("HOME", (root_ / "home").c_str(), 1);
    ::setenv("XDG_CONFIG_HOME", (root_ / "config").c_str(), 1);
    ::setenv("XDG_DATA_HOME", (root_ / "data").c_str(), 1);
    ::setenv("XDG_CACHE_HOME", (root_ / "cache").c_str(), 1);
    ::setenv("XDG_STATE_HOME", (root_ / "state").c_str(), 1);
    arm(root_.string());
  }
  ~TempHome() { remove_now(); }
  TempHome(const TempHome&) = delete;
  TempHome& operator=(const TempHome&) = delete;

  bool ok() const { return !root_.empty(); }
  const std::filesystem::path& root() const { return root_; }
  std::filesystem::path config_dir() const { return root_ / "config"; }
  // HOME: with QStandardPaths test mode on, QSettings writes under ~/.qttest/config here.
  std::filesystem::path home_dir() const { return root_ / "home"; }

 private:
  static constexpr const char* kSubdirs[] = {"home", "config", "data", "cache", "state"};
  static constexpr int kSignals[] = {SIGABRT, SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGTERM, SIGINT};

  // One live guard per process; the handlers read these fixed buffers only.
  static inline char armed_root_[4096] = {};
  static inline char armed_subdirs_[5][4096] = {};
  static inline bool handlers_installed_ = false;

  static void rmdir_all() {
    for (auto& sub : armed_subdirs_) {
      if (sub[0] != '\0') ::rmdir(sub);
    }
    if (armed_root_[0] != '\0') ::rmdir(armed_root_);
  }

  static void on_signal(int sig) {
    rmdir_all();
    ::signal(sig, SIG_DFL);
    ::raise(sig);
  }

  static void on_exit() {
    if (armed_root_[0] == '\0') return;
    std::error_code ignored;
    std::filesystem::remove_all(armed_root_, ignored);
    armed_root_[0] = '\0';
  }

  static void arm(const std::string& root) {
    if (root.size() + 16 >= sizeof(armed_root_)) return;
    std::snprintf(armed_root_, sizeof(armed_root_), "%s", root.c_str());
    for (size_t i = 0; i < 5; ++i) {
      std::snprintf(armed_subdirs_[i], sizeof(armed_subdirs_[i]), "%s/%s", root.c_str(), kSubdirs[i]);
    }
    if (handlers_installed_) return;
    handlers_installed_ = true;
    std::atexit(&TempHome::on_exit);
    for (int sig : kSignals) {
      struct sigaction action;
      std::memset(&action, 0, sizeof(action));
      action.sa_handler = &TempHome::on_signal;
      sigemptyset(&action.sa_mask);
      action.sa_flags = SA_RESETHAND;
      ::sigaction(sig, &action, nullptr);
    }
  }

  void remove_now() {
    if (root_.empty()) return;
    std::error_code ignored;
    std::filesystem::remove_all(root_, ignored);
    if (root_.string() == armed_root_) {
      armed_root_[0] = '\0';
      for (auto& sub : armed_subdirs_) sub[0] = '\0';
    }
    root_.clear();
  }

  std::filesystem::path root_;
};

}  // namespace rp::dashboard::ca_orchestrate::test
