#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "dashboard/core/auth.hpp"
#include "dashboard/core/nav_registry.hpp"
#include "dashboard/core/screen.h"
#include "dashboard/core/server_config.hpp"
#include "dashboard/core/settings_store.hpp"
#include "dashboard/core/url_policy.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

class MockScreen final : public rp::desk::Screen {
 public:
  rp::desk::ScreenDescriptor descriptor() const override {
    return {"extract", "Extract", "Dataset & Models", "Mock extract screen"};
  }
  QWidget* widget() override { return nullptr; }
  void attach(const rp::desk::ScreenContext& ctx) override { attached_root = ctx.data_root; }
  void on_activated(const rp::desk::NavigationRequest& req) override { last_req = req; }

  std::string attached_root;
  rp::desk::NavigationRequest last_req;
};

void test_screen_interface() {
  MockScreen scr;
  rp::desk::ScreenContext ctx;
  ctx.data_root = "/tmp/rp-data";
  scr.attach(ctx);
  check(scr.attached_root == "/tmp/rp-data", "Screen::attach receives data_root");
  scr.on_activated(rp::desk::parse_navigation_uri("#/extract?source=/tmp/ep01.mkv"));
  check(scr.last_req.screen_id == "extract", "Screen::on_activated screen_id");
  check(scr.last_req.params["source"] == "/tmp/ep01.mkv", "Screen::on_activated params");
  check(scr.can_close(), "Screen::can_close default true");
}

void test_url_policy() {
  auto ok1 = rp::desk::validate_control_url("http://127.0.0.1:8877");
  check(ok1.ok && ok1.url.host == "127.0.0.1" && ok1.url.port == 8877 &&
            ok1.url.origin == "http://127.0.0.1:8877",
        "accepts default loopback URL");

  auto ok2 = rp::desk::validate_control_url("https://LOCALHOST:9000/");
  check(ok2.ok && ok2.url.host == "localhost" && ok2.url.port == 9000 &&
            ok2.url.origin == "https://localhost:9000",
        "accepts localhost with trailing slash");

  check(!rp::desk::validate_control_url("http://example.com:8877").ok, "rejects remote host");
  check(!rp::desk::validate_control_url("http://192.168.1.5:8877").ok, "rejects LAN IP");
  check(!rp::desk::validate_control_url("ftp://127.0.0.1:8877").ok, "rejects non-http scheme");
  check(!rp::desk::validate_control_url("http://user:pass@127.0.0.1:8877").ok,
        "rejects credentials");
  check(!rp::desk::validate_control_url("http://127.0.0.1:8877/api").ok, "rejects path");
  check(!rp::desk::validate_control_url("http://127.0.0.1:8877?a=1").ok, "rejects query");
  check(!rp::desk::validate_control_url("http://127.0.0.1:99999").ok, "rejects invalid port");

  auto def = rp::desk::resolve_control_url("");
  check(def.ok && def.url.origin == "http://127.0.0.1:8877", "default control URL");

  auto nav = rp::desk::parse_navigation_uri("#/stitch?inputs=run42:0,2&mode=panorama");
  check(nav.screen_id == "stitch", "parse nav screen_id");
  check(nav.params["inputs"] == "run42:0,2", "parse nav inputs");
  check(nav.params["mode"] == "panorama", "parse nav mode");
  const std::string formatted = rp::desk::format_navigation_uri(nav);
  auto reparsed = rp::desk::parse_navigation_uri(formatted);
  check(reparsed.screen_id == "stitch" && reparsed.params["inputs"] == "run42:0,2",
        "navigation URI round-trip");

  check(!rp::desk::validate_output_dir("~/Downloads/Data/ep1").empty(), "blocks ~/Downloads/Data");
  check(!rp::desk::validate_output_dir("/home/u/Rogue-Play-Datasets/Outfits").empty(),
        "blocks Rogue-Play-Datasets");
  check(!rp::desk::validate_output_dir("/repo/game/art").empty(), "blocks game/");
  check(!rp::desk::validate_output_dir("/tmp/../etc").empty(), "blocks ..");
  check(rp::desk::validate_output_dir("/home/u/RoguePlay-Data/extract/ep1").empty(),
        "allows RoguePlay-Data output");
}

void test_auth_resolution(const std::filesystem::path& tmp_root) {
  // 1. Missing accounts.json -> uninitialized implicit local owner, empty Authorization header.
  const auto uninit_dir = tmp_root / "uninit";
  std::filesystem::create_directories(uninit_dir);
  auto a0 = rp::desk::resolve_auth(uninit_dir, "ignored-token-when-uninit");
  check(!a0.accounts_initialized && a0.authorization_header.empty() && a0.error.empty(),
        "uninitialized accounts omits Authorization header");

  // 2. Initialized accounts.json with wrong permissions -> error.
  const auto acct_dir = tmp_root / "init" / "accounts";
  std::filesystem::create_directories(acct_dir);
  const auto acct_file = acct_dir / "accounts.json";
  {
    std::ofstream out(acct_file);
    out << R"({"partner":{"role":"partner","enabled":true,"token":"tok_p"},"afonso":{"role":"owner","enabled":true,"token":"tok_owner_123"}})";
  }
  ::chmod(acct_file.c_str(), 0644);
  auto a_bad_mode = rp::desk::resolve_auth(tmp_root / "init", "");
  check(a_bad_mode.accounts_initialized && !a_bad_mode.error.empty(),
        "rejects accounts.json without mode 0600");

  // 3. Correct mode 0600 -> picks enabled owner token, skips partner.
  ::chmod(acct_file.c_str(), 0600);
  auto a_owner = rp::desk::resolve_auth(tmp_root / "init", "");
  check(a_owner.accounts_initialized && a_owner.error.empty(), "reads 0600 accounts.json");
  check(a_owner.account_name == "afonso", "selects enabled owner account");
  check(a_owner.authorization_header == "Bearer tok_owner_123", "builds Bearer header");

  // 4. Env token override when initialized.
  auto a_env = rp::desk::resolve_auth(tmp_root / "init", "override_tok");
  check(a_env.authorization_header == "Bearer override_tok", "env token override");
}

void test_settings_store(const std::filesystem::path& tmp_root) {
  const auto file = rp::desk::SettingsStore::default_path(tmp_root / "settings_case");
  rp::desk::SettingsStore store(file);
  check(!store.load(), "missing settings file returns false");
  check(store.get_string("ui.theme", "velvet") == "velvet", "fallback string");

  store.set_string("ui.theme", "obsidian");
  store.set_string("extract.note", "line1\n\"quoted\"\\slash");
  store.set_int("window.width", 1440);
  store.set_bool("extract.vertical", true);
  check(store.save(), "atomic save succeeds");

  rp::desk::SettingsStore reloaded(file);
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
  // Repo root discovery from nested dir.
  const auto fake_repo = tmp_root / "repo";
  std::filesystem::create_directories(fake_repo / "control" / "src");
  std::filesystem::create_directories(fake_repo / "dashboard" / "build");
  {
    std::ofstream f(fake_repo / "control" / "src" / "main.py");
    f << "# stub\n";
  }
  auto found = rp::desk::find_repo_root(fake_repo / "dashboard" / "build");
  check(std::filesystem::equivalent(found, fake_repo), "find_repo_root locates control/src/main.py");

  auto spec = rp::desk::build_server_launch_spec(fake_repo, "127.0.0.1", 8877);
  check(spec.program == "python3", "launch spec python3");
  check(spec.pythonpath == (fake_repo / "control").string(), "launch spec PYTHONPATH");
  check(spec.arguments.size() == 7 && spec.arguments[2] == "serve", "launch spec args");

  // Ownership invariant: stop only if started_by_us.
  rp::desk::ServerOwnership own;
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
    check(rp::desk::is_loopback_port_open("127.0.0.1", port, 250),
          "detects listening loopback port");
    ::close(srv);
    check(!rp::desk::is_loopback_port_open("127.0.0.1", port, 250),
          "detects closed loopback port");
    auto free_probe = rp::desk::probe_control_port("127.0.0.1", port, 250);
    check(free_probe.state == rp::desk::PortProbeState::Free,
          "probe_control_port reports Free on closed port");
  }

  // resolve_repo_root checks env override, then start_dir, then exe_path.
  auto env_found = rp::desk::resolve_repo_root("/tmp", {}, fake_repo.string());
  check(std::filesystem::equivalent(env_found, fake_repo),
        "resolve_repo_root prefers explicit env override");
  auto exe_found = rp::desk::resolve_repo_root("/tmp", fake_repo / "dashboard" / "build" / "app", "");
  check(std::filesystem::equivalent(exe_found, fake_repo),
        "resolve_repo_root falls back to exe_path walk");

  // PID file stale cleanup + write/remove.
  const auto pid_file = rp::desk::server_pid_file_path(tmp_root / "pid_case");
  std::filesystem::create_directories(pid_file.parent_path());
  {
    std::ofstream f(pid_file);
    f << "99999999\n127.0.0.1:8877\n";
  }
  const auto stale_st = rp::desk::inspect_and_clean_stale_pid_file(pid_file);
  check(stale_st.existed && !stale_st.alive && stale_st.removed_stale &&
            !std::filesystem::exists(pid_file),
        "inspect_and_clean_stale_pid_file removes dead PID file");

  check(rp::desk::write_server_pid_file(pid_file, 424242, "127.0.0.1", 8877),
        "write_server_pid_file writes PID file");
  rp::desk::remove_server_pid_file_if_matches(pid_file, 111111);
  check(std::filesystem::exists(pid_file),
        "remove_server_pid_file_if_matches keeps file on mismatched PID");
  rp::desk::remove_server_pid_file_if_matches(pid_file, 424242);
  check(!std::filesystem::exists(pid_file),
        "remove_server_pid_file_if_matches removes file on matching PID");

  // probe_control_port distinguishes RoguePlayDesk vs OccupiedByOther.
  auto run_mock_http_probe = [&](const std::string& http_response,
                                 rp::desk::PortProbeState expected,
                                 const std::string& label) {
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
    std::thread server_thread([s, http_response]() {
      const int c = ::accept(s, nullptr, nullptr);
      if (c >= 0) {
        char reqbuf[512];
        (void)::recv(c, reqbuf, sizeof(reqbuf), 0);
        (void)::send(c, http_response.data(), http_response.size(), 0);
        ::close(c);
      }
      ::close(s);
    });
    const auto res = rp::desk::probe_control_port("127.0.0.1", p, 500);
    server_thread.join();
    check(res.state == expected, label);
  };

  run_mock_http_probe(
      "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
      "{\"ok\": true, \"service\": \"rogue-play-desk\"}",
      rp::desk::PortProbeState::RoguePlayDesk,
      "probe_control_port recognizes rogue-play-desk /health");
  run_mock_http_probe(
      "HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\n\r\nnot desk",
      rp::desk::PortProbeState::OccupiedByOther,
      "probe_control_port flags foreign HTTP service as OccupiedByOther");
}

void test_nav_registry() {
  const auto items = rp::desk::default_screen_descriptors();
  check(items.size() >= 6, "default nav has core screens");
  check(rp::desk::resolve_screen_alias("gallery") == "review", "gallery alias -> review");
  check(rp::desk::resolve_screen_alias("media") == "review", "media alias -> review");
  check(rp::desk::resolve_screen_alias("queue") == "jobs", "queue alias -> jobs");
  check(rp::desk::resolve_screen_alias("") == "overview", "empty alias -> overview");

  const auto filtered = rp::desk::filter_screens(items, "libmpv");
  check(filtered.size() == 1 && filtered[0].id == "extract", "filter matches Extract summary");
}

}  // namespace

int main() {
  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("rp_desk_core_test_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  test_screen_interface();
  test_url_policy();
  test_auth_resolution(tmp_root);
  test_settings_store(tmp_root);
  test_server_config_and_port_probe(tmp_root);
  test_nav_registry();

  std::filesystem::remove_all(tmp_root, ec);

  if (g_failures > 0) {
    std::cerr << "desk_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "desk_core_tests: PASS\n";
  return 0;
}
