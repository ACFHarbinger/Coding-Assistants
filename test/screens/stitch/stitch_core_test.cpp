#include "screens/stitch/stitch_model.hpp"
#include "screens/stitch/workspace_model.hpp"

#include <cassert>
#include <iostream>
#include <set>
#include <string>
#include <vector>

using namespace rp::dashboard::stitch;

namespace {

void test_stitch_modes_naming_and_validation() {
    // All 7 modes & 6 alignments round-trip
    for (const char* m : {"canvas", "horizontal", "vertical", "grid", "panorama", "sequential", "gif"}) {
        auto parsed = parse_stitch_mode(m);
        assert(parsed.has_value() && to_string(*parsed) == m);
    }
    for (const char* a : {"default", "top_left", "bottom_right", "center", "scaled_grow", "squish_shrink"}) {
        auto parsed = parse_stitch_alignment(a);
        assert(parsed.has_value() && to_string(*parsed) == a);
    }
    // Strictly asp | opencv
    assert(parse_pan_engine("asp") == PanEngine::Asp);
    assert(parse_pan_engine("opencv") == PanEngine::OpenCv);
    assert(!parse_pan_engine("other").has_value());

    // Lowest-unused-N fills gap (1..5 and 7..12 => 6)
    std::vector<std::string> existing = {
        "/data/hero_stitch1.png",
        "/data/hero_stitch2.png",
        "/data/hero_stitch3.png",
        "/data/hero_stitch4.png",
        "/data/hero_stitch5.png",
        "/data/hero_stitch7.png",
        "/data/hero_stitch12.png",
    };
    assert(compute_lowest_unused_n(existing, "hero", "png") == 6);
    assert(format_planned_output_name("hero", StitchMode::Horizontal, 6) == "hero_stitch6.png");
    assert(format_planned_output_name("hero", StitchMode::Gif, 1) == "hero_stitch1.gif");

    // Forbidden output directories
    assert(!validate_stitch_output_dir("~/Downloads/Data/out").empty());
    assert(!validate_stitch_output_dir("/home/u/Rogue-Play-Datasets/Outfits/x").empty());
    assert(!validate_stitch_output_dir("/repo/game/art").empty());
    assert(!validate_stitch_output_dir("/tmp/../bad").empty());
    assert(!validate_stitch_output_dir("$HOME/stitch").empty());
    assert(validate_stitch_output_dir("").empty());
    assert(validate_stitch_output_dir("$ROGUE_PLAY_DATA/stitch").empty());
    assert(validate_stitch_output_dir("/tmp/ok-stitch").empty());
}

void test_handoff_parsing_and_workspace_gate() {
    // Extract run handoff with numeric index, synthetic f0002, and mode
    auto p1 = parse_stitch_inputs_param("#/stitch?inputs=run_99:0,f0002&mode=panorama");
    assert(p1.extract_run_id == "run_99");
    assert(p1.frame_ids.size() == 2 && p1.frame_ids[0] == "0" && p1.frame_ids[1] == "f0002");
    assert(p1.mode == StitchMode::Panorama);

    std::vector<ExtractFrameRef> refs = {
        {"", 0, "frame_000.png", "/tmp/frame_000.png", 100, "v0"},
        {"", 1, "frame_001.png", "/tmp/frame_001.png", 200, "v0"},
        {"", 2, "frame_002.png", "/tmp/frame_002.png", 300, "v0"},
    };
    auto sel = select_frames_by_ids(refs, p1.frame_ids);
    assert(sel.size() == 2);
    assert(sel[0].path == "/tmp/frame_000.png");
    assert(sel[1].path == "/tmp/frame_001.png");

    // Direct comma paths handoff
    auto p2 = parse_stitch_inputs_param("#/stitch?inputs=/a.png,/b.png");
    assert(p2.extract_run_id.empty() && p2.direct_paths.size() == 2);

    // STITCH-1 guard: OpenCV-only poses cannot open Stitch Workspace; ASP can
    StitchResult opencv_only;
    opencv_only.output_path = "/tmp/pan_stitch1.png";
    opencv_only.engine_used = "opencv";
    opencv_only.poses_path = "/tmp/pan_stitch1_poses.json";
    assert(!can_open_in_workspace(opencv_only));

    StitchResult asp_res;
    asp_res.output_path = "/tmp/pan_stitch2.png";
    asp_res.engine_used = "asp";
    asp_res.poses_path = "/tmp/pan_stitch2_poses.json";
    asp_res.match_graph_path = "/tmp/pan_stitch2_match_graph.json";
    asp_res.adjustments_path = "/tmp/pan_stitch2_adjustments.json";
    assert(can_open_in_workspace(asp_res));

    // Payload builder: out_dir is null when blank; grid rows/cols emitted only in grid mode
    StitchFormState form;
    form.inputs = {{"/a.png", std::nullopt, "", std::nullopt}, {"/b.png", std::nullopt, "", std::nullopt}};
    form.mode = StitchMode::Grid;
    form.grid_rows = 2;
    form.grid_cols = 3;
    form.stem = "board";
    const JsonValue body = build_stitch_job_body(form);
    assert(body.find("kind")->as_string() == "stitch");
    const auto* payload = body.find("payload");
    assert(payload->find("out_dir")->is_null());
    assert(payload->find("grid_rows")->as_int() == 2);
    assert(payload->find("grid_cols")->as_int() == 3);
}

void test_workspace_graph_geometry_and_validation() {
    WorkspaceData ws;
    ws.output_path = "/tmp/pan_stitch1.png";
    for (int i = 0; i < 6; ++i) {
        ws.frames.push_back({i, "/tmp/f" + std::to_string(i) + ".png", true, i * 100.0, 0.0, 1.0, 0.0, 0.0, 0.0, ""});
    }
    // Include a long skip edge (span = 5) — must stay unclipped (label_y >= 16)
    ws.edges.push_back({0, 1, 1, "asp", 0.92, 12.0, true, true, 0.4});
    ws.edges.push_back({0, 5, 5, "asp", 0.41, 3.0, true, false, 4.5});

    FrameEditsMap edits;
    std::set<std::string> disabled = {"0-5"};
    const MatchGraphLayout layout = compute_match_graph_layout(ws, edits, disabled);
    assert(layout.max_span == 5);
    assert(layout.nodes.size() == 6);
    assert(layout.edges.size() == 2);
    for (const auto& e : layout.edges) {
        assert(e.apex_y >= 20.0);
        assert(e.label_y >= 14.0);
    }
    assert(!layout.edges[0].weak && !layout.edges[0].disabled);
    assert(layout.edges[1].weak && layout.edges[1].disabled);

    // Fallback nodes when adjustments.frames is empty (uses match_graph.nodes)
    WorkspaceData ws_no_frames;
    ws_no_frames.match_graph_node_indices = {0, 1, 2};
    ws_no_frames.edges.push_back({0, 2, 2, "asp", 0.85, 8.0, true, true, 0.5});
    const MatchGraphLayout fb = compute_match_graph_layout(ws_no_frames, {}, {});
    assert(fb.nodes.size() == 3);

    // Per-frame validation: non-numeric, offset > 100000, effective scale out of 0.05..20, all disabled
    edits[0].dtx = "abc";
    auto v1 = validate_frame_edits(ws.frames, edits);
    assert(!v1.ok() && v1.invalid_cells.count("0:dtx") == 1);

    edits.clear();
    edits[1].dty = "150000";
    auto v2 = validate_frame_edits(ws.frames, edits);
    assert(!v2.ok() && v2.invalid_cells.count("1:dty") == 1);

    edits.clear();
    edits[2].dscale = "-0.99";  // 1.0 + (-0.99) = 0.01 < 0.05
    auto v3 = validate_frame_edits(ws.frames, edits);
    assert(!v3.ok() && v3.invalid_cells.count("2:dscale") == 1);

    edits.clear();
    for (int i = 0; i < 6; ++i) edits[i].enabled = false;
    auto v4 = validate_frame_edits(ws.frames, edits);
    assert(!v4.ok());

    // Valid edits + adjustments payload
    edits.clear();
    edits[1].dtx = "12.5";
    edits[1].dscale = "0.05";
    assert(validate_frame_edits(ws.frames, edits).ok());
    const JsonValue adj_payload = build_adjustments_payload(ws, edits, disabled);
    assert(adj_payload.find("output_path")->as_string() == "/tmp/pan_stitch1.png");
    const auto* adj_frames = adj_payload.find("adjustments")->find("frames");
    assert(adj_frames->find("1")->find("dtx")->as_double() == 12.5);
    assert(adj_payload.find("adjustments")->find("disabled_edges")->as_array()->size() == 1);

    // Review ref + Inspect A/B target
    assert(review_ref("/repo/game/art/concepts/mob-1/a.png") == "concepts:mob-1/a.png");
    assert(!inspect_ab_target("/repo/game/art/concepts/a.png", "/repo/game/art/concepts/b.png").empty());
    assert(inspect_ab_target("/tmp/a.png", "/tmp/b.png").empty());
    assert(!inspect_local_ab_target("/tmp/pan_stitch1.png", "/tmp/pan_stitch2.png").empty());

    // Hybrid HITL worst-edge selector + Animation Cluster classifier + Blind A/B session
    const auto worst = find_worst_edge(ws);
    assert(worst.has_value() && worst->src_index == 0 && worst->dst_index == 5);
    assert(classify_motion_severity(0.5) == "static");
    assert(classify_motion_severity(5.0) == "low_motion");
    assert(classify_motion_severity(15.0) == "animated_foreground");
    BlindAbSession ab;
    ab.start("/tmp/asp.png", "ASP", "/tmp/opencv.png", "OpenCV", true);
    assert(ab.active && !ab.revealed);
    assert(ab.option_a_label() == "OpenCV" && ab.option_b_label() == "ASP");
    ab.rating = BlindAbRating{"B", 2, 4, false, false, false, false, "cleaner seam"};
    assert(ab.winner_identity() == "ASP");

    // Multi-band blending + Animation Cluster summary parsing (#239)
    JsonValue parsed_ws;
    const bool parsed_ok = rp::dashboard::json_util::json_parse(
        R"({"output_path":"/tmp/pan.png","match_graph":{"pan_mode":"skip","anchor":0,)"
        R"("summary":{"valid_edges":14,"total_edges":14,"inlier_edges":14,"outlier_edges":0,)"
        R"("mean_residual_px":0.0287,"blending_mode":"multiband_cluster",)"
        R"("animation_cluster_count":3,"animation_cluster_pct":0.93}}})",
        parsed_ws);
    assert(parsed_ok);
    const WorkspaceData parsed_data = WorkspaceData::from_json(parsed_ws);
    assert(parsed_data.summary.present);
    assert(parsed_data.summary.blending_mode == "multiband_cluster");
    assert(parsed_data.summary.animation_cluster_count == 3);
    assert(std::abs(parsed_data.summary.animation_cluster_pct - 0.93) < 1e-6);
}

}  // namespace

int main() {
    test_stitch_modes_naming_and_validation();
    test_handoff_parsing_and_workspace_gate();
    test_workspace_graph_geometry_and_validation();
    std::cout << "stitch_core_tests: ALL PASSED\n";
    return 0;
}
