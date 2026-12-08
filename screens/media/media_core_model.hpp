#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::media {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;

enum class MediaKind {
    Video,
    Image,
    Model,
    Other,
};

struct MediaRootStatus {
    std::string id;       // clips | concepts | ui | models | art_models | outfits
    bool present{false};
};

struct MediaFileEntry {
    std::string root;
    std::string dir;
    std::string name;
    std::string rel_path;
    MediaKind kind{MediaKind::Other};
    int64_t size_bytes{0};
    int64_t mtime{0};
    bool has_record{false};
    bool reviewed{false};
    bool seen{false};
    std::string worktree;

    std::string scoped_key() const;
};

struct MediaDirListing {
    std::string root;
    std::string path;
    std::vector<std::string> dirs;
    std::vector<MediaFileEntry> files;
    bool truncated{false};
    std::string worktree;
};

struct MediaFileInfo {
    std::string root;
    std::string path;
    std::string kind;
    int64_t size_bytes{0};
    int64_t mtime{0};
    bool has_record{false};
    JsonValue record{nullptr};
};

struct MediaVerdict {
    std::string root;
    std::string path;
    std::string worktree;
    std::string verdict;  // keep | maybe | reject
    std::optional<int> score;
    std::string note;
    bool watched{false};
    std::string created;

    std::string scoped_key() const;
};

struct MediaSeenDirResult {
    int files{0};
    int folders{0};
    int marked{0};
};

// Root & path rules matching control/src/dashboard/review/media.py
std::vector<std::string> all_media_root_ids();
bool is_known_media_root(const std::string& root);
bool is_external_media_root(const std::string& root);
bool is_valid_media_segment(const std::string& seg);
std::optional<std::string> sanitize_media_path(const std::string& root, const std::string& rel);

MediaKind classify_media_extension(const std::string& filename_or_ext);
std::string to_string(MediaKind kind);
MediaKind parse_media_kind(const std::string& raw);
std::string media_item_key(const std::string& worktree, const std::string& rel_path);

// Route builders
std::string media_roots_url();
std::string media_list_url(const std::string& root,
                           const std::string& rel = "",
                           const std::string& worktree = "");
std::string media_file_url(const std::string& root,
                           const std::string& rel,
                           const std::string& worktree = "");
std::string media_info_url(const std::string& root,
                           const std::string& rel,
                           const std::string& worktree = "");
std::string media_unreviewed_url(const std::string& worktree = "");
std::string media_verdicts_url(const std::string& root = "");
std::string media_seen_path();
std::string media_seen_dir_path();
std::string media_verdict_path();

// Request payload builders + validation
bool is_valid_verdict_value(const std::string& verdict);
JsonValue build_media_seen_payload(const std::string& root,
                                   const std::string& rel,
                                   const std::string& worktree = "");
JsonValue build_media_seen_dir_payload(const std::string& root,
                                       const std::string& dir,
                                       bool recursive = true,
                                       const std::string& worktree = "");
JsonValue build_media_verdict_payload(const std::string& root,
                                      const std::string& rel,
                                      const std::string& verdict,
                                      const std::string& note = "",
                                      std::optional<int> score = std::nullopt,
                                      bool watched = false,
                                      const std::string& worktree = "");

// Response parsers
std::vector<MediaRootStatus> parse_media_roots(const JsonValue& v);
MediaDirListing parse_media_listing(const JsonValue& v);
MediaFileInfo parse_media_info(const JsonValue& v);
std::vector<MediaVerdict> parse_media_verdicts(const JsonValue& v);
std::map<std::string, int> parse_media_unreviewed(const JsonValue& v);
MediaSeenDirResult parse_media_seen_dir(const JsonValue& v);

// "Showing 2 of 5 files". The noun is used as given (always plural).
std::string format_showing_count(std::size_t shown, std::size_t total, const std::string& noun);

// Sentence for an empty file list. Empty string when the folder has files and
// the filter is not hiding them.
std::string media_empty_sentence(std::size_t total_files, bool filter_active);

// "concepts / dir" (or "concepts /" at a root). elide_media_path keeps the root
// and the leaf segment when the joined path is longer than max_chars.
std::string media_path_label(const std::string& root, const std::string& dir);
std::string elide_media_path(const std::string& root, const std::string& dir, std::size_t max_chars);

// Filtering helper
std::vector<MediaFileEntry> filter_media_files(const std::vector<MediaFileEntry>& files,
                                               std::optional<MediaKind> kind_filter,
                                               bool unreviewed_only,
                                               const std::string& query);

}  // namespace rp::dashboard::media
