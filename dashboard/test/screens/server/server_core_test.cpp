// Qt-free tests for the Server screen core (lane 29): form persistence,
// validation, uptime formatting and state labels.

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <unistd.h>

#include "screens/server/server_core.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

void test_format_uptime() {
  using rp::dashboard::server::format_uptime;
  check(format_uptime(-1) == "\xE2\x80\x94", "negative uptime renders as em dash");
  check(format_uptime(0) == "0s", "zero uptime");
  check(format_uptime(42) == "42s", "seconds only");
  check(format_uptime(65) == "1m 05s", "minutes + zero-padded seconds");
  check(format_uptime(3661) == "1h 01m 01s", "hours + minutes + seconds");
  check(format_uptime(90061) == "1d 1h 01m", "days drop seconds");
}

void test_validate_form() {
  using rp::dashboard::server::ServerFormState;
  using rp::dashboard::server::validate_server_form;

  ServerFormState ok;
  check(validate_server_form(ok).empty(), "default form is valid");

  ServerFormState localhost_form;
  localhost_form.options.host = "localhost";
  check(validate_server_form(localhost_form).empty(), "localhost is loopback");

  ServerFormState ssh;
  ssh.options.session_kind = "ssh-forwarded";
  check(validate_server_form(ssh).empty(), "ssh-forwarded session kind is allowed");

  // Any valid host is allowed (the screen warns when it is not loopback).
  for (const char* host : {"0.0.0.0", "192.168.1.20", "::", "fe80::1", "studio-box.lan"}) {
    ServerFormState any;
    any.options.host = host;
    check(validate_server_form(any).empty(), std::string("valid non-loopback host accepted: ") + host);
  }
  for (const char* host : {"", "-x", "a b", "bad_host", "[::1]"}) {
    ServerFormState bad_host;
    bad_host.options.host = host;
    check(!validate_server_form(bad_host).empty(),
          std::string("malformed host rejected: '") + host + "'");
  }

  ServerFormState bad_port;
  bad_port.options.port = 0;
  check(!validate_server_form(bad_port).empty(), "port 0 rejected");
  bad_port.options.port = 70000;
  check(!validate_server_form(bad_port).empty(), "port 70000 rejected");

  ServerFormState bad_cap;
  bad_cap.options.cpu_job_cap = 0;
  check(!validate_server_form(bad_cap).empty(), "cpu cap 0 rejected");
  bad_cap.options.cpu_job_cap = 65;
  check(!validate_server_form(bad_cap).empty(), "cpu cap 65 rejected");

  ServerFormState bad_kind;
  bad_kind.options.session_kind = "public";
  check(!validate_server_form(bad_kind).empty(), "unknown session kind rejected");
}

void test_form_round_trip(const std::filesystem::path& tmp_root) {
  using namespace rp::dashboard::server;
  const auto file = tmp_root / "server_form_settings.json";
  rp::dashboard::SettingsStore settings(file);

  ServerFormState form;
  form.options.host = "localhost";
  form.options.port = 8890;
  form.options.cpu_job_cap = 4;
  form.options.session_kind = "ssh-forwarded";
  form.auto_start = true;
  save_server_form(&settings, form);
  check(settings.contains(kKeyHost) && settings.contains(kKeyAutoStart),
        "save_server_form writes all keys");

  rp::dashboard::SettingsStore loaded(file);
  check(loaded.load(), "settings file reloads from disk");
  const ServerFormState back = load_server_form(&loaded);
  check(back.options.host == "localhost", "host round-trips");
  check(back.options.port == 8890, "port round-trips");
  check(back.options.cpu_job_cap == 4, "cpu cap round-trips");
  check(back.options.session_kind == "ssh-forwarded", "session kind round-trips");
  check(back.auto_start, "auto-start round-trips");
}

void test_load_defaults_and_garbage(const std::filesystem::path& tmp_root) {
  using namespace rp::dashboard::server;
  const auto file = tmp_root / "server_form_garbage.json";

  rp::dashboard::SettingsStore fresh(file);
  const ServerFormState defaults = load_server_form(&fresh);
  check(defaults.options.host == "127.0.0.1" && defaults.options.port == 8878 &&
            defaults.options.cpu_job_cap == 2 && defaults.options.session_kind == "loopback" &&
            !defaults.auto_start,
        "missing file yields lane defaults (auto-start off)");

  rp::dashboard::SettingsStore dirty(file);
  dirty.set_string(kKeyHost, "bad host");  // malformed: must not survive a reload
  dirty.set_int(kKeyPort, 99999);
  dirty.set_bool(kKeyAutoStart, true);
  dirty.save();
  rp::dashboard::SettingsStore reloaded(file);
  reloaded.load();
  const ServerFormState cleaned = load_server_form(&reloaded);
  check(cleaned.options.host == "127.0.0.1" && cleaned.options.port == 8878 &&
            !cleaned.auto_start,
        "invalid persisted form falls back to defaults");

  // Port 8877 (Rogue Play's former default) is only a setting now: a persisted 8877 survives.
  const auto legacy_file = tmp_root / "server_form_legacy_port.json";
  rp::dashboard::SettingsStore legacy(legacy_file);
  legacy.set_int(kKeyPort, 8877);
  legacy.save();
  rp::dashboard::SettingsStore legacy_reloaded(legacy_file);
  legacy_reloaded.load();
  check(load_server_form(&legacy_reloaded).options.port == 8877,
        "a persisted port 8877 is a valid setting and survives a reload");

  // A persisted non-loopback host the overseer chose survives a reload.
  const auto open_file = tmp_root / "server_form_open.json";
  rp::dashboard::SettingsStore open(open_file);
  open.set_string(kKeyHost, "0.0.0.0");
  open.save();
  rp::dashboard::SettingsStore open_reloaded(open_file);
  open_reloaded.load();
  check(load_server_form(&open_reloaded).options.host == "0.0.0.0",
        "persisted 0.0.0.0 host survives a reload");
}

void test_host_warning_text() {
  using rp::dashboard::server::host_warning_text;
  check(host_warning_text("127.0.0.1", "").empty(), "loopback form, nothing pinned: no warning");
  check(host_warning_text("127.0.0.1", "localhost").empty(), "loopback pinned URL: no warning");
  check(host_warning_text("0.0.0.0", "").find("every network interface") != std::string::npos,
        "open form host warns");
  const std::string pinned = host_warning_text("127.0.0.1", "192.168.1.5");
  check(pinned.find("ROGUE_PLAY_CONTROL_URL") != std::string::npos &&
            pinned.find("192.168.1.5") != std::string::npos &&
            pinned.find("plain HTTP") != std::string::npos,
        "non-loopback pinned control URL warns even with a loopback form host");
  check(pinned.find("allowed_hosts") != std::string::npos,
        "pinned control URL warning points at the server's allowed_hosts");
  check(host_warning_text("0.0.0.0", "").find("allowed_hosts") != std::string::npos,
        "open form host warning points at allowed_hosts");
}

void test_state_labels() {
  using rp::dashboard::server::RunState;
  using rp::dashboard::server::run_state_label;
  const RunState states[] = {RunState::kStopped, RunState::kStarting, RunState::kRunningOwned,
                             RunState::kRunningAttached, RunState::kCrashed, RunState::kPortBusy};
  for (RunState s : states) {
    check(std::string(run_state_label(s)).size() > 3, "state label non-trivial");
  }
}

}  // namespace

int main() {
  const std::string base =
      (std::filesystem::temp_directory_path() /
       ("rp_server_core_test_" + std::to_string(::getpid())))
          .string();
  std::filesystem::create_directories(base);

  test_format_uptime();
  test_validate_form();
  test_form_round_trip(base);
  test_load_defaults_and_garbage(base);
  test_host_warning_text();
  test_state_labels();

  std::filesystem::remove_all(base);
  if (g_failures == 0) {
    std::cout << "server_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "server_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
