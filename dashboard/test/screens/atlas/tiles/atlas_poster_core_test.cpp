// Qt-free C++17 tests for Lore Atlas poster export geometry, path guards & caption (#297).
#include "screens/atlas/tiles/atlas_poster_model.hpp"

#include <cmath>
#include <filesystem>
#include <iostream>
#include <string>

namespace {

int g_failures = 0;

void check(bool ok, const std::string& what) {
  if (!ok) {
    std::cerr << "ATLAS POSTER CORE FAIL: " << what << "\n";
    ++g_failures;
  }
}

bool near(double a, double b, double eps = 1e-6) { return std::abs(a - b) <= eps; }

using namespace rp::dashboard::atlas_tiles;
using rp::dashboard::atlas::MapView;
using rp::dashboard::atlas::Point2D;
using rp::dashboard::atlas::focus_uv;
using rp::dashboard::atlas::screen_to_uv;

void test_geometry_presets() {
  PosterExportSpec spec;
  spec.viewport_w = 1000;
  spec.viewport_h = 650;
  spec.plate_w = 1672;
  spec.plate_h = 941;
  spec.view = focus_uv(1000.0, 650.0, 1672, 941, 0.598, 0.258, 3.0);
  spec.date_iso = "2026-11-28";
  spec.plate_sha256 = "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be";

  // 2x preset
  spec.preset = PosterSizePreset::Scale2x;
  PosterGeometry g2 = compute_poster_geometry(spec);
  check(g2.valid, "2x geometry valid: " + g2.error);
  check(g2.out_w == 2000 && g2.map_h == 1300 && g2.caption_h >= 36 && g2.out_h == g2.map_h + g2.caption_h,
        "2x dimensions match 2x viewport + caption bar");
  check(near(g2.scale, 2.0), "2x scale is 2.0");
  check(near(g2.plate_pixel_view.zoom, 6.0), "2x plate pixel zoom is view.zoom * 2");

  // 4x preset
  spec.preset = PosterSizePreset::Scale4x;
  PosterGeometry g4 = compute_poster_geometry(spec);
  check(g4.valid, "4x geometry valid: " + g4.error);
  check(g4.out_w == 4000 && g4.map_h == 2600 && g4.out_h == g4.map_h + g4.caption_h,
        "4x dimensions match 4x viewport + caption bar");
  check(near(g4.scale, 4.0), "4x scale is 4.0");
  check(near(g4.plate_pixel_view.zoom, 12.0), "4x plate pixel zoom is view.zoom * 4");

  // Custom preset (16:9 UHD-ish): preserves exact requested output WxH and viewport center UV!
  spec.preset = PosterSizePreset::Custom;
  spec.custom_w = 3840;
  spec.custom_h = 2160;
  PosterGeometry gc = compute_poster_geometry(spec);
  check(gc.valid, "custom 3840x2160 geometry valid: " + gc.error);
  check(gc.out_w == 3840 && gc.out_h == 2160 && gc.map_h + gc.caption_h == 2160,
        "custom dimensions match exact WxH");
  const Point2D orig_center = screen_to_uv(spec.view, 500.0, 325.0, 1672, 941);
  const Point2D custom_center = screen_to_uv(gc.logical_view, gc.logical_w * 0.5,
                                             gc.logical_h * 0.5, 1672, 941);
  check(near(orig_center.x, custom_center.x, 1e-5) && near(orig_center.y, custom_center.y, 1e-5),
        "custom preset preserves exact viewport center UV without aspect distortion");
  check(near(gc.plate_pixel_view.zoom, gc.logical_view.zoom * gc.scale),
        "custom plate pixel zoom equals logical_view.zoom * scale");

  // Guard invalid sizes & >100MP bound.
  PosterExportSpec bad = spec;
  bad.custom_w = 100;
  check(!compute_poster_geometry(bad).valid, "custom width < 320 rejected");
  bad.custom_w = 15000;
  check(!compute_poster_geometry(bad).valid, "custom width > 12000 rejected");
  bad.custom_w = 11000;
  bad.custom_h = 11000;
  check(!compute_poster_geometry(bad).valid, ">100MP poster rejected");
  bad = spec;
  bad.plate_w = 0;
  check(!compute_poster_geometry(bad).valid, "missing plate size rejected");
}

void test_paths_and_guard() {
  const std::filesystem::path repo(RP_ATLAS_REPO_ROOT);
  const std::filesystem::path data("/tmp/rp_test_data_root");
  const auto exp_dir = default_poster_export_dir(data);
  check(exp_dir == data / "atlas" / "exports", "default export dir is <data_root>/atlas/exports");

  PosterExportSpec spec;
  spec.date_iso = "2026-11-28";
  spec.focus_label = "Causeway Island!";
  spec.preset = PosterSizePreset::Scale4x;
  spec.safe_share = false;
  check(default_poster_filename(spec) == "atlas_poster_2026-11-28_causeway_island_4x.png",
        "4x filename formatted cleanly");
  spec.safe_share = true;
  check(default_poster_filename(spec) == "atlas_poster_2026-11-28_causeway_island_safe_4x.png",
        "safe share filename includes _safe");
  spec.preset = PosterSizePreset::Custom;
  spec.custom_w = 1920;
  spec.custom_h = 1080;
  check(default_poster_filename(spec) ==
            "atlas_poster_2026-11-28_causeway_island_safe_1920x1080.png",
        "custom filename includes WxH");

  std::string err;
  check(validate_poster_export_path(exp_dir / "causeway_4x.png", repo, &err),
        "external png path accepted: " + err);
  check(!validate_poster_export_path(repo / "causeway_4x.png", repo, &err),
        "repo root path refused");
  check(!validate_poster_export_path(repo / "game/art/concepts/poster.png", repo, &err),
        "nested repo path refused");
  check(!validate_poster_export_path(exp_dir / "../escape.png", repo, &err),
        "parent traversal refused");
  check(!validate_poster_export_path(exp_dir / "poster.jpg", repo, &err),
        "non-png extension refused");
  check(!validate_poster_export_path({}, repo, &err), "empty path refused");
}

void test_caption() {
  PosterExportSpec spec;
  spec.preset = PosterSizePreset::Scale4x;
  spec.viewport_w = 1000;
  spec.viewport_h = 650;
  spec.plate_w = 1672;
  spec.plate_h = 941;
  spec.view = focus_uv(1000.0, 650.0, 1672, 941, 0.598, 0.258, 3.0);
  spec.date_iso = "2026-11-28";
  spec.plate_sha256 = "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be";
  spec.safe_share = true;

  const PosterGeometry geom = compute_poster_geometry(spec);
  const PosterCaption cap = format_poster_caption(spec, geom);
  check(cap.badge_text == "INTERNAL ONLY", "caption badge says INTERNAL ONLY");
  check(cap.left_text.find("2026-11-28") != std::string::npos, "caption includes date");
  check(cap.left_text.find("0d3271d37000668d") != std::string::npos,
        "caption includes plate sha256 prefix");
  check(cap.right_text.find("300%") != std::string::npos, "caption includes zoom %");
  check(cap.right_text.find("Safe Share: T0 MASK") != std::string::npos,
        "caption notes Safe Share when active");
}

}  // namespace

int main() {
  test_geometry_presets();
  test_paths_and_guard();
  test_caption();
  if (g_failures == 0) std::cout << "ATLAS POSTER CORE PASS\n";
  return g_failures == 0 ? 0 : 1;
}
