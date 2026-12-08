// Live POSIX loopback HTTP integration test for the Search screen (#229)
// against a real local control server (POST /catalog/search and
// POST /pipeline/query/preview). GET /session is optional on this server and
// its failure path (default overseer) is covered by the unit tests.
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/search/search_model.hpp"

using namespace rp::dashboard::search;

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

  TagQueryDraft draft = empty_query_draft();
  draft.include = {"smile"};
  draft.exclude = {"hat"};

  auto [st_pv, body_pv] = http_call(host, port, "POST", "/pipeline/query/preview",
                                    build_preview_payload("danbooru", draft, "overseer"));
  expect(st_pv == 200, "POST /pipeline/query/preview HTTP 200");
  PreviewResponse preview;
  expect(parse_preview_response(body_pv, preview), "parse preview response");
  // The permanent banned-tag filters are always part of the effective query
  // and are locked (never removable) — the review-visibility invariant.
  // Transient query excludes are mirrored as removable job chips.
  bool saw_permanent = false;
  for (const LockedChip& chip : preview.effective.locked_excludes) {
    expect(!chip.locked || !chip.removable, "locked chip never removable: " + chip.tag);
    if (chip.locked && !chip.removable) saw_permanent = true;
  }
  expect(saw_permanent, "permanent locked excludes present");
  expect(!preview.effective.effective_exclude_tags.empty(), "effective excludes unioned");

  auto [st_se, body_se] = http_call(host, port, "POST", "/catalog/search",
                                    build_search_payload("danbooru", draft, 24));
  expect(st_se == 200, "POST /catalog/search HTTP 200");
  SearchResponse search;
  expect(parse_search_response(body_se, search), "parse search response");

  std::cout << "search_live_test: ALL LIVE CONTROL-SERVER CHECKS PASS\n";
  return 0;
}
