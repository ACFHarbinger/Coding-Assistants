// Qt-free C++17 core for Lore Atlas poster export (#297, parent #269).
// Computes crisp 2x / 4x / custom export geometry, enforces the hard export-path
// guard (always under $ROGUE_PLAY_DATA/atlas/exports/ and never inside the repo),
// and formats the mandatory caption block (date, plate SHA-256 hash, "INTERNAL ONLY").
#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>

#include "screens/atlas/map/atlas_model.hpp"

namespace rp::dashboard::atlas_tiles {

inline constexpr int kMinPosterSidePx = 320;
inline constexpr int kMaxPosterSidePx = 12000;
inline constexpr std::int64_t kMaxPosterPixels = 100'000'000;

enum class PosterSizePreset {
  Scale2x,
  Scale4x,
  Custom,
};

struct PosterExportSpec {
  PosterSizePreset preset = PosterSizePreset::Scale2x;
  int viewport_w = 1100;
  int viewport_h = 700;
  int custom_w = 2560;
  int custom_h = 1440;
  bool include_legend = true;
  bool safe_share = false;
  std::string date_iso;      // YYYY-MM-DD
  std::string plate_sha256;  // lowercase hex SHA-256 of the validated locked plate
  int plate_w = 0;
  int plate_h = 0;
  rp::dashboard::atlas::MapView view{};
  std::string focus_label;   // optional short slug for default filename (e.g. "causeway")
};

struct PosterGeometry {
  bool valid = false;
  std::string error;
  int out_w = 0;
  int out_h = 0;
  int map_h = 0;
  int caption_h = 0;
  double scale = 1.0;
  double logical_w = 0.0;
  double logical_h = 0.0;
  // View in logical coordinates [0..logical_w] x [0..logical_h] (for vector layout & painter scale).
  rp::dashboard::atlas::MapView logical_view{};
  // View in full output pixel coordinates [0..out_w] x [0..map_h] (for AtlasPlatePyramid sampling).
  rp::dashboard::atlas::MapView plate_pixel_view{};
};

PosterGeometry compute_poster_geometry(const PosterExportSpec& spec);

// Default export folder: <data_root>/atlas/exports (or $ROGUE_PLAY_DATA/atlas/exports,
// falling back to $HOME/RoguePlay-Data/atlas/exports). Never inside the repository.
std::filesystem::path default_poster_export_dir(const std::filesystem::path& data_root = {});

// Sanitizes a label into a safe lowercase filename token ([a-z0-9_-]).
std::string sanitize_poster_slug(std::string_view raw);

// Builds a descriptive default filename (e.g. "atlas_poster_2026-11-28_causeway_4x.png").
std::string default_poster_filename(const PosterExportSpec& spec);

// Validates that target_path is a .png file with no '..' traversal and is strictly OUTSIDE
// repo_root (resolved via weakly_canonical when possible). Returns false with *error_out on reject.
bool validate_poster_export_path(const std::filesystem::path& target_path,
                                 const std::filesystem::path& repo_root,
                                 std::string* error_out = nullptr);

struct PosterCaption {
  std::string badge_text;  // always "INTERNAL ONLY"
  std::string left_text;   // "Lore Atlas · YYYY-MM-DD · plate sha256: <prefix>"
  std::string right_text;  // "<W>x<H> · <zoom>% [· Safe Share: T0 MASK]"
};

PosterCaption format_poster_caption(const PosterExportSpec& spec, const PosterGeometry& geom);

}  // namespace rp::dashboard::atlas_tiles
