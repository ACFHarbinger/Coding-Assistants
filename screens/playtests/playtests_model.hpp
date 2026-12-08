#pragma once

// Qt-free core for the Playtests screen: parsing of the /playtests API
// (contract rp-playtests@1), payload builders, upload pre-checks mirroring the
// server limits, telemetry summary rows and compare-chart series.

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::playtests {

inline constexpr int kScoreCount = 6;
inline constexpr std::array<const char*, kScoreCount> kScoreNames = {
    "fun", "clarity", "difficulty", "pacing", "appeal", "would_replay"};

inline constexpr int64_t kMaxImageBytes = 25LL * 1024 * 1024;
inline constexpr int64_t kMaxVideoBytes = 200LL * 1024 * 1024;
inline constexpr std::size_t kMaxNotesChars = 100000;

struct CustomScore {
  std::string name;
  int value = 5;
  std::string comment;
};

struct MediaItem {
  std::string id;
  std::string kind;  // "image" | "video"
  std::string filename;
  std::string content_type;
  int64_t bytes = 0;
  std::string caption;
  std::optional<double> timestamp_s;
  std::string thumb;
  std::optional<double> duration_s;
};

struct TelemetrySummary {
  bool present = false;
  std::string run_id;
  std::string deck_id;
  std::string rules_build;
  int64_t events = 0;
  int64_t malformed_lines = 0;
  int64_t fights = 0;
  int64_t wins = 0;
  int64_t losses = 0;
  int64_t cards_played = 0;
  int64_t stance_changes = 0;
  int64_t turns_total = 0;
  bool run_finished = false;
  std::optional<bool> run_won;
  int64_t fights_completed = 0;
  std::optional<double> run_length_s;
  std::vector<std::pair<std::string, int64_t>> meter_bands;
  std::vector<std::pair<std::string, int64_t>> cards_by_id;
};

struct TelemetryItem {
  std::string id;
  std::string filename;
  std::string run_id;
  std::string imported_at;
  int64_t bytes = 0;
  TelemetrySummary summary;
};

struct Session {
  std::string id;
  std::string created_at;
  std::string updated_at;
  std::string status = "draft";
  std::string build_commit;
  std::string build_version;
  std::string platform;
  std::string tester;
  std::string prototype;
  std::optional<double> duration_s;
  std::string notes;
  std::array<std::optional<int>, kScoreCount> scores{};
  std::vector<CustomScore> custom_scores;
  std::vector<MediaItem> media;
  std::vector<TelemetryItem> telemetry;
};

struct SessionRow {
  std::string id;
  std::string created_at;
  std::string build;  // display string ("commit version")
  std::string platform;
  std::string tester;
  std::string prototype;
  std::optional<double> duration_s;
  std::string status;
  std::optional<double> score_avg;
  int64_t media_count = 0;
  int64_t telemetry_count = 0;
};

struct SessionList {
  std::vector<SessionRow> sessions;
  int64_t total = 0;
};

struct Candidate {
  std::string path_name;
  std::string run_id;
  int64_t bytes = 0;
  double mtime = 0.0;
};

struct CandidateList {
  std::string folder;
  std::vector<Candidate> runs;
};

struct CompareGroup {
  std::string key;
  int64_t n = 0;
  std::vector<std::pair<std::string, double>> mean;
  std::string first_at;
  std::string last_at;
};

struct ChartPoint {
  std::string label;
  double value = 0.0;
  int64_t n = 0;
};

struct ListFilter {
  std::string build;
  std::string prototype;
  std::string tester;
  std::string status;
  std::string q;
  std::string sort = "date";   // date | score
  std::string order = "desc";  // asc | desc
  int limit = 200;
  int offset = 0;
};

struct UploadCheck {
  bool ok = false;
  std::string kind;  // image | video
  std::string error;
};

// ---- parsing -----------------------------------------------------------
bool parse_session(const json_lite::Value& root, Session& out);
bool parse_session_list(const json_lite::Value& root, SessionList& out);
bool parse_media_item(const json_lite::Value& v, MediaItem& out);
bool parse_telemetry_item(const json_lite::Value& v, TelemetryItem& out);
bool parse_telemetry_summary(const json_lite::Value& v, TelemetrySummary& out);
bool parse_candidates(const json_lite::Value& root, CandidateList& out);
bool parse_compare(const json_lite::Value& root, std::vector<CompareGroup>& out);

// ---- payloads / urls ----------------------------------------------------
// Validation message for editable session fields; empty string means valid.
std::string validate_session(const Session& s);
// Full editable-field payload used for POST (create) and PATCH (save).
json_lite::Value build_session_payload(const Session& s);
json_lite::Value build_media_patch(const std::string& caption, std::optional<double> timestamp_s);
std::string percent_encode(const std::string& s);
std::string build_list_path(const ListFilter& f);
std::string build_compare_path(const std::string& group, const std::string& metric);
std::string session_path(const std::string& id);
std::string media_path(const std::string& sid, const std::string& mid, bool thumb = false);
std::string telemetry_path(const std::string& sid, const std::string& tid = "",
                           bool summary = false);

// ---- upload pre-check ---------------------------------------------------
// Extension + size check mirroring the server limits (png/jpg/webp 25 MB,
// mp4/webm 200 MB). `head` (first bytes, optional) adds a magic-byte check.
UploadCheck check_upload(const std::string& filename, int64_t size_bytes,
                         const std::string& head = "");
bool is_jsonl_name(const std::string& filename);

// ---- display helpers ----------------------------------------------------
std::string format_bytes(int64_t bytes);
std::string format_duration(std::optional<double> seconds);
std::string format_score(std::optional<double> v);
std::string build_label(const std::string& commit, const std::string& version);
std::optional<double> score_average(const Session& s);
std::vector<std::pair<std::string, std::string>> summary_rows(const TelemetrySummary& s);
bool metric_valid(const std::string& metric);
std::vector<ChartPoint> chart_points(const std::vector<CompareGroup>& groups,
                                     const std::string& metric);

}  // namespace rp::dashboard::playtests
