#pragma once

#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"

#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

enum class RecentRunKind {
    Extract,
    Snapshot,
    Gif,
    Mp4,
};

struct RecentEntry {
    std::string id;
    RecentRunKind kind{RecentRunKind::Extract};
    std::string saved_at;       // ISO or "YYYY-MM-DD HH:MM"
    int64_t snapshot_t_ms{0};   // used when kind == Snapshot
    int64_t video_duration_ms{0};
    ExtractOptionsState options;

    json_util::JsonValue to_json() const;
    static RecentEntry from_json(const json_util::JsonValue& v);
};

struct RecentPickResult {
    std::vector<RecentEntry> picked;
    size_t skipped_missing{0};
    std::string notice;
};

struct LoadedRecentConfig {
    ExtractOptionsState options;
    std::optional<int64_t> seek_to_ms;
};

// Formats `#N [YYYY-MM-DD HH:MM] <video> (<start> - <end>) [<MODE>]` (parity row 78).
std::string format_recent_label(size_t one_based_index, const RecentEntry& entry);
std::string to_string(RecentRunKind kind);
RecentRunKind parse_recent_kind(const std::string& raw);

class RecentsModel {
  public:
    const std::vector<RecentEntry>& entries() const { return entries_; }

    // Records a run (extract, snapshot, gif, or mp4), deduplicating identical recent entries
    // and capping the list at settings.recents_limit (1..100).
    RecentEntry& record(RecentRunKind kind,
                        const ExtractOptionsState& options,
                        const ExtractSettings& settings,
                        const std::string& saved_at,
                        int64_t snapshot_t_ms = 0,
                        int64_t video_duration_ms = 0);

    // Enforces updated settings.recents_limit immediately.
    void apply_limit(int recents_limit);

    bool remove(const std::string& id);
    void clear();

    std::optional<LoadedRecentConfig> load_config(const std::string& id) const;

    // Selects up to `count` most recent entries whose source exists on disk.
    // Skips entries with missing source video and formats "Skipped N (source video missing)".
    RecentPickResult pick_n_most_recent(
        size_t count,
        const std::function<bool(const std::string&)>& exists_fn = {}) const;

    // Same missing-source guard for a single entry.
    RecentPickResult pick_single(
        const std::string& id,
        const std::function<bool(const std::string&)>& exists_fn = {}) const;

    json_util::JsonValue save_json() const;
    void load_json(const json_util::JsonValue& v, int recents_limit = 20);

  private:
    std::vector<RecentEntry> entries_;
    uint64_t next_seq_{1};

    static bool default_exists(const std::string& path);
    static bool same_signature(const RecentEntry& a, const RecentEntry& b);
};

}  // namespace rp::dashboard::extract
