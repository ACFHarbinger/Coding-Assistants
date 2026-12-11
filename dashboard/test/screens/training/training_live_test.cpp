// Live POSIX loopback HTTP integration test for the Training screen (#229)
// against a real local control server (GET /training, GET /training/networks,
// GET /browse).
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <algorithm>
#include <sstream>
#include <string>

#include "screens/training/training_model.hpp"

using namespace rp::dashboard::training;

namespace {

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

std::pair<int, std::string> http_call(const std::string& host, int port, const std::string& path) {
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

  auto [st_plan, body_plan] = http_call(host, port, "/training");
  expect(st_plan == 200, "GET /training HTTP 200");
  TrainingPlan plan;
  expect(parse_training_plan_json(body_plan, plan), "parse /training body");
  expect(!plan.command.empty(), "plan command present");
  expect(plan.resolution > 0 && plan.epochs > 0, "plan hyperparameters");

  auto [st_net, body_net] = http_call(host, port, "/training/networks");
  expect(st_net == 200, "GET /training/networks HTTP 200");
  std::vector<NetworkVariant> variants;
  expect(parse_networks_json(body_net, variants) && !variants.empty(), "parse network plans");
  const auto lora = std::find_if(variants.begin(), variants.end(),
                                 [](const NetworkVariant& v) { return v.id == "lora"; });
  expect(lora != variants.end(), "pinned lora plan present");
  // Availability tracks the pinned trainer's networks/ folder; on hosts
  // without the vendor submodule every variant is honestly "unavailable".
  for (const NetworkVariant& variant : variants) {
    expect(!variant.module.empty() && !variant.command.empty(),
           "variant " + variant.id + " has module and command");
  }

  auto [st_br, body_br] = http_call(host, port, browse_url(""));
  expect(st_br == 200, "GET /browse HTTP 200");
  BrowseResult browse;
  expect(parse_browse_json(body_br, browse), "parse /browse body");
  expect(!browse.path.empty(), "browse resolves a path");

  std::cout << "training_live_test: ALL LIVE CONTROL-SERVER CHECKS PASS\n";
  return 0;
}
