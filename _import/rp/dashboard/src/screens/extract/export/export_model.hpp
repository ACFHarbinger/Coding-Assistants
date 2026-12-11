#pragma once

#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

enum class ExportFormat {
    Gif,
    Mp4,
};

struct LongRunConfirmation {
    bool needed{false};
    std::string reason;
    int64_t effective_ms{0};
};

// Computes effective clip length after subtracting clamped, merged cut segments.
int64_t compute_effective_duration_ms(const std::optional<TimeRangeMs>& range,
                                      int64_t video_duration_ms,
                                      const std::vector<CutSegmentMs>& cuts_ms);

// Merges and clamps cut segments to [start_ms, end_ms].
std::vector<CutSegmentMs> normalize_cuts_for_range(const std::vector<CutSegmentMs>& cuts_ms,
                                                   int64_t start_ms,
                                                   int64_t end_ms);

// Checks whether extracting or exporting needs an explicit confirmation prompt:
// - GIF/MP4 export > 120s
// - v0 extraction with no max_frames cap over > 120s
LongRunConfirmation check_extract_confirmation(const ExtractOptionsState& options,
                                               int64_t video_duration_ms);
LongRunConfirmation check_export_confirmation(const ExtractOptionsState& options,
                                              ExportFormat format,
                                              int64_t video_duration_ms);

// Builds POST /extract/snapshot payload.
// Omits "out" when options.out_dir is blank so the control server resolves
// $ROGUE_PLAY_DATA/extract/<stem>/snapshots (avoiding EXTRACT-2 default-path bug).
json_util::JsonValue build_snapshot_payload(const ExtractOptionsState& options,
                                 int64_t t_ms,
                                 const ExtractSettings& settings);

// Builds POST /jobs/pipeline body: {"kind": "extract", "payload": {...}}.
// Applies ExtractSettings (threads, default_out_dir) and stacks interval with
// mpdecimate/scene when interval > 1.
json_util::JsonValue build_extract_job_body(const ExtractOptionsState& options,
                                 const ExtractSettings& settings);

// Builds POST /extract/export-job payload (cancellable export job).
// Applies ExtractSettings (gif_colors, fps_clamp, default_out_dir), speed, audio, cuts_ms.
json_util::JsonValue build_export_job_payload(const ExtractOptionsState& options,
                                   ExportFormat format,
                                   int64_t video_duration_ms,
                                   const ExtractSettings& settings);

std::string format_extract_button_label(const ExtractOptionsState& options);
std::string to_string(ExportFormat format);

}  // namespace rp::dashboard::extract
