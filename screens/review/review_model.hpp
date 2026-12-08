// Qt-free C++17 core for the native dashboard Review screen (#219).
// Ports the decision logic of dashboard/src/screens/Review.tsx (main revision:
// media/seen/dir mark-all-read, right-click folder menus, include-subfolders
// expansion) so it is unit-testable without Qt6. The Qt widgets layer
// (review_screen.cpp) drives this model over the existing control-server routes.
#pragma once

#include "dashboard/core/json/json.hpp"

#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::review {

using rp::dashboard::json::JsonValue;
using rp::dashboard::json::json_parse;
using rp::dashboard::json::json_stringify;

// ---------------------------------------------------------------------------
// Libraries and kinds

enum class Library {
  Packs,      // read-only blind pack browser (game/build/art_samples)
  Concepts,   // game/art/concepts
  Ui,         // game/art/ui
  Clips,      // temp/renders/clips
  Models,     // temp/renders/models
  ArtModels,  // game/art/models
  Outfits,    // external, shared across worktrees
};

// Display order matches the web Review screen's LIBRARIES row.
const std::vector<Library>& all_libraries();
std::string library_id(Library lib);            // "concepts", ...
std::optional<Library> parse_library(const std::string& id);
std::string library_label(Library lib);         // "Stills (game/art/concepts)", ...
bool is_shared_root(Library lib);               // true for Outfits
bool is_pack_root(Library lib);                 // true for Packs

enum class Kind { Video, Image, Model };
Kind kind_from_name(const std::string& name);
std::string kind_string(Kind kind);             // "video" | "image" | "model"

enum class TypeFilter { All, Image, Video, Model };
std::optional<TypeFilter> parse_type_filter(const std::string& id);
std::string type_filter_label(TypeFilter filter);
// Where the web type tabs jump when the current library cannot hold the kind.
Library default_library_for_type(TypeFilter kind, Library current);

// Verdict filter for the grid (#240): All / Keep / Maybe / Reject / Unrated.
enum class VerdictFilter { All, Keep, Maybe, Reject, Unrated };
std::optional<VerdictFilter> parse_verdict_filter(const std::string& id);
std::string verdict_filter_label(VerdictFilter filter);
std::string verdict_filter_id(VerdictFilter filter);  // "all" | "keep" | "maybe" | "reject" | "unrated"

// ---------------------------------------------------------------------------
// Server payload structs (routes: /media/list, /gallery, /media/verdicts, ...)

struct MediaFile {
  std::string name;
  Kind kind = Kind::Image;
  long long size = 0;
  long long mtime = 0;
  bool has_record = false;
  std::optional<std::string> worktree;
  bool reviewed = false;
  bool seen = false;
};

struct MediaListing {
  std::string root;
  std::string path;
  std::vector<std::string> dirs;
  std::vector<MediaFile> files;
  bool truncated = false;
};

struct PackImage {
  std::string name;
  std::optional<std::string> worktree;
};

struct PackListing {
  std::string path;
  std::vector<std::string> dirs;
  std::vector<PackImage> images;
  bool truncated = false;
};

// Merge per-worktree listings the way the web screen does: dirs deduped in
// first-seen order, files concatenated, truncated OR-ed.
MediaListing merge_listings(const std::vector<MediaListing>& listings);

struct Verdict {
  std::string verdict;  // "keep" | "maybe" | "reject"
  std::string note;
  bool watched_all = false;
  long long ts = 0;
  bool has_score = false;
  int score = 0;  // 0..4, valid only when has_score
};

// Keyed lookup matching the web screen: "tree::path" when a worktree is set,
// falling back to the bare path.
std::string verdict_key(const std::string& path, const std::optional<std::string>& worktree);
using VerdictIndex = std::map<std::string, Verdict>;
// Accepts both payload shapes the server may send: {"verdicts": [...]} array or
// a bare object map of path -> verdict.
VerdictIndex index_verdicts(const JsonValue& payload);

struct MetaBadge {
  std::string name;
  std::string path;
  std::optional<std::string> worktree;
  std::string tier;
  std::string tier_source;
  bool school_flag = false;
  std::vector<std::string> warnings;
  std::vector<std::string> manual_fields;
};
std::string badge_key(const std::string& rel, const std::optional<std::string>& worktree);
std::map<std::string, MetaBadge> index_meta_badges(const JsonValue& payload);

struct UnreviewedCount {
  long long total = 0;
  std::map<std::string, long long> by_root;
};

// ---------------------------------------------------------------------------
// Grid items and filtering

struct GridItem {
  Library library = Library::Concepts;
  std::string name;
  Kind kind = Kind::Image;
  std::optional<std::string> worktree;
  std::optional<long long> size;
  long long mtime = 0;  // source file mtime from the listing (0 = unknown)
  bool has_record = false;
  bool reviewed = false;
  bool seen = false;
  std::string rel;  // path inside the library (set by the widget)
};

std::string item_key(const GridItem& item);
std::string item_rel(const GridItem& item, const std::string& dir);

bool is_reviewed(const GridItem& item, const VerdictIndex& verdicts);
std::string seen_key_of(const GridItem& item);
bool is_seen(const GridItem& item);
bool is_new_item(const GridItem& item, const VerdictIndex& verdicts);  // "New" badge
// The stored verdict for an item, or nullptr (never for packs: reviewed).
const Verdict* verdict_of(const GridItem& item, const VerdictIndex& verdicts);

struct LinkedPath {
  Library library = Library::Concepts;
  std::string rel;
  std::string name;
  std::string dir;
};
// Port of parseLinkedPath: strips leading slashes, detects the library prefix,
// falls back to `fallback` (packs links open as concepts, like the web).
LinkedPath parse_linked_path(std::string raw, Library fallback);

struct ItemFilter {
  TypeFilter type = TypeFilter::All;
  std::string query;                 // substring, case-insensitive
  bool unreviewed_only = false;
  std::vector<LinkedPath> linked;    // empty = no linked filter
  VerdictFilter verdict = VerdictFilter::All;
  std::string tag_query;             // substring over the item's meta text (#240)
};

bool is_linked_item(const GridItem& item, const std::vector<LinkedPath>& linked);
// Per-item meta text keyed like badge_key(rel, worktree): the list fields and
// note/series strings flattened to lowercase-agnostic tokens for the tag filter.
using ItemMetaText = std::map<std::string, std::vector<std::string>>;
std::vector<GridItem> filter_items(const std::vector<GridItem>& items, const ItemFilter& filter,
                                   const VerdictIndex& verdicts);
// Overload with the meta text index for the tag filter.
std::vector<GridItem> filter_items(const std::vector<GridItem>& items, const ItemFilter& filter,
                                   const VerdictIndex& verdicts, const ItemMetaText& meta_text);

// ---------------------------------------------------------------------------
// Folder tree, breadcrumbs and subfolder expansion

std::vector<std::string> breadcrumbs(const std::string& dir);  // "" -> {}
std::string parent_dir(const std::string& dir);                // "a/b" -> "a", "a" -> ""
std::string join_dir(const std::string& dir, const std::string& name);
// Server parity: drop empty, "." and ".." segments.
std::string sanitize_dir(const std::string& raw);

// "Include subfolders" BFS policy (web: walk at most 4 levels / 500 files,
// prefix expanded files as "sub/file", cap marks the list truncated).
constexpr int kExpandMaxDepth = 4;
constexpr int kExpandMaxFiles = 500;
bool should_auto_expand(bool include_subfolders, std::size_t own_file_count, std::size_t subfolder_count);
// Prefix one fetched sub-listing's files with their path below the base dir.
std::vector<MediaFile> prefix_subfolder_files(const std::vector<MediaFile>& sub_files,
                                              const std::string& sub_rel);
bool expansion_cap_reached(std::size_t file_count);

// ---------------------------------------------------------------------------
// Mark read / mark all read

struct MarkDirResult {
  std::string root;
  std::string dir;
  long long folders = 0;
  long long files = 0;
  long long marked = 0;
};
// "Marked 3 new of 12 files as read in 2 folders" (folders clause only when recursive).
std::string format_mark_notice(const MarkDirResult& result, bool recursive);

// ---------------------------------------------------------------------------
// URL and request-body builders (loopback control server)

std::string url_encode(const std::string& raw);

std::string gallery_url(const std::string& dir, const std::optional<std::string>& worktree);
std::string media_list_url(Library root, const std::string& dir, const std::optional<std::string>& worktree);
std::string media_verdicts_url(Library root, const std::string& dir, const std::optional<std::string>& worktree);
std::string media_meta_list_url(Library root, const std::string& dir, const std::optional<std::string>& worktree);
std::string media_unreviewed_url(const std::optional<std::string>& worktree);
std::string media_info_url(Library root, const std::string& rel, const std::optional<std::string>& worktree);
// Binary payloads (thumbnails/viewer).
std::string media_file_url(Library root, const std::string& rel, const std::optional<std::string>& worktree);
std::string gallery_image_url(const std::string& rel, const std::optional<std::string>& worktree, long long version);

std::string seen_request_json(Library root, const std::string& rel, const std::optional<std::string>& worktree);
std::string seen_dir_request_json(Library root, const std::string& dir, const std::optional<std::string>& worktree,
                                  bool recursive);
std::string verdict_request_json(Library root, const std::string& rel, const std::string& verdict, const std::string& note,
                                 bool watched_all, const std::optional<std::string>& worktree,
                                 const std::optional<int>& score);

// ---------------------------------------------------------------------------
// Deep links (#/review?library=...&type=...&dir=...&paths=...&worktrees=...&unreviewed=1)

struct ReviewNav {
  std::string route;
  std::optional<Library> library;
  std::optional<TypeFilter> type;
  std::string dir;  // sanitized; empty = none
  std::vector<std::string> paths;
  std::vector<std::string> worktrees;
  bool unreviewed_only = false;
  bool has_any_param = false;
};
// Accepts "#/review?..." or bare query text; unknown libraries/types are dropped.
ReviewNav parse_review_nav(const std::string& hash);

// ---------------------------------------------------------------------------
// Keyboard review flow (arrows navigate the open item, Esc closes, zoom keys)

enum class ReviewAction { Prev, Next, Close, ToggleZoom, ZoomIn, ZoomOut, ZoomFit, Keep, Maybe, Reject };
// `key_text` is the Qt key name produced by the widget layer; `item_open`
// gates navigation and the verdict keys (k/m/r keep, maybe, reject).
std::optional<ReviewAction> review_action_for_key(const std::string& key_text, bool item_open);

// 1-based index of `key` in `items`, or 0 when nothing is selected / the key is absent.
int review_selection_index(const std::vector<GridItem>& items, const std::string& key);
// "3 of 12". Index 0 (nothing selected) reads "0 of N"; an empty set is "0 of 0".
std::string format_review_position(int index_1based, int total);
// One line for the keys review_action_for_key and the widget already handle.
// F5 reloads; it is not a verdict. No verdict keys beyond K/M/R.
std::string review_keyboard_hint();

// ---------------------------------------------------------------------------
// Thumbnail pipeline (#240): off-UI-thread generation with a disk cache.
// Pure helpers here; the Qt worker lives in review_thumb_provider.{hpp,cpp}.

// FNV-1a 64-bit hash as 16 hex chars (stable cache-key hash, not crypto).
std::string fnv1a64_hex(const std::string& raw);
// Cache identity: root + rel + source mtime + pixel size. The mtime makes
// regenerated sources produce a fresh entry instead of a stale hit.
std::string thumb_cache_key(const std::string& root, const std::string& rel, long long mtime, int px);
std::string thumb_cache_filename(const std::string& key);  // "<hex>.png"

// Local root resolution mirroring control/src/dashboard/review/media.py: env overrides
// (ROGUE_PLAY_MEDIA_*, ROGUE_PLAY_PACKS) win, then repo-relative defaults,
// then the external outfits path under $HOME. Ids with no resolution map to
// "" (the Qt layer falls back to HTTP for those).
std::map<std::string, std::string> resolve_media_roots(const std::string& repo_root,
                                                       const std::map<std::string, std::string>& env);

// Tag-filter index from the append-only meta log (control/src/dashboard/review/meta.py
// writes {root,path,worktree,overrides} rows; the newest row per item wins).
// Each line is one raw JSONL row; unparseable lines are skipped. The returned
// map is keyed by badge_key(path, worktree) with the override's list fields
// plus series/note tokens.
ItemMetaText index_meta_text_lines(const std::vector<std::string>& lines);

// ---------------------------------------------------------------------------
// Blind compare ("Compare with" + Play both / step both, Review.tsx ClipPlayer)

// Playback speeds the web clip player offers.
const std::vector<double>& clip_speeds();  // {0.1, 0.25, 0.5, 1, 2}
// Port of frameRate(): fps from the take record in (0, 120], default 16.
double frame_rate_from_record(const JsonValue& record);
// Port of nextSharedTime: advance `delta_frames` at `fps`, clamped to
// [0, duration] (duration <= 0 means "no duration yet", clamp to 0).
double next_shared_time(double current_s, int delta_frames, double fps, double duration_s);

// The "Compare with" dropdown lists every video except the open item.
std::vector<GridItem> compare_candidates(const std::vector<GridItem>& items, const std::string& open_key);
std::optional<GridItem> compare_target(const std::vector<GridItem>& items, const std::string& key);

// Ports the web `sync` ref group: one slot per mounted clip player. The widget
// layer owns the actual mpv surfaces; this core only computes per-player
// targets so Play both / Step both stay aligned (same delta, same clamp).
class SyncedClipGroup {
 public:
  void clear();
  std::size_t add_player(double duration_s);
  void set_time(std::size_t index, double time_s);
  void set_duration(std::size_t index, double duration_s);
  double time_at(std::size_t index) const;
  std::size_t size() const { return players_.size(); }

  // syncPlay(): every player restarts from the beginning.
  std::vector<double> play_both_targets() const;
  // stepBoth(delta): pause each player and step it by the same frame delta,
  // clamped against its own duration.
  std::vector<double> step_both_targets(int delta_frames, double fps) const;

 private:
  struct Player {
    double time_s = 0.0;
    double duration_s = 0.0;
  };
  std::vector<Player> players_;
};

// ---------------------------------------------------------------------------
// Small display helpers

std::string size_text(long long bytes);        // "1.5 MB" | "42 kB"
std::optional<std::string> extract_seed(const std::string& name);  // seed_123 / seed-123
constexpr int kThumbMin = 60;
constexpr int kThumbMax = 700;
int clamp_thumb(int px);                        // to [kThumbMin, kThumbMax]
std::string thumbnail_caption(const GridItem& item, const VerdictIndex& verdicts);

// ---------------------------------------------------------------------------
// JSON -> structs

std::optional<MediaListing> media_listing_from_json(const std::string& body, std::string* error = nullptr);
std::optional<PackListing> pack_listing_from_json(const std::string& body, std::string* error = nullptr);
std::vector<std::pair<std::string, bool>> roots_from_json(const std::string& body);  // {id, present}
UnreviewedCount unreviewed_from_json(const std::string& body);
MarkDirResult mark_dir_result_from_json(const std::string& body);
// /media/info -> size + raw record (kept as JsonValue for the details view).
bool media_info_from_json(const std::string& body, long long& size, JsonValue& record);

}  // namespace rp::dashboard::review
