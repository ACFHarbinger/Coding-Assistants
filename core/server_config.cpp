#include "dashboard/core/server_config.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <cctype>
#include <csignal>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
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

int connect_loopback_nonblocking(const std::string& host, int port, int timeout_ms) {
  if (port < 1 || port > 65535) return -1;
  const std::string ip = (host == "localhost") ? "127.0.0.1" : host;

  sockaddr_in addr {};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  if (::inet_pton(AF_INET, ip.c_str(), &addr.sin_addr) != 1) return -1;

  const int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0) return -1;

  const int flags = ::fcntl(fd, F_GETFL, 0);
  if (flags >= 0) ::fcntl(fd, F_SETFL, flags | O_NONBLOCK);

  int rc = ::connect(fd, reinterpret_cast<const sockaddr*>(&addr), sizeof(addr));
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
    if (std::filesystem::is_regular_file(cur / "control" / "src" / "main.py", ec)) {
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
    if (const char* v = std::getenv("ROGUE_PLAY_REPO"); v != nullptr && *v != '\0') {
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
  const int fd = connect_loopback_nonblocking(host, port, timeout_ms);
  if (fd < 0) return false;
  ::close(fd);
  return true;
}

PortProbeResult probe_control_port(const std::string& host, int port, int timeout_ms) {
  PortProbeResult out;
  const int fd = connect_loopback_nonblocking(host, port, timeout_ms);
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

  std::string resp;
  char buf[1024];
  while (resp.size() < 8192) {
    pollfd pfd {};
    pfd.fd = fd;
    pfd.events = POLLIN;
    if (::poll(&pfd, 1, timeout_ms) <= 0) break;
    const ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
    if (n <= 0) break;
    resp.append(buf, static_cast<size_t>(n));
    if (resp.find("rogue-play-dashboard") != std::string::npos) break;
  }
  ::close(fd);

  const bool is_http_200 =
      resp.rfind("HTTP/1.0 200", 0) == 0 || resp.rfind("HTTP/1.1 200", 0) == 0;
  const bool has_ok = resp.find("\"ok\": true") != std::string::npos ||
                      resp.find("\"ok\":true") != std::string::npos;
  const bool has_service = resp.find("rogue-play-dashboard") != std::string::npos;
  if (is_http_200 && has_ok && has_service) {
    out.state = PortProbeState::RoguePlayDashboard;
    out.detail = "Rogue Play Dashboard control server is responding";
  } else {
    out.state = PortProbeState::OccupiedByOther;
    out.detail = "Port " + std::to_string(port) +
                 " is busy by another process (not Rogue Play Dashboard)";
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

bool is_loopback_host(const std::string& host) {
  // Same loopback set the control-URL policy accepts (url_policy.cpp).
  std::string lower = host;
  for (char& c : lower) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return lower == "127.0.0.1" || lower == "localhost";
}

std::string validate_server_launch_options(const ServerLaunchOptions& options) {
  if (!is_loopback_host(options.host)) {
    return "Host must be loopback (127.0.0.1 or localhost), not " + options.host;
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
      options.session_kind,
  };
  spec.working_directory = repo_root;
  spec.pythonpath = (repo_root / "control").string();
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
