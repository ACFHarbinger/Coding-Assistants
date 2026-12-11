#include "screens/stitch/stitch_model.hpp"
#include "screens/stitch/workspace_model.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

using namespace rp::dashboard::stitch;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;
using rp::dashboard::json_util::url_encode;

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

    const std::string raw_req = req.str();
    size_t sent = 0;
    while (sent < raw_req.size()) {
        ssize_t n = ::send(fd, raw_req.data() + sent, raw_req.size() - sent, 0);
        assert(n > 0);
        sent += static_cast<size_t>(n);
    }

    std::string raw_resp;
    char buf[8192];
    for (;;) {
        ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
        if (n <= 0) break;
        raw_resp.append(buf, static_cast<size_t>(n));
    }
    ::close(fd);

    const size_t sep = raw_resp.find("\r\n\r\n");
    assert(sep != std::string::npos);
    const std::string header = raw_resp.substr(0, sep);
    HttpResponse resp;
    resp.body = raw_resp.substr(sep + 4);

    if (header.find("Transfer-Encoding: chunked") != std::string::npos ||
        header.find("transfer-encoding: chunked") != std::string::npos) {
        std::string decoded;
        size_t pos = 0;
        while (pos < resp.body.size()) {
            size_t crlf = resp.body.find("\r\n", pos);
            if (crlf == std::string::npos) break;
            size_t chunk_len = std::stoul(resp.body.substr(pos, crlf - pos), nullptr, 16);
            pos = crlf + 2;
            if (chunk_len == 0) break;
            decoded.append(resp.body, pos, chunk_len);
            pos += chunk_len + 2;
        }
        resp.body = std::move(decoded);
    }

    const size_t sp1 = header.find(' ');
    assert(sp1 != std::string::npos);
    resp.status = std::stoi(header.substr(sp1 + 1, 3));
    return resp;
}

StitchJobRecord run_stitch_job(const std::string& host, int port, const StitchFormState& form) {
    const JsonValue body = build_stitch_job_body(form);
    auto r = http_request(host, port, "POST", "/jobs/pipeline", json_stringify(body));
    assert(r.status == 201 || r.status == 200);
    JsonValue created;
    assert(json_parse(r.body, created));
    const std::string job_id = created.find("id")->as_string();

    for (int attempt = 0; attempt < 240; ++attempt) {
        auto poll = http_request(host, port, "GET", "/jobs/pipeline/" + url_encode(job_id));
        assert(poll.status == 200);
        JsonValue v;
        assert(json_parse(poll.body, v));
        StitchJobRecord rec = StitchJobRecord::from_json(v);
        if (rec.is_terminal()) return rec;
        std::this_thread::sleep_for(std::chrono::milliseconds(250));
    }
    assert(false && "Timed out waiting for stitch job");
    return {};
}

}  // namespace

int main(int argc, char** argv) {
    std::string host = "127.0.0.1";
    int port = 18879;
    std::string out_dir;
    std::vector<std::string> frames;

    for (int i = 1; i < argc; ++i) {
        std::string flag = argv[i];
        if (flag == "--host" && i + 1 < argc) host = argv[++i];
        else if (flag == "--port" && i + 1 < argc) port = std::stoi(argv[++i]);
        else if (flag == "--out-dir" && i + 1 < argc) out_dir = argv[++i];
        else if (flag == "--frame" && i + 1 < argc) frames.push_back(argv[++i]);
    }
    assert(frames.size() >= 3 && !out_dir.empty());

    namespace fs = std::filesystem;
    std::vector<StitchInputItem> inputs;
    for (const auto& f : frames) inputs.push_back({f, std::nullopt, "", std::nullopt});

    // 1. Horizontal merge
    {
        StitchFormState form;
        form.inputs = inputs;
        form.mode = StitchMode::Horizontal;
        form.spacing = 4;
        form.alignment = StitchAlignment::Center;
        form.out_dir = out_dir;
        form.stem = "live_horiz";
        form.catalog = false;
        auto rec = run_stitch_job(host, port, form);
        assert(rec.state == "succeeded" && rec.result.has_value());
        assert(fs::exists(rec.result->output_path));
        std::cout << "[live] Stitch Horizontal OK (" << rec.result->output_path << ")\n";
    }

    // 2. GIF merge
    {
        StitchFormState form;
        form.inputs = inputs;
        form.mode = StitchMode::Gif;
        form.gif_ms = 120;
        form.out_dir = out_dir;
        form.stem = "live_gif";
        form.catalog = false;
        auto rec = run_stitch_job(host, port, form);
        assert(rec.state == "succeeded" && rec.result.has_value());
        assert(fs::exists(rec.result->output_path));
        std::cout << "[live] Stitch GIF OK (" << rec.result->output_path << ")\n";
    }

    // 3. Panorama ASP + Workspace + Save Adjustments + Rerun
    std::string asp_out;
    {
        StitchFormState form;
        form.inputs = inputs;
        form.mode = StitchMode::Panorama;
        form.pan_engine = PanEngine::Asp;
        form.pan_mode = PanMode::Skip;
        form.out_dir = out_dir;
        form.stem = "live_pan";
        form.catalog = false;
        auto rec = run_stitch_job(host, port, form);
        assert(rec.state == "succeeded" && rec.result.has_value());
        assert(can_open_in_workspace(rec.result));
        asp_out = rec.result->output_path;
        assert(fs::exists(asp_out));
        std::cout << "[live] Stitch Panorama (ASP) OK (" << asp_out << ")\n";
    }

    // 4. Panorama OpenCV (verify can_open_in_workspace == false)
    {
        StitchFormState form;
        form.inputs = inputs;
        form.mode = StitchMode::Panorama;
        form.pan_engine = PanEngine::OpenCv;
        form.out_dir = out_dir;
        form.stem = "live_pan_cv";
        form.catalog = false;
        auto rec = run_stitch_job(host, port, form);
        assert(rec.state == "succeeded" && rec.result.has_value());
        assert(fs::exists(rec.result->output_path));
        assert(!can_open_in_workspace(rec.result));
        std::cout << "[live] Stitch Panorama (OpenCV) OK (workspace gated off as expected)\n";
    }

    // 5. GET /stitch/workspace + POST /stitch/adjustments + POST /stitch/rerun
    {
        auto ws_r = http_request(host, port, "GET", "/stitch/workspace?path=" + url_encode(asp_out));
        assert(ws_r.status == 200);
        JsonValue ws_v;
        assert(json_parse(ws_r.body, ws_v));
        const WorkspaceData ws = WorkspaceData::from_json(ws_v);
        assert(ws.frames.size() == frames.size());

        const MatchGraphLayout layout = compute_match_graph_layout(ws, {}, {});
        assert(layout.nodes.size() == frames.size());
        for (const auto& e : layout.edges) {
            assert(e.label_y >= 14.0);
        }

        FrameEditsMap edits;
        edits[1].dtx = "8.0";
        edits[1].dty = "-2.0";
        assert(validate_frame_edits(ws.frames, edits).ok());

        const JsonValue adj_body = build_adjustments_payload(ws, edits, {});
        auto adj_r = http_request(host, port, "POST", "/stitch/adjustments", json_stringify(adj_body));
        assert(adj_r.status == 200);
        JsonValue adj_v;
        assert(json_parse(adj_r.body, adj_v));
        const auto saved = SavedAdjustmentsResult::from_json(adj_v);
        assert(saved.version >= 2 && fs::exists(saved.adjustments_path));

        const JsonValue rerun_body = build_rerun_payload(saved.adjustments_path);
        auto rr = http_request(host, port, "POST", "/stitch/rerun", json_stringify(rerun_body));
        assert(rr.status == 200);
        JsonValue rr_v;
        assert(json_parse(rr.body, rr_v));
        const auto rerun = RerunResult::from_json(rr_v);
        assert(!rerun.output_path.empty() && rerun.output_path != asp_out);
        assert(fs::exists(rerun.output_path));
        std::cout << "[live] /stitch/workspace + /stitch/adjustments (v" << saved.version
                  << ") + /stitch/rerun OK (" << rerun.output_path << ")\n";
    }

    std::cout << "stitch_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
    return 0;
}
