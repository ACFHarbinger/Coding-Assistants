// Qt-free C++17 core for the native dashboard Lore Atlas map canvas (#263, lane B).
// Consumes `/lore/index` v0 or `world_map.json` JSON directly (zero markdown
// parsing in C++), enforces the plate SHA-256 + dimension guard (Roadmap Rule 6),
// performs UV <-> plate <-> screen view math, classifies placement/coord confidence
// (Roadmap Rule 3), and computes zoom-band + priority AABB decluttering with
// spatial clustering (e.g. Causeway Island 3-pin cluster at 1x -> expanded at 2x/4x).
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp::dashboard::atlas {

// ---------------------------------------------------------------------------
// 1. Plate integrity guard (SHA-256 + PNG IHDR dimensions)
// ---------------------------------------------------------------------------

struct PlateSpec {
  std::string asset_id;
  std::string path;  // repo-relative path, e.g. "game/art/concepts/world-map/base-map-locked.png"
  int width = 0;
  int height = 0;
  std::string sha256;  // lowercase 64-char hex
};

struct PlateValidation {
  bool ok = false;
  std::string expected_sha256;
  std::string actual_sha256;
  int expected_width = 0;
  int expected_height = 0;
  int actual_width = 0;
  int actual_height = 0;
  std::string reason;  // empty when ok == true
};

// Pure FIPS-180-4 SHA-256 (lowercase hex, 64 chars).
std::string sha256_bytes(const std::uint8_t* data, std::size_t size);
std::string sha256_string(std::string_view text);
bool sha256_file(const std::string& file_path, std::string& out_hex,
                 std::string* error_out = nullptr);

// Reads PNG width & height directly from the 24-byte PNG header + IHDR chunk.
bool read_png_dimensions(const std::string& file_path, int& out_width, int& out_height,
                         std::string* error_out = nullptr);

// Validates expected plate metadata against an actual hash & dimensions.
PlateValidation validate_plate_metadata(const PlateSpec& expected,
                                        const std::string& actual_sha256,
                                        int actual_width, int actual_height);

// Reads file_path, checks PNG dimensions + SHA-256 against expected.
PlateValidation validate_plate_file(const PlateSpec& expected,
                                    const std::string& file_path);

// ---------------------------------------------------------------------------
// 2. Map data model (from /lore/index v0 or world_map.json; no markdown!)
// ---------------------------------------------------------------------------

enum class PlacementConfidence {
  Overseer,  // solid
  Inferred,  // dashed / hatched
  Open,      // "?"
};

enum class CoordConfidence {
  OverseerReviewed,  // solid coordinate core
  Drafted,           // dashed outer coordinate ring
  Unknown,           // "?"
};

enum class ZoomBand {
  World,     // visible at all zoom levels
  Regional,  // visible when zoom >= 1.5x
  Local,     // visible when zoom >= 2.5x
};

PlacementConfidence parse_placement_confidence(std::string_view raw);
CoordConfidence parse_coord_confidence(std::string_view raw);
ZoomBand parse_zoom_band(std::string_view raw);

std::string placement_confidence_label(PlacementConfidence c);
std::string coord_confidence_label(CoordConfidence c);
std::string zoom_band_id(ZoomBand b);

struct CharacterLink {
  std::string id;
  std::string role;  // "origin" | "encounter" | "residence" | "" (untyped -> render "?")
  std::string source;
  std::string confidence;  // "overseer" | "doc" | "inferred" | "untyped"
};

struct MapPin {
  std::string id;
  std::string region_id;
  std::string title;
  std::string description;
  std::string source;
  double u = 0.0;  // normalized [0..1], origin top-left
  double v = 0.0;
  PlacementConfidence placement_confidence = PlacementConfidence::Open;
  CoordConfidence coord_confidence = CoordConfidence::Unknown;
  ZoomBand zoom_band = ZoomBand::World;
  int priority = 50;
  std::vector<std::string> aliases;
  std::vector<CharacterLink> characters;

  bool has_untyped_character_link() const;
  bool is_undecided() const;
  bool matches_query(std::string_view query_lower) const;
};

struct AtlasMapModel {
  int index_version = 0;
  PlateSpec plate;
  std::vector<MapPin> pins;

  const MapPin* find_pin(std::string_view id) const;
  std::vector<std::string> pin_ids_for_character(std::string_view character_id) const;
};

// Parses `/lore/index` v0 JSON (`plate` + `regions[]`).
bool parse_lore_index_json(const std::string& json_text, AtlasMapModel& out,
                           std::string* error_out = nullptr);

// Parses `game/data/world_map/world_map.json` (`continent` + `pins[]`).
bool parse_world_map_json(const std::string& json_text, AtlasMapModel& out,
                          std::string* error_out = nullptr);

// Auto-detects `/lore/index` v0 vs `world_map.json` shape.
bool parse_atlas_json(const std::string& json_text, AtlasMapModel& out,
                      std::string* error_out = nullptr);

// ---------------------------------------------------------------------------
// 3. View transform & coordinate math
// ---------------------------------------------------------------------------

constexpr double kMinZoom = 0.25;
constexpr double kMaxZoom = 8.0;

struct Point2D {
  double x = 0.0;
  double y = 0.0;
};

struct Rect2D {
  double x = 0.0;
  double y = 0.0;
  double w = 0.0;
  double h = 0.0;

  double left() const { return x; }
  double top() const { return y; }
  double right() const { return x + w; }
  double bottom() const { return y + h; }

  bool empty() const { return w <= 0.0 || h <= 0.0; }
  bool intersects(const Rect2D& other) const;
  bool contains(double px, double py) const;
  Rect2D expanded(double pad) const;
};

struct MapView {
  double zoom = 1.0;   // screen pixels per plate pixel (1.0 == 1x)
  double pan_x = 0.0;  // screen X of plate origin (0,0)
  double pan_y = 0.0;  // screen Y of plate origin (0,0)
};

double clamp_zoom(double zoom);
MapView fit_view(double viewport_w, double viewport_h, int plate_w, int plate_h,
                 double margin_px = 16.0);
MapView zoom_at(const MapView& view, double factor, double anchor_sx, double anchor_sy);
MapView pan_by(const MapView& view, double dx, double dy);
MapView focus_uv(double viewport_w, double viewport_h, int plate_w, int plate_h,
                 double u, double v, double target_zoom);

Point2D uv_to_plate(double u, double v, int plate_w, int plate_h);
Point2D plate_to_uv(double px, double py, int plate_w, int plate_h);
Point2D uv_to_screen(const MapView& view, double u, double v, int plate_w, int plate_h);
Point2D screen_to_uv(const MapView& view, double sx, double sy, int plate_w, int plate_h);

// ---------------------------------------------------------------------------
// 4. Zoom-band filtering, Causeway clustering, priority AABB label declutter
// ---------------------------------------------------------------------------

bool zoom_band_visible(ZoomBand band, double zoom);

struct LayoutOptions {
  bool enable_clustering = true;
  // Single-linkage cluster threshold in screen pixels. On base-map-locked.png
  // (1672x941), the three Causeway pins are ~51 px apart at 1x and ~102 px apart
  // at 2x, while Eastern Empire <-> Island Offshoot is ~92.5 px at 1x.
  // Thus 64 px collapses the Causeway trio at 1x/fit and expands them cleanly at 2x/4x.
  double cluster_radius_px = 64.0;
  double marker_radius_px = 11.0;
  double cluster_radius_badge_px = 16.0;
  double label_char_width_px = 7.6;
  double label_pad_x_px = 22.0;
  double label_height_px = 22.0;
  double label_gap_px = 4.0;
  bool keep_labels_in_viewport = true;

  // Filtering / highlight state (driven by Shell #264 / Graph #265)
  bool undecided_only = false;
  std::string search_query;
  std::string selected_pin_id;
  std::string hovered_item_id;
  std::set<std::string> highlighted_pin_ids;

  // Optional live UV overrides (for Gemini Cross C's pin-nudge workbench).
  std::map<std::string, Point2D> uv_overrides;
};

struct LaidOutItem {
  std::string id;  // pin id, or cluster id (e.g. "causeway_island")
  bool is_cluster = false;
  std::vector<std::string> member_ids;  // priority-sorted pin ids
  std::string label;
  double u = 0.0;
  double v = 0.0;
  double sx = 0.0;
  double sy = 0.0;
  Rect2D marker_rect;
  Rect2D label_rect;
  bool label_visible = false;
  bool dimmed = false;
  bool selected = false;
  bool hovered = false;
  PlacementConfidence placement_confidence = PlacementConfidence::Overseer;
  CoordConfidence coord_confidence = CoordConfidence::OverseerReviewed;
  bool has_untyped_link = false;
  int priority = 0;
};

std::vector<LaidOutItem> layout_pins(const std::vector<MapPin>& pins,
                                     const MapView& view,
                                     double viewport_w, double viewport_h,
                                     int plate_w, int plate_h,
                                     const LayoutOptions& opts = {});

// Hit-tests laid-out items in reverse paint order (topmost marker/label wins).
// Returns index into `items`, or std::nullopt.
std::optional<std::size_t> hit_test_layout(const std::vector<LaidOutItem>& items,
                                           double sx, double sy,
                                           double extra_hit_pad_px = 4.0);

}  // namespace rp::dashboard::atlas
