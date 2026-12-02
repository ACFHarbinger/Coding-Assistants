#include "scene_placement.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <limits>
#include <locale>
#include <sstream>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_scene {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

constexpr double kPi = 3.141592653589793;
constexpr double kInf = std::numeric_limits<double>::infinity();
// How far the street corner may move to get off a building footprint.
constexpr double kCornerSearchM = 160.0;
constexpr double kCornerSearchStepM = 2.0;
// Paths shorter than this (the corner pad nearly touches the wall) are not drawn.
constexpr double kMinPathM = 3.0;
constexpr int kMaxPaths = 6;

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

// |cos| and |sin| of a yaw, exact on quarter turns so 90° swaps axes without float dust.
void abs_cos_sin(double yaw_deg, double& c, double& s) {
  if (!std::isfinite(yaw_deg)) yaw_deg = 0.0;
  double a = std::fmod(yaw_deg, 360.0);
  if (a < 0.0) a += 360.0;
  const double q = std::round(a / 90.0);
  if (std::fabs(a - q * 90.0) < 1e-6) {
    const bool odd = (static_cast<int>(q) % 2) != 0;
    c = odd ? 0.0 : 1.0;
    s = odd ? 1.0 : 0.0;
    return;
  }
  const double r = a * kPi / 180.0;
  c = std::fabs(std::cos(r));
  s = std::fabs(std::sin(r));
}

bool finite_positive(double v) {
  return std::isfinite(v) && v > 0.0;
}

Aabb2 grown(const Aabb2& b, double by) {
  return {b.min_x - by, b.min_z - by, b.max_x + by, b.max_z + by};
}

// Parameter interval [t0, t1] where the full line p + t*d (d unit) is inside `b`.
bool line_box_interval(double px, double pz, double dx, double dz, const Aabb2& b, double& t0,
                       double& t1) {
  t0 = -kInf;
  t1 = kInf;
  const double p[2] = {px, pz};
  const double d[2] = {dx, dz};
  const double lo[2] = {b.min_x, b.min_z};
  const double hi[2] = {b.max_x, b.max_z};
  for (int i = 0; i < 2; ++i) {
    if (std::fabs(d[i]) < 1e-12) {
      if (p[i] < lo[i] || p[i] > hi[i]) return false;
      continue;
    }
    double a = (lo[i] - p[i]) / d[i];
    double c = (hi[i] - p[i]) / d[i];
    if (a > c) std::swap(a, c);
    t0 = std::max(t0, a);
    t1 = std::min(t1, c);
  }
  return t0 <= t1;
}

// Interval of t where a band of half-width hw, centred on the line p + t*d and swept along
// it, touches box `b` (the band's cross-section is the segment p + t*d ± hw*n). Exact for a
// box: the extremes are a band edge entering/leaving a face or a box corner on the band.
bool band_box_interval(double px, double pz, double dx, double dz, double hw, const Aabb2& b,
                       double& t_in, double& t_out) {
  const double nx = -dz;
  const double nz = dx;
  t_in = kInf;
  t_out = -kInf;
  for (const double u : {-hw, hw}) {
    double a = 0.0;
    double c = 0.0;
    if (line_box_interval(px + u * nx, pz + u * nz, dx, dz, b, a, c)) {
      t_in = std::min(t_in, a);
      t_out = std::max(t_out, c);
    }
  }
  const double cx[4] = {b.min_x, b.max_x, b.max_x, b.min_x};
  const double cz[4] = {b.min_z, b.min_z, b.max_z, b.max_z};
  for (int k = 0; k < 4; ++k) {
    const double vx = cx[k] - px;
    const double vz = cz[k] - pz;
    if (std::fabs(vx * nx + vz * nz) <= hw) {
      const double t = vx * dx + vz * dz;
      t_in = std::min(t_in, t);
      t_out = std::max(t_out, t);
    }
  }
  return t_in <= t_out;
}

// One decimal, always with a '.' (QApplication sets the C locale from the environment).
std::string fmt1(double v) {
  std::ostringstream ss;
  ss.imbue(std::locale::classic());
  ss << std::fixed << std::setprecision(1) << v;
  return ss.str();
}

// Euclidean distance from (x, z) to a box (0 inside).
double point_box_distance(double x, double z, const Aabb2& b) {
  const double dx = std::max({b.min_x - x, 0.0, x - b.max_x});
  const double dz = std::max({b.min_z - z, 0.0, z - b.max_z});
  return std::hypot(dx, dz);
}

}  // namespace

bool ModelBounds::valid() const {
  for (double v : {min_x, min_y, min_z, max_x, max_y, max_z}) {
    if (!std::isfinite(v)) return false;
  }
  const double sx = max_x - min_x;
  const double sy = max_y - min_y;
  const double sz = max_z - min_z;
  return sx > 1e-3 && sz > 1e-3 && sy >= 0.0 && sx < 1e5 && sy < 1e5 && sz < 1e5;
}

Footprint footprint_for_kind(std::string_view kind) {
  // Rounded LOD0 sizes of the current model generation (east × south × height, metres).
  const std::string k(kind);
  if (k == "harbour_town") return {30.0, 28.0, 13.0};   // island harbour town 29.7 × 27.5 × 13.2
  if (k == "temple") return {25.0, 23.0, 10.0};         // hydrangea temple 24.6 × 22.6 × 10.0
  if (k == "ruins") return {30.0, 27.0, 10.0};          // dead capital 29.5 × 27.1 × 9.9
  if (k == "spires") return {26.0, 28.0, 36.0};         // gothic spires 25.8 × 28.0 × 36.3
  if (k == "shrine_gate") return {20.0, 24.0, 11.0};    // weathered torii 19.5 × 23.6 × 11.3
  if (k == "courtyard") return {28.0, 28.0, 11.0};      // academy courtyard 28.4 × 28.4 × 11.4
  if (k == "academy") return {37.0, 20.0, 35.0};        // academy halls 37.0 × 19.5 × 34.9
  if (k == "gallery" || k == "gallery_hall") return {39.0, 28.0, 17.0};  // 39.0 × 28.0 × 17.0
  if (k == "hall" || k == "sparring") return {28.0, 20.0, 15.0};  // sparring 27.7 × 20.4 × 14.8
  if (k == "salon") return {20.0, 21.0, 16.0};          // velvet salon 19.6 × 21.2 × 16.0
  if (k == "citadel") return {38.0, 42.0, 37.0};        // sanctum citadel 38.0 × 42.0 × 36.9
  if (k == "villa") return {33.0, 23.0, 21.0};          // alchemist villa 32.8 × 22.7 × 20.5
  if (k == "compound") return {37.0, 33.0, 13.0};       // annex compound 37.4 × 33.3 × 13.5
  return Footprint{};                                   // typical: 28 × 24 × 14
}

std::string footprint_source_id(FootprintSource source) {
  switch (source) {
    case FootprintSource::Mesh:
      return "mesh";
    case FootprintSource::Stats:
      return "stats";
    case FootprintSource::Kind:
      return "kind";
  }
  return "kind";
}

Footprint footprint_from_size(double size_x_m, double size_z_m, double height_m, double yaw_deg) {
  double c = 1.0;
  double s = 0.0;
  abs_cos_sin(yaw_deg, c, s);
  Footprint f;
  f.east_m = c * size_x_m + s * size_z_m;
  f.south_m = s * size_x_m + c * size_z_m;
  f.height_m = height_m;
  return f;
}

Footprint footprint_from_bounds(const ModelBounds& b, double yaw_deg) {
  return footprint_from_size(b.max_x - b.min_x, b.max_z - b.min_z, b.max_y - b.min_y, yaw_deg);
}

ModelFit fit_model(const ModelBounds& b) {
  ModelFit fit;
  const double sx = b.max_x - b.min_x;
  const double sy = b.max_y - b.min_y;
  const double sz = b.max_z - b.min_z;
  fit.centre_x = 0.5 * (b.min_x + b.max_x);
  fit.centre_z = 0.5 * (b.min_z + b.max_z);
  fit.floor_y = b.min_y;
  fit.scale = 1.0;
  fit.radius_m = 0.5 * std::sqrt(sx * sx + sy * sy + sz * sz);
  fit.height_m = sy;
  return fit;
}

FootprintSource resolve_footprint(BuildingSite& site, const FootprintEvidence& ev) {
  const Footprint kind = footprint_for_kind(site.kind);
  if (ev.has_mesh_bounds && ev.mesh_bounds.valid()) {
    site.footprint = footprint_from_bounds(ev.mesh_bounds, site.yaw_deg);
    site.footprint_source = FootprintSource::Mesh;
  } else if (ev.has_stats_size && finite_positive(ev.stats_x_m) && finite_positive(ev.stats_z_m)) {
    const double h = finite_positive(ev.stats_height_m) ? ev.stats_height_m : kind.height_m;
    site.footprint = footprint_from_size(ev.stats_x_m, ev.stats_z_m, h, site.yaw_deg);
    site.footprint_source = FootprintSource::Stats;
  } else {
    site.footprint = footprint_from_size(kind.east_m, kind.south_m, kind.height_m, site.yaw_deg);
    site.footprint_source = FootprintSource::Kind;
  }
  return site.footprint_source;
}

FootprintSourceCounts count_footprint_sources(const std::vector<BuildingSite>& sites) {
  FootprintSourceCounts n;
  for (const auto& s : sites) {
    if (!s.placed) continue;
    switch (s.footprint_source) {
      case FootprintSource::Mesh:
        ++n.mesh;
        break;
      case FootprintSource::Stats:
        ++n.stats;
        break;
      case FootprintSource::Kind:
        ++n.kind;
        break;
    }
  }
  return n;
}

std::string describe_footprint_sources(const FootprintSourceCounts& n) {
  return "footprints " + std::to_string(n.mesh) + " mesh · " + std::to_string(n.stats) +
         " stats · " + std::to_string(n.kind) + " kind";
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

Aabb2 piece_aabb(const SurroundingPiece& piece) {
  double c = 1.0;
  double s = 0.0;
  abs_cos_sin(piece.yaw_deg, c, s);
  const double hx = 0.5 * (c * piece.w + s * piece.d);
  const double hz = 0.5 * (s * piece.w + c * piece.d);
  return {piece.x - hx, piece.z - hz, piece.x + hx, piece.z + hz};
}

double aabb_separation(const Aabb2& a, const Aabb2& b) {
  const double gx = std::max(a.min_x, b.min_x) - std::min(a.max_x, b.max_x);
  const double gz = std::max(a.min_z, b.min_z) - std::min(a.max_z, b.max_z);
  return std::max(gx, gz);
}

bool aabb_overlap(const Aabb2& a, const Aabb2& b, double padding_m) {
  return aabb_separation(a, b) < padding_m;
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
      site.footprint_source = FootprintSource::Kind;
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
      const double sep = aabb_separation(a, site_aabb(sites[j]));
      if (sep < padding_m) {
        hits.push_back({sites[i].id, sites[j].id, -sep});
      }
    }
  }
  return hits;
}

std::string describe_overlaps(const std::vector<OverlapHit>& hits, std::size_t max_listed) {
  if (hits.empty()) return {};
  std::string out = std::to_string(hits.size()) + (hits.size() == 1 ? " overlap: " : " overlaps: ");
  const std::size_t listed = std::min(hits.size(), std::max<std::size_t>(1, max_listed));
  for (std::size_t i = 0; i < listed; ++i) {
    const OverlapHit& h = hits[i];
    if (i > 0) out += ", ";
    out += h.id_a + "/" + h.id_b + " ";
    out += h.overlap_m > 0.0 ? fmt1(h.overlap_m) + " m" : "gap " + fmt1(-h.overlap_m) + " m";
  }
  if (hits.size() > listed) out += ", +" + std::to_string(hits.size() - listed) + " more";
  return out;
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

  std::vector<std::size_t> placed;
  std::vector<Aabb2> boxes;
  for (std::size_t i = 0; i < sites.size(); ++i) {
    if (!sites[i].placed) continue;
    placed.push_back(i);
    boxes.push_back(site_aabb(sites[i]));
  }

  // 1. Street corner: the origin, or the nearest spot whose pad keeps clear of every footprint.
  const double half_pad = kStreetCornerPadM * 0.5;
  auto pad_free = [&](double cx, double cz) {
    const Aabb2 pad{cx - half_pad, cz - half_pad, cx + half_pad, cz + half_pad};
    for (const Aabb2& b : boxes) {
      if (aabb_separation(pad, b) < kOverlapPaddingM) return false;
    }
    return true;
  };
  bool corner = pad_free(0.0, 0.0);
  double cx = 0.0;
  double cz = 0.0;
  for (double r = kCornerSearchStepM; !corner && r <= kCornerSearchM; r += kCornerSearchStepM) {
    // South (+Z, toward the default camera) first, then alternating east/west of it.
    for (int k = 0; k < 16 && !corner; ++k) {
      const int step = (k + 1) / 2;
      const double ang = (k % 2 == 1 ? 1.0 : -1.0) * step * 22.5 * kPi / 180.0;
      const double x = r * std::sin(ang);
      const double z = r * std::cos(ang);
      if (pad_free(x, z)) {
        corner = true;
        cx = x;
        cz = z;
      }
    }
  }
  if (!corner) return out;  // no free ground near the origin: draw the buildings only

  out.push_back({SurroundingKind::Ground, cx, -0.08, cz, kStreetCornerPadM, 0.16,
                 kStreetCornerPadM, 0.0});

  // 2. Paths from the pad edge toward nearby buildings, stopping kOverlapPaddingM short of
  // the wall; dropped when another building is in the way. Before the props so the props
  // paint over them.
  std::vector<std::size_t> order(placed.size());
  for (std::size_t k = 0; k < order.size(); ++k) order[k] = k;
  auto dist_of = [&](std::size_t k) {
    const BuildingSite& s = sites[placed[k]];
    return std::hypot(s.east_m - cx, s.south_m - cz);
  };
  std::sort(order.begin(), order.end(), [&](std::size_t a, std::size_t b) {
    const double da = dist_of(a);
    const double db = dist_of(b);
    if (da != db) return da < db;
    return sites[placed[a]].id < sites[placed[b]].id;
  });
  const double hw = kPathWidthM * 0.5;
  int paths = 0;
  for (const std::size_t k : order) {
    if (paths >= kMaxPaths) break;
    const BuildingSite& site = sites[placed[k]];
    const double dist = dist_of(k);
    if (dist < 1e-6) continue;
    const double dx = (site.east_m - cx) / dist;
    const double dz = (site.south_m - cz) / dist;
    const double tx = std::fabs(dx) > 1e-12 ? half_pad / std::fabs(dx) : kInf;
    const double tz = std::fabs(dz) > 1e-12 ? half_pad / std::fabs(dz) : kInf;
    const double t_start = std::min(tx, tz);
    double t_in = 0.0;
    double t_out = 0.0;
    if (!band_box_interval(cx, cz, dx, dz, hw, grown(boxes[k], kOverlapPaddingM), t_in, t_out)) {
      continue;
    }
    const double t_end = t_in;
    if (t_end - t_start < kMinPathM || t_end - t_start > kPathReachM) continue;
    bool blocked = false;
    for (std::size_t j = 0; j < boxes.size() && !blocked; ++j) {
      if (j == k) continue;
      double a = 0.0;
      double b = 0.0;
      if (band_box_interval(cx, cz, dx, dz, hw, grown(boxes[j], kOverlapPaddingM), a, b) &&
          a < t_end && b > t_start) {
        blocked = true;
      }
    }
    if (blocked) continue;
    const double mid = 0.5 * (t_start + t_end);
    const double yaw = std::atan2(dx, dz) * 180.0 / kPi;
    out.push_back({SurroundingKind::Path, cx + dx * mid, 0.04, cz + dz * mid, kPathWidthM, 0.08,
                   t_end - t_start, yaw});
    ++paths;
  }

  // 3. Street-corner props, laid out relative to the pad centre.
  for (int i = 0; i < 10; ++i) {
    const double x = -6.1 + static_cast<double>(i) * 0.8;
    out.push_back({SurroundingKind::Pavement, cx + x, 0.11, cz + 1.22, 0.775, 0.17, 1.48, 0.0});
  }
  out.push_back({SurroundingKind::Curb, cx - 2.5, 0.13, cz + 0.46, 8.4, 0.26, 0.18, 0.0});
  out.push_back({SurroundingKind::Lamp, cx + 4.1, 0.0, cz - 0.05, 0.18, 4.02, 0.18, 0.0});
  out.push_back({SurroundingKind::Crate, cx + 3.4, 0.0, cz + 2.1, 0.55, 0.48, 0.50, 8.0});
  out.push_back({SurroundingKind::Crate, cx + 4.05, 0.0, cz + 2.35, 0.42, 0.36, 0.40, -12.0});
  out.push_back({SurroundingKind::Crate, cx + 3.7, 0.48, cz + 2.2, 0.38, 0.32, 0.36, 4.0});
  out.push_back({SurroundingKind::Drain, cx + 3.65, 0.055, cz - 2.25, 1.0, 0.05, 0.52, 0.0});
  return out;
}

SceneFraming frame_scene(const std::vector<BuildingSite>& sites,
                         const std::vector<SurroundingPiece>& surroundings, double fov_y_deg,
                         double aspect) {
  SceneFraming f;
  // Buildings near the origin, else the nearest one within reach.
  std::vector<const BuildingSite*> focus;
  const BuildingSite* nearest = nullptr;
  double nearest_d = kInf;
  for (const auto& s : sites) {
    if (!s.placed) continue;
    const double d = point_box_distance(0.0, 0.0, site_aabb(s));
    if (d <= kFrameNearM) focus.push_back(&s);
    if (d < nearest_d) {
      nearest_d = d;
      nearest = &s;
    }
  }
  if (focus.empty() && nearest && nearest_d <= kFrameReachM) focus.push_back(nearest);

  // What must be on screen: the corners of the pad (up to the lamp top) and of every focus
  // building's footprint box at its height. The union box's empty corners do not count.
  std::vector<Vec3> pts;
  double lo[3] = {kInf, kInf, kInf};
  double hi[3] = {-kInf, -kInf, -kInf};
  auto add_box = [&](const Aabb2& b, double y0, double y1) {
    for (const double x : {b.min_x, b.max_x}) {
      for (const double y : {y0, y1}) {
        for (const double z : {b.min_z, b.max_z}) pts.push_back({x, y, z});
      }
    }
    lo[0] = std::min(lo[0], b.min_x);
    hi[0] = std::max(hi[0], b.max_x);
    lo[1] = std::min(lo[1], y0);
    hi[1] = std::max(hi[1], y1);
    lo[2] = std::min(lo[2], b.min_z);
    hi[2] = std::max(hi[2], b.max_z);
  };
  for (const auto& p : surroundings) {
    if (p.kind == SurroundingKind::Ground) add_box(piece_aabb(p), 0.0, 4.5);  // pad + lamp
  }
  for (const BuildingSite* s : focus) {
    add_box(site_aabb(*s), 0.0, std::max(1.0, s->footprint.height_m));
    f.framed_ids.push_back(s->id);
  }
  if (pts.empty()) return f;  // nothing to frame: default street view at the origin

  f.target_x = 0.5 * (lo[0] + hi[0]);
  f.target_y = 0.5 * (lo[1] + hi[1]);
  f.target_z = 0.5 * (lo[2] + hi[2]);

  // Closest Orbit distance at which every point projects inside the view, inset by
  // kFrameMarginFrac on every side (points only move toward the centre as the camera backs
  // off, so a bisection finds it).
  SceneCamera cam;
  cam.reset();
  cam.target = {f.target_x, f.target_y, f.target_z};
  cam.yaw_deg = f.yaw_deg;
  cam.pitch_deg = f.pitch_deg;
  cam.fov_y_deg = std::clamp(fov_y_deg, 10.0, 120.0);
  const double vh = 1000.0;
  const double vw = vh * std::clamp(aspect, 0.2, 5.0);
  auto fits = [&](double d) {
    cam.distance = d;
    for (const Vec3& q : pts) {
      const ProjectedPoint p = cam.project(q, vw, vh);
      if (!p.visible || p.x < kFrameMarginFrac * vw || p.x > (1.0 - kFrameMarginFrac) * vw ||
          p.y < kFrameMarginFrac * vh || p.y > (1.0 - kFrameMarginFrac) * vh) {
        return false;
      }
    }
    return true;
  };
  double near_d = kFrameMinDistanceM;
  double far_d = kFrameMaxDistanceM;
  if (fits(near_d)) {
    f.distance = near_d;
  } else if (!fits(far_d)) {
    f.distance = far_d;  // too big to fit before the map-exit distance: widest allowed view
  } else {
    for (int i = 0; i < 40; ++i) {
      const double mid = 0.5 * (near_d + far_d);
      (fits(mid) ? far_d : near_d) = mid;
    }
    f.distance = far_d;
  }
  return f;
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
      site.footprint_source = FootprintSource::Kind;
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
  const int by_distance = ab::desired_lod_for_distance(distance_m, radius_m, kSceneLodDistances);
  return ab::choose_available_lod(std::max(by_distance, std::clamp(tier_floor, 0, 2)), lods);
}

}  // namespace rp::dashboard::atlas_scene
