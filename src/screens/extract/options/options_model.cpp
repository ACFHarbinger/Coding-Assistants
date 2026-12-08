#include "options_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <filesystem>

namespace rp::dashboard::extract {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string trim(const std::string& s) {
    size_t b = 0;
    while (b < s.size() && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
    size_t e = s.size();
    while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
    return s.substr(b, e - b);
}

std::string normalize_slashes(std::string s) {
    for (char& c : s) {
        if (c == '\\') c = '/';
    }
    return s;
}

bool contains_shell_var(const std::string& s) {
    for (size_t i = 0; i + 1 < s.size(); ++i) {
        if (s[i] == '$') {
            char next = s[i + 1];
            if (std::isalpha(static_cast<unsigned char>(next)) || next == '_' || next == '{') {
                return true;
            }
        }
    }
    return false;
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

}  // namespace

std::string to_string(ExtractMode mode) {
    switch (mode) {
        case ExtractMode::V0: return "v0";
        case ExtractMode::Interval: return "interval";
        case ExtractMode::MpDecimate: return "mpdecimate";
        case ExtractMode::Scene: return "scene";
    }
    return "v0";
}

std::optional<ExtractMode> parse_extract_mode(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "v0") return ExtractMode::V0;
    if (low == "interval") return ExtractMode::Interval;
    if (low == "mpdecimate") return ExtractMode::MpDecimate;
    if (low == "scene") return ExtractMode::Scene;
    return std::nullopt;
}

std::string to_string(ExtractSize size) {
    switch (size) {
        case ExtractSize::Native: return "native";
        case ExtractSize::Player: return "player";
        case ExtractSize::P480: return "480p";
        case ExtractSize::P720: return "720p";
        case ExtractSize::P1080: return "1080p";
        case ExtractSize::P1440: return "1440p";
        case ExtractSize::K4: return "4k";
    }
    return "native";
}

std::optional<ExtractSize> parse_extract_size(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "native") return ExtractSize::Native;
    if (low == "player") return ExtractSize::Player;
    if (low == "480p") return ExtractSize::P480;
    if (low == "720p") return ExtractSize::P720;
    if (low == "1080p") return ExtractSize::P1080;
    if (low == "1440p") return ExtractSize::P1440;
    if (low == "4k") return ExtractSize::K4;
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

double sanitize_scene_threshold(double raw) {
    constexpr double kAllowed[] = {0.1, 0.2, 0.4, 0.6};
    if (!std::isfinite(raw)) return 0.4;
    double best = 0.4;
    double best_diff = 1e9;
    for (double cand : kAllowed) {
        double diff = std::abs(raw - cand);
        if (diff < best_diff) {
            best_diff = diff;
            best = cand;
        }
    }
    return best;
}

int sanitize_bit_depth(int raw) {
    return raw == 16 ? 16 : 8;
}

int clamp_export_fps(int requested_fps, const ExtractSettings& settings) {
    int cap = std::clamp(settings.fps_clamp, 1, 60);
    return std::clamp(requested_fps, 1, cap);
}

void ExtractSettings::sanitize() {
    seek_step_ms = std::clamp(seek_step_ms, 100, 600000);
    gif_colors = std::clamp(gif_colors, 16, 256);
    fps_clamp = std::clamp(fps_clamp, 1, 120);
    threads = std::clamp(threads, 0, 64);
    thumb_size = std::clamp(thumb_size, 64, 512);
    recents_limit = std::clamp(recents_limit, 1, 100);
    default_out_dir = trim(default_out_dir);
}

json_util::JsonValue ExtractSettings::to_json() const {
    ExtractSettings copy = *this;
    copy.sanitize();
    json_util::JsonObject obj;
    obj["seek_step_ms"] = copy.seek_step_ms;
    obj["gif_colors"] = copy.gif_colors;
    obj["fps_clamp"] = copy.fps_clamp;
    obj["threads"] = copy.threads;
    obj["thumb_size"] = copy.thumb_size;
    obj["recents_limit"] = copy.recents_limit;
    obj["default_out_dir"] = copy.default_out_dir;
    return json_util::JsonValue(std::move(obj));
}

ExtractSettings ExtractSettings::from_json(const json_util::JsonValue& v) {
    ExtractSettings s;
    if (const auto* f = v.find("seek_step_ms")) s.seek_step_ms = static_cast<int>(f->as_int(s.seek_step_ms));
    if (const auto* f = v.find("gif_colors")) s.gif_colors = static_cast<int>(f->as_int(s.gif_colors));
    if (const auto* f = v.find("fps_clamp")) s.fps_clamp = static_cast<int>(f->as_int(s.fps_clamp));
    if (const auto* f = v.find("threads")) s.threads = static_cast<int>(f->as_int(s.threads));
    if (const auto* f = v.find("thumb_size")) s.thumb_size = static_cast<int>(f->as_int(s.thumb_size));
    if (const auto* f = v.find("recents_limit")) s.recents_limit = static_cast<int>(f->as_int(s.recents_limit));
    if (const auto* f = v.find("default_out_dir")) s.default_out_dir = f->as_string();
    s.sanitize();
    return s;
}

json_util::JsonValue ExtractOptionsState::to_json() const {
    json_util::JsonObject obj;
    obj["source"] = source;
    obj["source_is_folder"] = source_is_folder;
    if (range.has_value() && range->valid()) {
        json_util::JsonObject r;
        r["start_ms"] = range->start_ms;
        r["end_ms"] = range->end_ms;
        obj["range"] = json_util::JsonValue(std::move(r));
    } else {
        obj["range"] = nullptr;
    }
    json_util::JsonArray cuts;
    for (const auto& seg : cuts_ms) {
        if (!seg.valid()) continue;
        json_util::JsonArray pair;
        pair.emplace_back(seg.start_ms);
        pair.emplace_back(seg.end_ms);
        cuts.emplace_back(std::move(pair));
    }
    obj["cuts_ms"] = json_util::JsonValue(std::move(cuts));
    obj["mode"] = to_string(mode);
    obj["interval"] = std::clamp(interval, 1, 1000);
    obj["scene_threshold"] = sanitize_scene_threshold(scene_threshold);
    obj["size"] = to_string(size);
    obj["vertical"] = vertical;
    obj["bit_depth"] = sanitize_bit_depth(bit_depth);
    if (max_frames.has_value() && *max_frames > 0) {
        obj["max_frames"] = *max_frames;
    } else {
        obj["max_frames"] = nullptr;
    }
    obj["content_tier"] = to_string(content_tier);
    obj["catalog"] = catalog;
    obj["gif_fps"] = std::clamp(gif_fps, 1, 60);
    obj["export_speed"] = std::clamp(export_speed, 0.25, 4.0);
    obj["keep_audio"] = keep_audio;
    obj["out_dir"] = out_dir;
    return json_util::JsonValue(std::move(obj));
}

ExtractOptionsState ExtractOptionsState::from_json(const json_util::JsonValue& v) {
    ExtractOptionsState s;
    if (const auto* f = v.find("source")) s.source = f->as_string();
    if (const auto* f = v.find("source_is_folder")) s.source_is_folder = f->as_bool(false);
    if (const auto* r = v.find("range")) {
        if (r->is_object()) {
            const auto* a = r->find("start_ms");
            const auto* b = r->find("end_ms");
            if (a && b) {
                TimeRangeMs tr{a->as_int(0), b->as_int(0)};
                if (tr.valid()) s.range = tr;
            }
        }
    }
    if (const auto* cuts = v.find("cuts_ms")) {
        if (const auto* arr = cuts->as_array()) {
            for (const auto& item : *arr) {
                if (const auto* pair = item.as_array(); pair && pair->size() == 2) {
                    CutSegmentMs seg{(*pair)[0].as_int(0), (*pair)[1].as_int(0)};
                    if (seg.valid()) s.cuts_ms.push_back(seg);
                }
            }
        }
    }
    if (const auto* f = v.find("mode")) {
        if (auto parsed = parse_extract_mode(f->as_string())) s.mode = *parsed;
    }
    if (const auto* f = v.find("interval")) s.interval = std::clamp(static_cast<int>(f->as_int(1)), 1, 1000);
    if (const auto* f = v.find("scene_threshold")) s.scene_threshold = sanitize_scene_threshold(f->as_double(0.4));
    if (const auto* f = v.find("size")) {
        if (auto parsed = parse_extract_size(f->as_string())) s.size = *parsed;
    }
    if (const auto* f = v.find("vertical")) s.vertical = f->as_bool(false);
    if (const auto* f = v.find("bit_depth")) s.bit_depth = sanitize_bit_depth(static_cast<int>(f->as_int(8)));
    if (const auto* f = v.find("max_frames"); f && !f->is_null()) {
        int mf = static_cast<int>(f->as_int(0));
        if (mf > 0) s.max_frames = mf;
    }
    if (const auto* f = v.find("content_tier")) {
        if (auto parsed = parse_content_tier(f->as_string())) s.content_tier = *parsed;
    }
    if (const auto* f = v.find("catalog")) s.catalog = f->as_bool(true);
    if (const auto* f = v.find("gif_fps")) s.gif_fps = std::clamp(static_cast<int>(f->as_int(15)), 1, 60);
    if (const auto* f = v.find("export_speed")) s.export_speed = std::clamp(f->as_double(1.0), 0.25, 4.0);
    if (const auto* f = v.find("keep_audio")) s.keep_audio = f->as_bool(true);
    if (const auto* f = v.find("out_dir")) s.out_dir = f->as_string();
    return s;
}

void apply_settings_to_options(ExtractOptionsState& options, const ExtractSettings& settings) {
    ExtractSettings clean = settings;
    clean.sanitize();
    options.gif_fps = clamp_export_fps(options.gif_fps, clean);
    if (trim(options.out_dir).empty() && !clean.default_out_dir.empty()) {
        options.out_dir = clean.default_out_dir;
    }
}

std::string validate_extract_output_dir(const std::string& out_dir, const std::string& source_path) {
    const std::string trimmed = trim(out_dir);
    if (trimmed.empty()) return "";

    if (contains_shell_var(trimmed)) {
        return "Use a real folder path (or leave blank for the backend default $ROGUE_PLAY_DATA/extract) — shell $VAR strings are not expanded.";
    }

    const std::string norm = normalize_slashes(trimmed);
    const std::string lower = to_lower(norm);

    if (path_has_segment(lower, "..")) {
        return "Output folder cannot contain '..' path segments.";
    }
    if (lower.find("/downloads/data") != std::string::npos ||
        lower.rfind("~/downloads/data", 0) == 0 ||
        lower == "downloads/data" ||
        lower.rfind("downloads/data/", 0) == 0) {
        return "Output folder cannot be under ~/Downloads/Data (use $ROGUE_PLAY_DATA or another folder).";
    }
    if (lower.find("rogue-play-datasets") != std::string::npos) {
        return "Output folder cannot be under Rogue-Play-Datasets (read-only dataset root).";
    }
    if (path_has_segment(lower, "game")) {
        return "Dashboard extract outputs must not be written into game/.";
    }

    const std::string src_trim = trim(source_path);
    if (!src_trim.empty()) {
        std::error_code ec1;
        std::error_code ec2;
        const auto out_p = std::filesystem::weakly_canonical(std::filesystem::path(trimmed), ec1);
        const auto src_p = std::filesystem::weakly_canonical(std::filesystem::path(src_trim), ec2);
        if (!ec1 && !ec2) {
            const std::string out_s = out_p.generic_string();
            const std::string src_s = src_p.generic_string();
            if (out_s == src_s ||
                (out_s.size() > src_s.size() && out_s.compare(0, src_s.size(), src_s) == 0 && out_s[src_s.size()] == '/')) {
                return "Output folder may not be inside the source (sources are read-only).";
            }
            if (src_s.size() > out_s.size() && src_s.compare(0, out_s.size(), out_s) == 0 && src_s[out_s.size()] == '/') {
                return "Output folder may not contain the source (sources are read-only).";
            }
        }
    }

    return "";
}

std::string describe_active_mode(const ExtractOptionsState& options) {
    const int iv = std::clamp(options.interval, 1, 1000);
    const std::string every = iv > 1 ? (" · every " + std::to_string(iv) + " frames") : "";
    switch (options.mode) {
        case ExtractMode::V0:
            return "Extractor v0 (SBD + hold dedup)";
        case ExtractMode::Interval:
            return "Frame Interval (every " + std::to_string(iv) + (iv == 1 ? " frame)" : " frames)");
        case ExtractMode::MpDecimate:
            return "Smart Extract — mpdecimate (De-duplicate)" + every;
        case ExtractMode::Scene: {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%.1f", sanitize_scene_threshold(options.scene_threshold));
            return std::string("Smart Extract — scene threshold ") + buf + every;
        }
    }
    return "Extractor v0 (SBD + hold dedup)";
}

std::string format_time_ms(int64_t ms) {
    const int64_t clamped = ms < 0 ? 0 : ms;
    const int64_t total_sec = clamped / 1000;
    const int64_t mins = total_sec / 60;
    const int64_t secs = total_sec % 60;
    const int64_t rem_ms = clamped % 1000;
    char buf[64];
    if (rem_ms > 0) {
        std::snprintf(buf, sizeof(buf), "%02lld:%02lld.%03lld",
                      static_cast<long long>(mins),
                      static_cast<long long>(secs),
                      static_cast<long long>(rem_ms));
    } else {
        std::snprintf(buf, sizeof(buf), "%02lld:%02lld",
                      static_cast<long long>(mins),
                      static_cast<long long>(secs));
    }
    return buf;
}

std::string stem_from_path(const std::string& raw_path) {
    std::string clean = trim(normalize_slashes(raw_path));
    while (!clean.empty() && clean.back() == '/') clean.pop_back();
    if (clean.empty()) return "clip";
    const size_t slash = clean.find_last_of('/');
    std::string base = (slash == std::string::npos) ? clean : clean.substr(slash + 1);
    const size_t dot = base.find_last_of('.');
    if (dot != std::string::npos && dot > 0) {
        base = base.substr(0, dot);
    }
    std::string out;
    out.reserve(base.size());
    bool last_under = false;
    for (unsigned char c : base) {
        if (std::isalnum(c) || c == '.' || c == '_' || c == '-') {
            out.push_back(static_cast<char>(c));
            last_under = false;
        } else if (!last_under) {
            out.push_back('_');
            last_under = true;
        }
    }
    return out.empty() ? "clip" : out;
}

}  // namespace rp::dashboard::extract
