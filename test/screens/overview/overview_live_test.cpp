// Live POSIX loopback HTTP integration test for Overview (#222) against a real
// local control server (`GET /overview`).

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/overview/overview_model.hpp"

using namespace rp::dashboard::overview;

namespace {

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

std::pair<int, std::string> http_get(const std::string& host, int port, const std::string& path) {
  int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  expect(fd >= 0, "socket() failed");
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  expect(::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1, "inet_pton failed");
  expect(::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0, "connect failed");

  std::ostringstream req;
  req << "GET " << path << " HTTP/1.1\r\nHost: " << host << ":" << port
      << "\r\nConnection: close\r\n\r\n";
  const std::string s = req.str();
  (void)::send(fd, s.data(), s.size(), 0);
  std::string raw;
  char buf[4096];
  while (true) {
    ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
    if (n <= 0) break;
    raw.append(buf, static_cast<size_t>(n));
  }
  ::close(fd);
  size_t sep = raw.find("\r\n\r\n");
  if (sep == std::string::npos) return {0, ""};
  int status = 0;
  std::string line = raw.substr(0, raw.find("\r\n"));
  size_t sp = line.find(' ');
  if (sp != std::string::npos) status = std::atoi(line.c_str() + sp + 1);
  return {status, raw.substr(sep + 4)};
}

}  // namespace

int main(int argc, char** argv) {
  std::string host = "127.0.0.1";
  int port = 18881;
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::string(argv[i]) == "--host") host = argv[++i];
    else if (std::string(argv[i]) == "--port") port = std::atoi(argv[++i]);
  }

  auto [status, body] = http_get(host, port, "/overview");
  expect(status == 200, "GET /overview returned HTTP " + std::to_string(status));
  OverviewData data;
  expect(parse_overview_json(body, data), "parse live /overview JSON");
  expect(data.pipeline.size() >= 4, "live /overview returned pipeline steps");
  std::cout << "overview_live_test: PASS (pipeline_steps=" << data.pipeline.size()
            << ", prompts=" << data.prompts << ", workflows=" << data.workflows.size() << ")\n";
  return 0;
}
