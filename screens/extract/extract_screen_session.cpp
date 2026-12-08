#include "extract_screen_session.hpp"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <set>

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

}  // namespace

bool is_supported_video_extension(const std::string& path) {
    static const std::set<std::string> kExts = {
        ".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v",
        ".ts",  ".mts", ".m2ts", ".flv", ".ogv", ".mpg",
        ".mpeg", ".wmv",
    };
    const std::string clean = trim(path);
    const size_t dot = clean.find_last_of('.');
    const size_t slash = clean.find_last_of("/\\");
    if (dot == std::string::npos || (slash != std::string::npos && dot < slash)) return false;
    return kExts.count(to_lower(clean.substr(dot))) > 0;
}

DroppedMediaClassification classify_dropped_paths(const std::vector<std::string>& paths) {
    DroppedMediaClassification out;
    std::set<std::string> seen;
    namespace fs = std::filesystem;

    for (const auto& raw : paths) {
        std::string p = trim(raw);
        if (p.empty()) continue;
        const bool trailing_slash = (p.back() == '/' || p.back() == '\\');
        while (p.size() > 1 && (p.back() == '/' || p.back() == '\\')) p.pop_back();
        if (!seen.insert(p).second) continue;

        std::error_code ec;
        const bool is_dir = trailing_slash || (fs::exists(fs::path(p), ec) && !ec && fs::is_directory(fs::path(p), ec));
        if (is_dir) {
            out.folders.push_back(p);
        } else if (is_supported_video_extension(p)) {
            out.video_files.push_back(p);
        } else {
            out.ignored.push_back(p);
        }
    }
    return out;
}

void ExtractScreenSession::sanitize() {
    settings.sanitize();
    top_tab_index = std::clamp(top_tab_index, 0, 1);
    right_tab_index = std::clamp(right_tab_index, 0, 4);
    splitter_ratio = std::clamp(splitter_ratio, 0.25, 0.80);
    gallery_splitter_ratio = std::clamp(gallery_splitter_ratio, 0.15, 0.65);
    if (active_position_ms < 0) active_position_ms = 0;
    if (active_duration_ms < 0) active_duration_ms = 0;
}

json_util::JsonValue ExtractScreenSession::to_json() const {
    ExtractScreenSession clean = *this;
    clean.sanitize();

    json_util::JsonObject obj;
    obj["schema"] = "rp-extract-screen-session@1";
    obj["active_video_path"] = clean.active_video_path;
    obj["active_video_is_folder"] = clean.active_video_is_folder;
    obj["active_position_ms"] = clean.active_position_ms;
    obj["active_duration_ms"] = clean.active_duration_ms;
    obj["player_session_json"] = clean.player_session_json;
    obj["options"] = clean.options.to_json();
    obj["settings"] = clean.settings.to_json();
    obj["queue_state_json"] = clean.queue_state_json;
    obj["recents_json"] = clean.recents_json;
    obj["image_cutter_json"] = clean.image_cutter_json;
    obj["active_run_id"] = clean.active_run_id;
    obj["top_tab_index"] = clean.top_tab_index;
    obj["right_tab_index"] = clean.right_tab_index;
    obj["splitter_ratio"] = clean.splitter_ratio;
    obj["gallery_splitter_ratio"] = clean.gallery_splitter_ratio;
    return json_util::JsonValue(std::move(obj));
}

ExtractScreenSession ExtractScreenSession::from_json(const json_util::JsonValue& v) {
    ExtractScreenSession s;
    if (const auto* f = v.find("active_video_path")) s.active_video_path = f->as_string();
    if (const auto* f = v.find("active_video_is_folder")) s.active_video_is_folder = f->as_bool(false);
    if (const auto* f = v.find("active_position_ms")) s.active_position_ms = f->as_int(0);
    if (const auto* f = v.find("active_duration_ms")) s.active_duration_ms = f->as_int(0);
    if (const auto* f = v.find("player_session_json")) s.player_session_json = f->as_string();
    if (const auto* f = v.find("options"); f && f->is_object()) s.options = ExtractOptionsState::from_json(*f);
    if (const auto* f = v.find("settings"); f && f->is_object()) s.settings = ExtractSettings::from_json(*f);
    if (const auto* f = v.find("queue_state_json"); f && f->is_object()) s.queue_state_json = *f;
    if (const auto* f = v.find("recents_json"); f && f->is_object()) s.recents_json = *f;
    if (const auto* f = v.find("image_cutter_json"); f && f->is_object()) s.image_cutter_json = *f;
    if (const auto* f = v.find("active_run_id")) s.active_run_id = f->as_string();
    if (const auto* f = v.find("top_tab_index")) s.top_tab_index = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("right_tab_index")) s.right_tab_index = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("splitter_ratio")) s.splitter_ratio = f->as_double(0.58);
    if (const auto* f = v.find("gallery_splitter_ratio")) {
        s.gallery_splitter_ratio = f->as_double(0.33);
    }
    s.sanitize();
    return s;
}

std::string ExtractScreenSession::serialize() const {
    return json_util::json_stringify(to_json(), false);
}

bool ExtractScreenSession::deserialize(const std::string& text, ExtractScreenSession& out) {
    json_util::JsonValue parsed;
    if (!json_util::json_parse(text, parsed) || !parsed.is_object()) return false;
    out = from_json(parsed);
    return true;
}

}  // namespace rp::dashboard::extract
