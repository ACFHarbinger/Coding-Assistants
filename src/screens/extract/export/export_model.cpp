#include "export_model.hpp"

#include <algorithm>
#include <cmath>

namespace rp::dashboard::extract {

namespace {

constexpr int64_t kLongConfirmThresholdMs = 120000;  // 2 minutes

std::string effective_out_dir(const ExtractOptionsState& options, const ExtractSettings& settings) {
    if (!options.out_dir.empty()) return options.out_dir;
    return settings.default_out_dir;
}

}  // namespace

std::string to_string(ExportFormat format) {
    return format == ExportFormat::Gif ? "gif" : "mp4";
}

std::vector<CutSegmentMs> normalize_cuts_for_range(const std::vector<CutSegmentMs>& cuts_ms,
                                                   int64_t start_ms,
                                                   int64_t end_ms) {
    std::vector<CutSegmentMs> clamped;
    if (end_ms <= start_ms) return clamped;
    for (const auto& seg : cuts_ms) {
        int64_t a = std::max(seg.start_ms, start_ms);
        int64_t b = std::min(seg.end_ms, end_ms);
        if (b > a) clamped.push_back({a, b});
    }
    if (clamped.empty()) return clamped;
    std::sort(clamped.begin(), clamped.end(), [](const CutSegmentMs& lhs, const CutSegmentMs& rhs) {
        return lhs.start_ms < rhs.start_ms || (lhs.start_ms == rhs.start_ms && lhs.end_ms < rhs.end_ms);
    });
    std::vector<CutSegmentMs> merged;
    merged.push_back(clamped.front());
    for (size_t i = 1; i < clamped.size(); ++i) {
        if (clamped[i].start_ms <= merged.back().end_ms) {
            merged.back().end_ms = std::max(merged.back().end_ms, clamped[i].end_ms);
        } else {
            merged.push_back(clamped[i]);
        }
    }
    return merged;
}

int64_t compute_effective_duration_ms(const std::optional<TimeRangeMs>& range,
                                      int64_t video_duration_ms,
                                      const std::vector<CutSegmentMs>& cuts_ms) {
    int64_t start_ms = 0;
    int64_t end_ms = std::max<int64_t>(0, video_duration_ms);
    if (range.has_value() && range->valid()) {
        start_ms = range->start_ms;
        end_ms = range->end_ms;
    }
    if (end_ms <= start_ms) return 0;
    const auto merged = normalize_cuts_for_range(cuts_ms, start_ms, end_ms);
    int64_t removed = 0;
    for (const auto& seg : merged) {
        removed += (seg.end_ms - seg.start_ms);
    }
    return std::max<int64_t>(0, (end_ms - start_ms) - removed);
}

LongRunConfirmation check_extract_confirmation(const ExtractOptionsState& options,
                                               int64_t video_duration_ms) {
    const int64_t eff_ms = compute_effective_duration_ms(options.range, video_duration_ms, options.cuts_ms);
    if (options.mode == ExtractMode::V0 && !options.max_frames.has_value() && eff_ms > kLongConfirmThresholdMs) {
        return {
            true,
            "Extractor v0 has no Max Frames limit over " + format_time_ms(eff_ms) +
                " of video. Continue anyway or set Max Frames / a shorter range?",
            eff_ms,
        };
    }
    return {false, "", eff_ms};
}

LongRunConfirmation check_export_confirmation(const ExtractOptionsState& options,
                                              ExportFormat format,
                                              int64_t video_duration_ms) {
    const int64_t eff_ms = compute_effective_duration_ms(options.range, video_duration_ms, options.cuts_ms);
    const double speed = std::clamp(options.export_speed, 0.25, 4.0);
    const int64_t out_ms = static_cast<int64_t>(std::llround(static_cast<double>(eff_ms) / speed));
    if (out_ms > kLongConfirmThresholdMs) {
        return {
            true,
            "Exporting " + std::string(format == ExportFormat::Gif ? "GIF" : "MP4") +
                " of " + format_time_ms(out_ms) + " (> 02:00) may produce a very large file. Continue?",
            out_ms,
        };
    }
    return {false, "", out_ms};
}

json_util::JsonValue build_snapshot_payload(const ExtractOptionsState& options,
                                 int64_t t_ms,
                                 const ExtractSettings& settings) {
    json_util::JsonObject obj;
    obj["source"] = options.source;
    obj["t_ms"] = std::max<int64_t>(0, t_ms);
    obj["size"] = to_string(options.size);
    obj["vertical"] = options.vertical;
    const std::string out = effective_out_dir(options, settings);
    if (!out.empty()) {
        obj["out"] = out;
    }
    return json_util::JsonValue(std::move(obj));
}

json_util::JsonValue build_extract_job_body(const ExtractOptionsState& options,
                                 const ExtractSettings& settings) {
    ExtractSettings clean_settings = settings;
    clean_settings.sanitize();

    json_util::JsonObject payload;
    payload["source"] = options.source;
    const std::string out = effective_out_dir(options, clean_settings);
    if (out.empty()) {
        payload["out_dir"] = nullptr;
    } else {
        payload["out_dir"] = out;
    }

    if (options.range.has_value() && options.range->valid()) {
        json_util::JsonObject r;
        r["start_ms"] = options.range->start_ms;
        r["end_ms"] = options.range->end_ms;
        payload["range"] = json_util::JsonValue(std::move(r));
    } else {
        payload["range"] = nullptr;
    }

    payload["mode"] = to_string(options.mode);
    payload["interval"] = std::clamp(options.interval, 1, 1000);
    payload["scene_threshold"] = sanitize_scene_threshold(options.scene_threshold);
    payload["size"] = to_string(options.size);
    payload["vertical"] = options.vertical;
    payload["bit_depth"] = sanitize_bit_depth(options.bit_depth);
    if (options.max_frames.has_value() && *options.max_frames > 0) {
        payload["max_frames"] = *options.max_frames;
    } else {
        payload["max_frames"] = nullptr;
    }
    payload["content_tier"] = to_string(options.content_tier);
    payload["catalog"] = options.catalog;

    if (clean_settings.threads > 0) {
        payload["threads"] = clean_settings.threads;
    }

    if (!options.cuts_ms.empty()) {
        const int64_t r_start = (options.range && options.range->valid()) ? options.range->start_ms : 0;
        const int64_t r_end = (options.range && options.range->valid()) ? options.range->end_ms : INT64_MAX / 4;
        const auto merged = normalize_cuts_for_range(options.cuts_ms, r_start, r_end);
        if (!merged.empty()) {
            json_util::JsonArray cuts;
            for (const auto& seg : merged) {
                json_util::JsonArray pair;
                pair.emplace_back(seg.start_ms);
                pair.emplace_back(seg.end_ms);
                cuts.emplace_back(std::move(pair));
            }
            payload["cuts_ms"] = json_util::JsonValue(std::move(cuts));
        }
    }

    json_util::JsonObject body;
    body["kind"] = "extract";
    body["payload"] = json_util::JsonValue(std::move(payload));
    return json_util::JsonValue(std::move(body));
}

json_util::JsonValue build_export_job_payload(const ExtractOptionsState& options,
                                   ExportFormat format,
                                   int64_t video_duration_ms,
                                   const ExtractSettings& settings) {
    ExtractSettings clean_settings = settings;
    clean_settings.sanitize();

    int64_t start_ms = 0;
    int64_t end_ms = std::max<int64_t>(0, video_duration_ms);
    if (options.range.has_value() && options.range->valid()) {
        start_ms = options.range->start_ms;
        end_ms = options.range->end_ms;
    }

    json_util::JsonObject obj;
    obj["source"] = options.source;
    obj["start_ms"] = std::max<int64_t>(0, start_ms);
    obj["end_ms"] = std::max<int64_t>(start_ms + 1, end_ms);
    obj["format"] = to_string(format);
    obj["fps"] = clamp_export_fps(options.gif_fps, clean_settings);
    obj["size"] = to_string(options.size);
    obj["vertical"] = options.vertical;

    const std::string out = effective_out_dir(options, clean_settings);
    if (!out.empty()) {
        obj["out"] = out;
    }

    if (format == ExportFormat::Gif) {
        obj["colors"] = clean_settings.gif_colors;
    } else {
        obj["audio"] = options.keep_audio;
    }

    const double speed = std::clamp(options.export_speed, 0.25, 4.0);
    if (std::abs(speed - 1.0) > 1e-6) {
        obj["speed"] = speed;
    }

    const auto merged = normalize_cuts_for_range(options.cuts_ms, start_ms, end_ms);
    if (!merged.empty()) {
        json_util::JsonArray cuts;
        for (const auto& seg : merged) {
            json_util::JsonArray pair;
            pair.emplace_back(seg.start_ms);
            pair.emplace_back(seg.end_ms);
            cuts.emplace_back(std::move(pair));
        }
        obj["cuts_ms"] = json_util::JsonValue(std::move(cuts));
    }

    return json_util::JsonValue(std::move(obj));
}

std::string format_extract_button_label(const ExtractOptionsState& options) {
    if (options.source_is_folder) return "Extract Folder";
    if (options.range.has_value() && options.range->valid()) {
        return "Extract Range (" + format_time_ms(options.range->start_ms) + " – " +
               format_time_ms(options.range->end_ms) + ")";
    }
    return "Extract Full Video";
}

}  // namespace rp::dashboard::extract
