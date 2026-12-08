#pragma once

// Shared dark-navy / neon palette for the high-density "command telemetry" view
// (TASKS lane 24, style refs dataviz_ref_01..12.png — style only, no branding).
// Kept in one header so the lane-23 theme pass can align on the same colours.
// Qt-free: plain RGB triples; the Qt layer converts to QColor.

namespace rp::dashboard::telemetry::theme {

struct Rgb {
  int r, g, b;
};

inline constexpr Rgb kBackground{13, 17, 23};      // dark navy
inline constexpr Rgb kPanel{22, 28, 40};           // panel navy
inline constexpr Rgb kGrid{42, 52, 74};             // faint grid lines
inline constexpr Rgb kText{214, 226, 245};          // near-white blue-grey
inline constexpr Rgb kDimText{120, 138, 168};       // secondary text
inline constexpr Rgb kCyan{56, 224, 255};           // primary neon line
inline constexpr Rgb kMagenta{255, 92, 200};        // accent / alerts
inline constexpr Rgb kAmber{255, 190, 90};          // warnings / held slots
inline constexpr Rgb kGreen{90, 240, 160};          // ok / free slots
inline constexpr Rgb kRed{255, 96, 96};             // errors / stale

// Blend ``fg`` over ``bg`` at alpha in [0,1] (painter-friendly).
constexpr Rgb blend(Rgb fg, Rgb bg, double alpha) {
  if (alpha < 0.0) alpha = 0.0;
  if (alpha > 1.0) alpha = 1.0;
  return {static_cast<int>(fg.r * alpha + bg.r * (1 - alpha)),
          static_cast<int>(fg.g * alpha + bg.g * (1 - alpha)),
          static_cast<int>(fg.b * alpha + bg.b * (1 - alpha))};
}

}  // namespace rp::dashboard::telemetry::theme
