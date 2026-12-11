// Live POSIX loopback HTTP integration test for Job Queue (#222) against a real
// local control server (`/workflows`, `/jobs`, `/jobs/<id>/rating`, `/decision`).

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/jobs/jobs_model.hpp"

using namespace rp::dashboard::jobs;

namespace {

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

std::pair<int, std::string> http_call(const std::string& host,
                                      int port,
                                      const std::string& method,
                                      const std::string& path,
                                      const std::string& body = "") {
  int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  expect(fd >= 0, "socket() failed");
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  expect(::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1, "inet_pton failed");
  expect(::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0, "connect failed");

  std::ostringstream req;
  req << method << " " << path << " HTTP/1.1\r\nHost: " << host << ":" << port
      << "\r\nConnection: close\r\n";
  if (!body.empty()) {
    req << "Content-Type: application/json\r\nContent-Length: " << body.size() << "\r\n";
  }
  req << "\r\n" << body;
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

  auto [st_wf, body_wf] = http_call(host, port, "GET", "/workflows");
  expect(st_wf == 200, "GET /workflows HTTP 200");
  std::vector<std::string> wfs;
  expect(parse_workflows_json(body_wf, wfs) && !wfs.empty(), "at least 1 workflow on repo");

  auto [st_cr, body_cr] = http_call(
      host, port, "POST", "/jobs",
      build_create_job_payload(wfs[0], "live smoke prompt", 12345, "dashboard.smoke.222"));
  expect(st_cr == 200 || st_cr == 201,
         "POST /jobs HTTP " + std::to_string(st_cr) + " " + body_cr);
  JobRecord created;
  expect(parse_job_json(body_cr, created), "parse created job");

  auto [st_ls, body_ls] = http_call(host, port, "GET", "/jobs");
  expect(st_ls == 200, "GET /jobs HTTP 200");
  std::vector<JobRecord> listed;
  expect(parse_jobs_list_json(body_ls, listed) && !listed.empty(), "GET /jobs includes created job");

  auto [st_rt, body_rt] = http_call(host, port, "POST", "/jobs/" + created.id + "/rating",
                                    build_rating_payload(4, "solid draft"));
  expect(st_rt == 200, "POST /jobs/<id>/rating HTTP 200: " + body_rt);

  auto [st_dec, body_dec] = http_call(host, port, "POST", "/jobs/" + created.id + "/decision",
                                      build_decision_payload("reject", "smoke cleanup"));
  expect(st_dec == 200, "POST /jobs/<id>/decision HTTP 200: " + body_dec);
  JobRecord decided;
  expect(parse_job_json(body_dec, decided) && decided.status == "rejected", "job rejected");

  std::cout << "jobs_live_test: ALL 5 LIVE CONTROL-SERVER CHECKS PASS\n";
  return 0;
}
