// Qt 6 Widgets street-scene viewport for Maps-style continuous zoom (Lane 21), with
// lane-30 placement and real GLB buildings drawn through the same QPainter projection.
#include "scene_viewport.hpp"

#include <QApplication>
#include <QClipboard>
#include <QDebug>
#include <QFontMetrics>
#include <QFrame>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLinearGradient>
#include <QMouseEvent>
#include <QNativeGestureEvent>
#include <QPainter>
#include <QPen>
#include <QPointer>
#include <QPolygonF>
#include <QPushButton>
#include <QResizeEvent>
#include <QTimer>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <limits>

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

QString velvet_bar_style() {
  return QStringLiteral(
      "QFrame { background: rgba(24, 17, 13, 224); border: 1px solid #4e3729; "
      "border-radius: 7px; } "
      "QPushButton { background: #241914; color: #f0e2d0; border: 1px solid #4e3729; "
      "border-radius: 5px; padding: 3px 9px; font-size: 11px; } "
      "QPushButton:hover { background: #33241b; border-color: #8c6a4a; color: #fff4e4; } "
      "QPushButton:pressed { background: #3d2914; border-color: #e5b254; color: #f6d37b; } "
      "QPushButton:disabled { color: #7c6858; border-color: #36261d; } "
      "QLabel { color: #b79c84; border: none; background: transparent; }");
}

QString velvet_active_pill_style() {
  return QStringLiteral(
      "QPushButton, QPushButton:disabled { background: #3d2914; color: #f6d37b; "
      "border: 1px solid #e5b254; border-radius: 5px; padding: 3px 9px; "
      "font-weight: 600; font-size: 11px; } "
      "QPushButton:hover { background: #4c331a; color: #fbe2a1; border-color: #f6d37b; }");
}

QString velvet_muted_toggle_style() {
  return QStringLiteral(
      "QPushButton { background: #1c1410; color: #a7927e; border: 1px solid #3c2a20; "
      "border-radius: 5px; padding: 3px 9px; font-size: 11px; } "
      "QPushButton:hover { background: #2d2019; border-color: #7c5e44; color: #f0e2d0; }");
}

QString velvet_compact_nav_style() {
  return QStringLiteral(
      "QPushButton { background: #241914; color: #f0e2d0; border: 1px solid #4e3729; "
      "border-radius: 5px; padding: 3px 6px; font-size: 11px; font-weight: 600; } "
      "QPushButton:hover { background: #33241b; border-color: #e5b254; color: #f6d37b; }");
}

QString velvet_hud_style() {
  return QStringLiteral(
      "background: rgba(24, 17, 13, 212); color: #f0e2d0; "
      "border: 1px solid #4e3729; border-radius: 5px; padding: 4px 8px; "
      "font-family: monospace; font-size: 11px;");
}

void merge_rect(QRectF& acc, const QRectF& add) {
  if (!add.isValid() || add.isEmpty()) return;
  acc = acc.isValid() ? acc.united(add) : add;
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
  update_focus_controls();
  update_hud_toggle_style();
  update_hud_labels();
}

void AtlasSceneViewport::build_overlay_bar() {
  auto* outer = new QVBoxLayout(this);
  outer->setContentsMargins(10, 10, 10, 10);
  outer->setSpacing(6);

  top_bar_ = new QFrame(this);
  top_bar_->setStyleSheet(velvet_bar_style());
  auto* bar_l = new QHBoxLayout(top_bar_);
  bar_l->setContentsMargins(8, 5, 8, 5);
  bar_l->setSpacing(6);

  auto* crumb_host = new QWidget(top_bar_);
  crumb_host->setStyleSheet(QStringLiteral("background: transparent; border: none;"));
  breadcrumb_layout_ = new QHBoxLayout(crumb_host);
  breadcrumb_layout_->setContentsMargins(0, 0, 0, 0);
  breadcrumb_layout_->setSpacing(4);
  bar_l->addWidget(crumb_host, 1);

  focus_prev_btn_ = new QPushButton(QStringLiteral("‹"), top_bar_);
  focus_prev_btn_->setStyleSheet(velvet_compact_nav_style());
  focus_prev_btn_->setToolTip(QStringLiteral("Previous building ([)"));
  focus_btn_ = new QPushButton(QStringLiteral("Focus"), top_bar_);
  focus_btn_->setToolTip(QStringLiteral("Focus selected or next building ([ / ])"));
  focus_next_btn_ = new QPushButton(QStringLiteral("›"), top_bar_);
  focus_next_btn_->setStyleSheet(velvet_compact_nav_style());
  focus_next_btn_->setToolTip(QStringLiteral("Next building (])"));

  hud_btn_ = new QPushButton(QStringLiteral("HUD"), top_bar_);
  hud_btn_->setToolTip(QStringLiteral("Toggle technical HUD (I)"));
  mode_btn_ = new QPushButton(QStringLiteral("Mode: Orbit"), top_bar_);
  mode_btn_->setToolTip(QStringLiteral("Toggle Walk / Orbit camera (Tab)"));
  reset_btn_ = new QPushButton(QStringLiteral("Reset"), top_bar_);
  reset_btn_->setToolTip(QStringLiteral("Frame all buildings (F / R)"));
  link_btn_ = new QPushButton(QStringLiteral("Copy Link"), top_bar_);
  link_btn_->setToolTip(QStringLiteral("Copy scene deep-link URI"));

  bar_l->addWidget(focus_prev_btn_);
  bar_l->addWidget(focus_btn_);
  bar_l->addWidget(focus_next_btn_);
  bar_l->addWidget(hud_btn_);
  bar_l->addWidget(mode_btn_);
  bar_l->addWidget(reset_btn_);
  bar_l->addWidget(link_btn_);
  outer->addWidget(top_bar_);

  outer->addStretch(1);

  hud_label_ = new QLabel(this);
  hud_label_->setStyleSheet(velvet_hud_style());
  outer->addWidget(hud_label_, 0, Qt::AlignLeft | Qt::AlignBottom);

  connect(focus_prev_btn_, &QPushButton::clicked, this, [this]() { cycle_focused_site(-1); });
  connect(focus_next_btn_, &QPushButton::clicked, this, [this]() { cycle_focused_site(1); });
  connect(focus_btn_, &QPushButton::clicked, this, [this]() {
    if (!selected_site_id_.isEmpty() && focus_site(selected_site_id_.toStdString())) return;
    cycle_focused_site(1);
  });
  connect(hud_btn_, &QPushButton::clicked, this, [this]() { set_hud_visible(!hud_visible_); });
  connect(mode_btn_, &QPushButton::clicked, this, &AtlasSceneViewport::toggle_camera_mode);
  connect(reset_btn_, &QPushButton::clicked, this, &AtlasSceneViewport::reset_camera);
  connect(link_btn_, &QPushButton::clicked, this, [this]() {
    const QString uri = current_deep_link();
    if (QClipboard* cb = QApplication::clipboard()) {
      cb->setText(uri);
    }
    emit deep_link_copied(uri);
    const int seq = ++copy_feedback_seq_;
    link_btn_->setText(QStringLiteral("Copied!"));
    link_btn_->setStyleSheet(velvet_active_pill_style());
    QPointer<AtlasSceneViewport> self(this);
    QTimer::singleShot(1500, this, [self, seq]() {
      if (!self || self->copy_feedback_seq_ != seq) return;
      self->link_btn_->setText(QStringLiteral("Copy Link"));
      self->link_btn_->setStyleSheet(QString());
    });
  });
}

void AtlasSceneViewport::rebuild_breadcrumbs() {
  breadcrumbs_ = build_breadcrumbs(
      detail_level_,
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
      btn->setStyleSheet(velvet_active_pill_style());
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
  if (!sites_overridden_) {
    reload_placements();
  } else {
    refresh_layout();  // the repo root is also a GLB discovery root
    keep_walk_eye_clear();
  }
  update_hud_labels();
  update();
}

void AtlasSceneViewport::set_world_map_path(std::filesystem::path world_map) {
  world_map_path_ = std::move(world_map);
  if (!sites_overridden_) reload_placements();
  update_hud_labels();
  update();
}

void AtlasSceneViewport::set_sites(std::vector<BuildingSite> sites) {
  sites_overridden_ = true;
  sites_ = std::move(sites);
  // A footprint the caller gave is kept for sites without model evidence (kind otherwise).
  fallback_footprints_.clear();
  for (const auto& s : sites_) {
    const bool given = s.footprint.is_set();
    Footprint fb = s.footprint;
    if (!given) {
      const Footprint k = footprint_for_kind(s.kind);
      fb = footprint_from_size(k.east_m, k.south_m, k.height_m, s.yaw_deg);
    }
    fallback_footprints_.push_back(fb);
  }
  place_buildings(sites_, u_, v_);
  prune_selection_and_hover();
  refresh_layout();
  frame_location();
  update_focus_controls();
  update_hud_labels();
  update();
}

void AtlasSceneViewport::set_data_root(std::filesystem::path data_root) {
  data_root_ = std::move(data_root);
  relayout_and_show();
}

void AtlasSceneViewport::set_models_override_root(std::filesystem::path override_root) {
  override_root_ = std::move(override_root);
  relayout_and_show();
}

void AtlasSceneViewport::relayout_and_show() {
  refresh_layout();
  keep_walk_eye_clear();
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
  if (fallback_footprints_.size() != sites_.size()) {
    fallback_footprints_.clear();
    for (const auto& s : sites_) {
      const Footprint k = footprint_for_kind(s.kind);
      fallback_footprints_.push_back(footprint_from_size(k.east_m, k.south_m, k.height_m, s.yaw_deg));
    }
  }
  // Kind-source footprints first; a readable model (or its stats.json) replaces them below.
  for (std::size_t i = 0; i < sites_.size(); ++i) {
    resolve_footprint(sites_[i], FootprintEvidence{}, &fallback_footprints_[i]);
  }
  // Nothing entered yet (shell start-up sets roots before any location): stay lazy.
  if (region_id_.isEmpty()) return;
  ModelRoots roots;
  roots.data_root = data_root_;
  roots.repo_root = effective_repo_root();
  roots.override_root = override_root_;
  std::map<std::string, ab::RegionBuildingsCatalog> catalogs;
  const MeshLoader load = [this](const std::filesystem::path& p) { return mesh_for(p); };
  for (std::size_t i = 0; i < sites_.size(); ++i) {
    BuildingSite& site = sites_[i];
    const std::string region =
        ab::sanitize_slug(site.region_id.empty() ? region_id_.toStdString() : site.region_id);
    if (region.empty() || site.id.empty()) continue;
    auto it = catalogs.find(region);
    if (it == catalogs.end()) {
      it = catalogs
               .emplace(region, ab::discover_region_buildings(region, "", "", "", roots.data_root,
                                                              roots.repo_root, roots.override_root))
               .first;
    }
    site_models_[i] = resolve_site_model(site, region, it->second, roots, load);
    for (const auto& w : site_models_[i].warnings) {
      qWarning().noquote() << "atlas scene:" << QString::fromStdString(w);
    }
    resolve_footprint(site, site_models_[i].evidence, &fallback_footprints_[i]);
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
  if (surroundings_.empty() && placed_building_count() > 0) {
    qWarning().noquote() << "atlas scene: no free ground for the street corner within reach of"
                         << region_id_ << "(" << u_ << "," << v_ << ")";
  }
  // Reset must return to a framing of the current footprints, not the ones on entering.
  home_framing_ = compute_home_framing();
}

void AtlasSceneViewport::apply_framing(const SceneFraming& framing) {
  camera_.target = {framing.target_x, framing.target_y, framing.target_z};
  camera_.distance = framing.distance;
  camera_.pitch_deg = framing.pitch_deg;
  camera_.yaw_deg = framing.yaw_deg;
}

SceneFraming AtlasSceneViewport::compute_home_framing() const {
  const double aspect = (width() > 1 && height() > 1)
                            ? static_cast<double>(width()) / static_cast<double>(height())
                            : 1.6;
  return frame_scene(sites_, surroundings_, camera_.fov_y_deg, aspect);
}

void AtlasSceneViewport::frame_location() {
  home_framing_ = compute_home_framing();
  apply_framing(home_framing_);
  place_walk_eye(nullptr);
}

void AtlasSceneViewport::place_walk_eye(const SceneLocationLink* link) {
  Vec3 spot = walk_start_position(sites_, surroundings_);
  if (link && link->has_walk_pos && point_clear_of_sites(link->walk_x, link->walk_z, sites_)) {
    spot = {link->walk_x, 0.0, link->walk_z};
  }
  camera_.walk_pos = {spot.x, camera_.eye_height, spot.z};
}

void AtlasSceneViewport::keep_walk_eye_clear() {
  if (point_clear_of_sites(camera_.walk_pos.x, camera_.walk_pos.z, sites_)) return;
  place_walk_eye(nullptr);
}

int AtlasSceneViewport::rejected_model_count() const {
  int n = 0;
  for (std::size_t i = 0; i < site_models_.size() && i < sites_.size(); ++i) {
    if (sites_[i].placed && site_models_[i].rejected) ++n;
  }
  return n;
}

int AtlasSceneViewport::unreadable_model_count() const {
  int n = 0;
  for (std::size_t i = 0; i < site_models_.size() && i < sites_.size(); ++i) {
    if (sites_[i].placed && site_models_[i].unreadable) ++n;
  }
  return n;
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
    const double dy = sm.fit.height_m * 0.5 - eye.y;
    const double dz = sites_[i].south_m - eye.z;
    out[i] = scene_glb_lod(std::sqrt(dx * dx + dy * dy + dz * dz), sm.fit.radius_m,
                           lod.building_lod, sm.lods);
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
  rebuild_breadcrumbs();  // the highlighted crumb follows the level (Street / Scene)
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
    fallback_footprints_.clear();  // kind table for the freshly loaded sites
    const auto wm = resolve_world_map();
    if (!wm.empty()) load_world_map_sites(wm, region_id_.toStdString(), sites_);
  }
  place_buildings(sites_, u_, v_);
  prune_selection_and_hover();
  refresh_layout();
  update_focus_controls();
}

QString AtlasSceneViewport::hud_text(int max_line_px) const {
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
  // Line 3: where the footprints came from, then the overlap report (the on-screen signal
  // that replaced shrink-to-fit). Listed pairs drop to "+N more" until the line fits.
  const QString sources =
      QString::fromStdString(describe_footprint_sources(count_footprint_sources(sites_)));
  const int rejected = rejected_model_count();
  const int unreadable = unreadable_model_count();
  QString problems;
  if (rejected > 0) problems += QStringLiteral(" · %1 model too big (box)").arg(rejected);
  if (unreadable > 0) problems += QStringLiteral(" · %1 model unreadable (box)").arg(unreadable);
  QString layout = sources + problems;
  if (!overlaps_.empty()) {
    hud_label_->ensurePolished();  // the style sheet sets the HUD font
    const QFontMetrics fm(hud_label_->font());
    for (std::size_t listed = std::max<std::size_t>(overlaps_.size(), 1);; --listed) {
      layout = sources + problems;
      layout += QStringLiteral(" · ") + QString::fromStdString(describe_overlaps(overlaps_, listed));
      if (max_line_px <= 0 || listed <= 1 || fm.horizontalAdvance(layout) <= max_line_px) break;
    }
    if (max_line_px > 0 && fm.horizontalAdvance(layout) > max_line_px) {
      // Still too long with one pair: drop the source counts, keep the pair and its depth.
      layout = QString::fromStdString(describe_overlaps(overlaps_, 1));
    }
  }
  return QStringLiteral("Street scene · %1 bldgs · %2 · %3 props · %4\n"
                        "eye(%5, %6, %7) · yaw %8° pitch %9° · "
                        "WASD · Drag: %10 · [ ]: focus · F: all · I: HUD · Tab · Esc\n%11")
      .arg(placed_building_count())
      .arg(models, QString::number(static_cast<int>(surroundings_.size())),
           QString::fromStdString(lod.label),
           QString::number(eye.x, 'f', 1),
           QString::number(eye.y, 'f', 1),
           QString::number(eye.z, 'f', 1),
           QString::number(camera_.yaw_deg, 'f', 0),
           QString::number(camera_.pitch_deg, 'f', 0),
           is_walk ? QStringLiteral("look") : QStringLiteral("orbit"),
           layout);
}

int AtlasSceneViewport::hud_line_budget_px() const {
  // Viewport width less the outer layout margins (10 + 10) and the label's padding and
  // border (8 + 8 + 1 + 1), with a little slack.
  return std::max(120, width() - 44);
}

void AtlasSceneViewport::update_hud_labels() {
  const bool is_walk = (camera_.mode == CameraMode::Walk);
  mode_btn_->setText(is_walk ? QStringLiteral("Mode: Walk") : QStringLiteral("Mode: Orbit"));
  hud_label_->setText(hud_text(hud_line_budget_px()));
  hud_label_->setMaximumWidth(std::max(120, width() - 20));
}

void AtlasSceneViewport::update_focus_controls() {
  const bool has_buildings = placed_building_count() > 0;
  if (focus_prev_btn_) focus_prev_btn_->setVisible(has_buildings);
  if (focus_btn_) {
    focus_btn_->setVisible(has_buildings);
    if (!has_buildings) {
      focus_btn_->setText(QStringLiteral("Focus"));
      focus_btn_->setStyleSheet(QString());
    } else if (!selected_site_id_.isEmpty()) {
      QString label = selected_site_id_;
      const std::string want = selected_site_id_.toStdString();
      for (const auto& s : sites_) {
        if (s.placed && s.id == want && !s.title.empty()) {
          label = QString::fromStdString(s.title);
          break;
        }
      }
      if (label.size() > 18) label = label.left(17) + QStringLiteral("…");
      focus_btn_->setText(QStringLiteral("Focus: %1").arg(label));
      focus_btn_->setStyleSheet(velvet_active_pill_style());
    } else {
      focus_btn_->setText(QStringLiteral("Focus"));
      focus_btn_->setStyleSheet(QString());
    }
  }
  if (focus_next_btn_) focus_next_btn_->setVisible(has_buildings);
}

void AtlasSceneViewport::update_hud_toggle_style() {
  if (!hud_btn_) return;
  hud_btn_->setStyleSheet(hud_visible_ ? velvet_active_pill_style() : velvet_muted_toggle_style());
}

void AtlasSceneViewport::prune_selection_and_hover() {
  building_hits_.clear();
  hovered_site_id_.clear();
  if (!selected_site_id_.isEmpty()) {
    const std::string want = selected_site_id_.toStdString();
    bool found = false;
    for (const auto& s : sites_) {
      if (s.placed && s.id == want) {
        found = true;
        break;
      }
    }
    if (!found) selected_site_id_.clear();
  }
}

void AtlasSceneViewport::set_hud_visible(bool visible) {
  if (hud_visible_ == visible && hud_label_ && !hud_label_->isHidden() == visible) return;
  hud_visible_ = visible;
  if (hud_label_) hud_label_->setVisible(visible);
  update_hud_toggle_style();
  update();
}

bool AtlasSceneViewport::focus_site(const std::string& site_id) {
  const BuildingSite* target_site = nullptr;
  for (const auto& s : sites_) {
    if (s.placed && s.id == site_id) {
      target_site = &s;
      break;
    }
  }
  if (!target_site) return false;
  const double aspect = (width() > 1 && height() > 1)
                            ? static_cast<double>(width()) / static_cast<double>(height())
                            : 1.6;
  const SceneFraming framing =
      frame_site(*target_site, camera_.fov_y_deg, aspect, camera_.yaw_deg);
  const bool mode_changed = (camera_.mode != CameraMode::Orbit);
  camera_.mode = CameraMode::Orbit;
  apply_framing(framing);
  selected_site_id_ = QString::fromStdString(target_site->id);
  update_focus_controls();
  update_hud_labels();
  if (mode_changed) {
    emit camera_mode_changed(static_cast<int>(camera_.mode));
  }
  emit building_selected(selected_site_id_);
  update();
  return true;
}

bool AtlasSceneViewport::cycle_focused_site(int delta) {
  const int idx = next_placed_site_index(sites_, selected_site_id_.toStdString(), delta);
  if (idx < 0 || static_cast<std::size_t>(idx) >= sites_.size()) return false;
  return focus_site(sites_[static_cast<std::size_t>(idx)].id);
}

int AtlasSceneViewport::hit_test_building(const QPointF& pos) const {
  if (top_bar_ && !top_bar_->isHidden() && top_bar_->geometry().contains(pos.toPoint())) {
    return -1;
  }
  if (hud_label_ && hud_visible_ && !hud_label_->isHidden() &&
      hud_label_->geometry().contains(pos.toPoint())) {
    return -1;
  }
  if (!building_hits_.empty()) {
    for (auto it = building_hits_.rbegin(); it != building_hits_.rend(); ++it) {
      if (it->site_index >= sites_.size() || !sites_[it->site_index].placed) continue;
      if (it->rect.adjusted(-3.0, -3.0, 3.0, 3.0).contains(pos)) {
        return static_cast<int>(it->site_index);
      }
    }
    return -1;
  }
  // Fallback before the first paintEvent: project placed footprint boxes in painter order.
  const double w = static_cast<double>(width());
  const double h = static_cast<double>(height());
  if (w <= 1.0 || h <= 1.0) return -1;
  std::vector<std::size_t> placed_idx;
  std::vector<Aabb2> boxes;
  for (std::size_t i = 0; i < sites_.size(); ++i) {
    if (!sites_[i].placed) continue;
    placed_idx.push_back(i);
    boxes.push_back(site_aabb(sites_[i]));
  }
  if (placed_idx.empty()) return -1;
  const Vec3 eye = camera_.eye_position();
  const std::vector<std::size_t> order = painter_order(boxes, eye.x, eye.z);
  for (auto it = order.rbegin(); it != order.rend(); ++it) {
    const std::size_t si = placed_idx[*it];
    const BuildingSite& s = sites_[si];
    const Aabb2 b = boxes[*it];
    const double top_y = std::max(1.0, s.footprint.height_m);
    double min_x = std::numeric_limits<double>::infinity();
    double min_y = std::numeric_limits<double>::infinity();
    double max_x = -std::numeric_limits<double>::infinity();
    double max_y = -std::numeric_limits<double>::infinity();
    bool any = false;
    for (double x : {b.min_x, b.max_x}) {
      for (double y : {0.0, top_y}) {
        for (double z : {b.min_z, b.max_z}) {
          const ProjectedPoint pp = camera_.project({x, y, z}, w, h);
          if (!pp.visible) continue;
          min_x = std::min(min_x, pp.x);
          min_y = std::min(min_y, pp.y);
          max_x = std::max(max_x, pp.x);
          max_y = std::max(max_y, pp.y);
          any = true;
        }
      }
    }
    if (!any) continue;
    const QRectF r = QRectF(QPointF(min_x, min_y), QPointF(max_x, max_y))
                         .normalized()
                         .intersected(QRectF(0.0, 0.0, w, h));
    if (!r.isEmpty() && r.adjusted(-3.0, -3.0, 3.0, 3.0).contains(pos)) {
      return static_cast<int>(si);
    }
  }
  return -1;
}

void AtlasSceneViewport::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  update_hud_labels();  // the overlap line is fitted to the width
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
  // Walk: the link's eye position when it is outside every footprint, else the street
  // corner (never the fixed default spot, which real-size buildings now cover).
  place_walk_eye(&link);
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
  if (camera_.mode == CameraMode::Walk) {
    link.has_walk_pos = true;
    link.walk_x = camera_.walk_pos.x;
    link.walk_z = camera_.walk_pos.z;
  }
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
  place_walk_eye(nullptr);  // camera_.reset() put it on the old fixed spot (0, 1.7, 14)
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

  // A quad that crosses the near plane is clipped in 3D first: project() has no screen
  // position for a point behind the eye, and using one smeared the street-corner pad and
  // paths across the view when the eye stood on or over them (Walk on the pad, far entries).
  const Vec3 clip_eye = camera_.eye_position();
  const Vec3 clip_fwd = camera_.forward_vector();
  const double clip_near = camera_.near_plane + 1e-3;
  auto fill_quad = [&](const Vec3& a, const Vec3& b, const Vec3& c, const Vec3& d, const QColor& col,
                       QRectF* bounds_acc = nullptr) {
    const Vec3 in[4] = {a, b, c, d};
    double dist[4];
    bool any_in = false;
    bool all_in = true;
    for (int k = 0; k < 4; ++k) {
      dist[k] = (in[k].x - clip_eye.x) * clip_fwd.x + (in[k].y - clip_eye.y) * clip_fwd.y +
                (in[k].z - clip_eye.z) * clip_fwd.z - clip_near;
      any_in = any_in || dist[k] >= 0.0;
      all_in = all_in && dist[k] >= 0.0;
    }
    if (!any_in) return;
    QPolygonF poly;
    auto emit_pt = [&](const Vec3& v) {
      const ProjectedPoint pp = camera_.project(v, w, h);
      poly << QPointF(pp.x, pp.y);
    };
    for (int k = 0; k < 4; ++k) {
      const int n = (k + 1) % 4;
      if (dist[k] >= 0.0) emit_pt(in[k]);
      if (!all_in && (dist[k] >= 0.0) != (dist[n] >= 0.0)) {
        const double t = dist[k] / (dist[k] - dist[n]);
        emit_pt({in[k].x + (in[n].x - in[k].x) * t, in[k].y + (in[n].y - in[k].y) * t,
                 in[k].z + (in[n].z - in[k].z) * t});
      }
    }
    if (poly.size() < 3) return;
    p.setBrush(col);
    p.setPen(QPen(col.darker(130), 1.0));
    p.drawPolygon(poly);
    if (bounds_acc) merge_rect(*bounds_acc, poly.boundingRect());
  };

  // Box of size bw (local X) × bh × bd (local Z) on the ground at (cx, cz), turned by yaw_deg
  // with the BuildingSite convention (yaw 90 lays the local Z / depth axis along +X).
  auto draw_box = [&](double cx, double y0, double cz, double bw, double bh, double bd,
                      const QColor& col, double yaw_deg, QRectF* bounds_acc = nullptr) {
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
      fill_quad(f.a, f.b, f.c, f.d, col.lighter(shade), bounds_acc);
      ++i;
    }
  };

  // Ground layer: the pad and paths lie flat on the street, under everything that stands.
  if (lod.show_surroundings) {
    for (const auto& piece : surroundings_) {
      if (piece.kind != SurroundingKind::Ground && piece.kind != SurroundingKind::Path) continue;
      draw_box(piece.x, piece.y, piece.z, piece.w, piece.h, piece.d, surrounding_color(piece.kind),
               piece.yaw_deg);
    }
  }

  last_frame_triangles_ = 0;
  building_hits_.clear();
  const Vec3 eye = camera_.eye_position();

  // Standing objects (buildings, lamp, crates, curb, pavement, drain) in one painter's order
  // from their ground boxes, so a prop in front of a wall is drawn over the wall.
  struct Solid {
    bool building = false;
    std::size_t index = 0;
  };
  std::vector<Solid> solids;
  std::vector<Aabb2> solid_boxes;
  if (lod.show_buildings) {
    for (std::size_t i = 0; i < sites_.size(); ++i) {
      if (!sites_[i].placed) continue;
      solids.push_back({true, i});
      solid_boxes.push_back(site_aabb(sites_[i]));
    }
  }
  if (lod.show_surroundings) {
    for (std::size_t k = 0; k < surroundings_.size(); ++k) {
      const SurroundingPiece& piece = surroundings_[k];
      if (piece.kind == SurroundingKind::Ground || piece.kind == SurroundingKind::Path) continue;
      Aabb2 box = piece_aabb(piece);
      if (piece.kind == SurroundingKind::Lamp) {  // the head is wider than the post
        box = {std::min(box.min_x, piece.x - 0.14), std::min(box.min_z, piece.z - 0.14),
               std::max(box.max_x, piece.x + 0.14), std::max(box.max_z, piece.z + 0.14)};
      }
      solids.push_back({false, k});
      solid_boxes.push_back(box);
    }
  }
  const std::vector<std::size_t> order = painter_order(solid_boxes, eye.x, eye.z);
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
  auto draw_glb = [&](const BuildingSite& site, const SiteModel& sm, int level,
                      QRectF& out_bounds, int& out_mesh_tris) -> bool {
    if (level < 0 || !sm.mesh_ok) return false;
    const auto mesh = mesh_for(sm.lods.levels[level]);
    if (!mesh) return false;
    // Same transform for every LOD (they share the model origin), 1:1 metres.
    const ModelPlacement place = model_placement(site, sm.fit);
    const bool eye_above_ground = eye.y > 0.0;
    const std::size_t ntri = mesh->tri_material.size();
    out_mesh_tris = static_cast<int>(ntri);
    tris.clear();
    tris.reserve(ntri);
    double min_x = std::numeric_limits<double>::infinity();
    double min_y = std::numeric_limits<double>::infinity();
    double max_x = -std::numeric_limits<double>::infinity();
    double max_y = -std::numeric_limits<double>::infinity();
    const float* pos = mesh->positions.data();
    for (std::size_t t = 0; t < ntri; ++t) {
      double wx[3], wy[3], wz[3];
      for (int k = 0; k < 3; ++k) {
        const float* v = pos + t * 9 + static_cast<std::size_t>(k) * 3;
        const Vec3 w = place.apply(v[0], v[1], v[2]);
        wx[k] = w.x;
        wy[k] = w.y;
        wz[k] = w.z;
      }
      // Wholly below the street (a sunk rock skirt's underside): hidden by the ground.
      if (eye_above_ground && wy[0] < -0.02 && wy[1] < -0.02 && wy[2] < -0.02) continue;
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
      for (int k = 0; k < 3; ++k) {
        min_x = std::min(min_x, st.pts[k].x());
        min_y = std::min(min_y, st.pts[k].y());
        max_x = std::max(max_x, st.pts[k].x());
        max_y = std::max(max_y, st.pts[k].y());
      }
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
    if (!tris.empty()) {
      out_bounds = QRectF(QPointF(min_x, min_y), QPointF(max_x, max_y)).normalized();
    }
    last_frame_triangles_ += static_cast<int>(tris.size());
    return true;
  };

  // Building labels go on top of everything, after the geometry.
  struct Label {
    Vec3 at;
    QString text;
    QColor col;
    std::size_t site = 0;
  };
  std::vector<Label> labels;
  const QRectF viewport_rect(0.0, 0.0, w, h);

  for (const std::size_t oi : order) {
    const Solid& solid = solids[oi];
    if (!solid.building) {
      const SurroundingPiece& piece = surroundings_[solid.index];
      draw_box(piece.x, piece.y, piece.z, piece.w, piece.h, piece.d, surrounding_color(piece.kind),
               piece.yaw_deg);
      if (piece.kind == SurroundingKind::Lamp) {
        draw_box(piece.x, piece.y + piece.h, piece.z, 0.28, 0.22, 0.28, QColor(220, 140, 48),
                 piece.yaw_deg);
      }
      continue;
    }
    const std::size_t si = solid.index;
    const BuildingSite* s = &sites_[si];
    QRectF screen_bounds;
    int mesh_tris = 0;
    if (si < site_models_.size() &&
        draw_glb(*s, site_models_[si], lod_choice[si], screen_bounds, mesh_tris)) {
      const QRectF clipped = screen_bounds.intersected(viewport_rect);
      if (!clipped.isEmpty()) {
        building_hits_.push_back({si, clipped, lod_choice[si], mesh_tris});
      }
      labels.push_back({{s->east_m, site_models_[si].fit.height_m + 0.6, s->south_m},
                        QString::fromStdString(s->title), QColor(238, 226, 210), si});
      continue;
    }
    // Box fallback (no readable GLB): walls inset, roof eaves at the footprint edge, so the
    // box stays inside the same footprint the overlap check and the props use.
    const QColor stone = kind_masonry(s->kind);
    const double wall_h = s->footprint.height_m * 0.72;
    const double wall_x = s->footprint.east_m * 0.94;
    const double wall_z = s->footprint.south_m * 0.94;
    draw_box(s->east_m, 0.0, s->south_m, wall_x, wall_h, wall_z, stone, 0.0, &screen_bounds);
    if (lod.building_lod <= 1) {
      const QColor slate(28, 36, 48);
      draw_box(s->east_m, wall_h, s->south_m, s->footprint.east_m, s->footprint.height_m * 0.28,
               s->footprint.south_m, slate, 0.0, &screen_bounds);
    }
    if (lod.building_lod == 0) {
      const double zf = s->south_m + wall_z * 0.5 + 0.04;
      draw_box(s->east_m - wall_x * 0.22, 0.25, zf, 1.4, 2.4, 0.12, QColor(72, 42, 22), 0.0,
               &screen_bounds);
      draw_box(s->east_m + wall_x * 0.18, 1.15, zf, 1.1, 1.5, 0.10, QColor(210, 96, 32), 0.0,
               &screen_bounds);
      draw_box(s->east_m + wall_x * 0.18, 4.05, zf, 1.1, 1.5, 0.10, QColor(122, 48, 18), 0.0,
               &screen_bounds);
    }
    const QRectF clipped = screen_bounds.intersected(viewport_rect);
    if (!clipped.isEmpty()) {
      building_hits_.push_back({si, clipped, -1, 0});
    }
    labels.push_back({{s->east_m, s->footprint.height_m + 0.6, s->south_m},
                      QString::fromStdString(s->title), QColor(226, 232, 240), si});
  }

  // Hover & selection highlights (ground footprint halo + crisp 2D corner brackets).
  auto draw_building_highlight = [&](const BuildingScreenHit& hit, bool selected) {
    const BuildingSite& s = sites_[hit.site_index];
    const Aabb2 box = site_aabb(s);
    const double pad = selected ? 0.35 : 0.25;
    const double hy = 0.08;
    const Vec3 c0{box.min_x - pad, hy, box.min_z - pad};
    const Vec3 c1{box.max_x + pad, hy, box.min_z - pad};
    const Vec3 c2{box.max_x + pad, hy, box.max_z + pad};
    const Vec3 c3{box.min_x - pad, hy, box.max_z + pad};
    if (selected) {
      const QPen glow_pen(QColor(229, 178, 84, 110), 5.0);
      draw_line(c0, c1, glow_pen);
      draw_line(c1, c2, glow_pen);
      draw_line(c2, c3, glow_pen);
      draw_line(c3, c0, glow_pen);
      const QPen gold_pen(QColor(246, 211, 123, 240), 2.2);
      draw_line(c0, c1, gold_pen);
      draw_line(c1, c2, gold_pen);
      draw_line(c2, c3, gold_pen);
      draw_line(c3, c0, gold_pen);
    } else {
      const QPen hover_pen(QColor(240, 226, 208, 190), 1.8);
      draw_line(c0, c1, hover_pen);
      draw_line(c1, c2, hover_pen);
      draw_line(c2, c3, hover_pen);
      draw_line(c3, c0, hover_pen);
    }
    const QRectF r = hit.rect.adjusted(-3.0, -3.0, 3.0, 3.0).intersected(viewport_rect.adjusted(4, 4, -4, -4));
    if (r.width() >= 12.0 && r.height() >= 12.0) {
      const double arm = std::clamp(std::min(r.width(), r.height()) * 0.16, 8.0, 18.0);
      p.save();
      p.setBrush(Qt::NoBrush);
      p.setPen(selected ? QPen(QColor(246, 211, 123, 235), 2.2, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin)
                        : QPen(QColor(229, 178, 84, 185), 1.6, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
      // Top-left, top-right, bottom-right, bottom-left corner brackets.
      p.drawLine(QPointF(r.left(), r.top() + arm), QPointF(r.left(), r.top()));
      p.drawLine(QPointF(r.left(), r.top()), QPointF(r.left() + arm, r.top()));
      p.drawLine(QPointF(r.right() - arm, r.top()), QPointF(r.right(), r.top()));
      p.drawLine(QPointF(r.right(), r.top()), QPointF(r.right(), r.top() + arm));
      p.drawLine(QPointF(r.right(), r.bottom() - arm), QPointF(r.right(), r.bottom()));
      p.drawLine(QPointF(r.right(), r.bottom()), QPointF(r.right() - arm, r.bottom()));
      p.drawLine(QPointF(r.left() + arm, r.bottom()), QPointF(r.left(), r.bottom()));
      p.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.left(), r.bottom() - arm));
      p.restore();
    }
  };

  const std::string sel_std = selected_site_id_.toStdString();
  const std::string hov_std = hovered_site_id_.toStdString();
  for (const auto& hit : building_hits_) {
    const std::string& sid = sites_[hit.site_index].id;
    if (!hov_std.empty() && sid == hov_std && sid != sel_std) {
      draw_building_highlight(hit, false);
    }
  }
  for (const auto& hit : building_hits_) {
    const std::string& sid = sites_[hit.site_index].id;
    if (!sel_std.empty() && sid == sel_std) {
      draw_building_highlight(hit, true);
    }
  }

  const Vec3 label_eye = camera_.eye_position();
  for (const Label& label : labels) {
    const ProjectedPoint at = camera_.project(label.at, w, h);
    if (!at.visible) continue;
    // No depth buffer: a roof label behind a nearer building would print on its facade.
    if (point_hidden_by_sites(label_eye, label.at, sites_, label.site)) continue;
    const std::string& sid = sites_[label.site].id;
    const bool is_selected = !sel_std.empty() && sid == sel_std;
    const bool is_hovered = !hov_std.empty() && sid == hov_std;
    if (is_selected || is_hovered) {
      p.save();
      QFont f = p.font();
      f.setPointSize(9);
      f.setWeight(is_selected ? QFont::DemiBold : QFont::Medium);
      p.setFont(f);
      const QFontMetrics fm(f);
      const double tw = static_cast<double>(fm.horizontalAdvance(label.text));
      const double th = static_cast<double>(fm.height());
      const QRectF pill(at.x - tw * 0.5 - 7.0, at.y - th - 4.0, tw + 14.0, th + 6.0);
      p.setBrush(is_selected ? QColor(36, 24, 15, 228) : QColor(24, 17, 13, 210));
      p.setPen(QPen(is_selected ? QColor(229, 178, 84, 240) : QColor(140, 106, 74, 210),
                    is_selected ? 1.3 : 1.0));
      p.drawRoundedRect(pill, 5.0, 5.0);
      p.setPen(is_selected ? QColor(251, 226, 161) : QColor(248, 236, 220));
      p.drawText(pill, Qt::AlignCenter, label.text);
      p.restore();
    } else {
      p.setPen(QColor(16, 11, 8, 175));
      p.drawText(QPointF(at.x - 39.0, at.y + 1.0), label.text);
      p.setPen(label.col);
      p.drawText(QPointF(at.x - 40.0, at.y), label.text);
    }
  }

  paint_compass_pill(p, w);
  paint_hover_pill(p, w, h);
}

void AtlasSceneViewport::paint_compass_pill(QPainter& p, double w) const {
  const QString heading = QString::fromStdString(format_compass_heading(camera_.yaw_deg));
  p.save();
  QFont f = p.font();
  f.setFamily(QStringLiteral("monospace"));
  f.setPointSize(9);
  f.setWeight(QFont::DemiBold);
  p.setFont(f);
  const QFontMetrics fm(f);

  const double dial_d = 16.0;
  const double pad_x = 9.0;
  const double gap = 7.0;
  const double text_w = static_cast<double>(fm.horizontalAdvance(heading));
  const double pill_w = pad_x + dial_d + gap + text_w + pad_x;
  const double pill_h = std::max(26.0, static_cast<double>(fm.height()) + 10.0);

  const double top_y = (top_bar_ && top_bar_->height() > 0)
                           ? static_cast<double>(top_bar_->geometry().bottom()) + 8.0
                           : 52.0;
  const QRectF pill(w - pill_w - 10.0, top_y, pill_w, pill_h);

  p.setBrush(QColor(24, 17, 13, 218));
  p.setPen(QPen(QColor(78, 55, 41, 230), 1.0));
  p.drawRoundedRect(pill, 7.0, 7.0);

  // Miniature compass dial with north needle rotated relative to camera yaw.
  const QPointF dial_c(pill.left() + pad_x + dial_d * 0.5, pill.center().y());
  p.setBrush(QColor(34, 24, 18, 220));
  p.setPen(QPen(QColor(140, 106, 74, 200), 1.0));
  p.drawEllipse(dial_c, dial_d * 0.5, dial_d * 0.5);

  p.save();
  p.translate(dial_c);
  p.rotate(-normalize_heading_deg(camera_.yaw_deg));
  QPolygonF north_tip;
  north_tip << QPointF(0.0, -5.8) << QPointF(2.5, 0.4) << QPointF(-2.5, 0.4);
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(246, 211, 123));
  p.drawPolygon(north_tip);
  QPolygonF south_tail;
  south_tail << QPointF(0.0, 5.2) << QPointF(2.0, 0.4) << QPointF(-2.0, 0.4);
  p.setBrush(QColor(130, 102, 82));
  p.drawPolygon(south_tail);
  p.restore();

  const QRectF text_rect(pill.left() + pad_x + dial_d + gap, pill.top(), text_w + 2.0, pill_h);
  p.setPen(QColor(240, 226, 208));
  p.drawText(text_rect, Qt::AlignVCenter | Qt::AlignLeft, heading);
  p.restore();
}

void AtlasSceneViewport::paint_hover_pill(QPainter& p, double w, double h) const {
  if (hovered_site_id_.isEmpty()) return;
  const std::string want = hovered_site_id_.toStdString();
  const BuildingScreenHit* hit = nullptr;
  for (const auto& bh : building_hits_) {
    if (bh.site_index < sites_.size() && sites_[bh.site_index].id == want) {
      hit = &bh;
      break;
    }
  }
  if (!hit) return;

  const BuildingSite& site = sites_[hit->site_index];
  const SiteModel* sm = (hit->site_index < site_models_.size()) ? &site_models_[hit->site_index] : nullptr;

  const QString title = site.title.empty() ? QString::fromStdString(site.id)
                                           : QString::fromStdString(site.title);
  const QString id_q = QString::fromStdString(site.id);
  QString line1 = title;
  if (!id_q.isEmpty() && title.compare(id_q, Qt::CaseInsensitive) != 0) {
    line1 += QStringLiteral("  [%1]").arg(id_q);
  }

  QStringList parts;
  if (!site.kind.empty()) parts << QString::fromStdString(site.kind);
  if (sm && sm->mesh_ok && hit->lod_level >= 0) {
    parts << QStringLiteral("LOD%1").arg(hit->lod_level);
    if (hit->triangles > 0) {
      parts << QStringLiteral("%1 tris").arg(hit->triangles);
    }
    const std::string prov = ab::provenance_label(sm->provenance);
    if (!prov.empty()) parts << QString::fromStdString(prov);
  } else {
    parts << QStringLiteral("Box");
    QString src = QString::fromStdString(footprint_source_id(site.footprint_source));
    if (sm && sm->unreadable) {
      src += QStringLiteral(" (unreadable)");
    } else if (sm && sm->rejected) {
      src += QStringLiteral(" (too big)");
    }
    parts << src;
  }
  const QString line2 = parts.join(QStringLiteral(" · "));

  p.save();
  QFont f1 = p.font();
  f1.setPointSize(9);
  f1.setWeight(QFont::DemiBold);
  QFont f2 = p.font();
  f2.setFamily(QStringLiteral("monospace"));
  f2.setPointSize(8);

  const QFontMetrics fm1(f1);
  const QFontMetrics fm2(f2);
  const double pad_x = 10.0;
  const double pad_y = 6.0;
  const double gap_y = 3.0;
  const double pill_w =
      std::max(static_cast<double>(fm1.horizontalAdvance(line1)),
               static_cast<double>(fm2.horizontalAdvance(line2))) +
      pad_x * 2.0;
  const double pill_h = static_cast<double>(fm1.height() + fm2.height()) + gap_y + pad_y * 2.0;

  const double top_min = (top_bar_ && top_bar_->height() > 0)
                             ? static_cast<double>(top_bar_->geometry().bottom()) + 8.0
                             : 52.0;
  const double bottom_reserve =
      (hud_label_ && hud_visible_ && !hud_label_->isHidden() && hud_label_->height() > 0)
          ? static_cast<double>(hud_label_->height()) + 16.0
          : 12.0;

  double px = hit->rect.center().x() - pill_w * 0.5;
  double py = hit->rect.top() - pill_h - 12.0;
  if (py < top_min) {
    py = std::min(hit->rect.bottom() + 10.0, h - bottom_reserve - pill_h);
  }
  px = std::clamp(px, 12.0, std::max(12.0, w - pill_w - 12.0));
  py = std::clamp(py, top_min, std::max(top_min, h - bottom_reserve - pill_h));

  const QRectF pill(px, py, pill_w, pill_h);
  p.setBrush(QColor(24, 17, 13, 234));
  p.setPen(QPen(QColor(229, 178, 84, 225), 1.1));
  p.drawRoundedRect(pill, 6.0, 6.0);

  p.setFont(f1);
  p.setPen(QColor(251, 226, 161));
  const QRectF r1(pill.left() + pad_x, pill.top() + pad_y, pill.width() - pad_x * 2.0,
                  static_cast<double>(fm1.height()));
  p.drawText(r1, Qt::AlignLeft | Qt::AlignVCenter, line1);

  p.setFont(f2);
  p.setPen(QColor(224, 206, 186));
  const QRectF r2(pill.left() + pad_x, r1.bottom() + gap_y, pill.width() - pad_x * 2.0,
                  static_cast<double>(fm2.height()));
  p.drawText(r2, Qt::AlignLeft | Qt::AlignVCenter, line2);
  p.restore();
}

void AtlasSceneViewport::mousePressEvent(QMouseEvent* event) {
  setFocus(Qt::MouseFocusReason);
  last_mouse_pos_ = event->position();
  press_mouse_pos_ = event->position();
  left_drag_moved_ = false;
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
    if ((pos - press_mouse_pos_).manhattanLength() > 4.0) {
      left_drag_moved_ = true;
    }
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
  const int hit = hit_test_building(pos);
  const QString next_hover =
      (hit >= 0) ? QString::fromStdString(sites_[static_cast<std::size_t>(hit)].id) : QString();
  setCursor(hit >= 0 ? Qt::PointingHandCursor : Qt::ArrowCursor);
  if (next_hover != hovered_site_id_) {
    hovered_site_id_ = next_hover;
    update();
  }
  QWidget::mouseMoveEvent(event);
}

void AtlasSceneViewport::mouseReleaseEvent(QMouseEvent* event) {
  if (dragging_orbit_ || dragging_pan_) {
    const bool was_left_click =
        (event->button() == Qt::LeftButton) && dragging_orbit_ && !left_drag_moved_;
    dragging_orbit_ = false;
    dragging_pan_ = false;
    left_drag_moved_ = false;
    const int hit = hit_test_building(event->position());
    setCursor(hit >= 0 ? Qt::PointingHandCursor : Qt::ArrowCursor);
    if (was_left_click) {
      if (hit >= 0) {
        selected_site_id_ = QString::fromStdString(sites_[static_cast<std::size_t>(hit)].id);
        hovered_site_id_ = selected_site_id_;
        update_focus_controls();
        emit building_selected(selected_site_id_);
        update();
      } else if (!selected_site_id_.isEmpty()) {
        selected_site_id_.clear();
        update_focus_controls();
        emit building_selected(QString());
        update();
      }
    }
    event->accept();
    return;
  }
  QWidget::mouseReleaseEvent(event);
}

void AtlasSceneViewport::mouseDoubleClickEvent(QMouseEvent* event) {
  if (event->button() == Qt::LeftButton) {
    const int hit = hit_test_building(event->position());
    if (hit >= 0) {
      focus_site(sites_[static_cast<std::size_t>(hit)].id);
      event->accept();
      return;
    }
  }
  QWidget::mouseDoubleClickEvent(event);
}

void AtlasSceneViewport::leaveEvent(QEvent* event) {
  if (!hovered_site_id_.isEmpty()) {
    hovered_site_id_.clear();
    if (!dragging_orbit_ && !dragging_pan_) setCursor(Qt::ArrowCursor);
    update();
  }
  QWidget::leaveEvent(event);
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
    case Qt::Key_BracketLeft:
      cycle_focused_site(-1);
      event->accept();
      return;
    case Qt::Key_BracketRight:
      cycle_focused_site(1);
      event->accept();
      return;
    case Qt::Key_I:
      set_hud_visible(!hud_visible_);
      event->accept();
      return;
    case Qt::Key_Tab:
      toggle_camera_mode();
      event->accept();
      return;
    case Qt::Key_F:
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
