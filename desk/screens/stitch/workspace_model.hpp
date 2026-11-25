#pragma once

#include "../extract/options/json_util.hpp"

#include <map>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace rp::desk::stitch {

using rp::desk::extract::JsonArray;
using rp::desk::extract::JsonObject;
using rp::desk::extract::JsonValue;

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
    bool present{false};
};

struct WorkspaceData {
    std::string output_path;
    std::string poses_path;
    std::string match_graph_path;
    std::string adjustments_path;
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
bool is_frame_edited(const WsFrame& f, const FrameEdit* edit);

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

}  // namespace rp::desk::stitch
