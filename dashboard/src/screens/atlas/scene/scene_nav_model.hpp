// Qt-free C++17 navigation skeleton for Maps-style continuous zoom into an
// empty placeholder scene (Lane 21).
// Covers:
//   - Continuous zoom levels: World -> Region -> District -> Street -> Scene
//   - Smooth cursor-anchored scroll/pinch zoom math
//   - Pan with exponential inertia
//   - Per-level LOD hook descriptors & transition callbacks
//   - Street-level Walk & Orbit 3D camera + perspective projection
//   - Breadcrumb trail construction & deep-link URI parse/format
#pragma once

#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_scene {

enum class AtlasZoomLevel {
  World = 0,
  Region = 1,
  District = 2,
  Street = 3,
  Scene = 4,
};

struct ZoomThresholds {
  double region_min = 1.35;
  double district_min = 2.80;
  double street_min = 5.00;
  double scene_enter = 7.20;
  double scene_exit = 6.60;  // hysteresis exit back to Street
  double min_zoom = 0.25;
  double max_zoom = 8.00;
};

std::string zoom_level_id(AtlasZoomLevel level);
std::string zoom_level_label(AtlasZoomLevel level);
bool parse_zoom_level(std::string_view text, AtlasZoomLevel& out);
double default_zoom_for_level(AtlasZoomLevel level, const ZoomThresholds& t = {});

// Classifies zoom into a level with hysteresis around Scene <-> Street.
AtlasZoomLevel classify_zoom_level(double zoom,
                                   AtlasZoomLevel previous = AtlasZoomLevel::World,
                                   const ZoomThresholds& t = {});

// Normalized [0, 1] progress within the current zoom band (for smooth LOD crossfades).
double zoom_band_progress(double zoom, AtlasZoomLevel level, const ZoomThresholds& t = {});

// ---------------------------------------------------------------------------
// Per-level Level-of-Detail (LOD) hook descriptor & callback registry.
// ---------------------------------------------------------------------------
struct LodDescriptor {
  AtlasZoomLevel level = AtlasZoomLevel::World;
  std::string label;
  bool show_world_labels = true;
  bool show_region_vignettes = false;
  bool show_district_grid = false;
  bool show_street_markers = false;
  bool show_scene_placeholder = false;
  bool show_surroundings = false;
  bool show_buildings = false;
  int building_lod = 2;  // 0 Scene full, 1 Street, 2 District box
  double grid_spacing_meters = 100.0;
  double detail_alpha = 1.0;
};

LodDescriptor lod_for_level(AtlasZoomLevel level, double zoom, const ZoomThresholds& t = {});

using LodCallback = std::function<void(AtlasZoomLevel level, const LodDescriptor& lod, double zoom)>;

// ---------------------------------------------------------------------------
// Smooth cursor-anchored zoom (scroll wheel & trackpad/touch pinch).
// Keeps the world point under (anchor_x, anchor_y) fixed in screen space:
//   pan' = anchor - (anchor - pan) * (new_zoom / old_zoom)
// ---------------------------------------------------------------------------
struct SmoothZoomState {
  double current_zoom = 1.0;
  double target_zoom = 1.0;
  double anchor_x = 0.0;
  double anchor_y = 0.0;
  double damping_rate = 14.0;  // 1/sec exponential approach rate
  bool active = false;

  void sync(double zoom);
  void add_wheel_delta(double angle_delta_y, double cursor_x, double cursor_y,
                       const ZoomThresholds& t = {});
  void add_pinch_factor(double scale_factor, double cursor_x, double cursor_y,
                        const ZoomThresholds& t = {});
  void set_target(double zoom, double cursor_x, double cursor_y, const ZoomThresholds& t = {});

  // Advances current_zoom toward target_zoom and updates pan_x/pan_y to keep
  // the anchor point fixed. Returns true while still animating.
  bool step(double dt_sec, double& pan_x, double& pan_y, const ZoomThresholds& t = {});
};

// ---------------------------------------------------------------------------
// Pan with exponential inertia.
// ---------------------------------------------------------------------------
struct PanInertiaState {
  double vx = 0.0;              // px / sec
  double vy = 0.0;              // px / sec
  double friction = 7.5;        // 1 / sec exponential decay
  double stop_speed = 12.0;     // px / sec cutoff
  bool coasting = false;

  void begin_drag();
  void sample_drag(double dx, double dy, double dt_sec);
  void release_drag();
  void stop();

  // Advances coasting pan and outputs delta (out_dx, out_dy). Returns true while active.
  bool step(double dt_sec, double& out_dx, double& out_dy);
};

// ---------------------------------------------------------------------------
// Street-level Walk / Orbit 3D camera + perspective projection.
// Coordinate system: X = East, Y = Up, Z = South (right-handed).
// ---------------------------------------------------------------------------
enum class CameraMode {
  Orbit = 0,
  Walk = 1,
};

struct Vec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
};

struct ProjectedPoint {
  double x = 0.0;
  double y = 0.0;
  double depth = 0.0;
  bool visible = false;
};

struct SceneCamera {
  CameraMode mode = CameraMode::Orbit;
  Vec3 target{0.0, 0.0, 0.0};
  Vec3 walk_pos{0.0, 1.7, 14.0};
  double yaw_deg = 32.0;      // 0 = looking along -Z (North)
  double pitch_deg = 24.0;    // positive = looking down from above in Orbit; +up in Walk
  double distance = 22.0;     // Orbit distance from target (meters)
  double fov_y_deg = 55.0;
  double near_plane = 0.2;
  double eye_height = 1.7;    // Walk eye height (meters)

  void reset();
  void set_mode(CameraMode next_mode);
  void toggle_mode();

  void orbit_or_look(double delta_yaw_deg, double delta_pitch_deg);
  void dolly(double factor);
  void pan_ground(double right_meters, double forward_meters);
  void move_walk(double forward_meters, double right_meters, double up_meters = 0.0);

  Vec3 eye_position() const;
  Vec3 forward_vector() const;
  Vec3 right_vector() const;
  Vec3 up_vector() const;

  ProjectedPoint project(const Vec3& world_pt, double viewport_w, double viewport_h) const;
  // Clips a 3D segment against near_plane and projects both endpoints to screen space.
  bool project_segment(const Vec3& a, const Vec3& b, double viewport_w, double viewport_h,
                       ProjectedPoint& out_a, ProjectedPoint& out_b) const;
};

// Compass heading helpers derived from camera yaw_deg (0 = North/-Z, 90 = East/+X,
// 180 = South/+Z, 270 = West/-X).
double normalize_heading_deg(double yaw_deg);
std::string compass_cardinal(double yaw_deg);
std::string format_compass_heading(double yaw_deg);

// ---------------------------------------------------------------------------
// Breadcrumb trail & deep-link URI serialization.
// ---------------------------------------------------------------------------
struct BreadcrumbItem {
  AtlasZoomLevel level = AtlasZoomLevel::World;
  std::string label;
  double target_zoom = 1.0;
  bool current = false;
};

std::vector<BreadcrumbItem> build_breadcrumbs(AtlasZoomLevel current_level,
                                              const std::string& region_name,
                                              const std::string& district_label = "",
                                              double u = 0.5,
                                              double v = 0.5,
                                              const ZoomThresholds& t = {});

struct SceneLocationLink {
  std::string region_id;
  double u = 0.5;
  double v = 0.5;
  AtlasZoomLevel level = AtlasZoomLevel::Scene;
  double zoom = 7.5;
  CameraMode camera_mode = CameraMode::Orbit;
  double yaw_deg = 32.0;
  double pitch_deg = 24.0;
  double distance = 22.0;
  // Walk eye ground position (scene metres from the entered u/v; `wx`/`wz` in the URI, only
  // written for Walk links). Absent: the scene picks a spot clear of the buildings.
  bool has_walk_pos = false;
  double walk_x = 0.0;
  double walk_z = 0.0;
};

std::string format_scene_deep_link(const SceneLocationLink& link);
bool parse_scene_deep_link(std::string_view uri, SceneLocationLink& out);

}  // namespace rp::dashboard::atlas_scene
