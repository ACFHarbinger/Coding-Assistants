// Live loopback integration test for the native dashboard Review screen (#219).
// Runs against a real isolated control server (fresh ROGUE_PLAY_DATA, media
// roots pointed at fixture dirs via ROUGE_PLAY_MEDIA_* env overrides) and
// exercises every route the Review screen uses: /media, /media/list,
// /media/verdicts, /media/verdict, /media/seen, /media/seen/dir,
// /media/unreviewed, /media/info, /gallery, /media/file.
//
// Spawn first (see README.md), then: review_live_test --host 127.0.0.1 --port 18879
#include "screens/review/review_model.hpp"

#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>

#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

using namespace rp::dashboard::review;

namespace {

struct HttpResponse {
  long status = 0;
  std::string body;
};

// Minimal HTTP/1.1 client over loopback TCP: sends Connection: close and reads
// until EOF (the control server closes the connection).
HttpResponse http_request(const std::string& host, int port, const std::string& method,
                          const std::string& path, const std::string& json_body = "") {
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
  if (!json_body.empty()) {
    request += "Content-Type: application/json\r\nContent-Length: " + std::to_string(json_body.size()) +
               "\r\n";
  }
  request += "\r\n";
  request += json_body;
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

JsonValue must_parse(const std::string& body) {
  JsonValue v;
  if (!json_parse(body, v)) {
    std::cerr << "unparseable JSON body: " << body.substr(0, 400) << "\n";
    assert(false && "JSON parse failed");
  }
  return v;
}

}  // namespace

int main(int argc, char** argv) {
  std::string host = "127.0.0.1";
  int port = 18879;
  for (int i = 1; i < argc; ++i) {
    const std::string flag = argv[i];
    if (flag == "--host" && i + 1 < argc) host = argv[++i];
    else if (flag == "--port" && i + 1 < argc) port = std::stoi(argv[++i]);
  }

  // 1. Roots: the fixture concepts root must be present.
  {
    const auto r = http_request(host, port, "GET", "/media");
    assert(r.status == 200);
    const auto roots = roots_from_json(r.body);
    bool concepts_present = false;
    for (const auto& [id, present] : roots) {
      if (id == "concepts") concepts_present = present;
    }
    assert(concepts_present);
  }

  // 2. Listing: fixture files with server-computed reviewed/seen flags.
  MediaListing first;
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "", std::nullopt));
    assert(r.status == 200);
    auto listing = media_listing_from_json(r.body);
    assert(listing.has_value());
    first = *listing;
    bool saw_batch = false;
    for (const auto& d : first.dirs)
      if (d == "batch-01") saw_batch = true;
    assert(saw_batch);
  }
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01", std::nullopt));
    assert(r.status == 200);
    auto listing = media_listing_from_json(r.body);
    assert(listing.has_value());
    assert(listing->files.size() == 2);  // hero.png + side.png
    assert(listing->dirs.size() == 1 && listing->dirs[0] == "nested");
    const MediaFile* hero = nullptr;
    for (const auto& f : listing->files)
      if (f.name == "hero.png") hero = &f;
    assert(hero != nullptr);
    assert(hero->kind == Kind::Image);
    assert(hero->has_record);              // hero.take.json sits next to it
    assert(!hero->reviewed && !hero->seen);
    // Nested reach for the folder tree.
    const auto nested =
        http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01/nested", std::nullopt));
    auto nested_listing = media_listing_from_json(nested.body);
    assert(nested_listing.has_value());
    assert(nested_listing->files.size() == 1 && nested_listing->files[0].name == "deep.png");
  }

  // 3. Unreviewed baseline over the fixture roots only.
  long long baseline_total = 0;
  {
    const auto r = http_request(host, port, "GET", media_unreviewed_url(std::nullopt));
    assert(r.status == 200);
    const UnreviewedCount count = unreviewed_from_json(r.body);
    baseline_total = count.total;
    assert(baseline_total == 3);  // hero, side, deep (packs are view-only and excluded)
    assert(count.by_root.at("concepts") == 3);
    assert(count.by_root.count("packs") == 0);  // packs is a gallery root, not a media root
  }

  // 4. Verdicts: empty at first, then a keep round-trips into the listing.
  {
    const auto r = http_request(host, port, "GET", media_verdicts_url(Library::Concepts, "batch-01", std::nullopt));
    assert(r.status == 200);
    const VerdictIndex index = index_verdicts(must_parse(r.body));
    assert(index.empty());
  }
  {
    const auto r = http_request(host, port, "POST", "/media/verdict",
                                verdict_request_json(Library::Concepts, "batch-01/hero.png", "keep", "identity good",
                                                     true, std::nullopt, 4));
    assert(r.status == 200);
  }
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01", std::nullopt));
    auto listing = media_listing_from_json(r.body);
    assert(listing.has_value());
    const MediaFile* hero = nullptr;
    for (const auto& f : listing->files)
      if (f.name == "hero.png") hero = &f;
    assert(hero != nullptr && hero->reviewed);
  }

  // 5. Take record via /media/info.
  {
    const auto r = http_request(host, port, "GET", media_info_url(Library::Concepts, "batch-01/hero.png", std::nullopt));
    assert(r.status == 200);
    long long size = 0;
    JsonValue record;
    assert(media_info_from_json(r.body, size, record));
    assert(size > 0 && record.at("fps").as_int() == 16);
  }

  // 6. Single mark-read (auto-seen on open in the UI).
  {
    const auto r = http_request(host, port, "POST", "/media/seen",
                                seen_request_json(Library::Concepts, "batch-01/side.png", std::nullopt));
    assert(r.status == 200);
  }
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01", std::nullopt));
    auto listing = media_listing_from_json(r.body);
    assert(listing.has_value());
    for (const auto& f : listing->files) {
      if (f.name == "side.png") assert(f.seen);
    }
  }

  // 7. Mark-all-read on a folder, recursively (right-click menu path).
  {
    const auto r = http_request(host, port, "POST", "/media/seen/dir",
                                seen_dir_request_json(Library::Concepts, "batch-01", std::nullopt, true));
    assert(r.status == 200);
    const MarkDirResult result = mark_dir_result_from_json(r.body);
    assert(result.root == "concepts");
    assert(result.dir == "batch-01");
    assert(result.files == 3);     // hero + side + nested deep
    assert(result.folders == 2);   // batch-01 and batch-01/nested
    // side.png was already seen (step 6); a verdict does not set "seen", so the
    // dir mark newly marks hero.png and deep.png.
    assert(result.marked == 2);
    assert(format_mark_notice(result, true) == "Marked 2 new of 3 files as read in 2 folders");
  }
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01/nested", std::nullopt));
    auto listing = media_listing_from_json(r.body);
    assert(listing.has_value());
    assert(listing->files[0].seen);
  }

  // 8. Unreviewed counts drop after verdict + seen.
  {
    const auto r = http_request(host, port, "GET", media_unreviewed_url(std::nullopt));
    const UnreviewedCount count = unreviewed_from_json(r.body);
    // hero.png (verdict), side.png + deep.png (seen) left the concepts queue;
    // packs never counted (view-only).
    assert(count.total == 0);
    assert(count.by_root.at("concepts") == 0);
  }

  // 9. Packs gallery + image bytes (read-only browser path).
  {
    const auto r = http_request(host, port, "GET", gallery_url("", std::nullopt));
    assert(r.status == 200);
    auto packs = pack_listing_from_json(r.body);
    assert(packs.has_value());
    assert(packs->images.size() == 1 && packs->images[0].name == "pack.png");
  }
  {
    const auto r = http_request(host, port, "GET", "/media/file?root=concepts&path=batch-01%2Fhero.png");
    assert(r.status == 200);
    assert(r.body.size() >= 8 && r.body.compare(0, 8, "\x89PNG\r\n\x1a\n", 8) == 0);
  }

  // 10. The model consumes the live payloads the way the grid does.
  {
    const auto r = http_request(host, port, "GET", media_list_url(Library::Concepts, "batch-01", std::nullopt));
    auto listing = media_listing_from_json(r.body);
    std::vector<GridItem> items;
    for (const auto& f : listing->files) {
      GridItem item;
      item.library = Library::Concepts;
      item.name = f.name;
      item.kind = f.kind;
      item.rel = "batch-01/" + f.name;
      item.seen = f.seen;
      item.reviewed = f.reviewed;
      items.push_back(item);
    }
    ItemFilter unreviewed;
    unreviewed.unreviewed_only = true;
    assert(filter_items(items, unreviewed, {}).empty());  // everything reviewed or seen
  }

  (void)first;
  std::cout << "review_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
  return 0;
}
