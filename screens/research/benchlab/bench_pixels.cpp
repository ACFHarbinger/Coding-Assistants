#include "bench_pixels.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace rp::dashboard::research::bench {

namespace {

const uint8_t* px(const RgbaView& img, int x, int y) {
  return img.data + static_cast<size_t>(y) * img.stride + static_cast<size_t>(x) * 4;
}

double luma_of(uint8_t r, uint8_t g, uint8_t b) { return 0.2126 * r + 0.7152 * g + 0.0722 * b; }

bool inside(const RgbaView& img, int x, int y) {
  return img.data && x >= 0 && y >= 0 && x < img.width && y < img.height;
}

}  // namespace

std::string PixelSample::argb_hex() const {
  char buf[16];
  std::snprintf(buf, sizeof buf, "#%02X%02X%02X%02X", a, r, g, b);
  return buf;
}

PixelSample sample(const RgbaView& img, int x, int y) {
  PixelSample s;
  s.x = x;
  s.y = y;
  if (!inside(img, x, y)) return s;
  const uint8_t* p = px(img, x, y);
  s.valid = true;
  s.r = p[0];
  s.g = p[1];
  s.b = p[2];
  s.a = p[3];
  const double r = s.r / 255.0, g = s.g / 255.0, b = s.b / 255.0;
  const double mx = std::max({r, g, b}), mn = std::min({r, g, b}), d = mx - mn;
  s.v = mx;
  s.s = mx > 0 ? d / mx : 0;
  if (d > 0) {
    if (mx == r) s.h = 60 * std::fmod((g - b) / d, 6.0);
    else if (mx == g) s.h = 60 * ((b - r) / d + 2);
    else s.h = 60 * ((r - g) / d + 4);
    if (s.h < 0) s.h += 360;
  }
  s.luma = luma_of(s.r, s.g, s.b);
  return s;
}

std::vector<PixelSample> loupe(const RgbaView& img, int cx, int cy, int radius) {
  std::vector<PixelSample> out;
  radius = std::clamp(radius, 0, 32);
  out.reserve(static_cast<size_t>((2 * radius + 1) * (2 * radius + 1)));
  for (int y = cy - radius; y <= cy + radius; ++y) {
    for (int x = cx - radius; x <= cx + radius; ++x) out.push_back(sample(img, x, y));
  }
  return out;
}

Histograms histograms(const RgbaView& img) {
  Histograms h;
  if (!img.data || img.width <= 0 || img.height <= 0) {
    for (auto& st : h.stats) st.min = 0;
    return h;
  }
  std::array<double, kChannels> sum{}, sum2{};
  for (int y = 0; y < img.height; ++y) {
    for (int x = 0; x < img.width; ++x) {
      const uint8_t* p = px(img, x, y);
      const int l = static_cast<int>(std::lround(luma_of(p[0], p[1], p[2])));
      const int vals[kChannels] = {p[0], p[1], p[2], p[3], std::clamp(l, 0, 255)};
      for (int c = 0; c < kChannels; ++c) {
        ++h.bins[static_cast<size_t>(c)][static_cast<size_t>(vals[c])];
        sum[static_cast<size_t>(c)] += vals[c];
        sum2[static_cast<size_t>(c)] += double(vals[c]) * vals[c];
      }
      if (p[3] == 0) ++h.transparent;
      else if (p[3] < 255) ++h.translucent;
    }
  }
  h.pixels = static_cast<uint64_t>(img.width) * img.height;
  const double n = double(h.pixels);
  for (int c = 0; c < kChannels; ++c) {
    ChannelStats& st = h.stats[static_cast<size_t>(c)];
    st.mean = sum[static_cast<size_t>(c)] / n;
    st.stddev = std::sqrt(std::max(0.0, sum2[static_cast<size_t>(c)] / n - st.mean * st.mean));
    const auto& bins = h.bins[static_cast<size_t>(c)];
    uint64_t acc = 0;
    bool got01 = false, got99 = false;
    for (int v = 0; v < 256; ++v) {
      if (bins[static_cast<size_t>(v)]) {
        st.min = std::min(st.min, v);
        st.max = std::max(st.max, v);
      }
      acc += bins[static_cast<size_t>(v)];
      if (!got01 && double(acc) >= 0.01 * n) {
        st.p01 = v;
        got01 = true;
      }
      if (!got99 && double(acc) >= 0.99 * n) {
        st.p99 = v;
        got99 = true;
      }
    }
  }
  return h;
}

double histogram_js(const Histograms& a, const Histograms& b, Channel channel) {
  if (!a.pixels || !b.pixels) return 0;
  const auto& ha = a.bins[static_cast<size_t>(channel)];
  const auto& hb = b.bins[static_cast<size_t>(channel)];
  double js = 0;
  for (size_t i = 0; i < 256; ++i) {
    const double p = ha[i] / double(a.pixels), q = hb[i] / double(b.pixels), m = 0.5 * (p + q);
    if (p > 0) js += 0.5 * p * std::log2(p / m);
    if (q > 0) js += 0.5 * q * std::log2(q / m);
  }
  return std::clamp(js, 0.0, 1.0);
}

std::vector<uint8_t> channel_image(const RgbaView& img, Channel channel, bool tinted) {
  std::vector<uint8_t> out;
  if (!img.data || img.width <= 0 || img.height <= 0) return out;
  out.resize(static_cast<size_t>(img.width) * img.height * 4);
  for (int y = 0; y < img.height; ++y) {
    for (int x = 0; x < img.width; ++x) {
      const uint8_t* p = px(img, x, y);
      const uint8_t v = channel == Channel::Luma
                            ? static_cast<uint8_t>(std::clamp<long>(std::lround(luma_of(p[0], p[1], p[2])), 0, 255))
                            : p[static_cast<int>(channel)];
      uint8_t* o = &out[(static_cast<size_t>(y) * img.width + x) * 4];
      if (tinted && channel <= Channel::B) {
        o[0] = channel == Channel::R ? v : 0;
        o[1] = channel == Channel::G ? v : 0;
        o[2] = channel == Channel::B ? v : 0;
      } else {
        o[0] = o[1] = o[2] = v;
      }
      o[3] = 255;
    }
  }
  return out;
}

std::array<uint8_t, 3> inferno(double t) {
  static const double stops[9][3] = {{0, 0, 4},      {31, 12, 72},   {85, 15, 109},  {136, 34, 106}, {186, 54, 85},
                                     {227, 89, 51},  {249, 140, 10}, {249, 201, 50}, {252, 255, 164}};
  if (!(t > 0)) t = 0;
  if (t > 1) t = 1;
  const double f = t * 8;
  const int i = std::min(7, static_cast<int>(f));
  const double u = f - i;
  std::array<uint8_t, 3> c{};
  for (int k = 0; k < 3; ++k) {
    c[static_cast<size_t>(k)] = static_cast<uint8_t>(std::lround(stops[i][k] + u * (stops[i + 1][k] - stops[i][k])));
  }
  return c;
}

std::vector<uint8_t> diff_heatmap(const RgbaView& a, const RgbaView& b, double gain, DiffStats* stats) {
  const DiffStats st = abs_diff(a, b, 1, nullptr, true);
  if (stats) *stats = st;
  std::vector<uint8_t> out;
  if (!st.width) return out;
  gain = gain > 0 ? gain : 1;
  out.resize(static_cast<size_t>(st.width) * st.height * 4);
  for (int y = 0; y < st.height; ++y) {
    for (int x = 0; x < st.width; ++x) {
      const uint8_t* pa = px(a, x, y);
      const uint8_t* pb = px(b, x, y);
      int d = 0;
      for (int c = 0; c < 4; ++c) d = std::max(d, std::abs(int(pa[c]) - int(pb[c])));  // alpha counts too
      const auto col = inferno(std::min(1.0, d * gain / 255.0));
      uint8_t* o = &out[(static_cast<size_t>(y) * st.width + x) * 4];
      o[0] = col[0];
      o[1] = col[1];
      o[2] = col[2];
      o[3] = 255;
    }
  }
  return out;
}

std::vector<uint8_t> over_checker(const RgbaView& img, int cell) {
  std::vector<uint8_t> out;
  if (!img.data || img.width <= 0 || img.height <= 0) return out;
  cell = std::max(1, cell);
  out.resize(static_cast<size_t>(img.width) * img.height * 4);
  for (int y = 0; y < img.height; ++y) {
    for (int x = 0; x < img.width; ++x) {
      const uint8_t* p = px(img, x, y);
      const int bg = ((x / cell + y / cell) % 2) ? 200 : 120;
      uint8_t* o = &out[(static_cast<size_t>(y) * img.width + x) * 4];
      for (int c = 0; c < 3; ++c) o[c] = static_cast<uint8_t>((p[c] * p[3] + bg * (255 - p[3]) + 127) / 255);
      o[3] = 255;
    }
  }
  return out;
}

}  // namespace rp::dashboard::research::bench
