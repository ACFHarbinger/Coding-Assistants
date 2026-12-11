// Live loopback integration test for the native dashboard Curate screen core (#224).
// Runs against a real isolated control server (fresh ROGUE_PLAY_DATA) and
// exercises the whole /sets route family: create, image upload, caption/tags/
// rating, move, warnings, diversity, promote with the adult confirmation.
//
// Spawn first (see README.md), then: curate_live_test --host 127.0.0.1 --port 18879
#include "screens/curate/curate_model.hpp"
#include "core/json/json.hpp"

#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>

#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

using namespace rp::dashboard::curate;

namespace {

struct HttpResponse {
  long status = 0;
  std::string body;
};

HttpResponse http_request(const std::string& host, int port, const std::string& method,
                          const std::string& path, const std::string& body_bytes = "",
                          const std::string& content_type = "application/json",
                          const std::string& image_name = "") {
  int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  assert(fd >= 0);
  timeval timeout{};
  timeout.tv_sec = 10;
  assert(::setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0);
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(static_cast<uint16_t>(port));
  assert(::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1);
  assert(::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0);

  std::string request = method + " " + path + " HTTP/1.1\r\nHost: " + host + ":" +
                        std::to_string(port) + "\r\nConnection: close\r\n";
  if (!body_bytes.empty()) {
    request += "Content-Type: " + content_type + "\r\nContent-Length: " +
               std::to_string(body_bytes.size()) + "\r\n";
  }
  if (!image_name.empty()) {
    request += std::string(kImageNameHeaderTitle) + ": " + image_name + "\r\n";
  }
  request += "\r\n";
  request += body_bytes;
  size_t sent = 0;
  while (sent < request.size()) {
    const ssize_t n = ::send(fd, request.data() + sent, request.size() - sent, 0);
    assert(n > 0);
    sent += static_cast<size_t>(n);
  }

  std::string raw;
  char buf[16384];
  for (;;) {
    const ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
    if (n > 0) raw.append(buf, static_cast<size_t>(n));
    if (n <= 0) break;
  }
  ::close(fd);

  const size_t header_end = raw.find("\r\n\r\n");
  assert(header_end != std::string::npos);
  const std::string head = raw.substr(0, header_end);
  assert(head.rfind("HTTP/1.1 ", 0) == 0 || head.rfind("HTTP/1.0 ", 0) == 0);
  HttpResponse out;
  out.status = std::strtol(head.substr(9, 3).c_str(), nullptr, 10);
  out.body = raw.substr(header_end + 4);
  return out;
}

// 1x1 transparent PNG (decodes to 1x1, so the server records real dims and the
// short_side warning fires).
const std::string kTinyPng = {
    '\x89', 'P', 'N', 'G', '\x0d', '\x0a', '\x1a', '\x0a', '\x00', '\x00', '\x00', '\x0d',
    'I', 'H', 'D', 'R', '\x00', '\x00', '\x00', '\x01', '\x00', '\x00', '\x00', '\x01',
    '\x08', '\x06', '\x00', '\x00', '\x00', '\x1f', '\x15', '\xc4', '\x89', '\x00', '\x00', '\x00',
    '\x0d', 'I', 'D', 'A', 'T', 'x', '\xda', 'c', '\xfc', '\xcf', '\xc0', 'P',
    '\x0f', '\x00', '\x04', '\x85', '\x01', '\x80', '\x84', '\xa9', '\x8c', '!', '\x00', '\x00',
    '\x00', '\x00', 'I', 'E', 'N', 'D', '\xae', 'B', '`', '\x82'
};

}  // namespace

int main(int argc, char** argv) {
  std::string host = "127.0.0.1";
  int port = 18879;
  for (int i = 1; i < argc; ++i) {
    const std::string flag = argv[i];
    if (flag == "--host" && i + 1 < argc) host = argv[++i];
    else if (flag == "--port" && i + 1 < argc) port = std::stoi(argv[++i]);
  }

  // 1. Fresh server: no sets.
  {
    const auto r = http_request(host, port, "GET", sets_url());
    assert(r.status == 200);
    assert(sets_from_json(r.body).empty());
  }

  // 2. Create a set; the id slugs from the name.
  std::string set_id;
  {
    const auto r = http_request(host, port, "POST", sets_url(), create_set_request_json("Card Art Test"));
    assert(r.status == 201);
    const auto sets = sets_from_json(std::string("{\"sets\":[") + r.body + "]}");
    assert(sets.size() == 1);
    set_id = sets[0].id;
    assert(!set_id.empty());
  }

  // 3. Upload a PNG into the inbox (raw bytes, sanitized name).
  {
    const std::string name = sanitize_upload_name("hero shot.png");
    assert(name == "heroshot.png");
    const auto r = http_request(host, port, "POST", set_image_upload_url(set_id), kTinyPng, "image/png",
                                name);
    assert(r.status == 200);
    SetImage uploaded = set_image_from_json(r.body);
    assert(uploaded.name == name);
    assert(uploaded.bucket == Bucket::Inbox);
    assert(uploaded.width == 1 && uploaded.height == 1);
    assert(!uploaded.sha256.empty());
  }

  // 4. Caption, tags and overseer rating persist through the detail route.
  const std::string image = "heroshot.png";
  {
    assert(http_request(host, port, "POST", set_url(set_id) + "/caption",
                        caption_request_json(image, "wood, dummy practice"))
               .status == 200);
    assert(http_request(host, port, "POST", set_url(set_id) + "/tags",
                        tags_request_json(image, {"wood", "dummy"}))
               .status == 200);
    assert(http_request(host, port, "POST", set_url(set_id) + "/rating",
                        rating_request_json(image, 4))
               .status == 200);
    const auto r = http_request(host, port, "GET", set_url(set_id));
    assert(r.status == 200);
    ArtSet set = art_set_from_json(r.body);
    assert(set.images.size() == 1);
    assert(set.images[0].caption == "wood, dummy practice");
    assert(set.images[0].tags.size() == 2 && set.images[0].tags[0] == "wood");
    assert(set.images[0].has_overseer_rating && set.images[0].overseer_rating == 4);
  }

  // 5. Warnings: the 1x1 fixture trips the short-side rule.
  {
    const auto r = http_request(host, port, "GET", set_warnings_url(set_id));
    assert(r.status == 200);
    const auto warnings = warnings_from_json(r.body);
    bool saw_short_side = false;
    for (const auto& warning : warnings) {
      if (warning.code == "short_side" && warning.image == image) saw_short_side = true;
    }
    assert(saw_short_side);
  }

  // 6. Diversity counts the image and its tag.
  {
    const auto r = http_request(host, port, "GET", set_diversity_url(set_id));
    assert(r.status == 200);
    DiversitySpread spread = diversity_from_json(r.body);
    assert(spread.images == 1 && spread.unique_sha == 1);
    assert(spread.buckets.at("inbox") == 1);
    assert(spread.tags.at("wood") == 1 && spread.tags.at("dummy") == 1);
  }

  // 7. Move to kept, then promote with the confirmation: training manifest.
  {
    assert(http_request(host, port, "POST", set_url(set_id) + "/move",
                        move_request_json(image, Bucket::Kept))
               .status == 200);
    const auto r = http_request(host, port, "POST", set_url(set_id) + "/promote",
                                promote_request_json(true));
    assert(r.status == 200);
    rp::dashboard::json::JsonValue payload;
    assert(rp::dashboard::json::json_parse(r.body, payload));
    assert(!payload.at("ready_dir").as_string().empty());
    assert(payload.at("training_manifest").as_bool());
  }

  std::cout << "curate_live_test: all live route checks passed\n";
  return 0;
}
