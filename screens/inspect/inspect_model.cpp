// Qt-free C++17 core for the native dashboard Inspect screen (#224). See inspect_model.hpp.
#include "inspect_model.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <map>
#include <optional>

namespace rp::dashboard::inspect {

namespace {

constexpr int kChangedThreshold = 8;

// float math mirrors the web Float32Array pipelines.
float on_white(int c, int a) { return a == 255 ? static_cast<float>(c) : (c * a + 255.0f * (255 - a)) / 255.0f; }

std::vector<float> flat_rgb(const Img& img) {
  const std::size_t n = static_cast<std::size_t>(img.width) * img.height;
  std::vector<float> out(n * 3);
  for (std::size_t i = 0; i < n; ++i) {
    const int a = img.data[i * 4 + 3];
    out[i * 3] = on_white(img.data[i * 4], a);
    out[i * 3 + 1] = on_white(img.data[i * 4 + 1], a);
    out[i * 3 + 2] = on_white(img.data[i * 4 + 2], a);
  }
  return out;
}

std::vector<float> luma_of(const std::vector<float>& rgb) {
  const std::size_t n = rgb.size() / 3;
  std::vector<float> out(n);
  for (std::size_t i = 0; i < n; ++i) {
    out[i] = 0.2126f * rgb[i * 3] + 0.7152f * rgb[i * 3 + 1] + 0.0722f * rgb[i * 3 + 2];
  }
  return out;
}

std::vector<float> prewitt_magnitude(const std::vector<float>& g, int w, int h) {
  std::vector<float> out(static_cast<std::size_t>(w) * h);
  for (int y = 0; y < h; ++y) {
    const int y0 = std::max(0, y - 1) * w;
    const int y1 = y * w;
    const int y2 = std::min(h - 1, y + 1) * w;
    for (int x = 0; x < w; ++x) {
      const int xm = std::max(0, x - 1);
      const int xp = std::min(w - 1, x + 1);
      const float gx =
          (g[y0 + xp] + g[y1 + xp] + g[y2 + xp] - g[y0 + xm] - g[y1 + xm] - g[y2 + xm]) / 3.0f;
      const float gy =
          (g[y2 + xm] + g[y2 + x] + g[y2 + xp] - g[y0 + xm] - g[y0 + x] - g[y0 + xp]) / 3.0f;
      out[y1 + x] = std::sqrt(gx * gx + gy * gy);
    }
  }
  return out;
}

float ssim_luma(const std::vector<float>& a, const std::vector<float>& b, int w, int h) {
  constexpr int kWin = 8;
  constexpr int kStride = 4;
  const float c1 = 0.01f * 0.01f * 255.0f * 255.0f;
  const float c2 = 0.03f * 0.03f * 255.0f * 255.0f;
  const int ww = std::min(kWin, w);
  const int wh = std::min(kWin, h);
  const float cnt = static_cast<float>(ww * wh);
  float total = 0.0f;
  int windows = 0;
  for (int y = 0; y + wh <= h; y += kStride) {
    for (int x = 0; x + ww <= w; x += kStride) {
      float sa = 0, sb = 0, saa = 0, sbb = 0, sab = 0;
      for (int j = 0; j < wh; ++j) {
        std::size_t p = static_cast<std::size_t>(y + j) * w + x;
        for (int i = 0; i < ww; ++i, ++p) {
          const float va = a[p];
          const float vb = b[p];
          sa += va;
          sb += vb;
          saa += va * va;
          sbb += vb * vb;
          sab += va * vb;
        }
      }
      const float ma = sa / cnt;
      const float mb = sb / cnt;
      const float va = std::max(0.0f, saa / cnt - ma * ma);
      const float vb = std::max(0.0f, sbb / cnt - mb * mb);
      const float cov = sab / cnt - ma * mb;
      total += ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2));
      ++windows;
    }
  }
  return windows > 0 ? total / windows : 1.0f;
}

float gmsd_luma(const std::vector<float>& a, const std::vector<float>& b, int w, int h) {
  constexpr float kC = 170.0f;
  const int dw = std::max(1, w / 2);
  const int dh = std::max(1, h / 2);
  auto down = [&](const std::vector<float>& g) {
    std::vector<float> o(static_cast<std::size_t>(dw) * dh);
    for (int y = 0; y < dh; ++y) {
      const int y0 = std::min(h - 1, 2 * y) * w;
      const int y1 = std::min(h - 1, 2 * y + 1) * w;
      for (int x = 0; x < dw; ++x) {
        const int x0 = std::min(w - 1, 2 * x);
        const int x1 = std::min(w - 1, 2 * x + 1);
        o[static_cast<std::size_t>(y) * dw + x] =
            (g[y0 + x0] + g[y0 + x1] + g[y1 + x0] + g[y1 + x1]) / 4.0f;
      }
    }
    return o;
  };
  const std::vector<float> m1 = prewitt_magnitude(down(a), dw, dh);
  const std::vector<float> m2 = prewitt_magnitude(down(b), dw, dh);
  const std::size_t n = m1.size();
  float sum = 0;
  std::vector<float> gms(n);
  for (std::size_t i = 0; i < n; ++i) {
    const float v = (2 * m1[i] * m2[i] + kC) / (m1[i] * m1[i] + m2[i] * m2[i] + kC);
    gms[i] = v;
    sum += v;
  }
  const float mean = sum / static_cast<float>(n);
  float acc = 0;
  for (std::size_t i = 0; i < n; ++i) {
    const float d = gms[i] - mean;
    acc += d * d;
  }
  return std::sqrt(acc / static_cast<float>(n));
}

float linear_lut(int i) {
  static std::vector<float> table;
  if (table.empty()) {
    table.resize(256);
    for (int v = 0; v < 256; ++v) {
      const float c = v / 255.0f;
      table[v] = c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f);
    }
  }
  return table[std::clamp(i, 0, 255)];
}

constexpr float kXn = 0.95047f;
constexpr float kZn = 1.08883f;

float lab_f(float t) { return t > 216.0f / 24389.0f ? std::cbrt(t) : (24389.0f / 27.0f * t + 16.0f) / 116.0f; }

void to_lab(float r, float g, float b, float out[3]) {
  const float lr = linear_lut(static_cast<int>(std::lround(r)));
  const float lg = linear_lut(static_cast<int>(std::lround(g)));
  const float lb = linear_lut(static_cast<int>(std::lround(b)));
  const float x = 0.4124564f * lr + 0.3575761f * lg + 0.1804375f * lb;
  const float y = 0.2126729f * lr + 0.7151522f * lg + 0.0721750f * lb;
  const float z = 0.0193339f * lr + 0.1191920f * lg + 0.9503041f * lb;
  const float fx = lab_f(x / kXn);
  const float fy = lab_f(y);
  const float fz = lab_f(z / kZn);
  out[0] = 116.0f * fy - 16.0f;
  out[1] = 500.0f * (fx - fy);
  out[2] = 200.0f * (fy - fz);
}

std::string hex2(int v) {
  char buf[8];
  std::snprintf(buf, sizeof(buf), "%02x", std::clamp(v, 0, 255));
  return buf;
}

}  // namespace

bool same_size(const Img& a, const Img& b) { return a.width == b.width && a.height == b.height; }

std::string ref_text(const InspectRef& ref) { return ref.root + ":" + ref.path; }

std::optional<InspectRef> parse_ref(const std::string& raw) {
  if (raw.empty()) return std::nullopt;
  const size_t at = raw.find(':');
  if (at == std::string::npos || at == 0 || at == raw.size() - 1) return std::nullopt;
  return InspectRef{raw.substr(0, at), raw.substr(at + 1)};
}

std::string build_inspect_hash(const std::optional<InspectRef>& a, const std::optional<InspectRef>& b,
                               const std::string& worktree) {
  std::string query;
  auto append = [&](const char* key, const std::string& value) {
    if (!query.empty()) query += "&";
    query += std::string(key) + "=" + value;
  };
  if (a) append("a", ref_text(*a));
  if (b) append("b", ref_text(*b));
  if (!worktree.empty()) append("worktree", worktree);
  return std::string("#/inspect") + (query.empty() ? "" : "?" + query);
}

InspectHash parse_inspect_hash(const std::string& hash) {
  InspectHash out;
  std::string text = hash;
  if (!text.empty() && text[0] == '#') text = text.substr(1);
  if (!text.empty() && text[0] == '/') text = text.substr(1);
  const size_t q = text.find('?');
  if (q == std::string::npos) return out;
  const std::string query = text.substr(q + 1);
  size_t pos = 0;
  while (pos <= query.size()) {
    const size_t amp = query.find('&', pos);
    const std::string pair = query.substr(pos, amp == std::string::npos ? std::string::npos : amp - pos);
    const size_t eq = pair.find('=');
    if (eq != std::string::npos) {
      const std::string key = pair.substr(0, eq);
      const std::string value = pair.substr(eq + 1);
      if (key == "a") out.a = parse_ref(value);
      else if (key == "b") out.b = parse_ref(value);
      else if (key == "worktree") out.worktree = value;
    }
    if (amp == std::string::npos) break;
    pos = amp + 1;
  }
  return out;
}

const std::vector<std::pair<Mode, std::string>>& all_modes() {
  static const std::vector<std::pair<Mode, std::string>> modes = {
      {Mode::Side, "Side by side"}, {Mode::Swipe, "Swipe"},     {Mode::Blink, "Blink"},
      {Mode::Diff, "Difference"},   {Mode::Edges, "Edges"},     {Mode::AOnly, "A only"},
      {Mode::BOnly, "B only"},
  };
  return modes;
}

std::string mode_id(Mode mode) {
  switch (mode) {
    case Mode::Side: return "side";
    case Mode::Swipe: return "swipe";
    case Mode::Blink: return "blink";
    case Mode::Diff: return "diff";
    case Mode::Edges: return "edges";
    case Mode::AOnly: return "a";
    case Mode::BOnly: return "b";
  }
  return "side";
}

std::optional<Mode> parse_mode(const std::string& id) {
  for (const auto& [mode, label] : all_modes()) {
    (void)label;
    if (mode_id(mode) == id) return mode;
  }
  return std::nullopt;
}

Mode next_mode(Mode current, int step) {
  const auto& modes = all_modes();
  int index = 0;
  for (size_t i = 0; i < modes.size(); ++i) {
    if (modes[i].first == current) index = static_cast<int>(i);
  }
  const int next = (index + step) % static_cast<int>(modes.size());
  return modes[next < 0 ? next + static_cast<int>(modes.size()) : next].first;
}

int panel_count(Mode mode) { return mode == Mode::Side ? 2 : 1; }

std::string diff_style_id(DiffStyle style) {
  switch (style) {
    case DiffStyle::Heatmap: return "heatmap";
    case DiffStyle::AbsDiff: return "abs";
  }
  return "heatmap";
}

std::optional<DiffStyle> parse_diff_style(const std::string& id) {
  if (id == "heatmap") return DiffStyle::Heatmap;
  if (id == "abs") return DiffStyle::AbsDiff;
  return std::nullopt;
}

std::string edge_style_id(EdgeStyle style) {
  switch (style) {
    case EdgeStyle::Overlay: return "overlay";
    case EdgeStyle::Diff: return "diff";
    case EdgeStyle::A: return "a";
    case EdgeStyle::B: return "b";
  }
  return "overlay";
}

std::optional<EdgeStyle> parse_edge_style(const std::string& id) {
  if (id == "overlay") return EdgeStyle::Overlay;
  if (id == "diff") return EdgeStyle::Diff;
  if (id == "a") return EdgeStyle::A;
  if (id == "b") return EdgeStyle::B;
  return std::nullopt;
}

int clamp_blink_interval_ms(int ms) {
  return std::clamp(ms, kBlinkIntervalMinMs, kBlinkIntervalMaxMs);
}

bool blink_shows_b(int elapsed_ms, int interval_ms) {
  const int step = clamp_blink_interval_ms(interval_ms);
  const int clamped_elapsed = std::max(0, elapsed_ms);
  return ((clamped_elapsed / step) % 2) == 1;
}

int swipe_split_column(int width, double ratio) {
  if (width <= 0) return 0;
  const double r = std::clamp(ratio, 0.0, 1.0);
  return std::clamp(static_cast<int>(std::lround(static_cast<double>(width) * r)), 0, width);
}

double swipe_ratio_from_x(double x, int width) {
  if (width <= 0) return 0.5;
  return std::clamp(x / static_cast<double>(width), 0.0, 1.0);
}

bool hit_test_swipe_divider(double x, int width, double ratio, double tolerance_px) {
  if (width <= 0) return false;
  const int split = swipe_split_column(width, ratio);
  return std::fabs(x - static_cast<double>(split)) <= std::max(0.0, tolerance_px);
}

double clamp_zoom(double zoom) { return std::min(kZoomMax, std::max(kZoomMin, zoom)); }

View fit_view(double vw, double vh, double iw, double ih) {
  if (iw <= 0 || ih <= 0 || vw <= 0 || vh <= 0) return View{1.0, 0.0, 0.0};
  const double zoom = clamp_zoom(std::min(vw / iw, vh / ih));
  return View{zoom, (vw - iw * zoom) / 2.0, (vh - ih * zoom) / 2.0};
}

View actual_view(double vw, double vh, double iw, double ih) {
  return View{1.0, (vw - iw) / 2.0, (vh - ih) / 2.0};
}

View zoom_at(View view, double factor, double cx, double cy) {
  const double zoom = clamp_zoom(view.zoom * factor);
  const double k = zoom / view.zoom;
  return View{zoom, cx - (cx - view.x) * k, cy - (cy - view.y) * k};
}

View pan_by(View view, double dx, double dy) {
  view.x += dx;
  view.y += dy;
  return view;
}

std::pair<int, int> screen_to_image(const View& view, double sx, double sy) {
  return {static_cast<int>(std::floor((sx - view.x) / view.zoom)),
          static_cast<int>(std::floor((sy - view.y) / view.zoom))};
}

double wheel_factor(double delta_y) { return std::exp(-std::min(200.0, std::max(-200.0, delta_y)) * 0.0015); }

std::optional<Px> pixel_at(const Img& img, double x, double y) {
  const int xi = static_cast<int>(std::floor(x));
  const int yi = static_cast<int>(std::floor(y));
  if (xi < 0 || yi < 0 || xi >= img.width || yi >= img.height) return std::nullopt;
  const std::size_t i = (static_cast<std::size_t>(yi) * img.width + xi) * 4;
  Px px;
  px.r = img.data[i];
  px.g = img.data[i + 1];
  px.b = img.data[i + 2];
  px.a = img.data[i + 3];
  px.hex = "#" + hex2(px.r) + hex2(px.g) + hex2(px.b);
  return px;
}

std::string pixel_text(const std::optional<Px>& px) {
  if (!px) return "outside";
  return std::to_string(px->r) + "," + std::to_string(px->g) + "," + std::to_string(px->b) + "," +
         std::to_string(px->a) + " " + px->hex;
}

std::optional<ChannelDiff> channel_diff(const std::optional<Px>& a, const std::optional<Px>& b) {
  if (!a || !b) return std::nullopt;
  return ChannelDiff{std::abs(a->r - b->r), std::abs(a->g - b->g), std::abs(a->b - b->b),
                     std::abs(a->a - b->a)};
}

const std::vector<std::string>& score_labels() {
  static const std::vector<std::string> labels = {"0 unusable", "1 poor", "2 acceptable", "3 good",
                                                  "4 excellent"};
  return labels;
}

std::string rating_note(const std::optional<InspectRef>& a, const std::string& mode,
                        const std::string& note) {
  std::string head = "Inspect pair, A=" + (a ? ref_text(*a) : "none") + " (rated image is B; " + mode + ")";
  // Web: note.trim() — both ends.
  const size_t first = note.find_first_not_of(" \t\r\n");
  const size_t last = note.find_last_not_of(" \t\r\n");
  const std::string tail = first == std::string::npos ? "" : note.substr(first, last - first + 1);
  std::string out = tail.empty() ? head : head + ". " + tail;
  if (out.size() > 2000) out.resize(2000);
  return out;
}

bool diff_metrics(const Img& a, const Img& b, DiffMetrics& out) {
  if (!same_size(a, b)) return false;
  const int w = a.width;
  const int h = a.height;
  const std::size_t n = static_cast<std::size_t>(w) * h;
  if (n == 0) {
    out = DiffMetrics{};
    return true;
  }
  const std::vector<float> ra = flat_rgb(a);
  const std::vector<float> rb = flat_rgb(b);
  double abs_sum = 0;
  double sq_sum = 0;
  std::size_t changed = 0;
  double de_sum = 0;
  for (std::size_t i = 0; i < n; ++i) {
    const double dr = std::fabs(ra[i * 3] - rb[i * 3]);
    const double dg = std::fabs(ra[i * 3 + 1] - rb[i * 3 + 1]);
    const double db = std::fabs(ra[i * 3 + 2] - rb[i * 3 + 2]);
    abs_sum += dr + dg + db;
    sq_sum += dr * dr + dg * dg + db * db;
    if (std::max({dr, dg, db}) > kChangedThreshold) ++changed;
    if (dr + dg + db == 0) continue;
    float la[3], lb[3];
    to_lab(ra[i * 3], ra[i * 3 + 1], ra[i * 3 + 2], la);
    to_lab(rb[i * 3], rb[i * 3 + 1], rb[i * 3 + 2], lb);
    const double dl = la[0] - lb[0];
    const double da = la[1] - lb[1];
    const double dbb = la[2] - lb[2];
    de_sum += std::sqrt(dl * dl + da * da + dbb * dbb);
  }
  const double mse = sq_sum / (n * 3);
  out.mae = abs_sum / (n * 3);
  out.psnr = mse == 0 ? 99.0 : std::min(99.0, 10.0 * std::log10((255.0 * 255.0) / mse));
  const std::vector<float> ga = luma_of(ra);
  const std::vector<float> gb = luma_of(rb);
  out.ssim = ssim_luma(ga, gb, w, h);
  out.gmsd = gmsd_luma(ga, gb, w, h);
  out.delta_e = de_sum / n;
  out.changed_pct = (static_cast<double>(changed) / n) * 100.0;
  return true;
}

Img sobel_edges(const Img& img) {
  const int w = img.width;
  const int h = img.height;
  const std::vector<float> g = luma_of(flat_rgb(img));
  std::vector<float> mag(static_cast<std::size_t>(w) * h);
  float max = 0;
  for (int y = 0; y < h; ++y) {
    const int y0 = std::max(0, y - 1) * w;
    const int y1 = y * w;
    const int y2 = std::min(h - 1, y + 1) * w;
    for (int x = 0; x < w; ++x) {
      const int xm = std::max(0, x - 1);
      const int xp = std::min(w - 1, x + 1);
      const float gx =
          g[y0 + xp] + 2 * g[y1 + xp] + g[y2 + xp] - g[y0 + xm] - 2 * g[y1 + xm] - g[y2 + xm];
      const float gy =
          g[y2 + xm] + 2 * g[y2 + x] + g[y2 + xp] - g[y0 + xm] - 2 * g[y0 + x] - g[y0 + xp];
      const float m = std::sqrt(gx * gx + gy * gy);
      mag[y1 + x] = m;
      if (m > max) max = m;
    }
  }
  Img out;
  out.width = w;
  out.height = h;
  out.data.resize(static_cast<std::size_t>(w) * h * 4);
  const float k = max > 0 ? 255.0f / max : 0.0f;
  for (std::size_t i = 0; i < mag.size(); ++i) {
    const auto v = static_cast<std::uint8_t>(std::lround(mag[i] * k));
    out.data[i * 4] = v;
    out.data[i * 4 + 1] = v;
    out.data[i * 4 + 2] = v;
    out.data[i * 4 + 3] = 255;
  }
  return out;
}

Img edge_overlay(const Img& edges_a, const Img& edges_b) {
  if (!same_size(edges_a, edges_b) || edges_a.width <= 0 || edges_a.height <= 0) return {};
  const int w = edges_a.width;
  const int h = edges_a.height;
  Img out;
  out.width = w;
  out.height = h;
  out.data.resize(static_cast<std::size_t>(w) * h * 4);
  const std::size_t n = static_cast<std::size_t>(w) * h;
  for (std::size_t i = 0; i < n; ++i) {
    const std::size_t p = i * 4;
    const int ea = edges_a.data[p];
    const int eb = edges_b.data[p];
    const int shared = std::min(ea, eb);
    const int only_a = std::max(0, ea - eb);
    const int only_b = std::max(0, eb - ea);
    const int base = static_cast<int>(std::lround(shared * 0.55));
    out.data[p] = static_cast<std::uint8_t>(std::min(255, base + only_b));
    out.data[p + 1] = static_cast<std::uint8_t>(
        std::min(255, base + static_cast<int>(std::lround(only_a * 0.9)) + static_cast<int>(std::lround(only_b * 0.3))));
    out.data[p + 2] = static_cast<std::uint8_t>(
        std::min(255, base + only_a + static_cast<int>(std::lround(only_b * 0.43))));
    out.data[p + 3] = 255;
  }
  return out;
}

Img edge_diff(const Img& edges_a, const Img& edges_b) {
  if (!same_size(edges_a, edges_b) || edges_a.width <= 0 || edges_a.height <= 0) return {};
  const int w = edges_a.width;
  const int h = edges_a.height;
  Img out;
  out.width = w;
  out.height = h;
  out.data.resize(static_cast<std::size_t>(w) * h * 4);
  const std::size_t n = static_cast<std::size_t>(w) * h;
  for (std::size_t i = 0; i < n; ++i) {
    const std::size_t p = i * 4;
    const auto d = static_cast<std::uint8_t>(std::abs(edges_a.data[p] - edges_b.data[p]));
    out.data[p] = d;
    out.data[p + 1] = d;
    out.data[p + 2] = d;
    out.data[p + 3] = 255;
  }
  return out;
}

Img diff_heatmap(const Img& a, const Img& b, double gain) {
  const int w = a.width;
  const int h = a.height;
  Img out;
  out.width = w;
  out.height = h;
  out.data.assign(static_cast<std::size_t>(w) * h * 4, 0);
  if (!same_size(a, b)) return out;
  const std::vector<float> ra = flat_rgb(a);
  const std::vector<float> rb = flat_rgb(b);
  const std::size_t n = static_cast<std::size_t>(w) * h;
  const double use_gain = gain <= 0 ? 4.0 : gain;
  for (std::size_t i = 0; i < n; ++i) {
    const double d = std::max({std::fabs(ra[i * 3] - rb[i * 3]), std::fabs(ra[i * 3 + 1] - rb[i * 3 + 1]),
                               std::fabs(ra[i * 3 + 2] - rb[i * 3 + 2])});
    if (d == 0) continue;
    const double t = std::min(1.0, (d / 255.0) * use_gain);
    double r, g, bl;
    if (t < 0.5) {
      const double u = t * 2;
      r = 255 * u;
      g = 255 * u;
      bl = 255 * (1 - u);
    } else {
      const double u = (t - 0.5) * 2;
      r = 255;
      g = 255 * (1 - u);
      bl = 0;
    }
    out.data[i * 4] = static_cast<std::uint8_t>(std::lround(r));
    out.data[i * 4 + 1] = static_cast<std::uint8_t>(std::lround(g));
    out.data[i * 4 + 2] = static_cast<std::uint8_t>(std::lround(bl));
    out.data[i * 4 + 3] = 255;
  }
  return out;
}

Img diff_abs(const Img& a, const Img& b, double gain) {
  const int w = a.width;
  const int h = a.height;
  Img out;
  out.width = w;
  out.height = h;
  out.data.assign(static_cast<std::size_t>(w) * h * 4, 0);
  if (!same_size(a, b) || w <= 0 || h <= 0) return out;
  const std::vector<float> ra = flat_rgb(a);
  const std::vector<float> rb = flat_rgb(b);
  const std::size_t n = static_cast<std::size_t>(w) * h;
  const double use_gain = gain <= 0 ? 4.0 : gain;
  for (std::size_t i = 0; i < n; ++i) {
    const double dr = std::fabs(ra[i * 3] - rb[i * 3]) * use_gain;
    const double dg = std::fabs(ra[i * 3 + 1] - rb[i * 3 + 1]) * use_gain;
    const double db = std::fabs(ra[i * 3 + 2] - rb[i * 3 + 2]) * use_gain;
    out.data[i * 4] = static_cast<std::uint8_t>(std::clamp<long>(std::lround(dr), 0, 255));
    out.data[i * 4 + 1] = static_cast<std::uint8_t>(std::clamp<long>(std::lround(dg), 0, 255));
    out.data[i * 4 + 2] = static_cast<std::uint8_t>(std::clamp<long>(std::lround(db), 0, 255));
    out.data[i * 4 + 3] = 255;
  }
  return out;
}

Img fit_to_size(const Img& img, int width, int height) {
  Img out;
  out.width = width;
  out.height = height;
  out.data.assign(static_cast<std::size_t>(width) * height * 4, 0);
  if (img.width <= 0 || img.height <= 0) return out;
  for (int y = 0; y < height; ++y) {
    const int sy = std::min(img.height - 1, static_cast<int>(((y + 0.5) * img.height) / height));
    for (int x = 0; x < width; ++x) {
      const int sx = std::min(img.width - 1, static_cast<int>(((x + 0.5) * img.width) / width));
      const std::size_t s = (static_cast<std::size_t>(sy) * img.width + sx) * 4;
      const std::size_t d = (static_cast<std::size_t>(y) * width + x) * 4;
      out.data[d] = img.data[s];
      out.data[d + 1] = img.data[s + 1];
      out.data[d + 2] = img.data[s + 2];
      out.data[d + 3] = img.data[s + 3];
    }
  }
  return out;
}

namespace {

bool is_valid_img(const Img& img) {
  return img.width > 0 && img.height > 0 &&
         img.data.size() >= static_cast<std::size_t>(img.width) * static_cast<std::size_t>(img.height) * 4;
}

Img align_b_to_a(const Img& a, const Img& b) {
  if (!is_valid_img(b)) return {};
  if (!is_valid_img(a) || same_size(a, b)) return b;
  return fit_to_size(b, a.width, a.height);
}

}  // namespace

Img compose_side_by_side(const Img& a, const Img& b) {
  if (!is_valid_img(a) && !is_valid_img(b)) return {};
  const int w = is_valid_img(a) ? a.width : b.width;
  const int h = is_valid_img(a) ? a.height : b.height;
  const Img b_fit = is_valid_img(a) ? align_b_to_a(a, b) : b;

  Img out;
  out.width = w * 2;
  out.height = h;
  out.data.assign(static_cast<std::size_t>(out.width) * static_cast<std::size_t>(h) * 4, 0);
  for (int y = 0; y < h; ++y) {
    for (int x = 0; x < w; ++x) {
      const std::size_t src = (static_cast<std::size_t>(y) * w + x) * 4;
      const std::size_t dst_l = (static_cast<std::size_t>(y) * out.width + x) * 4;
      const std::size_t dst_r = (static_cast<std::size_t>(y) * out.width + (w + x)) * 4;
      if (is_valid_img(a)) {
        for (int c = 0; c < 4; ++c) out.data[dst_l + c] = a.data[src + c];
      } else {
        out.data[dst_l] = 18;
        out.data[dst_l + 1] = 18;
        out.data[dst_l + 2] = 22;
        out.data[dst_l + 3] = 255;
      }
      if (is_valid_img(b_fit)) {
        for (int c = 0; c < 4; ++c) out.data[dst_r + c] = b_fit.data[src + c];
      } else {
        out.data[dst_r] = 18;
        out.data[dst_r + 1] = 18;
        out.data[dst_r + 2] = 22;
        out.data[dst_r + 3] = 255;
      }
    }
  }
  return out;
}

Img compose_swipe(const Img& a, const Img& b, double ratio) {
  if (!is_valid_img(a) && !is_valid_img(b)) return {};
  const int w = is_valid_img(a) ? a.width : b.width;
  const int h = is_valid_img(a) ? a.height : b.height;
  const Img b_fit = is_valid_img(a) ? align_b_to_a(a, b) : b;
  const int split = swipe_split_column(w, ratio);

  Img out;
  out.width = w;
  out.height = h;
  out.data.assign(static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4, 0);
  for (int y = 0; y < h; ++y) {
    for (int x = 0; x < w; ++x) {
      const std::size_t p = (static_cast<std::size_t>(y) * w + x) * 4;
      const Img* pick = (x < split) ? (is_valid_img(a) ? &a : nullptr) : (is_valid_img(b_fit) ? &b_fit : nullptr);
      if (pick) {
        for (int c = 0; c < 4; ++c) out.data[p + c] = pick->data[p + c];
      } else {
        out.data[p] = 18;
        out.data[p + 1] = 18;
        out.data[p + 2] = 22;
        out.data[p + 3] = 255;
      }
    }
  }
  return out;
}

Img compose_blink(const Img& a, const Img& b, bool show_b) {
  if (!is_valid_img(a) && !is_valid_img(b)) return {};
  if (show_b) {
    if (is_valid_img(b)) return is_valid_img(a) ? align_b_to_a(a, b) : b;
    return a;
  }
  if (is_valid_img(a)) return a;
  return b;
}

Img compose_diff(const Img& a, const Img& b, double gain, DiffStyle style, bool dim_underlay,
                 double underlay_alpha) {
  if (!is_valid_img(a) || !is_valid_img(b)) return {};
  const Img b_fit = align_b_to_a(a, b);
  if (style == DiffStyle::AbsDiff) {
    return diff_abs(a, b_fit, gain);
  }
  const Img heat = diff_heatmap(a, b_fit, gain);
  const int w = a.width;
  const int h = a.height;
  const double alpha = dim_underlay ? std::clamp(underlay_alpha, 0.0, 1.0) : 0.0;
  constexpr double kBgR = 18.0;
  constexpr double kBgG = 18.0;
  constexpr double kBgB = 22.0;

  Img out;
  out.width = w;
  out.height = h;
  out.data.resize(static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4);
  const std::size_t n = static_cast<std::size_t>(w) * static_cast<std::size_t>(h);
  for (std::size_t i = 0; i < n; ++i) {
    const std::size_t p = i * 4;
    if (heat.data[p + 3] > 0) {
      out.data[p] = heat.data[p];
      out.data[p + 1] = heat.data[p + 1];
      out.data[p + 2] = heat.data[p + 2];
      out.data[p + 3] = 255;
    } else if (alpha > 0.0) {
      out.data[p] = static_cast<std::uint8_t>(std::lround(kBgR * (1.0 - alpha) + a.data[p] * alpha));
      out.data[p + 1] = static_cast<std::uint8_t>(std::lround(kBgG * (1.0 - alpha) + a.data[p + 1] * alpha));
      out.data[p + 2] = static_cast<std::uint8_t>(std::lround(kBgB * (1.0 - alpha) + a.data[p + 2] * alpha));
      out.data[p + 3] = 255;
    } else {
      out.data[p] = static_cast<std::uint8_t>(kBgR);
      out.data[p + 1] = static_cast<std::uint8_t>(kBgG);
      out.data[p + 2] = static_cast<std::uint8_t>(kBgB);
      out.data[p + 3] = 255;
    }
  }
  return out;
}

Img compose_edges(const Img& a, const Img& b, EdgeStyle style) {
  const bool has_a = is_valid_img(a);
  const bool has_b = is_valid_img(b);
  if (!has_a && !has_b) return {};

  if (style == EdgeStyle::A) return has_a ? sobel_edges(a) : Img{};
  if (style == EdgeStyle::B) {
    if (!has_b) return {};
    return sobel_edges(has_a ? align_b_to_a(a, b) : b);
  }
  if (!has_a) return sobel_edges(b);
  if (!has_b) return sobel_edges(a);

  const Img ea = sobel_edges(a);
  const Img eb = sobel_edges(align_b_to_a(a, b));
  if (style == EdgeStyle::Diff) return edge_diff(ea, eb);
  return edge_overlay(ea, eb);
}

}  // namespace rp::dashboard::inspect
