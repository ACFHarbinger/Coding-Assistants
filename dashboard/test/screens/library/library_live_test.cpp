// Live POSIX loopback HTTP integration test for Library (#222) against a real
// local control server (`GET /catalog`, `GET /ledger`).

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/library/library_model.hpp"

using namespace rp::dashboard::library;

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

  auto [st_c, body_c] = http_get(host, port, "/catalog");
  expect(st_c == 200, "GET /catalog HTTP " + std::to_string(st_c));
  CatalogData cat;
  expect(parse_catalog_json(body_c, cat), "parse live /catalog");
  expect(!cat.workflows.empty(), "live /catalog has workflows");

  auto [st_l, body_l] = http_get(host, port, "/ledger");
  expect(st_l == 200, "GET /ledger HTTP " + std::to_string(st_l));
  LedgerData led;
  expect(parse_ledger_json(body_l, led), "parse live /ledger");
  expect(!led.models_root.empty(), "live /ledger returned models_root");

  std::cout << "library_live_test: PASS (workflows=" << cat.workflows.size()
            << ", prompts=" << cat.prompts.size() << ", ledger_rows=" << led.rows.size() << ")\n";
  return 0;
}
