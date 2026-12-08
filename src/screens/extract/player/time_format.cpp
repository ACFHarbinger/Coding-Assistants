#include "time_format.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace rp::dashboard::extract {

namespace {

std::string_view trim(std::string_view s) {
  while (!s.empty() && std::isspace(static_cast<unsigned char>(s.front()))) {
    s.remove_prefix(1);
  }
  while (!s.empty() && std::isspace(static_cast<unsigned char>(s.back()))) {
    s.remove_suffix(1);
  }
  return s;
}

std::string to_lower(std::string_view s) {
  std::string out(s);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

std::optional<int64_t> parse_uint(std::string_view s) {
  if (s.empty()) {
    return std::nullopt;
  }
  for (char c : s) {
    if (!std::isdigit(static_cast<unsigned char>(c))) {
      return std::nullopt;
    }
  }
  int64_t val = 0;
  auto [ptr, ec] = std::from_chars(s.data(), s.data() + s.size(), val);
  if (ec != std::errc{} || ptr != s.data() + s.size() || val < 0) {
    return std::nullopt;
  }
  return val;
}

std::optional<double> parse_nonneg_double(std::string_view s) {
  if (s.empty()) {
    return std::nullopt;
  }
  std::string copy(s);
  if (copy[0] == '-' || copy[0] == '+') {
    return std::nullopt;
  }
  char* end = nullptr;
  double val = std::strtod(copy.c_str(), &end);
  if (end != copy.c_str() + copy.size() || !std::isfinite(val) || val < 0.0) {
    return std::nullopt;
  }
  return val;
}

// Parses fractional milliseconds right of '.' (e.g. "5" -> 500, "05" -> 50, "123" -> 123).
std::optional<int64_t> parse_dot_fraction_ms(std::string_view frac) {
  if (frac.empty()) {
    return std::nullopt;
  }
  for (char c : frac) {
    if (!std::isdigit(static_cast<unsigned char>(c))) {
      return std::nullopt;
    }
  }
  double scale = 1000.0;
  double value = 0.0;
  for (char c : frac) {
    scale /= 10.0;
    value += static_cast<double>(c - '0') * scale;
  }
  return static_cast<int64_t>(std::llround(value));
}

std::optional<std::pair<int64_t, int64_t>> parse_sec_and_optional_dot_ms(std::string_view s) {
  auto dot = s.find('.');
  if (dot == std::string_view::npos) {
    auto sec = parse_uint(s);
    if (!sec) {
      return std::nullopt;
    }
    return std::pair<int64_t, int64_t>{*sec, 0};
  }
  auto sec = parse_uint(s.substr(0, dot));
  auto ms = parse_dot_fraction_ms(s.substr(dot + 1));
  if (!sec || !ms) {
    return std::nullopt;
  }
  return std::pair<int64_t, int64_t>{*sec, *ms};
}

}  // namespace

std::string to_string(TimeDisplayFormat fmt) {
  switch (fmt) {
    case TimeDisplayFormat::Hms:
      return "h:m:s";
    case TimeDisplayFormat::MsMs:
      return "m:s:ms";
    case TimeDisplayFormat::Microseconds:
      return "microseconds";
    case TimeDisplayFormat::Milliseconds:
      return "milliseconds";
  }
  return "m:s:ms";
}

TimeDisplayFormat parse_time_display_format(std::string_view text) {
  const std::string lower = to_lower(trim(text));
  if (lower == "h:m:s" || lower == "hms") {
    return TimeDisplayFormat::Hms;
  }
  if (lower == "microseconds" || lower == "us") {
    return TimeDisplayFormat::Microseconds;
  }
  if (lower == "milliseconds" || lower == "ms") {
    return TimeDisplayFormat::Milliseconds;
  }
  return TimeDisplayFormat::MsMs;
}

std::string to_string(SkipUnit unit) {
  switch (unit) {
    case SkipUnit::Microseconds:
      return "us";
    case SkipUnit::Milliseconds:
      return "ms";
    case SkipUnit::Seconds:
      return "s";
    case SkipUnit::Minutes:
      return "m";
  }
  return "s";
}

SkipUnit parse_skip_unit(std::string_view text) {
  const std::string lower = to_lower(trim(text));
  if (lower == "us" || lower == "microseconds") {
    return SkipUnit::Microseconds;
  }
  if (lower == "ms" || lower == "milliseconds") {
    return SkipUnit::Milliseconds;
  }
  if (lower == "m" || lower == "min" || lower == "minutes") {
    return SkipUnit::Minutes;
  }
  return SkipUnit::Seconds;
}

std::string format_time_ms(int64_t ms, TimeDisplayFormat fmt) {
  const int64_t clamped = std::max<int64_t>(0, ms);
  char buf[64];
  switch (fmt) {
    case TimeDisplayFormat::Milliseconds:
      std::snprintf(buf, sizeof(buf), "%lld ms", static_cast<long long>(clamped));
      return std::string(buf);
    case TimeDisplayFormat::Microseconds:
      std::snprintf(buf, sizeof(buf), "%lld us", static_cast<long long>(clamped * 1000LL));
      return std::string(buf);
    case TimeDisplayFormat::Hms: {
      const int64_t total_sec = clamped / 1000;
      const int64_t hours = total_sec / 3600;
      const int64_t mins = (total_sec % 3600) / 60;
      const int64_t secs = total_sec % 60;
      std::snprintf(buf, sizeof(buf), "%lld:%02lld:%02lld", static_cast<long long>(hours),
                    static_cast<long long>(mins), static_cast<long long>(secs));
      return std::string(buf);
    }
    case TimeDisplayFormat::MsMs: {
      const int64_t rem_ms = clamped % 1000;
      const int64_t total_sec = clamped / 1000;
      const int64_t hours = total_sec / 3600;
      const int64_t mins = (total_sec % 3600) / 60;
      const int64_t secs = total_sec % 60;
      if (hours > 0) {
        std::snprintf(buf, sizeof(buf), "%lld:%02lld:%02lld:%03lld",
                      static_cast<long long>(hours), static_cast<long long>(mins),
                      static_cast<long long>(secs), static_cast<long long>(rem_ms));
      } else {
        std::snprintf(buf, sizeof(buf), "%02lld:%02lld:%03lld", static_cast<long long>(mins),
                      static_cast<long long>(secs), static_cast<long long>(rem_ms));
      }
      return std::string(buf);
    }
  }
  return "00:00:000";
}

std::string format_duration_short(int64_t ms) {
  const int64_t clamped = std::max<int64_t>(0, ms);
  const int64_t total_sec = (clamped + 500) / 1000;
  const int64_t hours = total_sec / 3600;
  const int64_t mins = (total_sec % 3600) / 60;
  const int64_t secs = total_sec % 60;
  char buf[64];
  if (hours > 0) {
    std::snprintf(buf, sizeof(buf), "%lld:%02lld:%02lld", static_cast<long long>(hours),
                  static_cast<long long>(mins), static_cast<long long>(secs));
  } else {
    std::snprintf(buf, sizeof(buf), "%02lld:%02lld", static_cast<long long>(mins),
                  static_cast<long long>(secs));
  }
  return std::string(buf);
}

std::optional<int64_t> parse_time_ms(std::string_view text) {
  const std::string_view raw = trim(text);
  if (raw.empty()) {
    return std::nullopt;
  }

  // 1. Check explicit unit suffixes ("ms", "us", "s", "m").
  const std::string lower = to_lower(raw);
  auto try_suffix = [&](std::string_view suffix, double multiplier) -> std::optional<int64_t> {
    if (lower.size() > suffix.size() &&
        lower.compare(lower.size() - suffix.size(), suffix.size(), suffix) == 0) {
      std::string_view num_part = trim(std::string_view(lower).substr(0, lower.size() - suffix.size()));
      auto v = parse_nonneg_double(num_part);
      if (!v) {
        return std::nullopt;
      }
      return static_cast<int64_t>(std::llround(*v * multiplier));
    }
    return std::nullopt;
  };

  if (auto v = try_suffix("ms", 1.0)) {
    return v;
  }
  if (auto v = try_suffix("us", 0.001)) {
    return v;
  }
  if (auto v = try_suffix("min", 60000.0)) {
    return v;
  }
  if (auto v = try_suffix("s", 1000.0)) {
    return v;
  }
  if (auto v = try_suffix("m", 60000.0)) {
    return v;
  }

  // 2. Split on ':' for colon-separated time formats.
  std::vector<std::string_view> parts;
  size_t start = 0;
  while (start <= raw.size()) {
    size_t colon = raw.find(':', start);
    if (colon == std::string_view::npos) {
      parts.push_back(raw.substr(start));
      break;
    }
    parts.push_back(raw.substr(start, colon - start));
    start = colon + 1;
  }

  if (parts.size() == 1) {
    // Plain "SS" or "SS.mmm" seconds.
    auto v = parse_nonneg_double(parts[0]);
    if (!v) {
      return std::nullopt;
    }
    return static_cast<int64_t>(std::llround(*v * 1000.0));
  }

  if (parts.size() == 2) {
    // "MM:SS" or "MM:SS.mmm"
    auto mins = parse_uint(parts[0]);
    auto sec_ms = parse_sec_and_optional_dot_ms(parts[1]);
    if (!mins || !sec_ms || sec_ms->first >= 60) {
      return std::nullopt;
    }
    return (*mins * 60 + sec_ms->first) * 1000 + sec_ms->second;
  }

  if (parts.size() == 3) {
    // Either "MM:SS:mmm" (Image-Toolkit default: 3-digit last field without dot)
    // OR "HH:MM:SS" / "HH:MM:SS.mmm" (when last field has a dot or is 1-2 digits).
    const bool last_has_dot = parts[2].find('.') != std::string_view::npos;
    if (!last_has_dot && parts[2].size() == 3) {
      // Image-Toolkit MM:SS:mmm
      auto mins = parse_uint(parts[0]);
      auto secs = parse_uint(parts[1]);
      auto ms = parse_uint(parts[2]);
      if (!mins || !secs || !ms || *secs >= 60) {
        return std::nullopt;
      }
      return (*mins * 60 + *secs) * 1000 + *ms;
    }
    // HH:MM:SS or HH:MM:SS.mmm
    auto hours = parse_uint(parts[0]);
    auto mins = parse_uint(parts[1]);
    auto sec_ms = parse_sec_and_optional_dot_ms(parts[2]);
    if (!hours || !mins || !sec_ms || *mins >= 60 || sec_ms->first >= 60) {
      return std::nullopt;
    }
    return (*hours * 3600 + *mins * 60 + sec_ms->first) * 1000 + sec_ms->second;
  }

  if (parts.size() == 4) {
    // "HH:MM:SS:mmm"
    auto hours = parse_uint(parts[0]);
    auto mins = parse_uint(parts[1]);
    auto secs = parse_uint(parts[2]);
    auto ms = parse_uint(parts[3]);
    if (!hours || !mins || !secs || !ms || *mins >= 60 || *secs >= 60 || *ms >= 1000) {
      return std::nullopt;
    }
    return (*hours * 3600 + *mins * 60 + *secs) * 1000 + *ms;
  }

  return std::nullopt;
}

int64_t skip_delta_ms(double amount, SkipUnit unit) {
  if (!std::isfinite(amount)) {
    return 0;
  }
  switch (unit) {
    case SkipUnit::Microseconds:
      return static_cast<int64_t>(std::llround(amount * 0.001));
    case SkipUnit::Milliseconds:
      return static_cast<int64_t>(std::llround(amount));
    case SkipUnit::Seconds:
      return static_cast<int64_t>(std::llround(amount * 1000.0));
    case SkipUnit::Minutes:
      return static_cast<int64_t>(std::llround(amount * 60000.0));
  }
  return 0;
}

int64_t snap_to_frame_ms(int64_t ms, double fps) {
  if (ms <= 0 || !std::isfinite(fps) || fps <= 0.0) {
    return std::max<int64_t>(0, ms);
  }
  const double frame_index = std::round((static_cast<double>(ms) / 1000.0) * fps);
  const double snapped = (frame_index / fps) * 1000.0;
  return std::max<int64_t>(0, static_cast<int64_t>(std::llround(snapped)));
}

}  // namespace rp::dashboard::extract
