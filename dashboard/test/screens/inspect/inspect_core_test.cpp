// Unit tests for the Inspect core (inspect_model.cpp). Values asserted here
// were computed from the web implementations (dashboard/src/inspect/*.ts) with
// node; tolerance is used where float32 vs double rounding differs.
#include "screens/inspect/inspect_model.hpp"

#include <cmath>
#include <iostream>
#include <string>

namespace {

int failures = 0;

void expect(bool condition, const std::string& name) {
  if (!condition) {
    std::cerr << "FAIL: " << name << "\n";
    failures++;
  }
}

bool near(double a, double b, double eps = 1e-4) { return std::fabs(a - b) <= eps; }

rp::dashboard::inspect::Img solid(int w, int h, int r, int g, int b, int a = 255) {
  rp::dashboard::inspect::Img img;
  img.width = w;
  img.height = h;
  img.data.resize(static_cast<size_t>(w) * h * 4);
  for (size_t i = 0; i < static_cast<size_t>(w) * h; ++i) {
    img.data[i * 4] = static_cast<std::uint8_t>(r);
    img.data[i * 4 + 1] = static_cast<std::uint8_t>(g);
    img.data[i * 4 + 2] = static_cast<std::uint8_t>(b);
    img.data[i * 4 + 3] = static_cast<std::uint8_t>(a);
  }
  return img;
}

}  // namespace

int main() {
  using namespace rp::dashboard::inspect;

  // Refs and hashes.
  {
    auto ref = parse_ref("concepts:a/b.png");
    expect(ref.has_value() && ref->root == "concepts" && ref->path == "a/b.png", "parse ref");
    expect(ref_text(*ref) == "concepts:a/b.png", "ref text");
    expect(!parse_ref("").has_value() && !parse_ref("nocolon").has_value() && !parse_ref(":x").has_value() &&
               !parse_ref("x:").has_value(),
           "parse ref malformed");
    const std::string hash = build_inspect_hash(InspectRef{"concepts", "a.png"}, InspectRef{"clips", "b.png"}, "wt");
    expect(hash == "#/inspect?a=concepts:a.png&b=clips:b.png&worktree=wt", "build hash");
    expect(build_inspect_hash(std::nullopt, std::nullopt, "") == "#/inspect", "build hash empty");
    const InspectHash parsed = parse_inspect_hash("#/inspect?a=concepts:a.png&b=clips:b.png&worktree=wt");
    expect(parsed.a.has_value() && parsed.b.has_value() && parsed.worktree == "wt", "parse hash");
    const InspectHash bare = parse_inspect_hash("#/inspect");
    expect(!bare.a.has_value() && !bare.b.has_value() && bare.worktree.empty(), "parse hash bare");
  }

  // Modes.
  expect(all_modes().size() == 7, "seven modes");
  expect(mode_id(Mode::AOnly) == "a" && parse_mode("blink") == Mode::Blink, "mode ids");
  expect(!parse_mode("nope").has_value(), "parse mode unknown");
  expect(next_mode(Mode::Side, 1) == Mode::Swipe && next_mode(Mode::Side, -1) == Mode::BOnly,
         "mode cycling wraps");
  expect(panel_count(Mode::Side) == 2 && panel_count(Mode::Diff) == 1, "panel count");

  // View math.
  {
    const View fit = fit_view(800, 600, 400, 400);
    expect(near(fit.zoom, 1.5) && near(fit.x, 100) && near(fit.y, 0), "fit view");
    const View one = actual_view(800, 600, 400, 300);
    expect(near(one.zoom, 1.0) && near(one.x, 200) && near(one.y, 150), "actual view");
    const View zoomed = zoom_at(View{1.0, 0, 0}, 2.0, 100, 100);
    expect(near(zoomed.zoom, 2.0) && near(zoomed.x, -100), "zoom at point");
    expect(clamp_zoom(0.01) == kZoomMin && clamp_zoom(100) == kZoomMax, "zoom clamp");
    const View panned = pan_by(View{1, 5, 5}, 3, -2);
    expect(near(panned.x, 8) && near(panned.y, 3), "pan");
    auto pixel = screen_to_image(View{2.0, 10, 20}, 50, 60);
    expect(pixel.first == 20 && pixel.second == 20, "screen to image");
    expect(near(wheel_factor(0), 1.0) && wheel_factor(200) < 1 && wheel_factor(-200) > 1, "wheel factor");
    const View degenerate = fit_view(0, 600, 400, 400);
    expect(degenerate.zoom == 1.0, "degenerate fit");
  }

  // Pixel probes.
  {
    Img img = solid(4, 4, 10, 20, 30);
    auto px = pixel_at(img, 1.7, 2.2);
    expect(px.has_value() && px->r == 10 && px->g == 20 && px->b == 30 && px->a == 255, "pixel at");
    expect(px.has_value() && px->hex == "#0a141e", "pixel hex");
    expect(!pixel_at(img, -1, 0).has_value() && !pixel_at(img, 0, 4).has_value(), "pixel outside");
    expect(pixel_text(std::nullopt) == "outside", "pixel text outside");
    expect(pixel_text(px) == "10,20,30,255 #0a141e", "pixel text");
    auto d = channel_diff(px, px);
    expect(d.has_value() && d->r == 0 && d->a == 0, "channel diff equal");
    auto other = pixel_at(solid(1, 1, 20, 20, 30), 0, 0);
    d = channel_diff(px, other);
    expect(d.has_value() && d->r == 10, "channel diff");
    expect(!channel_diff(px, std::nullopt).has_value(), "channel diff null");
  }

  // diffMetrics: identical images, single-pixel change, size mismatch.
  {
    Img a = solid(16, 16, 128, 128, 128);
    DiffMetrics metrics;
    expect(diff_metrics(a, a, metrics), "metrics identical ok");
    expect(metrics.mae == 0.0 && metrics.psnr == 99.0 && metrics.ssim == 1.0 && metrics.gmsd == 0.0 &&
               metrics.delta_e == 0.0 && metrics.changed_pct == 0.0,
           "identical metrics");

    Img b = a;
    b.data[(5 * 16 + 5) * 4] = 255;  // one red channel +127
    expect(diff_metrics(a, b, metrics), "metrics changed ok");
    // mae = 127 / (16*16*3) channels total.
    expect(near(metrics.mae, 127.0 / (16.0 * 16.0 * 3.0)), "mae value");
    expect(metrics.psnr < 99 && metrics.psnr > 30, "psnr range");
    expect(near(metrics.changed_pct, 100.0 / 256.0, 1e-6), "changed pct one pixel");
    expect(metrics.ssim > 0.9, "ssim near one for tiny change");
    expect(metrics.gmsd > 0 && metrics.gmsd < 1, "gmsd positive");

    Img other = solid(8, 8, 0, 0, 0);
    expect(!diff_metrics(a, other, metrics), "size mismatch rejected");
  }

  // Semi-transparent pixels composite on white before comparing.
  {
    Img a = solid(2, 2, 0, 0, 0, 0);      // transparent black == white when composited
    Img b = solid(2, 2, 255, 255, 255);   // opaque white
    DiffMetrics metrics;
    expect(diff_metrics(a, b, metrics), "alpha composite ok");
    expect(metrics.mae < 1.0, "transparent black on white matches white");
  }

  // Sobel edges: flat image has no edges; gradient has them.
  {
    Img flat = solid(8, 8, 50, 50, 50);
    Img edges = sobel_edges(flat);
    bool any = false;
    for (auto v : edges.data)
      if (v != 0 && v != 255) any = true;
    expect(!any, "flat sobel empty");
    Img grad;
    grad.width = 8;
    grad.height = 8;
    grad.data.resize(8 * 8 * 4);
    for (int y = 0; y < 8; ++y)
      for (int x = 0; x < 8; ++x) {
        const int v = x * 32;
        const size_t p = (static_cast<size_t>(y) * 8 + x) * 4;
        grad.data[p] = static_cast<std::uint8_t>(v);
        grad.data[p + 1] = static_cast<std::uint8_t>(v);
        grad.data[p + 2] = static_cast<std::uint8_t>(v);
        grad.data[p + 3] = 255;
      }
    Img gedges = sobel_edges(grad);
    expect(gedges.data[(4 * 8 + 4) * 4] > 0, "gradient sobel fires");
  }

  // Edge overlay/diff colour coding.
  {
    Img a = solid(2, 1, 200, 0, 0);
    Img b = solid(2, 1, 0, 0, 200);
    Img overlay = edge_overlay(a, b);
    expect(overlay.data[3] == 255 && overlay.data[7] == 255, "overlay opaque");
    Img diff = edge_diff(a, b);
    expect(diff.data[0] == 200 && diff.data[4] == 200, "edge diff abs");
  }

  // Heatmap ramp: zero diff stays transparent; big diff saturates red.
  {
    Img a = solid(2, 1, 0, 0, 0);
    Img b = solid(2, 1, 0, 0, 0);
    b.data[4] = 255;  // pixel 1 differs in red only
    Img heat = diff_heatmap(a, b, 4.0);
    expect(heat.data[3] == 0, "heatmap zero diff transparent");
    expect(heat.data[4] == 255 && heat.data[5] == 0 && heat.data[6] == 0 && heat.data[7] == 255,
           "heatmap max diff red");
  }

  // fitToSize nearest neighbour.
  {
    Img src = solid(2, 2, 1, 2, 3);
    Img big = fit_to_size(src, 4, 4);
    expect(big.width == 4 && big.height == 4 && big.data[(3 * 4 + 3) * 4] == 1, "fit nearest");
    Img tiny = fit_to_size(src, 1, 1);
    expect(tiny.data[0] == 1 && tiny.data[3] == 255, "fit down");
  }

  // Rating note.
  {
    const InspectRef a{"concepts", "x.png"};
    const std::string note = rating_note(a, "side", "  hands off  ");
    expect(note == "Inspect pair, A=concepts:x.png (rated image is B; side). hands off", "rating note");
    expect(rating_note(std::nullopt, "blink", "") ==
               "Inspect pair, A=none (rated image is B; blink)",
           "rating note empty");
    expect(rating_note(std::nullopt, "side", std::string(2100, 'x')).size() == 2000, "rating note capped");
    expect(score_labels().size() == 5 && score_labels()[4] == "4 excellent", "score labels");
  }

  // -------------------------------------------------------------------------
  // Per-mode Qt-free pixel regression tests on tiny synthetic differing pairs (#249)
  // -------------------------------------------------------------------------

  // 1. Side-by-side mode: left half == A, right half == B (and auto-aligns mismatched B).
  {
    const Img a = solid(8, 6, 200, 40, 20);
    const Img b = solid(4, 3, 20, 80, 220);  // mismatched size: auto-fitted to 8x6
    const Img side = compose_side_by_side(a, b);
    expect(side.width == 16 && side.height == 6, "side-by-side dimensions 2w x h");
    const auto left_px = pixel_at(side, 3, 2);
    const auto right_px = pixel_at(side, 11, 2);
    expect(left_px.has_value() && left_px->r == 200 && left_px->g == 40 && left_px->b == 20,
           "side-by-side left panel pixels match A");
    expect(right_px.has_value() && right_px->r == 20 && right_px->g == 80 && right_px->b == 220,
           "side-by-side right panel pixels match aligned B");
  }

  // 2. Swipe mode: divider split, drag hit-test, pointer-X ratio, and pixel boundary checks.
  {
    const Img a = solid(8, 4, 240, 30, 30);   // red
    const Img b = solid(8, 4, 30, 60, 240);   // blue
    const Img mid = compose_swipe(a, b, 0.5);
    expect(mid.width == 8 && mid.height == 4, "swipe dimensions");
    auto p3 = pixel_at(mid, 3, 1);
    auto p4 = pixel_at(mid, 4, 1);
    expect(p3.has_value() && p3->r == 240 && p3->b == 30, "swipe 50% left of divider shows A");
    expect(p4.has_value() && p4->r == 30 && p4->b == 240, "swipe 50% right of divider shows B");

    // Drag divider left to 25% (split at col 2) and right to 75% (split at col 6).
    const Img left25 = compose_swipe(a, b, 0.25);
    expect(pixel_at(left25, 1, 1)->r == 240 && pixel_at(left25, 2, 1)->b == 240,
           "swipe 25% boundary shifts to col 2");
    const Img right75 = compose_swipe(a, b, 0.75);
    expect(pixel_at(right75, 5, 1)->r == 240 && pixel_at(right75, 6, 1)->b == 240,
           "swipe 75% boundary shifts to col 6");
    // Endpoints 0.0 (all B) and 1.0 (all A).
    expect(pixel_at(compose_swipe(a, b, 0.0), 0, 0)->b == 240, "swipe 0% is all B");
    expect(pixel_at(compose_swipe(a, b, 1.0), 7, 0)->r == 240, "swipe 100% is all A");

    // Divider drag hit-test & coordinate-to-ratio mapping.
    expect(swipe_split_column(400, 0.5) == 200, "swipe split column");
    expect(hit_test_swipe_divider(210.0, 400, 0.5, 18.0), "swipe divider hit inside tolerance");
    expect(!hit_test_swipe_divider(240.0, 400, 0.5, 18.0), "swipe divider miss outside tolerance");
    expect(near(swipe_ratio_from_x(100.0, 400), 0.25), "swipe ratio from pointer x");
    expect(swipe_ratio_from_x(-50.0, 400) == 0.0 && swipe_ratio_from_x(999.0, 400) == 1.0,
           "swipe ratio clamped to [0,1]");
  }

  // 3. Blink mode: interval stepping & pixel flip between differing A and B.
  {
    const Img a = solid(6, 4, 220, 200, 40);
    const Img b = solid(6, 4, 40, 180, 220);
    expect(clamp_blink_interval_ms(10) == kBlinkIntervalMinMs &&
               clamp_blink_interval_ms(9999) == kBlinkIntervalMaxMs,
           "blink interval clamped");
    expect(!blink_shows_b(0, 250) && !blink_shows_b(249, 250) && blink_shows_b(250, 250) &&
               blink_shows_b(499, 250) && !blink_shows_b(500, 250),
           "blink phase alternates every interval_ms");
    const Img frame_a = compose_blink(a, b, blink_shows_b(0, 250));
    const Img frame_b = compose_blink(a, b, blink_shows_b(250, 250));
    const auto pa = pixel_at(frame_a, 2, 2);
    const auto pb = pixel_at(frame_b, 2, 2);
    expect(pa.has_value() && pa->r == 220 && pa->b == 40, "blink phase 0 shows A pixels");
    expect(pb.has_value() && pb->r == 40 && pb->b == 220, "blink phase 1 shows B pixels");
    // Single-image fallback never produces empty frame.
    const Img fallback = compose_blink(a, Img{}, true);
    expect(pixel_at(fallback, 0, 0)->r == 220, "blink falls back to A when B missing");
  }

  // 4. Difference mode: amplified abs diff AND heatmap with dimmed A underlay.
  {
    expect(diff_style_id(DiffStyle::Heatmap) == "heatmap" &&
               parse_diff_style("abs") == DiffStyle::AbsDiff && !parse_diff_style("nope").has_value(),
           "diff style ids");
    Img a = solid(4, 2, 100, 100, 100);
    Img b = a;
    // Pixel (1,0): moderate channel diff (+20 R, +0 G, -10 B).
    b.data[1 * 4 + 0] = 120;
    b.data[1 * 4 + 2] = 90;
    // Pixel (2,0): large channel diff (+80 R).
    b.data[2 * 4 + 0] = 180;

    // 4a. Amplified Abs Diff (|A - B| * gain).
    const Img abs1 = compose_diff(a, b, 1.0, DiffStyle::AbsDiff);
    const Img abs4 = compose_diff(a, b, 4.0, DiffStyle::AbsDiff);
    const Img abs16 = compose_diff(a, b, 16.0, DiffStyle::AbsDiff);
    expect(pixel_at(abs4, 0, 0)->r == 0 && pixel_at(abs4, 0, 0)->g == 0 && pixel_at(abs4, 0, 0)->b == 0,
           "abs diff identical pixel is black");
    expect(pixel_at(abs1, 1, 0)->r == 20 && pixel_at(abs1, 1, 0)->g == 0 && pixel_at(abs1, 1, 0)->b == 10,
           "abs diff 1x exact per-channel delta");
    expect(pixel_at(abs4, 1, 0)->r == 80 && pixel_at(abs4, 1, 0)->g == 0 && pixel_at(abs4, 1, 0)->b == 40,
           "abs diff 4x amplifies linearly");
    expect(pixel_at(abs16, 1, 0)->r == 255 && pixel_at(abs16, 1, 0)->b == 160,
           "abs diff 16x saturates red and amplifies blue");

    // 4b. Heatmap with dimmed A underlay vs dark background, and gain amplification.
    const Img heat_dim = compose_diff(a, b, 1.0, DiffStyle::Heatmap, true, 0.28);
    const Img heat_nodim = compose_diff(a, b, 1.0, DiffStyle::Heatmap, false);
    const Img heat_gain8 = compose_diff(a, b, 8.0, DiffStyle::Heatmap, true, 0.28);
    const auto id_dim = pixel_at(heat_dim, 0, 0);
    const auto id_nodim = pixel_at(heat_nodim, 0, 0);
    expect(id_dim->r > 18 && id_dim->r < 100 && id_dim->a == 255,
           "heatmap identical pixel shows dimmed A underlay");
    expect(id_nodim->r == 18 && id_nodim->g == 18 && id_nodim->b == 22,
           "heatmap identical pixel without underlay is dark canvas");
    // At gain=1, d=20 -> t=20/255 (~0.078) -> cool blue (b > r). At gain=8, d=20 -> t=160/255 (~0.63) -> orange/red (r == 255, b == 0).
    const auto low_g = pixel_at(heat_dim, 1, 0);
    const auto high_g = pixel_at(heat_gain8, 1, 0);
    expect(low_g->b > low_g->r, "heatmap small diff at 1x is blue");
    expect(high_g->r == 255 && high_g->b == 0, "heatmap same small diff amplified at 8x shifts hot");
  }

  // 5. Edges mode: Overlay (Cyan=A, Coral=B, Grey=shared), Edge diff (|A-B|), A-only, B-only.
  {
    expect(edge_style_id(EdgeStyle::Overlay) == "overlay" &&
               parse_edge_style("diff") == EdgeStyle::Diff && !parse_edge_style("bad").has_value(),
           "edge style ids");
    // 12x12 synthetic pair:
    // - Shared horizontal white bar at y=9..11 across both A and B
    // - A-only white block at x=2..4, y=2..5
    // - B-only white block at x=7..9, y=2..5
    Img a = solid(12, 12, 0, 0, 0);
    Img b = solid(12, 12, 0, 0, 0);
    auto set_white = [](Img& img, int x0, int y0, int x1, int y1) {
      for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) {
          const size_t p = (static_cast<size_t>(y) * img.width + x) * 4;
          img.data[p] = img.data[p + 1] = img.data[p + 2] = 255;
        }
    };
    set_white(a, 0, 9, 11, 11);
    set_white(b, 0, 9, 11, 11);
    set_white(a, 2, 2, 4, 5);
    set_white(b, 7, 2, 9, 5);

    const Img ov = compose_edges(a, b, EdgeStyle::Overlay);
    const Img ed = compose_edges(a, b, EdgeStyle::Diff);
    const Img ea = compose_edges(a, b, EdgeStyle::A);
    const Img eb = compose_edges(a, b, EdgeStyle::B);

    // At (2, 3): strong A-only vertical edge -> Cyan in overlay (b > r && g > r), bright in edge diff & A, dark in B.
    const auto ov_a = pixel_at(ov, 2, 3);
    expect(ov_a->b > ov_a->r + 100 && ov_a->g > ov_a->r + 100, "edges overlay A-only edge is cyan");
    expect(pixel_at(ed, 2, 3)->r > 100 && pixel_at(ea, 2, 3)->r > 100 && pixel_at(eb, 2, 3)->r == 0,
           "edges diff/A/B agree on A-only edge");

    // At (7, 3): strong B-only vertical edge -> Coral in overlay (r > g && r > b), bright in edge diff & B, dark in A.
    const auto ov_b = pixel_at(ov, 7, 3);
    expect(ov_b->r > ov_b->g + 100 && ov_b->r > ov_b->b + 80, "edges overlay B-only edge is coral");
    expect(pixel_at(ed, 7, 3)->r > 100 && pixel_at(eb, 7, 3)->r > 100 && pixel_at(ea, 7, 3)->r == 0,
           "edges diff/A/B agree on B-only edge");

    // At (6, 9): shared horizontal edge -> neutral grey in overlay (r == g == b > 0), cancels to 0 in edge diff.
    const auto ov_shared = pixel_at(ov, 6, 9);
    expect(ov_shared->r > 50 && ov_shared->r == ov_shared->g && ov_shared->g == ov_shared->b,
           "edges overlay shared edge is neutral grey");
    expect(pixel_at(ed, 6, 9)->r == 0, "edges diff cancels shared edge to zero");

    // Mismatched sizes in low-level edge_overlay/edge_diff safely return empty instead of OOB.
    expect(edge_overlay(solid(2, 2, 0, 0, 0), solid(3, 3, 0, 0, 0)).data.empty(),
           "edge_overlay guards size mismatch");
    expect(edge_diff(solid(2, 2, 0, 0, 0), solid(3, 3, 0, 0, 0)).data.empty(),
           "edge_diff guards size mismatch");
  }

  if (failures > 0) {
    std::cerr << failures << " inspect core test(s) failed\n";
    return 1;
  }
  std::cout << "inspect core tests passed\n";
  return 0;
}
