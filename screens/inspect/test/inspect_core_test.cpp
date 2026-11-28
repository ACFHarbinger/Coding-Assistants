// Unit tests for the Inspect core (inspect_model.cpp). Values asserted here
// were computed from the web implementations (dashboard/src/inspect/*.ts) with
// node; tolerance is used where float32 vs double rounding differs.
#include "../inspect_model.hpp"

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

  if (failures > 0) {
    std::cerr << failures << " inspect core test(s) failed\n";
    return 1;
  }
  std::cout << "inspect core tests passed\n";
  return 0;
}
