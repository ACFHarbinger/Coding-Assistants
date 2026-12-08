#include "screens/extract/export/export_model.hpp"
#include "screens/extract/gallery/gallery_model.hpp"
#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"
#include "screens/extract/queue/queue_model.hpp"
#include "screens/extract/recents/recents_model.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <chrono>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>

using namespace rp::dashboard::extract;
using namespace rp::dashboard::json_util;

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

    // Handle chunked transfer encoding if present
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

JsonValue poll_job_until_done(const std::string& host, int port, const std::string& job_id) {
    for (int attempt = 0; attempt < 180; ++attempt) {
        auto r = http_request(host, port, "GET", "/jobs/pipeline/" + url_encode(job_id));
        assert(r.status == 200);
        JsonValue v;
        assert(json_parse(r.body, v));
        const std::string state = v.find("state")->as_string();
        if (is_terminal_job_state(state)) return v;
        std::this_thread::sleep_for(std::chrono::milliseconds(250));
    }
    assert(false && "Timed out waiting for pipeline job");
    return {};
}

}  // namespace

int main(int argc, char** argv) {
    std::string host = "127.0.0.1";
    int port = 18879;
    std::string video_path;
    std::string out_root;

    for (int i = 1; i + 1 < argc; ++i) {
        std::string flag = argv[i];
        if (flag == "--host") host = argv[++i];
        else if (flag == "--port") port = std::stoi(argv[++i]);
        else if (flag == "--video") video_path = argv[++i];
        else if (flag == "--out-root") out_root = argv[++i];
    }
    assert(!video_path.empty() && !out_root.empty());

    namespace fs = std::filesystem;

    // 1. POST /extract/probe
    {
        JsonObject probe_req;
        probe_req["source"] = video_path;
        auto r = http_request(host, port, "POST", "/extract/probe", json_stringify(JsonValue(probe_req)));
        assert(r.status == 200);
        JsonValue v;
        assert(json_parse(r.body, v));
        assert(v.find("width")->as_int() > 0 && v.find("height")->as_int() > 0);
        std::cout << "[live] /extract/probe OK (" << v.find("width")->as_int() << "x" << v.find("height")->as_int() << ")\n";
    }

    ExtractSettings settings;
    settings.gif_colors = 64;
    settings.fps_clamp = 12;
    settings.threads = 2;
    settings.sanitize();

    ExtractOptionsState opts;
    opts.source = video_path;
    opts.range = TimeRangeMs{0, 1200};
    opts.mode = ExtractMode::Interval;
    opts.interval = 8;
    opts.size = ExtractSize::Native;
    opts.gif_fps = 24;  // clamped to 12 by settings
    opts.keep_audio = false;
    opts.catalog = false;

    RecentsModel recents;

    // 2. POST /extract/snapshot (out omitted -> server default) + GET /extract/frame
    std::string snap_path;
    {
        const JsonValue payload = build_snapshot_payload(opts, 400, settings);
        auto r = http_request(host, port, "POST", "/extract/snapshot", json_stringify(payload));
        assert(r.status == 200);
        JsonValue v;
        assert(json_parse(r.body, v));
        snap_path = v.find("output_path")->as_string();
        assert(!snap_path.empty() && fs::exists(snap_path));
        const std::string thumb_url = v.find("thumb_url")->as_string();
        assert(!thumb_url.empty());
        auto img = http_request(host, port, "GET", thumb_url);
        assert(img.status == 200 && img.body.size() > 100);
        recents.record(RecentRunKind::Snapshot, opts, settings, "2026-11-25T11:00:00Z", 400);
        std::cout << "[live] /extract/snapshot + /extract/frame OK (" << snap_path << ")\n";
    }

    // 3. POST /extract/export-job (GIF with settings.gif_colors & fps_clamp)
    {
        const JsonValue payload = build_export_job_payload(opts, ExportFormat::Gif, 2000, settings);
        auto r = http_request(host, port, "POST", "/extract/export-job", json_stringify(payload));
        assert(r.status == 201 || r.status == 200);
        JsonValue job;
        assert(json_parse(r.body, job));
        const std::string job_id = job.find("id")->as_string();
        JsonValue done = poll_job_until_done(host, port, job_id);
        assert(done.find("state")->as_string() == "succeeded");
        recents.record(RecentRunKind::Gif, opts, settings, "2026-11-25T11:01:00Z");
        std::cout << "[live] /extract/export-job (GIF) OK (" << job_id << ")\n";
    }

    // 4. POST /jobs/pipeline (kind=extract) + GET /extract/runs/{id}/frames + GET /extract/outputs
    std::string run_id;
    std::vector<GalleryItem> frames;
    {
        opts.out_dir = (fs::path(out_root) / "run_frames").string();
        const JsonValue body = build_extract_job_body(opts, settings);
        auto r = http_request(host, port, "POST", "/jobs/pipeline", json_stringify(body));
        assert(r.status == 201 || r.status == 200);
        JsonValue job;
        assert(json_parse(r.body, job));
        run_id = job.find("id")->as_string();
        JsonValue done = poll_job_until_done(host, port, run_id);
        assert(done.find("state")->as_string() == "succeeded");

        // Sync queue model against live GET /jobs/pipeline
        auto list_r = http_request(host, port, "GET", "/jobs/pipeline");
        assert(list_r.status == 200);
        JsonValue list_v;
        assert(json_parse(list_r.body, list_v));
        ExtractQueueModel q;
        q.sync_server_jobs(list_v);
        assert(!q.finished_jobs().empty());

        auto fr = http_request(host, port, "GET", "/extract/runs/" + url_encode(run_id) + "/frames");
        assert(fr.status == 200);
        JsonValue fv;
        assert(json_parse(fr.body, fv));
        frames = parse_run_frames_response(fv);
        assert(frames.size() >= 2);

        auto out_r = http_request(host, port, "GET", "/extract/outputs?dir=" + url_encode(opts.out_dir));
        assert(out_r.status == 200);
        JsonValue ov;
        assert(json_parse(out_r.body, ov));
        auto out_items = parse_outputs_response(ov);
        assert(out_items.size() >= 2);
        recents.record(RecentRunKind::Extract, opts, settings, "2026-11-25T11:02:00Z");
        std::cout << "[live] /jobs/pipeline (extract) + /extract/runs/{id}/frames + /extract/outputs OK ("
                  << frames.size() << " frames)\n";
    }

    // 5. Native Rename (F2), Copy to Folder (Ctrl+Shift+C), Export .csv (Ctrl+E) on real extracted frames
    {
        const std::string copy_dir = (fs::path(out_root) / "copied_picks").string();
        auto cp = copy_frames_to_folder({frames[0].path, frames[1].path}, copy_dir);
        assert(cp.error.empty() && cp.copied_paths.size() == 2);

        auto ren = rename_frame_file(cp.copied_paths[0], "hero_keyframe.png");
        assert(ren.ok && fs::exists(ren.new_path));

        std::string err;
        assert(export_paths_list(frames, (fs::path(out_root) / "selected.csv").string(), true, &err));
        std::cout << "[live] Rename + Copy-to-Folder + Export CSV OK\n";
    }

    // 6. POST /extract/delete (with one real frame + one missing path -> partial failure reporting)
    {
        const JsonValue del_payload = build_delete_payload({frames[0].path, "/tmp/nonexistent_rp_file.png"});
        auto r = http_request(host, port, "POST", "/extract/delete", json_stringify(del_payload));
        assert(r.status == 200);
        JsonValue dv;
        assert(json_parse(r.body, dv));
        const DeleteSummary sum = parse_delete_response(dv);
        assert(sum.moved.size() == 1);
        assert(sum.skipped.size() == 1);
        assert(sum.partial_failure);
        assert(!fs::exists(frames[0].path));
        std::cout << "[live] /extract/delete (trash + partial failure) OK\n";
    }

    assert(recents.entries().size() == 3);
    std::cout << "extract_side_live_test: ALL LIVE ROUTE CHECKS PASSED\n";
    return 0;
}
