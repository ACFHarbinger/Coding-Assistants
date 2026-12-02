// Qt 6 Widgets street-scene viewport for Maps-style continuous zoom (Lane 21), with
// lane-30 placement and real GLB buildings drawn through the same QPainter projection.
#include "scene_viewport.hpp"

#include <QApplication>
#include <QClipboard>
#include <QDebug>
#include <QFrame>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLinearGradient>
#include <QMouseEvent>
#include <QNativeGestureEvent>
#include <QPainter>
#include <QPen>
#include <QPolygonF>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <filesystem>

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

namespace rp::dashboard::atlas_scene {
namespace {

QColor kind_masonry(const std::string& kind) {
  if (kind == "harbour_town") return QColor(78, 86, 92);
  if (kind == "temple") return QColor(118, 102, 82);
  if (kind == "ruins") return QColor(58, 62, 68);
  if (kind == "spires") return QColor(72, 70, 86);
  if (kind == "shrine_gate") return QColor(48, 32, 22);
  if (kind == "courtyard") return QColor(92, 96, 90);
  if (kind == "salon") return QColor(96, 62, 72);
  if (kind == "citadel") return QColor(70, 74, 88);
  return QColor(64, 72, 80);  // blue limestone (street-corner trial palette)
}

namespace ab = rp::dashboard::atlas_buildings;

constexpr double kPi = 3.141592653589793;

struct Rgb {
  double r, g, b;
};

Rgb norm3(double x, double y, double z) {
  const double l = std::sqrt(x * x + y * y + z * z);
  return {x / l, y / l, z / l};
}

// Dusk rig shared by the GLB shading: low warm key from the south-west, cool rim from the
// north-east, cool sky / warm ground hemisphere fill. Values are linear.
const Rgb kKeyDir = norm3(-0.55, 0.42, 0.72);
const Rgb kRimDir = norm3(0.45, 0.30, -0.84);
constexpr Rgb kKeyCol{1.30, 0.80, 0.48};
constexpr Rgb kRimCol{0.34, 0.48, 0.92};
constexpr Rgb kSkyAmb{0.17, 0.20, 0.33};
constexpr Rgb kGroundAmb{0.10, 0.07, 0.06};
constexpr Rgb kFogSrgb{0.30, 0.24, 0.32};

double to_srgb(double c) {
  c = std::clamp(c, 0.0, 1.0);
  return c <= 0.0031308 ? c * 12.92 : 1.055 * std::pow(c, 1.0 / 2.4) - 0.055;
}

QColor shade_dusk(const ab::MeshMaterial& m, double nx, double ny, double nz, double dist_m) {
  const double k = std::max(0.0, nx * kKeyDir.r + ny * kKeyDir.g + nz * kKeyDir.b);
  const double r = std::max(0.0, nx * kRimDir.r + ny * kRimDir.g + nz * kRimDir.b);
  const double h = 0.5 + 0.5 * ny;
  auto ch = [&](double base, double key, double rim, double sky, double ground, double emis) {
    const double amb = ground + (sky - ground) * h;
    const double lin = base * (amb + key * k + rim * r) + emis;
    return lin / (1.0 + 0.35 * lin);  // soft shoulder so the warm key does not clip
  };
  double cr = to_srgb(ch(m.base[0], kKeyCol.r, kRimCol.r, kSkyAmb.r, kGroundAmb.r, m.emissive[0]));
  double cg = to_srgb(ch(m.base[1], kKeyCol.g, kRimCol.g, kSkyAmb.g, kGroundAmb.g, m.emissive[1]));
  double cb = to_srgb(ch(m.base[2], kKeyCol.b, kRimCol.b, kSkyAmb.b, kGroundAmb.b, m.emissive[2]));
  const double emissive_sum = m.emissive[0] + m.emissive[1] + m.emissive[2];
  const double fog = emissive_sum > 0.05 ? 0.0 : std::clamp((dist_m - 45.0) / 220.0, 0.0, 0.55);
  cr += (kFogSrgb.r - cr) * fog;
  cg += (kFogSrgb.g - cg) * fog;
  cb += (kFogSrgb.b - cb) * fog;
  return QColor::fromRgbF(static_cast<float>(cr), static_cast<float>(cg), static_cast<float>(cb));
}

QColor surrounding_color(SurroundingKind kind) {
  switch (kind) {
    case SurroundingKind::Ground:
      return QColor(46, 54, 62);
    case SurroundingKind::Pavement:
      return QColor(64, 72, 80);
    case SurroundingKind::Curb:
      return QColor(102, 102, 94);
    case SurroundingKind::Path:
      return QColor(58, 64, 70);
    case SurroundingKind::Lamp:
      return QColor(28, 32, 36);
    case SurroundingKind::Crate:
      return QColor(78, 48, 24);
    case SurroundingKind::Drain:
      return QColor(22, 24, 26);
  }
  return QColor(50, 56, 62);
}

}  // namespace

AtlasSceneViewport::AtlasSceneViewport(QWidget* parent)
    : QWidget(parent),
      data_root_(ab::resolve_default_data_root()),
      override_root_(ab::resolve_models_override_root()) {
  setFocusPolicy(Qt::StrongFocus);
  setMouseTracking(true);
  setMinimumSize(320, 240);
  build_overlay_bar();
  rebuild_breadcrumbs();
  update_hud_labels();
}

void AtlasSceneViewport::build_overlay_bar() {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(10, 10, 10, 10);
  outer->setSpacing(6);

  top_bar_ = new QFrame(this);
  top_bar_->setStyleSheet(
      QStringLiteral("QFrame { background: rgba(15, 20, 30, 210); border: 1px solid #2b384e; "
                     "border-radius: 6px; } "
                     "QPushButton { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
                     "border-radius: 4px; padding: 3px 8px; } "
                     "QPushButton:hover { background: #334155; } "
                     "QLabel { color: #94a3b8; border: none; background: transparent; }"));
  auto* bar_l = new QHBoxLayout(top_bar_);
  bar_l->setContentsMargins(8, 5, 8, 5);
  bar_l->setSpacing(6);

  auto* crumb_host = new QWidget(top_bar_);
  crumb_host->setStyleSheet(QStringLiteral("background: transparent; border: none;"));
  breadcrumb_layout_ = new QHBoxLayout(crumb_host);
  breadcrumb_layout_->setContentsMargins(0, 0, 0, 0);
  breadcrumb_layout_->setSpacing(4);
  bar_l->addWidget(crumb_host, 1);

  mode_btn_ = new QPushButton(QStringLiteral("Mode: Orbit"), top_bar_);
  reset_btn_ = new QPushButton(QStringLiteral("Reset"), top_bar_);
  link_btn_ = new QPushButton(QStringLiteral("Copy Link"), top_bar_);
  bar_l->addWidget(mode_btn_);
  bar_l->addWidget(reset_btn_);
  bar_l->addWidget(link_btn_);
  outer->addWidget(top_bar_);

  outer->addStretch(1);

  hud_label_ = new QLabel(this);
  hud_label_->setStyleSheet(
      QStringLiteral("background: rgba(15, 20, 30, 195); color: #cbd5e1; "
                     "border: 1px solid #2b384e; border-radius: 4px; padding: 4px 8px; "
                     "font-family: monospace; font-size: 11px;"));
  outer->addWidget(hud_label_, 0, Qt::AlignLeft | Qt::AlignBottom);

  connect(mode_btn_, &QPushButton::clicked, this, &AtlasSceneViewport::toggle_camera_mode);
  connect(reset_btn_, &QPushButton::clicked, this, &AtlasSceneViewport::reset_camera);
  connect(link_btn_, &QPushButton::clicked, this, [this]() {
    const QString uri = current_deep_link();
    if (QClipboard* cb = QApplication::clipboard()) {
      cb->setText(uri);
    }
    emit deep_link_copied(uri);
  });
}

void AtlasSceneViewport::rebuild_breadcrumbs() {
  breadcrumbs_ = build_breadcrumbs(
      AtlasZoomLevel::Scene,
      region_name_.isEmpty() ? region_id_.toStdString() : region_name_.toStdString(),
      district_label_.toStdString(), u_, v_, thresholds_);
  while (QLayoutItem* item = breadcrumb_layout_->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  for (size_t i = 0; i < breadcrumbs_.size(); ++i) {
    if (i > 0) {
      auto* sep = new QLabel(QStringLiteral("›"), top_bar_);
      breadcrumb_layout_->addWidget(sep);
    }
    const BreadcrumbItem& bc = breadcrumbs_[i];
    auto* btn = new QPushButton(QString::fromStdString(bc.label), top_bar_);
    btn->setEnabled(!bc.current);
    if (bc.current) {
      btn->setStyleSheet(QStringLiteral(
          "background: #2563eb; color: #f8fafc; border: 1px solid #60a5fa; font-weight: bold;"));
    }
    const AtlasZoomLevel lvl = bc.level;
    const double target_z = bc.target_zoom;
    connect(btn, &QPushButton::clicked, this, [this, lvl, target_z]() {
      emit breadcrumb_clicked(static_cast<int>(lvl), target_z);
      if (lvl != AtlasZoomLevel::Scene) {
        emit exit_to_map_requested(target_z);
      }
    });
    breadcrumb_layout_->addWidget(btn);
  }
  breadcrumb_layout_->addStretch(1);
}

int AtlasSceneViewport::placed_building_count() const {
  int n = 0;
  for (const auto& s : sites_) {
    if (s.placed) ++n;
  }
  return n;
}

void AtlasSceneViewport::set_repo_root(std::filesystem::path repo_root) {
  repo_root_ = std::move(repo_root);
  if (!sites_overridden_) reload_placements();
}

void AtlasSceneViewport::set_world_map_path(std::filesystem::path world_map) {
  world_map_path_ = std::move(world_map);
  if (!sites_overridden_) reload_placements();
}

void AtlasSceneViewport::set_sites(std::vector<BuildingSite> sites) {
  sites_overridden_ = true;
  sites_ = std::move(sites);
  place_buildings(sites_, u_, v_);
  refresh_layout();
  frame_location();
  update_hud_labels();
  update();
}

void AtlasSceneViewport::set_data_root(std::filesystem::path data_root) {
  data_root_ = std::move(data_root);
  refresh_layout();
  update_hud_labels();
  update();
}

void AtlasSceneViewport::set_models_override_root(std::filesystem::path override_root) {
  override_root_ = std::move(override_root);
  refresh_layout();
  update_hud_labels();
  update();
}

std::filesystem::path AtlasSceneViewport::effective_repo_root() const {
  if (!repo_root_.empty()) return repo_root_;
  // <repo>/game/data/world_map/world_map.json -> <repo>
  const auto wm = resolve_world_map();
  if (wm.empty()) return {};
  return wm.parent_path().parent_path().parent_path().parent_path();
}

std::shared_ptr<const ab::MeshData> AtlasSceneViewport::mesh_for(const std::filesystem::path& p) {
  if (p.empty()) return nullptr;
  const std::string key = p.string();
  if (auto it = mesh_cache_.find(key); it != mesh_cache_.end()) return it->second;
  auto mesh = std::make_shared<ab::MeshData>();
  std::string err;
  std::shared_ptr<const ab::MeshData> stored;
  if (ab::load_glb_mesh(p, *mesh, &err) && !mesh->empty()) stored = std::move(mesh);
  mesh_cache_[key] = stored;  // failures cached as nullptr: draw the box, do not retry per frame
  return stored;
}

void AtlasSceneViewport::resolve_site_models() {
  site_models_.assign(sites_.size(), SiteModel{});
  mesh_cache_.clear();
  // Kind-table footprints first; a readable model (or its stats.json) replaces them below.
  for (auto& site : sites_) resolve_footprint(site, FootprintEvidence{});
  // Nothing entered yet (shell start-up sets roots before any location): stay lazy.
  if (region_id_.isEmpty()) return;
  const auto repo = effective_repo_root();
  std::map<std::string, ab::RegionBuildingsCatalog> catalogs;
  for (std::size_t i = 0; i < sites_.size(); ++i) {
    BuildingSite& site = sites_[i];
    const std::string region =
        ab::sanitize_slug(site.region_id.empty() ? region_id_.toStdString() : site.region_id);
    if (region.empty() || site.id.empty()) continue;
    auto it = catalogs.find(region);
    if (it == catalogs.end()) {
      it = catalogs
               .emplace(region, ab::discover_region_buildings(region, "", "", "", data_root_, repo,
                                                              override_root_))
               .first;
    }
    const int idx = ab::find_building_index(it->second, site.id);
    if (idx < 0) continue;
    const ab::BuildingEntry& entry = it->second.buildings[static_cast<std::size_t>(idx)];
    if (!entry.has_model) continue;

    SiteModel sm;
    sm.lods = ab::find_lod_files(entry.file_path);
    sm.provenance = entry.provenance;
    sm.display_path = entry.display_path;
    FootprintEvidence ev;
    const auto lod0 = mesh_for(sm.lods.levels[0]);
    ModelBounds bounds;
    if (lod0) {
      bounds = {lod0->bounds_min.x, lod0->bounds_min.y, lod0->bounds_min.z,
                lod0->bounds_max.x, lod0->bounds_max.y, lod0->bounds_max.z};
    }
    if (lod0 && bounds.valid()) {
      // The footprint is the mesh's own bounds, so the mesh is drawn 1:1 (fit.scale == 1).
      ev.has_mesh_bounds = true;
      ev.mesh_bounds = bounds;
      const ModelFit fit = fit_model(bounds);
      sm.centre_x = fit.centre_x;
      sm.centre_z = fit.centre_z;
      sm.floor_y = fit.floor_y;
      sm.scale = fit.scale;
      sm.radius_m = fit.radius_m;
      sm.height_m = fit.height_m;
      sm.mesh_ok = true;
      site_models_[i] = std::move(sm);
    } else {
      // Unreadable LOD0: box fallback, sized from a per-model stats.json when there is one.
      ab::ModelStats stats;
      if (ab::load_model_stats(entry.file_path, stats) &&
          ab::stats_file_is_per_model(entry.file_path, stats.path) && stats.has_footprint()) {
        ev.has_stats_size = true;
        ev.stats_x_m = stats.footprint_x_m;
        ev.stats_z_m = stats.footprint_z_m;
        ev.stats_height_m = stats.height_m;
      }
    }
    resolve_footprint(site, ev);
  }
}

void AtlasSceneViewport::refresh_layout() {
  resolve_site_models();
  overlaps_ = find_overlaps(sites_);
  if (!overlaps_.empty()) {
    qWarning().noquote() << "atlas scene:"
                         << QString::fromStdString(describe_overlaps(overlaps_, overlaps_.size()))
                         << "(models drawn 1:1, not scaled)";
  }
  surroundings_ = build_surroundings(sites_);
}

void AtlasSceneViewport::apply_framing(const SceneFraming& framing) {
  camera_.target = {framing.target_x, framing.target_y, framing.target_z};
  camera_.distance = framing.distance;
  camera_.pitch_deg = framing.pitch_deg;
  camera_.yaw_deg = framing.yaw_deg;
}

void AtlasSceneViewport::frame_location() {
  const double aspect = (width() > 1 && height() > 1)
                            ? static_cast<double>(width()) / static_cast<double>(height())
                            : 1.6;
  home_framing_ = frame_scene(sites_, surroundings_, camera_.fov_y_deg, aspect);
  apply_framing(home_framing_);
}

int AtlasSceneViewport::glb_building_count() const {
  int n = 0;
  for (std::size_t i = 0; i < site_models_.size() && i < sites_.size(); ++i) {
    if (sites_[i].placed && site_models_[i].mesh_ok) ++n;
  }
  return n;
}

std::vector<int> AtlasSceneViewport::current_lod_choices() const {
  std::vector<int> out(sites_.size(), -1);
  const Vec3 eye = camera_.eye_position();
  const LodDescriptor lod = lod_for_level(detail_level_, entry_zoom_, thresholds_);
  for (std::size_t i = 0; i < sites_.size() && i < site_models_.size(); ++i) {
    const SiteModel& sm = site_models_[i];
    if (!sites_[i].placed || !sm.mesh_ok) continue;
    const double dx = sites_[i].east_m - eye.x;
    const double dy = sm.height_m * 0.5 - eye.y;
    const double dz = sites_[i].south_m - eye.z;
    out[i] = scene_glb_lod(std::sqrt(dx * dx + dy * dy + dz * dz), sm.radius_m, lod.building_lod,
                           sm.lods);
  }
  return out;
}

int AtlasSceneViewport::current_lod_for(const std::string& site_id) const {
  const auto choices = current_lod_choices();
  for (std::size_t i = 0; i < sites_.size(); ++i) {
    if (sites_[i].id == site_id) return choices[i];
  }
  return -1;
}

void AtlasSceneViewport::set_detail_level(AtlasZoomLevel level) {
  detail_level_ = level;
  update_hud_labels();
  update();
}

std::filesystem::path AtlasSceneViewport::resolve_world_map() const {
  if (!world_map_path_.empty()) return world_map_path_;
  const auto rel = std::filesystem::path("game") / "data" / "world_map" / "world_map.json";
  std::error_code ec;
  if (!repo_root_.empty() && std::filesystem::is_regular_file(repo_root_ / rel, ec)) {
    return repo_root_ / rel;
  }
  if (const char* env = std::getenv("ROGUE_PLAY_REPO"); env && env[0] != '\0') {
    const auto p = std::filesystem::path(env) / rel;
    if (std::filesystem::is_regular_file(p, ec)) return p;
  }
  auto cwd = std::filesystem::current_path(ec);
  for (int i = 0; i < 8 && !cwd.empty(); ++i) {
    if (std::filesystem::is_regular_file(cwd / rel, ec)) return cwd / rel;
    cwd = cwd.parent_path();
  }
  return {};
}

void AtlasSceneViewport::reload_placements() {
  if (!sites_overridden_) {
    sites_.clear();
    const auto wm = resolve_world_map();
    if (!wm.empty()) load_world_map_sites(wm, region_id_.toStdString(), sites_);
  }
  place_buildings(sites_, u_, v_);
  refresh_layout();
}

QString AtlasSceneViewport::hud_text() const {
  const bool is_walk = (camera_.mode == CameraMode::Walk);
  const Vec3 eye = camera_.eye_position();
  const LodDescriptor lod = lod_for_level(detail_level_, entry_zoom_, thresholds_);
  int lod_counts[3] = {0, 0, 0};
  for (int c : current_lod_choices()) {
    if (c >= 0 && c < 3) ++lod_counts[c];
  }
  const int glb = glb_building_count();
  QString models = QStringLiteral("%1 GLB").arg(glb);
  if (glb > 0) {
    models += QStringLiteral(" (LOD0 %1 · LOD1 %2 · LOD2 %3)")
                  .arg(lod_counts[0])
                  .arg(lod_counts[1])
                  .arg(lod_counts[2]);
  }
  const int boxes = placed_building_count() - glb;
  if (boxes > 0) models += QStringLiteral(" · %1 box").arg(boxes);
  QString layout = QString::fromStdString(describe_footprint_sources(count_footprint_sources(sites_)));
  if (!overlaps_.empty()) {
    layout += QStringLiteral(" · ") + QString::fromStdString(describe_overlaps(overlaps_));
  }
  return QStringLiteral("Street scene · %1 bldgs · %2 · %3 props · %4 · %5\n"
                        "eye(%6, %7, %8) · yaw %9° pitch %10° · "
                        "WASD: move · Drag: %11 · Tab: Walk/Orbit · Esc: map")
      .arg(placed_building_count())
      .arg(models)
      .arg(static_cast<int>(surroundings_.size()))
      .arg(QString::fromStdString(lod.label))
      .arg(layout)
      .arg(eye.x, 0, 'f', 1)
      .arg(eye.y, 0, 'f', 1)
      .arg(eye.z, 0, 'f', 1)
      .arg(camera_.yaw_deg, 0, 'f', 0)
      .arg(camera_.pitch_deg, 0, 'f', 0)
      .arg(is_walk ? QStringLiteral("look") : QStringLiteral("orbit"));
}

void AtlasSceneViewport::update_hud_labels() {
  const bool is_walk = (camera_.mode == CameraMode::Walk);
  mode_btn_->setText(is_walk ? QStringLiteral("Mode: Walk") : QStringLiteral("Mode: Orbit"));
  hud_label_->setText(hud_text());
}

void AtlasSceneViewport::enter_location(const QString& region_id,
                                        const QString& region_name,
                                        double u,
                                        double v,
                                        double zoom,
                                        const QString& district_label) {
  region_id_ = region_id;
  region_name_ = region_name;
  district_label_ = district_label;
  u_ = u;
  v_ = v;
  entry_zoom_ = zoom;
  detail_level_ = AtlasZoomLevel::Scene;
  reload_placements();
  frame_location();  // after the model footprints and the street corner are final
  rebuild_breadcrumbs();
  update_hud_labels();
  if (lod_hook_) {
    lod_hook_(AtlasZoomLevel::Scene, lod_for_level(AtlasZoomLevel::Scene, zoom, thresholds_), zoom);
  }
  update();
}

void AtlasSceneViewport::apply_deep_link(const SceneLocationLink& link,
                                         const QString& region_name) {
  enter_location(QString::fromStdString(link.region_id),
                 region_name.isEmpty() ? QString::fromStdString(link.region_id) : region_name,
                 link.u, link.v, link.zoom);
  // The link's own view wins over the default framing (target stays on the framed group).
  camera_.mode = link.camera_mode;
  camera_.yaw_deg = link.yaw_deg;
  camera_.pitch_deg = link.pitch_deg;
  camera_.distance = link.distance;
  update_hud_labels();
  update();
}

SceneLocationLink AtlasSceneViewport::current_location_link() const {
  SceneLocationLink link;
  link.region_id = region_id_.toStdString();
  link.u = u_;
  link.v = v_;
  link.level = AtlasZoomLevel::Scene;
  link.zoom = entry_zoom_;
  link.camera_mode = camera_.mode;
  link.yaw_deg = camera_.yaw_deg;
  link.pitch_deg = camera_.pitch_deg;
  link.distance = camera_.distance;
  return link;
}

QString AtlasSceneViewport::current_deep_link() const {
  return QString::fromStdString(format_scene_deep_link(current_location_link()));
}

void AtlasSceneViewport::set_camera_mode(CameraMode mode) {
  if (camera_.mode == mode) return;
  camera_.set_mode(mode);
  update_hud_labels();
  emit camera_mode_changed(static_cast<int>(camera_.mode));
  update();
}

void AtlasSceneViewport::toggle_camera_mode() {
  camera_.toggle_mode();
  update_hud_labels();
  emit camera_mode_changed(static_cast<int>(camera_.mode));
  update();
}

void AtlasSceneViewport::reset_camera() {
  camera_.reset();
  apply_framing(home_framing_);
  update_hud_labels();
  emit camera_mode_changed(static_cast<int>(camera_.mode));
  update();
}

void AtlasSceneViewport::set_lod_hook(LodCallback cb) {
  lod_hook_ = std::move(cb);
}

bool AtlasSceneViewport::event(QEvent* ev) {
  if (ev->type() == QEvent::KeyPress) {
    auto* ke = static_cast<QKeyEvent*>(ev);
    if (ke->key() == Qt::Key_Tab) {
      toggle_camera_mode();
      ke->accept();
      return true;
    }
  }
  if (ev->type() == QEvent::NativeGesture) {
    auto* ng = static_cast<QNativeGestureEvent*>(ev);
    if (ng->gestureType() == Qt::ZoomNativeGesture) {
      const double factor = std::max(0.5, 1.0 - ng->value());
      if (camera_.mode == CameraMode::Orbit && factor > 1.0 && camera_.distance >= 110.0) {
        emit exit_to_map_requested(thresholds_.scene_exit - 0.4);
      } else {
        camera_.dolly(factor);
        update_hud_labels();
        update();
      }
      ng->accept();
      return true;
    }
  }
  return QWidget::event(ev);
}

void AtlasSceneViewport::paintEvent(QPaintEvent*) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);

  const double w = static_cast<double>(width());
  const double h = static_cast<double>(height());
  if (w <= 1.0 || h <= 1.0) return;

  // Estimate horizon screen Y from camera forward pitch.
  const Vec3 fwd = camera_.forward_vector();
  const double focal = (h * 0.5) / std::tan((camera_.fov_y_deg * 0.5) * (3.141592653589793 / 180.0));
  const double horiz_len = std::max(1e-4, std::hypot(fwd.x, fwd.z));
  const double pitch_tan = fwd.y / horiz_len;
  const double horizon_y = std::clamp(h * 0.5 + pitch_tan * focal, -h * 0.5, h * 1.5);

  // 1. Dusk sky: indigo zenith to a warm horizon band (matches the GLB key light).
  QLinearGradient sky(0.0, 0.0, 0.0, std::max(1.0, horizon_y));
  sky.setColorAt(0.0, QColor(16, 20, 44));
  sky.setColorAt(0.55, QColor(52, 48, 86));
  sky.setColorAt(0.85, QColor(132, 86, 96));
  sky.setColorAt(1.0, QColor(214, 132, 88));
  p.fillRect(QRectF(0.0, 0.0, w, std::max(0.0, horizon_y)), sky);

  // 2. Blank ground plane gradient.
  QLinearGradient ground(0.0, std::max(0.0, horizon_y), 0.0, h);
  ground.setColorAt(0.0, QColor(66, 56, 66));
  ground.setColorAt(0.25, QColor(34, 33, 42));
  ground.setColorAt(1.0, QColor(16, 18, 24));
  p.fillRect(QRectF(0.0, std::max(0.0, horizon_y), w, std::max(0.0, h - horizon_y)), ground);

  // 3. Perspective 3D ground grid, centred on the camera's ground focus (snapped to the 20 m
  // major lines) and wide enough for real-size buildings framed from up to 100 m away.
  const double minor_step = 4.0;
  const int major_every = 5;  // 20m major lines
  const Vec3 focus = camera_.mode == CameraMode::Orbit ? camera_.target : camera_.eye_position();
  const double grid_half =
      std::clamp(std::ceil(camera_.distance * 1.6 / 20.0) * 20.0, 80.0, 200.0);
  const int count = static_cast<int>(grid_half / minor_step);
  const int cx_idx = static_cast<int>(std::lround(focus.x / 20.0)) * major_every;
  const int cz_idx = static_cast<int>(std::lround(focus.z / 20.0)) * major_every;

  auto draw_line = [&](const Vec3& a, const Vec3& b, const QPen& pen) {
    ProjectedPoint pa;
    ProjectedPoint pb;
    if (camera_.project_segment(a, b, w, h, pa, pb)) {
      p.setPen(pen);
      p.drawLine(QPointF(pa.x, pa.y), QPointF(pb.x, pb.y));
    }
  };

  const QPen minor_pen(QColor(72, 92, 118, 95), 1.0);
  const QPen major_pen(QColor(118, 152, 192, 155), 1.3);
  const QPen axis_x_pen(QColor(239, 108, 108, 210), 1.8);  // East (+X)
  const QPen axis_z_pen(QColor(96, 179, 255, 210), 1.8);   // North (-Z)

  const double x0 = static_cast<double>(cx_idx) * minor_step;
  const double z0 = static_cast<double>(cz_idx) * minor_step;
  for (int i = -count; i <= count; ++i) {
    // Lines of constant X (running north-south), then lines of constant Z.
    const int xi = cx_idx + i;
    const int zi = cz_idx + i;
    const double x = static_cast<double>(xi) * minor_step;
    const double z = static_cast<double>(zi) * minor_step;
    const QPen& pen_x = xi == 0 ? axis_z_pen : (xi % major_every == 0 ? major_pen : minor_pen);
    const QPen& pen_z = zi == 0 ? axis_x_pen : (zi % major_every == 0 ? major_pen : minor_pen);
    draw_line({x, 0.0, z0 - grid_half}, {x, 0.0, z0 + grid_half}, pen_x);
    draw_line({x0 - grid_half, 0.0, z}, {x0 + grid_half, 0.0, z}, pen_z);
  }

  // Horizon hairline.
  if (horizon_y >= 0.0 && horizon_y <= h) {
    p.setPen(QPen(QColor(168, 200, 232, 110), 1.0));
    p.drawLine(QPointF(0.0, horizon_y), QPointF(w, horizon_y));
  }

  const LodDescriptor lod = lod_for_level(detail_level_, entry_zoom_, thresholds_);

  auto fill_quad = [&](const Vec3& a, const Vec3& b, const Vec3& c, const Vec3& d, const QColor& col) {
    ProjectedPoint pa = camera_.project(a, w, h);
    ProjectedPoint pb = camera_.project(b, w, h);
    ProjectedPoint pc = camera_.project(c, w, h);
    ProjectedPoint pd = camera_.project(d, w, h);
    if (!pa.visible && !pb.visible && !pc.visible && !pd.visible) return;
    QPolygonF poly;
    poly << QPointF(pa.x, pa.y) << QPointF(pb.x, pb.y) << QPointF(pc.x, pc.y) << QPointF(pd.x, pd.y);
    p.setBrush(col);
    p.setPen(QPen(col.darker(130), 1.0));
    p.drawPolygon(poly);
  };

  // Box of size bw (local X) × bh × bd (local Z) on the ground at (cx, cz), turned by yaw_deg
  // with the BuildingSite convention (yaw 90 lays the local Z / depth axis along +X).
  auto draw_box = [&](double cx, double y0, double cz, double bw, double bh, double bd,
                      const QColor& col, double yaw_deg) {
    const double yr = yaw_deg * (kPi / 180.0);
    const double cy = std::cos(yr), sy = std::sin(yr);
    auto at = [&](double lx, double y, double lz) {
      return Vec3{cx + cy * lx + sy * lz, y, cz - sy * lx + cy * lz};
    };
    const double hx = bw * 0.5, hz = bd * 0.5;
    const double y1 = y0 + bh;
    struct Face {
      Vec3 a, b, c, d;
      double depth;
    };
    std::vector<Face> faces = {
        {at(-hx, y0, hz), at(hx, y0, hz), at(hx, y1, hz), at(-hx, y1, hz), 0.0},
        {at(hx, y0, -hz), at(-hx, y0, -hz), at(-hx, y1, -hz), at(hx, y1, -hz), 0.0},
        {at(hx, y0, hz), at(hx, y0, -hz), at(hx, y1, -hz), at(hx, y1, hz), 0.0},
        {at(-hx, y0, -hz), at(-hx, y0, hz), at(-hx, y1, hz), at(-hx, y1, -hz), 0.0},
        {at(-hx, y1, hz), at(hx, y1, hz), at(hx, y1, -hz), at(-hx, y1, -hz), 0.0},
    };
    const Vec3 eye = camera_.eye_position();
    for (auto& f : faces) {
      const double mx = (f.a.x + f.c.x) * 0.5;
      const double my = (f.a.y + f.c.y) * 0.5;
      const double mz = (f.a.z + f.c.z) * 0.5;
      f.depth = std::hypot(mx - eye.x, my - eye.y, mz - eye.z);
    }
    std::sort(faces.begin(), faces.end(),
              [](const Face& a, const Face& b) { return a.depth > b.depth; });
    int i = 0;
    for (const auto& f : faces) {
      const int shade = 100 + std::min(40, i * 8);
      fill_quad(f.a, f.b, f.c, f.d, col.lighter(shade));
      ++i;
    }
  };

  if (lod.show_surroundings) {
    for (const auto& piece : surroundings_) {
      QColor col = surrounding_color(piece.kind);
      draw_box(piece.x, piece.y, piece.z, piece.w, piece.h, piece.d, col, piece.yaw_deg);
      if (piece.kind == SurroundingKind::Lamp) {
        draw_box(piece.x, piece.y + piece.h, piece.z, 0.28, 0.22, 0.28, QColor(220, 140, 48),
                 piece.yaw_deg);
      }
    }
  }

  last_frame_triangles_ = 0;
  if (lod.show_buildings) {
    std::vector<std::size_t> ordered;
    ordered.reserve(sites_.size());
    const Vec3 eye = camera_.eye_position();
    for (std::size_t i = 0; i < sites_.size(); ++i) {
      if (sites_[i].placed) ordered.push_back(i);
    }
    std::sort(ordered.begin(), ordered.end(), [&](std::size_t a, std::size_t b) {
      const double da = std::hypot(sites_[a].east_m - eye.x, sites_[a].south_m - eye.z);
      const double db = std::hypot(sites_[b].east_m - eye.x, sites_[b].south_m - eye.z);
      return da > db;
    });
    const std::vector<int> lod_choice = current_lod_choices();

    // Per-frame camera basis so the inner triangle loop does no trig.
    const Vec3 fwd_v = camera_.forward_vector();
    const Vec3 right_v = camera_.right_vector();
    const Vec3 up_v = camera_.up_vector();
    const double near_z = camera_.near_plane;

    struct ScreenTri {
      QPointF pts[3];
      double depth;
      QColor col;
    };
    std::vector<ScreenTri> tris;

    // Draws one GLB building; false when its mesh is unavailable (caller draws the box).
    auto draw_glb = [&](const BuildingSite& site, const SiteModel& sm, int level) -> bool {
      if (level < 0 || !sm.mesh_ok) return false;
      const auto mesh = mesh_for(sm.lods.levels[level]);
      if (!mesh) return false;
      const double yaw = site.yaw_deg * (kPi / 180.0);
      const double cy = std::cos(yaw), sy = std::sin(yaw);
      const std::size_t ntri = mesh->tri_material.size();
      tris.clear();
      tris.reserve(ntri);
      const float* pos = mesh->positions.data();
      for (std::size_t t = 0; t < ntri; ++t) {
        double wx[3], wy[3], wz[3];
        for (int k = 0; k < 3; ++k) {
          const float* v = pos + t * 9 + static_cast<std::size_t>(k) * 3;
          const double px = (v[0] - sm.centre_x) * sm.scale;
          const double py = (v[1] - sm.floor_y) * sm.scale;
          const double pz = (v[2] - sm.centre_z) * sm.scale;
          wx[k] = site.east_m + cy * px + sy * pz;
          wy[k] = py;
          wz[k] = site.south_m - sy * px + cy * pz;
        }
        const double ux = wx[1] - wx[0], uy = wy[1] - wy[0], uz = wz[1] - wz[0];
        const double vx = wx[2] - wx[0], vy = wy[2] - wy[0], vz = wz[2] - wz[0];
        double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const double nl = std::sqrt(nx * nx + ny * ny + nz * nz);
        if (nl < 1e-12) continue;
        nx /= nl;
        ny /= nl;
        nz /= nl;
        const ab::MeshMaterial& mat = mesh->materials[std::min<std::size_t>(
            mesh->tri_material[t], mesh->materials.size() - 1)];
        const double facing = nx * (eye.x - wx[0]) + ny * (eye.y - wy[0]) + nz * (eye.z - wz[0]);
        if (facing <= 0.0) {
          if (!mat.double_sided) continue;
          nx = -nx;
          ny = -ny;
          nz = -nz;
        }
        ScreenTri st;
        double zsum = 0.0;
        double zmax = 0.0;
        bool ok = true;
        for (int k = 0; k < 3 && ok; ++k) {
          const double rx = wx[k] - eye.x, ry = wy[k] - eye.y, rz = wz[k] - eye.z;
          const double z = rx * fwd_v.x + ry * fwd_v.y + rz * fwd_v.z;
          if (z <= near_z) {
            ok = false;
            break;
          }
          const double sx_ = rx * right_v.x + ry * right_v.y + rz * right_v.z;
          const double sy_ = rx * up_v.x + ry * up_v.y + rz * up_v.z;
          st.pts[k] = QPointF(w * 0.5 + (sx_ / z) * focal, h * 0.5 - (sy_ / z) * focal);
          zsum += z;
          zmax = std::max(zmax, z);
        }
        if (!ok) continue;
        // Sort key = farthest vertex: a big wall triangle sorts behind the small door and
        // window panels set just in front of it (a centroid key gets that wrong).
        st.depth = zmax;
        st.col = shade_dusk(mat, nx, ny, nz, zsum / 3.0);
        tris.push_back(st);
      }
      std::sort(tris.begin(), tris.end(),
                [](const ScreenTri& a, const ScreenTri& b) { return a.depth > b.depth; });
      for (const ScreenTri& st : tris) {
        // A hairline in the fill colour hides anti-aliasing seams between neighbours.
        p.setPen(QPen(st.col, 0.7));
        p.setBrush(st.col);
        p.drawConvexPolygon(st.pts, 3);
      }
      last_frame_triangles_ += static_cast<int>(tris.size());
      return true;
    };

    for (const std::size_t si : ordered) {
      const BuildingSite* s = &sites_[si];
      if (si < site_models_.size() && draw_glb(*s, site_models_[si], lod_choice[si])) {
        const ProjectedPoint label = camera_.project(
            {s->east_m, site_models_[si].height_m + 0.6, s->south_m}, w, h);
        if (label.visible) {
          p.setPen(QColor(238, 226, 210));
          p.drawText(QPointF(label.x - 40.0, label.y), QString::fromStdString(s->title));
        }
        continue;
      }
      // Box fallback (no readable GLB): walls inset, roof eaves at the footprint edge, so the
      // box stays inside the same footprint the overlap check and the props use.
      const QColor stone = kind_masonry(s->kind);
      const double wall_h = s->footprint.height_m * 0.72;
      const double wall_x = s->footprint.east_m * 0.94;
      const double wall_z = s->footprint.south_m * 0.94;
      draw_box(s->east_m, 0.0, s->south_m, wall_x, wall_h, wall_z, stone, 0.0);
      if (lod.building_lod <= 1) {
        const QColor slate(28, 36, 48);
        draw_box(s->east_m, wall_h, s->south_m, s->footprint.east_m, s->footprint.height_m * 0.28,
                 s->footprint.south_m, slate, 0.0);
      }
      if (lod.building_lod == 0) {
        const double zf = s->south_m + wall_z * 0.5 + 0.04;
        draw_box(s->east_m - wall_x * 0.22, 0.25, zf, 1.4, 2.4, 0.12, QColor(72, 42, 22), 0.0);
        draw_box(s->east_m + wall_x * 0.18, 1.15, zf, 1.1, 1.5, 0.10, QColor(210, 96, 32), 0.0);
        draw_box(s->east_m + wall_x * 0.18, 4.05, zf, 1.1, 1.5, 0.10, QColor(122, 48, 18), 0.0);
      }
      const ProjectedPoint label = camera_.project(
          {s->east_m, s->footprint.height_m + 0.6, s->south_m}, w, h);
      if (label.visible) {
        p.setPen(QColor(226, 232, 240));
        p.drawText(QPointF(label.x - 40.0, label.y), QString::fromStdString(s->title));
      }
    }
  }
}

void AtlasSceneViewport::mousePressEvent(QMouseEvent* event) {
  setFocus(Qt::MouseFocusReason);
  last_mouse_pos_ = event->position();
  if (event->button() == Qt::LeftButton) {
    dragging_orbit_ = true;
    setCursor(Qt::ClosedHandCursor);
    event->accept();
    return;
  }
  if (event->button() == Qt::RightButton || event->button() == Qt::MiddleButton) {
    dragging_pan_ = true;
    setCursor(Qt::SizeAllCursor);
    event->accept();
    return;
  }
  QWidget::mousePressEvent(event);
}

void AtlasSceneViewport::mouseMoveEvent(QMouseEvent* event) {
  const QPointF pos = event->position();
  const QPointF delta = pos - last_mouse_pos_;
  last_mouse_pos_ = pos;
  if (dragging_orbit_) {
    const double pitch_sign = (camera_.mode == CameraMode::Orbit) ? 0.25 : -0.22;
    camera_.orbit_or_look(delta.x() * 0.30, delta.y() * pitch_sign);
    update_hud_labels();
    update();
    event->accept();
    return;
  }
  if (dragging_pan_) {
    const double scale = std::max(0.02, camera_.distance * 0.0025);
    camera_.pan_ground(-delta.x() * scale, delta.y() * scale);
    update_hud_labels();
    update();
    event->accept();
    return;
  }
  QWidget::mouseMoveEvent(event);
}

void AtlasSceneViewport::mouseReleaseEvent(QMouseEvent* event) {
  if (dragging_orbit_ || dragging_pan_) {
    dragging_orbit_ = false;
    dragging_pan_ = false;
    setCursor(Qt::ArrowCursor);
    event->accept();
    return;
  }
  QWidget::mouseReleaseEvent(event);
}

void AtlasSceneViewport::wheelEvent(QWheelEvent* event) {
  const double dy = static_cast<double>(event->angleDelta().y());
  if (std::fabs(dy) < 1e-6) {
    event->ignore();
    return;
  }
  const double steps = dy / 120.0;
  // Zooming out past max orbit distance smoothly returns to the Atlas map at Street level.
  if (steps < 0.0 && camera_.mode == CameraMode::Orbit && camera_.distance >= 110.0) {
    emit exit_to_map_requested(thresholds_.scene_exit - 0.4);
    event->accept();
    return;
  }
  const double factor = std::pow(1.15, -steps);
  camera_.dolly(factor);
  update_hud_labels();
  update();
  event->accept();
}

void AtlasSceneViewport::keyPressEvent(QKeyEvent* event) {
  const bool fast = (event->modifiers() & Qt::ShiftModifier) != 0;
  const double step = fast ? 3.5 : 1.2;
  switch (event->key()) {
    case Qt::Key_W:
    case Qt::Key_Up:
      camera_.move_walk(step, 0.0, 0.0);
      break;
    case Qt::Key_S:
    case Qt::Key_Down:
      camera_.move_walk(-step, 0.0, 0.0);
      break;
    case Qt::Key_A:
    case Qt::Key_Left:
      camera_.move_walk(0.0, -step, 0.0);
      break;
    case Qt::Key_D:
    case Qt::Key_Right:
      camera_.move_walk(0.0, step, 0.0);
      break;
    case Qt::Key_Q:
      camera_.orbit_or_look(-8.0, 0.0);
      break;
    case Qt::Key_E:
      camera_.orbit_or_look(8.0, 0.0);
      break;
    case Qt::Key_Plus:
    case Qt::Key_Equal:
      camera_.dolly(0.85);
      break;
    case Qt::Key_Minus:
      if (camera_.mode == CameraMode::Orbit && camera_.distance >= 110.0) {
        emit exit_to_map_requested(thresholds_.scene_exit - 0.4);
        event->accept();
        return;
      }
      camera_.dolly(1.18);
      break;
    case Qt::Key_Tab:
      toggle_camera_mode();
      event->accept();
      return;
    case Qt::Key_R:
      reset_camera();
      event->accept();
      return;
    case Qt::Key_Escape:
    case Qt::Key_Backspace:
      emit exit_to_map_requested(default_zoom_for_level(AtlasZoomLevel::Street, thresholds_));
      event->accept();
      return;
    default:
      QWidget::keyPressEvent(event);
      return;
  }
  update_hud_labels();
  update();
  event->accept();
}

}  // namespace rp::dashboard::atlas_scene
