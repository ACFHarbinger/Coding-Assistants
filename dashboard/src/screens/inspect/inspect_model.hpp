// Qt-free C++17 core for the native dashboard Inspect screen (#224). Ports the
// pure decision logic of dashboard/src/inspect/helpers.ts and
// dashboard/src/inspect/metrics.ts: hash parsing, view transform math, pixel
// probe formatting and the DOM-free image metrics (MAE, PSNR, SSIM, GMSD,
// deltaE, changedPct, Sobel/Prewitt maps, heatmaps, nearest-neighbour fit).
// The Qt layer owns image decoding (QImage) and painting; this core operates
// on raw RGBA8 buffers exactly like the web Uint8ClampedArray pipelines.
#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::inspect {

// ---------------------------------------------------------------------------
// Image buffers (metrics.ts Img)

struct Img {
  int width = 0;
  int height = 0;
  std::vector<std::uint8_t> data;  // RGBA8 row-major, width*height*4 bytes
};

bool same_size(const Img& a, const Img& b);

// ---------------------------------------------------------------------------
// Refs and hashes (helpers.ts)

struct InspectRef {
  std::string root;
  std::string path;
};
std::string ref_text(const InspectRef& ref);                      // "root:path"
// "root:path"; at must not be first/last. Null when malformed.
std::optional<InspectRef> parse_ref(const std::string& raw);

// #/inspect?a=root:path&b=root:path&worktree=name
std::string build_inspect_hash(const std::optional<InspectRef>& a, const std::optional<InspectRef>& b,
                               const std::string& worktree);
struct InspectHash {
  std::optional<InspectRef> a;
  std::optional<InspectRef> b;
  std::string worktree;
};
InspectHash parse_inspect_hash(const std::string& hash);

// ---------------------------------------------------------------------------
// Modes (helpers.ts MODES)

enum class Mode { Side, Swipe, Blink, Diff, Edges, AOnly, BOnly };
const std::vector<std::pair<Mode, std::string>>& all_modes();  // ordered, labels
std::string mode_id(Mode mode);                                // "side", ...
std::optional<Mode> parse_mode(const std::string& id);
Mode next_mode(Mode current, int step);                        // [ and ] cycling
int panel_count(Mode mode);                                    // side=2, else 1

enum class DiffStyle { Heatmap, AbsDiff };
std::string diff_style_id(DiffStyle style);                    // "heatmap" | "abs"
std::optional<DiffStyle> parse_diff_style(const std::string& id);

enum class EdgeStyle { Overlay, Diff, A, B };
std::string edge_style_id(EdgeStyle style);                    // "overlay" | "diff" | "a" | "b"
std::optional<EdgeStyle> parse_edge_style(const std::string& id);

// Swipe & Blink pure state helpers (#249).
constexpr int kBlinkIntervalMinMs = 100;
constexpr int kBlinkIntervalMaxMs = 3000;
constexpr int kBlinkIntervalDefaultMs = 500;
int clamp_blink_interval_ms(int ms);
bool blink_shows_b(int elapsed_ms, int interval_ms);

int swipe_split_column(int width, double ratio);
double swipe_ratio_from_x(double x, int width);
bool hit_test_swipe_divider(double x, int width, double ratio, double tolerance_px = 18.0);

// ---------------------------------------------------------------------------
// View transform math (helpers.ts View)

constexpr double kZoomMin = 0.05;
constexpr double kZoomMax = 64.0;
double clamp_zoom(double zoom);

struct View {
  double zoom = 1.0;
  double x = 0.0;
  double y = 0.0;
};
View fit_view(double vw, double vh, double iw, double ih);
View actual_view(double vw, double vh, double iw, double ih);
View zoom_at(View view, double factor, double cx, double cy);
View pan_by(View view, double dx, double dy);
// Image-space pixel under the screen point (floored, as in the web).
std::pair<int, int> screen_to_image(const View& view, double sx, double sy);
double wheel_factor(double delta_y);

// ---------------------------------------------------------------------------
// Pixel probes (helpers.ts Px / metrics.ts pixelAt)

struct Px {
  int r = 0, g = 0, b = 0, a = 0;
  std::string hex;  // "#rrggbb"
};
std::optional<Px> pixel_at(const Img& img, double x, double y);
std::string pixel_text(const std::optional<Px>& px);  // "r,g,b,a #hex" | "outside"
struct ChannelDiff {
  int r = 0, g = 0, b = 0, a = 0;
};
std::optional<ChannelDiff> channel_diff(const std::optional<Px>& a, const std::optional<Px>& b);

// ---------------------------------------------------------------------------
// Rating note + verdict body helper (InspectRating.tsx)

const std::vector<std::string>& score_labels();
// "Inspect pair, A=<refText|none> (rated image is B; <mode>). <note>", 2000 chars.
std::string rating_note(const std::optional<InspectRef>& a, const std::string& mode,
                        const std::string& note);

// ---------------------------------------------------------------------------
// Metrics (metrics.ts). All equality-sized-inputs; on mismatch the functions
// return false / empty instead of throwing.

struct DiffMetrics {
  double mae = 0.0;
  double psnr = 99.0;  // 99 when identical, never above 99
  double ssim = 1.0;
  double gmsd = 0.0;
  double delta_e = 0.0;
  double changed_pct = 0.0;
};
bool diff_metrics(const Img& a, const Img& b, DiffMetrics& out);

Img sobel_edges(const Img& img);              // normalised grey RGBA
Img edge_overlay(const Img& edges_a, const Img& edges_b);  // cyan/coral coding
Img edge_diff(const Img& edges_a, const Img& edges_b);     // |a-b| grey
// Blue->yellow->red ramp, transparent where the difference is 0; gain>=1.
Img diff_heatmap(const Img& a, const Img& b, double gain);
// Amplified per-channel |A - B| * gain in RGB on opaque black; gain>=1.
Img diff_abs(const Img& a, const Img& b, double gain);
Img fit_to_size(const Img& img, int width, int height);    // nearest neighbour

// Pure Qt-free per-mode RGBA8 compositors (#249). Auto-aligns B to A when sizes differ.
Img compose_side_by_side(const Img& a, const Img& b);
Img compose_swipe(const Img& a, const Img& b, double ratio);
Img compose_blink(const Img& a, const Img& b, bool show_b);
Img compose_diff(const Img& a, const Img& b, double gain, DiffStyle style = DiffStyle::Heatmap,
                 bool dim_underlay = true, double underlay_alpha = 0.28);
Img compose_edges(const Img& a, const Img& b, EdgeStyle style = EdgeStyle::Overlay);

}  // namespace rp::dashboard::inspect
