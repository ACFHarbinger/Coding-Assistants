#pragma once

// Bench Lab step 3, Qt-free: pixel ARGB inspection on 8-bit RGBA buffers (RgbaView from
// bench_model.hpp; byte order R, G, B, A). Pixel readout (ARGB hex, HSV, luma), a loupe
// grid, per-channel histograms and stats, channel split (incl. alpha), and an abs-diff
// heatmap with the inferno colour map.

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#include "bench_model.hpp"

namespace rp::dashboard::research::bench {

struct PixelSample {
  bool valid = false;
  int x = 0, y = 0;
  uint8_t r = 0, g = 0, b = 0, a = 0;
  double h = 0, s = 0, v = 0;  // HSV: h in degrees 0..360, s and v in 0..1
  double luma = 0;             // Rec. 709 luma, 0..255
  std::string argb_hex() const;  // "#AARRGGBB"
};

PixelSample sample(const RgbaView& img, int x, int y);

// (2*radius+1)^2 samples centred on (cx, cy), row-major; outside pixels are !valid.
std::vector<PixelSample> loupe(const RgbaView& img, int cx, int cy, int radius);

enum class Channel { R = 0, G = 1, B = 2, A = 3, Luma = 4 };
constexpr int kChannels = 5;

struct ChannelStats {
  double mean = 0, stddev = 0;
  int min = 255, max = 0;
  int p01 = 0, p99 = 0;
};

struct Histograms {
  std::array<std::array<uint32_t, 256>, kChannels> bins{};
  std::array<ChannelStats, kChannels> stats{};
  uint64_t pixels = 0;
  uint64_t transparent = 0;  // a == 0
  uint64_t translucent = 0;  // 0 < a < 255
  bool has_alpha() const { return transparent + translucent > 0; }
};

Histograms histograms(const RgbaView& img);

// Jensen–Shannon divergence (bits, 0..1) between two images' histograms of one channel.
double histogram_js(const Histograms& a, const Histograms& b, Channel channel);

// One channel as an RGBA image: grey for R/G/B/A/Luma, or tinted by the channel colour.
std::vector<uint8_t> channel_image(const RgbaView& img, Channel channel, bool tinted = false);

// Inferno colour map, t in 0..1 -> RGB (piecewise-linear through 9 stops).
std::array<uint8_t, 3> inferno(double t);

// Per-pixel max-channel |a-b| (overlap of both images), times `gain`, through inferno.
// `stats` (optional) receives the plain abs-diff statistics.
std::vector<uint8_t> diff_heatmap(const RgbaView& a, const RgbaView& b, double gain, DiffStats* stats = nullptr);

// Composite over a checkerboard so alpha is visible (RGBA in, opaque RGBA out).
std::vector<uint8_t> over_checker(const RgbaView& img, int cell = 8);

}  // namespace rp::dashboard::research::bench
