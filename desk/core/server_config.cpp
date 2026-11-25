#include "desk/core/server_config.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

namespace rp::desk {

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

bool is_loopback_port_open(const std::string& host, int port, int timeout_ms) {
  if (port < 1 || port > 65535) return false;
  const std::string ip = (host == "localhost") ? "127.0.0.1" : host;

  sockaddr_in addr {};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  if (::inet_pton(AF_INET, ip.c_str(), &addr.sin_addr) != 1) return false;

  const int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0) return false;

  const int flags = ::fcntl(fd, F_GETFL, 0);
  if (flags >= 0) ::fcntl(fd, F_SETFL, flags | O_NONBLOCK);

  int rc = ::connect(fd, reinterpret_cast<const sockaddr*>(&addr), sizeof(addr));
  bool open = false;
  if (rc == 0) {
    open = true;
  } else if (errno == EINPROGRESS) {
    pollfd pfd {};
    pfd.fd = fd;
    pfd.events = POLLOUT;
    if (::poll(&pfd, 1, timeout_ms) > 0 && (pfd.revents & POLLOUT)) {
      int so_err = 0;
      socklen_t len = sizeof(so_err);
      if (::getsockopt(fd, SOL_SOCKET, SO_ERROR, &so_err, &len) == 0 && so_err == 0) {
        open = true;
      }
    }
  }
  ::close(fd);
  return open;
}

ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const std::string& host,
                                          int port,
                                          const std::string& python_exe) {
  ServerLaunchSpec spec;
  spec.program = python_exe.empty() ? "python3" : python_exe;
  spec.arguments = {
      "-m",
      "src.main",
      "serve",
      "--host",
      host,
      "--port",
      std::to_string(port),
  };
  spec.working_directory = repo_root;
  spec.pythonpath = (repo_root / "control").string();
  spec.host = host;
  spec.port = port;
  return spec;
}

}  // namespace rp::desk
