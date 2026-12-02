#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <limits>
#include <locale>
#include <sstream>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_buildings {
namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

using Mat4 = std::array<double, 16>;  // column-major, as glTF

constexpr std::uint32_t kGlbMagic = 0x46546C67u;   // "glTF"
constexpr std::uint32_t kChunkJson = 0x4E4F534Au;  // "JSON"
constexpr std::uint32_t kChunkBin = 0x004E4942u;   // "BIN\0"
constexpr int kMaxNodeDepth = 64;

std::uint32_t rd_u32(const std::uint8_t* p) {
  return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8) |
         (static_cast<std::uint32_t>(p[2]) << 16) | (static_cast<std::uint32_t>(p[3]) << 24);
}

float rd_f32(const std::uint8_t* p) {
  const std::uint32_t bits = rd_u32(p);
  float f = 0.0f;
  std::memcpy(&f, &bits, sizeof(f));
  return f;
}

Mat4 identity() {
  return {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
}

Mat4 mul(const Mat4& a, const Mat4& b) {
  Mat4 r{};
  for (int c = 0; c < 4; ++c) {
    for (int row = 0; row < 4; ++row) {
      double s = 0.0;
      for (int k = 0; k < 4; ++k) s += a[k * 4 + row] * b[c * 4 + k];
      r[c * 4 + row] = s;
    }
  }
  return r;
}

bool read_number_array(const JsonValue* v, double* out, std::size_t n) {
  if (!v || !v->is_array()) return false;
  const auto* arr = v->as_array();
  if (arr->size() < n) return false;
  for (std::size_t i = 0; i < n; ++i) {
    if (!(*arr)[i].is_number()) return false;
    out[i] = (*arr)[i].as_double();
    if (!std::isfinite(out[i])) return false;
  }
  return true;
}

Mat4 node_local_matrix(const JsonValue& node) {
  double m[16];
  if (read_number_array(node.get("matrix"), m, 16)) {
    Mat4 out{};
    for (int i = 0; i < 16; ++i) out[static_cast<std::size_t>(i)] = m[i];
    return out;
  }
  double t[3] = {0, 0, 0};
  double q[4] = {0, 0, 0, 1};
  double s[3] = {1, 1, 1};
  read_number_array(node.get("translation"), t, 3);
  read_number_array(node.get("rotation"), q, 4);
  read_number_array(node.get("scale"), s, 3);
  const double qn = std::sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
  if (qn > 1e-12) {
    for (double& c : q) c /= qn;
  } else {
    q[0] = q[1] = q[2] = 0.0;
    q[3] = 1.0;
  }
  const double x = q[0], y = q[1], z = q[2], w = q[3];
  // Rotation matrix (column-major) times scale, then translation.
  const double r00 = 1 - 2 * (y * y + z * z), r01 = 2 * (x * y - z * w), r02 = 2 * (x * z + y * w);
  const double r10 = 2 * (x * y + z * w), r11 = 1 - 2 * (x * x + z * z), r12 = 2 * (y * z - x * w);
  const double r20 = 2 * (x * z - y * w), r21 = 2 * (y * z + x * w), r22 = 1 - 2 * (x * x + y * y);
  return {r00 * s[0], r10 * s[0], r20 * s[0], 0,  //
          r01 * s[1], r11 * s[1], r21 * s[1], 0,  //
          r02 * s[2], r12 * s[2], r22 * s[2], 0,  //
          t[0],       t[1],       t[2],       1};
}

struct Reader {
  const JsonValue& root;
  const std::uint8_t* bin = nullptr;
  std::size_t bin_size = 0;
  MeshData& out;
  int max_triangles = 0;
  std::string err;

  const JsonValue* array_item(const char* key, int index) const {
    const JsonValue* arr = root.get(key);
    if (!arr || !arr->is_array() || index < 0) return nullptr;
    const auto* a = arr->as_array();
    if (static_cast<std::size_t>(index) >= a->size()) return nullptr;
    return &(*a)[static_cast<std::size_t>(index)];
  }

  // Resolves an accessor to (base pointer, stride, count, component type).
  bool accessor_span(int acc_index, const char* want_type, const std::uint8_t*& base,
                     std::size_t& stride, std::size_t& count, int& comp_type) {
    const JsonValue* acc = array_item("accessors", acc_index);
    if (!acc || !acc->is_object()) {
      err = "accessor index out of range";
      return false;
    }
    if (acc->get("sparse")) {
      err = "sparse accessors are not supported";
      return false;
    }
    if (acc->str_or("type") != want_type) {
      err = std::string("accessor type is not ") + want_type;
      return false;
    }
    comp_type = acc->int_or("componentType", 0);
    const double count_d = acc->dbl_or("count", -1.0);
    if (!(count_d >= 0.0) || count_d > 1e8) {
      err = "accessor count invalid";
      return false;
    }
    count = static_cast<std::size_t>(count_d);
    std::size_t comp_size = 0;
    switch (comp_type) {
      case 5121: comp_size = 1; break;
      case 5123: comp_size = 2; break;
      case 5125:
      case 5126: comp_size = 4; break;
      default:
        err = "unsupported accessor componentType";
        return false;
    }
    const std::size_t ncomp = (std::string(want_type) == "VEC3") ? 3 : 1;
    const std::size_t elem = comp_size * ncomp;

    const JsonValue* bv_idx = acc->get("bufferView");
    if (!bv_idx || !bv_idx->is_number()) {
      err = "accessor without bufferView";
      return false;
    }
    const JsonValue* bv = array_item("bufferViews", bv_idx->as_int(-1));
    if (!bv || !bv->is_object()) {
      err = "bufferView index out of range";
      return false;
    }
    if (bv->int_or("buffer", 0) != 0) {
      err = "only the GLB BIN buffer is supported";
      return false;
    }
    const double bv_off = bv->dbl_or("byteOffset", 0.0);
    const double bv_len = bv->dbl_or("byteLength", -1.0);
    const double acc_off = acc->dbl_or("byteOffset", 0.0);
    const double bv_stride = bv->dbl_or("byteStride", 0.0);
    if (bv_off < 0 || bv_len < 0 || acc_off < 0 || bv_stride < 0 ||
        bv_off + bv_len > static_cast<double>(bin_size)) {
      err = "bufferView range outside BIN chunk";
      return false;
    }
    stride = bv_stride > 0 ? static_cast<std::size_t>(bv_stride) : elem;
    if (stride < elem) {
      err = "byteStride smaller than element";
      return false;
    }
    if (count > 0) {
      const double last_end = acc_off + static_cast<double>(stride) * static_cast<double>(count - 1) +
                              static_cast<double>(elem);
      if (last_end > bv_len) {
        err = "accessor reads past its bufferView";
        return false;
      }
    }
    base = bin + static_cast<std::size_t>(bv_off) + static_cast<std::size_t>(acc_off);
    return true;
  }

  std::uint16_t material_slot(const JsonValue& prim, std::size_t default_slot) const {
    const JsonValue* m = prim.get("material");
    if (!m || !m->is_number()) return static_cast<std::uint16_t>(default_slot);
    const int idx = m->as_int(-1);
    if (idx < 0 || static_cast<std::size_t>(idx) >= default_slot) {
      return static_cast<std::uint16_t>(default_slot);
    }
    return static_cast<std::uint16_t>(idx);
  }

  bool emit_primitive(const JsonValue& prim, const Mat4& m, std::size_t default_slot) {
    const int mode = prim.int_or("mode", 4);
    if (mode != 4) return true;  // points / lines / strips: skipped, not an error
    const JsonValue* attrs = prim.get("attributes");
    const JsonValue* pos_idx = attrs ? attrs->get("POSITION") : nullptr;
    if (!pos_idx || !pos_idx->is_number()) return true;

    const std::uint8_t* pbase = nullptr;
    std::size_t pstride = 0, pcount = 0;
    int pcomp = 0;
    if (!accessor_span(pos_idx->as_int(-1), "VEC3", pbase, pstride, pcount, pcomp)) return false;
    if (pcomp != 5126) {
      err = "POSITION must be float32";
      return false;
    }

    const std::uint8_t* ibase = nullptr;
    std::size_t istride = 0, icount = pcount;
    int icomp = 0;
    const JsonValue* ind = prim.get("indices");
    const bool indexed = ind && ind->is_number();
    if (indexed && !accessor_span(ind->as_int(-1), "SCALAR", ibase, istride, icount, icomp)) {
      return false;
    }
    if (indexed && icomp == 5126) {
      err = "indices must be unsigned integers";
      return false;
    }

    const std::uint16_t slot = material_slot(prim, default_slot);
    // Mirroring transforms flip the winding; undo it so front faces stay front faces.
    const double det = m[0] * (m[5] * m[10] - m[9] * m[6]) - m[4] * (m[1] * m[10] - m[9] * m[2]) +
                       m[8] * (m[1] * m[6] - m[5] * m[2]);
    const bool flip = det < 0.0;

    auto vertex = [&](std::size_t vi, double* xyz) -> bool {
      if (vi >= pcount) return false;
      const std::uint8_t* p = pbase + vi * pstride;
      const double x = rd_f32(p), y = rd_f32(p + 4), z = rd_f32(p + 8);
      xyz[0] = m[0] * x + m[4] * y + m[8] * z + m[12];
      xyz[1] = m[1] * x + m[5] * y + m[9] * z + m[13];
      xyz[2] = m[2] * x + m[6] * y + m[10] * z + m[14];
      return std::isfinite(xyz[0]) && std::isfinite(xyz[1]) && std::isfinite(xyz[2]);
    };
    auto index_at = [&](std::size_t i) -> std::size_t {
      if (!indexed) return i;
      const std::uint8_t* p = ibase + i * istride;
      switch (icomp) {
        case 5121: return p[0];
        case 5123: return static_cast<std::size_t>(p[0]) | (static_cast<std::size_t>(p[1]) << 8);
        default: return rd_u32(p);
      }
    };

    for (std::size_t t = 0; t + 3 <= icount; t += 3) {
      if (out.triangle_count() >= max_triangles) {
        out.truncated = true;
        return true;
      }
      double v[3][3];
      const std::size_t a = index_at(t);
      const std::size_t b = index_at(t + (flip ? 2 : 1));
      const std::size_t c = index_at(t + (flip ? 1 : 2));
      if (!vertex(a, v[0]) || !vertex(b, v[1]) || !vertex(c, v[2])) continue;
      for (int k = 0; k < 3; ++k) {
        for (int j = 0; j < 3; ++j) out.positions.push_back(static_cast<float>(v[k][j]));
        out.bounds_min.x = std::min(out.bounds_min.x, v[k][0]);
        out.bounds_min.y = std::min(out.bounds_min.y, v[k][1]);
        out.bounds_min.z = std::min(out.bounds_min.z, v[k][2]);
        out.bounds_max.x = std::max(out.bounds_max.x, v[k][0]);
        out.bounds_max.y = std::max(out.bounds_max.y, v[k][1]);
        out.bounds_max.z = std::max(out.bounds_max.z, v[k][2]);
      }
      out.tri_material.push_back(slot);
    }
    return true;
  }

  bool walk(int node_index, const Mat4& parent, int depth, std::size_t default_slot) {
    if (depth > kMaxNodeDepth) {
      err = "node hierarchy too deep (cycle?)";
      return false;
    }
    const JsonValue* node = array_item("nodes", node_index);
    if (!node || !node->is_object()) {
      err = "node index out of range";
      return false;
    }
    const Mat4 world = mul(parent, node_local_matrix(*node));
    if (const JsonValue* mi = node->get("mesh"); mi && mi->is_number()) {
      const JsonValue* mesh = array_item("meshes", mi->as_int(-1));
      if (!mesh) {
        err = "mesh index out of range";
        return false;
      }
      if (const JsonValue* prims = mesh->get("primitives"); prims && prims->is_array()) {
        for (const auto& prim : *prims->as_array()) {
          if (!prim.is_object()) continue;
          if (!emit_primitive(prim, world, default_slot)) return false;
        }
      }
    }
    if (const JsonValue* kids = node->get("children"); kids && kids->is_array()) {
      for (const auto& k : *kids->as_array()) {
        if (!k.is_number()) continue;
        if (!walk(k.as_int(-1), world, depth + 1, default_slot)) return false;
      }
    }
    return true;
  }
};

void read_materials(const JsonValue& root, std::vector<MeshMaterial>& mats) {
  mats.clear();
  if (const JsonValue* arr = root.get("materials"); arr && arr->is_array()) {
    for (const auto& m : *arr->as_array()) {
      MeshMaterial mm;
      mm.name = m.str_or("name");
      if (const JsonValue* pbr = m.get("pbrMetallicRoughness"); pbr && pbr->is_object()) {
        double c[4];
        if (read_number_array(pbr->get("baseColorFactor"), c, 4)) {
          for (int i = 0; i < 4; ++i) mm.base[i] = static_cast<float>(std::clamp(c[i], 0.0, 1.0));
        }
      }
      double e[3];
      if (read_number_array(m.get("emissiveFactor"), e, 3)) {
        double strength = 1.0;
        if (const JsonValue* ext = m.get("extensions"); ext && ext->is_object()) {
          if (const JsonValue* es = ext->get("KHR_materials_emissive_strength"); es && es->is_object()) {
            strength = std::clamp(es->dbl_or("emissiveStrength", 1.0), 0.0, 100.0);
          }
        }
        for (int i = 0; i < 3; ++i) {
          mm.emissive[i] = static_cast<float>(std::clamp(e[i] * strength, 0.0, 4.0));
        }
      }
      if (const JsonValue* ds = m.get("doubleSided"); ds && ds->is_bool()) {
        mm.double_sided = std::get<bool>(ds->data);
      }
      mats.push_back(std::move(mm));
    }
  }
  MeshMaterial fallback;
  fallback.name = "default";
  mats.push_back(fallback);
}

std::string format_number(double v) {
  if (!std::isfinite(v)) return "?";
  std::ostringstream os;
  os.imbue(std::locale::classic());
  if (std::fabs(v - std::round(v)) < 1e-9 && std::fabs(v) < 1e15) {
    os << static_cast<long long>(std::llround(v));
    return os.str();
  }
  os << std::fixed << std::setprecision(2) << v;
  std::string s = os.str();
  while (!s.empty() && s.back() == '0') s.pop_back();
  if (!s.empty() && s.back() == '.') s.pop_back();
  return s;
}

std::string clip_text(std::string s) {
  constexpr std::size_t kMax = 120;
  if (s.size() > kMax) {
    s.resize(kMax);
    s += "…";
  }
  return s;
}

std::string format_value(const JsonValue& v) {
  if (v.is_number()) return format_number(v.as_double());
  if (v.is_bool()) return std::get<bool>(v.data) ? "yes" : "no";
  if (v.is_string()) return clip_text(v.as_string());
  if (v.is_null()) return "null";
  if (v.is_array()) {
    const auto* arr = v.as_array();
    bool all_num = !arr->empty() && arr->size() <= 4;
    for (const auto& x : *arr) all_num = all_num && x.is_number();
    if (all_num) {
      std::string s;
      for (std::size_t i = 0; i < arr->size(); ++i) {
        if (i) s += " × ";
        s += format_number((*arr)[i].as_double());
      }
      return s;
    }
    return "[" + std::to_string(arr->size()) + " items]";
  }
  if (v.is_object()) return "{" + std::to_string(v.as_object()->size()) + " keys}";
  return "?";
}

}  // namespace

bool parse_glb_mesh(const std::vector<std::uint8_t>& bytes, MeshData& out, std::string* error_out,
                    int max_triangles) {
  out = MeshData{};
  auto fail = [&](const std::string& e) {
    if (error_out) *error_out = e;
    out = MeshData{};
    return false;
  };
  if (bytes.size() < 20) return fail("truncated GLB header");
  const std::uint8_t* p = bytes.data();
  if (rd_u32(p) != kGlbMagic) return fail("invalid GLB magic header");
  if (rd_u32(p + 4) != 2u) return fail("unsupported glTF binary version (expected 2)");
  const std::size_t total = std::min<std::size_t>(rd_u32(p + 8), bytes.size());
  const std::size_t json_len = rd_u32(p + 12);
  if (rd_u32(p + 16) != kChunkJson || json_len > total - 20) return fail("corrupt GLB JSON chunk");

  const std::uint8_t* bin = nullptr;
  std::size_t bin_len = 0;
  std::size_t off = 20 + json_len;
  while (off + 8 <= total) {
    const std::size_t clen = rd_u32(p + off);
    const std::uint32_t ctype = rd_u32(p + off + 4);
    if (clen > total - off - 8) return fail("corrupt GLB chunk length");
    if (ctype == kChunkBin) {
      bin = p + off + 8;
      bin_len = clen;
      break;
    }
    off += 8 + clen;
  }

  JsonValue root;
  std::string perr;
  const std::string_view json(reinterpret_cast<const char*>(p + 20), json_len);
  if (!JsonParser(json).parse(root, &perr) || !root.is_object()) {
    return fail("invalid GLB embedded JSON: " + perr);
  }

  read_materials(root, out.materials);
  const std::size_t default_slot = out.materials.size() - 1;
  constexpr double kInf = std::numeric_limits<double>::infinity();
  out.bounds_min = {kInf, kInf, kInf};
  out.bounds_max = {-kInf, -kInf, -kInf};

  Reader rd{root, bin, bin_len, out, std::max(1, max_triangles), {}};

  // Root nodes: the default scene's list, else every node no other node lists as a child.
  std::vector<int> roots;
  const JsonValue* scenes = root.get("scenes");
  if (scenes && scenes->is_array() && !scenes->as_array()->empty()) {
    int scene_idx = root.int_or("scene", 0);
    if (scene_idx < 0 || static_cast<std::size_t>(scene_idx) >= scenes->as_array()->size()) scene_idx = 0;
    const JsonValue& sc = (*scenes->as_array())[static_cast<std::size_t>(scene_idx)];
    if (const JsonValue* ns = sc.get("nodes"); ns && ns->is_array()) {
      for (const auto& n : *ns->as_array()) {
        if (n.is_number()) roots.push_back(n.as_int(-1));
      }
    }
  } else if (const JsonValue* nodes = root.get("nodes"); nodes && nodes->is_array()) {
    std::vector<bool> is_child(nodes->as_array()->size(), false);
    for (const auto& n : *nodes->as_array()) {
      if (const JsonValue* kids = n.get("children"); kids && kids->is_array()) {
        for (const auto& k : *kids->as_array()) {
          const int ki = k.as_int(-1);
          if (ki >= 0 && static_cast<std::size_t>(ki) < is_child.size()) is_child[static_cast<std::size_t>(ki)] = true;
        }
      }
    }
    for (std::size_t i = 0; i < is_child.size(); ++i) {
      if (!is_child[i]) roots.push_back(static_cast<int>(i));
    }
  }

  if (!roots.empty() && !bin) return fail("GLB has nodes but no BIN chunk");
  for (int r : roots) {
    if (!rd.walk(r, identity(), 0, default_slot)) return fail(rd.err);
    if (out.truncated) break;
  }
  if (out.empty()) {
    out.bounds_min = {0, 0, 0};
    out.bounds_max = {0, 0, 0};
    if (error_out) *error_out = "GLB contains no triangles";
    return false;
  }
  return true;
}

bool load_glb_mesh(const std::filesystem::path& path, MeshData& out, std::string* error_out,
                   int max_triangles) {
  out = MeshData{};
  std::string verr;
  if (!validate_local_gltf_path(path, {}, &verr)) {
    if (error_out) *error_out = verr;
    return false;
  }
  std::error_code ec;
  const auto size = std::filesystem::file_size(path, ec);
  if (ec || size < 20) {
    if (error_out) *error_out = "model file is empty or truncated";
    return false;
  }
  if (size > 256ull * 1024ull * 1024ull) {
    if (error_out) *error_out = "GLB exceeds 256 MB limit";
    return false;
  }
  std::ifstream in(path, std::ios::binary);
  if (!in.is_open()) {
    if (error_out) *error_out = "unable to open local model file";
    return false;
  }
  std::vector<std::uint8_t> bytes(static_cast<std::size_t>(size));
  in.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(size));
  if (static_cast<std::uintmax_t>(in.gcount()) != size) {
    if (error_out) *error_out = "short read on model file";
    return false;
  }
  return parse_glb_mesh(bytes, out, error_out, max_triangles);
}

std::string LodSet::summary() const {
  std::string s;
  for (int i = 0; i < 3; ++i) {
    if (!has(i)) continue;
    if (!s.empty()) s += " · ";
    s += "LOD" + std::to_string(i);
  }
  return s.empty() ? std::string("none") : s;
}

LodSet find_lod_files(const std::filesystem::path& lod0_path) {
  LodSet set;
  std::error_code ec;
  if (lod0_path.empty()) return set;
  if (std::filesystem::is_regular_file(lod0_path, ec)) set.levels[0] = lod0_path;
  const auto dir = lod0_path.parent_path();
  const std::string stem = lod0_path.stem().string();
  for (int lvl = 1; lvl <= 2; ++lvl) {
    const auto cand = dir / (stem + "_lod" + std::to_string(lvl) + ".glb");
    if (std::filesystem::is_regular_file(cand, ec)) set.levels[lvl] = cand;
  }
  return set;
}

int desired_lod_for_distance(double distance_m, double radius_m, const LodDistances& d) {
  if (!std::isfinite(distance_m) || distance_m < 0.0) distance_m = 0.0;
  const double r = (std::isfinite(radius_m) && radius_m > 0.0) ? radius_m : 0.0;
  const double t1 = std::max(d.lod1_m, r * d.lod1_radius_mul);
  const double t2 = std::max({d.lod2_m, r * d.lod2_radius_mul, t1});
  if (distance_m < t1) return 0;
  if (distance_m < t2) return 1;
  return 2;
}

int choose_lod(double distance_m, double radius_m, const LodSet& set, const LodDistances& d) {
  return choose_available_lod(desired_lod_for_distance(distance_m, radius_m, d), set);
}

int choose_available_lod(int desired, const LodSet& set) {
  const int want = std::clamp(desired, 0, 2);
  if (set.has(want)) return want;
  for (int i = want - 1; i >= 0; --i) {
    if (set.has(i)) return i;
  }
  for (int i = want + 1; i < 3; ++i) {
    if (set.has(i)) return i;
  }
  return -1;
}

std::filesystem::path find_stats_json(const std::filesystem::path& glb_path) {
  if (glb_path.empty()) return {};
  const auto dir = glb_path.parent_path();
  const std::string stem = glb_path.stem().string();
  std::error_code ec;
  for (const std::string& name :
       {stem + ".stats.json", stem + "_stats.json", std::string("stats.json"),
        std::string("scene_stats.json")}) {
    const auto cand = dir / name;
    if (std::filesystem::is_regular_file(cand, ec)) return cand;
  }
  return {};
}

bool parse_model_stats_json(std::string_view json, ModelStats& out, std::string* error_out) {
  JsonValue root;
  std::string perr;
  if (!JsonParser(json).parse(root, &perr) || !root.is_object()) {
    if (error_out) *error_out = perr.empty() ? "stats.json is not a JSON object" : perr;
    return false;
  }
  out.fields.clear();
  out.triangles = -1;
  out.footprint_x_m = out.footprint_z_m = -1.0;
  out.height_m = -1.0;
  out.building_id.clear();
  out.region_id.clear();
  if (const auto* id = root.get("building_id"); id && id->is_string()) {
    out.building_id = clip_text(id->as_string());
  }
  if (const auto* id = root.get("region_id"); id && id->is_string()) {
    out.region_id = clip_text(id->as_string());
  }
  constexpr std::size_t kMaxRows = 32;
  for (const auto& [key, val] : *root.as_object()) {
    if (out.fields.size() >= kMaxRows) break;
    if (val.is_object()) {
      for (const auto& [sub, sv] : *val.as_object()) {
        if (out.fields.size() >= kMaxRows) break;
        out.fields.emplace_back(clip_text(key + "." + sub), format_value(sv));
      }
      continue;
    }
    out.fields.emplace_back(clip_text(key), format_value(val));
    if (key == "triangles" && val.is_number()) {
      const double t = val.as_double();
      if (t >= 0.0 && t < 2e9) out.triangles = static_cast<int>(t);
    }
    if (key == "footprint_metres" && val.is_array()) {
      const auto* arr = val.as_array();
      if (arr->size() >= 2 && (*arr)[0].is_number() && (*arr)[1].is_number()) {
        const double x = (*arr)[0].as_double();
        const double z = (*arr)[1].as_double();
        if (std::isfinite(x) && std::isfinite(z) && x > 0.0 && z > 0.0 && x < 1e5 && z < 1e5) {
          out.footprint_x_m = x;
          out.footprint_z_m = z;
        }
      }
    }
    if (key == "height_metres" && val.is_number()) {
      const double h = val.as_double();
      if (std::isfinite(h) && h > 0.0 && h < 1e5) out.height_m = h;
    }
  }
  return true;
}

bool stats_file_is_per_model(const std::filesystem::path& glb_path,
                             const std::filesystem::path& stats_path) {
  if (glb_path.empty() || stats_path.empty()) return false;
  if (stats_path.parent_path() != glb_path.parent_path()) return false;
  const std::string stem = glb_path.stem().string();
  const std::string name = stats_path.filename().string();
  if (name == stem + ".stats.json" || name == stem + "_stats.json") return true;
  // Generic names belong to the model only in the nested `<id>/<id>.glb` layout.
  return glb_path.parent_path().filename().string() == stem;
}

bool stats_file_is_per_model(const std::filesystem::path& glb_path, const ModelStats& stats) {
  if (!stats_file_is_per_model(glb_path, stats.path)) return false;
  const std::string stem = glb_path.stem().string();
  if (!stats.building_id.empty()) return stats.building_id == stem;
  const std::string name = stats.path.filename().string();
  const bool generic = name != stem + ".stats.json" && name != stem + "_stats.json";
  return !(generic && !stats.region_id.empty() && stats.region_id == stem);
}

bool load_model_stats(const std::filesystem::path& glb_path, ModelStats& out, std::string* error_out) {
  const auto p = find_stats_json(glb_path);
  if (p.empty()) {
    if (error_out) *error_out = "no stats.json beside the model";
    return false;
  }
  std::error_code ec;
  if (std::filesystem::file_size(p, ec) > 1024u * 1024u || ec) {
    if (error_out) *error_out = "stats.json larger than 1 MB";
    return false;
  }
  std::ifstream in(p);
  if (!in.is_open()) {
    if (error_out) *error_out = "unable to open stats.json";
    return false;
  }
  std::ostringstream ss;
  ss << in.rdbuf();
  ModelStats parsed;
  if (!parse_model_stats_json(ss.str(), parsed, error_out)) return false;
  parsed.path = p;
  out = std::move(parsed);
  return true;
}

BuildingModelInfo describe_model_file(const std::filesystem::path& glb_path) {
  BuildingModelInfo info;
  info.lods = find_lod_files(glb_path);
  for (int i = 0; i < 3; ++i) {
    if (!info.lods.has(i)) continue;
    const GlbProbeResult pr = probe_gltf_file(info.lods.levels[i]);
    info.lod_triangles[i] = pr.ok ? pr.triangle_count : -1;
  }
  std::error_code ec;
  const auto sz = std::filesystem::file_size(glb_path, ec);
  if (!ec) info.file_size_bytes = static_cast<std::uint64_t>(sz);

  MeshData mesh;
  std::string err;
  if (load_glb_mesh(glb_path, mesh, &err)) {
    info.ok = true;
    info.triangles = mesh.triangle_count();
    info.material_count = static_cast<int>(mesh.materials.size()) - 1;
    info.has_bounds = true;
    info.bounds_min = mesh.bounds_min;
    info.bounds_max = mesh.bounds_max;
    info.size_m = {mesh.bounds_max.x - mesh.bounds_min.x, mesh.bounds_max.y - mesh.bounds_min.y,
                   mesh.bounds_max.z - mesh.bounds_min.z};
  } else {
    info.error = err;
    if (info.lod_triangles[0] >= 0) info.triangles = info.lod_triangles[0];
  }

  if (!find_stats_json(glb_path).empty()) {
    std::string serr;
    if (!load_model_stats(glb_path, info.stats, &serr)) info.stats_error = serr;
  }
  return info;
}

}  // namespace rp::dashboard::atlas_buildings
