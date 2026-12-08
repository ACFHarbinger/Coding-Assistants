#include "stitch_model.hpp"

#include <algorithm>
#include <cctype>
#include <set>

namespace rp::dashboard::stitch {

namespace {

constexpr const char* kDefaultOutLabel = "$ROGUE_PLAY_DATA/stitch";

std::string trim(const std::string& s) {
    size_t b = 0;
    while (b < s.size() && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
    size_t e = s.size();
    while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
    return s.substr(b, e - b);
}

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string normalize_slashes(std::string s) {
    for (char& c : s) {
        if (c == '\\') c = '/';
    }
    return s;
}

std::string basename_of(const std::string& path) {
    std::string norm = normalize_slashes(path);
    while (!norm.empty() && norm.back() == '/') norm.pop_back();
    const size_t pos = norm.find_last_of('/');
    return pos == std::string::npos ? norm : norm.substr(pos + 1);
}

bool path_has_segment(const std::string& lower_norm, const std::string& seg) {
    size_t start = 0;
    while (start <= lower_norm.size()) {
        size_t slash = lower_norm.find('/', start);
        size_t len = (slash == std::string::npos) ? (lower_norm.size() - start) : (slash - start);
        if (lower_norm.compare(start, len, seg) == 0) return true;
        if (slash == std::string::npos) break;
        start = slash + 1;
    }
    return false;
}

bool contains_shell_var(const std::string& s) {
    for (size_t i = 0; i + 1 < s.size(); ++i) {
        if (s[i] == '$') {
            char next = s[i + 1];
            if (std::isalpha(static_cast<unsigned char>(next)) || next == '_' || next == '{') return true;
        }
    }
    return false;
}

bool is_run_id_token(const std::string& s) {
    if (s.size() <= 1) return false;
    for (unsigned char c : s) {
        if (!(std::isalnum(c) || c == '.' || c == '_' || c == '-')) return false;
    }
    return true;
}

std::optional<int> parse_synthetic_frame_id(const std::string& token) {
    if (token.size() < 2 || (token[0] != 'f' && token[0] != 'F')) return std::nullopt;
    for (size_t i = 1; i < token.size(); ++i) {
        if (!std::isdigit(static_cast<unsigned char>(token[i]))) return std::nullopt;
    }
    int val = std::stoi(token.substr(1));
    return val >= 1 ? std::optional<int>(val) : std::nullopt;
}

}  // namespace

std::string to_string(StitchMode mode) {
    switch (mode) {
        case StitchMode::Canvas: return "canvas";
        case StitchMode::Horizontal: return "horizontal";
        case StitchMode::Vertical: return "vertical";
        case StitchMode::Grid: return "grid";
        case StitchMode::Panorama: return "panorama";
        case StitchMode::Sequential: return "sequential";
        case StitchMode::Gif: return "gif";
    }
    return "horizontal";
}

std::optional<StitchMode> parse_stitch_mode(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "canvas") return StitchMode::Canvas;
    if (low == "horizontal") return StitchMode::Horizontal;
    if (low == "vertical") return StitchMode::Vertical;
    if (low == "grid") return StitchMode::Grid;
    if (low == "panorama") return StitchMode::Panorama;
    if (low == "sequential") return StitchMode::Sequential;
    if (low == "gif") return StitchMode::Gif;
    return std::nullopt;
}

bool mode_uses_spacing(StitchMode mode) {
    return mode != StitchMode::Panorama && mode != StitchMode::Gif;
}

bool mode_uses_alignment(StitchMode mode) {
    return mode != StitchMode::Panorama;
}

std::string output_extension_for_mode(StitchMode mode) {
    return mode == StitchMode::Gif ? "gif" : "png";
}

std::string to_string(StitchAlignment align) {
    switch (align) {
        case StitchAlignment::Default: return "default";
        case StitchAlignment::TopLeft: return "top_left";
        case StitchAlignment::BottomRight: return "bottom_right";
        case StitchAlignment::Center: return "center";
        case StitchAlignment::ScaledGrow: return "scaled_grow";
        case StitchAlignment::SquishShrink: return "squish_shrink";
    }
    return "default";
}

std::optional<StitchAlignment> parse_stitch_alignment(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "default") return StitchAlignment::Default;
    if (low == "top_left") return StitchAlignment::TopLeft;
    if (low == "bottom_right") return StitchAlignment::BottomRight;
    if (low == "center") return StitchAlignment::Center;
    if (low == "scaled_grow") return StitchAlignment::ScaledGrow;
    if (low == "squish_shrink") return StitchAlignment::SquishShrink;
    return std::nullopt;
}

std::string to_string(PanEngine engine) {
    return engine == PanEngine::OpenCv ? "opencv" : "asp";
}

std::optional<PanEngine> parse_pan_engine(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "asp") return PanEngine::Asp;
    if (low == "opencv") return PanEngine::OpenCv;
    return std::nullopt;
}

std::string to_string(PanMode mode) {
    return mode == PanMode::Adjacent ? "adjacent" : "skip";
}

std::optional<PanMode> parse_pan_mode(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "skip") return PanMode::Skip;
    if (low == "adjacent") return PanMode::Adjacent;
    return std::nullopt;
}

std::string to_string(ContentTier tier) {
    switch (tier) {
        case ContentTier::T0: return "T0";
        case ContentTier::T1: return "T1";
        case ContentTier::T2: return "T2";
    }
    return "T0";
}

std::optional<ContentTier> parse_content_tier(const std::string& raw) {
    const std::string up = trim(raw);
    if (up == "T0" || up == "t0") return ContentTier::T0;
    if (up == "T1" || up == "t1") return ContentTier::T1;
    if (up == "T2" || up == "t2") return ContentTier::T2;
    return std::nullopt;
}

std::string sanitize_stem(const std::string& raw) {
    std::string s = trim(raw);
    const size_t dot = s.find_last_of('.');
    const size_t slash = s.find_last_of("/\\");
    if (dot != std::string::npos && (slash == std::string::npos || dot > slash)) {
        s = s.substr(0, dot);
    }
    std::string out;
    bool prev_under = false;
    for (unsigned char c : s) {
        if (std::isalnum(c) || c == '.' || c == '_' || c == '-') {
            out.push_back(static_cast<char>(c));
            prev_under = false;
        } else if (!prev_under) {
            out.push_back('_');
            prev_under = true;
        }
    }
    size_t b = 0;
    while (b < out.size() && (out[b] == '.' || out[b] == '_' || out[b] == '-')) ++b;
    size_t e = out.size();
    while (e > b && (out[e - 1] == '.' || out[e - 1] == '_' || out[e - 1] == '-')) --e;
    out = out.substr(b, e - b);
    return out.empty() ? "stitch" : out;
}

std::string derive_stem_from_inputs(const std::vector<std::string>& inputs,
                                    const std::string& run_source_or_id) {
    const std::string src = trim(run_source_or_id);
    if (!src.empty()) {
        return sanitize_stem(basename_of(src));
    }
    if (inputs.empty()) return "stitch";
    std::string base = basename_of(inputs.front());
    const size_t dot = base.find_last_of('.');
    if (dot != std::string::npos && dot > 0) base = base.substr(0, dot);

    // Strip trailing _0001 / -frame_01 / _f01 / _snap1 / _stitch2 suffixes
    std::string trimmed = base;
    size_t pos = trimmed.size();
    while (pos > 0 && std::isdigit(static_cast<unsigned char>(trimmed[pos - 1]))) --pos;
    if (pos < trimmed.size()) {
        size_t sep = pos;
        while (sep > 0 && (trimmed[sep - 1] == '_' || trimmed[sep - 1] == '-')) --sep;
        std::string head = trimmed.substr(0, sep);
        const std::string low_head = to_lower(head);
        for (const char* kw : {"_frame", "-frame", "_f", "-f", "_snap", "-snap", "_stitch", "-stitch"}) {
            const std::string k(kw);
            if (low_head.size() > k.size() && low_head.compare(low_head.size() - k.size(), k.size(), k) == 0) {
                head = head.substr(0, head.size() - k.size());
                break;
            }
        }
        if (!head.empty()) trimmed = head;
    }
    return sanitize_stem(trimmed.empty() ? base : trimmed);
}

int compute_lowest_unused_n(const std::vector<std::string>& existing_paths,
                            const std::string& stem,
                            const std::string& ext) {
    const std::string prefix = to_lower(sanitize_stem(stem)) + "_stitch";
    const std::string suffix = "." + to_lower(ext);
    std::set<int> used;

    for (const auto& raw : existing_paths) {
        const std::string base = to_lower(basename_of(raw));
        if (base.size() <= prefix.size() + suffix.size()) continue;
        if (base.compare(0, prefix.size(), prefix) != 0) continue;
        if (base.compare(base.size() - suffix.size(), suffix.size(), suffix) != 0) continue;
        const std::string num_str = base.substr(prefix.size(), base.size() - prefix.size() - suffix.size());
        if (num_str.empty() || num_str[0] == '0') continue;
        bool all_digits = true;
        for (unsigned char c : num_str) {
            if (!std::isdigit(c)) {
                all_digits = false;
                break;
            }
        }
        if (all_digits) {
            int n = std::stoi(num_str);
            if (n >= 1) used.insert(n);
        }
    }

    int candidate = 1;
    while (used.count(candidate)) ++candidate;
    return candidate;
}

std::string format_planned_output_name(const std::string& stem, StitchMode mode, int next_n) {
    const int safe_n = next_n >= 1 ? next_n : 1;
    return sanitize_stem(stem) + "_stitch" + std::to_string(safe_n) + "." + output_extension_for_mode(mode);
}

std::string poses_sidecar_path_for_output(const std::string& output_path) {
    const size_t dot = output_path.find_last_of('.');
    const size_t slash = output_path.find_last_of("/\\");
    if (dot != std::string::npos && (slash == std::string::npos || dot > slash)) {
        return output_path.substr(0, dot) + "_poses.json";
    }
    return output_path + "_poses.json";
}

bool is_default_out_dir_placeholder(const std::string& out_dir) {
    std::string t = trim(out_dir);
    while (!t.empty() && t.back() == '/') t.pop_back();
    return t.empty() || t == kDefaultOutLabel;
}

std::string validate_stitch_output_dir(const std::string& out_dir) {
    const std::string trimmed = trim(out_dir);
    if (is_default_out_dir_placeholder(trimmed)) return "";
    if (trimmed.find("..") != std::string::npos) {
        return "Output folder cannot contain '..' path segments.";
    }
    if (contains_shell_var(trimmed)) {
        return "Use a real folder path (or leave blank for the backend default $ROGUE_PLAY_DATA/stitch) — shell $VAR strings are not expanded.";
    }
    const std::string lower = to_lower(normalize_slashes(trimmed));
    if (lower.find("/downloads/data") != std::string::npos ||
        lower.rfind("~/downloads/data", 0) == 0 ||
        lower == "downloads/data" ||
        lower.rfind("downloads/data/", 0) == 0) {
        return "Never write stitch outputs into ~/Downloads/Data.";
    }
    if (lower.find("rogue-play-datasets/outfits") != std::string::npos ||
        lower.find("rogue-play-datasets") != std::string::npos) {
        return "Never write stitch outputs into Rogue-Play-Datasets.";
    }
    if (path_has_segment(lower, "game")) {
        return "Never write stitch outputs into game/ (leave blank for $ROGUE_PLAY_DATA/stitch).";
    }
    return "";
}

ParsedStitchInputs parse_stitch_inputs_param(const std::string& raw_or_hash) {
    ParsedStitchInputs out;
    std::string inputs_raw = trim(raw_or_hash);

    // If passed a hash or query string (e.g., "#/stitch?inputs=...&mode=panorama")
    if (inputs_raw.find('?') != std::string::npos || inputs_raw.rfind("inputs=", 0) == 0) {
        const size_t q = inputs_raw.find('?');
        const std::string qs = (q == std::string::npos) ? inputs_raw : inputs_raw.substr(q + 1);
        inputs_raw.clear();

        size_t pos = 0;
        while (pos <= qs.size()) {
            size_t amp = qs.find('&', pos);
            std::string kv = (amp == std::string::npos) ? qs.substr(pos) : qs.substr(pos, amp - pos);
            size_t eq = kv.find('=');
            if (eq != std::string::npos) {
                const std::string key = to_lower(rp::dashboard::json_util::url_decode(kv.substr(0, eq)));
                const std::string val = rp::dashboard::json_util::url_decode(kv.substr(eq + 1));
                if (key == "inputs") inputs_raw = trim(val);
                else if (key == "mode") out.mode = parse_stitch_mode(val);
            }
            if (amp == std::string::npos) break;
            pos = amp + 1;
        }
    }

    if (inputs_raw.empty()) return out;

    const size_t colon = inputs_raw.find(':');
    if (colon != std::string::npos && colon > 1) {
        const std::string left = trim(inputs_raw.substr(0, colon));
        const std::string right = trim(inputs_raw.substr(colon + 1));
        if (is_run_id_token(left)) {
            out.extract_run_id = left;
            size_t start = 0;
            while (start <= right.size()) {
                size_t comma = right.find(',', start);
                std::string tok = trim((comma == std::string::npos) ? right.substr(start)
                                                                    : right.substr(start, comma - start));
                if (!tok.empty() && tok != "*") out.frame_ids.push_back(tok);
                if (comma == std::string::npos) break;
                start = comma + 1;
            }
            return out;
        }
    }

    size_t start = 0;
    while (start <= inputs_raw.size()) {
        size_t comma = inputs_raw.find(',', start);
        std::string p = trim((comma == std::string::npos) ? inputs_raw.substr(start)
                                                          : inputs_raw.substr(start, comma - start));
        if (!p.empty()) out.direct_paths.push_back(p);
        if (comma == std::string::npos) break;
        start = comma + 1;
    }
    return out;
}

std::vector<ExtractFrameRef> parse_extract_run_frames(const JsonValue& response) {
    std::vector<ExtractFrameRef> out;
    const JsonArray* arr = response.is_array()
                               ? response.as_array()
                               : (response.find("frames") ? response.find("frames")->as_array() : nullptr);
    if (!arr) return out;
    for (size_t i = 0; i < arr->size(); ++i) {
        const auto& elem = (*arr)[i];
        if (elem.is_string()) {
            const std::string p = trim(elem.as_string());
            if (!p.empty()) {
                out.push_back({"", static_cast<int>(i), basename_of(p), p, std::nullopt, ""});
            }
        } else if (elem.is_object()) {
            ExtractFrameRef ref;
            if (const auto* f = elem.find("id")) ref.id = f->is_string() ? f->as_string() : std::to_string(f->as_int());
            if (const auto* f = elem.find("index"); f && f->is_number()) ref.index = static_cast<int>(f->as_int());
            else ref.index = static_cast<int>(i);
            if (const auto* f = elem.find("path")) ref.path = f->as_string();
            if (const auto* f = elem.find("name"); f && !f->as_string().empty()) ref.name = f->as_string();
            else ref.name = basename_of(ref.path);
            if (const auto* f = elem.find("t_ms"); f && f->is_number()) ref.t_ms = f->as_int();
            if (const auto* f = elem.find("mode")) ref.mode = f->as_string();
            if (!ref.path.empty()) out.push_back(std::move(ref));
        }
    }
    return out;
}

std::vector<StitchInputItem> select_frames_by_ids(const std::vector<ExtractFrameRef>& frames,
                                                  const std::vector<std::string>& frame_ids) {
    auto to_item = [](const ExtractFrameRef& r) {
        return StitchInputItem{r.path, r.t_ms, r.mode, r.index};
    };
    if (frame_ids.empty()) {
        std::vector<StitchInputItem> all;
        all.reserve(frames.size());
        for (const auto& f : frames) all.push_back(to_item(f));
        return all;
    }

    std::vector<StitchInputItem> resolved;
    for (const auto& token : frame_ids) {
        const ExtractFrameRef* match = nullptr;
        for (const auto& f : frames) {
            if ((!f.id.empty() && f.id == token) ||
                (f.index.has_value() && std::to_string(*f.index) == token) ||
                f.name == token || f.path == token) {
                match = &f;
                break;
            }
        }
        if (!match) {
            if (auto one_based = parse_synthetic_frame_id(token)) {
                if (*one_based >= 1 && static_cast<size_t>(*one_based) <= frames.size()) {
                    match = &frames[static_cast<size_t>(*one_based - 1)];
                }
            }
        }
        if (match) resolved.push_back(to_item(*match));
    }
    return resolved;
}

std::vector<StitchInputItem> merge_stitch_inputs(const std::vector<StitchInputItem>& existing,
                                                 const std::vector<StitchInputItem>& incoming) {
    std::vector<StitchInputItem> out = existing;
    std::set<std::string> seen;
    for (const auto& item : existing) seen.insert(item.path);
    for (const auto& item : incoming) {
        const std::string clean = trim(item.path);
        if (clean.empty() || seen.count(clean)) continue;
        StitchInputItem copy = item;
        copy.path = clean;
        seen.insert(clean);
        out.push_back(std::move(copy));
    }
    return out;
}

bool move_stitch_input(std::vector<StitchInputItem>& items, size_t index, int delta) {
    if (index >= items.size() || delta == 0) return false;
    const int64_t target = static_cast<int64_t>(index) + delta;
    if (target < 0 || static_cast<size_t>(target) >= items.size()) return false;
    std::swap(items[index], items[static_cast<size_t>(target)]);
    return true;
}

bool can_open_in_workspace(const std::optional<StitchResult>& result) {
    if (!result.has_value() || result->output_path.empty()) return false;
    if (to_lower(result->engine_used) == "opencv" &&
        result->match_graph_path.empty() && result->adjustments_path.empty()) {
        return false;
    }
    return to_lower(result->engine_used) == "asp" ||
           !result->match_graph_path.empty() ||
           !result->adjustments_path.empty() ||
           !result->poses_path.empty();
}

JsonValue StitchFormState::to_json() const {
    JsonObject obj;
    JsonArray arr;
    for (const auto& item : inputs) arr.emplace_back(item.path);
    obj["inputs"] = JsonValue(std::move(arr));
    obj["mode"] = to_string(mode);
    obj["spacing"] = std::max(0, spacing);
    obj["alignment"] = to_string(alignment);
    obj["gif_ms"] = std::max(10, gif_ms);
    if (grid_rows.has_value() && *grid_rows > 0) obj["grid_rows"] = *grid_rows;
    else obj["grid_rows"] = nullptr;
    if (grid_cols.has_value() && *grid_cols > 0) obj["grid_cols"] = *grid_cols;
    else obj["grid_cols"] = nullptr;
    obj["pan_engine"] = to_string(pan_engine);
    obj["pan_mode"] = to_string(pan_mode);
    obj["out_dir"] = out_dir;
    obj["stem"] = stem;
    obj["stem_touched"] = stem_touched;
    obj["catalog"] = catalog;
    obj["content_tier"] = to_string(content_tier);
    return JsonValue(std::move(obj));
}

StitchFormState StitchFormState::from_json(const JsonValue& v) {
    StitchFormState s;
    if (const auto* arr = v.find("inputs"); arr && arr->is_array()) {
        for (const auto& elem : *arr->as_array()) {
            if (elem.is_string() && !elem.as_string().empty()) {
                s.inputs.push_back({elem.as_string(), std::nullopt, "", std::nullopt});
            }
        }
    }
    if (const auto* f = v.find("mode")) {
        if (auto m = parse_stitch_mode(f->as_string())) s.mode = *m;
    }
    if (const auto* f = v.find("spacing")) s.spacing = std::max(0, static_cast<int>(f->as_int(0)));
    if (const auto* f = v.find("alignment")) {
        if (auto a = parse_stitch_alignment(f->as_string())) s.alignment = *a;
    }
    if (const auto* f = v.find("gif_ms")) s.gif_ms = std::max(10, static_cast<int>(f->as_int(100)));
    if (const auto* f = v.find("grid_rows"); f && f->is_number() && f->as_int() > 0) {
        s.grid_rows = static_cast<int>(f->as_int());
    }
    if (const auto* f = v.find("grid_cols"); f && f->is_number() && f->as_int() > 0) {
        s.grid_cols = static_cast<int>(f->as_int());
    }
    if (const auto* f = v.find("pan_engine")) {
        if (auto e = parse_pan_engine(f->as_string())) s.pan_engine = *e;
    }
    if (const auto* f = v.find("pan_mode")) {
        if (auto pm = parse_pan_mode(f->as_string())) s.pan_mode = *pm;
    }
    if (const auto* f = v.find("out_dir")) s.out_dir = f->as_string();
    if (const auto* f = v.find("stem"); f && !f->as_string().empty()) s.stem = f->as_string();
    if (const auto* f = v.find("stem_touched")) s.stem_touched = f->as_bool(false);
    if (const auto* f = v.find("catalog")) s.catalog = f->as_bool(true);
    if (const auto* f = v.find("content_tier")) {
        if (auto t = parse_content_tier(f->as_string())) s.content_tier = *t;
    }
    return s;
}

StitchResult StitchResult::from_json(const JsonValue& v) {
    StitchResult r;
    if (const auto* f = v.find("output_path")) r.output_path = f->as_string();
    if (const auto* f = v.find("n")) r.n = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("poses_path")) r.poses_path = f->as_string();
    if (const auto* f = v.find("match_graph_path")) r.match_graph_path = f->as_string();
    if (const auto* f = v.find("adjustments_path")) r.adjustments_path = f->as_string();
    if (const auto* f = v.find("engine_used")) r.engine_used = f->as_string();
    if (const auto* f = v.find("mode")) r.mode = f->as_string();
    if (const auto* f = v.find("width")) r.width = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("height")) r.height = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("input_count")) r.input_count = static_cast<int>(f->as_int(0));
    return r;
}

bool StitchJobRecord::is_terminal() const {
    const std::string s = to_lower(state);
    return s == "succeeded" || s == "failed" || s == "cancelled" || s == "interrupted";
}

StitchJobRecord StitchJobRecord::from_json(const JsonValue& v) {
    StitchJobRecord rec;
    if (const auto* f = v.find("id")) rec.id = f->as_string();
    if (const auto* f = v.find("kind")) rec.kind = f->as_string();
    if (const auto* f = v.find("state")) rec.state = f->as_string();
    if (const auto* f = v.find("created")) rec.created = f->as_string();
    if (const auto* f = v.find("started")) rec.started = f->as_string();
    if (const auto* f = v.find("finished")) rec.finished = f->as_string();
    if (const auto* f = v.find("error")) rec.error = f->as_string();
    if (const auto* f = v.find("progress"); f && f->is_number()) rec.progress = f->as_double(-1.0);
    if (const auto* f = v.find("status_text")) rec.status_text = f->as_string();
    if (const auto* res = v.find("result"); res && res->is_object()) {
        StitchResult sr = StitchResult::from_json(*res);
        if (!sr.output_path.empty()) rec.result = std::move(sr);
    }
    return rec;
}

JsonValue build_stitch_job_body(const StitchFormState& state) {
    JsonObject payload;
    JsonArray inputs;
    for (const auto& item : state.inputs) {
        const std::string clean = trim(item.path);
        if (!clean.empty()) inputs.emplace_back(clean);
    }
    payload["inputs"] = JsonValue(std::move(inputs));
    payload["mode"] = to_string(state.mode);
    payload["spacing"] = std::max(0, state.spacing);
    payload["alignment"] = to_string(state.alignment);
    payload["gif_ms"] = std::max(10, state.gif_ms);
    payload["pan_engine"] = to_string(state.pan_engine);
    payload["pan_mode"] = to_string(state.pan_mode);
    if (is_default_out_dir_placeholder(state.out_dir)) {
        payload["out_dir"] = nullptr;
    } else {
        payload["out_dir"] = trim(state.out_dir);
    }
    payload["stem"] = sanitize_stem(state.stem);
    payload["catalog"] = state.catalog;
    payload["content_tier"] = to_string(state.content_tier);

    if (state.mode == StitchMode::Grid) {
        if (state.grid_rows.has_value() && *state.grid_rows > 0) {
            payload["grid_rows"] = *state.grid_rows;
        }
        if (state.grid_cols.has_value() && *state.grid_cols > 0) {
            payload["grid_cols"] = *state.grid_cols;
        }
    }

    JsonObject body;
    body["kind"] = "stitch";
    body["payload"] = JsonValue(std::move(payload));
    return JsonValue(std::move(body));
}

}  // namespace rp::dashboard::stitch
