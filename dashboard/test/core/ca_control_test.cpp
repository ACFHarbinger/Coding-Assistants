// CA-only core checks: the CA data root (mirrors control/src/agents/paths.py), the
// /health recogniser, and the names that keep this dashboard apart from Rogue Play's.

#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <optional>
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
  check(!ca::is_control_health(R"({"ok": "false", "service": "ca-control"})"),
        "string ok refused");
  check(!ca::is_control_health(R"({"ok": 1, "service": "ca-control"})"), "numeric ok refused");

  // Reply framing: Content-Length, chunked, or (neither) until the peer closes.
  const std::string head = "HTTP/1.1 200 OK\r\n";
  check(!ca::http_body_if_complete(head + "Content-Length: 5\r\n", false).has_value(),
        "headers not finished");
  check(!ca::http_body_if_complete(head + "Content-Length: 5\r\n\r\nabc", false).has_value(),
        "short Content-Length body waits");
  check(ca::http_body_if_complete(head + "content-length: 3\r\n\r\nabcdef", false) ==
            std::optional<std::string>("abc"),
        "Content-Length body cut at its length (header name in any case)");
  check(!ca::http_body_if_complete(head + "Content-Length: x\r\n\r\nabc", true).has_value(),
        "bad Content-Length refused");
  const std::string chunked = head + "Transfer-Encoding: chunked\r\n\r\n";
  check(!ca::http_body_if_complete(chunked + "3\r\nabc\r\n", false).has_value(),
        "chunked body waits for its last chunk");
  check(ca::http_body_if_complete(chunked + "3\r\nabc\r\nA;x=1\r\n0123456789\r\n0\r\n\r\n",
                                  false) == std::optional<std::string>("abc0123456789"),
        "chunked body decoded (hex size, extension)");
  check(!ca::http_body_if_complete(chunked + "zz\r\nabc\r\n0\r\n\r\n", true).has_value(),
        "bad chunk size refused");
  check(!ca::http_body_if_complete(head + "\r\n{}", false).has_value(),
        "unframed body waits for EOF");
  check(ca::http_body_if_complete(head + "\r\n{}", true) == std::optional<std::string>("{}"),
        "unframed body complete at EOF");

  // Control URL: CA_CONTROL_URL wins when valid, on any port (8877 only through a setting).
  const std::string form_url = "http://127.0.0.1:8878";
  std::string warning;
  check(ca::choose_control_url("", form_url, &warning) == form_url && warning.empty(),
        "no CA_CONTROL_URL: form URL");
  check(ca::choose_control_url("http://127.0.0.1:9100", form_url, &warning) ==
                "http://127.0.0.1:9100" && warning.empty(),
        "loopback CA_CONTROL_URL used");
  check(ca::choose_control_url("http://127.0.0.1:8877", form_url, &warning) ==
                "http://127.0.0.1:8877" && warning.empty(),
        "CA_CONTROL_URL on 8877 is a setting like any other");
  check(ca::choose_control_url("http://example.com:9100", form_url, &warning) ==
                "http://example.com:9100" && warning.empty(),
        "non-loopback CA_CONTROL_URL used (the Server screen warns)");
  check(ca::choose_control_url("ftp://127.0.0.1:9100", form_url, &warning) == form_url &&
            !warning.empty(),
        "invalid CA_CONTROL_URL ignored with a warning");
  check(ca::choose_control_url("http://127.0.0.1:9100/api", form_url, &warning) == form_url &&
            !warning.empty(),
        "CA_CONTROL_URL with a path ignored");
  // Only the screenshot and live-test programs refuse the former Rogue Play port.
  check(!ca::control_port_refusal(8877).empty() && ca::control_port_refusal(8878).empty(),
        "screenshot programs refuse port 8877");

  // Accounts: the control server's store and token variable.
  check(std::string(ca::kAccountsDir) == "control" &&
            std::string(ca::kAccountsFile) == "accounts.json",
        "accounts store is <root>/control/accounts.json");
  check(std::string(ca::kDashboardTokenEnv) == "CA_DASHBOARD_TOKEN", "CA token env var");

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
