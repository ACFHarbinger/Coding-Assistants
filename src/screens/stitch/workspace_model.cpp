#include "workspace_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <locale>
#include <sstream>

namespace rp::dashboard::stitch {

namespace {

constexpr double kNodeGap = 120.0;
constexpr double kNodePadX = 64.0;

std::string trim(const std::string& s) {
    size_t b = 0;
    while (b < s.size() && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
    size_t e = s.size();
    while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
    return s.substr(b, e - b);
}

std::string basename_of(const std::string& path) {
    std::string norm = path;
    for (char& c : norm) {
        if (c == '\\') c = '/';
    }
    while (!norm.empty() && norm.back() == '/') norm.pop_back();
    const size_t pos = norm.find_last_of('/');
    return pos == std::string::npos ? norm : norm.substr(pos + 1);
}

bool parse_strict_finite_double(const std::string& raw, double& out) {
    const std::string t = trim(raw);
    if (t.empty()) return false;
    std::istringstream iss(t);
    iss.imbue(std::locale::classic());
    double val = 0.0;
    iss >> val;
    if (iss.fail() || !iss.eof() || !std::isfinite(val)) return false;
    out = val;
    return true;
}

double resolve_numeric_edit(double base_val, const std::optional<std::string>& raw_opt) {
    if (!raw_opt.has_value()) return base_val;
    double parsed = 0.0;
    if (parse_strict_finite_double(*raw_opt, parsed)) return parsed;
    return base_val;
}

bool is_invalid_numeric_edit(const std::optional<std::string>& raw_opt) {
    if (!raw_opt.has_value()) return false;
    const std::string t = trim(*raw_opt);
    if (t.empty()) return false;
    double dummy = 0.0;
    return !parse_strict_finite_double(t, dummy);
}

}  // namespace

std::string edge_key(int src_index, int dst_index) {
    return std::to_string(src_index) + "-" + std::to_string(dst_index);
}

bool is_weak_edge(const WsEdge& e) {
    return !e.valid || !e.inlier;
}

std::string edge_label(const WsEdge& e) {
    std::string score = "–";
    if (e.ncc_peak.has_value() && std::isfinite(*e.ncc_peak)) {
        char buf[32];
        std::snprintf(buf, sizeof(buf), "%.2f", *e.ncc_peak);
        score = buf;
    }
    const char* verdict = !e.valid ? "rejected" : (!e.inlier ? "outlier" : "inlier");
    return score + " · " + verdict;
}

double effective_dtx(const WsFrame& f, const FrameEdit* edit) {
    return edit ? resolve_numeric_edit(f.dtx, edit->dtx) : f.dtx;
}

double effective_dty(const WsFrame& f, const FrameEdit* edit) {
    return edit ? resolve_numeric_edit(f.dty, edit->dty) : f.dty;
}

double effective_dscale(const WsFrame& f, const FrameEdit* edit) {
    return edit ? resolve_numeric_edit(f.dscale, edit->dscale) : f.dscale;
}

bool effective_enabled(const WsFrame& f, const FrameEdit* edit) {
    return (edit && edit->enabled.has_value()) ? *edit->enabled : f.enabled;
}

std::string effective_note(const WsFrame& f, const FrameEdit* edit) {
    return (edit && edit->note.has_value()) ? *edit->note : f.note;
}

bool is_frame_edited(const WsFrame& f, const FrameEdit* edit) {
    if (!edit) return false;
    return effective_dtx(f, edit) != f.dtx ||
           effective_dty(f, edit) != f.dty ||
           effective_dscale(f, edit) != f.dscale ||
           effective_enabled(f, edit) != f.enabled ||
           effective_note(f, edit) != f.note;
}

std::optional<WsEdge> find_worst_edge(const WorkspaceData& data) {
    if (data.edges.empty()) return std::nullopt;
    const WsEdge* best = nullptr;
    auto rank = [](const WsEdge& e) -> double {
        double score = e.residual_px.value_or(0.0);
        if (!e.valid) score += 10000.0;
        else if (!e.inlier) score += 1000.0;
        return score;
    };
    for (const auto& e : data.edges) {
        if (!best || rank(e) > rank(*best)) best = &e;
    }
    return best ? std::optional<WsEdge>(*best) : std::nullopt;
}

std::string classify_motion_severity(double moving_pct) {
    if (moving_pct >= 10.0) return "animated_foreground";
    if (moving_pct >= 2.0) return "low_motion";
    return "static";
}

void BlindAbSession::start(std::string x_path, std::string x_label,
                           std::string y_path, std::string y_label, bool swap_ab) {
    candidate_x_path = std::move(x_path);
    candidate_x_label = std::move(x_label);
    candidate_y_path = std::move(y_path);
    candidate_y_label = std::move(y_label);
    swapped = swap_ab;
    active = !candidate_x_path.empty() && !candidate_y_path.empty();
    revealed = false;
    rating.reset();
}

std::string BlindAbSession::winner_identity() const {
    if (!active || !rating.has_value()) return "unrated";
    if (rating->preference == "A") return option_a_label();
    if (rating->preference == "B") return option_b_label();
    return "tie";
}

WorkspaceData WorkspaceData::from_json(const JsonValue& v) {
    WorkspaceData ws;
    if (const auto* f = v.find("output_path")) ws.output_path = f->as_string();
    if (const auto* f = v.find("poses_path")) ws.poses_path = f->as_string();
    if (const auto* f = v.find("match_graph_path")) ws.match_graph_path = f->as_string();
    if (const auto* f = v.find("adjustments_path")) ws.adjustments_path = f->as_string();
    if (const auto* arr = v.find("adjustment_versions"); arr && arr->is_array()) {
        for (const auto& e : *arr->as_array()) {
            if (e.is_string()) ws.adjustment_versions.push_back(e.as_string());
        }
    }
    if (const auto* arr = v.find("inputs"); arr && arr->is_array()) {
        for (const auto& e : *arr->as_array()) {
            if (e.is_string()) ws.inputs.push_back(e.as_string());
        }
    }

    if (const auto* adj = v.find("adjustments"); adj && adj->is_object()) {
        if (const auto* f = adj->find("pan_mode")) ws.pan_mode = f->as_string();
        if (const auto* f = adj->find("anchor")) ws.anchor = static_cast<int>(f->as_int(0));
        if (const auto* frames = adj->find("frames"); frames && frames->is_array()) {
            for (const auto& elem : *frames->as_array()) {
                if (!elem.is_object()) continue;
                WsFrame fr;
                if (const auto* f = elem.find("index")) fr.index = static_cast<int>(f->as_int(0));
                if (const auto* f = elem.find("path")) fr.path = f->as_string();
                if (const auto* f = elem.find("enabled")) fr.enabled = f->as_bool(true);
                if (const auto* f = elem.find("base_tx")) fr.base_tx = f->as_double(0.0);
                if (const auto* f = elem.find("base_ty")) fr.base_ty = f->as_double(0.0);
                if (const auto* f = elem.find("base_scale")) fr.base_scale = f->as_double(1.0);
                if (const auto* f = elem.find("dtx")) fr.dtx = f->as_double(0.0);
                if (const auto* f = elem.find("dty")) fr.dty = f->as_double(0.0);
                if (const auto* f = elem.find("dscale")) fr.dscale = f->as_double(0.0);
                if (const auto* f = elem.find("note")) fr.note = f->as_string();
                ws.frames.push_back(std::move(fr));
            }
        }
    }

    if (const auto* mg = v.find("match_graph"); mg && mg->is_object()) {
        if (ws.pan_mode.empty()) {
            if (const auto* f = mg->find("pan_mode")) ws.pan_mode = f->as_string();
        }
        if (const auto* f = mg->find("anchor")) ws.anchor = static_cast<int>(f->as_int(ws.anchor));
        if (const auto* sum = mg->find("summary"); sum && sum->is_object()) {
            ws.summary.present = true;
            if (const auto* f = sum->find("valid_edges")) ws.summary.valid_edges = static_cast<int>(f->as_int(0));
            if (const auto* f = sum->find("total_edges")) ws.summary.total_edges = static_cast<int>(f->as_int(0));
            if (const auto* f = sum->find("inlier_edges")) ws.summary.inlier_edges = static_cast<int>(f->as_int(0));
            if (const auto* f = sum->find("outlier_edges")) ws.summary.outlier_edges = static_cast<int>(f->as_int(0));
            if (const auto* f = sum->find("mean_residual_px")) ws.summary.mean_residual_px = f->as_double(0.0);
            if (const auto* f = sum->find("blending_mode")) ws.summary.blending_mode = f->as_string();
            if (const auto* f = sum->find("animation_cluster_count")) {
                ws.summary.animation_cluster_count = static_cast<int>(f->as_int(0));
            }
            if (const auto* f = sum->find("animation_cluster_pct")) {
                ws.summary.animation_cluster_pct = f->as_double(0.0);
            }
        }
        if (const auto* nodes = mg->find("nodes"); nodes && nodes->is_array()) {
            for (const auto& elem : *nodes->as_array()) {
                if (const auto* idx = elem.find("index"); idx && idx->is_number()) {
                    ws.match_graph_node_indices.push_back(static_cast<int>(idx->as_int(0)));
                }
            }
        }
        if (const auto* edges = mg->find("edges"); edges && edges->is_array()) {
            for (const auto& elem : *edges->as_array()) {
                if (!elem.is_object()) continue;
                WsEdge e;
                if (const auto* f = elem.find("src_index")) e.src_index = static_cast<int>(f->as_int(0));
                if (const auto* f = elem.find("dst_index")) e.dst_index = static_cast<int>(f->as_int(0));
                if (const auto* f = elem.find("span")) e.span = static_cast<int>(f->as_int(1));
                if (const auto* f = elem.find("source")) e.source = f->as_string();
                if (const auto* f = elem.find("ncc_peak"); f && f->is_number()) e.ncc_peak = f->as_double();
                if (const auto* f = elem.find("psr"); f && f->is_number()) e.psr = f->as_double();
                if (const auto* f = elem.find("valid"); f && f->is_bool()) e.valid = f->as_bool(true);
                if (const auto* f = elem.find("inlier"); f && f->is_bool()) e.inlier = f->as_bool(true);
                if (const auto* f = elem.find("residual_px"); f && f->is_number()) e.residual_px = f->as_double();
                ws.edges.push_back(std::move(e));
            }
        }
    }
    return ws;
}

EditValidationResult validate_frame_edits(const std::vector<WsFrame>& frames,
                                          const FrameEditsMap& edits) {
    EditValidationResult res;
    if (frames.empty()) return res;

    int enabled_count = 0;
    for (const auto& frame : frames) {
        auto it = edits.find(frame.index);
        const FrameEdit* edit = (it == edits.end()) ? nullptr : &it->second;
        if (effective_enabled(frame, edit)) ++enabled_count;

        struct FieldSpec {
            const char* name;
            const std::optional<std::string>* raw;
            double value;
            bool is_offset;
        };
        const FieldSpec specs[3] = {
            {"dtx", edit ? &edit->dtx : nullptr, effective_dtx(frame, edit), true},
            {"dty", edit ? &edit->dty : nullptr, effective_dty(frame, edit), true},
            {"dscale", edit ? &edit->dscale : nullptr, effective_dscale(frame, edit), false},
        };

        for (const auto& sp : specs) {
            if (sp.raw && is_invalid_numeric_edit(*sp.raw)) {
                res.invalid_cells.insert(std::to_string(frame.index) + ":" + sp.name);
                res.errors.push_back("Frame " + std::to_string(frame.index) + ": " + sp.name +
                                     " must be a valid number.");
                continue;
            }
            if (sp.is_offset && std::abs(sp.value) > kMaxOffsetPx) {
                res.invalid_cells.insert(std::to_string(frame.index) + ":" + sp.name);
                res.errors.push_back("Frame " + std::to_string(frame.index) + ": " + sp.name +
                                     " must stay within ±100000 px.");
            }
        }

        const std::string dscale_cell = std::to_string(frame.index) + ":dscale";
        if (!res.invalid_cells.count(dscale_cell)) {
            const double total_scale = frame.base_scale + effective_dscale(frame, edit);
            if (total_scale < kMinEffectiveScale || total_scale > kMaxEffectiveScale) {
                res.invalid_cells.insert(dscale_cell);
                char buf[64];
                std::snprintf(buf, sizeof(buf), "%.3f", total_scale);
                res.errors.push_back("Frame " + std::to_string(frame.index) +
                                     ": effective scale (" + buf + ") must stay within 0.05..20.");
            }
        }
    }

    if (enabled_count == 0) {
        res.errors.push_back("At least one frame must remain enabled.");
    }
    return res;
}

MatchGraphLayout compute_match_graph_layout(const WorkspaceData& data,
                                            const FrameEditsMap& edits,
                                            const std::set<std::string>& disabled_edge_keys) {
    MatchGraphLayout layout;

    struct RawNode {
        int index;
        std::string label;
        bool enabled;
    };
    std::vector<RawNode> raw_nodes;
    if (!data.frames.empty()) {
        for (const auto& f : data.frames) {
            auto it = edits.find(f.index);
            const FrameEdit* ed = (it == edits.end()) ? nullptr : &it->second;
            std::string base = basename_of(f.path);
            if (base.size() > 14) base = base.substr(0, 14);
            raw_nodes.push_back({f.index, base, effective_enabled(f, ed)});
        }
    } else if (!data.match_graph_node_indices.empty()) {
        for (int idx : data.match_graph_node_indices) {
            raw_nodes.push_back({idx, "frame " + std::to_string(idx), true});
        }
    } else {
        std::set<int> indices;
        for (const auto& e : data.edges) {
            indices.insert(e.src_index);
            indices.insert(e.dst_index);
        }
        for (int idx : indices) {
            raw_nodes.push_back({idx, "frame " + std::to_string(idx), true});
        }
    }

    std::map<int, int> slot_by_index;
    for (size_t i = 0; i < raw_nodes.size(); ++i) {
        slot_by_index[raw_nodes[i].index] = static_cast<int>(i);
    }

    int max_span = 1;
    for (const auto& e : data.edges) {
        int s1 = slot_by_index.count(e.src_index) ? slot_by_index[e.src_index] : e.src_index;
        int s2 = slot_by_index.count(e.dst_index) ? slot_by_index[e.dst_index] : e.dst_index;
        max_span = std::max(max_span, std::abs(s2 - s1));
    }

    auto lift_for = [](int span) -> double { return 28.0 + static_cast<double>(span) * 34.0; };
    const double max_lift = lift_for(max_span);
    const double node_y = std::max(150.0, max_lift + 42.0);
    const double width = std::max(240.0, static_cast<double>(raw_nodes.empty() ? 0 : raw_nodes.size() - 1) * kNodeGap + kNodePadX * 2.0);
    const double height = node_y + 62.0;

    layout.width = width;
    layout.height = height;
    layout.node_y = node_y;
    layout.max_span = max_span;

    for (size_t i = 0; i < raw_nodes.size(); ++i) {
        layout.nodes.push_back({
            raw_nodes[i].index,
            raw_nodes[i].label,
            raw_nodes[i].enabled,
            kNodePadX + static_cast<double>(i) * kNodeGap,
            node_y,
            16.0,
        });
    }

    for (const auto& e : data.edges) {
        int s1 = slot_by_index.count(e.src_index) ? slot_by_index[e.src_index] : e.src_index;
        int s2 = slot_by_index.count(e.dst_index) ? slot_by_index[e.dst_index] : e.dst_index;
        const double x1 = kNodePadX + static_cast<double>(s1) * kNodeGap;
        const double x2 = kNodePadX + static_cast<double>(s2) * kNodeGap;
        const int span = std::abs(s2 - s1);
        const double lift = lift_for(span);
        const double mid = (x1 + x2) * 0.5;
        const double apex_y = node_y - lift;
        const std::string key = edge_key(e.src_index, e.dst_index);

        layout.edges.push_back({
            key,
            e.src_index,
            e.dst_index,
            x1,
            node_y,
            mid,
            node_y - lift * 2.0,
            x2,
            node_y,
            apex_y,
            apex_y - 6.0,
            is_weak_edge(e),
            disabled_edge_keys.count(key) > 0,
            e.valid,
            edge_label(e),
        });
    }
    return layout;
}

JsonValue build_adjustments_payload(const WorkspaceData& data,
                                    const FrameEditsMap& edits,
                                    const std::set<std::string>& disabled_edge_keys) {
    JsonObject frames_obj;
    for (const auto& f : data.frames) {
        auto it = edits.find(f.index);
        const FrameEdit* ed = (it == edits.end()) ? nullptr : &it->second;
        JsonObject row;
        row["dtx"] = effective_dtx(f, ed);
        row["dty"] = effective_dty(f, ed);
        row["dscale"] = effective_dscale(f, ed);
        row["enabled"] = effective_enabled(f, ed);
        const std::string note = effective_note(f, ed);
        if (!note.empty()) row["note"] = note;
        frames_obj[std::to_string(f.index)] = JsonValue(std::move(row));
    }

    JsonArray disabled_arr;
    for (const auto& key : disabled_edge_keys) {
        const size_t dash = key.find('-');
        if (dash == std::string::npos) continue;
        JsonArray pair;
        pair.emplace_back(std::stoi(key.substr(0, dash)));
        pair.emplace_back(std::stoi(key.substr(dash + 1)));
        disabled_arr.emplace_back(std::move(pair));
    }

    JsonObject adj;
    adj["frames"] = JsonValue(std::move(frames_obj));
    adj["disabled_edges"] = JsonValue(std::move(disabled_arr));

    JsonObject body;
    body["output_path"] = data.output_path;
    body["adjustments"] = JsonValue(std::move(adj));
    return JsonValue(std::move(body));
}

JsonValue build_rerun_payload(const std::string& adjustments_path) {
    JsonObject body;
    body["adjustments_path"] = adjustments_path;
    return JsonValue(std::move(body));
}

SavedAdjustmentsResult SavedAdjustmentsResult::from_json(const JsonValue& v) {
    SavedAdjustmentsResult r;
    if (const auto* f = v.find("adjustments_path")) r.adjustments_path = f->as_string();
    if (const auto* f = v.find("version")) r.version = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("output_path")) r.output_path = f->as_string();
    if (const auto* f = v.find("edge_disables_applied")) r.edge_disables_applied = f->as_bool(false);
    return r;
}

RerunResult RerunResult::from_json(const JsonValue& v) {
    RerunResult r;
    if (const auto* f = v.find("output_path")) r.output_path = f->as_string();
    if (const auto* f = v.find("n")) r.n = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("adjustments_path")) r.adjustments_path = f->as_string();
    if (const auto* f = v.find("poses_path")) r.poses_path = f->as_string();
    if (const auto* f = v.find("width")) r.width = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("height")) r.height = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("enabled_frames")) r.enabled_frames = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("total_frames")) r.total_frames = static_cast<int>(f->as_int(0));
    return r;
}

std::string review_ref(const std::string& path) {
    static const std::pair<const char*, const char*> kMarkers[] = {
        {"/game/art/concepts/", "concepts"},
        {"/game/art/ui/", "ui"},
        {"/temp/renders/clips/", "clips"},
        {"/temp/renders/models/", "models"},
        {"/game/art/models/", "art_models"},
        {"/outfit-mining/fullpass/", "outfits"},
    };
    std::string norm = path;
    for (char& c : norm) {
        if (c == '\\') c = '/';
    }
    for (const auto& [marker, root] : kMarkers) {
        const size_t at = norm.find(marker);
        if (at != std::string::npos) {
            const std::string rel = norm.substr(at + std::char_traits<char>::length(marker));
            if (!rel.empty()) return std::string(root) + ":" + rel;
        }
    }
    return "";
}

std::string inspect_ab_target(const std::string& before_path, const std::string& after_path) {
    const std::string a = review_ref(before_path);
    const std::string b = review_ref(after_path);
    if (a.empty() || b.empty()) return "";
    return "inspect?a=" + rp::dashboard::json_util::url_encode(a) +
           "&b=" + rp::dashboard::json_util::url_encode(b);
}

std::string inspect_local_ab_target(const std::string& before_path, const std::string& after_path) {
    if (before_path.empty() || after_path.empty()) return "";
    const std::string ref_a = review_ref(before_path);
    const std::string ref_b = review_ref(after_path);
    const std::string a = ref_a.empty() ? before_path : ref_a;
    const std::string b = ref_b.empty() ? after_path : ref_b;
    return "inspect?a=" + rp::dashboard::json_util::url_encode(a) +
           "&b=" + rp::dashboard::json_util::url_encode(b);
}

}  // namespace rp::dashboard::stitch
