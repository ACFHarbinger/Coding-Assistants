#include "scene_placement.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <sstream>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_scene {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

std::string sanitize_id(std::string_view raw) {
  std::string out;
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '_' || c == '-') {
      out.push_back(static_cast<char>(std::tolower(c)));
    }
  }
  return out;
}

std::string humanize(std::string_view slug) {
  std::string out;
  bool cap = true;
  for (unsigned char c : slug) {
    if (c == '_' || c == '-' || c == ' ') {
      if (!out.empty() && out.back() != ' ') out.push_back(' ');
      cap = true;
    } else if (std::isalnum(c)) {
      out.push_back(static_cast<char>(cap ? std::toupper(c) : std::tolower(c)));
      cap = false;
    }
  }
  return out;
}

bool parse_world_uv(const JsonValue& item, double& u, double& v) {
  const JsonValue* uv = item.get("world_uv");
  if (!uv || !uv->is_array()) return false;
  const auto* arr = uv->as_array();
  if (!arr || arr->size() < 2) return false;
  if (!(*arr)[0].is_number() || !(*arr)[1].is_number()) return false;
  u = (*arr)[0].as_double();
  v = (*arr)[1].as_double();
  return std::isfinite(u) && std::isfinite(v);
}

}  // namespace

Footprint footprint_for_kind(std::string_view kind) {
  const std::string k(kind);
  if (k == "harbour_town") return {24.0, 20.0, 8.5};
  if (k == "temple") return {16.0, 16.0, 11.0};
  if (k == "ruins") return {22.0, 18.0, 7.5};
  if (k == "spires") return {14.0, 14.0, 18.0};
  if (k == "shrine_gate") return {8.0, 4.0, 6.5};
  if (k == "courtyard") return {20.0, 20.0, 9.0};
  if (k == "hall" || k == "gallery" || k == "gallery_hall" || k == "academy") {
    return {16.0, 12.0, 10.0};
  }
  if (k == "salon") return {12.0, 10.0, 8.0};
  if (k == "citadel") return {22.0, 22.0, 14.0};
  if (k == "villa") return {14.0, 12.0, 8.0};
  if (k == "compound") return {18.0, 16.0, 9.0};
  if (k == "sparring") return {12.0, 12.0, 6.0};
  return {14.0, 12.0, 8.0};
}

BuildingLodTier building_lod_for_level(AtlasZoomLevel level) {
  switch (level) {
    case AtlasZoomLevel::Scene:
      return BuildingLodTier::Full;
    case AtlasZoomLevel::Street:
      return BuildingLodTier::Street;
    default:
      return BuildingLodTier::District;
  }
}

void uv_to_east_south(double world_u, double world_v, double origin_u, double origin_v,
                      double meters_per_uv, double& east_m, double& south_m) {
  east_m = (world_u - origin_u) * meters_per_uv;
  south_m = (world_v - origin_v) * meters_per_uv;
}

Aabb2 site_aabb(const BuildingSite& site) {
  const double hx = site.footprint.east_m * 0.5;
  const double hz = site.footprint.south_m * 0.5;
  return {site.east_m - hx, site.south_m - hz, site.east_m + hx, site.south_m + hz};
}

bool aabb_overlap(const Aabb2& a, const Aabb2& b, double padding_m) {
  return aabb_overlap_depth(a, b) > padding_m;
}

double aabb_overlap_depth(const Aabb2& a, const Aabb2& b) {
  const double ox = std::min(a.max_x, b.max_x) - std::max(a.min_x, b.min_x);
  const double oz = std::min(a.max_z, b.max_z) - std::max(a.min_z, b.min_z);
  if (ox <= 0.0 || oz <= 0.0) return 0.0;
  return std::min(ox, oz);
}

void place_buildings(std::vector<BuildingSite>& sites, double origin_u, double origin_v,
                     double meters_per_uv) {
  for (auto& site : sites) {
    if (!site.has_world_uv) {
      site.placed = false;
      site.skip_reason = "missing world_uv";
      continue;
    }
    if (site.footprint.east_m <= 0.0 || site.footprint.south_m <= 0.0) {
      site.footprint = footprint_for_kind(site.kind);
    }
    uv_to_east_south(site.world_u, site.world_v, origin_u, origin_v, meters_per_uv, site.east_m,
                     site.south_m);
    site.placed = true;
    site.skip_reason.clear();
  }
}

std::vector<OverlapHit> find_overlaps(const std::vector<BuildingSite>& sites, double padding_m) {
  std::vector<OverlapHit> hits;
  for (std::size_t i = 0; i < sites.size(); ++i) {
    if (!sites[i].placed) continue;
    const Aabb2 a = site_aabb(sites[i]);
    for (std::size_t j = i + 1; j < sites.size(); ++j) {
      if (!sites[j].placed) continue;
      const Aabb2 b = site_aabb(sites[j]);
      const double depth = aabb_overlap_depth(a, b);
      if (depth > padding_m) {
        hits.push_back({sites[i].id, sites[j].id, depth});
      }
    }
  }
  return hits;
}

bool all_coordinates_resolved(const std::vector<BuildingSite>& sites) {
  if (sites.empty()) return true;
  for (const auto& s : sites) {
    if (!s.placed) return false;
  }
  return true;
}

std::vector<SurroundingPiece> build_surroundings(const std::vector<BuildingSite>& sites,
                                                 unsigned seed) {
  (void)seed;
  std::vector<SurroundingPiece> out;

  // 20 × 20 m cobble field at the scene origin (Kimi street-corner footprint).
  out.push_back({SurroundingKind::Ground, 0.0, -0.08, 0.0, kStreetFootprintM, 0.16,
                 kStreetFootprintM, 0.0});

  for (int i = 0; i < 10; ++i) {
    const double x = -6.1 + static_cast<double>(i) * 0.8;
    out.push_back({SurroundingKind::Pavement, x, 0.11, 1.22, 0.775, 0.17, 1.48, 0.0});
  }
  out.push_back({SurroundingKind::Curb, -2.5, 0.13, 0.46, 8.4, 0.26, 0.18, 0.0});
  out.push_back({SurroundingKind::Lamp, 4.1, 0.0, -0.05, 0.18, 4.02, 0.18, 0.0});
  out.push_back({SurroundingKind::Crate, 3.4, 0.0, 2.1, 0.55, 0.48, 0.50, 8.0});
  out.push_back({SurroundingKind::Crate, 4.05, 0.0, 2.35, 0.42, 0.36, 0.40, -12.0});
  out.push_back({SurroundingKind::Crate, 3.7, 0.48, 2.2, 0.38, 0.32, 0.36, 4.0});
  out.push_back({SurroundingKind::Drain, 3.65, 0.055, -2.25, 1.0, 0.05, 0.52, 0.0});

  int paths = 0;
  for (const auto& site : sites) {
    if (!site.placed) continue;
    const double dist = std::hypot(site.east_m, site.south_m);
    if (dist < 4.0 || dist > 90.0) continue;
    const double mx = site.east_m * 0.45;
    const double mz = site.south_m * 0.45;
    const double yaw = std::atan2(site.east_m, site.south_m) * 180.0 / 3.141592653589793;
    const double len = std::min(18.0, dist * 0.55);
    out.push_back({SurroundingKind::Path, mx, 0.04, mz, 1.6, 0.08, len, yaw});
    if (++paths >= 6) break;
  }
  return out;
}

bool load_world_map_sites(const std::filesystem::path& world_map_json, std::string_view region_id,
                          std::vector<BuildingSite>& out) {
  out.clear();
  const std::string want = sanitize_id(region_id);
  std::error_code ec;
  if (world_map_json.empty() || !std::filesystem::is_regular_file(world_map_json, ec)) {
    return false;
  }
  std::ifstream in(world_map_json);
  if (!in.is_open()) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  JsonValue root;
  std::string err;
  if (!JsonParser(ss.str()).parse(root, &err) || !root.is_object()) return false;

  const JsonValue* regions = nullptr;
  if (const auto* cont = root.get("continent"); cont && cont->is_object()) {
    regions = cont->get("regions");
  }
  if (!regions) regions = root.get("regions");
  if (!regions || !regions->is_array()) return false;

  bool any_region = false;
  for (const auto& reg : *regions->as_array()) {
    if (!reg.is_object()) continue;
    const std::string rid = sanitize_id(reg.str_or("id"));
    if (rid.empty()) continue;
    if (!want.empty() && rid != want) continue;
    any_region = true;
    const auto* blds = reg.get("buildings");
    if (!blds || !blds->is_array()) continue;
    for (const auto& item : *blds->as_array()) {
      if (!item.is_object()) continue;
      BuildingSite site;
      site.region_id = rid;
      site.id = sanitize_id(item.str_or("id"));
      if (site.id.empty()) continue;
      site.title = item.str_or("title");
      if (site.title.empty()) site.title = humanize(site.id);
      site.kind = item.str_or("kind");
      site.footprint = footprint_for_kind(site.kind);
      double u = 0.0;
      double v = 0.0;
      if (parse_world_uv(item, u, v)) {
        site.world_u = u;
        site.world_v = v;
        site.has_world_uv = true;
      }
      out.push_back(std::move(site));
    }
    if (!want.empty()) return true;
  }
  return want.empty() ? any_region : false;
}

std::string surrounding_kind_id(SurroundingKind kind) {
  switch (kind) {
    case SurroundingKind::Ground:
      return "ground";
    case SurroundingKind::Pavement:
      return "pavement";
    case SurroundingKind::Curb:
      return "curb";
    case SurroundingKind::Path:
      return "path";
    case SurroundingKind::Lamp:
      return "lamp";
    case SurroundingKind::Crate:
      return "crate";
    case SurroundingKind::Drain:
      return "drain";
  }
  return "ground";
}

int scene_glb_lod(double distance_m, double radius_m, int tier_floor,
                  const rp::dashboard::atlas_buildings::LodSet& lods) {
  namespace ab = rp::dashboard::atlas_buildings;
  const int by_distance = ab::desired_lod_for_distance(distance_m, radius_m);
  return ab::choose_available_lod(std::max(by_distance, std::clamp(tier_floor, 0, 2)), lods);
}

}  // namespace rp::dashboard::atlas_scene
