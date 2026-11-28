// Qt-free C++17 core for the native dashboard Lore Atlas map canvas (#263, #276 U4).
// Consumes `/lore/index` v0 or `world_map.json` JSON directly (zero markdown
// parsing in C++), enforces the plate SHA-256 + dimension guard (Roadmap Rule 6),
// parses U1 character portrait metadata & Safe Share tier rules (Rule 7),
// computes strict 6-layer region art styling (U0 §5, Rule 3), performs
// UV <-> plate <-> screen view math & OutCubic animation interpolation (U0 §2),
// and computes zoom-band + pip-aware priority AABB decluttering with spatial
// clustering (e.g. Causeway Island 3-pin cluster at 1x -> expanded at 2x/4x).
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
// 2. Map data model & U1 character portrait metadata (no markdown!)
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

// U1 portrait contract (docs/planning/lore-index-contract-v0.md §Portraits).
struct CharacterPortraitSpec {
  bool available = false;
  std::string path;        // repo-relative path, empty if unavailable
  std::string tier;        // "T0" | "T1" | "T2" | "" (unknown/null — never guessed)
  std::string url_thumb;   // "/lore/portrait/<id>?size=thumb&safe=0"
  std::string url_full;    // "/lore/portrait/<id>?size=full&safe=0"
  std::string source_file; // portrait.source.file
};

struct MapCharacterInfo {
  std::string id;
  std::string name;
  std::string kind;        // playable | boss | elite | figure | anonymous
  std::string confidence;  // overseer | doc | inferred | open
  CharacterPortraitSpec portrait;
};

enum class PortraitDisplayState {
  NormalT0,          // available + explicitly T0
  NormalHigherTier,  // available + tier != T0 (or unknown) while safe_share == false
  SafeMasked,        // available + safe_share == true + tier != T0 (or unknown)
  Missing,           // unavailable -> render "?" monogram
};

bool is_tier_t0(std::string_view tier);
PortraitDisplayState classify_portrait_state(const CharacterPortraitSpec& p, bool safe_share);
std::string build_portrait_url(std::string_view character_id, std::string_view size_token,
                               bool safe_share);
std::string character_monogram(std::string_view name_or_id, bool is_missing = false);

// Overseer Cross's 10 picked pin medallions under game/art/concepts/world-map/pins/.
std::string picked_pin_medallion_rel_path(std::string_view region_id);

// Region art lookup paths (U0 §5 / U7): internal NC data dir + optional repo path.
std::string region_art_rel_path_data(std::string_view region_id);
std::string region_art_rel_path_repo(std::string_view region_id);

// Deep-zoom building sprite paths (U8b #284 / U8d #286): strictly under $ROGUE_PLAY_DATA
// (`atlas/models/<region_id>/<building_id>.png` and optional `@2x.png`), never `game/`.
std::string building_sprite_rel_path_data(std::string_view region_id,
                                          std::string_view building_id);
std::string building_sprite_rel_path_data_2x(std::string_view region_id,
                                             std::string_view building_id);

// Closed building type vocabulary (U8e #291 / U8f #292).
// `Unknown` corresponds to `null` or unrecognized tokens and renders as "?" (Rule 5).
enum class BuildingKind {
  Unknown,
  Academy,
  Courtyard,
  Salon,
  Gallery,
  Compound,
  Hall,
  Ruins,
  Spires,
  ShrineGate,
  HarbourTown,
  Temple,
  Citadel,
  Villa,
};

BuildingKind parse_building_kind(std::string_view raw);
std::string building_kind_id(BuildingKind k);
std::string building_kind_label(BuildingKind k);

struct CharacterLink {
  std::string id;
  std::string role;  // "origin" | "encounter" | "residence" | "" (untyped -> render "?")
  std::string source;
  std::string confidence;  // "overseer" | "doc" | "inferred" | "untyped"
};

// Spatial building site attached to a region (U8a #283 + U8e #291 key shape).
struct MapBuilding {
  std::string id;         // snake_case building id, matches <building_id>.{png,glb}
  std::string region_id;  // parent region id
  std::string title;
  std::string source;
  BuildingKind kind = BuildingKind::Unknown;
  double u = 0.0;  // normalized [0..1], origin top-left on locked plate
  double v = 0.0;
  PlacementConfidence placement_confidence = PlacementConfidence::Open;
  CoordConfidence coord_confidence = CoordConfidence::Unknown;

  bool is_undecided() const;
  bool matches_query(std::string_view query_lower) const;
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
  std::vector<MapBuilding> buildings;

  bool has_untyped_character_link() const;
  bool is_undecided() const;
  bool matches_query(std::string_view query_lower) const;
};

struct AtlasMapModel {
  int index_version = 0;
  PlateSpec plate;
  std::vector<MapPin> pins;
  std::map<std::string, MapCharacterInfo> characters;  // keyed by canonical snake_case id

  const MapPin* find_pin(std::string_view id) const;
  const MapCharacterInfo* find_character(std::string_view id) const;
  const MapBuilding* find_building(std::string_view region_id,
                                   std::string_view building_id) const;
  std::vector<const MapBuilding*> all_buildings() const;
  std::vector<std::string> pin_ids_for_character(std::string_view character_id) const;
};

// Parses `/lore/index` v0 JSON (`plate` + `regions[]` + optional `characters[]`).
bool parse_lore_index_json(const std::string& json_text, AtlasMapModel& out,
                           std::string* error_out = nullptr);

// Parses `game/data/world_map/world_map.json` (`continent` + `pins[]`).
bool parse_world_map_json(const std::string& json_text, AtlasMapModel& out,
                          std::string* error_out = nullptr);

// Auto-detects `/lore/index` v0 vs `world_map.json` shape.
bool parse_atlas_json(const std::string& json_text, AtlasMapModel& out,
                      std::string* error_out = nullptr);

// ---------------------------------------------------------------------------
// 3. View transform, coordinate math & U0 §2 animation interpolation
// ---------------------------------------------------------------------------

constexpr double kMinZoom = 0.25;
constexpr double kMaxZoom = 8.0;

// U0 §2 animation durations (ms).
constexpr int kHoverCardAnimMs = 120;
constexpr int kClusterFanAnimMs = 220;
constexpr int kFlyToAnimMs = 280;
constexpr int kSelectionPulsePeriodMs = 2400;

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
  Rect2D united(const Rect2D& other) const;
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

// Pure easing & view/point interpolation (U0 §2: OutCubic, InOutSine, zero overshoot).
double ease_out_cubic(double t);
double ease_in_out_sine(double t);
Point2D interpolate_point(Point2D from, Point2D to, double t_eased);
MapView interpolate_map_view(const MapView& from, const MapView& to,
                             double viewport_w, double viewport_h,
                             int plate_w, int plate_h, double t_eased);

// ---------------------------------------------------------------------------
// 4. Region art layering rules (U0 §5, Rule 3) & Pin pip sizing (U0 §3.2)
// ---------------------------------------------------------------------------

struct RegionArtStyle {
  bool allowed = false;           // false for Open regions (never invented)
  double effective_opacity = 0.0; // [0..1] after confidence cap, zoom fade & user slider
  double desaturation = 0.0;      // 0.0 for Overseer, 0.55 for Inferred
  double radius_plate_px = 76.0;  // feathered vignette radius in plate pixels
};

RegionArtStyle compute_region_art_style(PlacementConfidence placement,
                                        CoordConfidence coord,
                                        double zoom,
                                        double user_opacity = 0.80,
                                        bool nudge_mode = false);

// U0 §3.2: max 1 portrait pip per pin at 1x (<1.6x); up to 3 stacked (+N) at 2x-4x.
int max_pin_portrait_pips(double zoom);
double pin_medallion_radius(double zoom);

// Deep-zoom building layer rules (U8b #284 / U8f #292):
// Hidden at 1x-1.5x world/regional scale; fades smoothly in from 1.6x so icons are already
// clearly readable at 1.8x (~60% opacity) and reach full clarity by 2.35x-4x.
// Painted above region art (L2) and strictly below pins (L3/L4/L5).
constexpr double kBuildingZoomFadeStart = 1.60;
constexpr double kBuildingZoomReadable = 1.80;
constexpr double kBuildingZoomFadeFull = 2.35;

struct BuildingLayerStyle {
  bool visible = false;            // false below kBuildingZoomFadeStart (invisible at 1x/1.5x)
  bool sprite_allowed = false;     // false for Open placement (never invented art)
  double effective_opacity = 0.0;  // [0..1] after smooth zoom fade & confidence ceiling
  double desaturation = 0.0;       // 0.0 for Overseer, 0.55 for Inferred
  double marker_size_px = 0.0;     // screen-space square sprite/icon box size
};

BuildingLayerStyle compute_building_layer_style(PlacementConfidence placement,
                                                CoordConfidence coord,
                                                double zoom,
                                                bool nudge_mode = false);

// Canonical key for building UV overrides ("<region_id>/<building_id>").
std::string building_override_key(std::string_view region_id, std::string_view building_id);

struct BuildingLayoutOptions {
  bool enabled = true;
  bool nudge_mode = false;
  bool undecided_only = false;
  std::string search_query;
  std::string selected_region_id;
  std::string selected_building_id;
  std::string hovered_region_id;
  std::string hovered_building_id;

  // Optional live UV overrides keyed by building_override_key(region_id, building_id)
  // (used by PinNudgeWorkbench #293).
  std::map<std::string, Point2D> uv_overrides;
};

struct LaidOutBuilding {
  std::string region_id;
  std::string building_id;
  std::string region_title;
  std::string title;
  std::string source;
  BuildingKind kind = BuildingKind::Unknown;
  double u = 0.0;
  double v = 0.0;
  double sx = 0.0;
  double sy = 0.0;
  Rect2D rect;
  double opacity = 0.0;
  double desaturation = 0.0;
  bool sprite_allowed = false;
  bool dimmed = false;
  bool selected = false;
  bool hovered = false;
  PlacementConfidence placement_confidence = PlacementConfidence::Open;
  CoordConfidence coord_confidence = CoordConfidence::Unknown;
};

std::vector<LaidOutBuilding> layout_buildings(const std::vector<MapPin>& pins,
                                              const MapView& view,
                                              double viewport_w, double viewport_h,
                                              int plate_w, int plate_h,
                                              const BuildingLayoutOptions& opts = {});

// Hit-tests laid-out buildings in reverse paint order (topmost wins).
// Returns index into `buildings`, or std::nullopt.
std::optional<std::size_t> hit_test_buildings(const std::vector<LaidOutBuilding>& buildings,
                                              double sx, double sy,
                                              double extra_hit_pad_px = 4.0);

// ---------------------------------------------------------------------------
// 5. Zoom-band filtering, Causeway clustering, pip-aware priority AABB declutter
// ---------------------------------------------------------------------------

bool zoom_band_visible(ZoomBand band, double zoom);

struct LayoutOptions {
  bool enable_clustering = true;
  // Single-linkage cluster threshold in screen pixels. On base-map-locked.png
  // (1672x941), the three Causeway pins are ~51 px apart at 1x and ~102 px apart
  // at 2x, while Eastern Empire <-> Island Offshoot is ~92.5 px at 1x.
  // Thus 64 px collapses the Causeway trio at 1x/fit and expands them cleanly at 2x/4x.
  double cluster_radius_px = 64.0;
  double marker_radius_px = 16.0;         // U0 §5.1 medallion radius at 1x (32-34 px diameter)
  double cluster_radius_badge_px = 18.0;
  double label_char_width_px = 7.6;
  double label_pad_x_px = 22.0;
  double label_height_px = 22.0;
  double label_gap_px = 4.0;
  bool keep_labels_in_viewport = true;

  // U4 visual feature toggles (affect marker/pip footprints for collision-free declutter).
  bool show_pin_medallions = true;
  bool show_pin_portraits = true;

  // Filtering / highlight state (driven by Shell #264 / U3 / Graph #265)
  bool undecided_only = false;
  std::string search_query;
  std::string selected_pin_id;
  std::string hovered_item_id;
  std::set<std::string> highlighted_pin_ids;

  // Optional live UV overrides (for PinNudgeWorkbench).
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
  Rect2D pip_footprint_rect;  // occupied shoulder for character avatar pips (empty if none)
  Rect2D label_rect;
  bool label_visible = false;
  bool dimmed = false;
  bool selected = false;
  bool hovered = false;
  PlacementConfidence placement_confidence = PlacementConfidence::Overseer;
  CoordConfidence coord_confidence = CoordConfidence::OverseerReviewed;
  bool has_untyped_link = false;
  int priority = 0;

  // U4: ordered character ids rendered as portrait pips on this pin (capped by zoom).
  std::vector<std::string> pip_character_ids;
  int pip_overflow_count = 0;
};

std::vector<LaidOutItem> layout_pins(const std::vector<MapPin>& pins,
                                     const MapView& view,
                                     double viewport_w, double viewport_h,
                                     int plate_w, int plate_h,
                                     const LayoutOptions& opts = {});

// Hit-tests laid-out items in reverse paint order (topmost marker/pip/label wins).
// Returns index into `items`, or std::nullopt.
std::optional<std::size_t> hit_test_layout(const std::vector<LaidOutItem>& items,
                                           double sx, double sy,
                                           double extra_hit_pad_px = 4.0);

}  // namespace rp::dashboard::atlas
