#include "screens/gallery/gallery_core_model.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <iostream>
#include <sstream>
#include <string>

using namespace rp::dashboard::gallery;
using rp::dashboard::json_util::json_parse;

namespace {

struct HttpResponse {
    int status{0};
    std::string body;
};

HttpResponse http_get(const std::string& host, int port, const std::string& path) {
    int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    assert(fd >= 0);

    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<uint16_t>(port));
    assert(::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1);
    assert(::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0);

    std::ostringstream req;
    req << "GET " << path << " HTTP/1.1\r\n"
        << "Host: " << host << ":" << port << "\r\n"
        << "Connection: close\r\n\r\n";
    const std::string raw = req.str();
    size_t sent = 0;
    while (sent < raw.size()) {
        ssize_t n = ::send(fd, raw.data() + sent, raw.size() - sent, 0);
        assert(n > 0);
        sent += static_cast<size_t>(n);
    }

    std::string resp_raw;
    char buf[8192];
    for (;;) {
        ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
        if (n <= 0) break;
        resp_raw.append(buf, static_cast<size_t>(n));
    }
    ::close(fd);

    const size_t sep = resp_raw.find("\r\n\r\n");
    assert(sep != std::string::npos);
    HttpResponse resp;
    resp.body = resp_raw.substr(sep + 4);
    const size_t sp = resp_raw.find(' ');
    assert(sp != std::string::npos);
    resp.status = std::stoi(resp_raw.substr(sp + 1, 3));
    return resp;
}

}  // namespace

int main(int argc, char** argv) {
    std::string host = "127.0.0.1";
    int port = 18881;
    for (int i = 1; i + 1 < argc; ++i) {
        std::string flag = argv[i];
        if (flag == "--host") host = argv[++i];
        else if (flag == "--port") port = std::stoi(argv[++i]);
    }

    // 1. List root of ROGUE_PLAY_PACKS
    auto r1 = http_get(host, port, gallery_list_url());
    assert(r1.status == 200);
    JsonValue v1;
    assert(json_parse(r1.body, v1));
    const auto root_listing = parse_gallery_listing(v1);
    assert(root_listing.dirs.size() == 1 && root_listing.dirs[0] == "pack_alpha");

    // 2. List pack_alpha (PRIVATE & reviews must never appear)
    auto r2 = http_get(host, port, gallery_list_url("pack_alpha"));
    assert(r2.status == 200);
    JsonValue v2;
    assert(json_parse(r2.body, v2));
    const auto sub_listing = parse_gallery_listing(v2);
    assert(sub_listing.dirs.empty());
    assert(sub_listing.images.size() == 2);

    // 3. Fetch real image bytes via /gallery/image
    auto r3 = http_get(host, port, gallery_image_url(sub_listing.images[0].rel_path));
    assert(r3.status == 200);
    assert(r3.body.size() >= 8 && r3.body[1] == 'P' && r3.body[2] == 'N' && r3.body[3] == 'G');

    // 4. Server refuses PRIVATE access
    auto r4 = http_get(host, port, gallery_list_url("pack_alpha/PRIVATE"));
    assert(r4.status == 400 || r4.status == 403 || r4.status == 404);

    std::cout << "gallery_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
    return 0;
}
