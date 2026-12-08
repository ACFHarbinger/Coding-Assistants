#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::stitch {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;

enum class StitchMode {
    Canvas,
    Horizontal,
    Vertical,
    Grid,
    Panorama,
    Sequential,
    Gif,
};

enum class StitchAlignment {
    Default,
    TopLeft,
    BottomRight,
    Center,
    ScaledGrow,
    SquishShrink,
};

enum class PanEngine {
    Asp,
    OpenCv,
};

enum class PanMode {
    Skip,
    Adjacent,
};

enum class ContentTier {
    T0,
    T1,
    T2,
};

struct StitchInputItem {
    std::string path;
    std::optional<int64_t> t_ms;
    std::string mode;
    std::optional<int> frame_index;
};

struct StitchFormState {
    std::vector<StitchInputItem> inputs;
    StitchMode mode{StitchMode::Horizontal};
    int spacing{0};
    StitchAlignment alignment{StitchAlignment::Default};
    int gif_ms{100};
    std::optional<int> grid_rows;
    std::optional<int> grid_cols;
    PanEngine pan_engine{PanEngine::Asp};
    PanMode pan_mode{PanMode::Skip};
    std::string out_dir;        // empty => backend default ($ROGUE_PLAY_DATA/stitch)
    std::string stem{"stitch"};
    bool stem_touched{false};
    bool catalog{true};
    ContentTier content_tier{ContentTier::T0};

    int min_inputs() const { return mode == StitchMode::Canvas ? 1 : 2; }
    JsonValue to_json() const;
    static StitchFormState from_json(const JsonValue& v);
};

struct StitchResult {
    std::string output_path;
    int n{0};
    std::string poses_path;
    std::string match_graph_path;
    std::string adjustments_path;
    std::string engine_used;
    std::string mode;
    int width{0};
    int height{0};
    int input_count{0};

    static StitchResult from_json(const JsonValue& v);
};

struct StitchJobRecord {
    std::string id;
    std::string kind;
    std::string state;
    std::string created;
    std::string started;
    std::string finished;
    std::string error;
    double progress{-1.0};
    std::string status_text;
    std::optional<StitchResult> result;

    bool is_terminal() const;
    static StitchJobRecord from_json(const JsonValue& v);
};

struct ParsedStitchInputs {
    std::string extract_run_id;
    std::vector<std::string> frame_ids;
    std::vector<std::string> direct_paths;
    std::optional<StitchMode> mode;
};

struct ExtractFrameRef {
    std::string id;
    std::optional<int> index;
    std::string name;
    std::string path;
    std::optional<int64_t> t_ms;
    std::string mode;
};

std::string to_string(StitchMode mode);
std::optional<StitchMode> parse_stitch_mode(const std::string& raw);
bool mode_uses_spacing(StitchMode mode);
bool mode_uses_alignment(StitchMode mode);
std::string output_extension_for_mode(StitchMode mode);

std::string to_string(StitchAlignment align);
std::optional<StitchAlignment> parse_stitch_alignment(const std::string& raw);

std::string to_string(PanEngine engine);
std::optional<PanEngine> parse_pan_engine(const std::string& raw);

std::string to_string(PanMode mode);
std::optional<PanMode> parse_pan_mode(const std::string& raw);

std::string to_string(ContentTier tier);
std::optional<ContentTier> parse_content_tier(const std::string& raw);

std::string sanitize_stem(const std::string& raw);
std::string derive_stem_from_inputs(const std::vector<std::string>& inputs,
                                    const std::string& run_source_or_id = "");

// Lowest unused positive integer N for `{stem}_stitch{N}.{ext}` (fills gaps: 1..5, 7..12 -> 6).
int compute_lowest_unused_n(const std::vector<std::string>& existing_paths,
                            const std::string& stem,
                            const std::string& ext);

std::string format_planned_output_name(const std::string& stem, StitchMode mode, int next_n);
std::string poses_sidecar_path_for_output(const std::string& output_path);
bool is_default_out_dir_placeholder(const std::string& out_dir);
std::string validate_stitch_output_dir(const std::string& out_dir);

// Parses `#/stitch?inputs=...&mode=...` or bare `inputs` parameter string.
ParsedStitchInputs parse_stitch_inputs_param(const std::string& raw_or_hash);

// Resolves frame IDs (`0`, `f0001`, basename, exact path) against `/extract/runs/{id}/frames`.
std::vector<StitchInputItem> select_frames_by_ids(const std::vector<ExtractFrameRef>& frames,
                                                  const std::vector<std::string>& frame_ids);
std::vector<ExtractFrameRef> parse_extract_run_frames(const JsonValue& response);

// Deduplicated input list operations
std::vector<StitchInputItem> merge_stitch_inputs(const std::vector<StitchInputItem>& existing,
                                                 const std::vector<StitchInputItem>& incoming);
bool move_stitch_input(std::vector<StitchInputItem>& items, size_t index, int delta);

// True only when the stitch result has ASP sidecars suitable for Stitch Workspace (false for OpenCV-only poses).
bool can_open_in_workspace(const std::optional<StitchResult>& result);

// Builds POST /jobs/pipeline body: {"kind": "stitch", "payload": {...}} with out_dir=null when default.
JsonValue build_stitch_job_body(const StitchFormState& state);

}  // namespace rp::dashboard::stitch
