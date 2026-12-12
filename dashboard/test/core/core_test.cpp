#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <memory>
#include <optional>
#include <string>
#include <thread>
#include <vector>

#include "core/auth.hpp"
#include "core/command_palette.hpp"
#include "core/layout_keys.hpp"
#include "core/nav_registry.hpp"
#include "core/screen.h"
#include "core/server_config.hpp"
#include "core/settings_store.hpp"
#include "core/theme.hpp"
#include "core/url_policy.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

class MockScreen final : public rp::dashboard::Screen {
 public:
  rp::dashboard::ScreenDescriptor descriptor() const override {
    return {"extract", "Extract", "Dataset & Models", "Mock extract screen"};
  }
  QWidget* widget() override { return nullptr; }
  void attach(const rp::dashboard::ScreenContext& ctx) override { attached_root = ctx.data_root; }
  void on_activated(const rp::dashboard::NavigationRequest& req) override { last_req = req; }

  std::string attached_root;
  rp::dashboard::NavigationRequest last_req;
};

void test_screen_interface() {
  MockScreen scr;
  rp::dashboard::ScreenContext ctx;
  ctx.data_root = "/tmp/rp-data";
  scr.attach(ctx);
  check(scr.attached_root == "/tmp/rp-data", "Screen::attach receives data_root");
  scr.on_activated(rp::dashboard::parse_navigation_uri("#/extract?source=/tmp/ep01.mkv"));
  check(scr.last_req.screen_id == "extract", "Screen::on_activated screen_id");
  check(scr.last_req.params["source"] == "/tmp/ep01.mkv", "Screen::on_activated params");
  check(scr.can_close(), "Screen::can_close default true");
}

void test_url_policy() {
  auto ok1 = rp::dashboard::validate_control_url("http://127.0.0.1:8877");
  check(ok1.ok && ok1.url.host == "127.0.0.1" && ok1.url.port == 8877 &&
            ok1.url.origin == "http://127.0.0.1:8877",
        "accepts default loopback URL");

  auto ok2 = rp::dashboard::validate_control_url("https://LOCALHOST:9000/");
  check(ok2.ok && ok2.url.host == "localhost" && ok2.url.port == 9000 &&
            ok2.url.origin == "https://localhost:9000",
        "accepts localhost with trailing slash");

  // Any valid host is allowed; loopback is only the default.
  auto lan = rp::dashboard::validate_control_url("http://192.168.1.5:8877");
  check(lan.ok && lan.url.host == "192.168.1.5" && lan.url.origin == "http://192.168.1.5:8877",
        "accepts a LAN IP");
  auto named = rp::dashboard::validate_control_url("http://Studio-Box.lan:8877");
  check(named.ok && named.url.host == "studio-box.lan", "accepts a hostname (lower-cased)");
  auto v6 = rp::dashboard::validate_control_url("http://[::1]:8890");
  check(v6.ok && v6.url.host == "::1" && v6.url.port == 8890 && v6.url.origin == "http://[::1]:8890",
        "accepts a bracketed IPv6 host");
  auto v6_noport = rp::dashboard::validate_control_url("http://[fe80::1]");
  check(v6_noport.ok && v6_noport.url.port == 80, "IPv6 without a port defaults to 80");
  check(!rp::dashboard::validate_control_url("http://[::1:8877").ok, "rejects unclosed IPv6 bracket");
  check(!rp::dashboard::validate_control_url("http://::1:8877").ok, "rejects unbracketed IPv6");
  check(!rp::dashboard::validate_control_url("http://bad_host:8877").ok, "rejects '_' in a hostname");
  check(!rp::dashboard::validate_control_url("http://-x:8877").ok, "rejects a leading '-'");
  check(!rp::dashboard::validate_control_url("ftp://127.0.0.1:8877").ok, "rejects non-http scheme");
  check(!rp::dashboard::validate_control_url("http://user:pass@127.0.0.1:8877").ok,
        "rejects credentials");
  check(!rp::dashboard::validate_control_url("http://127.0.0.1:8877/api").ok, "rejects path");
  check(!rp::dashboard::validate_control_url("http://127.0.0.1:8877?a=1").ok, "rejects query");
  check(!rp::dashboard::validate_control_url("http://127.0.0.1:99999").ok, "rejects invalid port");

  auto def = rp::dashboard::resolve_control_url("");
  check(def.ok && def.url.origin == "http://127.0.0.1:8878", "default control URL (8878; 8877 only through a setting)");

  auto nav = rp::dashboard::parse_navigation_uri("#/stitch?inputs=run42:0,2&mode=panorama");
  check(nav.screen_id == "stitch", "parse nav screen_id");
  check(nav.params["inputs"] == "run42:0,2", "parse nav inputs");
  check(nav.params["mode"] == "panorama", "parse nav mode");
  const std::string formatted = rp::dashboard::format_navigation_uri(nav);
  auto reparsed = rp::dashboard::parse_navigation_uri(formatted);
  check(reparsed.screen_id == "stitch" && reparsed.params["inputs"] == "run42:0,2",
        "navigation URI round-trip");

  check(!rp::dashboard::validate_output_dir("~/Downloads/Data/ep1").empty(), "blocks ~/Downloads/Data");
  check(!rp::dashboard::validate_output_dir("/home/u/Rogue-Play-Datasets/Outfits").empty(),
        "blocks Rogue-Play-Datasets");
  check(!rp::dashboard::validate_output_dir("/repo/game/art").empty(), "blocks game/");
  check(!rp::dashboard::validate_output_dir("/tmp/../etc").empty(), "blocks ..");
  check(rp::dashboard::validate_output_dir("/home/u/RoguePlay-Data/extract/ep1").empty(),
        "allows RoguePlay-Data output");
}

// Sets (or, for nullptr, unsets) an environment variable and restores it on scope exit.
class ScopedEnv {
 public:
  ScopedEnv(const char* name, const char* value) : name_(name) {
    if (const char* old = std::getenv(name); old != nullptr) old_ = old;
    if (value != nullptr) ::setenv(name, value, 1);
    else ::unsetenv(name);
  }
  ~ScopedEnv() {
    if (old_.has_value()) ::setenv(name_.c_str(), old_->c_str(), 1);
    else ::unsetenv(name_.c_str());
  }
  ScopedEnv(const ScopedEnv&) = delete;
  ScopedEnv& operator=(const ScopedEnv&) = delete;

 private:
  std::string name_;
  std::optional<std::string> old_;
};

void test_auth_resolution(const std::filesystem::path& tmp_root) {
  // 1. Missing accounts.json -> uninitialized implicit local overseer, empty Authorization header.
  const auto uninit_dir = tmp_root / "uninit";
  std::filesystem::create_directories(uninit_dir);
  auto a0 = rp::dashboard::resolve_auth(uninit_dir, "ignored-token-when-uninit");
  check(!a0.accounts_initialized && a0.authorization_header.empty() && a0.error.empty(),
        "uninitialized accounts omits Authorization header");

  // 1b. Rogue Play's store (<root>/accounts/accounts.json) is not CA's: still uninitialized.
  const auto rp_dir = tmp_root / "rp_store" / "accounts";
  std::filesystem::create_directories(rp_dir);
  {
    std::ofstream out(rp_dir / "accounts.json");
    out << R"({"rp":{"role":"overseer","enabled":true,"token":"tok_rp"}})";
  }
  ::chmod((rp_dir / "accounts.json").c_str(), 0600);
  auto a_rp = rp::dashboard::resolve_auth(tmp_root / "rp_store", "");
  check(!a_rp.accounts_initialized && a_rp.authorization_header.empty(),
        "Rogue Play's accounts/accounts.json is not read");

  // 2. Initialized accounts.json with wrong permissions -> error. CA control (lane P2,
  // control/src/server/accounts.py) keeps it at <root>/control/accounts.json, written
  // by json.dump (", " and ": " separators).
  const auto acct_dir = tmp_root / "init" / "control";
  std::filesystem::create_directories(acct_dir);
  const auto acct_file = acct_dir / "accounts.json";
  {
    std::ofstream out(acct_file);
    out << R"({"partner": {"role": "partner", "enabled": true, "token": "tok_p"}, )"
        << R"("afonso": {"role": "overseer", "enabled": true, "token": "tok_overseer_123"}})";
  }
  ::chmod(acct_file.c_str(), 0644);
  auto a_bad_mode = rp::dashboard::resolve_auth(tmp_root / "init", "");
  check(a_bad_mode.accounts_initialized && !a_bad_mode.error.empty(),
        "rejects accounts.json without mode 0600");

  // 3. Correct mode 0600 -> picks enabled overseer token, skips partner.
  ::chmod(acct_file.c_str(), 0600);
  auto a_overseer = rp::dashboard::resolve_auth(tmp_root / "init", "");
  check(a_overseer.accounts_initialized && a_overseer.error.empty(), "reads 0600 accounts.json");
  check(a_overseer.account_name == "afonso", "selects enabled overseer account");
  check(a_overseer.authorization_header == "Bearer tok_overseer_123", "builds Bearer header");

  // 4. Env token override when initialized.
  auto a_env = rp::dashboard::resolve_auth(tmp_root / "init", "override_tok");
  check(a_env.authorization_header == "Bearer override_tok", "env token override");

  // 5. From the environment: Rogue Play's token variable is ignored, CA's is used.
  {
    ScopedEnv rp_token("ROGUE_PLAY_DASHBOARD_TOKEN", "tok_rogue_play");
    ScopedEnv ca_token("CA_DASHBOARD_TOKEN", nullptr);
    auto a_rp_env = rp::dashboard::resolve_auth(tmp_root / "init");
    check(a_rp_env.authorization_header == "Bearer tok_overseer_123",
          "ROGUE_PLAY_DASHBOARD_TOKEN is never sent to CA control");
  }
  {
    ScopedEnv rp_token("ROGUE_PLAY_DASHBOARD_TOKEN", "tok_rogue_play");
    ScopedEnv ca_token("CA_DASHBOARD_TOKEN", "tok_ca_env");
    auto a_ca_env = rp::dashboard::resolve_auth(tmp_root / "init");
    check(a_ca_env.authorization_header == "Bearer tok_ca_env" &&
              a_ca_env.account_name == "env-token",
          "CA_DASHBOARD_TOKEN overrides the stored token");
  }
}

void test_settings_store(const std::filesystem::path& tmp_root) {
  const auto file = rp::dashboard::SettingsStore::default_path(tmp_root / "settings_case");
  rp::dashboard::SettingsStore store(file);
  check(!store.load(), "missing settings file returns false");
  check(store.get_string("ui.theme", "velvet") == "velvet", "fallback string");

  store.set_string("ui.theme", "obsidian");
  store.set_string("extract.note", "line1\n\"quoted\"\\slash");
  store.set_int("window.width", 1440);
  store.set_bool("extract.vertical", true);
  check(store.save(), "atomic save succeeds");

  rp::dashboard::SettingsStore reloaded(file);
  check(reloaded.load(), "reloaded settings file succeeds");
  check(reloaded.get_string("ui.theme") == "obsidian", "round-trip string");
  check(reloaded.get_string("extract.note") == "line1\n\"quoted\"\\slash",
        "round-trip escaped characters");
  check(reloaded.get_int("window.width", 0) == 1440, "round-trip int");
  check(reloaded.get_bool("extract.vertical", false) == true, "round-trip bool");

  // Verify no leftover .tmp files in parent dir.
  int tmp_count = 0;
  for (const auto& entry : std::filesystem::directory_iterator(file.parent_path())) {
    if (entry.path().extension() == ".tmp") ++tmp_count;
  }
  check(tmp_count == 0, "atomic save leaves zero .tmp files");

  // Corrupt file falls back cleanly to empty defaults.
  {
    std::ofstream bad(file);
    bad << "{corrupt";
  }
  check(!reloaded.load() && reloaded.size() == 0, "corrupt file falls back cleanly");
}

void test_server_config_and_port_probe(const std::filesystem::path& tmp_root) {
  // Repo root discovery from nested dir. CA's marker is control/src/agents/routes/__init__.py;
  // a Rogue Play checkout (control/src/main.py only) is not a CA repo root.
  const auto rp_like = tmp_root / "rp_like";
  std::filesystem::create_directories(rp_like / "control" / "src");
  std::filesystem::create_directories(rp_like / "dashboard" / "build");
  std::ofstream(rp_like / "control" / "src" / "main.py") << "# stub\n";
  check(rp::dashboard::find_repo_root(rp_like / "dashboard" / "build").empty(),
        "find_repo_root ignores a Rogue Play-shaped checkout");

  const auto fake_repo = tmp_root / "repo";
  std::filesystem::create_directories(fake_repo / "control" / "src" / "agents" / "routes");
  std::filesystem::create_directories(fake_repo / "dashboard" / "build");
  {
    std::ofstream f(fake_repo / "control" / "src" / "agents" / "routes" / "__init__.py");
    f << "# stub\n";
  }
  auto found = rp::dashboard::find_repo_root(fake_repo / "dashboard" / "build");
  check(std::filesystem::equivalent(found, fake_repo),
        "find_repo_root locates control/src/agents/routes/__init__.py");

  auto spec = rp::dashboard::build_server_launch_spec(fake_repo, "127.0.0.1", 8878);
  check(spec.program == "python3", "launch spec python3");
  check(spec.working_directory == fake_repo / "control", "launch spec runs in <repo>/control");
  check(spec.pythonpath == ".", "launch spec PYTHONPATH=.");
  check(spec.arguments.size() == 11 && spec.arguments[2] == "serve", "launch spec args");
  check((spec.arguments == std::vector<std::string>{"-m", "src.main", "serve", "--host", "127.0.0.1",
                                                    "--port", "8878", "--cpu-job-cap", "2",
                                                    "--session-kind", "loopback"}),
        "launch spec args: python3 -m src.main serve --host H --port P --cpu-job-cap C --session-kind K");
  check(spec.cpu_job_cap == 2 && spec.session_kind == "loopback",
        "launch spec carries default cpu cap and session kind");
  check(rp::dashboard::ServerLaunchOptions{}.port == 8878, "default launch port is 8878");

  // Ownership invariant: stop only if started_by_us.
  rp::dashboard::ServerOwnership own;
  check(!own.should_stop_on_exit(), "fresh ownership does not stop");
  own.mark_reused_existing();
  check(!own.should_stop_on_exit(), "reused server is never stopped on exit");
  own.mark_started_by_us();
  check(own.should_stop_on_exit(), "started server is stopped on exit");
  own.mark_stopped();
  check(!own.should_stop_on_exit(), "stopped server cleared");

  // Live loopback TCP port probe: bind an ephemeral socket, probe open, close, probe closed.
  const int srv = ::socket(AF_INET, SOCK_STREAM, 0);
  check(srv >= 0, "create ephemeral test socket");
  if (srv >= 0) {
    sockaddr_in addr {};
    addr.sin_family = AF_INET;
    addr.sin_port = 0;
    ::inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
    check(::bind(srv, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0, "bind test socket");
    check(::listen(srv, 1) == 0, "listen test socket");
    socklen_t len = sizeof(addr);
    ::getsockname(srv, reinterpret_cast<sockaddr*>(&addr), &len);
    const int port = ntohs(addr.sin_port);
    check(rp::dashboard::is_loopback_port_open("127.0.0.1", port, 250),
          "detects listening loopback port");
    ::close(srv);
    check(!rp::dashboard::is_loopback_port_open("127.0.0.1", port, 250),
          "detects closed loopback port");
    auto free_probe = rp::dashboard::probe_control_port("127.0.0.1", port, 250);
    check(free_probe.state == rp::dashboard::PortProbeState::Free,
          "probe_control_port reports Free on closed port");
  }

  // resolve_repo_root checks env override, then start_dir, then exe_path.
  auto env_found = rp::dashboard::resolve_repo_root("/tmp", {}, fake_repo.string());
  check(std::filesystem::equivalent(env_found, fake_repo),
        "resolve_repo_root prefers explicit env override");
  auto exe_found = rp::dashboard::resolve_repo_root("/tmp", fake_repo / "dashboard" / "build" / "app", "");
  check(std::filesystem::equivalent(exe_found, fake_repo),
        "resolve_repo_root falls back to exe_path walk");

  // PID file stale cleanup + write/remove.
  const auto pid_file = rp::dashboard::server_pid_file_path(tmp_root / "pid_case");
  std::filesystem::create_directories(pid_file.parent_path());
  {
    std::ofstream f(pid_file);
    f << "99999999\n127.0.0.1:8878\n";
  }
  const auto stale_st = rp::dashboard::inspect_and_clean_stale_pid_file(pid_file);
  check(stale_st.existed && !stale_st.alive && stale_st.removed_stale &&
            !std::filesystem::exists(pid_file),
        "inspect_and_clean_stale_pid_file removes dead PID file");

  check(rp::dashboard::write_server_pid_file(pid_file, 424242, "127.0.0.1", 8878),
        "write_server_pid_file writes PID file");
  rp::dashboard::remove_server_pid_file_if_matches(pid_file, 111111);
  check(std::filesystem::exists(pid_file),
        "remove_server_pid_file_if_matches keeps file on mismatched PID");
  rp::dashboard::remove_server_pid_file_if_matches(pid_file, 424242);
  check(!std::filesystem::exists(pid_file),
        "remove_server_pid_file_if_matches removes file on matching PID");

  // probe_control_port attaches only to CA control; everything else is OccupiedByOther.
  // With `hold_open` the mock keeps the connection open after its reply (ignoring
  // Connection: close) until the probe hangs up; the probe must stop at the end of the
  // body, not wait out its poll timeout.
  auto run_mock_http_probe = [&](const std::string& http_response,
                                 rp::dashboard::PortProbeState expected,
                                 const std::string& label, bool hold_open = false) {
    const int s = ::socket(AF_INET, SOCK_STREAM, 0);
    check(s >= 0, label + ": socket");
    if (s < 0) return;
    sockaddr_in a {};
    a.sin_family = AF_INET;
    a.sin_port = 0;
    ::inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);
    check(::bind(s, reinterpret_cast<sockaddr*>(&a), sizeof(a)) == 0, label + ": bind");
    check(::listen(s, 1) == 0, label + ": listen");
    socklen_t alen = sizeof(a);
    ::getsockname(s, reinterpret_cast<sockaddr*>(&a), &alen);
    const int p = ntohs(a.sin_port);
    std::thread server_thread([s, http_response, hold_open]() {
      const int c = ::accept(s, nullptr, nullptr);
      if (c >= 0) {
        char reqbuf[512];
        (void)::recv(c, reqbuf, sizeof(reqbuf), 0);
        (void)::send(c, http_response.data(), http_response.size(), 0);
        if (hold_open) {
          char rest[64];
          while (::recv(c, rest, sizeof(rest), 0) > 0) {
          }
        }
        ::close(c);
      }
      ::close(s);
    });
    const int timeout_ms = hold_open ? 3000 : 500;
    const auto started = std::chrono::steady_clock::now();
    const auto res = rp::dashboard::probe_control_port("127.0.0.1", p, timeout_ms);
    const auto elapsed = std::chrono::steady_clock::now() - started;
    server_thread.join();
    check(res.state == expected, label);
    if (hold_open) {
      check(elapsed < std::chrono::milliseconds(1000), label + ": no wait for the peer to close");
    }
  };

  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"ok\": true, \"service\": \"ca-control\"}",
      rp::dashboard::PortProbeState::RoguePlayDashboard,
      "probe_control_port recognizes ca-control /health");
  run_mock_http_probe(
      "HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"service\":\"ca-control\",\"version\":\"0\"}",
      rp::dashboard::PortProbeState::RoguePlayDashboard,
      "probe_control_port accepts ca-control /health without an ok field");
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"ok\": true, \"service\": \"rogue-play-dashboard\"}",
      rp::dashboard::PortProbeState::OccupiedByOther,
      "probe_control_port treats Rogue Play's control server as another process");
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"ok\": false, \"service\": \"ca-control\"}",
      rp::dashboard::PortProbeState::OccupiedByOther,
      "probe_control_port does not attach to a ca-control reporting ok false");
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"ok\": \"false\", \"service\": \"ca-control\"}",
      rp::dashboard::PortProbeState::OccupiedByOther,
      "probe_control_port needs a boolean ok, not the string \"false\"");
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 37\r\n\r\n"
      "{\"ok\": true, \"service\": \"ca-control\"}",
      rp::dashboard::PortProbeState::RoguePlayDashboard,
      "probe_control_port reads a Content-Length /health and stops", true);
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
      "c\r\n{\"ok\": true,\r\n"
      "19\r\n \"service\": \"ca-control\"}\r\n"
      "0\r\n\r\n",
      rp::dashboard::PortProbeState::RoguePlayDashboard,
      "probe_control_port decodes a chunked /health and stops", true);
  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\nservice ca-control",
      rp::dashboard::PortProbeState::OccupiedByOther,
      "probe_control_port needs JSON, not the words ca-control");
  run_mock_http_probe(
      "HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\n\r\nnot dashboard",
      rp::dashboard::PortProbeState::OccupiedByOther,
      "probe_control_port flags foreign HTTP service as OccupiedByOther");
}

void test_server_launch_options(const std::filesystem::path& tmp_root) {
  // Lane 29 / R1: any valid host; loopback is the default and drives the warning.
  check(rp::dashboard::is_loopback_host("127.0.0.1"), "127.0.0.1 is loopback");
  check(rp::dashboard::is_loopback_host("localhost"), "localhost is loopback");
  check(rp::dashboard::is_loopback_host("::1") && rp::dashboard::is_loopback_host("[::1]"),
        "::1 is loopback");
  check(!rp::dashboard::is_loopback_host("0.0.0.0"), "0.0.0.0 is not loopback");
  check(!rp::dashboard::is_loopback_host("192.168.1.20"), "LAN address is not loopback");
  check(!rp::dashboard::is_loopback_host(""), "empty host is not loopback");

  rp::dashboard::ServerLaunchOptions ok;
  check(rp::dashboard::validate_server_launch_options(ok).empty(), "default options valid");
  check(ok.host == "127.0.0.1", "default host stays loopback");

  for (const char* host : {"0.0.0.0", "10.0.0.5", "::", "::1", "fe80::1", "studio-box",
                           "studio-box.lan", "localhost"}) {
    auto any = ok;
    any.host = host;
    check(rp::dashboard::validate_server_launch_options(any).empty(),
          std::string("valid bind host accepted: ") + host);
  }
  auto bad = ok;
  for (const char* host : {"", " ", "--port", "-x", "a b", "[::1]", "bad_host", "1.2.3",
                           "999.1.1.1", "x..y", "http://h"}) {
    bad.host = host;
    check(!rp::dashboard::validate_server_launch_options(bad).empty(),
          std::string("invalid bind host rejected: '") + host + "'");
  }

  check(rp::dashboard::connect_host_for_bind("0.0.0.0") == "127.0.0.1", "0.0.0.0 dials loopback");
  check(rp::dashboard::connect_host_for_bind("::") == "::1", ":: dials ::1");
  check(rp::dashboard::connect_host_for_bind("10.0.0.5") == "10.0.0.5", "LAN host dials itself");
  check(rp::dashboard::connect_host_for_bind("0:0:0:0:0:0:0:0") == "::1",
        "long-form IPv6 wildcard dials ::1");
  check(rp::dashboard::connect_host_for_bind("[::]") == "::1", "bracketed IPv6 wildcard dials ::1");
  check(rp::dashboard::connect_host_for_bind("0.0.0.1") == "0.0.0.1", "0.0.0.1 is not the wildcard");
  check(rp::dashboard::non_loopback_warning("0:0:0:0:0:0:0:0").find("every network interface") !=
            std::string::npos,
        "long-form IPv6 wildcard warns as every interface");
  check(rp::dashboard::non_loopback_warning("bad host!").empty(),
        "malformed host gets the validation error, not the warning");
  check(rp::dashboard::url_host("::1") == "[::1]", "IPv6 gets brackets in a URL");
  check(rp::dashboard::url_host("127.0.0.1") == "127.0.0.1", "IPv4 has no brackets");
  check(rp::dashboard::non_loopback_warning("127.0.0.1").empty(), "no warning on loopback");
  check(rp::dashboard::non_loopback_warning("localhost").empty(), "no warning on localhost");
  const std::string warn = rp::dashboard::non_loopback_warning("0.0.0.0");
  check(warn.find("every network interface") != std::string::npos &&
            warn.find("plain HTTP") != std::string::npos,
        "0.0.0.0 warns about every interface and plain HTTP tokens");
  check(rp::dashboard::non_loopback_warning("10.0.0.5").find("10.0.0.5") != std::string::npos,
        "LAN host warning names the host");
  check(warn.find("allowed_hosts") != std::string::npos,
        "0.0.0.0 warning points at allowed_hosts (Host check kept, Cross 2026-12-11)");
  check(rp::dashboard::non_loopback_warning("10.0.0.5").find("allowed_hosts") != std::string::npos,
        "LAN host warning points at allowed_hosts");
  check(rp::dashboard::non_loopback_warning("10.0.0.5").find("Only loopback names, 10.0.0.5 and") !=
            std::string::npos,
        "an IP host is named as served");
  const std::string named = rp::dashboard::non_loopback_warning("studio-box.lan");
  check(named.find("list studio-box.lan there too") != std::string::npos &&
            named.find("Only loopback names, studio-box.lan and") == std::string::npos,
        "a hostname host is not named as served: it must be listed in allowed_hosts");

  // The server reports a non-loopback bind as "network" and refuses a declared loopback kind
  // there, so the launcher turns the form's default into "network" off loopback.
  auto kind = ok;
  check(rp::dashboard::server_session_kind_arg(kind) == "loopback", "loopback host keeps loopback");
  kind.host = "0.0.0.0";
  check(rp::dashboard::server_session_kind_arg(kind) == "network", "0.0.0.0 launches as network");
  kind.host = "192.168.1.20";
  check(rp::dashboard::server_session_kind_arg(kind) == "network", "LAN host launches as network");
  kind.session_kind = "ssh-forwarded";
  check(rp::dashboard::server_session_kind_arg(kind) == "ssh-forwarded",
        "a declared ssh-forwarded kind is passed through");
  {
    auto open = ok;
    open.host = "0.0.0.0";
    const auto open_spec = rp::dashboard::build_server_launch_spec(tmp_root, open, "python3");
    std::string j;
    for (const auto& a : open_spec.arguments) j += a + " ";
    check(j.find("--session-kind network") != std::string::npos &&
              j.find("--session-kind loopback") == std::string::npos,
          "0.0.0.0 spec never declares a loopback session");
  }

  bad = ok;
  bad.port = 0;
  check(!rp::dashboard::validate_server_launch_options(bad).empty(), "port 0 rejected");
  bad = ok;
  bad.port = 65536;
  check(!rp::dashboard::validate_server_launch_options(bad).empty(), "port 65536 rejected");
  bad = ok;
  bad.cpu_job_cap = 0;
  check(!rp::dashboard::validate_server_launch_options(bad).empty(), "cpu cap 0 rejected");
  bad = ok;
  bad.cpu_job_cap = 65;
  check(!rp::dashboard::validate_server_launch_options(bad).empty(), "cpu cap 65 rejected");
  bad = ok;
  bad.session_kind = "public";
  check(!rp::dashboard::validate_server_launch_options(bad).empty(), "bad session kind rejected");
  bad = ok;
  bad.session_kind = "ssh-forwarded";
  check(rp::dashboard::validate_server_launch_options(bad).empty(),
        "ssh-forwarded session kind accepted");
  bad = ok;
  bad.port = 8877;
  check(rp::dashboard::validate_server_launch_options(bad).empty(),
        "port 8877 is valid when the setting says so (never the default)");

  // Full-options spec: the serve CLI receives every form field.
  const auto fake_repo = tmp_root / "repo_opts";
  std::filesystem::create_directories(fake_repo / "control" / "src");
  rp::dashboard::ServerLaunchOptions opts;
  opts.host = "localhost";
  opts.port = 8890;
  opts.cpu_job_cap = 4;
  opts.session_kind = "ssh-forwarded";
  const auto spec = rp::dashboard::build_server_launch_spec(fake_repo, opts, "python3");
  check(spec.arguments.size() == 11, "full spec arg count");
  const std::string joined = [&] {
    std::string j;
    for (const auto& a : spec.arguments) j += a + " ";
    return j;
  }();
  check(joined.find("--host localhost") != std::string::npos, "spec forwards --host");
  check(joined.find("--port 8890") != std::string::npos, "spec forwards --port");
  check(joined.find("--cpu-job-cap 4") != std::string::npos, "spec forwards --cpu-job-cap");
  check(joined.find("--session-kind ssh-forwarded") != std::string::npos,
        "spec forwards --session-kind");
  check(spec.host == "localhost" && spec.port == 8890 && spec.cpu_job_cap == 4 &&
            spec.session_kind == "ssh-forwarded",
        "spec echoes options");

  // Read-only PID-file peek (lane 29 Server screen shows the attached PID).
  const auto pid_file = rp::dashboard::server_pid_file_path(tmp_root / "peek_case");
  check(!rp::dashboard::peek_server_pid_file(pid_file).existed,
        "peek on missing PID file reports not existing");
  check(rp::dashboard::write_server_pid_file(pid_file, ::getpid(), "127.0.0.1", 8890),
        "write pid file for peek");
  const auto peeked = rp::dashboard::peek_server_pid_file(pid_file);
  check(peeked.existed && peeked.pid == ::getpid(), "peek reads back pid");
  check(peeked.host == "127.0.0.1" && peeked.port == 8890, "peek parses endpoint line");
  check(!peeked.alive, "test binary is not a python/src.main process");
  check(std::filesystem::exists(pid_file), "peek never removes the file");
  rp::dashboard::remove_server_pid_file_if_matches(pid_file, ::getpid());
}

void test_nav_registry() {
  const auto items = rp::dashboard::default_screen_descriptors();
  check(items.size() >= 6, "default nav has core screens");
  check(rp::dashboard::resolve_screen_alias("gallery") == "review", "gallery alias -> review");
  check(rp::dashboard::resolve_screen_alias("media") == "review", "media alias -> review");
  check(rp::dashboard::resolve_screen_alias("queue") == "jobs", "queue alias -> jobs");
  check(rp::dashboard::resolve_screen_alias("") == "overview", "empty alias -> overview");

  const auto filtered = rp::dashboard::filter_screens(items, "libmpv");
  check(filtered.size() == 1 && filtered[0].id == "extract", "filter matches Extract summary");
  const auto atlas_hits = rp::dashboard::filter_screens(items, "atlas");
  check(!atlas_hits.empty() && atlas_hits[0].id == "atlas", "default nav includes Atlas screen");
  bool cast_beside_atlas = false;
  for (std::size_t i = 1; i < items.size(); ++i) {
    cast_beside_atlas = cast_beside_atlas || (items[i].id == "cast" && items[i - 1].id == "atlas" &&
                                              items[i].group == items[i - 1].group);
  }
  check(cast_beside_atlas, "Cast sits after the Atlas in the same nav section");

  // The Agents group (Coding-Assistants) sits beside Rogue Play's groups; "agents" opens its home.
  const auto groups = rp::dashboard::default_nav_groups();
  check(std::find(groups.begin(), groups.end(), "Agents") != groups.end() &&
            std::find(groups.begin(), groups.end(), "Command & Telemetry") != groups.end(),
        "nav groups: Agents and Rogue Play's");
  bool has_home = false;
  for (const auto& d : items) has_home = has_home || (d.id == "ca-home" && d.group == "Agents");
  check(has_home, "ca-home is in the Agents group");
  check(rp::dashboard::resolve_screen_alias("agents") == "ca-home", "agents alias -> ca-home");
  check(rp::dashboard::resolve_screen_alias("Home") == "overview", "home alias -> overview");
  const auto agent_hits = rp::dashboard::filter_screens(items, "agents");
  check(!agent_hits.empty(), "filter matches the Agents group");
  const auto server_hits = rp::dashboard::filter_screens(items, "uptime, live log");
  check(server_hits.size() == 1 && server_hits[0].id == "server", "filter matches Server summary");
}

void test_command_palette_and_shortcuts() {
  using namespace rp::dashboard;

  // 1. Default Screen::commands() / shortcuts() are empty, and subclasses can override.
  MockScreen base_mock;
  check(base_mock.commands().empty(), "Screen::commands default empty");
  check(base_mock.shortcuts().empty(), "Screen::shortcuts default empty");

  // 2. Fuzzy matcher scoring & multi-token behavior.
  const auto m_empty = fuzzy_match("", "Anything");
  check(m_empty.matched && m_empty.score == 0, "empty query matches with score 0");

  const auto m_exact = fuzzy_match("Reveal Pack", "Reveal Pack");
  const auto m_prefix = fuzzy_match("Reveal", "Reveal Pack");
  const auto m_sub = fuzzy_match("rvp", "Reveal Pack");
  const auto m_miss = fuzzy_match("zzz", "Reveal Pack");
  check(m_exact.matched && m_prefix.matched && m_sub.matched && !m_miss.matched,
        "fuzzy_match handles exact, prefix, acronym subsequence, and miss");
  check(m_exact.score > m_prefix.score && m_prefix.score > m_sub.score,
        "fuzzy_match ranks exact > prefix > acronym");

  const auto m_ci = fuzzy_match("LOF", "Load Output Folder (Gallery)");
  check(m_ci.matched, "fuzzy_match is case-insensitive on initials");

  const auto m_multi = fuzzy_match("theme obs", "Switch Theme: Obsidian");
  check(m_multi.matched, "fuzzy_match supports multi-token queries");

  // 3. Palette entry ranking: empty query priority + filtered ranking + keyword matches.
  std::vector<PaletteEntry> entries = {
      {"screen.blind", "Go to Blind", "Art Review", "", "blind ab comparison",
       PaletteKind::ScreenJump, "blind", 0},
      {"screen.stitch-workspace", "Go to Stitch Workspace", "Dataset & Models", "",
       "stitch-workspace asp panorama", PaletteKind::ScreenJump, "stitch-workspace", 0},
      {"global.theme.obsidian", "Switch Theme: Obsidian", "Global", "", "theme dark violet",
       PaletteKind::GlobalAction, "", 0},
      {"blind.reveal", "Reveal Pack", "Blind", "", "reveal unblind csv",
       PaletteKind::ScreenAction, "", 1},
      {"extract.probe", "Probe Active Source", "Extract", "", "ffprobe fps metadata",
       PaletteKind::ScreenAction, "", 2},
  };

  const auto all_ranked = filter_palette_entries(entries, "");
  check(all_ranked.size() == entries.size(), "empty query returns all entries");
  check(all_ranked[0].entry.kind == PaletteKind::ScreenAction &&
            all_ranked[1].entry.kind == PaletteKind::ScreenAction &&
            all_ranked[2].entry.kind == PaletteKind::GlobalAction &&
            all_ranked[3].entry.kind == PaletteKind::ScreenJump,
        "empty query orders ScreenAction -> GlobalAction -> ScreenJump");

  const auto reveal_hits = filter_palette_entries(entries, "reveal");
  check(!reveal_hits.empty() && reveal_hits[0].entry.id == "blind.reveal",
        "query 'reveal' ranks blind.reveal first");

  const auto kw_hits = filter_palette_entries(entries, "ffprobe");
  check(kw_hits.size() == 1 && kw_hits[0].entry.id == "extract.probe",
        "keyword search matches Probe Active Source via ffprobe");

  const auto ws_hits = filter_palette_entries(entries, "stitch workspace");
  check(!ws_hits.empty() && ws_hits[0].entry.id == "screen.stitch-workspace",
        "query 'stitch workspace' ranks Go to Stitch Workspace first");

  // 4. Shortcut grouping and filtering.
  const std::vector<ShortcutHint> screen_hints = {
      {"Space", "Play / Pause video", "Player"},
      {"F2", "Rename selected gallery item", "Gallery"},
      {"C", "Compare selected frames", "Gallery"},
  };
  const auto groups = build_shortcut_groups("Extract", screen_hints);
  check(groups.size() == 3, "Extract shortcuts split into Player, Gallery, Global groups");
  check(groups[0].title == "Extract — Player" && groups[1].title == "Extract — Gallery" &&
            groups[2].title == "Global",
        "shortcut groups preserve first-seen category order before Global");

  const auto empty_scr_groups = build_shortcut_groups("Overview", {});
  check(empty_scr_groups.size() == 1 && empty_scr_groups[0].title == "Global",
        "screen with no custom shortcuts still exposes Global shortcuts");

  const auto f2_groups = filter_shortcut_groups(groups, "F2");
  check(f2_groups.size() == 1 && f2_groups[0].title == "Extract — Gallery" &&
            f2_groups[0].items.size() == 1 && f2_groups[0].items[0].keys == "F2",
        "filter_shortcut_groups narrows by keycap and drops empty groups");

  const auto ctrlk_groups = filter_shortcut_groups(groups, "palette");
  check(ctrlk_groups.size() == 1 && ctrlk_groups[0].title == "Global" &&
            ctrlk_groups[0].items[0].keys == "Ctrl+K",
        "filter_shortcut_groups finds Ctrl+K via description");

  const auto globals = default_global_shortcuts();
  const std::vector<std::string> expected_keys = {
      "Ctrl+K",
      "F1",
      "F5 / Ctrl+R",
      "Ctrl+L",
      "Ctrl+B",
      "Alt+Left",
      "Alt+Right",
      "Ctrl+[ / Ctrl+]",
      "Ctrl+= / Ctrl+- / Ctrl+0",
      "Esc",
  };
  bool keys_match = globals.size() == expected_keys.size();
  for (size_t i = 0; keys_match && i < globals.size(); ++i) {
    if (globals[i].keys != expected_keys[i] || globals[i].category != "Global") keys_match = false;
  }
  check(keys_match, "default_global_shortcuts lists the shell's real global keys in bind order");

  auto desc_has = [&](const std::string& keys, const std::string& needle) {
    for (const auto& h : globals) {
      if (h.keys == keys) return h.description.find(needle) != std::string::npos;
    }
    return false;
  };
  check(desc_has("Ctrl+B", "sidebar"), "Ctrl+B toggles the navigation sidebar");
  check(desc_has("Alt+Left", "back") && desc_has("Alt+Right", "forward"),
        "Alt+Left and Alt+Right are history back and forward");
  check(desc_has("Ctrl+[ / Ctrl+]", "previous or next screen"),
        "Ctrl+[ / Ctrl+] cycles to the previous or next screen");
  check(desc_has("Ctrl+= / Ctrl+- / Ctrl+0", "font"),
        "Ctrl+= / Ctrl+- / Ctrl+0 scale the font");
  check(desc_has("Esc", "task tray"), "Esc still covers the task tray");

  bool global_group_matches = groups.size() == 3 && groups.back().title == "Global" &&
                              groups.back().items.size() == globals.size();
  for (size_t i = 0; global_group_matches && i < globals.size(); ++i) {
    if (groups.back().items[i].keys != globals[i].keys) global_group_matches = false;
  }
  check(global_group_matches, "F1 global group comes from default_global_shortcuts");
}

void test_theme_palettes() {
  using namespace rp::dashboard;
  check(normalize_theme_id("velvet") == "velvet", "velvet id");
  check(normalize_theme_id("obsidian") == "obsidian", "obsidian id");
  check(normalize_theme_id("parchment") == "parchment", "parchment id");
  check(normalize_theme_id("nope") == "velvet", "unknown theme falls back to velvet");
  check(known_theme_ids().size() == 3, "three shipped themes");

  const auto& velvet = palette_for("velvet");
  const auto& obsidian = palette_for("obsidian");
  const auto& parchment = palette_for("parchment");
  check(std::string(velvet.bg) == "#140d0a" && std::string(velvet.accent) == "#d15648",
        "velvet tokens");
  check(std::string(obsidian.bg) == "#0d1017" && std::string(obsidian.accent) == "#c06cf5",
        "obsidian tokens");
  check(std::string(parchment.bg) == "#f4ece0" && std::string(parchment.accent) == "#b33b2e",
        "parchment tokens");

  const std::string css = stylesheet_for_theme("velvet");
  check(css.find("#140d0a") != std::string::npos, "velvet QSS uses bg");
  check(css.find("QPushButton#statCard") != std::string::npos, "QSS styles overview stat cards");
  check(css.find("QLabel#mutedLabel") != std::string::npos, "QSS styles muted labels");
  check(css.find('@') == std::string::npos, "QSS placeholders fully substituted");

  const std::string css_obs = stylesheet_for_theme("obsidian");
  check(css_obs.find("#0d1017") != std::string::npos && css_obs.find("#c06cf5") != std::string::npos,
        "obsidian QSS uses its own tokens");
}

void test_layout_keys_and_safe_routes() {
  using namespace rp::dashboard;

  // 1. Canonical segment sanitization: lowercase, safe separators, no slashes or empty tokens.
  check(sanitize_layout_segment("Media") == "media", "segment lowercases ASCII");
  check(sanitize_layout_segment("Job Queue") == "job_queue", "segment folds space to underscore");
  check(sanitize_layout_segment("stitch-workspace") == "stitch-workspace",
        "segment preserves hyphen");
  check(sanitize_layout_segment("  ../weird/path\\name!!  ") == "weird_path_name",
        "segment strips slashes, dots, and punctuation");
  check(sanitize_layout_segment("") == "default" && sanitize_layout_segment("///...") == "default",
        "empty or all-punctuation segment falls back to default");

  // 2. Canonical QSettings key hierarchy under single "layout" root group.
  check(layout_root_group() == "layout", "layout root group");
  check(window_geometry_key() == "layout/window/geometry", "window geometry key");
  check(window_state_key() == "layout/window/state", "window state key");
  check(last_route_key() == "layout/nav/last_route", "last route key");
  check(nav_filter_key() == "layout/nav/filter", "nav filter key");
  check(splitter_key("media") == "layout/splitters/media/main", "default splitter key");
  check(splitter_key("Job Queue", "Left Pane") == "layout/splitters/job_queue/left_pane",
        "custom splitter key sanitized");
  check(screen_filter_key("media", "unreviewed") == "layout/screens/media/filter/unreviewed",
        "screen filter key");
  check(screen_sort_key("library") == "layout/screens/library/sort/order", "default sort key");
  check(screen_sort_key("search", "column") == "layout/screens/search/sort/column",
        "custom sort key");
  check(screen_pref_key("tasks", "compact") == "layout/screens/tasks/pref/compact",
        "screen pref key");
  // Every generated key lives under layout/ so clear_all() removes everything cleanly.
  for (const std::string& k : {window_geometry_key(), window_state_key(), last_route_key(),
                               nav_filter_key(), splitter_key("gallery"),
                               screen_filter_key("tasks", "status"),
                               screen_sort_key("jobs", "order")}) {
    check(k.rfind("layout/", 0) == 0, "key lives under layout/ group: " + k);
  }

  // 3. Safe route param filtering and round-trip serialization.
  check(is_safe_route_param("root", "clips"), "safe root param allowed");
  check(is_safe_route_param("dir", "hero/act1"), "safe relative dir allowed");
  check(is_safe_route_param("a", "concepts:char1/front.png"), "safe root:path media ref allowed");
  check(is_safe_route_param("pin", "sovereign_sanctum"), "safe atlas pin param allowed");
  check(is_safe_route_param("who", "thalassa"), "safe atlas who param allowed");
  check(is_safe_route_param("view", "graph"), "safe atlas view param allowed");
  check(!is_safe_route_param("token", "secret123"), "token param rejected");
  check(!is_safe_route_param("auth_header", "Bearer xyz"), "auth param rejected");
  check(!is_safe_route_param("password", "hunter2"), "password param rejected");
  check(!is_safe_route_param("video", "/home/user/ep01.mkv"), "unknown/ephemeral video param rejected");
  check(!is_safe_route_param("dir", "../../etc/passwd"), "path traversal rejected");
  check(!is_safe_route_param("path", "/tmp/local.png"), "absolute local fs path rejected");
  check(!is_safe_route_param("a", "file:///etc/passwd"), "file:// URI rejected");
  check(!is_safe_route_param("q", "hello\nworld"), "control characters rejected");

  NavigationRequest mixed{
      "Media",
      {{"root", "clips"},
       {"dir", "boss/intro"},
       {"worktree", "art-lab"},
       {"token", "SECRET"},
       {"path", "/abs/local.png"},
       {"video", "/tmp/ep.mkv"}}};
  const std::string encoded = format_persisted_route(mixed);
  const auto decoded = parse_persisted_route(encoded);
  check(decoded.has_value(), "mixed route serializes and parses cleanly");
  if (decoded.has_value()) {
    check(decoded->screen_id == "media", "route screen_id normalized lowercase");
    check(decoded->params.size() == 3, "unsafe route params stripped on persist");
    check(decoded->params.at("root") == "clips" && decoded->params.at("dir") == "boss/intro" &&
              decoded->params.at("worktree") == "art-lab",
          "safe route params preserved verbatim across round trip");
    check(decoded->params.count("token") == 0 && decoded->params.count("path") == 0 &&
              decoded->params.count("video") == 0,
          "sensitive and local-fs params never persisted");
  }
  check(!parse_persisted_route("").has_value(), "empty persisted route rejected");
  check(!parse_persisted_route("#/bad screen!").has_value(), "invalid screen id rejected");
}

}  // namespace

int main() {
  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("rp_dashboard_core_test_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  test_screen_interface();
  test_url_policy();
  test_auth_resolution(tmp_root);
  test_settings_store(tmp_root);
  test_server_config_and_port_probe(tmp_root);
  test_server_launch_options(tmp_root);
  test_nav_registry();
  test_command_palette_and_shortcuts();
  test_theme_palettes();
  test_layout_keys_and_safe_routes();

  std::filesystem::remove_all(tmp_root, ec);

  if (g_failures > 0) {
    std::cerr << "dashboard_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "dashboard_core_tests: PASS\n";
  return 0;
}
