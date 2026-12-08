#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::gallery {

using rp::dashboard::json_util::JsonValue;

struct GalleryImageEntry {
    std::string name;
    std::string rel_path;
    std::string worktree;
};

struct GalleryDirListing {
    std::string path;
    std::vector<std::string> dirs;
    std::vector<GalleryImageEntry> images;
    bool truncated{false};
    std::string worktree;
};

struct Breadcrumb {
    std::string label;
    std::string path;
};

// Path validation matching control/src/dashboard/review/gallery.py (_PART + _HIDDEN={"PRIVATE","reviews"}).
bool is_hidden_gallery_segment(const std::string& seg);
bool is_valid_gallery_segment(const std::string& seg);
std::optional<std::string> sanitize_gallery_path(const std::string& rel);
std::string join_gallery_path(const std::string& base, const std::string& child);
std::string parent_gallery_path(const std::string& rel);
std::vector<Breadcrumb> gallery_breadcrumbs(const std::string& rel);

// "Showing 2 of 5 images". The noun is used as given (tasks-style, always plural).
std::string format_showing_count(std::size_t shown, std::size_t total, const std::string& noun);

// Sentence for an empty image list. Empty string when the pack has images and
// the filter is not hiding them.
std::string gallery_empty_sentence(std::size_t total_images, bool filter_active);

// Join breadcrumbs and, when longer than max_chars, keep the root and the leaf
// ("Packs / … / final_art") so a deep pack path stays readable.
std::string elide_breadcrumb_label(const std::vector<Breadcrumb>& crumbs, std::size_t max_chars);

// Route builders matching control/src/dashboard/review/gallery.py (/gallery, /gallery/image).
std::string gallery_list_url(const std::string& rel = "", const std::string& worktree = "");
std::string gallery_image_url(const std::string& rel, const std::string& worktree = "");

// Response parser + natural-order filter/sort.
GalleryDirListing parse_gallery_listing(const JsonValue& v);
std::vector<GalleryImageEntry> filter_and_sort_gallery(const std::vector<GalleryImageEntry>& images,
                                                       const std::string& query,
                                                       bool ascending = true);

// Stateful read-only pack gallery navigator.
class GalleryBrowserState {
  public:
    void apply_listing(const GalleryDirListing& listing);
    void set_query(const std::string& query);
    void set_ascending(bool asc);

    const std::string& current_path() const { return listing_.path; }
    const std::vector<std::string>& dirs() const { return listing_.dirs; }
    const std::vector<GalleryImageEntry>& visible_images() const { return visible_; }
    std::size_t image_total() const { return listing_.images.size(); }
    const std::string& query() const { return query_; }
    bool truncated() const { return listing_.truncated; }

    void open_index(size_t idx);
    void close_viewer();
    void next_image();
    void prev_image();
    std::optional<size_t> open_index() const { return open_idx_; }
    std::optional<GalleryImageEntry> current_image() const;

  private:
    void recompute_visible();

    GalleryDirListing listing_;
    std::vector<GalleryImageEntry> visible_;
    std::string query_;
    bool ascending_{true};
    std::optional<size_t> open_idx_;
};

}  // namespace rp::dashboard::gallery
