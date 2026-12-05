// Qt-free C++17 navigation skeleton for Maps-style continuous zoom into an
// empty placeholder scene (Lane 21).
#include "scene_nav_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <iomanip>
#include <locale>
#include <sstream>

namespace rp::dashboard::atlas_scene {

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kDegToRad = kPi / 180.0;
constexpr double kWheelZoomBase = 1.18;

double clamp_d(double v, double lo, double hi) {
  return std::max(lo, std::min(hi, v));
}

std::string to_lower_ascii(std::string_view s) {
  std::string out;
  out.reserve(s.size());
  for (char c : s) {
    out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

std::string fmt_fixed(double value, int precision) {
  std::ostringstream oss;
  oss.imbue(std::locale::classic());
  oss << std::fixed << std::setprecision(precision) << value;
  return oss.str();
}

bool parse_double_classic(std::string_view text, double& out) {
  if (text.empty()) return false;
  std::istringstream iss{std::string(text)};
  iss.imbue(std::locale::classic());
  double val = 0.0;
  iss >> val;
  if (iss.fail() || !iss.eof() || !std::isfinite(val)) return false;
  out = val;
  return true;
}

std::string url_encode_simple(std::string_view raw) {
  static constexpr char kHex[] = "0123456789ABCDEF";
  std::string out;
  out.reserve(raw.size());
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out.push_back(static_cast<char>(c));
    } else {
      out.push_back('%');
      out.push_back(kHex[(c >> 4) & 0x0F]);
      out.push_back(kHex[c & 0x0F]);
    }
  }
  return out;
}

std::string url_decode_simple(std::string_view raw) {
  auto hex_val = [](char c) -> int {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
    if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
    return -1;
  };
  std::string out;
  out.reserve(raw.size());
  for (size_t i = 0; i < raw.size(); ++i) {
    if (raw[i] == '%' && i + 2 < raw.size()) {
      const int hi = hex_val(raw[i + 1]);
      const int lo = hex_val(raw[i + 2]);
      if (hi >= 0 && lo >= 0) {
        out.push_back(static_cast<char>((hi << 4) | lo));
        i += 2;
        continue;
      }
    } else if (raw[i] == '+') {
      out.push_back(' ');
      continue;
    }
    out.push_back(raw[i]);
  }
  return out;
}

Vec3 vec_sub(const Vec3& a, const Vec3& b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
Vec3 vec_add(const Vec3& a, const Vec3& b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec3 vec_scale(const Vec3& a, double s) { return {a.x * s, a.y * s, a.z * s}; }
double vec_dot(const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

Vec3 vec_cross(const Vec3& a, const Vec3& b) {
  return {
      a.y * b.z - a.z * b.y,
      a.z * b.x - a.x * b.z,
      a.x * b.y - a.y * b.x,
  };
}

Vec3 vec_norm(const Vec3& v) {
  const double len = std::sqrt(vec_dot(v, v));
  if (len < 1e-9) return {0.0, 0.0, -1.0};
  return vec_scale(v, 1.0 / len);
}

}  // namespace

std::string zoom_level_id(AtlasZoomLevel level) {
  switch (level) {
    case AtlasZoomLevel::World: return "world";
    case AtlasZoomLevel::Region: return "region";
    case AtlasZoomLevel::District: return "district";
    case AtlasZoomLevel::Street: return "street";
    case AtlasZoomLevel::Scene: return "scene";
  }
  return "world";
}

std::string zoom_level_label(AtlasZoomLevel level) {
  switch (level) {
    case AtlasZoomLevel::World: return "World";
    case AtlasZoomLevel::Region: return "Region";
    case AtlasZoomLevel::District: return "District";
    case AtlasZoomLevel::Street: return "Street";
    case AtlasZoomLevel::Scene: return "Scene";
  }
  return "World";
}

bool parse_zoom_level(std::string_view text, AtlasZoomLevel& out) {
  const std::string lower = to_lower_ascii(text);
  if (lower == "world") {
    out = AtlasZoomLevel::World;
    return true;
  }
  if (lower == "region") {
    out = AtlasZoomLevel::Region;
    return true;
  }
  if (lower == "district") {
    out = AtlasZoomLevel::District;
    return true;
  }
  if (lower == "street") {
    out = AtlasZoomLevel::Street;
    return true;
  }
  if (lower == "scene") {
    out = AtlasZoomLevel::Scene;
    return true;
  }
  return false;
}

double default_zoom_for_level(AtlasZoomLevel level, const ZoomThresholds& t) {
  switch (level) {
    case AtlasZoomLevel::World: return 1.0;
    case AtlasZoomLevel::Region: return 0.5 * (t.region_min + t.district_min);
    case AtlasZoomLevel::District: return 0.5 * (t.district_min + t.street_min);
    case AtlasZoomLevel::Street: return 0.5 * (t.street_min + t.scene_exit);
    case AtlasZoomLevel::Scene: return std::min(t.max_zoom, t.scene_enter + 0.30);
  }
  return 1.0;
}

AtlasZoomLevel classify_zoom_level(double zoom, AtlasZoomLevel previous, const ZoomThresholds& t) {
  if (previous == AtlasZoomLevel::Scene) {
    if (zoom >= t.scene_exit) return AtlasZoomLevel::Scene;
  } else {
    if (zoom >= t.scene_enter) return AtlasZoomLevel::Scene;
  }
  if (zoom >= t.street_min) return AtlasZoomLevel::Street;
  if (zoom >= t.district_min) return AtlasZoomLevel::District;
  if (zoom >= t.region_min) return AtlasZoomLevel::Region;
  return AtlasZoomLevel::World;
}

double zoom_band_progress(double zoom, AtlasZoomLevel level, const ZoomThresholds& t) {
  double lo = t.min_zoom;
  double hi = t.region_min;
  switch (level) {
    case AtlasZoomLevel::World:
      lo = t.min_zoom;
      hi = t.region_min;
      break;
    case AtlasZoomLevel::Region:
      lo = t.region_min;
      hi = t.district_min;
      break;
    case AtlasZoomLevel::District:
      lo = t.district_min;
      hi = t.street_min;
      break;
    case AtlasZoomLevel::Street:
      lo = t.street_min;
      hi = t.scene_enter;
      break;
    case AtlasZoomLevel::Scene:
      lo = t.scene_exit;
      hi = t.max_zoom;
      break;
  }
  if (hi <= lo) return 1.0;
  return clamp_d((zoom - lo) / (hi - lo), 0.0, 1.0);
}

LodDescriptor lod_for_level(AtlasZoomLevel level, double zoom, const ZoomThresholds& t) {
  LodDescriptor d;
  d.level = level;
  d.label = zoom_level_label(level);
  const double prog = zoom_band_progress(zoom, level, t);
  switch (level) {
    case AtlasZoomLevel::World:
      d.show_world_labels = true;
      d.show_region_vignettes = false;
      d.show_district_grid = false;
      d.show_street_markers = false;
      d.show_scene_placeholder = false;
      d.show_surroundings = false;
      d.show_buildings = false;
      d.building_lod = 2;
      d.grid_spacing_meters = 500.0;
      d.detail_alpha = 1.0;
      break;
    case AtlasZoomLevel::Region:
      d.show_world_labels = true;
      d.show_region_vignettes = true;
      d.show_district_grid = false;
      d.show_street_markers = false;
      d.show_scene_placeholder = false;
      d.show_surroundings = false;
      d.show_buildings = false;
      d.building_lod = 2;
      d.grid_spacing_meters = 100.0;
      d.detail_alpha = clamp_d(0.35 + 0.65 * prog, 0.0, 1.0);
      break;
    case AtlasZoomLevel::District:
      d.show_world_labels = false;
      d.show_region_vignettes = true;
      d.show_district_grid = true;
      d.show_street_markers = false;
      d.show_scene_placeholder = false;
      d.show_surroundings = false;
      d.show_buildings = true;
      d.building_lod = 2;
      d.grid_spacing_meters = 25.0;
      d.detail_alpha = clamp_d(0.4 + 0.6 * prog, 0.0, 1.0);
      break;
    case AtlasZoomLevel::Street:
      d.show_world_labels = false;
      d.show_region_vignettes = true;
      d.show_district_grid = true;
      d.show_street_markers = true;
      d.show_scene_placeholder = false;
      d.show_surroundings = true;
      d.show_buildings = true;
      d.building_lod = 1;
      d.grid_spacing_meters = 5.0;
      d.detail_alpha = clamp_d(0.5 + 0.5 * prog, 0.0, 1.0);
      break;
    case AtlasZoomLevel::Scene:
      d.show_world_labels = false;
      d.show_region_vignettes = false;
      d.show_district_grid = true;
      d.show_street_markers = true;
      d.show_scene_placeholder = true;
      d.show_surroundings = true;
      d.show_buildings = true;
      d.building_lod = 0;
      d.grid_spacing_meters = 2.0;
      d.detail_alpha = 1.0;
      break;
  }
  return d;
}

// ---------------------------------------------------------------------------
// SmoothZoomState
// ---------------------------------------------------------------------------
void SmoothZoomState::sync(double zoom) {
  current_zoom = zoom;
  target_zoom = zoom;
  active = false;
}

void SmoothZoomState::add_wheel_delta(double angle_delta_y, double cursor_x, double cursor_y,
                                      const ZoomThresholds& t) {
  const double steps = angle_delta_y / 120.0;
  const double factor = std::pow(kWheelZoomBase, steps);
  set_target(target_zoom * factor, cursor_x, cursor_y, t);
}

void SmoothZoomState::add_pinch_factor(double scale_factor, double cursor_x, double cursor_y,
                                       const ZoomThresholds& t) {
  if (!std::isfinite(scale_factor) || scale_factor <= 0.0) return;
  set_target(target_zoom * scale_factor, cursor_x, cursor_y, t);
}

void SmoothZoomState::set_target(double zoom, double cursor_x, double cursor_y,
                                 const ZoomThresholds& t) {
  target_zoom = clamp_d(zoom, t.min_zoom, t.max_zoom);
  anchor_x = cursor_x;
  anchor_y = cursor_y;
  active = std::fabs(target_zoom - current_zoom) > 1e-4;
}

bool SmoothZoomState::step(double dt_sec, double& pan_x, double& pan_y, const ZoomThresholds& t) {
  if (!active || dt_sec <= 0.0) return false;
  const double old_z = std::max(1e-6, current_zoom);
  const double alpha = 1.0 - std::exp(-damping_rate * dt_sec);
  double next_z = current_zoom + (target_zoom - current_zoom) * alpha;
  if (std::fabs(target_zoom - next_z) < 1e-4) {
    next_z = target_zoom;
    active = false;
  }
  next_z = clamp_d(next_z, t.min_zoom, t.max_zoom);
  const double ratio = next_z / old_z;
  pan_x = anchor_x - (anchor_x - pan_x) * ratio;
  pan_y = anchor_y - (anchor_y - pan_y) * ratio;
  current_zoom = next_z;
  return active;
}

// ---------------------------------------------------------------------------
// PanInertiaState
// ---------------------------------------------------------------------------
void PanInertiaState::begin_drag() {
  vx = 0.0;
  vy = 0.0;
  coasting = false;
}

void PanInertiaState::sample_drag(double dx, double dy, double dt_sec) {
  if (dt_sec <= 1e-4) return;
  const double inst_vx = clamp_d(dx / dt_sec, -4000.0, 4000.0);
  const double inst_vy = clamp_d(dy / dt_sec, -4000.0, 4000.0);
  // Exponential velocity smoothing to filter single-frame jitter.
  constexpr double kBlend = 0.45;
  vx = vx * (1.0 - kBlend) + inst_vx * kBlend;
  vy = vy * (1.0 - kBlend) + inst_vy * kBlend;
}

void PanInertiaState::release_drag() {
  const double speed = std::hypot(vx, vy);
  coasting = speed >= stop_speed;
  if (!coasting) {
    vx = 0.0;
    vy = 0.0;
  }
}

void PanInertiaState::stop() {
  vx = 0.0;
  vy = 0.0;
  coasting = false;
}

bool PanInertiaState::step(double dt_sec, double& out_dx, double& out_dy) {
  out_dx = 0.0;
  out_dy = 0.0;
  if (!coasting || dt_sec <= 0.0) return false;
  const double decay = std::exp(-friction * dt_sec);
  // Exact integral of v(t) = v0 * exp(-friction * t) over [0, dt].
  const double factor = (friction > 1e-6) ? ((1.0 - decay) / friction) : dt_sec;
  out_dx = vx * factor;
  out_dy = vy * factor;
  vx *= decay;
  vy *= decay;
  if (std::hypot(vx, vy) < stop_speed) {
    stop();
  }
  return coasting;
}

// ---------------------------------------------------------------------------
// SceneCamera
// ---------------------------------------------------------------------------
void SceneCamera::reset() {
  mode = CameraMode::Orbit;
  target = {0.0, 0.0, 0.0};
  walk_pos = {0.0, eye_height, 14.0};
  yaw_deg = 32.0;
  pitch_deg = 24.0;
  distance = 22.0;
}

void SceneCamera::set_mode(CameraMode next_mode) {
  if (mode == next_mode) return;
  if (next_mode == CameraMode::Walk) {
    const Vec3 eye = eye_position();
    walk_pos = {eye.x, eye_height, eye.z};
    // Look toward the former orbit target along a level/slight pitch.
    pitch_deg = clamp_d(-pitch_deg * 0.4, -75.0, 75.0);
  } else {
    // Place orbit target 14m ahead of the walk position on the ground plane.
    const Vec3 fwd = forward_vector();
    target = {walk_pos.x + fwd.x * 14.0, 0.0, walk_pos.z + fwd.z * 14.0};
    distance = 16.0;
    pitch_deg = clamp_d(std::max(18.0, -pitch_deg), 5.0, 82.0);
  }
  mode = next_mode;
}

void SceneCamera::toggle_mode() {
  set_mode(mode == CameraMode::Orbit ? CameraMode::Walk : CameraMode::Orbit);
}

void SceneCamera::orbit_or_look(double delta_yaw_deg, double delta_pitch_deg) {
  yaw_deg = std::fmod(yaw_deg + delta_yaw_deg, 360.0);
  if (yaw_deg < -180.0) yaw_deg += 360.0;
  if (yaw_deg > 180.0) yaw_deg -= 360.0;
  if (mode == CameraMode::Orbit) {
    pitch_deg = clamp_d(pitch_deg + delta_pitch_deg, 5.0, 82.0);
  } else {
    pitch_deg = clamp_d(pitch_deg + delta_pitch_deg, -75.0, 75.0);
  }
}

void SceneCamera::dolly(double factor) {
  if (!std::isfinite(factor) || factor <= 0.0) return;
  if (mode == CameraMode::Orbit) {
    distance = clamp_d(distance * factor, 3.0, 120.0);
  } else {
    // In Walk mode, dolly steps forward/backward along horizontal facing.
    move_walk((1.0 - factor) * 6.0, 0.0, 0.0);
  }
}

void SceneCamera::pan_ground(double right_meters, double forward_meters) {
  const double yaw_rad = yaw_deg * kDegToRad;
  const Vec3 fwd_xz{std::sin(yaw_rad), 0.0, -std::cos(yaw_rad)};
  const Vec3 right_xz{std::cos(yaw_rad), 0.0, std::sin(yaw_rad)};
  const Vec3 delta = vec_add(vec_scale(right_xz, right_meters), vec_scale(fwd_xz, forward_meters));
  if (mode == CameraMode::Orbit) {
    target = vec_add(target, delta);
  } else {
    walk_pos = vec_add(walk_pos, delta);
  }
}

void SceneCamera::move_walk(double forward_meters, double right_meters, double up_meters) {
  const double yaw_rad = yaw_deg * kDegToRad;
  const Vec3 fwd_xz{std::sin(yaw_rad), 0.0, -std::cos(yaw_rad)};
  const Vec3 right_xz{std::cos(yaw_rad), 0.0, std::sin(yaw_rad)};
  const Vec3 delta = vec_add(vec_scale(fwd_xz, forward_meters), vec_scale(right_xz, right_meters));
  if (mode == CameraMode::Walk) {
    walk_pos.x += delta.x;
    walk_pos.y = clamp_d(walk_pos.y + up_meters, 0.5, 40.0);
    walk_pos.z += delta.z;
  } else {
    target.x += delta.x;
    target.z += delta.z;
  }
}

Vec3 SceneCamera::eye_position() const {
  if (mode == CameraMode::Walk) {
    return walk_pos;
  }
  const double yaw_rad = yaw_deg * kDegToRad;
  const double pitch_rad = pitch_deg * kDegToRad;
  const double horiz = distance * std::cos(pitch_rad);
  // Looking along (+sin(yaw), -sin(pitch), -cos(yaw)), so eye sits opposite.
  return {
      target.x - std::sin(yaw_rad) * horiz,
      target.y + distance * std::sin(pitch_rad),
      target.z + std::cos(yaw_rad) * horiz,
  };
}

Vec3 SceneCamera::forward_vector() const {
  if (mode == CameraMode::Orbit) {
    return vec_norm(vec_sub(target, eye_position()));
  }
  const double yaw_rad = yaw_deg * kDegToRad;
  const double pitch_rad = pitch_deg * kDegToRad;
  return vec_norm({
      std::sin(yaw_rad) * std::cos(pitch_rad),
      std::sin(pitch_rad),
      -std::cos(yaw_rad) * std::cos(pitch_rad),
  });
}

Vec3 SceneCamera::right_vector() const {
  return vec_norm(vec_cross(forward_vector(), {0.0, 1.0, 0.0}));
}

Vec3 SceneCamera::up_vector() const {
  return vec_norm(vec_cross(right_vector(), forward_vector()));
}

ProjectedPoint SceneCamera::project(const Vec3& world_pt, double viewport_w,
                                    double viewport_h) const {
  ProjectedPoint out;
  if (viewport_w <= 1.0 || viewport_h <= 1.0) return out;
  const Vec3 eye = eye_position();
  const Vec3 fwd = forward_vector();
  const Vec3 right = right_vector();
  const Vec3 up = up_vector();
  const Vec3 rel = vec_sub(world_pt, eye);
  const double z = vec_dot(rel, fwd);
  out.depth = z;
  if (z <= near_plane) return out;
  const double x = vec_dot(rel, right);
  const double y = vec_dot(rel, up);
  const double focal = (viewport_h * 0.5) / std::tan((fov_y_deg * 0.5) * kDegToRad);
  out.x = viewport_w * 0.5 + (x / z) * focal;
  out.y = viewport_h * 0.5 - (y / z) * focal;
  out.visible = true;
  return out;
}

bool SceneCamera::project_segment(const Vec3& a, const Vec3& b, double viewport_w,
                                  double viewport_h, ProjectedPoint& out_a,
                                  ProjectedPoint& out_b) const {
  if (viewport_w <= 1.0 || viewport_h <= 1.0) return false;
  const Vec3 eye = eye_position();
  const Vec3 fwd = forward_vector();
  const double za = vec_dot(vec_sub(a, eye), fwd);
  const double zb = vec_dot(vec_sub(b, eye), fwd);
  if (za <= near_plane && zb <= near_plane) return false;
  Vec3 pa = a;
  Vec3 pb = b;
  if (za <= near_plane) {
    const double t = (near_plane + 1e-4 - za) / (zb - za);
    pa = {a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t};
  } else if (zb <= near_plane) {
    const double t = (near_plane + 1e-4 - zb) / (za - zb);
    pb = {b.x + (a.x - b.x) * t, b.y + (a.y - b.y) * t, b.z + (a.z - b.z) * t};
  }
  out_a = project(pa, viewport_w, viewport_h);
  out_b = project(pb, viewport_w, viewport_h);
  return out_a.visible && out_b.visible;
}

double normalize_heading_deg(double yaw_deg) {
  if (!std::isfinite(yaw_deg)) return 0.0;
  double norm = std::fmod(yaw_deg, 360.0);
  if (norm < 0.0) norm += 360.0;
  if (norm >= 360.0 || std::fabs(norm) < 1e-12) norm = 0.0;
  return norm;
}

std::string compass_cardinal(double yaw_deg) {
  static constexpr const char* kPoints[8] = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"};
  const double norm = normalize_heading_deg(yaw_deg);
  const int sector = static_cast<int>(std::floor((norm + 22.5) / 45.0)) % 8;
  return kPoints[sector];
}

std::string format_compass_heading(double yaw_deg) {
  const double norm = normalize_heading_deg(yaw_deg);
  const int deg = static_cast<int>(std::lround(norm)) % 360;
  return compass_cardinal(static_cast<double>(deg)) + " · " + std::to_string(deg) + "°";
}

// ---------------------------------------------------------------------------
// Breadcrumbs & Deep-Link
// ---------------------------------------------------------------------------
std::vector<BreadcrumbItem> build_breadcrumbs(AtlasZoomLevel current_level,
                                              const std::string& region_name,
                                              const std::string& district_label,
                                              double u,
                                              double v,
                                              const ZoomThresholds& t) {
  std::vector<BreadcrumbItem> items;
  auto push = [&](AtlasZoomLevel lvl, std::string lbl) {
    BreadcrumbItem item;
    item.level = lvl;
    item.label = std::move(lbl);
    item.target_zoom = default_zoom_for_level(lvl, t);
    item.current = (lvl == current_level);
    items.push_back(std::move(item));
  };
  push(AtlasZoomLevel::World, "World");
  if (static_cast<int>(current_level) >= static_cast<int>(AtlasZoomLevel::Region)) {
    push(AtlasZoomLevel::Region, region_name.empty() ? "Region" : region_name);
  }
  if (static_cast<int>(current_level) >= static_cast<int>(AtlasZoomLevel::District)) {
    push(AtlasZoomLevel::District, district_label.empty() ? "District" : district_label);
  }
  if (static_cast<int>(current_level) >= static_cast<int>(AtlasZoomLevel::Street)) {
    push(AtlasZoomLevel::Street, "Street (" + fmt_fixed(u, 2) + ", " + fmt_fixed(v, 2) + ")");
  }
  if (current_level == AtlasZoomLevel::Scene) {
    push(AtlasZoomLevel::Scene, "Scene");
  }
  return items;
}

std::string format_scene_deep_link(const SceneLocationLink& link) {
  std::string out = "rogueplay://atlas/scene?";
  bool first = true;
  auto add = [&](std::string_view k, const std::string& v) {
    if (!first) out.push_back('&');
    first = false;
    out.append(k);
    out.push_back('=');
    out.append(url_encode_simple(v));
  };
  if (!link.region_id.empty()) add("region", link.region_id);
  add("u", fmt_fixed(clamp_d(link.u, 0.0, 1.0), 4));
  add("v", fmt_fixed(clamp_d(link.v, 0.0, 1.0), 4));
  add("level", zoom_level_id(link.level));
  add("zoom", fmt_fixed(link.zoom, 2));
  add("cam", link.camera_mode == CameraMode::Walk ? "walk" : "orbit");
  add("yaw", fmt_fixed(link.yaw_deg, 1));
  add("pitch", fmt_fixed(link.pitch_deg, 1));
  add("dist", fmt_fixed(link.distance, 1));
  if (link.camera_mode == CameraMode::Walk && link.has_walk_pos) {
    add("wx", fmt_fixed(clamp_d(link.walk_x, -1000.0, 1000.0), 1));
    add("wz", fmt_fixed(clamp_d(link.walk_z, -1000.0, 1000.0), 1));
  }
  return out;
}

bool parse_scene_deep_link(std::string_view uri, SceneLocationLink& out) {
  const size_t qpos = uri.find('?');
  if (qpos == std::string_view::npos) return false;
  const std::string_view prefix = uri.substr(0, qpos);
  if (prefix.find("atlas") == std::string_view::npos) return false;

  SceneLocationLink parsed;
  bool has_any = false;
  bool has_wx = false;
  bool has_wz = false;
  std::string_view qs = uri.substr(qpos + 1);
  while (!qs.empty()) {
    const size_t amp = qs.find('&');
    const std::string_view pair = (amp == std::string_view::npos) ? qs : qs.substr(0, amp);
    qs = (amp == std::string_view::npos) ? std::string_view{} : qs.substr(amp + 1);
    const size_t eq = pair.find('=');
    if (eq == std::string_view::npos) continue;
    const std::string key = to_lower_ascii(pair.substr(0, eq));
    const std::string val = url_decode_simple(pair.substr(eq + 1));
    double num = 0.0;
    if (key == "region") {
      parsed.region_id = val;
      has_any = true;
    } else if (key == "u" && parse_double_classic(val, num)) {
      parsed.u = clamp_d(num, 0.0, 1.0);
      has_any = true;
    } else if (key == "v" && parse_double_classic(val, num)) {
      parsed.v = clamp_d(num, 0.0, 1.0);
      has_any = true;
    } else if (key == "level") {
      AtlasZoomLevel lvl = AtlasZoomLevel::World;
      if (!parse_zoom_level(val, lvl)) return false;
      parsed.level = lvl;
      has_any = true;
    } else if (key == "zoom" && parse_double_classic(val, num)) {
      parsed.zoom = clamp_d(num, 0.25, 8.0);
      has_any = true;
    } else if (key == "cam") {
      const std::string lower = to_lower_ascii(val);
      if (lower == "walk") {
        parsed.camera_mode = CameraMode::Walk;
      } else if (lower == "orbit") {
        parsed.camera_mode = CameraMode::Orbit;
      } else {
        return false;
      }
      has_any = true;
    } else if (key == "yaw" && parse_double_classic(val, num)) {
      parsed.yaw_deg = num;
      has_any = true;
    } else if (key == "pitch" && parse_double_classic(val, num)) {
      parsed.pitch_deg = num;
      has_any = true;
    } else if (key == "dist" && parse_double_classic(val, num)) {
      parsed.distance = clamp_d(num, 3.0, 120.0);
      has_any = true;
    } else if (key == "wx" && parse_double_classic(val, num)) {
      parsed.walk_x = clamp_d(num, -1000.0, 1000.0);
      has_wx = true;
    } else if (key == "wz" && parse_double_classic(val, num)) {
      parsed.walk_z = clamp_d(num, -1000.0, 1000.0);
      has_wz = true;
    }
  }
  parsed.has_walk_pos = has_wx && has_wz;
  if (!has_any) return false;
  out = std::move(parsed);
  return true;
}

}  // namespace rp::dashboard::atlas_scene
