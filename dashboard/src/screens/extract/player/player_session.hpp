#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include "time_format.hpp"

namespace rp::dashboard::extract {

struct CutRange {
  int64_t start_ms = 0;
  int64_t end_ms = 0;
};

struct TimelineTag {
  std::string label;
  int64_t time_ms = 0;
};

struct AbLoopState {
  std::optional<int64_t> a_ms;
  std::optional<int64_t> b_ms;
  bool enabled = false;

  bool is_active() const {
    return enabled && a_ms.has_value() && b_ms.has_value() && *b_ms > *a_ms;
  }
};

// Per-video saved state (parity rows 12-16, 37-43).
struct PerVideoConfig {
  std::string path;
  std::string title;
  int64_t current_ms = 0;
  int64_t duration_ms = 0;
  double fps = 0.0;
  std::optional<int64_t> start_ms;
  std::optional<int64_t> end_ms;
  AbLoopState ab_loop;
  std::vector<CutRange> cuts;
  std::vector<TimelineTag> tags;
  double speed = 1.0;
  int volume = 0;
  bool muted = true;
};

// Whole-player UI preferences persisted alongside open tabs (parity rows 15, 21, 22, 26, 30).
struct PlayerPreferences {
  int64_t wheel_seek_ms = 100;  // Clamped 10..5000 ms (row 22)
  double skip_amount = 5.0;
  SkipUnit skip_unit = SkipUnit::Seconds;
  TimeDisplayFormat time_format = TimeDisplayFormat::MsMs;
  std::string player_size = "Fit";  // Fit/720p/1080p/1440p/4K (row 30)
  bool vertical_player = false;
};

struct OperationResult {
  bool ok = true;
  std::string message;
};

// Pure Qt-free multi-video session model for the Extract player.
class PlayerSession {
 public:
  PlayerSession() = default;

  // Opens `path` as a new tab or activates it if already open.
  // Restores previously saved per-video config for `path` if it was closed earlier.
  // Returns the active tab index.
  int open_or_activate(const std::string& path);

  // Switches active tab to `index` (no-op if out of bounds).
  bool switch_to(int index);

  // Closes tab at `index`. Refuses to close the last remaining open video
  // with "Cannot close the last active video." (parity row 13).
  OperationResult close_tab(int index);

  // Closes all tabs except `keep_index`.
  void close_other_tabs(int keep_index);

  int tab_count() const { return static_cast<int>(tabs_.size()); }
  int active_index() const { return active_index_; }
  const std::vector<PerVideoConfig>& tabs() const { return tabs_; }

  PerVideoConfig* active();
  const PerVideoConfig* active() const;

  PlayerPreferences& preferences() { return prefs_; }
  const PlayerPreferences& preferences() const { return prefs_; }

  // Range operations on the active video (parity rows 37-39).
  void set_start_ms(int64_t ms);
  void set_end_ms(int64_t ms);
  void clear_range();
  bool has_valid_range() const;

  // Returns merged keep regions inside [start_ms, end_ms] with cuts subtracted
  // (parity rows 38, 40-41). Returns empty if no valid range is set.
  std::vector<CutRange> keep_regions_ms() const;

  // Returns total duration of `keep_regions_ms()` (cuts subtracted).
  int64_t effective_range_duration_ms() const;

  // Cut operations on the active video (parity row 40).
  OperationResult add_cut(int64_t start_ms, int64_t end_ms);
  OperationResult add_cut_from_range();
  OperationResult edit_cut(size_t index, int64_t start_ms, int64_t end_ms);
  bool remove_cut(size_t index);
  void clear_cuts();

  // Tag operations on the active video (parity row 42; kept sorted by time_ms).
  TimelineTag add_tag(int64_t time_ms, std::string label = "");
  OperationResult edit_tag(size_t index, std::string label, int64_t time_ms);
  bool remove_tag(size_t index);
  void clear_tags();

  // A/B loop operations on the active video.
  void set_ab_a(int64_t ms);
  void set_ab_b(int64_t ms);
  void toggle_ab_loop();
  void clear_ab_loop();

  // Serializes/deserializes tabs, active index, remembered configs, and preferences.
  std::string to_json() const;
  bool from_json(std::string_view json);

  // Pure helper: subtract cuts from [start_ms, end_ms] -> sorted non-overlapping keep regions.
  static std::vector<CutRange> compute_keep_regions(int64_t start_ms, int64_t end_ms,
                                                    const std::vector<CutRange>& cuts);

  static std::string basename_of(std::string_view path);

 private:
  void sort_cuts(std::vector<CutRange>& cuts);
  void sort_tags(std::vector<TimelineTag>& tags);
  void snapshot_to_history(const PerVideoConfig& cfg);

  std::vector<PerVideoConfig> tabs_;
  int active_index_ = -1;
  std::unordered_map<std::string, PerVideoConfig> history_;
  PlayerPreferences prefs_;
};

}  // namespace rp::dashboard::extract
