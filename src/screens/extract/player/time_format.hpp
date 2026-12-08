#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>

namespace rp::dashboard::extract {

// Time display formats matching Image-Toolkit parity row 21.
enum class TimeDisplayFormat {
  Hms,           // H:MM:SS or MM:SS
  MsMs,          // MM:SS:mmm (or H:MM:SS:mmm when >= 1 hour)
  Microseconds,  // "<us> us"
  Milliseconds   // "<ms> ms"
};

// Configurable skip units matching parity row 26.
enum class SkipUnit {
  Microseconds,
  Milliseconds,
  Seconds,
  Minutes
};

std::string to_string(TimeDisplayFormat fmt);
TimeDisplayFormat parse_time_display_format(std::string_view text);

std::string to_string(SkipUnit unit);
SkipUnit parse_skip_unit(std::string_view text);

// Formats a non-negative millisecond timestamp according to `fmt`.
std::string format_time_ms(int64_t ms, TimeDisplayFormat fmt = TimeDisplayFormat::MsMs);

// Compact human duration for range buttons: "mm:ss" (or "h:mm:ss" if >= 1h).
std::string format_duration_short(int64_t ms);

// Parses user-entered timestamps (parity row 20 & row 40):
//   - "HH:MM:SS.mmm" / "HH:MM:SS:mmm" / "HH:MM:SS"
//   - "MM:SS:mmm" / "MM:SS.mmm" / "MM:SS"
//   - "SS.mmm" / "SS"
//   - Suffixed units: "250ms", "1.5s", "2m", "500us" (case-insensitive)
// Returns std::nullopt on empty, negative, or malformed input.
std::optional<int64_t> parse_time_ms(std::string_view text);

// Converts a skip amount + unit into signed milliseconds.
int64_t skip_delta_ms(double amount, SkipUnit unit);

// Snaps a millisecond timestamp to the nearest frame grid point (parity row 61).
// Returns `ms` unchanged if `fps <= 0`.
int64_t snap_to_frame_ms(int64_t ms, double fps);

}  // namespace rp::dashboard::extract
