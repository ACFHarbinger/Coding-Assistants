#pragma once

#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"

#include <cstdint>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

struct DroppedMediaClassification {
    std::vector<std::string> video_files;
    std::vector<std::string> folders;
    std::vector<std::string> ignored;

    bool has_usable_media() const { return !video_files.empty() || !folders.empty(); }
};

// Classifies dropped local paths into supported video files, folders, or ignored entries.
// Extension check is case-insensitive; folders are checked via std::filesystem::is_directory
// unless `assume_folder_hint` or a trailing '/' is present.
bool is_supported_video_extension(const std::string& path);
DroppedMediaClassification classify_dropped_paths(const std::vector<std::string>& paths);

// Shared Qt-free session snapshot for the unified Extract screen (#223).
// Holds all state that MUST survive switching screens and restarting the app:
// selected video, player tabs/range/cuts JSON, options, settings, queue hold state,
// recents list, active run id, right-panel tab index, and splitter proportion.
struct ExtractScreenSession {
    std::string active_video_path;
    bool active_video_is_folder{false};
    int64_t active_position_ms{0};
    int64_t active_duration_ms{0};

    std::string player_session_json;  // opaque JSON from ExtractPlayerWidget::save_session_json()
    ExtractOptionsState options;
    ExtractSettings settings;
    json_util::JsonValue queue_state_json{json_util::JsonObject{}};
    json_util::JsonValue recents_json{json_util::JsonObject{}};
    json_util::JsonValue image_cutter_json{json_util::JsonObject{}};

    std::string active_run_id;
    int top_tab_index{0};             // 0=Video Extract, 1=Image Sheet
    int right_tab_index{0};           // 0=Options, 1=Export, 2=Queue, 3=Recents, 4=Gallery
    double splitter_ratio{0.58};      // left player share (0.25..0.80)
    double gallery_splitter_ratio{0.33};  // top available-media gallery share (0.15..0.65)

    void sanitize();
    json_util::JsonValue to_json() const;
    static ExtractScreenSession from_json(const json_util::JsonValue& v);
    std::string serialize() const;
    static bool deserialize(const std::string& text, ExtractScreenSession& out);
};

}  // namespace rp::dashboard::extract
