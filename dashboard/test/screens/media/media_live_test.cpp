#include "screens/media/media_core_model.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <iostream>
#include <sstream>
#include <string>

using namespace rp::dashboard::media;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;

namespace {

struct HttpResponse {
    int status{0};
    std::string body;
};

HttpResponse http_request(const std::string& host,
                          int port,
                          const std::string& method,
                          const std::string& path,
                          const std::string& json_body = "") {
    int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    assert(fd >= 0);

    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<uint16_t>(port));
    assert(::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1);
    assert(::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0);

    std::ostringstream req;
    req << method << " " << path << " HTTP/1.1\r\n"
        << "Host: " << host << ":" << port << "\r\n"
        << "Connection: close\r\n";
    if (!json_body.empty()) {
        req << "Content-Type: application/json\r\n"
            << "Content-Length: " << json_body.size() << "\r\n";
    }
    req << "\r\n" << json_body;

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

    // 1. GET /media roots
    auto r1 = http_request(host, port, "GET", media_roots_url());
    assert(r1.status == 200);
    JsonValue v1;
    assert(json_parse(r1.body, v1));
    const auto roots = parse_media_roots(v1);
    assert(roots.size() >= 5);

    // 2. GET /media/list?root=concepts&path=hero
    auto r2 = http_request(host, port, "GET", media_list_url("concepts", "hero"));
    assert(r2.status == 200);
    JsonValue v2;
    assert(json_parse(r2.body, v2));
    const auto listing = parse_media_listing(v2);
    assert(listing.files.size() == 2);
    assert(listing.files[0].seen == false);

    // 3. GET /media/file returns real PNG bytes
    auto r3 = http_request(host, port, "GET", media_file_url("concepts", listing.files[0].rel_path));
    assert(r3.status == 200);
    assert(r3.body.size() >= 8 && r3.body[1] == 'P' && r3.body[2] == 'N' && r3.body[3] == 'G');

    // 4. GET /media/info
    auto r4 = http_request(host, port, "GET", media_info_url("concepts", listing.files[0].rel_path));
    assert(r4.status == 200);
    JsonValue v4;
    assert(json_parse(r4.body, v4));
    const auto info = parse_media_info(v4);
    assert(info.size_bytes > 0);

    // 5. POST /media/verdict + GET /media/verdicts
    auto r5 = http_request(
        host, port, "POST", media_verdict_path(),
        json_stringify(build_media_verdict_payload("concepts", listing.files[0].rel_path, "keep", "live ok", 4, true)));
    assert(r5.status == 200 || r5.status == 201);

    auto r6 = http_request(host, port, "GET", media_verdicts_url("concepts"));
    assert(r6.status == 200);
    JsonValue v6;
    assert(json_parse(r6.body, v6));
    assert(!parse_media_verdicts(v6).empty());

    // 6. POST /media/seen/dir recursive marks folder read
    auto r7 = http_request(
        host, port, "POST", media_seen_dir_path(),
        json_stringify(build_media_seen_dir_payload("concepts", "hero", true)));
    assert(r7.status == 200);
    JsonValue v7;
    assert(json_parse(r7.body, v7));
    const auto sd = parse_media_seen_dir(v7);
    assert(sd.files >= 2);

    // 7. Re-list confirms seen == true
    auto r8 = http_request(host, port, "GET", media_list_url("concepts", "hero"));
    assert(r8.status == 200);
    JsonValue v8;
    assert(json_parse(r8.body, v8));
    const auto after = parse_media_listing(v8);
    assert(after.files[0].seen && after.files[1].seen);

    std::cout << "media_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
    return 0;
}
