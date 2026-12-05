#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <initializer_list>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <set>
#include <sstream>
#include <utility>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_buildings {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

constexpr double kPi = 3.14159265358979323846;
constexpr double kDegToRad = kPi / 180.0;

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

double wrap_angle_deg(double a) {
  while (a > 180.0) a -= 360.0;
  while (a <= -180.0) a += 360.0;
  return a;
}

uint32_t read_u32_le(const uint8_t* p) {
  return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
         (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

void write_u32_le(std::vector<uint8_t>& buf, uint32_t v) {
  buf.push_back(static_cast<uint8_t>(v & 0xFFu));
  buf.push_back(static_cast<uint8_t>((v >> 8) & 0xFFu));
  buf.push_back(static_cast<uint8_t>((v >> 16) & 0xFFu));
  buf.push_back(static_cast<uint8_t>((v >> 24) & 0xFFu));
}

void write_f32_le(std::vector<uint8_t>& buf, float v) {
  uint32_t bits = 0;
  std::memcpy(&bits, &v, sizeof(bits));
  write_u32_le(buf, bits);
}

void write_u16_le(std::vector<uint8_t>& buf, uint16_t v) {
  buf.push_back(static_cast<uint8_t>(v & 0xFFu));
  buf.push_back(static_cast<uint8_t>((v >> 8) & 0xFFu));
}

bool is_gltf_extension(const std::filesystem::path& p) {
  const std::string ext = to_lower(p.extension().string());
  return ext == ".glb" || ext == ".gltf";
}

bool path_within_root(const std::filesystem::path& candidate, const std::filesystem::path& root) {
  if (root.empty()) return true;
  std::error_code ec;
  const auto c_root = std::filesystem::weakly_canonical(root, ec);
  const auto c_cand = std::filesystem::weakly_canonical(candidate, ec);
  if (ec) return false;
  const std::string rs = c_root.string();
  const std::string cs = c_cand.string();
  if (cs == rs) return true;
  return cs.size() > rs.size() && cs.compare(0, rs.size(), rs) == 0 &&
         cs[rs.size()] == std::filesystem::path::preferred_separator;
}

void extract_gltf_counts(const JsonValue& root, GlbProbeResult& out) {
  if (const auto* asset = root.get("asset"); asset && asset->is_object()) {
    const std::string ver = asset->str_or("version");
    if (!ver.empty() && std::isdigit(static_cast<unsigned char>(ver[0]))) {
      out.gltf_major_version = ver[0] - '0';
    }
  }
  const auto* accessors = root.get("accessors");
  const auto* meshes = root.get("meshes");
  if (!meshes || !meshes->is_array()) return;
  out.mesh_count = static_cast<int>(meshes->as_array()->size());

  int tris = 0;
  for (const auto& mesh : *meshes->as_array()) {
    const auto* prims = mesh.get("primitives");
    if (!prims || !prims->is_array()) continue;
    for (const auto& prim : *prims->as_array()) {
      int acc_idx = -1;
      if (const auto* idx_val = prim.get("indices"); idx_val && idx_val->is_number()) {
        acc_idx = idx_val->as_int(-1);
      } else if (const auto* attrs = prim.get("attributes"); attrs && attrs->is_object()) {
        if (const auto* pos = attrs->get("POSITION"); pos && pos->is_number()) {
          acc_idx = pos->as_int(-1);
        }
      }
      if (acc_idx >= 0 && accessors && accessors->is_array() &&
          static_cast<std::size_t>(acc_idx) < accessors->as_array()->size()) {
        const int count = (*accessors->as_array())[static_cast<std::size_t>(acc_idx)].int_or("count", 0);
        tris += count / 3;
      }
    }
  }
  out.triangle_count = tris;
}

// Lightweight mesh builder used solely by `write_architectural_test_glb`.
struct PrimMesh {
  std::vector<float> positions;
  std::vector<float> normals;
  std::vector<uint16_t> indices;
  std::array<float, 3> min_p{1e9f, 1e9f, 1e9f};
  std::array<float, 3> max_p{-1e9f, -1e9f, -1e9f};

  uint16_t add_vert(float x, float y, float z, float nx, float ny, float nz) {
    const uint16_t idx = static_cast<uint16_t>(positions.size() / 3);
    positions.push_back(x);
    positions.push_back(y);
    positions.push_back(z);
    normals.push_back(nx);
    normals.push_back(ny);
    normals.push_back(nz);
    min_p[0] = std::min(min_p[0], x);
    min_p[1] = std::min(min_p[1], y);
    min_p[2] = std::min(min_p[2], z);
    max_p[0] = std::max(max_p[0], x);
    max_p[1] = std::max(max_p[1], y);
    max_p[2] = std::max(max_p[2], z);
    return idx;
  }

  void add_tri(std::array<float, 3> a, std::array<float, 3> b, std::array<float, 3> c) {
    const float ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
    const float vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
    float nx = uy * vz - uz * vy;
    float ny = uz * vx - ux * vz;
    float nz = ux * vy - uy * vx;
    const float len = std::sqrt(nx * nx + ny * ny + nz * nz);
    if (len > 1e-6f) {
      nx /= len;
      ny /= len;
      nz /= len;
    } else {
      nx = 0.f;
      ny = 1.f;
      nz = 0.f;
    }
    const uint16_t ia = add_vert(a[0], a[1], a[2], nx, ny, nz);
    const uint16_t ib = add_vert(b[0], b[1], b[2], nx, ny, nz);
    const uint16_t ic = add_vert(c[0], c[1], c[2], nx, ny, nz);
    indices.push_back(ia);
    indices.push_back(ib);
    indices.push_back(ic);
  }

  void add_quad(std::array<float, 3> a, std::array<float, 3> b, std::array<float, 3> c,
                std::array<float, 3> d) {
    add_tri(a, b, c);
    add_tri(a, c, d);
  }

  void add_box(float cx, float y0, float cz, float wx, float wy, float wz) {
    const float x0 = cx - wx * 0.5f, x1 = cx + wx * 0.5f;
    const float y1 = y0 + wy;
    const float z0 = cz - wz * 0.5f, z1 = cz + wz * 0.5f;
    // +Z front
    add_quad({x0, y0, z1}, {x1, y0, z1}, {x1, y1, z1}, {x0, y1, z1});
    // -Z back
    add_quad({x1, y0, z0}, {x0, y0, z0}, {x0, y1, z0}, {x1, y1, z0});
    // +X right
    add_quad({x1, y0, z1}, {x1, y0, z0}, {x1, y1, z0}, {x1, y1, z1});
    // -X left
    add_quad({x0, y0, z0}, {x0, y0, z1}, {x0, y1, z1}, {x0, y1, z0});
    // +Y top
    add_quad({x0, y1, z1}, {x1, y1, z1}, {x1, y1, z0}, {x0, y1, z0});
    // -Y bottom
    add_quad({x0, y0, z0}, {x1, y0, z0}, {x1, y0, z1}, {x0, y0, z1});
  }

  void add_pitched_roof(float cx, float y0, float cz, float wx, float ridge_h, float wz) {
    const float x0 = cx - wx * 0.5f, x1 = cx + wx * 0.5f;
    const float z0 = cz - wz * 0.5f, z1 = cz + wz * 0.5f;
    const float yr = y0 + ridge_h;
    // Left slope (-X to ridge)
    add_quad({x0, y0, z0}, {x0, y0, z1}, {cx, yr, z1}, {cx, yr, z0});
    // Right slope (+X to ridge)
    add_quad({x1, y0, z1}, {x1, y0, z0}, {cx, yr, z0}, {cx, yr, z1});
    // Front gable (+Z)
    add_tri({x0, y0, z1}, {x1, y0, z1}, {cx, yr, z1});
    // Back gable (-Z)
    add_tri({x1, y0, z0}, {x0, y0, z0}, {cx, yr, z0});
  }

  void add_pyramid(float cx, float y0, float cz, float radius, float h, int sides) {
    const std::array<float, 3> apex{cx, y0 + h, cz};
    for (int i = 0; i < sides; ++i) {
      const float a0 = static_cast<float>(2.0 * kPi * i / sides);
      const float a1 = static_cast<float>(2.0 * kPi * (i + 1) / sides);
      const std::array<float, 3> p0{cx + radius * std::cos(a0), y0, cz + radius * std::sin(a0)};
      const std::array<float, 3> p1{cx + radius * std::cos(a1), y0, cz + radius * std::sin(a1)};
      add_tri(p1, p0, apex);
    }
  }
};

}  // namespace

bool is_lod_or_kit_stem(std::string_view stem) {
  const std::string s(stem);
  if (s == "surroundings" || s == "street_surroundings" || s == "_kit") return true;
  const auto ends_with = [&](std::string_view suf) {
    return s.size() >= suf.size() && s.compare(s.size() - suf.size(), suf.size(), suf.data()) == 0;
  };
  return ends_with("_lod0") || ends_with("_lod1") || ends_with("_lod2");
}

std::string sanitize_slug(std::string_view raw) {
  std::string out;
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '_' || c == '-') {
      out.push_back(static_cast<char>(std::tolower(c)));
    }
  }
  return out;
}

std::string humanize_slug(std::string_view slug) {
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
  return out.empty() ? std::string("Untitled Building") : out;
}

std::filesystem::path resolve_default_data_root() {
  if (const char* env = std::getenv("ROGUE_PLAY_DATA"); env && *env) {
    return std::filesystem::path(env);
  }
  if (const char* home = std::getenv("HOME"); home && *home) {
    return std::filesystem::path(home) / "RoguePlay-Data";
  }
  return {};
}

std::filesystem::path resolve_models_override_root() {
  const char* env = std::getenv(kModelsOverrideEnv);
  if (!env || !*env) return {};
  const std::filesystem::path p(env);
  std::error_code ec;
  if (!std::filesystem::is_directory(p, ec)) return {};
  return p;
}

std::string provenance_label(ProvenanceKind kind) {
  switch (kind) {
    case ProvenanceKind::StagedPreview:
      return "staged preview (RP_ATLAS_MODELS_DIR, not for game/)";
    case ProvenanceKind::NcInternalOnly:
      return "nc_internal_only (not for game/)";
    case ProvenanceKind::RepoCleared:
      return "repo-tracked (cleared)";
    case ProvenanceKind::Unknown:
      return "provenance: ?";
  }
  return "provenance: ?";
}

std::string lighting_preset_label(LightingPreset preset) {
  switch (preset) {
    case LightingPreset::Moonlit:
      return "Moonlit";
    case LightingPreset::WarmSalon:
      return "Warm Salon";
    case LightingPreset::Clay:
      return "Clay";
    case LightingPreset::Dusk:
      return "Dusk";
  }
  return "Moonlit";
}

CameraAngles camera_view_preset_angles(CameraViewPreset preset) {
  switch (preset) {
    case CameraViewPreset::Iso:
      return {32.0, 22.0};
    case CameraViewPreset::Front:
      return {0.0, 0.0};
    case CameraViewPreset::Back:
      return {180.0, 0.0};
    case CameraViewPreset::Left:
      return {-90.0, 0.0};
    case CameraViewPreset::Right:
      return {90.0, 0.0};
    case CameraViewPreset::Top:
      return {0.0, TurntableCamera3D::kMaxPitchDeg};
  }
  return {32.0, 22.0};
}

std::string camera_view_preset_label(CameraViewPreset preset) {
  switch (preset) {
    case CameraViewPreset::Iso:
      return "Iso";
    case CameraViewPreset::Front:
      return "Front";
    case CameraViewPreset::Back:
      return "Back";
    case CameraViewPreset::Left:
      return "Left";
    case CameraViewPreset::Right:
      return "Right";
    case CameraViewPreset::Top:
      return "Top";
  }
  return "Iso";
}

bool matches_building_filter(const BuildingEntry& entry, std::string_view query) {
  std::size_t start = 0;
  while (start < query.size() && std::isspace(static_cast<unsigned char>(query[start]))) {
    ++start;
  }
  std::size_t end = query.size();
  while (end > start && std::isspace(static_cast<unsigned char>(query[end - 1]))) {
    --end;
  }
  if (start >= end) return true;

  const std::string needle = to_lower(query.substr(start, end - start));
  if (to_lower(entry.title).find(needle) != std::string::npos) return true;
  if (to_lower(entry.id).find(needle) != std::string::npos) return true;
  if (!entry.kind.empty() && to_lower(entry.kind).find(needle) != std::string::npos) return true;
  if (!entry.file_path.empty() &&
      to_lower(entry.file_path.filename().string()).find(needle) != std::string::npos) {
    return true;
  }
  return false;
}

std::vector<int> filter_building_indices(const RegionBuildingsCatalog& catalog,
                                         std::string_view query) {
  std::vector<int> indices;
  indices.reserve(catalog.buildings.size());
  for (std::size_t i = 0; i < catalog.buildings.size(); ++i) {
    if (matches_building_filter(catalog.buildings[i], query)) {
      indices.push_back(static_cast<int>(i));
    }
  }
  return indices;
}

std::string display_building_confidence(std::string_view raw_confidence) {
  const std::string c = to_lower(raw_confidence);
  if (c == "overseer") return "Overseer";
  if (c == "overseer_reviewed") return "Reviewed";
  if (c == "doc") return "Doc";
  if (c == "inferred") return "Inferred";
  if (c == "drafted") return "Drafted";
  if (c == "open") return "Open (?)";
  return "?";
}

bool load_world_map_buildings(const std::filesystem::path& world_map_json,
                              std::string_view region_id, std::vector<BuildingEntry>& out,
                              std::string* region_title_out, std::string* region_pconf_out,
                              std::string* region_cconf_out) {
  out.clear();
  const std::string rid = sanitize_slug(region_id);
  if (rid.empty() || world_map_json.empty()) return false;
  std::error_code ec;
  if (!std::filesystem::is_regular_file(world_map_json, ec)) return false;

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

  for (const auto& reg : *regions->as_array()) {
    if (!reg.is_object()) continue;
    if (sanitize_slug(reg.str_or("id")) != rid) continue;
    if (region_title_out && region_title_out->empty()) *region_title_out = reg.str_or("title");
    if (region_pconf_out && region_pconf_out->empty()) {
      *region_pconf_out = reg.str_or("placement_confidence");
    }
    if (region_cconf_out && region_cconf_out->empty()) {
      *region_cconf_out = reg.str_or("coord_confidence");
    }
    const auto* blds = reg.get("buildings");
    if (!blds || !blds->is_array()) return true;
    for (const auto& item : *blds->as_array()) {
      if (!item.is_object()) continue;
      BuildingEntry e;
      e.region_id = rid;
      e.id = sanitize_slug(item.str_or("id"));
      if (e.id.empty()) continue;
      e.title = item.str_or("title");
      if (e.title.empty()) e.title = humanize_slug(e.id);
      e.placement_confidence = item.str_or("placement_confidence");
      e.coord_confidence = item.str_or("coord_confidence");
      e.source = item.str_or("source");
      e.kind = item.str_or("kind");
      e.provenance = ProvenanceKind::NcInternalOnly;
      e.display_path = "$ROGUE_PLAY_DATA/atlas/models/" + rid + "/" + e.id + ".glb";
      e.status_note = "No glTF model linked yet";
      if (const JsonValue* uv = item.get("world_uv"); uv && uv->is_array()) {
        const auto* arr = uv->as_array();
        if (arr && arr->size() >= 2 && (*arr)[0].is_number() && (*arr)[1].is_number()) {
          e.world_u = (*arr)[0].as_double();
          e.world_v = (*arr)[1].as_double();
          e.has_world_uv = std::isfinite(e.world_u) && std::isfinite(e.world_v);
        }
      }
      out.push_back(std::move(e));
    }
    return true;
  }
  return false;
}

bool load_all_world_map_buildings(const std::filesystem::path& world_map_json,
                                  std::vector<BuildingEntry>& out) {
  out.clear();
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

  bool any = false;
  for (const auto& reg : *regions->as_array()) {
    if (!reg.is_object()) continue;
    const std::string rid = sanitize_slug(reg.str_or("id"));
    if (rid.empty()) continue;
    std::vector<BuildingEntry> part;
    if (!load_world_map_buildings(world_map_json, rid, part)) continue;
    any = true;
    out.insert(out.end(), part.begin(), part.end());
  }
  return any;
}

int find_building_index(const RegionBuildingsCatalog& catalog, std::string_view building_id) {
  const std::string target = sanitize_slug(building_id);
  if (target.empty()) return -1;
  for (std::size_t i = 0; i < catalog.buildings.size(); ++i) {
    if (catalog.buildings[i].id == target) return static_cast<int>(i);
  }
  return -1;
}

int ensure_building_entry(RegionBuildingsCatalog& catalog, std::string_view building_id,
                          std::string_view title_override,
                          std::string_view placement_confidence_override,
                          std::string_view coord_confidence_override,
                          std::string_view source_override) {
  const std::string bid = sanitize_slug(building_id);
  if (bid.empty()) return -1;

  const int existing = find_building_index(catalog, bid);
  if (existing >= 0) {
    auto& e = catalog.buildings[static_cast<std::size_t>(existing)];
    if (!title_override.empty() && (e.title.empty() || e.title == humanize_slug(e.id))) {
      e.title = std::string(title_override);
    }
    if (!placement_confidence_override.empty() && e.placement_confidence.empty()) {
      e.placement_confidence = std::string(placement_confidence_override);
    }
    if (!coord_confidence_override.empty() && e.coord_confidence.empty()) {
      e.coord_confidence = std::string(coord_confidence_override);
    }
    if (!source_override.empty() && e.source.empty()) {
      e.source = std::string(source_override);
    }
    return existing;
  }

  BuildingEntry pending;
  pending.region_id = catalog.region_id;
  pending.id = bid;
  pending.title = title_override.empty() ? humanize_slug(bid) : std::string(title_override);
  pending.provenance = ProvenanceKind::NcInternalOnly;
  pending.placement_confidence = std::string(placement_confidence_override);
  pending.coord_confidence = std::string(coord_confidence_override);
  pending.source = std::string(source_override);
  pending.display_path =
      "$ROGUE_PLAY_DATA/atlas/models/" +
      (catalog.region_id.empty() ? std::string("<region>") : catalog.region_id) + "/" + bid +
      ".glb";
  pending.status_note = "No glTF model linked yet";
  pending.has_model = false;
  catalog.buildings.push_back(std::move(pending));
  return static_cast<int>(catalog.buildings.size() - 1);
}

bool validate_local_gltf_path(const std::filesystem::path& path,
                              const std::filesystem::path& allowed_root,
                              std::string* error_out) {
  const std::string raw = path.string();
  if (raw.empty()) {
    if (error_out) *error_out = "empty model path";
    return false;
  }
  const std::string low = to_lower(raw);
  if (low.rfind("http://", 0) == 0 || low.rfind("https://", 0) == 0 ||
      low.rfind("ftp://", 0) == 0) {
    if (error_out) *error_out = "remote URLs are disallowed; local glTF/GLB files only";
    return false;
  }
  for (const auto& part : path) {
    if (part == "..") {
      if (error_out) *error_out = "parent-directory traversal disallowed";
      return false;
    }
  }
  if (!is_gltf_extension(path)) {
    if (error_out) *error_out = "file extension must be .glb or .gltf";
    return false;
  }
  if (!allowed_root.empty() && !path_within_root(path, allowed_root)) {
    if (error_out) *error_out = "model path escapes allowed root directory";
    return false;
  }
  std::error_code ec;
  if (!std::filesystem::is_regular_file(path, ec)) {
    if (error_out) *error_out = "local model file does not exist";
    return false;
  }
  return true;
}

GlbProbeResult probe_gltf_file(const std::filesystem::path& path) {
  GlbProbeResult res;
  std::string val_err;
  if (!validate_local_gltf_path(path, {}, &val_err)) {
    res.error = val_err;
    return res;
  }
  std::error_code ec;
  res.file_size_bytes = static_cast<std::uint64_t>(std::filesystem::file_size(path, ec));
  if (ec || res.file_size_bytes < 12) {
    res.error = "model file is empty or truncated";
    return res;
  }

  std::ifstream in(path, std::ios::binary);
  if (!in.is_open()) {
    res.error = "unable to open local model file";
    return res;
  }

  const std::string ext = to_lower(path.extension().string());
  if (ext == ".glb") {
    uint8_t hdr[20] = {};
    in.read(reinterpret_cast<char*>(hdr), sizeof(hdr));
    if (in.gcount() < 20) {
      res.error = "truncated GLB header";
      return res;
    }
    const uint32_t magic = read_u32_le(hdr);
    const uint32_t version = read_u32_le(hdr + 4);
    const uint32_t total_len = read_u32_le(hdr + 8);
    const uint32_t chunk0_len = read_u32_le(hdr + 12);
    const uint32_t chunk0_type = read_u32_le(hdr + 16);
    if (magic != 0x46546C67u) {  // "glTF"
      res.error = "invalid GLB magic header";
      return res;
    }
    if (version != 2u) {
      res.error = "unsupported glTF binary version (expected 2)";
      return res;
    }
    if (total_len > res.file_size_bytes || chunk0_type != 0x4E4F534Au ||
        chunk0_len > res.file_size_bytes - 20) {
      res.error = "corrupt GLB JSON chunk";
      return res;
    }
    std::string json_chunk(chunk0_len, '\0');
    in.read(json_chunk.data(), static_cast<std::streamsize>(chunk0_len));
    if (static_cast<uint32_t>(in.gcount()) != chunk0_len) {
      res.error = "truncated GLB JSON chunk";
      return res;
    }
    JsonValue root;
    std::string perr;
    if (!JsonParser(json_chunk).parse(root, &perr) || !root.is_object()) {
      res.error = "invalid GLB embedded JSON: " + perr;
      return res;
    }
    res.is_binary_glb = true;
    res.gltf_major_version = 2;
    extract_gltf_counts(root, res);
    res.ok = true;
    return res;
  }

  // Plain .gltf JSON file (cap read to 16 MB for safety).
  if (res.file_size_bytes > 16u * 1024u * 1024u) {
    res.error = ".gltf JSON exceeds 16 MB limit";
    return res;
  }
  std::ostringstream ss;
  ss << in.rdbuf();
  JsonValue root;
  std::string perr;
  if (!JsonParser(ss.str()).parse(root, &perr) || !root.is_object()) {
    res.error = "invalid .gltf JSON: " + perr;
    return res;
  }
  extract_gltf_counts(root, res);
  if (res.gltf_major_version != 2) {
    res.error = "unsupported .gltf asset.version (expected 2.x)";
    return res;
  }
  res.ok = true;
  return res;
}

RegionBuildingsCatalog discover_region_buildings(
    std::string_view region_id, std::string_view region_title,
    std::string_view placement_confidence, std::string_view coord_confidence,
    const std::filesystem::path& data_root, const std::filesystem::path& repo_root,
    const std::filesystem::path& override_root) {
  RegionBuildingsCatalog cat;
  cat.region_id = sanitize_slug(region_id);
  cat.region_title = region_title.empty() ? humanize_slug(cat.region_id) : std::string(region_title);
  cat.placement_confidence = std::string(placement_confidence);
  cat.coord_confidence = std::string(coord_confidence);
  cat.expected_dir_hint =
      "$ROGUE_PLAY_DATA/atlas/models/" + (cat.region_id.empty() ? "<region>" : cat.region_id) + "/";
  if (cat.region_id.empty()) return cat;

  std::set<std::string> seen_ids;
  std::set<std::string> seen_files;

  auto scan_dir = [&](const std::filesystem::path& dir, ProvenanceKind prov,
                      const std::string& display_prefix) {
    std::error_code ec;
    if (dir.empty() || !std::filesystem::is_directory(dir, ec)) return;

    // 1. Optional region manifest (`buildings.json` or `manifest.json`) supporting both
    //    linked `.glb`/`.gltf` files and planned-but-pending buildings ("No glTF Yet").
    for (const char* mname : {"buildings.json", "manifest.json"}) {
      const auto mpath = dir / mname;
      if (!std::filesystem::is_regular_file(mpath, ec)) continue;
      std::ifstream in(mpath);
      if (!in.is_open()) continue;
      std::ostringstream ss;
      ss << in.rdbuf();
      JsonValue root;
      std::string err;
      if (!JsonParser(ss.str()).parse(root, &err) || !root.is_object()) continue;
      const auto* arr = root.get("buildings");
      if (!arr || !arr->is_array()) continue;
      for (const auto& item : *arr->as_array()) {
        if (!item.is_object()) continue;
        BuildingEntry entry;
        entry.region_id = cat.region_id;
        entry.id = sanitize_slug(item.str_or("id"));
        entry.title = item.str_or("title");
        entry.provenance = prov;
        entry.placement_confidence = item.str_or("placement_confidence");
        entry.coord_confidence = item.str_or("coord_confidence");
        entry.source = item.str_or("source");
        entry.status_note = item.str_or("status");
        const std::string rel_file = item.str_or("file");
        if (entry.id.empty() && !rel_file.empty()) {
          entry.id = sanitize_slug(std::filesystem::path(rel_file).stem().string());
        }
        if (entry.id.empty() || is_lod_or_kit_stem(entry.id)) continue;
        if (entry.title.empty()) entry.title = humanize_slug(entry.id);

        if (!rel_file.empty()) {
          const auto candidate = dir / std::filesystem::path(rel_file).filename();
          std::string verr;
          if (validate_local_gltf_path(candidate, dir, &verr)) {
            const auto probe = probe_gltf_file(candidate);
            if (probe.ok) {
              entry.file_path = candidate;
              entry.display_path = display_prefix + candidate.filename().string();
              entry.has_model = true;
              entry.file_size_bytes = probe.file_size_bytes;
              entry.triangle_count = probe.triangle_count;
              if (entry.status_note.empty()) {
                entry.status_note = probe.is_binary_glb ? "Local glTF binary" : "Local glTF scene";
              }
              seen_files.insert(candidate.filename().string());
            } else {
              entry.status_note = "Invalid model: " + probe.error;
            }
          } else if (entry.status_note.empty()) {
            entry.status_note = "Model file pending (" + rel_file + ")";
          }
        } else if (entry.status_note.empty()) {
          entry.status_note = "No glTF model linked yet";
        }

        if (seen_ids.insert(entry.id).second) {
          cat.buildings.push_back(std::move(entry));
        }
      }
      break;
    }

    // 2. Discover any `.glb` or `.gltf` files placed directly in the region folder.
    std::vector<std::filesystem::path> files;
    for (const auto& de : std::filesystem::directory_iterator(dir, ec)) {
      if (ec) break;
      if (!de.is_regular_file(ec)) continue;
      if (is_gltf_extension(de.path())) files.push_back(de.path());
    }
    std::sort(files.begin(), files.end());
    // Also the per-building folder layout `<id>/<id>.glb` (how staged Blender output under
    // temp/renders/models/atlas/ is laid out, with LODs and stats.json in that folder).
    // Flat files sort first, so a flat `<id>.glb` beats a nested one in the same root.
    std::vector<std::filesystem::path> nested;
    for (const auto& de : std::filesystem::directory_iterator(dir, ec)) {
      if (ec) break;
      if (!de.is_directory(ec)) continue;
      const std::string sub = de.path().filename().string();
      for (const char* ext : {".glb", ".gltf"}) {
        const auto cand = de.path() / (sub + ext);
        if (std::filesystem::is_regular_file(cand, ec)) {
          nested.push_back(cand);
          break;
        }
      }
    }
    std::sort(nested.begin(), nested.end());
    files.insert(files.end(), nested.begin(), nested.end());

    for (const auto& f : files) {
      const std::string fname = f.filename().string();
      if (seen_files.count(fname) != 0) continue;
      const auto probe = probe_gltf_file(f);
      if (!probe.ok) continue;

      BuildingEntry entry;
      entry.region_id = cat.region_id;
      entry.id = sanitize_slug(f.stem().string());
      if (entry.id.empty() || is_lod_or_kit_stem(entry.id) || !seen_ids.insert(entry.id).second) {
        continue;
      }
      entry.title = humanize_slug(f.stem().string());
      entry.file_path = f;
      entry.display_path = display_prefix + (f.parent_path() == dir
                                                 ? fname
                                                 : f.parent_path().filename().string() + "/" + fname);
      entry.provenance = prov;
      entry.has_model = true;
      entry.file_size_bytes = probe.file_size_bytes;
      entry.triangle_count = probe.triangle_count;
      entry.status_note = probe.is_binary_glb ? "Local glTF binary" : "Local glTF scene";
      seen_files.insert(fname);
      cat.buildings.push_back(std::move(entry));
    }
  };

  // Precedence: dev override, then repo-cleared, then the nc_internal_only data dir.
  // `seen_ids` keeps the first folder's entry for an id.
  if (!override_root.empty()) {
    scan_dir(override_root / cat.region_id, ProvenanceKind::StagedPreview,
             std::string("$") + kModelsOverrideEnv + "/" + cat.region_id + "/");
  }
  if (!repo_root.empty()) {
    scan_dir(repo_root / "game" / "art" / "models" / "atlas" / cat.region_id,
             ProvenanceKind::RepoCleared, "game/art/models/atlas/" + cat.region_id + "/");
  }
  if (!data_root.empty()) {
    scan_dir(data_root / "atlas" / "models" / cat.region_id, ProvenanceKind::NcInternalOnly,
             "$ROGUE_PLAY_DATA/atlas/models/" + cat.region_id + "/");
  }
  if (!repo_root.empty()) {

    // Merge optional spatial/confidence metadata from `game/data/world_map/world_map.json`
    // (U8a #283). Enriches existing disk models and surfaces declared pending buildings.
    std::vector<BuildingEntry> wm_buildings;
    std::string wm_title = region_title.empty() ? std::string() : std::string(region_title);
    std::string wm_pconf = cat.placement_confidence;
    std::string wm_cconf = cat.coord_confidence;
    if (load_world_map_buildings(repo_root / "game" / "data" / "world_map" / "world_map.json",
                                 cat.region_id, wm_buildings, &wm_title, &wm_pconf, &wm_cconf)) {
      if (region_title.empty() && !wm_title.empty()) cat.region_title = wm_title;
      if (cat.placement_confidence.empty() && !wm_pconf.empty()) {
        cat.placement_confidence = wm_pconf;
      }
      if (cat.coord_confidence.empty() && !wm_cconf.empty()) {
        cat.coord_confidence = wm_cconf;
      }
      for (const auto& wb : wm_buildings) {
        const int idx = find_building_index(cat, wb.id);
        if (idx >= 0) {
          auto& dst = cat.buildings[static_cast<std::size_t>(idx)];
          if (!wb.title.empty() && (dst.title.empty() || dst.title == humanize_slug(dst.id))) {
            dst.title = wb.title;
          }
          if (dst.placement_confidence.empty()) dst.placement_confidence = wb.placement_confidence;
          if (dst.coord_confidence.empty()) dst.coord_confidence = wb.coord_confidence;
          if (dst.source.empty()) dst.source = wb.source;
          if (dst.kind.empty()) dst.kind = wb.kind;
          if (wb.has_world_uv) {
            dst.world_u = wb.world_u;
            dst.world_v = wb.world_v;
            dst.has_world_uv = true;
          }
        } else {
          cat.buildings.push_back(wb);
        }
      }
    }
  }

  return cat;
}

void TurntableCamera3D::frame_bounds(const Vec3& bounds_min, const Vec3& bounds_max) {
  const double dx = std::max(0.01, bounds_max.x - bounds_min.x);
  const double dy = std::max(0.01, bounds_max.y - bounds_min.y);
  const double dz = std::max(0.01, bounds_max.z - bounds_min.z);
  default_target = {
      0.5 * (bounds_min.x + bounds_max.x),
      bounds_min.y + dy * 0.50,
      0.5 * (bounds_min.z + bounds_max.z),
  };
  model_radius = std::max(0.5, 0.5 * std::sqrt(dx * dx + dy * dy + dz * dz));
  // 42 deg vertical FOV -> ensure tall spires & full plinth both sit comfortably inside frame.
  default_distance = std::max({3.0, model_radius * 3.45, dy * 2.45});
  default_yaw_deg = 32.0;
  default_pitch_deg = 22.0;
  reset();
}

void TurntableCamera3D::reset() {
  yaw_deg = default_yaw_deg;
  pitch_deg = default_pitch_deg;
  distance = default_distance;
  target = default_target;
}

void TurntableCamera3D::apply_view_preset(CameraViewPreset preset) {
  if (preset == CameraViewPreset::Iso) {
    yaw_deg = default_yaw_deg;
    pitch_deg = default_pitch_deg;
    return;
  }
  const CameraAngles angles = camera_view_preset_angles(preset);
  yaw_deg = wrap_angle_deg(angles.yaw_deg);
  pitch_deg = std::clamp(angles.pitch_deg, kMinPitchDeg, kMaxPitchDeg);
}

void TurntableCamera3D::orbit_by(double delta_yaw_deg, double delta_pitch_deg) {
  yaw_deg = wrap_angle_deg(yaw_deg + delta_yaw_deg);
  pitch_deg = std::clamp(pitch_deg + delta_pitch_deg, kMinPitchDeg, kMaxPitchDeg);
}

void TurntableCamera3D::zoom_by(double scale_factor) {
  if (!std::isfinite(scale_factor) || scale_factor <= 0.0) return;
  const double min_d = std::max(0.5, default_distance * 0.25);
  const double max_d = std::max(min_d * 4.0, default_distance * 4.5);
  distance = std::clamp(distance * scale_factor, min_d, max_d);
}

void TurntableCamera3D::pan_by(double dx_pixels, double dy_pixels, double viewport_height) {
  const double h = std::max(viewport_height, 100.0);
  const double world_per_px = (distance * 0.85) / h;
  const double yaw = yaw_deg * kDegToRad;
  const double pitch = pitch_deg * kDegToRad;

  const double rx = std::cos(yaw);
  const double rz = -std::sin(yaw);
  const double ux = -std::sin(yaw) * std::sin(pitch);
  const double uy = std::cos(pitch);
  const double uz = -std::cos(yaw) * std::sin(pitch);

  target.x += (-dx_pixels * rx + dy_pixels * ux) * world_per_px;
  target.y += (dy_pixels * uy) * world_per_px;
  target.z += (-dx_pixels * rz + dy_pixels * uz) * world_per_px;

  const double max_pan = std::max(10.0, model_radius * 3.0);
  target.x = std::clamp(target.x, default_target.x - max_pan, default_target.x + max_pan);
  target.y = std::clamp(target.y, default_target.y - max_pan, default_target.y + max_pan);
  target.z = std::clamp(target.z, default_target.z - max_pan, default_target.z + max_pan);
}

Vec3 TurntableCamera3D::eye_position() const {
  const double yaw = yaw_deg * kDegToRad;
  const double pitch = pitch_deg * kDegToRad;
  const double cos_p = std::cos(pitch);
  return {
      target.x + distance * cos_p * std::sin(yaw),
      target.y + distance * std::sin(pitch),
      target.z + distance * cos_p * std::cos(yaw),
  };
}

TurntableCamera3D lerp_turntable(const TurntableCamera3D& from, const TurntableCamera3D& to,
                                 double t, bool reduced_motion) {
  if (reduced_motion || t >= 1.0) return to;
  if (t <= 0.0) return from;
  const double inv = 1.0 - std::clamp(t, 0.0, 1.0);
  const double e = 1.0 - inv * inv * inv;  // OutCubic

  TurntableCamera3D out = to;
  const double dyaw = wrap_angle_deg(to.yaw_deg - from.yaw_deg);
  out.yaw_deg = wrap_angle_deg(from.yaw_deg + dyaw * e);
  out.pitch_deg = from.pitch_deg + (to.pitch_deg - from.pitch_deg) * e;
  out.distance = from.distance + (to.distance - from.distance) * e;
  out.target.x = from.target.x + (to.target.x - from.target.x) * e;
  out.target.y = from.target.y + (to.target.y - from.target.y) * e;
  out.target.z = from.target.z + (to.target.z - from.target.z) * e;
  return out;
}

bool write_architectural_test_glb(const std::filesystem::path& out_path, int variant,
                                  std::string* error_out, int lod_level) {
  PrimMesh masonry;
  PrimMesh lanterns;
  const int lod = std::clamp(lod_level, 0, 2);

  auto add_front_door = [&](float cx, float z_front, float width, float height) {
    if (lod > 1) return;
    lanterns.add_box(cx, 0.25f, z_front, width, height, 0.10f);
  };
  auto add_front_windows = [&](std::initializer_list<float> xs, float z_front, float y0, float w,
                               float h) {
    if (lod > 1) return;
    for (float wx : xs) lanterns.add_box(wx, y0, z_front, w, h, 0.08f);
  };

  if (variant == 1) {
    // Variant 1: Velvet Salon Wing — grand salon hall + portico + twin flanking spires.
    masonry.add_box(0.0f, 0.0f, 0.0f, 7.2f, 3.0f, 4.6f);
    masonry.add_pitched_roof(0.0f, 3.0f, 0.0f, 7.8f, 1.8f, 5.0f);
    if (lod < 2) {
      masonry.add_box(0.0f, 0.0f, 2.7f, 2.4f, 2.4f, 1.2f);
      masonry.add_pitched_roof(0.0f, 2.4f, 2.7f, 2.8f, 0.9f, 1.4f);
      masonry.add_box(-3.8f, 0.0f, 1.6f, 1.5f, 4.4f, 1.5f);
      masonry.add_pyramid(-3.8f, 4.4f, 1.6f, 1.15f, 2.1f, 8);
      masonry.add_box(3.8f, 0.0f, 1.6f, 1.5f, 4.4f, 1.5f);
      masonry.add_pyramid(3.8f, 4.4f, 1.6f, 1.15f, 2.1f, 8);
    }
    add_front_windows({-2.4f, -1.2f, 1.2f, 2.4f}, 2.34f, 0.8f, 0.52f, 1.55f);
    add_front_door(0.0f, 3.34f, 1.1f, 1.75f);
  } else if (variant == 2) {
    // Island harbour town: warehouse block, pitched roof, dock, arched door, three windows.
    masonry.add_box(0.0f, 0.0f, 0.0f, 10.0f, 4.2f, 7.0f);
    masonry.add_pitched_roof(0.0f, 4.2f, 0.0f, 10.6f, 2.0f, 7.4f);
    if (lod < 2) {
      masonry.add_box(0.0f, 0.0f, 4.2f, 4.0f, 1.1f, 2.4f);  // dock apron
      masonry.add_box(-5.6f, 0.0f, 0.6f, 1.4f, 5.4f, 1.4f);  // harbour crane tower
      masonry.add_box(5.2f, 0.0f, -1.4f, 1.8f, 2.2f, 2.6f);  // storehouse
    }
    add_front_door(-2.4f, 3.54f, 1.5f, 2.4f);
    add_front_windows({0.6f, 2.4f, 4.0f}, 3.54f, 1.35f, 0.70f, 1.45f);
  } else if (variant == 3) {
    // Academy courtyard: two-storey limestone, arched door, three arched windows (Kimi counts).
    masonry.add_box(0.0f, 0.0f, 0.0f, 8.0f, 7.2f, 5.0f);
    masonry.add_pitched_roof(0.0f, 7.2f, 0.0f, 8.6f, 1.9f, 5.4f);
    if (lod < 2) {
      masonry.add_box(0.0f, 3.6f, 2.7f, 3.2f, 0.18f, 1.1f);  // balcony slab
      masonry.add_box(-2.6f, 0.0f, 2.55f, 0.28f, 3.6f, 0.28f);
      masonry.add_box(2.6f, 0.0f, 2.55f, 0.28f, 3.6f, 0.28f);
    }
    add_front_door(-2.1f, 2.54f, 1.5f, 2.5f);
    add_front_windows({1.4f}, 2.54f, 1.15f, 1.15f, 1.55f);
    if (lod == 0) {
      lanterns.add_box(-2.1f, 4.05f, 2.54f, 1.20f, 1.55f, 0.08f);
      lanterns.add_box(1.4f, 4.05f, 2.54f, 1.20f, 1.55f, 0.08f);  // occupied upper-right
    }
  } else if (variant == 4) {
    // Gallery hall: long nave, lantern roof, door, window rhythm.
    masonry.add_box(0.0f, 0.0f, 0.0f, 12.0f, 4.6f, 5.6f);
    masonry.add_pitched_roof(0.0f, 4.6f, 0.0f, 12.6f, 2.2f, 6.0f);
    if (lod < 2) {
      masonry.add_box(0.0f, 4.6f, 0.0f, 2.2f, 1.6f, 2.2f);
      masonry.add_pyramid(0.0f, 6.2f, 0.0f, 1.4f, 1.8f, 8);
    }
    add_front_door(0.0f, 2.84f, 1.4f, 2.3f);
    add_front_windows({-4.2f, -2.1f, 2.1f, 4.2f}, 2.84f, 1.1f, 0.85f, 1.7f);
  } else {
    // Variant 0: Main Duelling Hall (The Iron Conservatory).
    masonry.add_box(0.0f, 0.0f, 0.0f, 6.4f, 3.6f, 5.2f);
    masonry.add_pitched_roof(0.0f, 3.6f, 0.0f, 7.0f, 2.3f, 5.6f);
    if (lod < 2) {
      masonry.add_box(0.0f, 5.0f, 0.0f, 1.3f, 1.8f, 1.3f);
      masonry.add_pyramid(0.0f, 6.8f, 0.0f, 0.95f, 2.4f, 6);
      masonry.add_box(-4.2f, 0.0f, 0.4f, 2.2f, 2.4f, 2.4f);
      masonry.add_pyramid(-4.2f, 2.4f, 0.4f, 1.65f, 1.3f, 8);
    }
    if (lod == 0) {
      for (float bx : {-2.9f, -1.0f, 1.0f, 2.9f}) {
        masonry.add_box(bx, 0.0f, 2.72f, 0.32f, 3.3f, 0.32f);
        masonry.add_box(bx, 0.0f, -2.72f, 0.32f, 3.3f, 0.32f);
      }
    }
    add_front_windows({-1.95f, 0.0f, 1.95f}, 2.64f, 0.75f, 0.56f, 2.15f);
    add_front_door(0.0f, 2.64f, 0.56f, 2.15f);
  }

  if (lanterns.indices.empty()) {
    lanterns.add_box(0.0f, 1.2f, 2.2f, 0.4f, 0.8f, 0.06f);
  }

  // Pack binary buffer (aligned to 4-byte boundaries per glTF 2.0 §3.6.2.4).
  std::vector<uint8_t> bin;
  struct ViewInfo {
    std::size_t pos_off, pos_len, pos_count;
    std::size_t nrm_off, nrm_len;
    std::size_t idx_off, idx_len, idx_count;
    std::array<float, 3> min_p, max_p;
  };

  auto pack_mesh = [&](const PrimMesh& m) -> ViewInfo {
    ViewInfo vi{};
    auto align4 = [&]() {
      while (bin.size() % 4 != 0) bin.push_back(0);
    };
    align4();
    vi.pos_off = bin.size();
    for (float f : m.positions) write_f32_le(bin, f);
    vi.pos_len = bin.size() - vi.pos_off;
    vi.pos_count = m.positions.size() / 3;

    align4();
    vi.nrm_off = bin.size();
    for (float f : m.normals) write_f32_le(bin, f);
    vi.nrm_len = bin.size() - vi.nrm_off;

    align4();
    vi.idx_off = bin.size();
    for (uint16_t ix : m.indices) write_u16_le(bin, ix);
    vi.idx_len = bin.size() - vi.idx_off;
    vi.idx_count = m.indices.size();
    vi.min_p = m.min_p;
    vi.max_p = m.max_p;
    return vi;
  };

  const ViewInfo v0 = pack_mesh(masonry);
  const ViewInfo v1 = pack_mesh(lanterns);
  while (bin.size() % 4 != 0) bin.push_back(0);

  // Build C-locale JSON chunk verbatim.
  std::ostringstream js;
  js.imbue(std::locale::classic());
  js << std::fixed << std::setprecision(4);
  const char* wall_col = (variant == 1) ? "[0.36,0.23,0.28,1.0]" : "[0.25,0.23,0.31,1.0]";

  js << "{"
     << "\"asset\":{\"version\":\"2.0\",\"generator\":\"RoguePlayAtlasTestGlb\"},"
     << "\"scene\":0,\"scenes\":[{\"nodes\":[0]}],"
     << "\"nodes\":[{\"name\":\"BuildingRoot\",\"mesh\":0}],"
     << "\"materials\":["
     << "{\"name\":\"StoneMasonry\",\"pbrMetallicRoughness\":{\"baseColorFactor\":" << wall_col
     << ",\"metallicFactor\":0.12,\"roughnessFactor\":0.78}},"
     << "{\"name\":\"WarmLanternGlass\",\"pbrMetallicRoughness\":{\"baseColorFactor\":[0.96,0.74,0.36,1.0],"
     << "\"metallicFactor\":0.10,\"roughnessFactor\":0.30},\"emissiveFactor\":[0.82,0.56,0.20]}"
     << "],"
     << "\"meshes\":[{\"name\":\"ArchitecturalBuilding\",\"primitives\":["
     << "{\"attributes\":{\"POSITION\":0,\"NORMAL\":1},\"indices\":2,\"material\":0},"
     << "{\"attributes\":{\"POSITION\":3,\"NORMAL\":4},\"indices\":5,\"material\":1}"
     << "]}],"
     << "\"buffers\":[{\"byteLength\":" << bin.size() << "}],"
     << "\"bufferViews\":["
     << "{\"buffer\":0,\"byteOffset\":" << v0.pos_off << ",\"byteLength\":" << v0.pos_len << ",\"target\":34962},"
     << "{\"buffer\":0,\"byteOffset\":" << v0.nrm_off << ",\"byteLength\":" << v0.nrm_len << ",\"target\":34962},"
     << "{\"buffer\":0,\"byteOffset\":" << v0.idx_off << ",\"byteLength\":" << v0.idx_len << ",\"target\":34963},"
     << "{\"buffer\":0,\"byteOffset\":" << v1.pos_off << ",\"byteLength\":" << v1.pos_len << ",\"target\":34962},"
     << "{\"buffer\":0,\"byteOffset\":" << v1.nrm_off << ",\"byteLength\":" << v1.nrm_len << ",\"target\":34962},"
     << "{\"buffer\":0,\"byteOffset\":" << v1.idx_off << ",\"byteLength\":" << v1.idx_len << ",\"target\":34963}"
     << "],"
     << "\"accessors\":["
     << "{\"bufferView\":0,\"componentType\":5126,\"count\":" << v0.pos_count << ",\"type\":\"VEC3\","
     << "\"min\":[" << v0.min_p[0] << "," << v0.min_p[1] << "," << v0.min_p[2] << "],"
     << "\"max\":[" << v0.max_p[0] << "," << v0.max_p[1] << "," << v0.max_p[2] << "]},"
     << "{\"bufferView\":1,\"componentType\":5126,\"count\":" << v0.pos_count << ",\"type\":\"VEC3\"},"
     << "{\"bufferView\":2,\"componentType\":5123,\"count\":" << v0.idx_count << ",\"type\":\"SCALAR\"},"
     << "{\"bufferView\":3,\"componentType\":5126,\"count\":" << v1.pos_count << ",\"type\":\"VEC3\","
     << "\"min\":[" << v1.min_p[0] << "," << v1.min_p[1] << "," << v1.min_p[2] << "],"
     << "\"max\":[" << v1.max_p[0] << "," << v1.max_p[1] << "," << v1.max_p[2] << "]},"
     << "{\"bufferView\":4,\"componentType\":5126,\"count\":" << v1.pos_count << ",\"type\":\"VEC3\"},"
     << "{\"bufferView\":5,\"componentType\":5123,\"count\":" << v1.idx_count << ",\"type\":\"SCALAR\"}"
     << "]}";

  std::string json_str = js.str();
  while (json_str.size() % 4 != 0) json_str.push_back(' ');

  const uint32_t total_len =
      static_cast<uint32_t>(12 + 8 + json_str.size() + 8 + bin.size());

  std::vector<uint8_t> glb;
  glb.reserve(total_len);
  // GLB Header (12 bytes)
  write_u32_le(glb, 0x46546C67u);  // "glTF"
  write_u32_le(glb, 2u);           // version 2
  write_u32_le(glb, total_len);
  // Chunk 0: JSON
  write_u32_le(glb, static_cast<uint32_t>(json_str.size()));
  write_u32_le(glb, 0x4E4F534Au);  // "JSON"
  glb.insert(glb.end(), json_str.begin(), json_str.end());
  // Chunk 1: BIN
  write_u32_le(glb, static_cast<uint32_t>(bin.size()));
  write_u32_le(glb, 0x004E4942u);  // "BIN\0"
  glb.insert(glb.end(), bin.begin(), bin.end());

  std::error_code ec;
  if (out_path.has_parent_path()) {
    std::filesystem::create_directories(out_path.parent_path(), ec);
  }
  std::ofstream out(out_path, std::ios::binary | std::ios::trunc);
  if (!out.is_open()) {
    if (error_out) *error_out = "failed to open output GLB path for writing";
    return false;
  }
  out.write(reinterpret_cast<const char*>(glb.data()),
            static_cast<std::streamsize>(glb.size()));
  if (!out.good()) {
    if (error_out) *error_out = "failed while writing GLB bytes";
    return false;
  }
  return true;
}

}  // namespace rp::dashboard::atlas_buildings
