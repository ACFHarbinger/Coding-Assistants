#include "screens/studio/studio_model.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <iostream>
#include <sstream>
#include <string>

using namespace rp::dashboard::studio;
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
    const std::string hdr = resp_raw.substr(0, sep);
    HttpResponse resp;
    resp.body = resp_raw.substr(sep + 4);
    const size_t sp = hdr.find(' ');
    assert(sp != std::string::npos);
    resp.status = std::stoi(hdr.substr(sp + 1, 3));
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

    // 1. GET /workflows
    auto wf_r = http_request(host, port, "GET", workflows_list_path());
    assert(wf_r.status == 200);
    JsonValue wf_v;
    assert(json_parse(wf_r.body, wf_v));
    const auto workflows = parse_workflows_response(wf_v);
    assert(!workflows.empty());

    // 2. POST /studio/boards
    BoardDraft draft{"rp_live_studio_01", workflows[0], "Live studio test brief", "clean ink portrait", 77};
    assert(validate_board_draft(draft).empty());
    auto cr = http_request(host, port, "POST", create_board_path(), json_stringify(build_create_board_payload(draft)));
    assert(cr.status == 201 || cr.status == 200);
    JsonValue created_v;
    assert(json_parse(cr.body, created_v));
    const StudioBoard created = StudioBoard::from_json(created_v);
    assert(!created.id.empty() && created.variants.size() == 1);

    // 3. POST /studio/boards/{id}/variant
    auto vr = http_request(host, port, "POST", add_variant_path(created.id),
                           json_stringify(build_add_variant_payload("clean ink portrait, rim light")));
    assert(vr.status == 200 || vr.status == 201);
    JsonValue var_v;
    assert(json_parse(vr.body, var_v));
    const StudioBoard updated = StudioBoard::from_json(var_v);
    assert(updated.variants.size() == 2 && updated.status == "draft");

    // 4. POST /studio/boards/{id}/accept (queue=false)
    auto ar = http_request(host, port, "POST", accept_variant_path(created.id),
                           json_stringify(build_accept_payload(updated.variants[1].id, false)));
    assert(ar.status == 200);
    JsonValue acc_v;
    assert(json_parse(ar.body, acc_v));
    const AcceptReply accepted = AcceptReply::from_json(acc_v);
    assert(accepted.board.status == "review");
    assert(accepted.board.prompt == "clean ink portrait, rim light");

    // 5. GET /studio/boards lists our board
    auto lr = http_request(host, port, "GET", boards_list_path());
    assert(lr.status == 200);
    JsonValue lv;
    assert(json_parse(lr.body, lv));
    const auto boards = parse_boards_response(lv);
    assert(find_board(boards, created.id).has_value());

    std::cout << "studio_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
    return 0;
}
