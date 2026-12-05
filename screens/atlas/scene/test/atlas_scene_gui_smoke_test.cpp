// Offscreen Qt 6 GUI smoke test for Maps-style continuous zoom into the street scene
// (Lane 21) and real-size GLB buildings with model footprints (lane 30).
#include "dashboard/util/isolated_settings.hpp"
#include "scene_viewport.hpp"

#ifdef RP_SCENE_TEST_HAS_MAP
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#endif

#include <QApplication>
#include <QClipboard>
#include <QEventLoop>
#include <QFrame>
#include <QKeyEvent>
#include <QLabel>
#include <QMouseEvent>
#include <QPixmap>
#include <QPushButton>
#include <QStringList>
#include <QTimer>
#include <QWheelEvent>

#include <QDir>
#include <QElapsedTimer>
#include <QFontMetrics>
#include <QImage>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

using namespace rp::dashboard::atlas_scene;

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

namespace ab = rp::dashboard::atlas_buildings;

// Mean absolute RGB difference between two equally sized images (0..255).
double image_diff(const QImage& a, const QImage& b) {
  if (a.size() != b.size() || a.isNull()) return 0.0;
  double sum = 0.0;
  int n = 0;
  for (int y = 0; y < a.height(); y += 3) {
    for (int x = 0; x < a.width(); x += 3) {
      const QColor ca = a.pixelColor(x, y), cb = b.pixelColor(x, y);
      sum += std::abs(ca.red() - cb.red()) + std::abs(ca.green() - cb.green()) +
             std::abs(ca.blue() - cb.blue());
      ++n;
    }
  }
  return n ? sum / (3.0 * n) : 0.0;
}

// A GLB that probes fine (valid header + JSON) but has no meshes, so the mesh reader cannot
// produce bounds: the "model present but unreadable" case.
bool write_meshless_glb(const std::filesystem::path& p) {
  std::string json = R"({"asset":{"version":"2.0"},"scenes":[{"nodes":[]}],"scene":0})";
  while (json.size() % 4 != 0) json.push_back(' ');
  std::vector<char> out;
  auto u32 = [&](std::uint32_t v) {
    for (int i = 0; i < 4; ++i) out.push_back(static_cast<char>((v >> (8 * i)) & 0xffu));
  };
  u32(0x46546C67u);
  u32(2u);
  u32(static_cast<std::uint32_t>(20 + json.size()));
  u32(static_cast<std::uint32_t>(json.size()));
  u32(0x4E4F534Au);
  out.insert(out.end(), json.begin(), json.end());
  std::error_code ec;
  std::filesystem::create_directories(p.parent_path(), ec);
  std::ofstream f(p, std::ios::binary);
  f.write(out.data(), static_cast<std::streamsize>(out.size()));
  return static_cast<bool>(f);
}

void write_text(const std::filesystem::path& p, const std::string& text) {
  std::error_code ec;
  std::filesystem::create_directories(p.parent_path(), ec);
  std::ofstream(p) << text;
}

// No prop sits inside (or within the padding of) any placed footprint; paths are checked on
// their centre line and both edges.
bool viewport_props_clear(const AtlasSceneViewport& vp, std::string* why) {
  for (const auto& p : vp.surroundings()) {
    for (const auto& s : vp.sites()) {
      if (!s.placed) continue;
      const Aabb2 fb = site_aabb(s);
      if (p.kind != SurroundingKind::Path) {
        if (aabb_separation(piece_aabb(p), fb) < kOverlapPaddingM - 1e-9) {
          *why = surrounding_kind_id(p.kind) + " inside " + s.id;
          return false;
        }
        continue;
      }
      const double yr = p.yaw_deg * 3.141592653589793 / 180.0;
      for (double u : {-p.w * 0.5, 0.0, p.w * 0.5}) {
        for (double t = -p.d * 0.5; t <= p.d * 0.5; t += 0.1) {
          const double x = p.x + std::cos(yr) * u + std::sin(yr) * t;
          const double z = p.z - std::sin(yr) * u + std::cos(yr) * t;
          if (x > fb.min_x - kOverlapPaddingM + 1e-6 && x < fb.max_x + kOverlapPaddingM - 1e-6 &&
              z > fb.min_z - kOverlapPaddingM + 1e-6 && z < fb.max_z + kOverlapPaddingM - 1e-6) {
            *why = "path runs into " + s.id;
            return false;
          }
        }
      }
    }
  }
  return true;
}

// World ground box of every vertex the viewport draws for site i at LOD `level` (through the
// same model_placement the paint path uses). False when the level has no readable mesh.
bool drawn_box(const AtlasSceneViewport& vp, std::size_t i, int level, Aabb2& out, double& top) {
  const auto& sm = vp.site_models()[i];
  if (!sm.lods.has(level)) return false;
  ab::MeshData mesh;
  std::string err;
  if (!ab::load_glb_mesh(sm.lods.levels[level], mesh, &err) || mesh.empty()) return false;
  const ModelPlacement mp = model_placement(vp.sites()[i], sm.fit);
  out = {1e18, 1e18, -1e18, -1e18};
  top = -1e18;
  for (std::size_t k = 0; k + 2 < mesh.positions.size(); k += 3) {
    const Vec3 w = mp.apply(mesh.positions[k], mesh.positions[k + 1], mesh.positions[k + 2]);
    out.min_x = std::min(out.min_x, w.x);
    out.max_x = std::max(out.max_x, w.x);
    out.min_z = std::min(out.min_z, w.z);
    out.max_z = std::max(out.max_z, w.z);
    top = std::max(top, w.y);
  }
  return true;
}

// Every drawn LOD of every GLB site lies inside its footprint box, and the union of the LODs
// reaches its edge on the wider side of each axis (1:1: a shrunk model would leave the box
// half empty).
bool drawn_fills_footprints(const AtlasSceneViewport& vp, std::string* why) {
  for (std::size_t i = 0; i < vp.sites().size(); ++i) {
    const auto& sm = vp.site_models()[i];
    if (!sm.mesh_ok) continue;
    const BuildingSite& s = vp.sites()[i];
    const Aabb2 fb = site_aabb(s);
    Aabb2 all{1e18, 1e18, -1e18, -1e18};
    double all_top = -1e18;
    for (int level = 0; level < 3; ++level) {
      Aabb2 b;
      double top = 0.0;
      if (!drawn_box(vp, i, level, b, top)) continue;
      if (b.min_x < fb.min_x - 1e-4 || b.max_x > fb.max_x + 1e-4 || b.min_z < fb.min_z - 1e-4 ||
          b.max_z > fb.max_z + 1e-4 || top > s.footprint.height_m + 1e-4) {
        *why = s.id + " LOD" + std::to_string(level) + " pokes out of its footprint";
        return false;
      }
      all = {std::min(all.min_x, b.min_x), std::min(all.min_z, b.min_z),
             std::max(all.max_x, b.max_x), std::max(all.max_z, b.max_z)};
      all_top = std::max(all_top, top);
    }
    // The footprint is the LOD cover box, symmetric about the site: the drawn levels reach its
    // edge on the wider side of each axis (a shrunk model would not).
    const double hx = std::max(s.east_m - all.min_x, all.max_x - s.east_m);
    const double hz = std::max(s.south_m - all.min_z, all.max_z - s.south_m);
    if (std::fabs(hx - 0.5 * (fb.max_x - fb.min_x)) > 1e-3 ||
        std::fabs(hz - 0.5 * (fb.max_z - fb.min_z)) > 1e-3 ||
        std::fabs(all_top - s.footprint.height_m) > 1e-3) {
      *why = s.id + " drawn smaller than its footprint (not 1:1)";
      return false;
    }
  }
  return true;
}

// True when all 8 corners of the site's footprint box project inside the viewport.
bool site_in_view(const AtlasSceneViewport& vp, const BuildingSite& s) {
  const Aabb2 b = site_aabb(s);
  for (double x : {b.min_x, b.max_x}) {
    for (double y : {0.0, s.footprint.height_m}) {
      for (double z : {b.min_z, b.max_z}) {
        const ProjectedPoint p = vp.camera().project({x, y, z}, vp.width(), vp.height());
        if (!p.visible || p.x < 0.0 || p.x > vp.width() || p.y < 0.0 || p.y > vp.height()) {
          return false;
        }
      }
    }
  }
  return true;
}

// Real GLBs in a throwaway data dir + override dir: discovery, LOD by distance, override
// precedence, box fallback. Never touches $ROGUE_PLAY_DATA.
void test_glb_buildings() {
  const auto tmp = std::filesystem::temp_directory_path() /
                   ("rp_scene_glb_" + std::to_string(QCoreApplication::applicationPid()));
  std::filesystem::remove_all(tmp);
  const auto data = tmp / "data";
  const auto over = tmp / "override";
  const auto reg = data / "atlas" / "models" / "test_region";
  std::string err;
  check(ab::write_architectural_test_glb(reg / "harbour_block.glb", 2, &err, 0), "write lod0");
  check(ab::write_architectural_test_glb(reg / "harbour_block_lod1.glb", 2, &err, 1), "write lod1");
  check(ab::write_architectural_test_glb(reg / "harbour_block_lod2.glb", 2, &err, 2), "write lod2");
  check(ab::write_architectural_test_glb(reg / "gallery_block.glb", 4, &err, 0), "write gallery");
  // Override dir holds a staged replacement for gallery_block only.
  check(ab::write_architectural_test_glb(over / "test_region" / "gallery_block.glb", 0, &err, 0),
        "write staged gallery");

  auto site = [](const char* id, const char* kind, double u, double v) {
    BuildingSite s;
    s.id = id;
    s.title = id;
    s.kind = kind;
    s.has_world_uv = true;
    s.world_u = u;
    s.world_v = v;
    s.footprint = footprint_for_kind(kind);
    return s;
  };

  AtlasSceneViewport vp;
  vp.resize(800, 500);
  vp.set_data_root(data);
  vp.set_models_override_root({});
  vp.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
  // 48 m apart: the test GLBs are drawn at their real size now.
  vp.set_sites({site("harbour_block", "harbour_town", 0.5, 0.5),
                site("gallery_block", "gallery", 0.506, 0.5),
                site("no_model_yet", "salon", 0.5, 0.506)});
  check(vp.placed_building_count() == 3, "glb: three sites placed");
  check(vp.glb_building_count() == 2, "glb: two sites resolve a GLB, one keeps the box");
  check(vp.site_models().size() == 3 && vp.site_models()[0].lods.count() == 3,
        "glb: harbour_block has LOD0/1/2 on disk");
  check(vp.site_models()[1].lods.count() == 1, "glb: gallery_block has LOD0 only");
  check(!vp.site_models()[2].mesh_ok, "glb: missing model falls back to box");
  check(vp.site_models()[1].provenance == ab::ProvenanceKind::NcInternalOnly,
        "glb: without override the data-dir model is used");

  // Footprints come from the mesh bounds (LOD0 grown by LOD1/2); the mesh is drawn 1:1.
  {
    std::vector<ModelBounds> lod_bounds;
    for (const char* name : {"harbour_block.glb", "harbour_block_lod1.glb", "harbour_block_lod2.glb"}) {
      ab::MeshData mesh;
      check(ab::load_glb_mesh(reg / name, mesh, &err), std::string("glb: read ") + name);
      lod_bounds.push_back({mesh.bounds_min.x, mesh.bounds_min.y, mesh.bounds_min.z,
                            mesh.bounds_max.x, mesh.bounds_max.y, mesh.bounds_max.z});
    }
    const ModelBounds lod_union =
        lod_cover_bounds(lod_bounds[0], {lod_bounds[1], lod_bounds[2]});
    const auto& s0 = vp.sites()[0];
    check(s0.footprint_source == FootprintSource::Mesh &&
              vp.sites()[1].footprint_source == FootprintSource::Mesh &&
              vp.sites()[2].footprint_source == FootprintSource::Kind,
          "footprint sources: mesh, mesh, kind");
    const Footprint expect = footprint_from_bounds(lod_union, 0.0);
    check(std::fabs(s0.footprint.east_m - expect.east_m) < 1e-6 &&
              std::fabs(s0.footprint.south_m - expect.south_m) < 1e-6 &&
              std::fabs(s0.footprint.height_m - expect.height_m) < 1e-6,
          "harbour footprint equals its LOD cover box (LOD0 grown by LOD1/2), height above ground");
    std::string why_fill;
    const bool fills = drawn_fills_footprints(vp, &why_fill);
    check(fills, "GLB buildings drawn 1:1, every LOD inside the footprint: " + why_fill);
    check(std::fabs(vp.sites()[2].footprint.east_m - footprint_for_kind("salon").east_m) < 1e-9,
          "no-model site keeps the kind footprint");
    check(vp.overlaps().empty(), "spaced test sites do not overlap");
    check(vp.hud_text().contains(QStringLiteral("footprints 2 mesh · 0 stats · 1 kind")),
          "HUD shows footprint sources");
    std::string why;
    const bool clear = viewport_props_clear(vp, &why);
    check(clear, "viewport props clear of footprints " + why);
  }

  // Close orbit on the harbour block -> LOD0; far orbit -> LOD2; Street tier floors at LOD1.
  auto& cam = vp.mutable_camera();
  cam.mode = CameraMode::Orbit;
  cam.target = {0.0, 2.0, 0.0};
  cam.distance = 18.0;
  check(vp.current_lod_for("harbour_block") == 0, "glb: close camera picks LOD0");
  cam.distance = 70.0;
  check(vp.current_lod_for("harbour_block") == 1, "glb: mid camera picks LOD1");
  cam.distance = 160.0;
  check(vp.current_lod_for("harbour_block") == 2, "glb: far camera picks LOD2");
  check(vp.current_lod_for("gallery_block") == 0, "glb: only-LOD0 model stays on LOD0 when far");
  check(vp.current_lod_for("no_model_yet") == -1, "glb: box fallback reports -1");
  cam.distance = 18.0;
  vp.set_detail_level(AtlasZoomLevel::Street);
  check(vp.current_lod_for("harbour_block") == 1, "glb: Street tier never draws LOD0");
  check(!vp.breadcrumbs().empty() && vp.breadcrumbs().back().current &&
            vp.breadcrumbs().back().level == AtlasZoomLevel::Street,
        "breadcrumbs: Street is the current crumb after set_detail_level(Street)");
  vp.set_detail_level(AtlasZoomLevel::Scene);
  check(!vp.breadcrumbs().empty() && vp.breadcrumbs().back().current &&
            vp.breadcrumbs().back().level == AtlasZoomLevel::Scene,
        "breadcrumbs: Scene is current again");

  const QImage with_glb = vp.grab().toImage();
  check(vp.last_frame_triangles() > 0, "glb: paint drew mesh triangles");
  check(vp.findChildren<QLabel*>().last()->text().contains(QStringLiteral("2 GLB")),
        "glb: HUD counts GLB buildings");

  // Same scene with no data root: all boxes, image differs.
  vp.set_data_root(tmp / "empty");
  check(vp.glb_building_count() == 0, "glb: empty data root -> all boxes");
  const QImage boxes_only = vp.grab().toImage();
  check(vp.last_frame_triangles() == 0, "glb: box-only paint draws no mesh triangles");
  check(image_diff(with_glb, boxes_only) > 0.5, "glb: GLB render differs from box render");

  // Override root wins for the id it has, data dir still serves the rest.
  vp.set_data_root(data);
  vp.set_models_override_root(over);
  check(vp.glb_building_count() == 2, "override: still two GLB sites");
  check(vp.site_models()[1].provenance == ab::ProvenanceKind::StagedPreview,
        "override: staged gallery_block shadows the data-dir file");
  check(vp.site_models()[0].provenance == ab::ProvenanceKind::NcInternalOnly,
        "override: harbour_block still from the data dir");

  // The staged gallery_block is still being written (header length past the end of the file):
  // it is boxed from its stats.json and reported, not swapped for the older data-dir model.
  {
    const auto staged = over / "test_region" / "gallery_block.glb";
    const auto size = std::filesystem::file_size(staged);
    std::filesystem::resize_file(staged, size / 2);
    write_text(over / "test_region" / "gallery_block.stats.json",
               R"({"footprint_metres":[26.0,19.0],"height_metres":9.0})");
    vp.set_models_override_root(over);
    const auto& g = vp.site_models()[1];
    check(g.unreadable && !g.mesh_ok && g.unreadable_file == staged,
          "half-written staged GLB: unreadable, the data-dir model is not used instead");
    check(vp.sites()[1].footprint_source == FootprintSource::Stats &&
              std::fabs(vp.sites()[1].footprint.east_m - 26.0) < 1e-9,
          "half-written staged GLB: box sized from its stats.json");
    check(vp.hud_text().contains(QStringLiteral("1 model unreadable (box)")),
          "half-written staged GLB: HUD reports it: " + vp.hud_text().toStdString());
    check(vp.glb_building_count() == 1, "half-written staged GLB: one GLB left");
    // Finished writing: the staged model is drawn again.
    check(ab::write_architectural_test_glb(staged, 0, &err, 0), "rewrite staged gallery");
    std::filesystem::remove(over / "test_region" / "gallery_block.stats.json");
    vp.set_models_override_root(over);
    check(vp.site_models()[1].mesh_ok && !vp.site_models()[1].unreadable &&
              vp.site_models()[1].provenance == ab::ProvenanceKind::StagedPreview,
          "staged GLB written in full: drawn from its mesh again");
  }

  // A site given without a footprint and without a model gets the kind footprint, turned.
  {
    AtlasSceneViewport kv;
    kv.resize(800, 500);
    kv.set_data_root(tmp / "empty");
    kv.set_models_override_root({});
    kv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    BuildingSite c = site("bare_citadel", "citadel", 0.5, 0.5);
    c.footprint = Footprint{};
    c.yaw_deg = 90.0;
    kv.set_sites({c});
    const Footprint k = footprint_for_kind("citadel");
    check(kv.sites()[0].footprint_source == FootprintSource::Kind &&
              std::fabs(kv.sites()[0].footprint.east_m - k.south_m) < 1e-9 &&
              std::fabs(kv.sites()[0].footprint.south_m - k.east_m) < 1e-9,
          "unset footprint, no model: kind table turned by the yaw");
  }

  // Walk eye: a root change that grows a footprint over the eye moves the eye out.
  {
    AtlasSceneViewport wv;
    wv.resize(800, 500);
    wv.set_data_root(tmp / "empty");
    wv.set_models_override_root({});
    wv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    wv.set_sites({site("harbour_block", "harbour_town", 0.5, 0.5)});
    wv.set_camera_mode(CameraMode::Walk);
    wv.mutable_camera().walk_pos = {0.0, wv.camera().eye_height, 0.0};  // inside the site
    wv.set_data_root(data);
    const Vec3 e = wv.camera().walk_pos;
    check(point_clear_of_sites(e.x, e.z, wv.sites()),
          "walk eye moved clear of the footprint after the model root changed");
  }

  // Unreadable GLB: a per-model stats.json sizes the box; a shared region stats.json does not.
  check(write_meshless_glb(reg / "broken_block" / "broken_block.glb"), "write meshless nested glb");
  write_text(reg / "broken_block" / "stats.json",
             R"({"footprint_metres":[31.0,17.0],"height_metres":12.0})");
  check(write_meshless_glb(reg / "flat_broken.glb"), "write meshless flat glb");
  write_text(reg / "stats.json", R"({"footprint_metres":[99.0,99.0],"height_metres":50.0})");
  {
    AtlasSceneViewport sv;
    sv.resize(800, 500);
    sv.set_data_root(data);
    sv.set_models_override_root({});
    sv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    sv.set_sites({site("broken_block", "salon", 0.5, 0.5),
                  site("flat_broken", "temple", 0.51, 0.5)});
    const auto& b = sv.sites()[0];
    check(!sv.site_models()[0].mesh_ok && b.footprint_source == FootprintSource::Stats,
          "stats: unreadable GLB uses its stats.json");
    check(std::fabs(b.footprint.east_m - 31.0) < 1e-9 && std::fabs(b.footprint.south_m - 17.0) < 1e-9 &&
              std::fabs(b.footprint.height_m - 12.0) < 1e-9,
          "stats: footprint 31 x 17 x 12 from footprint_metres / height_metres");
    check(sv.sites()[1].footprint_source == FootprintSource::Kind &&
              std::fabs(sv.sites()[1].footprint.east_m - footprint_for_kind("temple").east_m) < 1e-9,
          "stats: a shared region stats.json is not used for a flat model");
    check(sv.hud_text().contains(QStringLiteral("footprints 0 mesh · 1 stats · 1 kind")),
          "stats: HUD counts the stats footprint");
  }

  // Real footprints that overlap are reported, not hidden by shrinking.
  {
    AtlasSceneViewport ov;
    ov.resize(800, 500);
    ov.set_data_root(data);
    ov.set_models_override_root({});
    ov.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    ov.set_sites({site("harbour_block", "harbour_town", 0.5, 0.5),
                  site("gallery_block", "gallery", 0.5008, 0.5)});  // 6.4 m apart
    check(ov.glb_building_count() == 2, "overlap: both GLBs drawn");
    check(ov.overlaps().size() == 1 && ov.overlaps()[0].id_a == "harbour_block" &&
              ov.overlaps()[0].id_b == "gallery_block" && ov.overlaps()[0].overlap_m > 0.5,
          "overlap: the clashing pair is reported");
    std::string why_fill;
    const bool fills = drawn_fills_footprints(ov, &why_fill);
    check(fills, "overlap: both models still drawn 1:1 (not shrunk apart): " + why_fill);
    check(ov.hud_text().contains(QStringLiteral("1 overlap: harbour_block/gallery_block")),
          "overlap: HUD names the pair");
    const QImage shot = ov.grab().toImage();
    check(!shot.isNull() && ov.last_frame_triangles() > 0, "overlap: still renders the meshes");
  }

  // Entering frames the building at its real size.
  {
    AtlasSceneViewport fv;
    fv.resize(1280, 800);
    fv.set_data_root(data);
    fv.set_models_override_root({});
    fv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    fv.set_sites({site("harbour_block", "harbour_town", 0.5, 0.5)});
    check(fv.home_framing().framed_ids.size() == 1 &&
              fv.home_framing().framed_ids[0] == "harbour_block",
          "framing: building on the origin is framed");
    check(site_in_view(fv, fv.sites()[0]), "framing: whole footprint box in view");
    fv.mutable_camera().distance = 5.0;
    fv.reset_camera();
    check(std::fabs(fv.camera().distance - fv.home_framing().distance) < 1e-9,
          "framing: Reset returns to the framed view");
    // Model roots change after entering: the footprints change, and Reset must frame the new
    // ones (not the framing made on entering).
    fv.set_data_root(tmp / "empty");  // harbour_block becomes a 30 x 28 kind box
    const SceneFraming expect =
        frame_scene(fv.sites(), fv.surroundings(), fv.camera().fov_y_deg, 1280.0 / 800.0);
    check(fv.sites()[0].footprint_source == FootprintSource::Kind &&
              std::fabs(fv.home_framing().distance - expect.distance) < 1e-9 &&
              std::fabs(fv.home_framing().target_z - expect.target_z) < 1e-9,
          "framing: home framing follows a model-root change");
    fv.reset_camera();
    check(std::fabs(fv.camera().distance - expect.distance) < 1e-9 &&
              site_in_view(fv, fv.sites()[0]),
          "framing: Reset after a root change frames the current footprint");
  }

  // A caller's footprint is kept for a site without a model (set_sites).
  {
    AtlasSceneViewport iv;
    iv.resize(800, 500);
    iv.set_data_root(tmp / "empty");
    iv.set_models_override_root({});
    iv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    BuildingSite custom = site("no_model_yet", "salon", 0.5, 0.5);
    custom.footprint = {11.0, 7.0, 5.0};
    iv.set_sites({custom});
    check(iv.sites()[0].footprint.east_m == 11.0 && iv.sites()[0].footprint.south_m == 7.0 &&
              iv.sites()[0].footprint_source == FootprintSource::Kind,
          "set_sites keeps an injected footprint when there is no model");
  }

  // Walk link at a real-size building's world_uv: the eye must not start inside it.
  {
    AtlasSceneViewport wv;
    wv.resize(1280, 800);
    wv.set_data_root(tmp / "empty");
    wv.set_models_override_root({});
    wv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    BuildingSite citadel = site("sanctum_citadel", "citadel", 0.5, 0.5);
    citadel.footprint = {38.0, 42.01, 36.9};
    wv.set_sites({citadel});
    SceneLocationLink link;
    link.region_id = "test_region";
    link.u = 0.5;
    link.v = 0.5;
    link.camera_mode = CameraMode::Walk;
    link.yaw_deg = 0.0;
    link.pitch_deg = 5.0;
    wv.apply_deep_link(link, QStringLiteral("Test Region"));
    const Vec3 eye = wv.camera().eye_position();
    check(wv.camera_mode() == CameraMode::Walk && point_clear_of_sites(eye.x, eye.z, wv.sites()),
          "walk link without a position starts outside the 38 x 42 m citadel");
    // A link whose stored position is inside the building is moved out too; a clear one is kept.
    link.has_walk_pos = true;
    link.walk_x = 0.0;
    link.walk_z = 14.0;
    wv.apply_deep_link(link, QStringLiteral("Test Region"));
    const Vec3 eye2 = wv.camera().eye_position();
    check(point_clear_of_sites(eye2.x, eye2.z, wv.sites()), "walk link inside a footprint is moved out");
    link.walk_x = -30.0;
    link.walk_z = 40.0;
    wv.apply_deep_link(link, QStringLiteral("Test Region"));
    const Vec3 eye3 = wv.camera().eye_position();
    check(std::fabs(eye3.x + 30.0) < 1e-9 && std::fabs(eye3.z - 40.0) < 1e-9,
          "walk link with a clear position keeps it");
    SceneLocationLink round;
    check(parse_scene_deep_link(wv.current_deep_link().toStdString(), round) && round.has_walk_pos &&
              std::fabs(round.walk_x + 30.0) < 0.06 && std::fabs(round.walk_z - 40.0) < 0.06,
          "walk link round-trips the eye position");
    wv.reset_camera();
    wv.set_camera_mode(CameraMode::Orbit);
    check(point_clear_of_sites(wv.camera().walk_pos.x, wv.camera().walk_pos.z, wv.sites()),
          "Reset does not put the walker back on the fixed (0, 14) spot");
  }

  // Draw order: a lamp standing in front of a building is drawn over it, one behind it is not.
  {
    AtlasSceneViewport dv;
    dv.resize(800, 500);
    dv.set_data_root(tmp / "empty");
    dv.set_models_override_root({});
    dv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    // A 30 x 20 x 20 m box building 26 m north of the street corner (whose lamp is at x 4.1).
    BuildingSite wall = site("north_wall", "ruins", 0.5, 0.5 - 26.0 / kStreetMetersPerUv);
    wall.footprint = {30.0, 20.0, 20.0};
    dv.set_sites({wall});
    check(!dv.surroundings().empty() && dv.surroundings()[0].kind == SurroundingKind::Ground &&
              std::fabs(dv.surroundings()[0].z) < 1e-9,
          "draw order: street corner stays at the origin");
    const SurroundingPiece* lamp = nullptr;
    for (const auto& p : dv.surroundings()) {
      if (p.kind == SurroundingKind::Lamp) lamp = &p;
    }
    check(lamp != nullptr, "draw order: lamp present");
    if (lamp) {
      const Vec3 head{lamp->x, lamp->y + lamp->h + 0.11, lamp->z};
      auto head_pixel = [&](double yaw, double distance) {
        auto& cam = dv.mutable_camera();
        cam.mode = CameraMode::Orbit;
        cam.target = {lamp->x, 4.0, lamp->z};
        cam.yaw_deg = yaw;
        cam.pitch_deg = 6.0;
        cam.distance = distance;
        const QImage img = dv.grab().toImage();
        const ProjectedPoint pp = cam.project(head, dv.width(), dv.height());
        return img.pixelColor(static_cast<int>(std::lround(pp.x)), static_cast<int>(std::lround(pp.y)));
      };
      auto is_lamp = [](const QColor& c) {
        return c.red() > 170 && c.green() > 100 && c.green() < 200 && c.blue() < 110;
      };
      // yaw 0 = camera 12 m south of the lamp looking north: the building is behind the lamp
      // (the old order, every prop before every building, painted the wall over it).
      const QColor front = head_pixel(0.0, 12.0);
      check(is_lamp(front), "draw order: lamp in front of the building stays visible (got " +
                                front.name().toStdString() + ")");
      // yaw 180 = camera 45 m north of the lamp (north of the building) looking south: the
      // building stands between the eye and the lamp and hides it.
      const QColor behind = head_pixel(180.0, 45.0);
      check(!is_lamp(behind), "draw order: the building covers a lamp behind it (got " +
                                  behind.name().toStdString() + ")");
    }
  }

  // A Walk eye standing on the pad: the pad crosses the near plane and must be clipped, not
  // smeared into the sky (project() has no position for points behind the eye).
  {
    AtlasSceneViewport pv;
    pv.resize(800, 500);
    pv.set_data_root(tmp / "empty");
    pv.set_models_override_root({});
    pv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    pv.set_sites({});
    pv.set_camera_mode(CameraMode::Walk);
    auto& cam = pv.mutable_camera();
    cam.walk_pos = {0.0, cam.eye_height, 0.0};  // pad centre
    cam.yaw_deg = 0.0;
    cam.pitch_deg = 0.0;
    const QImage with_pad = pv.grab().toImage();
    pv.set_detail_level(AtlasZoomLevel::District);  // no surroundings at all
    const QImage no_pad = pv.grab().toImage();
    pv.set_detail_level(AtlasZoomLevel::Scene);
    int differing = 0;
    for (int y = 55; y < 200; y += 5) {  // above the horizon (y = 250), left of the HUD
      for (int x = 0; x < 9; ++x) {
        if (with_pad.pixelColor(x, y) != no_pad.pixelColor(x, y)) ++differing;
      }
    }
    check(differing == 0, "walk on the pad: nothing of the pad above the horizon (" +
                              std::to_string(differing) + " sky pixels differ)");
  }

  // The overlap list on the HUD fits the viewport width (it used to run off the right edge).
  {
    AtlasSceneViewport hv;
    hv.resize(960, 600);
    hv.set_data_root(tmp / "empty");
    hv.set_models_override_root({});
    hv.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
    BuildingSite a = site("academy_courtyard_long_name", "courtyard", 0.5, 0.5);
    BuildingSite b = site("academy_halls_long_name", "academy", 0.5 + 30.0 / kStreetMetersPerUv, 0.5);
    BuildingSite c = site("velvet_salon_long_name", "salon", 0.5, 0.5 + 24.0 / kStreetMetersPerUv);
    hv.set_sites({a, b, c});
    check(hv.overlaps().size() >= 2, "hud: test sites overlap");
    hv.grab();
    QLabel* hud = hv.findChildren<QLabel*>().last();
    const QFontMetrics fm(hud->font());
    const QStringList lines = hud->text().split(QLatin1Char('\n'));
    int widest = 0;
    for (const QString& l : lines) widest = std::max(widest, fm.horizontalAdvance(l));
    const QString overlap_line = lines.isEmpty() ? QString() : lines.last();
    check(lines.size() == 3 && overlap_line.contains(QStringLiteral("overlaps: ")),
          "hud: footprints and overlaps on their own line");
    check(widest + 18 <= hv.width() - 20,
          "hud: every line fits the 960 px viewport (widest " + std::to_string(widest) + " px)");
    check(overlap_line.contains(QStringLiteral(" m")) &&
              overlap_line.contains(QString::fromStdString(hv.overlaps()[0].id_a)),
          "hud: the first pair and its depth are visible: " + overlap_line.toStdString());
    check(hv.hud_text().contains(QString::fromStdString(describe_overlaps(hv.overlaps(), 99))),
          "hud: without a width limit every pair is listed");
  }

  std::filesystem::remove_all(tmp);
}

void add_region_dirs(const std::filesystem::path& root, std::vector<std::string>& regions) {
  std::error_code ec;
  if (root.empty() || !std::filesystem::is_directory(root, ec)) return;
  for (const auto& de : std::filesystem::directory_iterator(root, ec)) {
    const std::string name = de.path().filename().string();
    if (de.is_directory() && !name.empty() && name[0] != '_' &&
        std::find(regions.begin(), regions.end(), name) == regions.end()) {
      regions.push_back(name);
    }
  }
}

// RP_CAPTURE_SCREENSHOTS_DIR set: render every region that has models in the real data dir
// or in $RP_ATLAS_MODELS_DIR (both read-only). Per building: the default framing on entering
// at it (Scene and Street level), a close orbit, an eye-level view past the street lamp
// toward the building, a Walk link at its world_uv, and an entry 90 m south of it; then
// every region loaded together. These are real checks on the live models (they fail the
// run), not only prints: in view, props clear, drawn 1:1 inside the footprint, Walk eye
// outside every footprint, no overlaps across all regions.
void capture_real_data(const QString& dir) {
  const auto repo = std::filesystem::path(__FILE__).parent_path() / "../../../../..";
  const auto wm = repo / "game" / "data" / "world_map" / "world_map.json";
  const auto data = ab::resolve_default_data_root();
  const auto override_root = ab::resolve_models_override_root();
  std::vector<std::string> regions;
  add_region_dirs(data / "atlas" / "models", regions);
  add_region_dirs(override_root, regions);
  if (regions.empty()) {
    std::cout << "capture: no model folders, skipped\n";
    return;
  }
  std::sort(regions.begin(), regions.end());
  QDir().mkpath(dir);
  std::cout << "capture: override root " << (override_root.empty() ? "(none)" : override_root.string())
            << "\n";
  auto describe_sites = [](const AtlasSceneViewport& vp) {
    for (std::size_t i = 0; i < vp.sites().size(); ++i) {
      const auto& s = vp.sites()[i];
      const auto& sm = vp.site_models()[i];
      std::cout << "capture:   " << s.region_id << "/" << s.id << " at (" << s.east_m << ", "
                << s.south_m << ") footprint " << s.footprint.east_m << " x " << s.footprint.south_m
                << " x " << s.footprint.height_m << " from " << footprint_source_id(s.footprint_source)
                << (sm.mesh_ok ? " glb " + ab::provenance_label(sm.provenance) : std::string(" box"))
                << " scale=" << sm.fit.scale << " ground_y=" << sm.fit.floor_y << "\n";
    }
  };
  auto make_viewport = [&](AtlasSceneViewport& vp, int w, int h) {
    vp.resize(w, h);
    vp.set_world_map_path(wm);
    vp.set_data_root(data);
    vp.set_models_override_root(override_root);
  };
  for (const auto& region : regions) {
    std::vector<BuildingSite> sites;
    if (!load_world_map_sites(wm, region, sites) || sites.empty()) {
      std::cout << "capture: " << region << " has no world_map sites, skipped\n";
      continue;
    }
    for (const auto& anchor : sites) {
      if (!anchor.has_world_uv) continue;
      AtlasSceneViewport vp;
      make_viewport(vp, 1280, 800);
      vp.enter_location(QString::fromStdString(region), QString::fromStdString(region),
                        anchor.world_u, anchor.world_v, 7.5);
      const QString base = dir + QLatin1Char('/') + QString::fromStdString(region) +
                           QLatin1Char('_') + QString::fromStdString(anchor.id);
      const std::string tag = region + "/" + anchor.id;
      QElapsedTimer paint_timer;
      paint_timer.start();
      vp.grab().save(base + QStringLiteral("_scene.png"));
      const qint64 paint_ms = paint_timer.elapsed();
      std::cout << "capture: " << region << " @ " << anchor.id << " sites=" << vp.placed_building_count()
                << " glb=" << vp.glb_building_count() << " tris=" << vp.last_frame_triangles()
                << " paint_ms=" << paint_ms << " frame d=" << vp.home_framing().distance
                << " props=" << vp.surroundings().size() << "\n";
      std::cout << "capture:   HUD: " << vp.hud_text().toStdString() << "\n";
      if (&anchor == &sites.front()) describe_sites(vp);
      const BuildingSite* self = nullptr;
      std::size_t self_i = 0;
      for (std::size_t i = 0; i < vp.sites().size(); ++i) {
        if (vp.sites()[i].id == anchor.id) {
          self = &vp.sites()[i];
          self_i = i;
        }
      }
      const bool in_view = self && site_in_view(vp, *self);
      std::cout << "capture:   " << anchor.id << " fully in view: " << (in_view ? "yes" : "NO") << "\n";
      check(in_view, "capture " + tag + ": building fully in view on entering");
      std::string why;
      const bool clear = viewport_props_clear(vp, &why);
      std::cout << "capture:   props clear of footprints: " << (clear ? "yes" : "NO " + why) << "\n";
      check(clear, "capture " + tag + ": props clear of footprints " + why);
      std::string why_fill;
      const bool fills = drawn_fills_footprints(vp, &why_fill);
      check(fills, "capture " + tag + ": drawn 1:1 inside the footprint " + why_fill);
      check(vp.overlaps().empty(), "capture " + tag + ": no overlaps in the region");
      vp.set_detail_level(AtlasZoomLevel::Street);
      vp.grab().save(base + QStringLiteral("_street.png"));
      vp.set_detail_level(AtlasZoomLevel::Scene);
      if (!self) continue;
      const auto& sm = vp.site_models()[self_i];
      const double height = sm.mesh_ok ? sm.fit.height_m : self->footprint.height_m;
      const double radius = sm.mesh_ok ? sm.fit.radius_m : 0.5 * std::hypot(self->footprint.east_m,
                                                                            self->footprint.south_m);
      auto& cam = vp.mutable_camera();
      // Close orbit, eye level-ish, on the anchor building.
      cam.target = {self->east_m, height * 0.45, self->south_m};
      cam.distance = std::max(9.0, radius * 2.2);
      cam.yaw_deg = 28.0;
      cam.pitch_deg = 14.0;
      vp.grab().save(base + QStringLiteral("_close.png"));
      std::cout << "capture:   close lod=" << vp.current_lod_for(self->id)
                << " tris=" << vp.last_frame_triangles() << " h=" << height << " r=" << radius << "\n";
      // Eye level past the street lamp toward the building: the lamp must stay in front.
      for (const auto& p : vp.surroundings()) {
        if (p.kind != SurroundingKind::Lamp) continue;
        const double dx = self->east_m - p.x;
        const double dz = self->south_m - p.z;
        cam.target = {p.x, 3.0, p.z};
        cam.yaw_deg = std::atan2(dx, -dz) * 180.0 / 3.141592653589793;
        cam.pitch_deg = 6.0;
        cam.distance = 16.0;
        vp.grab().save(base + QStringLiteral("_lamp_low.png"));
      }
      // Walk link at the building's world_uv (no stored position): the eye must start
      // outside every footprint, looking toward the building.
      {
        AtlasSceneViewport wv;
        make_viewport(wv, 1280, 800);
        SceneLocationLink link;
        link.region_id = region;
        link.u = anchor.world_u;
        link.v = anchor.world_v;
        link.camera_mode = CameraMode::Walk;
        link.pitch_deg = 4.0;
        wv.apply_deep_link(link, QString::fromStdString(region));
        const Vec3 eye = wv.camera().eye_position();
        wv.mutable_camera().yaw_deg = std::atan2(-eye.x, eye.z) * 180.0 / 3.141592653589793;
        wv.grab().save(base + QStringLiteral("_walk_link.png"));
        const bool eye_clear = point_clear_of_sites(eye.x, eye.z, wv.sites());
        std::cout << "capture:   walk link eye (" << eye.x << ", " << eye.z << ") clear: "
                  << (eye_clear ? "yes" : "NO") << "\n";
        check(eye_clear, "capture " + tag + ": Walk link eye outside every footprint");
      }
      // Entering 90 m south of the building (the map's view-centre uv, not the world_uv).
      {
        AtlasSceneViewport fv;
        make_viewport(fv, 1280, 800);
        fv.enter_location(QString::fromStdString(region), QString::fromStdString(region),
                          anchor.world_u, anchor.world_v + 90.0 / kStreetMetersPerUv, 7.5);
        fv.grab().save(base + QStringLiteral("_entry90s.png"));
        const SceneFraming& f = fv.home_framing();
        bool whole = true;
        for (const auto& s : fv.sites()) {
          if (std::find(f.framed_ids.begin(), f.framed_ids.end(), s.id) != f.framed_ids.end()) {
            whole = whole && site_in_view(fv, s);
          }
        }
        std::cout << "capture:   entry 90 m south: framed " << f.framed_ids.size() << " building(s)"
                  << (f.framed_pad ? " + pad" : "") << " d=" << f.distance
                  << " whole: " << (whole ? "yes" : "NO") << "\n";
        check(whole, "capture " + tag + ": entry 90 m south frames its buildings whole");
      }
    }
  }

  // Overlap HUD at 960 px: the iron conservatory's three models pushed together on purpose,
  // by 60% of their real half-widths, so they overlap whatever size the models on disk are.
  {
    std::vector<BuildingSite> iron;
    if (load_world_map_sites(wm, "iron_conservatory", iron) && iron.size() >= 3) {
      iron.resize(3);
      AtlasSceneViewport hv;
      make_viewport(hv, 960, 600);
      hv.enter_location(QStringLiteral("iron_conservatory"), QStringLiteral("Iron Conservatory"),
                        iron[0].world_u, iron[0].world_v, 7.5);
      Footprint fp[3];
      for (int k = 0; k < 3; ++k) {
        for (const auto& s : hv.sites()) {
          if (s.id == iron[k].id) fp[k] = s.footprint;
        }
      }
      check(fp[0].is_set() && fp[1].is_set() && fp[2].is_set(),
            "capture: iron conservatory footprints resolved");
      const double du[3] = {0.0, 0.3 * (fp[0].east_m + fp[1].east_m), 0.0};
      const double dv[3] = {0.0, 0.0, 0.3 * (fp[0].south_m + fp[2].south_m)};
      for (int k = 0; k < 3; ++k) {
        iron[k].world_u = iron[0].world_u + du[k] / kStreetMetersPerUv;
        iron[k].world_v = iron[0].world_v + dv[k] / kStreetMetersPerUv;
        iron[k].footprint = Footprint{};  // unset: the model (or kind table) sizes it
      }
      hv.set_sites(iron);
      const QString hud = hv.findChildren<QLabel*>().last()->text();
      hv.grab().save(dir + QStringLiteral("/hud_overlap_960.png"));
      std::cout << "capture: forced overlap HUD (960 px): " << hud.toStdString() << "\n";
      check(hv.overlaps().size() >= 2, "capture: forced overlap is reported (" +
                                           describe_overlaps(hv.overlaps(), 9) + ")");
      for (const auto& s : hv.sites()) {
        for (int k = 0; k < 3; ++k) {
          if (s.id == iron[k].id) {
            check(std::fabs(s.footprint.east_m - fp[k].east_m) < 1e-6,
                  "capture: forced overlap keeps " + s.id + " at full size");
          }
        }
      }
      const QStringList lines = hud.split(QLatin1Char('\n'));
      const QFontMetrics fm(hv.findChildren<QLabel*>().last()->font());
      check(hud.contains(QStringLiteral("overlaps")) && !lines.isEmpty() &&
                fm.horizontalAdvance(lines.last()) <= 960 - 44,
            "capture: forced overlap line is on the HUD and fits 960 px: " +
                lines.last().toStdString());
    }
  }

  // Every region together: real-model footprints, cross-region overlaps.
  std::vector<BuildingSite> all;
  if (load_world_map_sites(wm, "", all) && !all.empty()) {
    AtlasSceneViewport vp;
    make_viewport(vp, 1280, 800);
    vp.enter_location(QString::fromStdString(all.front().region_id),
                      QString::fromStdString(all.front().region_id), 0.5, 0.5, 7.5);
    vp.set_sites(all);
    const auto n = count_footprint_sources(vp.sites());
    std::cout << "capture: all regions together: " << vp.placed_building_count() << " sites, "
              << describe_footprint_sources(n) << ", glb=" << vp.glb_building_count()
              << ", overlaps: "
              << (vp.overlaps().empty() ? std::string("none")
                                        : describe_overlaps(vp.overlaps(), vp.overlaps().size()))
              << "\n";
    check(vp.overlaps().empty(), "capture: no overlaps across all regions with the live models (" +
                                     describe_overlaps(vp.overlaps(), vp.overlaps().size()) + ")");
    std::string why_fill;
    const bool fills = drawn_fills_footprints(vp, &why_fill);
    check(fills, "capture: every live model drawn 1:1 inside its footprint " + why_fill);
    double min_sep = 1e9;
    std::string pair;
    for (std::size_t i = 0; i < vp.sites().size(); ++i) {
      for (std::size_t j = i + 1; j < vp.sites().size(); ++j) {
        const double sep = aabb_separation(site_aabb(vp.sites()[i]), site_aabb(vp.sites()[j]));
        if (sep < min_sep) {
          min_sep = sep;
          pair = vp.sites()[i].id + "/" + vp.sites()[j].id;
        }
      }
    }
    std::cout << "capture: closest real-footprint pair " << pair << " gap " << min_sep << " m\n";
    describe_sites(vp);
  }
}

QPushButton* button_with_tip(QWidget* root, const QString& tip) {
  for (QPushButton* button : root->findChildren<QPushButton*>()) {
    if (button->toolTip() == tip) return button;
  }
  return nullptr;
}

void send_mouse(QWidget* widget, QEvent::Type type, const QPointF& pos, Qt::MouseButton button,
                Qt::MouseButtons buttons) {
  QMouseEvent event(type, pos, pos, button, buttons, Qt::NoModifier);
  QApplication::sendEvent(widget, &event);
}

void send_click(QWidget* widget, const QPointF& pos) {
  send_mouse(widget, QEvent::MouseButtonPress, pos, Qt::LeftButton, Qt::LeftButton);
  send_mouse(widget, QEvent::MouseButtonRelease, pos, Qt::LeftButton, Qt::NoButton);
}

// Mean absolute channel difference inside a rectangle (0..255).
double patch_diff(const QImage& a, const QImage& b, int x0, int y0, int x1, int y1) {
  if (a.size() != b.size() || a.isNull()) return 0.0;
  x0 = std::clamp(x0, 0, a.width());
  x1 = std::clamp(x1, 0, a.width());
  y0 = std::clamp(y0, 0, a.height());
  y1 = std::clamp(y1, 0, a.height());
  double sum = 0.0;
  int n = 0;
  for (int y = y0; y < y1; ++y) {
    for (int x = x0; x < x1; ++x) {
      const QColor ca = a.pixelColor(x, y);
      const QColor cb = b.pixelColor(x, y);
      sum += std::abs(ca.red() - cb.red()) + std::abs(ca.green() - cb.green()) +
             std::abs(ca.blue() - cb.blue());
      ++n;
    }
  }
  return n ? sum / (3.0 * n) : 0.0;
}

const BuildingSite* find_site(const AtlasSceneViewport& vp, const std::string& id) {
  for (const auto& site : vp.sites()) {
    if (site.id == id) return &site;
  }
  return nullptr;
}

// Screen point on a placed building's volume. Empty when it does not project into the view.
QPointF site_screen_point(const AtlasSceneViewport& vp, const std::string& id) {
  const BuildingSite* site = find_site(vp, id);
  if (!site || !site->placed) return {};
  const ProjectedPoint projected = vp.camera().project(
      {site->east_m, std::max(1.0, site->footprint.height_m) * 0.45, site->south_m}, vp.width(),
      vp.height());
  if (!projected.visible || projected.x < 0.0 || projected.y < 0.0 || projected.x >= vp.width() ||
      projected.y >= vp.height()) {
    return {};
  }
  return {projected.x, projected.y};
}

// Hover, click-to-pick, focus cycling, collapsible HUD, compass pill, velvet chrome,
// and Copy Link feedback. Uses its own viewport so the checks above stay put.
void test_scene_chrome() {
  const auto tmp = std::filesystem::temp_directory_path() /
                   ("rp_scene_chrome_" + std::to_string(QCoreApplication::applicationPid()));
  std::filesystem::remove_all(tmp);

  AtlasSceneViewport vp;
  vp.resize(960, 600);
  vp.set_data_root(tmp / "empty");
  vp.set_models_override_root({});
  vp.set_world_map_path(tmp / "missing-world-map.json");
  vp.enter_location("chrome_ward", "Chrome Ward", 0.5, 0.5, 7.5);

  QPushButton* focus_prev = button_with_tip(&vp, QStringLiteral("Previous building ([)"));
  QPushButton* focus_btn =
      button_with_tip(&vp, QStringLiteral("Focus selected or next building ([ / ])"));
  QPushButton* focus_next = button_with_tip(&vp, QStringLiteral("Next building (])"));
  QPushButton* hud_btn = button_with_tip(&vp, QStringLiteral("Toggle technical HUD (I)"));
  QPushButton* link_btn = button_with_tip(&vp, QStringLiteral("Copy scene deep-link URI"));
  check(focus_prev && focus_btn && focus_next && hud_btn && link_btn,
        "focus, HUD, and Copy Link controls exist");
  QFrame* bar = vp.findChild<QFrame*>();
  QLabel* hud = vp.findChildren<QLabel*>().isEmpty() ? nullptr : vp.findChildren<QLabel*>().last();
  if (!focus_prev || !focus_btn || !focus_next || !hud_btn || !link_btn || !bar || !hud) {
    std::filesystem::remove_all(tmp);
    return;
  }
  check(focus_prev->isHidden() && focus_btn->isHidden() && focus_next->isHidden(),
        "focus controls stay hidden until a building is placed");

  check(bar->styleSheet().contains(QStringLiteral("rgba(24, 17, 13, 224)")) &&
            bar->styleSheet().contains(QStringLiteral("#4e3729")) &&
            bar->styleSheet().contains(QStringLiteral("#241914")),
        "top bar uses the velvet overlay style");
  check(hud->styleSheet().contains(QStringLiteral("rgba(24, 17, 13, 212)")) &&
            hud->styleSheet().contains(QStringLiteral("#f0e2d0")) &&
            hud->styleSheet().contains(QStringLiteral("monospace")),
        "HUD label uses the velvet overlay style");
  check(vp.is_hud_visible() && !hud->isHidden(), "HUD starts expanded");
  check(hud_btn->styleSheet().contains(QStringLiteral("#e5b254")),
        "HUD toggle uses the velvet active pill while the HUD is shown");

  // Compass pill is painted under the bar, top-right. Yaw changes the heading and the
  // needle; the open sky on the left does not.
  vp.mutable_camera().yaw_deg = 0.0;
  vp.mutable_camera().pitch_deg = 18.0;
  const QImage compass_north = vp.grab().toImage();
  vp.mutable_camera().yaw_deg = 90.0;
  const QImage compass_east = vp.grab().toImage();
  const int compass_y0 = bar->geometry().bottom() + 8;
  const int compass_y1 = compass_y0 + 28;
  const double compass_delta =
      patch_diff(compass_north, compass_east, vp.width() - 160, compass_y0, vp.width() - 12, compass_y1);
  const double sky_delta = patch_diff(compass_north, compass_east, 16, compass_y0, 120, compass_y1);
  check(compass_delta > 2.0,
        "compass pill repaints with the heading (" + std::to_string(compass_delta) + ")");
  check(sky_delta < 1.0, "sky beside the compass stays put when only yaw changes (" +
                             std::to_string(sky_delta) + ")");

  auto make_site = [](const char* id, const char* title, const char* kind, double u, double v,
                      bool placed_uv, Footprint footprint) {
    BuildingSite site;
    site.id = id;
    site.title = title;
    site.kind = kind;
    site.has_world_uv = placed_uv;
    site.world_u = u;
    site.world_v = v;
    site.footprint = footprint;
    return site;
  };
  const BuildingSite east_site =
      make_site("east_hall", "East Hall", "salon", 0.5, 0.5, true, Footprint{16.0, 14.0, 12.0});
  const BuildingSite ghost_site =
      make_site("ghost_hall", "Ghost Hall", "ruins", 0.5, 0.5, false, Footprint{10.0, 10.0, 8.0});
  const BuildingSite west_site = make_site("west_hall", "West Hall", "temple",
                                           0.5 + 70.0 / kStreetMetersPerUv, 0.5, true,
                                           Footprint{18.0, 16.0, 14.0});
  vp.set_sites({east_site, ghost_site, west_site});
  check(vp.placed_building_count() == 2 && find_site(vp, "ghost_hall") &&
            !find_site(vp, "ghost_hall")->placed,
        "chrome: two placed halls, the site without world_uv stays unplaced");
  check(!focus_prev->isHidden() && !focus_btn->isHidden() && !focus_next->isHidden() &&
            focus_btn->text() == QStringLiteral("Focus"),
        "focus controls appear, with no selection yet");
  vp.grab();

  const QPointF east_pt = site_screen_point(vp, "east_hall");
  check(!east_pt.isNull(), "east hall projects into the framed view");
  send_mouse(&vp, QEvent::MouseMove, east_pt, Qt::NoButton, Qt::NoButton);
  check(vp.hovered_site_id() == QStringLiteral("east_hall"), "hover picks the building under the cursor");
  check(vp.cursor().shape() == Qt::PointingHandCursor, "hover over a building uses the pointing-hand cursor");

  QStringList picks;
  QObject::connect(&vp, &AtlasSceneViewport::building_selected,
                   [&](const QString& id) { picks.push_back(id); });
  send_click(&vp, east_pt);
  check(vp.selected_site_id() == QStringLiteral("east_hall") &&
            vp.hovered_site_id() == QStringLiteral("east_hall"),
        "click selects the hovered building");
  check(!picks.isEmpty() && picks.back() == QStringLiteral("east_hall"),
        "click emits building_selected");
  check(focus_btn->text() == QStringLiteral("Focus: East Hall") &&
            focus_btn->styleSheet().contains(QStringLiteral("#e5b254")),
        "focus pill names the selection in the velvet active style");

  bool cleared = false;
  const QList<QPointF> empty_spots = {
      QPointF(28.0, bar->geometry().bottom() + 36.0),
      QPointF(vp.width() * 0.5, bar->geometry().bottom() + 16.0),
      QPointF(28.0, vp.height() * 0.72),
      QPointF(vp.width() - 28.0, vp.height() - 28.0),
  };
  for (const QPointF& spot : empty_spots) {
    if (bar->geometry().contains(spot.toPoint()) || hud->geometry().contains(spot.toPoint())) continue;
    send_mouse(&vp, QEvent::MouseMove, spot, Qt::NoButton, Qt::NoButton);
    if (!vp.hovered_site_id().isEmpty()) continue;
    send_click(&vp, spot);
    cleared = vp.selected_site_id().isEmpty() && !picks.isEmpty() && picks.back().isEmpty();
    break;
  }
  check(cleared, "clicking empty ground clears the building selection");
  check(vp.cursor().shape() == Qt::ArrowCursor, "the cursor returns to an arrow off a building");

  send_mouse(&vp, QEvent::MouseButtonDblClick, east_pt, Qt::LeftButton, Qt::LeftButton);
  check(vp.selected_site_id() == QStringLiteral("east_hall") && vp.camera_mode() == CameraMode::Orbit,
        "double-click focuses the picked building in Orbit");
  {
    const BuildingSite* east = find_site(vp, "east_hall");
    if (!east) {
      check(false, "double-click frames the picked building");
    } else {
      const double aspect = static_cast<double>(vp.width()) / static_cast<double>(vp.height());
      const SceneFraming framed =
          frame_site(*east, vp.camera().fov_y_deg, aspect, vp.camera().yaw_deg);
      check(std::fabs(vp.camera().target.x - east->east_m) < 1e-6 &&
                std::fabs(vp.camera().target.z - east->south_m) < 1e-6 &&
                std::fabs(vp.camera().distance - framed.distance) < 1e-6,
            "double-click frames the picked building");
    }
  }
  check(!vp.focus_site("ghost_hall") && vp.selected_site_id() == QStringLiteral("east_hall"),
        "focus_site refuses a site that is not placed");

  vp.set_camera_mode(CameraMode::Walk);
  int mode_events = 0;
  const QMetaObject::Connection mode_conn = QObject::connect(
      &vp, &AtlasSceneViewport::camera_mode_changed, [&](int) { ++mode_events; });
  check(vp.camera_mode() == CameraMode::Walk && vp.focus_site("east_hall"),
        "focus_site from Walk targets the placed hall");
  check(vp.camera_mode() == CameraMode::Orbit && mode_events == 1,
        "focus_site returns the camera to Orbit");
  QObject::disconnect(mode_conn);

  QKeyEvent next_key(QEvent::KeyPress, Qt::Key_BracketRight, Qt::NoModifier);
  QApplication::sendEvent(&vp, &next_key);
  check(vp.selected_site_id() == QStringLiteral("west_hall"),
        "] cycles to the next placed building and skips the unplaced one");
  {
    const BuildingSite* west = find_site(vp, "west_hall");
    check(west && std::fabs(vp.camera().target.x - west->east_m) < 1e-6 &&
              std::fabs(vp.camera().target.z - west->south_m) < 1e-6,
          "] frames the cycled building");
  }
  vp.grab();
  const QPointF west_pt = site_screen_point(vp, "west_hall");
  check(!west_pt.isNull(), "the focused west hall projects into the view");
  if (!west_pt.isNull()) {
    send_mouse(&vp, QEvent::MouseMove, west_pt, Qt::NoButton, Qt::NoButton);
    check(vp.hovered_site_id() == QStringLiteral("west_hall"), "hover picks the focused building");
  }
  QKeyEvent prev_key(QEvent::KeyPress, Qt::Key_BracketLeft, Qt::NoModifier);
  QApplication::sendEvent(&vp, &prev_key);
  check(vp.selected_site_id() == QStringLiteral("east_hall"), "[ cycles back to the previous building");

  focus_next->click();
  check(vp.selected_site_id() == QStringLiteral("west_hall"), "Next building button cycles forward");
  focus_prev->click();
  check(vp.selected_site_id() == QStringLiteral("east_hall"), "Previous building button cycles back");

  const double framed_distance = vp.camera().distance;
  vp.mutable_camera().distance = 6.0;
  focus_btn->click();
  check(std::fabs(vp.camera().distance - framed_distance) < 1e-6 &&
            vp.selected_site_id() == QStringLiteral("east_hall"),
        "Focus button reframes the selected building");

  hud_btn->click();
  check(!vp.is_hud_visible() && hud->isHidden(), "HUD button collapses the technical HUD");
  check(hud_btn->styleSheet().contains(QStringLiteral("#1c1410")),
        "collapsed HUD toggle uses the muted velvet style");
  QKeyEvent hud_key(QEvent::KeyPress, Qt::Key_I, Qt::NoModifier);
  QApplication::sendEvent(&vp, &hud_key);
  check(vp.is_hud_visible() && !hud->isHidden() &&
            hud_btn->styleSheet().contains(QStringLiteral("#e5b254")),
        "I expands the HUD and restores the active velvet pill");
  vp.set_hud_visible(false);
  check(!vp.is_hud_visible() && hud->isHidden(), "set_hud_visible(false) collapses the HUD");
  vp.set_hud_visible(true);
  check(vp.is_hud_visible() && !hud->isHidden(), "set_hud_visible(true) expands the HUD");

  QString copied_uri;
  QObject::connect(&vp, &AtlasSceneViewport::deep_link_copied,
                   [&](const QString& uri) { copied_uri = uri; });
  QClipboard* clipboard = QApplication::clipboard();
  const QString saved_clipboard = clipboard ? clipboard->text() : QString();
  const QString expect_uri = vp.current_deep_link();
  link_btn->click();
  check(link_btn->text() == QStringLiteral("Copied!") &&
            link_btn->styleSheet().contains(QStringLiteral("#e5b254")),
        "Copy Link shows Copied! in the velvet active pill");
  check(copied_uri == expect_uri, "Copy Link emits the current deep link");
  check(clipboard && clipboard->text() == expect_uri, "Copy Link writes the deep link to the clipboard");
  QEventLoop feedback_loop;
  QTimer::singleShot(1700, &feedback_loop, &QEventLoop::quit);
  feedback_loop.exec();
  check(link_btn->text() == QStringLiteral("Copy Link") && link_btn->styleSheet().isEmpty(),
        "Copy Link feedback clears back to the resting label");
  if (clipboard) clipboard->setText(saved_clipboard);

  std::filesystem::remove_all(tmp);
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated;
  QApplication app(argc, argv);

  // Deterministic GLB checks use their own temp data root; the viewports below must not
  // pick up the developer's real models either.
  test_glb_buildings();
  const char* capture_dir = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
  if (capture_dir && capture_dir[0]) capture_real_data(QString::fromUtf8(capture_dir));

  // 1. Empty placeholder scene viewport: render, breadcrumbs, camera mode, keyboard, deep-link.
  AtlasSceneViewport viewport;
  viewport.resize(960, 600);
  viewport.set_data_root(std::filesystem::temp_directory_path() / "rp_scene_no_models");
  viewport.set_models_override_root({});

  std::vector<AtlasZoomLevel> lod_events;
  viewport.set_lod_hook([&](AtlasZoomLevel lvl, const LodDescriptor&, double) {
    lod_events.push_back(lvl);
  });

  viewport.enter_location("high_city", "High City", 0.52, 0.41, 7.5, "Harbour Ward");
  check(viewport.breadcrumbs().size() == 5, "viewport builds 5 breadcrumbs");
  check(!lod_events.empty() && lod_events.back() == AtlasZoomLevel::Scene,
        "viewport fires Scene LOD hook");
  check(!viewport.surroundings().empty(), "scene always has surroundings");
  check(!viewport.findChild<QLabel*>() ||
            !viewport.findChildren<QLabel*>().last()->text().contains(QStringLiteral("Empty Placeholder")),
        "HUD no longer says Empty Placeholder");

  BuildingSite harbour;
  harbour.id = "island_harbour_town";
  harbour.title = "Island Harbour Town";
  harbour.kind = "harbour_town";
  harbour.has_world_uv = true;
  harbour.world_u = 0.885;
  harbour.world_v = 0.381;
  harbour.footprint = footprint_for_kind("harbour_town");
  BuildingSite temple;
  temple.id = "hydrangea_temple";
  temple.title = "Hydrangea Temple";
  temple.kind = "temple";
  temple.has_world_uv = true;
  temple.world_u = 0.879;
  temple.world_v = 0.346;
  temple.footprint = footprint_for_kind("temple");
  viewport.enter_location("eastern_island_offshoot", "Island offshoot of the eastern empire",
                          0.885, 0.381, 7.5, "Harbour");
  viewport.set_sites({harbour, temple});
  check(viewport.placed_building_count() == 2, "injected harbour + temple place");
  check(find_overlaps(viewport.sites()).empty(), "injected pair does not overlap");

  // Offscreen paint succeeds and produces non-blank sky/ground image with buildings.
  const QPixmap snap = viewport.grab();
  check(!snap.isNull() && snap.width() == 960 && snap.height() == 600,
        "street scene renders offscreen");
  const QImage img = snap.toImage();
  check(img.pixelColor(480, 100) != img.pixelColor(480, 520),
        "sky and ground plane have distinct colours");

  // Box-fallback captures only when asked (ctest no longer writes into $HOME).
  auto capture = [&](const QString& name) {
    const char* dir_env = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
    if (!dir_env || !dir_env[0]) {
      viewport.grab();
      return;
    }
    const QString dir = QString::fromUtf8(dir_env) + QStringLiteral("/box_fallback");
    QDir().mkpath(dir);
    viewport.grab().save(dir + QLatin1Char('/') + name);
  };
  capture(QStringLiteral("eastern_island_offshoot_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("eastern_island_offshoot_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  BuildingSite court;
  court.id = "academy_courtyard";
  court.title = "Academy Courtyard";
  court.kind = "courtyard";
  court.has_world_uv = true;
  court.world_u = 0.581;
  court.world_v = 0.254;
  court.footprint = footprint_for_kind("courtyard");
  viewport.enter_location("iron_conservatory", "The Iron Conservatory", 0.581, 0.254, 7.5);
  viewport.set_sites({court});
  capture(QStringLiteral("iron_conservatory_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("iron_conservatory_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  BuildingSite hall;
  hall.id = "gallery_hall";
  hall.title = "Gallery Hall";
  hall.kind = "gallery";
  hall.has_world_uv = true;
  hall.world_u = 0.589;
  hall.world_v = 0.278;
  hall.footprint = footprint_for_kind("gallery");
  viewport.enter_location("quicksilver_gallery", "Quicksilver Gallery", 0.589, 0.278, 7.5);
  viewport.set_sites({hall});
  capture(QStringLiteral("quicksilver_gallery_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("quicksilver_gallery_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  viewport.enter_location("high_city", "High City", 0.52, 0.41, 7.5, "Harbour Ward");
  viewport.set_sites({harbour, temple});

  // Toggle Walk / Orbit via Tab key.
  check(viewport.camera_mode() == CameraMode::Orbit, "starts in Orbit mode");
  QKeyEvent tab_ev(QEvent::KeyPress, Qt::Key_Tab, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &tab_ev);
  check(viewport.camera_mode() == CameraMode::Walk, "Tab toggles to Walk mode");

  // Walk forward via W key.
  const Vec3 before_w = viewport.camera().eye_position();
  QKeyEvent w_ev(QEvent::KeyPress, Qt::Key_W, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &w_ev);
  const Vec3 after_w = viewport.camera().eye_position();
  check(std::hypot(after_w.x - before_w.x, after_w.z - before_w.z) > 0.5,
        "W key moves camera in Walk mode");

  // Deep-link round-trip from live viewport.
  const QString uri = viewport.current_deep_link();
  SceneLocationLink parsed;
  check(parse_scene_deep_link(uri.toStdString(), parsed) &&
            parsed.region_id == "high_city" && parsed.camera_mode == CameraMode::Walk,
        "viewport deep-link parses back cleanly");

  // Esc steps back out to map.
  double exited_zoom = -1.0;
  QObject::connect(&viewport, &AtlasSceneViewport::exit_to_map_requested,
                   [&](double z) { exited_zoom = z; });
  QKeyEvent esc_ev(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &esc_ev);
  check(exited_zoom > 4.0 && exited_zoom < 7.0, "Esc exits placeholder scene back to Street zoom");

  // Clicking World breadcrumb emits breadcrumb_clicked + exit_to_map_requested(1.0).
  int crumb_level = -1;
  QObject::connect(&viewport, &AtlasSceneViewport::breadcrumb_clicked,
                   [&](int lvl, double) { crumb_level = lvl; });
  for (QPushButton* btn : viewport.findChildren<QPushButton*>()) {
    if (btn->text() == QStringLiteral("World")) {
      btn->click();
      break;
    }
  }
  check(crumb_level == static_cast<int>(AtlasZoomLevel::World) && std::fabs(exited_zoom - 1.0) < 0.05,
        "World breadcrumb exits to World zoom");

#ifdef RP_SCENE_TEST_HAS_MAP
  // 2. Map continuous zoom thresholds -> LOD hook -> enter_scene_requested.
  rp::dashboard::atlas::AtlasMapWidget map;
  map.resize(800, 600);
  map.set_animations_enabled(false);  // deterministic immediate wheel stepping

  std::vector<AtlasZoomLevel> map_lod_levels;
  map.set_lod_hook([&](AtlasZoomLevel lvl, const LodDescriptor&, double) {
    map_lod_levels.push_back(lvl);
  });

  bool entered_scene = false;
  double scene_zoom = 0.0;
  QObject::connect(&map, &rp::dashboard::atlas::AtlasMapWidget::enter_scene_requested,
                   [&](const QString&, double, double, double z) {
                     entered_scene = true;
                     scene_zoom = z;
                   });

  // Start at 6.5x (Street) and scroll in once to cross 7.2x (Scene).
  rp::dashboard::atlas::MapView v;
  v.zoom = 6.5;
  v.pan_x = 0.0;
  v.pan_y = 0.0;
  map.set_view_state(v);
  check(map.current_zoom_level() == AtlasZoomLevel::Street, "map at 6.5x is Street level");

  QWheelEvent wheel_in(QPointF(400.0, 300.0), QPointF(400.0, 300.0), QPoint(0, 0), QPoint(0, 240),
                       Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
  QApplication::sendEvent(&map, &wheel_in);
  check(entered_scene && scene_zoom >= 7.2, "scrolling past 7.2x emits enter_scene_requested");
  check(!map_lod_levels.empty() && map_lod_levels.back() == AtlasZoomLevel::Scene,
        "map LOD hook reached Scene level");
#endif

  test_scene_chrome();

  if (g_failures == 0) {
    std::cout << "atlas_scene_gui_smoke_test: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_gui_smoke_test: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
