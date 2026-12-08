#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

enum class ExtractMode {
    V0,
    Interval,
    MpDecimate,
    Scene,
};

enum class ExtractSize {
    Native,
    Player,
    P480,
    P720,
    P1080,
    P1440,
    K4,
};

enum class ContentTier {
    T0,
    T1,
    T2,
};

struct TimeRangeMs {
    int64_t start_ms{0};
    int64_t end_ms{0};

    bool valid() const { return start_ms >= 0 && end_ms > start_ms; }
};

struct CutSegmentMs {
    int64_t start_ms{0};
    int64_t end_ms{0};

    bool valid() const { return start_ms >= 0 && end_ms > start_ms; }
};

struct ExtractOptionsState {
    std::string source;
    bool source_is_folder{false};
    std::optional<TimeRangeMs> range;
    std::vector<CutSegmentMs> cuts_ms;

    ExtractMode mode{ExtractMode::V0};
    int interval{1};                // 1..1000; stackable with MpDecimate/Scene (parity row 45)
    double scene_threshold{0.4};    // 0.1 | 0.2 | 0.4 | 0.6
    ExtractSize size{ExtractSize::Native};
    bool vertical{false};
    int bit_depth{8};               // 8 | 16
    std::optional<int> max_frames;  // nullopt = unbounded
    ContentTier content_tier{ContentTier::T0};
    bool catalog{true};

    // Export-specific parameters
    int gif_fps{15};                // 1..60 (also clamped by ExtractSettings::fps_clamp)
    double export_speed{1.0};       // 0.25..4.0
    bool keep_audio{true};          // MP4 audio toggle

    std::string out_dir;            // empty => backend default ($ROGUE_PLAY_DATA/extract/...)

    json_util::JsonValue to_json() const;
    static ExtractOptionsState from_json(const json_util::JsonValue& v);
};

// Persistent Extract Settings that are genuinely applied to player seek, export, extract,
// gallery thumbnail size, recents cap, and default output folder (parity rows 116-123).
struct ExtractSettings {
    int seek_step_ms{5000};         // 100..600000
    int gif_colors{256};            // 16..256
    int fps_clamp{60};              // 1..120
    int threads{0};                 // 0 (auto)..64
    int thumb_size{160};            // 64..512
    int recents_limit{20};          // 1..100
    std::string default_out_dir;    // empty => backend default

    void sanitize();
    json_util::JsonValue to_json() const;
    static ExtractSettings from_json(const json_util::JsonValue& v);
};

std::string to_string(ExtractMode mode);
std::optional<ExtractMode> parse_extract_mode(const std::string& raw);

std::string to_string(ExtractSize size);
std::optional<ExtractSize> parse_extract_size(const std::string& raw);

std::string to_string(ContentTier tier);
std::optional<ContentTier> parse_content_tier(const std::string& raw);

double sanitize_scene_threshold(double raw);
int sanitize_bit_depth(int raw);
int clamp_export_fps(int requested_fps, const ExtractSettings& settings);

// Applies persistent ExtractSettings to an active options state (clamping gif_fps and
// filling out_dir from default_out_dir when out_dir is blank).
void apply_settings_to_options(ExtractOptionsState& options, const ExtractSettings& settings);

// Validates output folder against forbidden roots (~/Downloads/Data, Rogue-Play-Datasets,
// game/, '..' traversal, shell $VAR strings, or overlapping source).
// Returns empty string when valid, otherwise a human-readable error message.
std::string validate_extract_output_dir(const std::string& out_dir,
                                        const std::string& source_path = "");

std::string describe_active_mode(const ExtractOptionsState& options);
std::string format_time_ms(int64_t ms);
std::string stem_from_path(const std::string& raw_path);

}  // namespace rp::dashboard::extract
