#include "screens/extract/export/export_model.hpp"
#include "screens/extract/extract_screen_session.hpp"
#include "screens/extract/folder/folder_thumb_cache.hpp"
#include "screens/extract/gallery/gallery_model.hpp"
#include "screens/extract/image_cutter/image_cutter_model.hpp"
#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"
#include "screens/extract/queue/queue_model.hpp"
#include "screens/extract/recents/recents_model.hpp"

#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

using namespace rp::dashboard::extract;
using namespace rp::dashboard::json_util;

namespace {

void test_json_roundtrip() {
    JsonObject root;
    root["null"] = nullptr;
    root["ok"] = true;
    root["n"] = static_cast<int64_t>(42);
    root["f"] = 0.25;
    root["s"] = "hello \"world\"\nline2";
    JsonArray arr;
    arr.emplace_back(1);
    arr.emplace_back("two");
    root["arr"] = JsonValue(std::move(arr));

    const std::string encoded = json_stringify(JsonValue(root));
    JsonValue decoded;
    std::string err;
    assert(json_parse(encoded, decoded, &err) && err.empty());
    assert(decoded.find("null")->is_null());
    assert(decoded.find("ok")->as_bool() == true);
    assert(decoded.find("n")->as_int() == 42);
    assert(decoded.find("f")->as_double() == 0.25);
    assert(decoded.find("s")->as_string() == "hello \"world\"\nline2");
    assert(decoded.find("arr")->as_array()->size() == 2);
}

void test_options_and_settings_applied() {
    ExtractSettings settings;
    settings.seek_step_ms = 2500;
    settings.gif_colors = 64;
    settings.fps_clamp = 20;
    settings.threads = 6;
    settings.thumb_size = 224;
    settings.recents_limit = 5;
    settings.default_out_dir = "/tmp/rp-custom-out";
    settings.sanitize();

    // Out-of-bounds clamping
    ExtractSettings extreme;
    extreme.seek_step_ms = 10;
    extreme.gif_colors = 999;
    extreme.fps_clamp = 500;
    extreme.threads = 999;
    extreme.thumb_size = 12;
    extreme.recents_limit = 0;
    extreme.sanitize();
    assert(extreme.seek_step_ms == 100);
    assert(extreme.gif_colors == 256);
    assert(extreme.fps_clamp == 120);
    assert(extreme.threads == 64);
    assert(extreme.thumb_size == 64);
    assert(extreme.recents_limit == 1);

    // JSON round-trip
    const auto settings_rt = ExtractSettings::from_json(settings.to_json());
    assert(settings_rt.gif_colors == 64);
    assert(settings_rt.fps_clamp == 20);
    assert(settings_rt.threads == 6);
    assert(settings_rt.thumb_size == 224);
    assert(settings_rt.recents_limit == 5);
    assert(settings_rt.default_out_dir == "/tmp/rp-custom-out");

    // Apply settings to options (clamps FPS and fills blank out_dir)
    ExtractOptionsState opts;
    opts.source = "/tmp/clip.mp4";
    opts.gif_fps = 45;
    opts.mode = ExtractMode::MpDecimate;
    opts.interval = 4;  // stackable interval with smart extract (parity row 45)
    apply_settings_to_options(opts, settings);
    assert(opts.gif_fps == 20);
    assert(opts.out_dir == "/tmp/rp-custom-out");
    assert(describe_active_mode(opts).find("every 4 frames") != std::string::npos);

    // Forbidden roots validation
    assert(!validate_extract_output_dir("~/Downloads/Data/out").empty());
    assert(!validate_extract_output_dir("/home/u/Rogue-Play-Datasets/Outfits/x").empty());
    assert(!validate_extract_output_dir("/repo/game/art").empty());
    assert(!validate_extract_output_dir("/tmp/../escape").empty());
    assert(!validate_extract_output_dir("$ROGUE_PLAY_DATA/extract").empty());
    assert(validate_extract_output_dir("").empty());
    assert(validate_extract_output_dir("/tmp/rp-ok-out").empty());
}

void test_export_payloads_and_confirmations() {
    ExtractOptionsState opts;
    opts.source = "/tmp/video.mp4";
    opts.range = TimeRangeMs{1000, 150000};
    opts.cuts_ms = {{10000, 20000}, {15000, 25000}};  // overlapping cuts merge to [10000, 25000] = 15s removed
    opts.mode = ExtractMode::V0;
    opts.size = ExtractSize::P720;
    opts.vertical = true;
    opts.gif_fps = 30;
    opts.export_speed = 1.0;
    opts.keep_audio = false;

    // 149s - 15s = 134s > 120s => confirms needed for v0 unbounded and GIF/MP4
    assert(compute_effective_duration_ms(opts.range, 200000, opts.cuts_ms) == 134000);
    assert(check_extract_confirmation(opts, 200000).needed);
    assert(check_export_confirmation(opts, ExportFormat::Gif, 200000).needed);

    // Setting max_frames suppresses v0 unbounded confirmation
    opts.max_frames = 50;
    assert(!check_extract_confirmation(opts, 200000).needed);

    // Snapshot payload omits "out" when blank (EXTRACT-2 guard)
    ExtractSettings settings;
    settings.gif_colors = 128;
    settings.fps_clamp = 24;
    settings.threads = 4;
    const JsonValue snap = build_snapshot_payload(opts, 4200, settings);
    assert(snap.find("out") == nullptr);
    assert(snap.find("t_ms")->as_int() == 4200);
    assert(snap.find("vertical")->as_bool() == true);

    // Extract job body carries threads, cuts_ms, out_dir=null
    const JsonValue job = build_extract_job_body(opts, settings);
    assert(job.find("kind")->as_string() == "extract");
    const auto* payload = job.find("payload");
    assert(payload->find("out_dir")->is_null());
    assert(payload->find("threads")->as_int() == 4);
    assert(payload->find("cuts_ms")->as_array()->size() == 1);  // merged

    // Export GIF payload applies settings.gif_colors and clamps fps to settings.fps_clamp
    const JsonValue gif = build_export_job_payload(opts, ExportFormat::Gif, 200000, settings);
    assert(gif.find("format")->as_string() == "gif");
    assert(gif.find("colors")->as_int() == 128);
    assert(gif.find("fps")->as_int() == 24);
    assert(gif.find("out") == nullptr);

    // Export MP4 payload carries audio=false and speed
    opts.export_speed = 2.0;
    const JsonValue mp4 = build_export_job_payload(opts, ExportFormat::Mp4, 200000, settings);
    assert(mp4.find("format")->as_string() == "mp4");
    assert(mp4.find("audio")->as_bool() == false);
    assert(mp4.find("speed")->as_double() == 2.0);
}

void test_queue_hold_retarget_and_server_jobs() {
    ExtractQueueModel q;
    ExtractOptionsState o1;
    o1.source = "/tmp/ep01.mp4";
    o1.out_dir = "/tmp/out-a";
    ExtractOptionsState o2;
    o2.source = "/tmp/ep02.mp4";
    o2.out_dir = "/tmp/out-a";

    auto& h1 = q.add_hold(o1, HoldKind::Extract, 30000, "2026-11-25T10:00:00Z");
    const std::string id1 = h1.id;
    auto& h2 = q.add_hold(o2, HoldKind::ExportGif, 10000, "2026-11-25T10:01:00Z");
    const std::string id2 = h2.id;
    assert(q.hold_items().size() == 2);

    // Reorder
    assert(q.move_hold(1, -1));
    assert(q.hold_items()[0].id == id2);

    // Retarget output dir on change (parity row 68)
    assert(q.retarget_hold_out_dir("/tmp/out-b") == 2);
    assert(q.hold_items()[0].options.out_dir == "/tmp/out-b");
    assert(q.hold_items()[1].options.out_dir == "/tmp/out-b");

    // Persistence round-trip
    ExtractQueueModel q2;
    q2.load_state_json(q.save_state_json());
    assert(q2.hold_items().size() == 2);
    assert(q2.hold_items()[0].options.out_dir == "/tmp/out-b");

    // Sync server jobs + rate/sec + dismiss + load config
    JsonValue resp;
    const std::string jobs_json = R"({
      "jobs": [
        {
          "id": "job-run-1",
          "kind": "extract",
          "state": "running",
          "started": "2026-11-25T10:00:00Z",
          "progress": 0.5,
          "payload": {"source": "/tmp/ep01.mp4", "mode": "scene", "scene_threshold": 0.2, "interval": 3},
          "result": {"kept_frames": 25}
        },
        {
          "id": "job-done-1",
          "kind": "extract",
          "state": "succeeded",
          "started": "2026-11-25T10:00:00Z",
          "finished": "2026-11-25T10:00:10Z",
          "payload": {"source": "/tmp/ep02.mp4", "mode": "interval", "interval": 5},
          "result": {"kept_frames": 50}
        },
        {
          "id": "job-stitch-ignore",
          "kind": "stitch",
          "state": "succeeded"
        }
      ]
    })";
    assert(json_parse(jobs_json, resp));
    const double now_s = parse_iso8601_epoch_seconds("2026-11-25T10:00:05Z");
    q.sync_server_jobs(resp, now_s);
    assert(q.active_jobs().size() == 1);
    assert(q.active_jobs()[0].rate_fps > 4.9 && q.active_jobs()[0].rate_fps < 5.1);
    assert(q.finished_jobs().size() == 1);
    assert(q.finished_jobs()[0].rate_fps > 4.9 && q.finished_jobs()[0].rate_fps < 5.1);

    auto loaded = q.load_config_from_job("job-run-1");
    assert(loaded.has_value());
    assert(loaded->mode == ExtractMode::Scene);
    assert(loaded->interval == 3);

    assert(q.dismiss_finished_job("job-done-1"));
    assert(q.finished_jobs().empty());
    (void)id1;
}

void test_recents_all_kinds_and_skip_missing() {
    ExtractSettings settings;
    settings.recents_limit = 3;

    RecentsModel recents;
    ExtractOptionsState o1;
    o1.source = "/exists/a.mp4";
    o1.range = TimeRangeMs{1000, 5000};
    o1.mode = ExtractMode::V0;

    ExtractOptionsState o2;
    o2.source = "/missing/b.mp4";
    o2.range = TimeRangeMs{2000, 6000};
    o2.mode = ExtractMode::Interval;

    ExtractOptionsState o3;
    o3.source = "/exists/c.mp4";

    ExtractOptionsState o4;
    o4.source = "/exists/d.mp4";
    o4.range = TimeRangeMs{0, 4000};

    recents.record(RecentRunKind::Extract, o1, settings, "2026-11-25T10:00:00Z");
    recents.record(RecentRunKind::Gif, o2, settings, "2026-11-25T10:05:00Z");
    recents.record(RecentRunKind::Snapshot, o3, settings, "2026-11-25T10:10:00Z", 12500);
    recents.record(RecentRunKind::Mp4, o4, settings, "2026-11-25T10:15:00Z");

    // Cap respected (limit 3)
    assert(recents.entries().size() == 3);
    assert(recents.entries()[0].kind == RecentRunKind::Mp4);
    assert(recents.entries()[1].kind == RecentRunKind::Snapshot);
    assert(recents.entries()[2].kind == RecentRunKind::Gif);

    // Label format check
    const std::string lbl = format_recent_label(2, recents.entries()[1]);
    assert(lbl == "#2 [2026-11-25 10:10] c (Snapshot @ 00:12.500) [SNAPSHOT]");

    // Load config returns seek_to_ms
    auto cfg = recents.load_config(recents.entries()[1].id);
    assert(cfg.has_value() && cfg->seek_to_ms.has_value() && *cfg->seek_to_ms == 12500);

    // Pick N skipping missing source files on disk
    const auto pick = recents.pick_n_most_recent(3, [](const std::string& p) {
        return p.rfind("/exists/", 0) == 0;
    });
    assert(pick.picked.size() == 2);
    assert(pick.skipped_missing == 1);
    assert(pick.notice == "Skipped 1 (source video missing)");

    // Persistence round-trip
    RecentsModel r2;
    r2.load_json(recents.save_json(), 3);
    assert(r2.entries().size() == 3);
    assert(r2.entries()[1].snapshot_t_ms == 12500);
}

void test_gallery_sort_search_selection_and_local_ops() {
    std::vector<GalleryItem> items = {
        {"0", 0, "frame_10.png", "/tmp/x/frame_10.png", "", "", 10000, "v0", "image", 500, 10.0, ""},
        {"1", 1, "frame_2.png", "/tmp/x/frame_2.png", "", "", 2000, "v0", "image", 900, 20.0, ""},
        {"2", 2, "hero pose.jpg", "/tmp/x/hero pose.jpg", "", "", 5000, "scene", "image", 300, 30.0, ""},
        {"3", 3, "clip_out.gif", "/tmp/x/clip_out.gif", "", "", 1000, "export", "gif", 1200, 40.0, ""},
    };

    // Natural sort: frame_2.png before frame_10.png
    auto sorted = filter_and_sort_gallery(items, "", GallerySortField::Name, true);
    assert(sorted[0].name == "clip_out.gif");
    assert(sorted[1].name == "frame_2.png");
    assert(sorted[2].name == "frame_10.png");
    assert(sorted[3].name == "hero pose.jpg");

    // Search operators: quoted phrase, OR, -exclude
    auto f1 = filter_and_sort_gallery(items, "\"hero pose\"", GallerySortField::Name, true);
    assert(f1.size() == 1 && f1[0].id == "2");

    auto f2 = filter_and_sort_gallery(items, "frame|clip -gif", GallerySortField::Name, true);
    assert(f2.size() == 2);
    assert(f2[0].name == "frame_2.png");
    assert(f2[1].name == "frame_10.png");

    // Selection: click, shift-click, marquee, invert
    GallerySelectionState sel;
    sel.apply_click(sorted, 0, false, false);
    sel.apply_click(sorted, 2, false, true);
    assert(sel.selected_ids.size() == 3);
    sel.invert(sorted);
    assert(sel.selected_ids.size() == 1 && sel.selected_ids.count("2") == 1);
    sel.apply_marquee(sorted, {1, 2}, false);
    assert(sel.selected_ids.size() == 2);
    assert(build_stitch_inputs_param("run42", sel.selected_items(sorted)) == "run42:1,0");

    // Lightbox transforms
    LightboxState lb;
    lb.open(1, 4);
    lb.zoom_in();
    assert(!lb.fit_to_view && lb.zoom > 1.2);
    lb.rotate_cw();
    assert(lb.rotation_deg == 90);
    lb.rotate_ccw();
    assert(lb.rotation_deg == 0);
    lb.prev();
    assert(lb.current_index == 0);
    lb.prev();
    assert(lb.current_index == 3);

    // Local disk Rename (F2), Copy to Folder (Ctrl+Shift+C), Export .txt/.csv (Ctrl+E)
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "rp_extract_side_core_test_fs";
    fs::remove_all(tmp);
    fs::create_directories(tmp / "src");
    fs::create_directories(tmp / "dst");
    {
        std::ofstream(tmp / "src" / "a.png") << "PNGDATA";
        std::ofstream(tmp / "src" / "existing.png") << "KEEP";
    }

    // Refuse traversal & overwrite on rename
    assert(!rename_frame_file((tmp / "src" / "a.png").string(), "../bad.png").ok);
    assert(!rename_frame_file((tmp / "src" / "a.png").string(), "existing.png").ok);
    auto ren = rename_frame_file((tmp / "src" / "a.png").string(), "renamed.png");
    assert(ren.ok && fs::exists(tmp / "src" / "renamed.png"));

    // Copy to folder: forbidden root refused, conflict-safe _1 suffix on second copy
    auto bad_cp = copy_frames_to_folder({ren.new_path}, "/tmp/Rogue-Play-Datasets/Outfits/x");
    assert(!bad_cp.error.empty());
    auto cp1 = copy_frames_to_folder({ren.new_path}, (tmp / "dst").string());
    assert(cp1.error.empty() && cp1.copied_paths.size() == 1);
    auto cp2 = copy_frames_to_folder({ren.new_path}, (tmp / "dst").string());
    assert(cp2.error.empty() && cp2.copied_paths.size() == 1);
    assert(fs::path(cp2.copied_paths[0]).filename().string() == "renamed_1.png");

    // Export .txt and .csv
    std::string exp_err;
    assert(export_paths_list(items, (tmp / "list.txt").string(), false, &exp_err));
    assert(export_paths_list(items, (tmp / "list.csv").string(), true, &exp_err));
    assert(fs::exists(tmp / "list.txt") && fs::exists(tmp / "list.csv"));

    // Delete response partial failure parsing (real /extract/delete object shape)
    JsonValue del_resp;
    assert(json_parse(
        R"({"moved":[{"path":"/a.png","trash_path":"/t/a.png"}],"skipped":[{"path":"/b.png","reason":"missing"}],"trash_dir":"/t"})",
        del_resp));
    const auto sum = parse_delete_response(del_resp);
    assert(sum.partial_failure && sum.moved.size() == 1 && sum.moved[0] == "/a.png" && sum.skipped.size() == 1);
    assert(sum.message.find("Partial Deletion Failure") != std::string::npos);

    fs::remove_all(tmp);
}

void test_extract_screen_session_and_drag_drop() {
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "rp_extract_session_core_test";
    fs::remove_all(tmp);
    fs::create_directories(tmp / "season1");

    const auto cls = classify_dropped_paths({
        (tmp / "ep01.MKV").string(),
        (tmp / "ep02.mp4").string(),
        (tmp / "season1").string(),
        (tmp / "readme.txt").string(),
        (tmp / "ep01.MKV").string(),  // duplicate deduped
    });
    assert(cls.has_usable_media());
    assert(cls.video_files.size() == 2);
    assert(cls.folders.size() == 1);
    assert(cls.ignored.size() == 1);
    assert(is_supported_video_extension("/path/clip.webm"));
    assert(!is_supported_video_extension("/path/image.png"));

    ExtractScreenSession session;
    session.active_video_path = "/videos/ep01.mkv";
    session.active_position_ms = 12345;
    session.active_duration_ms = 60000;
    session.player_session_json = R"({"active_index":0,"tabs":[{"path":"/videos/ep01.mkv"}]})";
    session.options.source = "/videos/ep01.mkv";
    session.options.mode = ExtractMode::Scene;
    session.options.scene_threshold = 0.2;
    session.settings.gif_colors = 128;
    session.right_tab_index = 99;  // clamped to 4
    session.splitter_ratio = 0.99; // clamped to 0.80
    session.gallery_splitter_ratio = 0.95;  // clamped to 0.65

    const std::string raw = session.serialize();
    ExtractScreenSession loaded;
    assert(ExtractScreenSession::deserialize(raw, loaded));
    assert(loaded.active_video_path == "/videos/ep01.mkv");
    assert(loaded.active_position_ms == 12345);
    assert(loaded.options.mode == ExtractMode::Scene);
    assert(loaded.settings.gif_colors == 128);
    assert(loaded.right_tab_index == 4);
    assert(loaded.splitter_ratio <= 0.801);
    assert(loaded.gallery_splitter_ratio <= 0.651 && loaded.gallery_splitter_ratio >= 0.649);

    // Lower clamp & legacy JSON without gallery_splitter_ratio keeps default 0.33
    ExtractScreenSession low;
    low.gallery_splitter_ratio = 0.02;
    ExtractScreenSession low_rt;
    assert(ExtractScreenSession::deserialize(low.serialize(), low_rt));
    assert(low_rt.gallery_splitter_ratio >= 0.149 && low_rt.gallery_splitter_ratio <= 0.151);

    ExtractScreenSession legacy;
    assert(ExtractScreenSession::deserialize(R"({"splitter_ratio":0.6})", legacy));
    assert(legacy.gallery_splitter_ratio >= 0.32 && legacy.gallery_splitter_ratio <= 0.34);

    fs::remove_all(tmp);
}

void test_folder_thumb_cache_queue_exec_mode_and_image_cutter() {
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "rp_extract_237_core_test";
    fs::remove_all(tmp);
    fs::create_directories(tmp / "videos");
    fs::create_directories(tmp / "out" / "ep2");
    fs::create_directories(tmp / "thumbs");

    // Create 3 dummy video files in non-natural order + 1 extracted marker for ep2
    {
        std::ofstream(tmp / "videos" / "ep10.mkv") << "video10";
        std::ofstream(tmp / "videos" / "ep2.mkv") << "video2";
        std::ofstream(tmp / "videos" / "ep1.mkv") << "video1";
        std::ofstream(tmp / "videos" / "notes.txt") << "ignore";
        std::ofstream(tmp / "out" / "ep2" / "frame_000001.png") << "png";
    }

    const auto entries = scan_folder_videos(
        (tmp / "videos").string(), (tmp / "out").string(), (tmp / "thumbs").string());
    assert(entries.size() == 3);
    assert(entries[0].filename == "ep1.mkv" && !entries[0].extracted);
    assert(entries[1].filename == "ep2.mkv" && entries[1].extracted);
    assert(entries[2].filename == "ep10.mkv" && !entries[2].extracted);
    assert(!entries[0].thumb_cache_path.empty());
    assert(entries[0].thumb_cache_path != entries[1].thumb_cache_path);
    assert(compute_video_thumb_cache_key("/a.mkv", 100, 200) ==
           compute_video_thumb_cache_key("/a.mkv", 100, 200));
    assert(compute_video_thumb_cache_key("/a.mkv", 100, 200) !=
           compute_video_thumb_cache_key("/a.mkv", 100, 201));

    // Row 85: Queue Execution Mode (Sequential vs Parallel + persistence)
    ExtractQueueModel qm;
    ExtractOptionsState o1;
    o1.source = "/tmp/v1.mkv";
    qm.add_hold(o1, HoldKind::Extract, 60000, "2026-11-27T00:00:00Z");
    qm.add_hold(o1, HoldKind::ExportGif, 60000, "2026-11-27T00:00:01Z");
    qm.add_hold(o1, HoldKind::ExportMp4, 60000, "2026-11-27T00:00:02Z");
    assert(qm.execution_mode() == QueueExecutionMode::Sequential);
    assert(qm.dispatch_limit() == 1);
    assert(qm.take_next_dispatchable(1).empty());
    auto seq_batch = qm.take_next_dispatchable(0);
    assert(seq_batch.size() == 1);
    assert(qm.hold_items().size() == 2);

    qm.set_execution_mode(QueueExecutionMode::Parallel);
    qm.set_parallel_workers(4);
    assert(qm.dispatch_limit() == 4);
    const JsonValue saved_q = qm.save_state_json();
    ExtractQueueModel qm2;
    qm2.load_state_json(saved_q);
    assert(qm2.execution_mode() == QueueExecutionMode::Parallel);
    assert(qm2.parallel_workers() == 4);
    assert(qm2.hold_items().size() == 2);
    auto par_batch = qm2.take_next_dispatchable(1);
    assert(par_batch.size() == 2);
    assert(qm2.hold_items().empty());

    // Row 115: Image Cutter model (Grid, Vertical, Horizontal, include_partial, JSON roundtrip)
    ImageCutterConfig ic;
    ic.source_path = "/tmp/hero_sheet.png";
    ic.arrangement = SheetArrangement::Grid;
    ic.frame_w = 100;
    ic.frame_h = 100;
    ic.offset_x = 10;
    ic.offset_y = 10;
    ic.spacing_x = 10;
    ic.spacing_y = 10;
    ic.include_partial = false;
    auto rects_no_partial = compute_sheet_cut_rects(250, 250, ic);
    assert(rects_no_partial.size() == 4);  // 2x2 full (10..110, 120..220)
    assert(rects_no_partial[0].filename == "hero_sheet_f001.png");
    assert(rects_no_partial[3].x == 120 && rects_no_partial[3].y == 120);

    ic.include_partial = true;
    auto rects_with_partial = compute_sheet_cut_rects(250, 250, ic);
    assert(rects_with_partial.size() == 9);  // 3x3 incl. 20px edge partials
    assert(rects_with_partial[2].partial && rects_with_partial[2].w == 20);

    ic.arrangement = SheetArrangement::Vertical;
    ic.include_partial = false;
    auto rects_vert = compute_sheet_cut_rects(250, 250, ic);
    assert(rects_vert.size() == 2);
    assert(rects_vert[1].x == 10 && rects_vert[1].y == 120);

    ic.arrangement = SheetArrangement::Horizontal;
    auto rects_horiz = compute_sheet_cut_rects(250, 250, ic);
    assert(rects_horiz.size() == 2);
    assert(rects_horiz[1].x == 120 && rects_horiz[1].y == 10);

    const ImageCutterConfig ic_rt = ImageCutterConfig::from_json(ic.to_json());
    assert(ic_rt.source_path == ic.source_path);
    assert(ic_rt.arrangement == SheetArrangement::Horizontal);
    assert(ic_rt.frame_w == 100 && ic_rt.offset_x == 10 && ic_rt.spacing_x == 10);

    fs::remove_all(tmp);
}

}  // namespace

int main() {
    test_json_roundtrip();
    test_options_and_settings_applied();
    test_export_payloads_and_confirmations();
    test_queue_hold_retarget_and_server_jobs();
    test_recents_all_kinds_and_skip_missing();
    test_gallery_sort_search_selection_and_local_ops();
    test_extract_screen_session_and_drag_drop();
    test_folder_thumb_cache_queue_exec_mode_and_image_cutter();
    std::cout << "extract_side_core_tests: ALL PASSED\n";
    return 0;
}
