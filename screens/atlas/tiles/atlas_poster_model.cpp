#include "atlas_poster_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <sstream>

namespace rp::dashboard::atlas_tiles {

namespace {

std::string to_lower_ascii(std::string_view s) {
  std::string out;
  out.reserve(s.size());
  for (unsigned char c : s) out.push_back(static_cast<char>(std::tolower(c)));
  return out;
}

bool has_parent_traversal(const std::filesystem::path& p) {
  for (const auto& part : p) {
    if (part == "..") return true;
  }
  return false;
}

bool is_path_inside_root(const std::filesystem::path& candidate,
                         const std::filesystem::path& root) {
  if (root.empty() || candidate.empty()) return false;
  std::error_code ec1, ec2;
  std::filesystem::path norm_root = std::filesystem::weakly_canonical(root, ec1);
  if (ec1 || norm_root.empty()) norm_root = root.lexically_normal();
  std::filesystem::path norm_cand = std::filesystem::weakly_canonical(candidate, ec2);
  if (ec2 || norm_cand.empty()) norm_cand = candidate.lexically_normal();

  auto rit = norm_root.begin();
  auto cit = norm_cand.begin();
  for (; rit != norm_root.end(); ++rit, ++cit) {
    if (rit->empty()) continue;
    if (cit == norm_cand.end() || *rit != *cit) return false;
  }
  return true;
}

}  // namespace

PosterGeometry compute_poster_geometry(const PosterExportSpec& spec) {
  PosterGeometry g;
  if (spec.viewport_w < 64 || spec.viewport_h < 64) {
    g.error = "Map viewport is too small to export.";
    return g;
  }
  if (spec.plate_w <= 0 || spec.plate_h <= 0) {
    g.error = "No validated world map plate dimensions available.";
    return g;
  }
  if (!std::isfinite(spec.view.zoom) || spec.view.zoom <= 0.0) {
    g.error = "Invalid map zoom state.";
    return g;
  }

  const double vp_w = static_cast<double>(spec.viewport_w);
  const double vp_h = static_cast<double>(spec.viewport_h);

  if (spec.preset == PosterSizePreset::Scale2x || spec.preset == PosterSizePreset::Scale4x) {
    const double mult = (spec.preset == PosterSizePreset::Scale4x) ? 4.0 : 2.0;
    const int map_w = static_cast<int>(std::llround(vp_w * mult));
    const int map_h = static_cast<int>(std::llround(vp_h * mult));
    const int cap_h = std::clamp(static_cast<int>(std::llround(28.0 * mult)), 36, 120);
    g.out_w = map_w;
    g.map_h = map_h;
    g.caption_h = cap_h;
    g.out_h = map_h + cap_h;
    g.scale = static_cast<double>(map_w) / vp_w;
    g.logical_w = vp_w;
    g.logical_h = vp_h;
    g.logical_view = spec.view;
  } else {
    if (spec.custom_w < kMinPosterSidePx || spec.custom_h < kMinPosterSidePx) {
      g.error = "Custom poster dimensions must be at least 320 x 320 px.";
      return g;
    }
    if (spec.custom_w > kMaxPosterSidePx || spec.custom_h > kMaxPosterSidePx) {
      g.error = "Custom poster dimensions must not exceed 12000 x 12000 px.";
      return g;
    }
    g.out_w = spec.custom_w;
    g.out_h = spec.custom_h;
    g.caption_h = std::clamp(static_cast<int>(std::llround(static_cast<double>(g.out_h) * 0.042)),
                             34, 96);
    g.map_h = std::max(64, g.out_h - g.caption_h);
    g.scale = std::min(static_cast<double>(g.out_w) / vp_w,
                       static_cast<double>(g.map_h) / vp_h);
    if (!std::isfinite(g.scale) || g.scale <= 0.0) {
      g.error = "Could not compute valid export scale.";
      return g;
    }
    g.logical_w = static_cast<double>(g.out_w) / g.scale;
    g.logical_h = static_cast<double>(g.map_h) / g.scale;
    const rp::dashboard::atlas::Point2D center_uv = rp::dashboard::atlas::screen_to_uv(
        spec.view, vp_w * 0.5, vp_h * 0.5, spec.plate_w, spec.plate_h);
    g.logical_view = rp::dashboard::atlas::focus_uv(
        g.logical_w, g.logical_h, spec.plate_w, spec.plate_h, center_uv.x, center_uv.y,
        spec.view.zoom);
  }

  if (g.out_w < kMinPosterSidePx || g.out_h < kMinPosterSidePx) {
    g.error = "Computed poster output is smaller than minimum size (320 px).";
    return g;
  }
  if (g.out_w > kMaxPosterSidePx || g.out_h > kMaxPosterSidePx) {
    g.error = "Computed poster output exceeds maximum side length (12000 px).";
    return g;
  }
  const std::int64_t total_px =
      static_cast<std::int64_t>(g.out_w) * static_cast<std::int64_t>(g.out_h);
  if (total_px > kMaxPosterPixels) {
    g.error = "Computed poster exceeds 100 megapixel CPU memory limit.";
    return g;
  }

  g.plate_pixel_view.zoom = g.logical_view.zoom * g.scale;
  g.plate_pixel_view.pan_x = g.logical_view.pan_x * g.scale;
  g.plate_pixel_view.pan_y = g.logical_view.pan_y * g.scale;
  g.valid = true;
  return g;
}

std::filesystem::path default_poster_export_dir(const std::filesystem::path& data_root) {
  std::filesystem::path base = data_root;
  if (base.empty()) {
    if (const char* env = std::getenv("ROGUE_PLAY_DATA"); env && *env) {
      base = std::filesystem::path(env);
    } else if (const char* home = std::getenv("HOME"); home && *home) {
      base = std::filesystem::path(home) / "RoguePlay-Data";
    } else {
      base = std::filesystem::temp_directory_path() / "RoguePlay-Data";
    }
  }
  return base / "atlas" / "exports";
}

std::string sanitize_poster_slug(std::string_view raw) {
  std::string out;
  out.reserve(std::min<std::size_t>(raw.size(), 40));
  bool prev_dash = false;
  for (unsigned char c : raw) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
      prev_dash = false;
    } else if ((c == '-' || c == '_' || c == ' ' || c == '/') && !out.empty() && !prev_dash) {
      out.push_back('_');
      prev_dash = true;
    }
    if (out.size() >= 40) break;
  }
  while (!out.empty() && out.back() == '_') out.pop_back();
  return out;
}

std::string default_poster_filename(const PosterExportSpec& spec) {
  std::ostringstream os;
  os << "atlas_poster";
  const std::string date = sanitize_poster_slug(spec.date_iso);
  if (!date.empty()) {
    // Keep ISO date dashes readable if date_iso was YYYY-MM-DD.
    std::string clean_date;
    for (unsigned char c : spec.date_iso) {
      if (std::isdigit(c) || c == '-') clean_date.push_back(static_cast<char>(c));
    }
    if (!clean_date.empty()) os << "_" << clean_date;
  }
  const std::string focus = sanitize_poster_slug(spec.focus_label);
  if (!focus.empty()) os << "_" << focus;
  if (spec.safe_share) os << "_safe";
  if (spec.preset == PosterSizePreset::Scale2x) {
    os << "_2x";
  } else if (spec.preset == PosterSizePreset::Scale4x) {
    os << "_4x";
  } else {
    os << "_" << spec.custom_w << "x" << spec.custom_h;
  }
  os << ".png";
  return os.str();
}

bool validate_poster_export_path(const std::filesystem::path& target_path,
                                 const std::filesystem::path& repo_root,
                                 std::string* error_out) {
  auto fail = [&](std::string msg) {
    if (error_out) *error_out = std::move(msg);
    return false;
  };
  if (target_path.empty()) {
    return fail("Export path is empty.");
  }
  if (has_parent_traversal(target_path)) {
    return fail("Export path must not contain '..' path traversal.");
  }
  if (to_lower_ascii(target_path.extension().string()) != ".png") {
    return fail("Export file must have a .png extension.");
  }
  if (target_path.filename().empty() || target_path.filename() == ".png") {
    return fail("Export filename is missing.");
  }
  if (!repo_root.empty() && is_path_inside_root(target_path, repo_root)) {
    return fail("Refusing to export poster inside the repository. Use ~/RoguePlay-Data/atlas/exports/.");
  }
  return true;
}

PosterCaption format_poster_caption(const PosterExportSpec& spec, const PosterGeometry& geom) {
  PosterCaption cap;
  cap.badge_text = "INTERNAL ONLY";

  const std::string date_str = spec.date_iso.empty() ? "undated" : spec.date_iso;
  const std::string hash_short =
      spec.plate_sha256.empty()
          ? std::string("unverified")
          : spec.plate_sha256.substr(0, std::min<std::size_t>(16, spec.plate_sha256.size()));
  cap.left_text = "Lore Atlas · " + date_str + " · plate sha256: " + hash_short;

  const int zoom_pct = static_cast<int>(std::llround(spec.view.zoom * 100.0));
  std::ostringstream right;
  right << geom.out_w << "x" << geom.out_h << " · zoom " << zoom_pct << "%";
  if (spec.preset == PosterSizePreset::Scale2x) {
    right << " (2x)";
  } else if (spec.preset == PosterSizePreset::Scale4x) {
    right << " (4x)";
  } else {
    right << " (custom)";
  }
  if (spec.safe_share) {
    right << " · Safe Share: T0 MASK";
  }
  cap.right_text = right.str();
  return cap;
}

}  // namespace rp::dashboard::atlas_tiles
