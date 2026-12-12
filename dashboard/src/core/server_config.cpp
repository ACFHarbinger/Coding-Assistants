#include "core/server_config.hpp"

#include "core/ca_control.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <cctype>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <fstream>
#include <netdb.h>
#include <netinet/in.h>
#include <poll.h>
#include <sstream>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

namespace rp::dashboard {

namespace {

bool is_pid_alive_control_server(int pid) {
  if (pid <= 1) return false;
  if (::kill(pid, 0) != 0 && errno != EPERM) {
    return false;
  }
#if defined(__linux__)
  // Reject zombies and recycled PIDs that are not Python / src.main.
  std::ifstream stat_f("/proc/" + std::to_string(pid) + "/stat");
  if (stat_f) {
    std::string line;
    std::getline(stat_f, line);
    const auto rparen = line.rfind(')');
    if (rparen != std::string::npos && rparen + 2 < line.size() && line[rparen + 2] == 'Z') {
      return false;
    }
  }
  std::ifstream cmd_f("/proc/" + std::to_string(pid) + "/cmdline", std::ios::binary);
  if (cmd_f) {
    std::string cmd((std::istreambuf_iterator<char>(cmd_f)), std::istreambuf_iterator<char>());
    for (char& c : cmd) {
      if (c == '\0') c = ' ';
    }
    if (!cmd.empty() && cmd.find("src.main") == std::string::npos &&
        cmd.find("python") == std::string::npos) {
      return false;
    }
  }
#endif
  return true;
}

// Fills `out` with the address to dial for `host:port`. Numeric hosts never
// touch DNS; a hostname goes through getaddrinfo (may block on slow DNS).
bool resolve_dial_address(const std::string& host, int port, sockaddr_storage* out,
                          socklen_t* out_len) {
  std::string ip = connect_host_for_bind(host);
  if (ip.size() >= 2 && ip.front() == '[' && ip.back() == ']') ip = ip.substr(1, ip.size() - 2);
  std::string lower = ip;
  for (char& c : lower) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  if (lower == "localhost") ip = "127.0.0.1";

  *out = {};
  auto* v4 = reinterpret_cast<sockaddr_in*>(out);
  if (::inet_pton(AF_INET, ip.c_str(), &v4->sin_addr) == 1) {
    v4->sin_family = AF_INET;
    v4->sin_port = htons(static_cast<uint16_t>(port));
    *out_len = sizeof(sockaddr_in);
    return true;
  }
  auto* v6 = reinterpret_cast<sockaddr_in6*>(out);
  if (::inet_pton(AF_INET6, ip.c_str(), &v6->sin6_addr) == 1) {
    v6->sin6_family = AF_INET6;
    v6->sin6_port = htons(static_cast<uint16_t>(port));
    *out_len = sizeof(sockaddr_in6);
    return true;
  }
  if (!is_valid_bind_host(ip)) return false;
  addrinfo hints {};
  hints.ai_family = AF_UNSPEC;
  hints.ai_socktype = SOCK_STREAM;
  addrinfo* res = nullptr;
  const std::string port_str = std::to_string(port);
  if (::getaddrinfo(ip.c_str(), port_str.c_str(), &hints, &res) != 0 || res == nullptr) return false;
  std::memcpy(out, res->ai_addr, res->ai_addrlen);
  *out_len = static_cast<socklen_t>(res->ai_addrlen);
  ::freeaddrinfo(res);
  return true;
}

int connect_nonblocking(const std::string& host, int port, int timeout_ms) {
  if (port < 1 || port > 65535) return -1;
  sockaddr_storage addr {};
  socklen_t addr_len = 0;
  if (!resolve_dial_address(host, port, &addr, &addr_len)) return -1;

  const int fd = ::socket(addr.ss_family, SOCK_STREAM, 0);
  if (fd < 0) return -1;

  const int flags = ::fcntl(fd, F_GETFL, 0);
  if (flags >= 0) ::fcntl(fd, F_SETFL, flags | O_NONBLOCK);

  int rc = ::connect(fd, reinterpret_cast<const sockaddr*>(&addr), addr_len);
  bool connected = false;
  if (rc == 0) {
    connected = true;
  } else if (errno == EINPROGRESS) {
    pollfd pfd {};
    pfd.fd = fd;
    pfd.events = POLLOUT;
    if (::poll(&pfd, 1, timeout_ms) > 0 && (pfd.revents & POLLOUT)) {
      int so_err = 0;
      socklen_t len = sizeof(so_err);
      if (::getsockopt(fd, SOL_SOCKET, SO_ERROR, &so_err, &len) == 0 && so_err == 0) {
        connected = true;
      }
    }
  }
  if (!connected) {
    ::close(fd);
    return -1;
  }
  return fd;
}

}  // namespace

std::filesystem::path find_repo_root(const std::filesystem::path& start_dir) {
  std::error_code ec;
  std::filesystem::path cur = std::filesystem::weakly_canonical(start_dir, ec);
  if (ec || cur.empty()) cur = start_dir;
  while (!cur.empty()) {
    if (std::filesystem::is_regular_file(
            cur / "control" / "src" / "agents" / "routes" / "__init__.py", ec)) {
      return cur;
    }
    const std::filesystem::path parent = cur.parent_path();
    if (parent == cur) break;
    cur = parent;
  }
  return {};
}

std::filesystem::path resolve_repo_root(const std::filesystem::path& start_dir,
                                        const std::filesystem::path& exe_path,
                                        const std::string& env_override) {
  std::string env_path = env_override;
  if (env_path.empty()) {
    if (const char* v = std::getenv("CA_REPO"); v != nullptr && *v != '\0') {
      env_path = v;
    }
  }
  if (!env_path.empty()) {
    if (auto found = find_repo_root(std::filesystem::path(env_path)); !found.empty()) {
      return found;
    }
  }
  if (!start_dir.empty()) {
    if (auto found = find_repo_root(start_dir); !found.empty()) {
      return found;
    }
  }
  if (!exe_path.empty()) {
    std::error_code ec;
    const auto dir = std::filesystem::is_directory(exe_path, ec) ? exe_path : exe_path.parent_path();
    if (auto found = find_repo_root(dir); !found.empty()) {
      return found;
    }
  }
  return {};
}

bool is_loopback_port_open(const std::string& host, int port, int timeout_ms) {
  const int fd = connect_nonblocking(host, port, timeout_ms);
  if (fd < 0) return false;
  ::close(fd);
  return true;
}

PortProbeResult probe_control_port(const std::string& host, int port, int timeout_ms) {
  PortProbeResult out;
  const int fd = connect_nonblocking(host, port, timeout_ms);
  if (fd < 0) {
    out.state = PortProbeState::Free;
    return out;
  }

  const std::string req =
      "GET /health HTTP/1.1\r\nHost: 127.0.0.1:" + std::to_string(port) +
      "\r\nConnection: close\r\n\r\n";
  size_t sent = 0;
  while (sent < req.size()) {
    pollfd pfd {};
    pfd.fd = fd;
    pfd.events = POLLOUT;
    if (::poll(&pfd, 1, timeout_ms) <= 0) break;
    const ssize_t n = ::send(fd, req.data() + sent, req.size() - sent, MSG_NOSIGNAL);
    if (n <= 0) break;
    sent += static_cast<size_t>(n);
  }

  // Read until the reply is complete (Content-Length or the last chunk), the peer
  // closes, or 64 KiB: a server that ignores Connection: close costs no extra poll.
  std::string resp;
  std::optional<std::string> body;
  char buf[1024];
  while (resp.size() < 65536) {
    pollfd pfd {};
    pfd.fd = fd;
    pfd.events = POLLIN;
    if (::poll(&pfd, 1, timeout_ms) <= 0) break;
    const ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
    if (n <= 0) {
      body = ca::http_body_if_complete(resp, true);
      break;
    }
    resp.append(buf, static_cast<size_t>(n));
    body = ca::http_body_if_complete(resp, false);
    if (body.has_value()) break;
  }
  ::close(fd);

  const bool is_http_200 =
      resp.rfind("HTTP/1.0 200", 0) == 0 || resp.rfind("HTTP/1.1 200", 0) == 0;
  if (is_http_200 && body.has_value() && ca::is_control_health(*body)) {
    out.state = PortProbeState::RoguePlayDashboard;
    out.detail = "CA control server is responding";
  } else {
    out.state = PortProbeState::OccupiedByOther;
    out.detail = "Port " + std::to_string(port) +
                 " is taken by another process (not CA control)";
  }
  return out;
}

std::filesystem::path server_pid_file_path(const std::filesystem::path& data_root) {
  if (data_root.empty()) return {};
  return data_root / "dashboard" / "control_server.pid";
}

PidFileStatus inspect_and_clean_stale_pid_file(const std::filesystem::path& pid_path) {
  PidFileStatus st;
  if (pid_path.empty()) return st;
  std::error_code ec;
  if (!std::filesystem::exists(pid_path, ec)) return st;
  st.existed = true;

  std::ifstream in(pid_path);
  int pid = 0;
  if (in) {
    in >> pid;
  }
  st.pid = pid;
  if (pid > 1 && is_pid_alive_control_server(pid)) {
    st.alive = true;
    return st;
  }
  std::filesystem::remove(pid_path, ec);
  st.removed_stale = !ec;
  return st;
}

bool write_server_pid_file(const std::filesystem::path& pid_path,
                           int pid,
                           const std::string& host,
                           int port) {
  if (pid_path.empty() || pid <= 0) return false;
  std::error_code ec;
  std::filesystem::create_directories(pid_path.parent_path(), ec);
  const auto tmp = pid_path.string() + ".tmp";
  {
    std::ofstream out(tmp, std::ios::trunc);
    if (!out) return false;
    out << pid << "\n" << host << ":" << port << "\n";
  }
  ::chmod(tmp.c_str(), 0600);
  std::filesystem::rename(tmp, pid_path, ec);
  if (ec) {
    std::filesystem::remove(tmp, ec);
    return false;
  }
  return true;
}

void remove_server_pid_file_if_matches(const std::filesystem::path& pid_path, int pid) {
  if (pid_path.empty() || pid <= 0) return;
  std::error_code ec;
  if (!std::filesystem::exists(pid_path, ec)) return;
  int recorded = 0;
  {
    std::ifstream in(pid_path);
    if (in) in >> recorded;
  }
  if (recorded == pid || recorded <= 0) {
    std::filesystem::remove(pid_path, ec);
  }
}

ServerPidInfo peek_server_pid_file(const std::filesystem::path& pid_path) {
  ServerPidInfo info;
  if (pid_path.empty()) return info;
  std::error_code ec;
  if (!std::filesystem::exists(pid_path, ec)) return info;
  info.existed = true;
  std::ifstream in(pid_path);
  std::string endpoint;
  if (in) {
    in >> info.pid;
    in >> endpoint;
  }
  const auto colon = endpoint.rfind(':');
  if (colon != std::string::npos) {
    info.host = endpoint.substr(0, colon);
    try {
      info.port = std::stoi(endpoint.substr(colon + 1));
    } catch (...) {
      info.port = 0;
    }
  }
  info.alive = info.pid > 1 && is_pid_alive_control_server(info.pid);
  return info;
}

namespace {

std::string lower_copy(const std::string& in) {
  std::string out = in;
  for (char& c : out) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return out;
}

bool is_ipv6_literal(const std::string& host) {
  in6_addr a6 {};
  return ::inet_pton(AF_INET6, host.c_str(), &a6) == 1;
}

// 0.0.0.0 or the IPv6 wildcard in any spelling (::, 0:0:0:0:0:0:0:0, [::]).
// Returns 4 or 6 for a wildcard, 0 otherwise.
int wildcard_family(std::string host) {
  if (host.size() >= 2 && host.front() == '[' && host.back() == ']') {
    host = host.substr(1, host.size() - 2);
  }
  in_addr a4 {};
  if (::inet_pton(AF_INET, host.c_str(), &a4) == 1) {
    return a4.s_addr == htonl(INADDR_ANY) ? 4 : 0;
  }
  in6_addr a6 {};
  if (::inet_pton(AF_INET6, host.c_str(), &a6) == 1) {
    return IN6_IS_ADDR_UNSPECIFIED(&a6) ? 6 : 0;
  }
  return 0;
}

}  // namespace

bool is_loopback_host(const std::string& host) {
  std::string lower = lower_copy(host);
  if (lower.size() >= 2 && lower.front() == '[' && lower.back() == ']') {
    lower = lower.substr(1, lower.size() - 2);
  }
  return lower == "127.0.0.1" || lower == "localhost" || lower == "::1";
}

bool is_valid_bind_host(const std::string& host) {
  if (host.empty() || host.size() > 253) return false;
  in_addr a4 {};
  if (::inet_pton(AF_INET, host.c_str(), &a4) == 1) return true;
  if (is_ipv6_literal(host)) return true;
  // RFC 1123 hostname: dot-separated labels of 1..63 letters, digits and '-',
  // not starting or ending with '-'. One trailing dot is allowed.
  std::string name = host;
  if (name.back() == '.') name.pop_back();
  if (name.empty()) return false;
  std::size_t start = 0;
  while (start <= name.size()) {
    const std::size_t dot = name.find('.', start);
    const std::size_t end = dot == std::string::npos ? name.size() : dot;
    const std::size_t len = end - start;
    if (len < 1 || len > 63) return false;
    if (name[start] == '-' || name[end - 1] == '-') return false;
    for (std::size_t i = start; i < end; ++i) {
      const unsigned char c = static_cast<unsigned char>(name[i]);
      if (!std::isalnum(c) && c != '-') return false;
    }
    if (dot == std::string::npos) break;
    start = dot + 1;
  }
  // An all-numeric dotted name is a malformed IPv4 address, not a hostname.
  return name.find_first_not_of("0123456789.") != std::string::npos;
}

std::string connect_host_for_bind(const std::string& host) {
  switch (wildcard_family(host)) {
    case 4: return "127.0.0.1";
    case 6: return "::1";
    default: return host;
  }
}

std::string url_host(const std::string& host) {
  if (is_ipv6_literal(host)) return "[" + host + "]";
  return host;
}

namespace {

// Which Host names the server answers on a non-loopback bind (control/src/server/security.py):
// loopback names, the bound IP literal and the allowed_hosts entries. A hostname is not served
// by name unless it is listed.
std::string served_hosts_note(const std::string& host, bool wildcard) {
  const std::string list = "allowed_hosts (control/config/default.yaml)";
  if (wildcard) {
    return "Only loopback names and the names and IPs listed in " + list +
           " are served; list there the LAN names other machines use.";
  }
  in_addr a4 {};
  if (::inet_pton(AF_INET, host.c_str(), &a4) == 1 || is_ipv6_literal(host)) {
    return "Only loopback names, " + host + " and the names and IPs listed in " + list +
           " are served; list there the LAN names other machines use.";
  }
  return "Only loopback names, the address " + host + " resolves to and the names and IPs "
         "listed in " + list + " are served; list " + host + " there too, with the LAN names "
         "other machines use.";
}

}  // namespace

std::string non_loopback_warning(const std::string& host) {
  // A malformed host gets the validation error instead, not this warning.
  if (host.empty() || is_loopback_host(host) || !is_valid_bind_host(host)) return {};
  const bool wildcard = wildcard_family(host) != 0;
  return std::string("Not loopback: ") +
         (wildcard ? "the server listens on every network interface"
                   : "the server listens on " + host) +
         ", so other machines can reach it. Bearer tokens travel over plain HTTP "
         "(no TLS yet); use this only on a network you trust. " + served_hosts_note(host, wildcard);
}

std::string server_session_kind_arg(const ServerLaunchOptions& options) {
  // The server reports a non-loopback bind as a network session and refuses a declared
  // loopback kind there, so the form's default "loopback" becomes "network" off loopback.
  if (options.session_kind == "loopback" && !is_loopback_host(options.host)) return "network";
  return options.session_kind;
}

std::string validate_server_launch_options(const ServerLaunchOptions& options) {
  if (!is_valid_bind_host(options.host)) {
    return "Host must be an IPv4 or IPv6 address or a hostname, not '" + options.host + "'";
  }
  if (options.port < 1 || options.port > 65535) {
    return "Port must be in 1..65535, not " + std::to_string(options.port);
  }
  if (options.cpu_job_cap < 1 || options.cpu_job_cap > 64) {
    return "CPU job cap must be in 1..64, not " + std::to_string(options.cpu_job_cap);
  }
  if (options.session_kind != "loopback" && options.session_kind != "ssh-forwarded") {
    return "Session kind must be loopback or ssh-forwarded, not " + options.session_kind;
  }
  return {};
}

ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const ServerLaunchOptions& options,
                                          const std::string& python_exe) {
  ServerLaunchSpec spec;
  spec.program = python_exe.empty() ? "python3" : python_exe;
  spec.arguments = {
      "-m",
      "src.main",
      "serve",
      "--host",
      options.host,
      "--port",
      std::to_string(options.port),
      "--cpu-job-cap",
      std::to_string(options.cpu_job_cap),
      "--session-kind",
      server_session_kind_arg(options),
  };
  spec.working_directory = repo_root / "control";
  spec.pythonpath = ".";
  spec.host = options.host;
  spec.port = options.port;
  spec.cpu_job_cap = options.cpu_job_cap;
  spec.session_kind = options.session_kind;
  return spec;
}

ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const std::string& host,
                                          int port,
                                          const std::string& python_exe) {
  ServerLaunchOptions options;
  options.host = host;
  options.port = port;
  return build_server_launch_spec(repo_root, options, python_exe);
}

}  // namespace rp::dashboard
