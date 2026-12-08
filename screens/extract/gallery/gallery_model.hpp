#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <cstdint>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

struct GalleryItem {
    std::string id;        // matches Stitch selectFramesByIds ("0", "1", or filename)
    int index{-1};
    std::string name;
    std::string path;
    std::string url;
    std::string thumb_url;
    std::optional<int64_t> t_ms;
    std::string mode;
    std::string kind;      // "image", "gif", "video"
    int64_t size_bytes{0};
    double mtime{0.0};
    std::string episode;

    std::string extension() const;
};

enum class GallerySortField {
    Name,
    Time,
    Date,
    Size,
    Extension,
};

struct GallerySelectionState {
    std::set<std::string> selected_ids;
    std::string anchor_id;
    std::string focused_id;

    void apply_click(const std::vector<GalleryItem>& visible,
                     size_t clicked_index,
                     bool ctrl_held,
                     bool shift_held);
    void select_all(const std::vector<GalleryItem>& visible);
    void clear();
    void invert(const std::vector<GalleryItem>& visible);
    void apply_marquee(const std::vector<GalleryItem>& visible,
                       const std::vector<size_t>& hit_indices,
                       bool additive);
    std::optional<size_t> move_focus(const std::vector<GalleryItem>& visible,
                                     int delta,
                                     bool extend_selection);
    std::vector<GalleryItem> selected_items(const std::vector<GalleryItem>& all) const;
};

struct RenameResult {
    bool ok{false};
    std::string new_path;
    std::string error;
};

struct CopyToFolderResult {
    std::vector<std::string> copied_paths;
    std::vector<std::pair<std::string, std::string>> failed;  // (source_path, reason)
    std::string error;                                        // top-level validation error
};

struct DeleteSummary {
    std::vector<std::string> moved;
    std::vector<std::pair<std::string, std::string>> skipped;
    std::string trash_dir;
    bool partial_failure{false};
    std::string message;
};

struct LightboxState {
    size_t current_index{0};
    size_t total_count{0};
    double zoom{1.0};      // 0.1 .. 16.0
    bool fit_to_view{true};
    int rotation_deg{0};   // 0, 90, 180, 270
    bool fullscreen{false};

    void open(size_t index, size_t count);
    void next();
    void prev();
    void zoom_in();
    void zoom_out();
    void zoom_1_to_1();
    void zoom_fit();
    void rotate_cw();
    void rotate_ccw();
    void toggle_fullscreen();
};

// Natural comparison (e.g., frame_2.png < frame_10.png).
int natural_compare(const std::string& a, const std::string& b);

// Parses `/extract/runs/{id}/frames` or `/extract/outputs?dir=...` JSON into GalleryItems.
std::vector<GalleryItem> parse_run_frames_response(const json_util::JsonValue& v);
std::vector<GalleryItem> parse_outputs_response(const json_util::JsonValue& v);

// Operator search: supports `-exclude`, `"quoted phrase"`, `a|b` OR, case-insensitive.
bool matches_gallery_query(const GalleryItem& item, const std::string& query);
std::vector<GalleryItem> filter_and_sort_gallery(const std::vector<GalleryItem>& items,
                                                 const std::string& query,
                                                 GallerySortField sort_field,
                                                 bool ascending);

// Local native file operations (parity rows 97, 98, 100):
// 1. Safe in-place rename (F2): stays in same directory, rejects '/', '\\', '..', empty, or existing target.
RenameResult rename_frame_file(const std::string& current_path, const std::string& new_filename);

// 2. Safe copy to folder (Ctrl+Shift+C): validates forbidden roots, never overwrites (appends _1, _2...).
CopyToFolderResult copy_frames_to_folder(const std::vector<std::string>& source_paths,
                                         const std::string& dest_dir);

// 3. Export selected paths to .txt or .csv (Ctrl+E).
bool export_paths_list(const std::vector<GalleryItem>& items,
                       const std::string& out_file,
                       bool as_csv,
                       std::string* error = nullptr);

// 4. Delete to trash payload (`POST /extract/delete`) + response parser with partial-failure reporting.
json_util::JsonValue build_delete_payload(const std::vector<std::string>& paths);
DeleteSummary parse_delete_response(const json_util::JsonValue& response);

// 5. Stitch handoff parameter (`<run-id>:<indices>` or comma-separated paths).
std::string build_stitch_inputs_param(const std::string& run_id,
                                      const std::vector<GalleryItem>& selected);

}  // namespace rp::dashboard::extract
