// Live POSIX loopback HTTP integration test for the Drafts screen (#229)
// against a real local control server (GET /workflows, GET/POST /drafts,
// POST /drafts/<id>/assist, POST /drafts/<id>/accept).
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/drafts/drafts_model.hpp"

using namespace rp::dashboard::drafts;

namespace {

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

std::pair<int, std::string> http_call(const std::string& host, int port,
                                      const std::string& method, const std::string& path,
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
  if (!body.empty())
    req << "Content-Type: application/json\r\nContent-Length: " << body.size() << "\r\n";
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
  std::vector<Draft> none;
  (void)none;

  // Minimal workflows parse: reuse the drafts payload round-trip against the
  // server list shape ({"workflows": ["a", ...]}).
  // We only need the first workflow name; parse it inline.
  std::string workflow;
  {
    size_t pos = body_wf.find("\"workflows\"");
    expect(pos != std::string::npos, "workflows key present");
    size_t first = body_wf.find('"', body_wf.find('[', pos) + 1);
    size_t last = body_wf.find('"', first + 1);
    expect(first != std::string::npos && last != std::string::npos, "first workflow quoted");
    workflow = body_wf.substr(first + 1, last - first - 1);
  }
  expect(!workflow.empty(), "at least one workflow on repo");

  const std::string payload = build_create_draft_payload("Live draft 229", workflow,
                                                         "dashboard.live.229", "live prompt", 424242);
  auto [st_cr, body_cr] = http_call(host, port, "POST", "/drafts", payload);
  expect(st_cr == 201, "POST /drafts HTTP 201: " + body_cr);
  Draft created;
  expect(parse_draft_json(body_cr, created) && !created.id.empty(), "parse created draft");
  expect(created.status == "open" && created.seed == 424242, "created draft fields");

  auto [st_ls, body_ls] = http_call(host, port, "GET", "/drafts");
  expect(st_ls == 200, "GET /drafts HTTP 200");
  std::vector<Draft> drafts;
  expect(parse_drafts_json(body_ls, drafts), "parse drafts list");
  expect(!filter_drafts(drafts, "Live draft 229").empty(), "created draft listed");

  auto [st_as, body_as] = http_call(host, port, "POST", "/drafts/" + created.id + "/assist",
                                    build_assist_payload(9933, "live prompt"));
  expect(st_as == 200, "POST /drafts/<id>/assist HTTP 200");
  AssistResult assist;
  expect(parse_assist_json(body_as, assist), "parse assist response");
  // No llama.cpp server runs during the live test; an honest "unavailable"
  // is the expected shape here.
  expect(!assist.available, "assist reports the local model unavailable");

  auto [st_ac, body_ac] = http_call(host, port, "POST", "/drafts/" + created.id + "/accept", "{}");
  expect(st_ac == 200, "POST /drafts/<id>/accept HTTP 200: " + body_ac);
  AcceptResult accept;
  expect(parse_accept_json(body_ac, accept), "parse accept response");
  expect(!accept.job_id.empty() && accept.draft_status == "accepted", "accept queued a job");

  auto [st_dupe, body_dupe] = http_call(host, port, "POST", "/drafts/" + created.id + "/accept", "{}");
  expect(st_dupe == 409, "second accept is rejected with 409: " + body_dupe);

  std::cout << "drafts_live_test: ALL LIVE CONTROL-SERVER CHECKS PASS\n";
  return 0;
}
