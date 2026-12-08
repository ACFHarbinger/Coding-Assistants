#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <map>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::stitch {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;

constexpr double kMaxOffsetPx = 100000.0;
constexpr double kMinEffectiveScale = 0.05;
constexpr double kMaxEffectiveScale = 20.0;

struct WsEdge {
    int src_index{0};
    int dst_index{0};
    int span{1};
    std::string source;
    std::optional<double> ncc_peak;
    std::optional<double> psr;
    bool valid{true};
    bool inlier{true};
    std::optional<double> residual_px;
};

struct WsFrame {
    int index{0};
    std::string path;
    bool enabled{true};
    double base_tx{0.0};
    double base_ty{0.0};
    double base_scale{1.0};
    double dtx{0.0};
    double dty{0.0};
    double dscale{0.0};
    std::string note;
};

struct WsMatchGraphSummary {
    int valid_edges{0};
    int total_edges{0};
    int inlier_edges{0};
    int outlier_edges{0};
    double mean_residual_px{0.0};
    std::string blending_mode;
    int animation_cluster_count{0};
    double animation_cluster_pct{0.0};
    bool present{false};
};

struct WorkspaceData {
    std::string output_path;
    std::string poses_path;
    std::string match_graph_path;
    std::string adjustments_path;
    std::string pan_mode;
    int anchor{0};
    std::vector<std::string> adjustment_versions;
    std::vector<WsFrame> frames;
    std::vector<WsEdge> edges;
    std::vector<int> match_graph_node_indices;
    WsMatchGraphSummary summary;
    std::vector<std::string> inputs;

    static WorkspaceData from_json(const JsonValue& v);
};

struct FrameEdit {
    std::optional<std::string> dtx;
    std::optional<std::string> dty;
    std::optional<std::string> dscale;
    std::optional<bool> enabled;
    std::optional<std::string> note;
};

using FrameEditsMap = std::map<int, FrameEdit>;

struct EditValidationResult {
    std::vector<std::string> errors;
    std::set<std::string> invalid_cells;  // "<index>:<field>"

    bool ok() const { return errors.empty(); }
};

struct GraphNodeGeom {
    int index{0};
    std::string label;
    bool enabled{true};
    double cx{0.0};
    double cy{0.0};
    double radius{16.0};
};

struct GraphEdgeGeom {
    std::string key;
    int src_index{0};
    int dst_index{0};
    double x1{0.0};
    double y1{0.0};
    double ctrl_x{0.0};
    double ctrl_y{0.0};
    double x2{0.0};
    double y2{0.0};
    double apex_y{0.0};
    double label_y{0.0};
    bool weak{false};
    bool disabled{false};
    bool valid{true};
    std::string label;
};

struct MatchGraphLayout {
    double width{240.0};
    double height{212.0};
    double node_y{150.0};
    int max_span{1};
    std::vector<GraphNodeGeom> nodes;
    std::vector<GraphEdgeGeom> edges;
};

struct SavedAdjustmentsResult {
    std::string adjustments_path;
    int version{0};
    std::string output_path;
    bool edge_disables_applied{false};

    static SavedAdjustmentsResult from_json(const JsonValue& v);
};

struct RerunResult {
    std::string output_path;
    int n{0};
    std::string adjustments_path;
    std::string poses_path;
    int width{0};
    int height{0};
    int enabled_frames{0};
    int total_frames{0};

    static RerunResult from_json(const JsonValue& v);
};

std::string edge_key(int src_index, int dst_index);
bool is_weak_edge(const WsEdge& e);
std::string edge_label(const WsEdge& e);

double effective_dtx(const WsFrame& f, const FrameEdit* edit);
double effective_dty(const WsFrame& f, const FrameEdit* edit);
double effective_dscale(const WsFrame& f, const FrameEdit* edit);
bool effective_enabled(const WsFrame& f, const FrameEdit* edit);
std::string effective_note(const WsFrame& f, const FrameEdit* edit);
bool is_frame_edited(const WsFrame& f, const FrameEdit* edit);

// Hybrid HITL helper: picks the highest-residual / weak / outlier edge to focus review.
std::optional<WsEdge> find_worst_edge(const WorkspaceData& data);

// Animation Clusters helpers (pure C++17, Qt-free).
struct MotionClusterBox {
    int x{0};
    int y{0};
    int w{0};
    int h{0};
    int block_count{0};
    double mean_diff{0.0};
};

struct FramePairMotionSummary {
    int frame_a{0};
    int frame_b{0};
    int overlap_w{0};
    int overlap_h{0};
    double moving_pct{0.0};
    std::string severity;  // "static" | "low_motion" | "animated_foreground"
    std::vector<MotionClusterBox> clusters;
};

std::string classify_motion_severity(double moving_pct);

// Randomized Blind A/B session helper (matches pipeline/src/anim/blind_ab.py 0..4 + vetoes).
struct BlindAbRating {
    std::string preference;  // "A" | "B" | "tie"
    int score_a{2};          // 0..4
    int score_b{2};          // 0..4
    bool a_torn_face{false};
    bool a_duplicated_body{false};
    bool b_torn_face{false};
    bool b_duplicated_body{false};
    std::string note;
};

struct BlindAbSession {
    std::string candidate_x_path;
    std::string candidate_x_label;
    std::string candidate_y_path;
    std::string candidate_y_label;
    bool swapped{false};  // false => A=X, B=Y; true => A=Y, B=X
    bool active{false};
    bool revealed{false};
    std::optional<BlindAbRating> rating;

    void start(std::string x_path, std::string x_label,
               std::string y_path, std::string y_label, bool swap_ab);
    const std::string& option_a_path() const { return swapped ? candidate_y_path : candidate_x_path; }
    const std::string& option_b_path() const { return swapped ? candidate_x_path : candidate_y_path; }
    const std::string& option_a_label() const { return swapped ? candidate_y_label : candidate_x_label; }
    const std::string& option_b_label() const { return swapped ? candidate_x_label : candidate_y_label; }
    std::string winner_identity() const;
};

EditValidationResult validate_frame_edits(const std::vector<WsFrame>& frames,
                                          const FrameEditsMap& edits);

// Computes unclipped dynamic Match Graph geometry (handles span >= 4 without top-clipping,
// plus fallback nodes from match_graph.nodes or edge endpoints when adjustments.frames is empty).
MatchGraphLayout compute_match_graph_layout(const WorkspaceData& data,
                                            const FrameEditsMap& edits,
                                            const std::set<std::string>& disabled_edge_keys);

// Builds POST /stitch/adjustments body and POST /stitch/rerun body.
JsonValue build_adjustments_payload(const WorkspaceData& data,
                                    const FrameEditsMap& edits,
                                    const std::set<std::string>& disabled_edge_keys);
JsonValue build_rerun_payload(const std::string& adjustments_path);

// Review media root mapping -> `root:relative/path` or empty.
std::string review_ref(const std::string& path);
std::string inspect_ab_target(const std::string& before_path, const std::string& after_path);
// Native dashboard Inspect target supporting both media-root refs and local stitched file paths.
std::string inspect_local_ab_target(const std::string& before_path, const std::string& after_path);

}  // namespace rp::dashboard::stitch
