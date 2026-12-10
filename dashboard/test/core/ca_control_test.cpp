// CA-only core checks: the CA data root (mirrors control/src/agents/paths.py), the
// /health recogniser, and the names that keep this dashboard apart from Rogue Play's.

#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>

#include "core/ca_control.hpp"
#include "core/server_config.hpp"

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

}  // namespace

int main() {
  namespace ca = rp::dashboard::ca;
  using std::filesystem::path;

  // Data root: CA_HOME wins and is used as given; else <ROGUE_PLAY_DATA>/ca.
  check(ca::resolve_data_root("/tmp/ca-home", "/tmp/rp") == path("/tmp/ca-home"),
        "CA_HOME wins over ROGUE_PLAY_DATA");
  check(ca::resolve_data_root("  /tmp/ca-home  ", "") == path("/tmp/ca-home"),
        "CA_HOME is trimmed");
  check(ca::resolve_data_root("~/x", "") == path("~/x"), "CA_HOME gets no ~ expansion");
  check(ca::resolve_data_root("   ", "/tmp/rp") == path("/tmp/rp/ca"),
        "blank CA_HOME falls back to <ROGUE_PLAY_DATA>/ca");
  const char* home = std::getenv("HOME");
  if (home != nullptr && home[0] != '\0') {
    check(ca::resolve_data_root("", "~/rpd") == path(home) / "rpd" / "ca",
          "ROGUE_PLAY_DATA gets ~ expansion");
    check(ca::resolve_data_root("", "") == path(home) / "RoguePlay-Data" / "ca",
          "default root is ~/RoguePlay-Data/ca");
  }

  // /health recogniser.
  check(ca::is_control_health(R"({"ok": true, "service": "ca-control"})"), "ok + ca-control");
  check(ca::is_control_health(R"({"service":"ca-control","version":"0.1"})"), "no ok field");
  check(!ca::is_control_health(R"({"ok": false, "service": "ca-control"})"), "ok false refused");
  check(!ca::is_control_health(R"({"ok": true, "service": "rogue-play-dashboard"})"),
        "Rogue Play's control server refused");
  check(!ca::is_control_health(R"({"ok": true})"), "missing service refused");
  check(!ca::is_control_health(R"({"service": ["ca-control"]})"), "non-string service refused");
  check(!ca::is_control_health(R"(["ca-control"])"), "array body refused");
  check(!ca::is_control_health("<html>ca-control</html>"), "HTML refused");
  check(!ca::is_control_health(""), "empty body refused");

  // Never Rogue Play's port or names.
  check(ca::kDefaultControlPort == 8878 && ca::kRoguePlayControlPort == 8877, "ports");
  check(std::string(ca::kOrganizationName) != "RoguePlay" &&
            std::string(ca::kApplicationName) != "rogue-play-dashboard",
        "QSettings names differ from Rogue Play's");
  check(rp::dashboard::server_pid_file_path(ca::resolve_data_root("/tmp/ca-home", "")) ==
            path("/tmp/ca-home/dashboard/control_server.pid"),
        "PID file lives under the CA root");

  std::cout << "ca_control_tests: " << g_checks - g_failures << "/" << g_checks << " passed\n";
  return g_failures == 0 ? 0 : 1;
}
