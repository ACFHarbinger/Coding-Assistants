#include "dashboard/screens/atlas/buildings/atlas_building_viewer.hpp"

#include <QCloseEvent>
#include <QColor>
#include <QFont>
#include <QFrame>
#include <QHBoxLayout>
#include <QKeySequence>
#include <QLabel>
#include <QPushButton>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickWidget>
#include <QScrollArea>
#include <QShortcut>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <cstring>
#include <mutex>
#include <utility>
#include <vector>

static void init_atlas_buildings_resources() { Q_INIT_RESOURCE(atlas_buildings); }

namespace rp::dashboard::atlas_buildings {
namespace {

constexpr float kPiF = 3.14159265358979323846f;
constexpr double kFlyDurationMs = 280.0;

struct VertexPN {
  float x, y, z;
  float nx, ny, nz;
};

void push_quad(std::vector<VertexPN>& verts, const QVector3D& a, const QVector3D& b,
               const QVector3D& c, const QVector3D& d, const QVector3D& n) {
  const VertexPN va{a.x(), a.y(), a.z(), n.x(), n.y(), n.z()};
  const VertexPN vb{b.x(), b.y(), b.z(), n.x(), n.y(), n.z()};
  const VertexPN vc{c.x(), c.y(), c.z(), n.x(), n.y(), n.z()};
  const VertexPN vd{d.x(), d.y(), d.z(), n.x(), n.y(), n.z()};
  verts.push_back(va);
  verts.push_back(vb);
  verts.push_back(vc);
  verts.push_back(va);
  verts.push_back(vc);
  verts.push_back(vd);
}

QString pill_btn_style(bool active, const QString& active_bg = "#3d2914",
                       const QString& active_border = "#d9a74a",
                       const QString& active_fg = "#fbe2a1") {
  if (active) {
    return QStringLiteral(
               "QPushButton { background: %1; color: %3; border: 1px solid %2; "
               "border-radius: 7px; padding: 4px 11px; font-weight: 600; font-size: 11px; }"
               "QPushButton:hover { background: #4c331a; }")
        .arg(active_bg, active_border, active_fg);
  }
  return QStringLiteral(
      "QPushButton { background: #211813; color: #d8c7b5; border: 1px solid #4a3527; "
      "border-radius: 7px; padding: 4px 11px; font-size: 11px; }"
      "QPushButton:hover { background: #2e221b; border-color: #8c6a4a; color: #f6e7d4; }"
      "QPushButton:disabled { color: #6e5c4e; border-color: #32241c; }");
}

QString conf_chip_style(const QString& raw_conf) {
  const QString c = raw_conf.trimmed().toLower();
  if (c == QStringLiteral("overseer") || c == QStringLiteral("overseer_reviewed")) {
    return QStringLiteral(
        "background: #3a2b12; color: #f6d37b; border: 1px solid #d9a74a; "
        "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 600;");
  }
  if (c == QStringLiteral("drafted")) {
    return QStringLiteral(
        "background: #152d36; color: #8ee2f7; border: 1px dashed #48b6d4; "
        "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 600;");
  }
  if (c == QStringLiteral("inferred")) {
    return QStringLiteral(
        "background: #3b2312; color: #f7ba74; border: 1px dashed #e38b3b; "
        "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 600;");
  }
  return QStringLiteral(
      "background: #2d2220; color: #d4c3b3; border: 1px dashed #8c7565; "
      "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 600;");
}

QString provenance_pill_style(ProvenanceKind kind) {
  switch (kind) {
    case ProvenanceKind::RepoCleared:
      return QStringLiteral(
          "background: #172e25; color: #8ae6c1; border: 1px solid #3e9b78; "
          "border-radius: 7px; padding: 2px 9px; font-size: 10px; font-weight: 600;");
    case ProvenanceKind::StagedPreview:
      return QStringLiteral(
          "background: #241a33; color: #d6b8ff; border: 1px dashed #9a6fe0; "
          "border-radius: 7px; padding: 2px 9px; font-size: 10px; font-weight: 600;");
    case ProvenanceKind::NcInternalOnly:
    case ProvenanceKind::Unknown:
      break;
  }
  return QStringLiteral(
      "background: #362212; color: #f7ba74; border: 1px dashed #e38b3b; "
      "border-radius: 7px; padding: 2px 9px; font-size: 10px; font-weight: 600;");
}

QString format_metres(double m) {
  return QStringLiteral("%1 m").arg(m, 0, 'f', m < 10.0 ? 2 : 1);
}

QString format_bytes(std::uint64_t b) {
  if (b >= 1024ull * 1024ull) {
    return QStringLiteral("%1 MB").arg(static_cast<double>(b) / (1024.0 * 1024.0), 0, 'f', 2);
  }
  if (b >= 1024ull) return QStringLiteral("%1 KB").arg(static_cast<double>(b) / 1024.0, 0, 'f', 1);
  return QStringLiteral("%1 B").arg(b);
}

QString format_tris(int tris) {
  if (tris <= 0) return {};
  if (tris >= 1000) {
    return QStringLiteral("%1k tris").arg(static_cast<double>(tris) / 1000.0, 0, 'f', 1);
  }
  return QStringLiteral("%1 tris").arg(tris);
}

}  // namespace

void register_building_viewer_qml_types() {
  static std::once_flag once;
  std::call_once(once, []() {
    qmlRegisterType<TurntablePlinthGeometry>("RoguePlay.AtlasBuildings3D", 1, 0,
                                             "TurntablePlinthGeometry");
  });
}

// ===========================================================================
// TurntablePlinthGeometry
// ===========================================================================
TurntablePlinthGeometry::TurntablePlinthGeometry(QQuick3DObject* parent)
    : QQuick3DGeometry(parent) {
  rebuild();
}

void TurntablePlinthGeometry::set_radius(float r) {
  const float clamped = std::max(1.0f, r);
  if (std::abs(radius_ - clamped) < 0.01f) return;
  radius_ = clamped;
  rebuild();
  emit geometry_changed();
}

void TurntablePlinthGeometry::set_plinth_y(float y) {
  if (std::abs(plinth_y_ - y) < 0.001f) return;
  plinth_y_ = y;
  rebuild();
  emit geometry_changed();
}

void TurntablePlinthGeometry::rebuild() {
  std::vector<VertexPN> verts;
  const QVector3D up(0.f, 1.f, 0.f);
  const float thick = std::max(0.03f, radius_ * 0.012f);

  auto add_ring = [&](float r, float hw, int segs) {
    const float r0 = std::max(0.05f, r - hw);
    const float r1 = r + hw;
    for (int i = 0; i < segs; ++i) {
      const float a0 = (2.0f * kPiF * static_cast<float>(i)) / static_cast<float>(segs);
      const float a1 = (2.0f * kPiF * static_cast<float>(i + 1)) / static_cast<float>(segs);
      push_quad(verts, QVector3D(r0 * std::cos(a0), plinth_y_, r0 * std::sin(a0)),
                QVector3D(r1 * std::cos(a0), plinth_y_, r1 * std::sin(a0)),
                QVector3D(r1 * std::cos(a1), plinth_y_, r1 * std::sin(a1)),
                QVector3D(r0 * std::cos(a1), plinth_y_, r0 * std::sin(a1)), up);
    }
  };

  add_ring(radius_, thick * 1.35f, 80);
  add_ring(radius_ * 0.72f, thick * 0.75f, 64);
  add_ring(radius_ * 0.40f, thick * 0.65f, 48);

  // 12 radial turntable spokes.
  for (int s = 0; s < 12; ++s) {
    const float a = (2.0f * kPiF * static_cast<float>(s)) / 12.0f;
    const QVector3D dir(std::cos(a), 0.f, std::sin(a));
    const QVector3D perp(-std::sin(a), 0.f, std::cos(a));
    const float hw = thick * 0.45f;
    const QVector3D p0 = dir * (radius_ * 0.12f) + QVector3D(0.f, plinth_y_, 0.f);
    const QVector3D p1 = dir * radius_ + QVector3D(0.f, plinth_y_, 0.f);
    push_quad(verts, p0 - perp * hw, p0 + perp * hw, p1 + perp * hw, p1 - perp * hw, up);
  }

  clear();
  setPrimitiveType(QQuick3DGeometry::PrimitiveType::Triangles);
  setStride(sizeof(VertexPN));
  addAttribute(QQuick3DGeometry::Attribute::PositionSemantic, 0,
               QQuick3DGeometry::Attribute::F32Type);
  addAttribute(QQuick3DGeometry::Attribute::NormalSemantic, 3 * sizeof(float),
               QQuick3DGeometry::Attribute::F32Type);

  QByteArray data(static_cast<qsizetype>(verts.size() * sizeof(VertexPN)), Qt::Uninitialized);
  std::memcpy(data.data(), verts.data(), verts.size() * sizeof(VertexPN));
  setVertexData(data);
  setBounds(QVector3D(-radius_, plinth_y_ - 0.1f, -radius_),
            QVector3D(radius_, plinth_y_ + 0.1f, radius_));
  update();
}

// ===========================================================================
// BuildingViewerController
// ===========================================================================
BuildingViewerController::BuildingViewerController(QObject* parent) : QObject(parent) {
  register_building_viewer_qml_types();
  placeholder_headline_ = QStringLiteral("No 3D building model linked yet");
  placeholder_hint_ = QStringLiteral("$ROGUE_PLAY_DATA/atlas/models/<region>/");
  placeholder_status_ =
      QStringLiteral("Atlas loads local .glb / .gltf files only — never starts Blender or ComfyUI.");

  anim_timer_.setInterval(16);
  connect(&anim_timer_, &QTimer::timeout, this, &BuildingViewerController::on_anim_tick);
}

void BuildingViewerController::load_local_model(const std::filesystem::path& file_path,
                                                const QString& expected_hint) {
  placeholder_hint_ = expected_hint;
  std::string verr;
  if (!validate_local_gltf_path(file_path, {}, &verr)) {
    set_empty_placeholder(QStringLiteral("Unable to load local 3D model"), expected_hint,
                          QString::fromStdString(verr));
    return;
  }

  has_model_ = true;
  model_loaded_ = false;
  model_error_.clear();
  model_source_url_ = QUrl::fromLocalFile(QString::fromStdString(file_path.string()));
  emit source_changed();
  emit model_changed();
}

void BuildingViewerController::set_empty_placeholder(const QString& headline,
                                                     const QString& expected_hint,
                                                     const QString& status_note) {
  has_model_ = false;
  model_loaded_ = false;
  model_error_.clear();
  model_source_url_ = QUrl();
  placeholder_headline_ = headline;
  placeholder_hint_ = expected_hint;
  placeholder_status_ = status_note;
  camera_.frame_bounds({-3.0, 0.0, -3.0}, {3.0, 4.0, 3.0});
  plinth_radius_ = 5.5f;
  plinth_y_ = -0.02f;
  emit source_changed();
  emit model_changed();
  emit camera_changed();
}

void BuildingViewerController::set_lighting_preset(LightingPreset preset) {
  if (preset_ == preset) return;
  preset_ = preset;
  emit shading_changed();
}

void BuildingViewerController::set_wireframe_enabled(bool enabled) {
  if (wireframe_enabled_ == enabled) return;
  wireframe_enabled_ = enabled;
  emit shading_changed();
}

void BuildingViewerController::set_reduced_motion(bool reduced) {
  if (reduced_motion_ == reduced) return;
  reduced_motion_ = reduced;
  if (reduced_motion_) {
    auto_rotate_ = false;
    if (flying_) {
      flying_ = false;
      camera_ = fly_to_;
      emit camera_changed();
    }
    anim_timer_.stop();
  }
  emit motion_changed();
}

void BuildingViewerController::set_auto_rotate(bool enabled) {
  const bool next = enabled && !reduced_motion_;
  if (auto_rotate_ == next) return;
  auto_rotate_ = next;
  if (auto_rotate_) {
    spin_clock_.start();
    frame_clock_.start();
  }
  if (auto_rotate_ && !anim_timer_.isActive()) {
    anim_timer_.start();
  } else if (!auto_rotate_ && !flying_) {
    anim_timer_.stop();
  }
  emit motion_changed();
}

QVector3D BuildingViewerController::cam_pos() const {
  const Vec3 e = camera_.eye_position();
  return QVector3D(static_cast<float>(e.x), static_cast<float>(e.y), static_cast<float>(e.z));
}

void BuildingViewerController::orbitBy(double delta_yaw_deg, double delta_pitch_deg) {
  flying_ = false;
  camera_.orbit_by(delta_yaw_deg, delta_pitch_deg);
  emit camera_changed();
}

void BuildingViewerController::panBy(double dx_pixels, double dy_pixels, double viewport_height) {
  flying_ = false;
  camera_.pan_by(dx_pixels, dy_pixels, viewport_height);
  emit camera_changed();
}

void BuildingViewerController::zoomBy(double scale_factor) {
  flying_ = false;
  camera_.zoom_by(scale_factor);
  emit camera_changed();
}

void BuildingViewerController::resetCamera() {
  TurntableCamera3D dest = camera_;
  dest.reset();
  start_fly_to(dest);
}

void BuildingViewerController::prime_bounds(const Vec3& bmin, const Vec3& bmax) {
  const double span = std::hypot(bmax.x - bmin.x, bmax.z - bmin.z);
  if (!(span > 0.001) || !std::isfinite(span)) return;
  flying_ = false;
  camera_.frame_bounds(bmin, bmax);
  plinth_radius_ = static_cast<float>(std::max(1.5, span * 0.68));
  plinth_y_ = static_cast<float>(bmin.y - 0.02);
  emit model_changed();
  emit camera_changed();
}

void BuildingViewerController::onModelReady(const QVector3D& bounds_min,
                                            const QVector3D& bounds_max) {
  model_loaded_ = true;
  model_error_.clear();

  const Vec3 bmin{bounds_min.x(), bounds_min.y(), bounds_min.z()};
  const Vec3 bmax{bounds_max.x(), bounds_max.y(), bounds_max.z()};
  const double span = std::hypot(bmax.x - bmin.x, bmax.z - bmin.z);
  if (span > 0.001 && std::isfinite(span)) {
    camera_.frame_bounds(bmin, bmax);
    plinth_radius_ = static_cast<float>(std::max(1.5, span * 0.68));
    plinth_y_ = static_cast<float>(bmin.y - 0.02);
  }
  emit model_changed();
  emit camera_changed();
  emit load_finished(true, {});
}

void BuildingViewerController::onModelError(const QString& err) {
  model_loaded_ = false;
  model_error_ = err.isEmpty() ? QStringLiteral("Failed to load glTF model") : err;
  placeholder_headline_ = QStringLiteral("Could not render 3D model");
  placeholder_status_ = model_error_;
  emit model_changed();
  emit load_finished(false, model_error_);
}

void BuildingViewerController::start_fly_to(const TurntableCamera3D& destination) {
  if (reduced_motion_) {
    flying_ = false;
    camera_ = destination;
    emit camera_changed();
    return;
  }
  fly_from_ = camera_;
  fly_to_ = destination;
  flying_ = true;
  fly_clock_.restart();
  if (!anim_timer_.isActive()) anim_timer_.start();
}

void BuildingViewerController::on_anim_tick() {
  bool dirty = false;
  if (flying_) {
    const double t = static_cast<double>(fly_clock_.elapsed()) / kFlyDurationMs;
    camera_ = lerp_turntable(fly_from_, fly_to_, t, reduced_motion_);
    if (t >= 1.0) {
      flying_ = false;
      // Hand back to the turntable without a speed jump.
      if (auto_rotate_) {
        spin_clock_.start();
        frame_clock_.start();
      }
    }
    dirty = true;
  } else if (auto_rotate_ && !reduced_motion_) {
    // Frame-rate independent turntable with a short ease-in (no jump when switched on).
    if (!frame_clock_.isValid()) frame_clock_.start();
    if (!spin_clock_.isValid()) spin_clock_.start();
    const double dt_ms = std::clamp(static_cast<double>(frame_clock_.restart()), 0.0, 50.0);
    const double ramp = std::clamp(static_cast<double>(spin_clock_.elapsed()) / kTurntableEaseInMs, 0.0, 1.0);
    const double ease = ramp * ramp * (3.0 - 2.0 * ramp);  // smoothstep
    camera_.orbit_by(kTurntableDegPerSec * (dt_ms / 1000.0) * ease, 0.0);
    dirty = true;
  }

  if (dirty) emit camera_changed();
  if (!flying_ && !auto_rotate_) anim_timer_.stop();
}

// ===========================================================================
// AtlasBuildingViewerWindow
// ===========================================================================
AtlasBuildingViewerWindow::AtlasBuildingViewerWindow(QWidget* parent)
    : QWidget(parent, Qt::Window),
      data_root_(resolve_default_data_root()),
      override_root_(resolve_models_override_root()) {
  init_atlas_buildings_resources();
  setWindowTitle(QStringLiteral("Rogue Play Atlas — 3D Building Viewer (glTF)"));
  resize(1180, 740);
  setMinimumSize(760, 500);

  controller_ = new BuildingViewerController(this);
  connect(controller_, &BuildingViewerController::shading_changed, this,
          [this]() { sync_controls(); });
  connect(controller_, &BuildingViewerController::motion_changed, this,
          [this]() { sync_controls(); });

  build_ui();
  setup_shortcuts();
  sync_controls();
}

AtlasBuildingViewerWindow::~AtlasBuildingViewerWindow() {
  if (quick_widget_) {
    quick_widget_->setSource(QUrl());
  }
}

void AtlasBuildingViewerWindow::build_ui() {
  setObjectName(QStringLiteral("AtlasBuildingViewerWindow"));
  setStyleSheet(QStringLiteral(
      "QWidget#AtlasBuildingViewerWindow { background: #140f0c; color: #f0e2d0; }"));

  auto* outer = new QHBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  outer->setSpacing(0);

  // --- Left Region Buildings Sidebar (matches U0 mockup 05) ---
  auto* sidebar = new QFrame(this);
  sidebar->setFixedWidth(285);
  sidebar->setStyleSheet(QStringLiteral(
      "QFrame { background: #18120e; border-right: 1px solid #3c2b20; }"));
  auto* side_lay = new QVBoxLayout(sidebar);
  side_lay->setContentsMargins(14, 12, 14, 12);
  side_lay->setSpacing(8);

  auto* kicker = new QLabel(QStringLiteral("REGION BUILDINGS (U6 · LOCAL glTF)"), sidebar);
  kicker->setStyleSheet(QStringLiteral(
      "color: #d9a74a; font-size: 10px; font-weight: 700; letter-spacing: 0.6px; border: none;"));
  side_lay->addWidget(kicker);

  region_title_lbl_ = new QLabel(QStringLiteral("Select a Region"), sidebar);
  QFont rtf = region_title_lbl_->font();
  rtf.setPointSize(13);
  rtf.setBold(true);
  region_title_lbl_->setFont(rtf);
  region_title_lbl_->setWordWrap(true);
  region_title_lbl_->setStyleSheet(QStringLiteral("color: #f7ead7; border: none;"));
  side_lay->addWidget(region_title_lbl_);

  auto* chips_row = new QHBoxLayout();
  chips_row->setSpacing(6);
  placement_chip_ = new QLabel(sidebar);
  placement_chip_->hide();
  coord_chip_ = new QLabel(sidebar);
  coord_chip_->hide();
  chips_row->addWidget(placement_chip_);
  chips_row->addWidget(coord_chip_);
  chips_row->addStretch(1);
  side_lay->addLayout(chips_row);

  auto* scroll = new QScrollArea(sidebar);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  scroll->setStyleSheet(QStringLiteral("QScrollArea { background: transparent; border: none; }"));
  auto* cards_host = new QWidget(scroll);
  cards_host->setStyleSheet(QStringLiteral("background: transparent;"));
  cards_layout_ = new QVBoxLayout(cards_host);
  cards_layout_->setContentsMargins(0, 4, 0, 4);
  cards_layout_->setSpacing(8);
  cards_layout_->addStretch(1);
  scroll->setWidget(cards_host);
  side_lay->addWidget(scroll, 1);

  auto* note_lbl = new QLabel(
      QStringLiteral("Local glTF/GLB files only. Atlas never starts Blender or ComfyUI."),
      sidebar);
  note_lbl->setWordWrap(true);
  note_lbl->setStyleSheet(QStringLiteral("color: #9e8a78; font-size: 10px; border: none;"));
  side_lay->addWidget(note_lbl);

  outer->addWidget(sidebar);

  // --- Right 3D Viewport Column ---
  auto* right_col = new QVBoxLayout();
  right_col->setContentsMargins(0, 0, 0, 0);
  right_col->setSpacing(0);

  // Header Strip
  auto* hdr = new QWidget(this);
  hdr->setStyleSheet(QStringLiteral(
      "background: #1b1410; border-bottom: 1px solid #3c2b20;"));
  auto* hdr_lay = new QHBoxLayout(hdr);
  hdr_lay->setContentsMargins(14, 8, 14, 8);
  hdr_lay->setSpacing(8);

  viewer_title_lbl_ = new QLabel(QStringLiteral("Building 3D Viewer"), hdr);
  QFont vtf = viewer_title_lbl_->font();
  vtf.setPointSize(11);
  vtf.setBold(true);
  viewer_title_lbl_->setFont(vtf);
  viewer_title_lbl_->setStyleSheet(QStringLiteral("color: #f6d37b; border: none;"));
  hdr_lay->addWidget(viewer_title_lbl_, 1);

  building_placement_chip_ = new QLabel(hdr);
  building_placement_chip_->hide();
  hdr_lay->addWidget(building_placement_chip_);

  building_coord_chip_ = new QLabel(hdr);
  building_coord_chip_->hide();
  hdr_lay->addWidget(building_coord_chip_);

  provenance_badge_ = new QLabel(QStringLiteral("nc_internal_only (not for game/)"), hdr);
  provenance_badge_->setStyleSheet(QStringLiteral(
      "background: #362212; color: #f7ba74; border: 1px dashed #e38b3b; "
      "border-radius: 7px; padding: 2px 9px; font-size: 10px; font-weight: 600;"));
  hdr_lay->addWidget(provenance_badge_);

  renderer_badge_ = new QLabel(QStringLiteral("Qt Quick 3D · glTF"), hdr);
  renderer_badge_->setStyleSheet(QStringLiteral(
      "background: #231a29; color: #cfb5f5; border: 1px solid #593e7a; "
      "border-radius: 8px; padding: 2px 9px; font-size: 10px;"));
  hdr_lay->addWidget(renderer_badge_);

  right_col->addWidget(hdr);

  // Viewport Controls Strip
  auto* ctrl_bar = new QWidget(this);
  ctrl_bar->setStyleSheet(QStringLiteral(
      "background: #17110e; border-bottom: 1px solid #2e2119;"));
  auto* ctrl_lay = new QHBoxLayout(ctrl_bar);
  ctrl_lay->setContentsMargins(14, 6, 14, 6);
  ctrl_lay->setSpacing(6);

  dusk_btn_ = new QPushButton(QStringLiteral("Dusk"), ctrl_bar);
  dusk_btn_->setCheckable(true);
  dusk_btn_->setToolTip(QStringLiteral("Low warm key, cool rim, cool sky fill (4)"));
  connect(dusk_btn_, &QPushButton::clicked, this,
          [this]() { set_lighting_preset(LightingPreset::Dusk); });
  ctrl_lay->addWidget(dusk_btn_);

  moonlit_btn_ = new QPushButton(QStringLiteral("Moonlit"), ctrl_bar);
  moonlit_btn_->setCheckable(true);
  connect(moonlit_btn_, &QPushButton::clicked, this,
          [this]() { set_lighting_preset(LightingPreset::Moonlit); });
  ctrl_lay->addWidget(moonlit_btn_);

  warm_btn_ = new QPushButton(QStringLiteral("Warm Salon"), ctrl_bar);
  warm_btn_->setCheckable(true);
  connect(warm_btn_, &QPushButton::clicked, this,
          [this]() { set_lighting_preset(LightingPreset::WarmSalon); });
  ctrl_lay->addWidget(warm_btn_);

  clay_btn_ = new QPushButton(QStringLiteral("Clay"), ctrl_bar);
  clay_btn_->setCheckable(true);
  connect(clay_btn_, &QPushButton::clicked, this,
          [this]() { set_lighting_preset(LightingPreset::Clay); });
  ctrl_lay->addWidget(clay_btn_);

  ctrl_lay->addSpacing(8);

  wire_btn_ = new QPushButton(QStringLiteral("Wireframe (W)"), ctrl_bar);
  wire_btn_->setCheckable(true);
  connect(wire_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (!syncing_ui_) set_wireframe_enabled(on);
  });
  ctrl_lay->addWidget(wire_btn_);

  reset_btn_ = new QPushButton(QStringLiteral("Reset View (R)"), ctrl_bar);
  reset_btn_->setStyleSheet(pill_btn_style(false));
  connect(reset_btn_, &QPushButton::clicked, this, [this]() { reset_camera(); });
  ctrl_lay->addWidget(reset_btn_);

  ctrl_lay->addStretch(1);

  rotate_btn_ = new QPushButton(QStringLiteral("Turntable (T)"), ctrl_bar);
  rotate_btn_->setCheckable(true);
  connect(rotate_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (!syncing_ui_) set_auto_rotate(on);
  });
  ctrl_lay->addWidget(rotate_btn_);

  motion_btn_ = new QPushButton(QStringLiteral("Motion: On"), ctrl_bar);
  motion_btn_->setCheckable(true);
  connect(motion_btn_, &QPushButton::toggled, this, [this](bool off) {
    if (!syncing_ui_) set_reduced_motion(off);
  });
  ctrl_lay->addWidget(motion_btn_);

  right_col->addWidget(ctrl_bar);

  // Central Qt Quick 3D Viewport
  quick_widget_ = new QQuickWidget(this);
  quick_widget_->setResizeMode(QQuickWidget::SizeRootObjectToView);
  quick_widget_->setClearColor(QColor("#11131e"));
  quick_widget_->rootContext()->setContextProperty(QStringLiteral("buildingController"),
                                                   controller_);
  quick_widget_->setSource(
      QUrl(QStringLiteral("qrc:/atlas_buildings/qml/AtlasBuildingViewer3D.qml")));
  if (quick_widget_->status() == QQuickWidget::Error) {
    renderer_badge_->setText(QStringLiteral("Qt Quick 3D · Fallback"));
  }

  auto* view_row = new QHBoxLayout();
  view_row->setContentsMargins(0, 0, 0, 0);
  view_row->setSpacing(0);
  view_row->addWidget(quick_widget_, 1);

  // Info panel: what the model is, how big, where it came from, and its stats.json.
  info_panel_ = new QFrame(this);
  info_panel_->setObjectName(QStringLiteral("AtlasBuildingInfoPanel"));
  info_panel_->setFixedWidth(250);
  info_panel_->setStyleSheet(QStringLiteral(
      "QFrame#AtlasBuildingInfoPanel { background: #17110e; border-left: 1px solid #3c2b20; }"
      "QLabel { border: none; background: transparent; }"));
  auto* info_lay = new QVBoxLayout(info_panel_);
  info_lay->setContentsMargins(12, 10, 12, 10);
  info_lay->setSpacing(4);
  auto section = [&](const QString& text) {
    auto* k = new QLabel(text, info_panel_);
    k->setStyleSheet(QStringLiteral(
        "color: #d9a74a; font-size: 10px; font-weight: 700; letter-spacing: 0.6px; "
        "padding-top: 6px;"));
    info_lay->addWidget(k);
  };
  auto value = [&]() {
    auto* v = new QLabel(info_panel_);
    v->setWordWrap(true);
    v->setTextInteractionFlags(Qt::TextSelectableByMouse);
    v->setStyleSheet(QStringLiteral("color: #f0e2d0; font-size: 11px;"));
    info_lay->addWidget(v);
    return v;
  };
  section(QStringLiteral("PROVENANCE"));
  info_prov_pill_ = new QLabel(info_panel_);
  info_prov_pill_->setWordWrap(true);
  info_lay->addWidget(info_prov_pill_);
  section(QStringLiteral("TRIANGLES"));
  info_tris_lbl_ = value();
  section(QStringLiteral("LOD LEVELS"));
  info_lods_lbl_ = value();
  section(QStringLiteral("FOOTPRINT · HEIGHT"));
  info_size_lbl_ = value();
  section(QStringLiteral("STATS.JSON"));
  // Staged stats files carry 30+ rows: scroll them instead of growing the window.
  auto* stats_scroll = new QScrollArea(info_panel_);
  stats_scroll->setWidgetResizable(true);
  stats_scroll->setFrameShape(QFrame::NoFrame);
  stats_scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  stats_scroll->setStyleSheet(QStringLiteral("QScrollArea { background: transparent; border: none; }"));
  info_stats_lbl_ = new QLabel(stats_scroll);
  info_stats_lbl_->setWordWrap(true);
  info_stats_lbl_->setAlignment(Qt::AlignTop | Qt::AlignLeft);
  info_stats_lbl_->setTextInteractionFlags(Qt::TextSelectableByMouse);
  info_stats_lbl_->setStyleSheet(QStringLiteral("color: #f0e2d0; font-size: 10px;"));
  info_stats_lbl_->setTextFormat(Qt::RichText);
  stats_scroll->setWidget(info_stats_lbl_);
  info_lay->addWidget(stats_scroll, 1);
  view_row->addWidget(info_panel_);
  right_col->addLayout(view_row, 1);

  // Bottom Status / Source Strip
  auto* foot = new QWidget(this);
  foot->setStyleSheet(QStringLiteral(
      "background: #1b1410; border-top: 1px solid #3c2b20;"));
  auto* foot_lay = new QVBoxLayout(foot);
  foot_lay->setContentsMargins(14, 6, 14, 7);
  foot_lay->setSpacing(2);

  auto* hint_lbl = new QLabel(
      QStringLiteral(
          "Left-drag: Orbit  ·  Wheel: Zoom  ·  Right/Shift-drag: Pan  ·  R: Reset View  ·  "
          "T: Turntable  ·  W: Wireframe  ·  1/2/3/4: Moonlit/Warm/Clay/Dusk  ·  Esc: Close"),
      foot);
  hint_lbl->setStyleSheet(QStringLiteral("color: #bfa992; font-size: 10px; border: none;"));
  foot_lay->addWidget(hint_lbl);

  source_file_lbl_ = new QLabel(
      QStringLiteral("Source file: (none)  ·  Lazy GPU (Atlas opens fine without viewer)"), foot);
  source_file_lbl_->setStyleSheet(
      QStringLiteral("color: #9e8a78; font-size: 10px; border: none;"));
  foot_lay->addWidget(source_file_lbl_);

  right_col->addWidget(foot);
  outer->addLayout(right_col, 1);
}

void AtlasBuildingViewerWindow::setup_shortcuts() {
  auto bind = [this](const QKeySequence& seq, auto fn) {
    auto* sc = new QShortcut(seq, this);
    sc->setContext(Qt::WindowShortcut);
    connect(sc, &QShortcut::activated, this, fn);
  };
  bind(QKeySequence(Qt::Key_R), [this]() { reset_camera(); });
  bind(QKeySequence(Qt::Key_W), [this]() { set_wireframe_enabled(!wireframe_enabled()); });
  bind(QKeySequence(Qt::Key_1), [this]() { set_lighting_preset(LightingPreset::Moonlit); });
  bind(QKeySequence(Qt::Key_2), [this]() { set_lighting_preset(LightingPreset::WarmSalon); });
  bind(QKeySequence(Qt::Key_3), [this]() { set_lighting_preset(LightingPreset::Clay); });
  bind(QKeySequence(Qt::Key_4), [this]() { set_lighting_preset(LightingPreset::Dusk); });
  bind(QKeySequence(Qt::Key_T), [this]() { set_auto_rotate(!auto_rotate()); });
  bind(QKeySequence(Qt::Key_Escape), [this]() { close(); });
}

void AtlasBuildingViewerWindow::set_data_root(std::filesystem::path data_root) {
  data_root_ = std::move(data_root);
}

void AtlasBuildingViewerWindow::set_repo_root(std::filesystem::path repo_root) {
  repo_root_ = std::move(repo_root);
}

void AtlasBuildingViewerWindow::set_models_override_root(std::filesystem::path override_root) {
  override_root_ = std::move(override_root);
}

void AtlasBuildingViewerWindow::load_region(const QString& region_id, const QString& region_title,
                                            const QString& placement_confidence,
                                            const QString& coord_confidence) {
  catalog_ = discover_region_buildings(
      region_id.toStdString(), region_title.toStdString(), placement_confidence.toStdString(),
      coord_confidence.toStdString(), data_root_, repo_root_, override_root_);
  active_building_id_.clear();

  region_title_lbl_->setText(QString::fromStdString(catalog_.region_title));
  if (!catalog_.placement_confidence.empty()) {
    const QString pc = QString::fromStdString(catalog_.placement_confidence);
    placement_chip_->setText(QStringLiteral("Placement: %1").arg(pc));
    placement_chip_->setStyleSheet(conf_chip_style(pc));
    placement_chip_->show();
  } else {
    placement_chip_->hide();
  }
  if (!catalog_.coord_confidence.empty()) {
    const QString cc = QString::fromStdString(catalog_.coord_confidence);
    coord_chip_->setText(QStringLiteral("Coords: %1").arg(cc));
    coord_chip_->setStyleSheet(conf_chip_style(cc));
    coord_chip_->show();
  } else {
    coord_chip_->hide();
  }

  // Pick the first building that actually has a model, else the first entry, else empty state.
  const BuildingEntry* initial = nullptr;
  for (const auto& b : catalog_.buildings) {
    if (b.has_model) {
      initial = &b;
      break;
    }
  }
  if (!initial && !catalog_.buildings.empty()) initial = &catalog_.buildings.front();

  if (initial) {
    select_building(QString::fromStdString(initial->id));
  } else {
    controller_->set_empty_placeholder(
        QStringLiteral("No 3D building model linked yet"),
        QString::fromStdString(catalog_.expected_dir_hint),
        QStringLiteral("Place a local .glb or .gltf file in this folder. Atlas never starts "
                       "Blender or ComfyUI."));
    update_header_for_selection(nullptr);
    update_info_panel(nullptr);
    rebuild_building_cards();
  }
}

bool AtlasBuildingViewerWindow::open_building(
    const QString& region_id, const QString& building_id, const QString& region_title,
    const QString& region_placement_confidence, const QString& region_coord_confidence,
    const QString& building_title, const QString& building_placement_confidence,
    const QString& building_coord_confidence, const QString& building_source) {
  const std::string bid = sanitize_slug(building_id.toStdString());
  if (bid.empty()) {
    load_region(region_id, region_title, region_placement_confidence, region_coord_confidence);
    return !active_building_id_.isEmpty();
  }

  // Always refresh the region catalog so the full region list stays visible in the sidebar.
  catalog_ = discover_region_buildings(
      region_id.toStdString(), region_title.toStdString(),
      region_placement_confidence.toStdString(), region_coord_confidence.toStdString(), data_root_,
      repo_root_, override_root_);
  active_building_id_.clear();

  region_title_lbl_->setText(QString::fromStdString(catalog_.region_title));
  if (!catalog_.placement_confidence.empty()) {
    const QString pc = QString::fromStdString(catalog_.placement_confidence);
    placement_chip_->setText(
        QStringLiteral("Placement: %1")
            .arg(QString::fromStdString(display_building_confidence(catalog_.placement_confidence))));
    placement_chip_->setStyleSheet(conf_chip_style(pc));
    placement_chip_->show();
  } else {
    placement_chip_->hide();
  }
  if (!catalog_.coord_confidence.empty()) {
    const QString cc = QString::fromStdString(catalog_.coord_confidence);
    coord_chip_->setText(
        QStringLiteral("Coords: %1")
            .arg(QString::fromStdString(display_building_confidence(catalog_.coord_confidence))));
    coord_chip_->setStyleSheet(conf_chip_style(cc));
    coord_chip_->show();
  } else {
    coord_chip_->hide();
  }

  const int idx = ensure_building_entry(
      catalog_, bid, building_title.toStdString(), building_placement_confidence.toStdString(),
      building_coord_confidence.toStdString(), building_source.toStdString());
  if (idx < 0) return false;

  return select_building(QString::fromStdString(catalog_.buildings[static_cast<std::size_t>(idx)].id));
}

bool AtlasBuildingViewerWindow::select_building(const QString& building_id) {
  const std::string target = sanitize_slug(building_id.toStdString());
  const BuildingEntry* found = nullptr;
  for (const auto& b : catalog_.buildings) {
    if (b.id == target) {
      found = &b;
      break;
    }
  }
  if (!found) return false;

  const bool same_file = (active_building_id_.toStdString() == found->id);
  active_building_id_ = QString::fromStdString(found->id);
  const QString expected_file =
      QString::fromStdString(found->display_path.empty()
                                 ? (catalog_.expected_dir_hint + found->id + ".glb")
                                 : found->display_path);
  if (found->has_model) {
    controller_->load_local_model(found->file_path, expected_file);
    if (same_file) controller_->resetCamera();
  } else {
    QString detail;
    if (!found->source.empty()) {
      detail = QStringLiteral("Source: %1  ·  ").arg(QString::fromStdString(found->source));
    }
    detail += QString::fromStdString(
        found->status_note.empty()
            ? "Atlas loads local glTF/GLB files only — never starts Blender or ComfyUI."
            : found->status_note +
                  " (Atlas loads local glTF/GLB files only — never starts Blender or ComfyUI.)");
    controller_->set_empty_placeholder(
        QStringLiteral("No 3D building model linked yet — %1")
            .arg(QString::fromStdString(found->title)),
        expected_file, detail);
  }
  update_header_for_selection(found);
  update_info_panel(found);
  if (found->has_model && model_info_.has_bounds) {
    controller_->prime_bounds(model_info_.bounds_min, model_info_.bounds_max);
  }
  rebuild_building_cards();
  emit building_selected(QString::fromStdString(catalog_.region_id), active_building_id_);
  return true;
}

bool AtlasBuildingViewerWindow::load_local_file(const std::filesystem::path& file_path,
                                                const QString& title, ProvenanceKind provenance) {
  std::string verr;
  if (!validate_local_gltf_path(file_path, {}, &verr)) {
    controller_->set_empty_placeholder(QStringLiteral("Invalid local glTF file"),
                                       QString::fromStdString(file_path.string()),
                                       QString::fromStdString(verr));
    update_header_for_selection(nullptr);
    update_info_panel(nullptr);
    return false;
  }
  const auto probe = probe_gltf_file(file_path);
  if (!probe.ok) {
    controller_->set_empty_placeholder(QStringLiteral("Invalid local glTF file"),
                                       QString::fromStdString(file_path.string()),
                                       QString::fromStdString(probe.error));
    update_header_for_selection(nullptr);
    update_info_panel(nullptr);
    return false;
  }

  BuildingEntry entry;
  entry.id = sanitize_slug(file_path.stem().string());
  entry.title = title.isEmpty() ? humanize_slug(file_path.stem().string()) : title.toStdString();
  entry.region_id = catalog_.region_id.empty() ? "local" : catalog_.region_id;
  entry.file_path = file_path;
  entry.display_path = file_path.filename().string();
  entry.provenance = provenance;
  entry.has_model = true;
  entry.file_size_bytes = probe.file_size_bytes;
  entry.triangle_count = probe.triangle_count;
  entry.status_note = probe.is_binary_glb ? "Local glTF binary" : "Local glTF scene";

  catalog_.buildings = {entry};
  if (catalog_.region_title.empty()) catalog_.region_title = "Local Model";
  region_title_lbl_->setText(QString::fromStdString(catalog_.region_title));
  return select_building(QString::fromStdString(entry.id));
}

void AtlasBuildingViewerWindow::set_lighting_preset(LightingPreset preset) {
  controller_->set_lighting_preset(preset);
}

void AtlasBuildingViewerWindow::set_wireframe_enabled(bool enabled) {
  controller_->set_wireframe_enabled(enabled);
}

void AtlasBuildingViewerWindow::set_reduced_motion(bool reduced) {
  controller_->set_reduced_motion(reduced);
}

void AtlasBuildingViewerWindow::set_auto_rotate(bool enabled) {
  controller_->set_auto_rotate(enabled);
}

void AtlasBuildingViewerWindow::reset_camera() { controller_->resetCamera(); }

bool AtlasBuildingViewerWindow::quick_ready() const {
  return quick_widget_ && quick_widget_->status() == QQuickWidget::Ready;
}

QString AtlasBuildingViewerWindow::provenance_text() const {
  return provenance_badge_ ? provenance_badge_->text() : QString();
}

QString AtlasBuildingViewerWindow::source_path_text() const {
  return source_file_lbl_ ? source_file_lbl_->text() : QString();
}

QString AtlasBuildingViewerWindow::active_building_title() const {
  return viewer_title_lbl_ ? viewer_title_lbl_->text() : QString();
}

QString AtlasBuildingViewerWindow::active_building_confidence_summary() const {
  QStringList parts;
  if (building_placement_chip_ && !building_placement_chip_->isHidden()) {
    parts << building_placement_chip_->text();
  }
  if (building_coord_chip_ && !building_coord_chip_->isHidden()) {
    parts << building_coord_chip_->text();
  }
  return parts.join(QStringLiteral(" | "));
}

void AtlasBuildingViewerWindow::update_header_for_selection(const BuildingEntry* entry) {
  const QString rtitle = QString::fromStdString(catalog_.region_title);
  if (!entry) {
    viewer_title_lbl_->setText(
        rtitle.isEmpty() ? QStringLiteral("Building 3D Viewer")
                         : QStringLiteral("Building 3D Viewer — %1").arg(rtitle));
    if (building_placement_chip_) building_placement_chip_->hide();
    if (building_coord_chip_) building_coord_chip_->hide();
    provenance_badge_->setText(QString::fromStdString(provenance_label(ProvenanceKind::NcInternalOnly)));
    provenance_badge_->setStyleSheet(QStringLiteral(
        "background: #362212; color: #f7ba74; border: 1px dashed #e38b3b; "
        "border-radius: 7px; padding: 2px 9px; font-size: 10px; font-weight: 600;"));
    source_file_lbl_->setText(
        QStringLiteral("Expected folder: %1  ·  Lazy GPU (Atlas opens fine without viewer)")
            .arg(QString::fromStdString(catalog_.expected_dir_hint)));
    return;
  }

  viewer_title_lbl_->setText(QString::fromStdString(entry->title));

  // Show per-building placement & coordinate confidence verbatim (Rule 3 & Rule 5: "?" when unknown).
  if (building_placement_chip_) {
    const QString pc_raw = QString::fromStdString(entry->placement_confidence);
    building_placement_chip_->setText(
        QStringLiteral("Site: %1")
            .arg(QString::fromStdString(display_building_confidence(entry->placement_confidence))));
    building_placement_chip_->setStyleSheet(conf_chip_style(pc_raw));
    building_placement_chip_->show();
  }
  if (building_coord_chip_) {
    const QString cc_raw = QString::fromStdString(entry->coord_confidence);
    building_coord_chip_->setText(
        QStringLiteral("Spot: %1")
            .arg(QString::fromStdString(display_building_confidence(entry->coord_confidence))));
    building_coord_chip_->setStyleSheet(conf_chip_style(cc_raw));
    building_coord_chip_->show();
  }

  provenance_badge_->setText(QString::fromStdString(provenance_label(entry->provenance)));
  provenance_badge_->setStyleSheet(provenance_pill_style(entry->provenance));

  const QString src_suffix =
      entry->source.empty()
          ? QString()
          : QStringLiteral("  ·  %1").arg(QString::fromStdString(entry->source));
  if (entry->has_model) {
    const QString tris = format_tris(entry->triangle_count);
    source_file_lbl_->setText(
        QStringLiteral("Source file: %1%2%3")
            .arg(QString::fromStdString(entry->display_path),
                 tris.isEmpty() ? QString() : QStringLiteral(" (") + tris + QStringLiteral(")"),
                 src_suffix));
  } else {
    const QString expected =
        QString::fromStdString(entry->display_path.empty()
                                   ? (catalog_.expected_dir_hint + entry->id + ".glb")
                                   : entry->display_path);
    source_file_lbl_->setText(
        QStringLiteral("No glTF yet · Expected: %1%2").arg(expected, src_suffix));
  }
}

void AtlasBuildingViewerWindow::rebuild_building_cards() {
  while (cards_layout_->count() > 0) {
    QLayoutItem* item = cards_layout_->takeAt(0);
    if (QWidget* w = item->widget()) {
      w->hide();
      w->deleteLater();
    }
    delete item;
  }

  if (catalog_.buildings.empty()) {
    auto* empty_card = new QFrame();
    empty_card->setStyleSheet(QStringLiteral(
        "QFrame { background: #201813; border: 1px dashed #5a4332; border-radius: 8px; }"));
    auto* el = new QVBoxLayout(empty_card);
    el->setContentsMargins(10, 10, 10, 10);
    auto* lbl = new QLabel(
        QStringLiteral("No 3D buildings in this region yet.\n\nExpected folder:\n%1")
            .arg(QString::fromStdString(catalog_.expected_dir_hint)),
        empty_card);
    lbl->setWordWrap(true);
    lbl->setStyleSheet(QStringLiteral("color: #bfa992; font-size: 11px; border: none;"));
    el->addWidget(lbl);
    cards_layout_->addWidget(empty_card);
    cards_layout_->addStretch(1);
    return;
  }

  for (const auto& b : catalog_.buildings) {
    const bool is_active = (active_building_id_.toStdString() == b.id);
    auto* card = new QPushButton();
    card->setCursor(Qt::PointingHandCursor);
    card->setStyleSheet(
        is_active
            ? QStringLiteral(
                  "QPushButton { text-align: left; background: #2c2015; color: #f8ebd8; "
                  "border: 1.5px solid #d9a74a; border-radius: 8px; padding: 9px 10px; }")
            : QStringLiteral(
                  "QPushButton { text-align: left; background: #201712; color: #e2d1be; "
                  "border: 1px solid #443124; border-radius: 8px; padding: 9px 10px; }"
                  "QPushButton:hover { background: #2a1e17; border-color: #8c6a4a; }"));

    QString subtitle;
    if (b.has_model) {
      const QString fname = QString::fromStdString(b.file_path.filename().string());
      const QString tris = format_tris(b.triangle_count);
      subtitle = tris.isEmpty() ? fname : QStringLiteral("%1 · %2").arg(fname, tris);
    } else {
      subtitle = QString::fromStdString(b.status_note.empty() ? "No glTF yet" : b.status_note);
    }
    const QString status_tag =
        b.has_model
            ? (is_active ? QStringLiteral("[Viewing in 3D]") : QStringLiteral("[Open 3D]"))
            : (is_active ? QStringLiteral("[Selected · Pending]")
                         : QStringLiteral("[No glTF Yet]"));
    const QString conf_tag =
        QStringLiteral("%1 / %2")
            .arg(QString::fromStdString(display_building_confidence(b.placement_confidence)),
                 QString::fromStdString(display_building_confidence(b.coord_confidence)));

    card->setText(QStringLiteral("%1\n%2\n%3  ·  %4")
                      .arg(QString::fromStdString(b.title), subtitle, status_tag, conf_tag));
    const QString bid = QString::fromStdString(b.id);
    connect(card, &QPushButton::clicked, this, [this, bid]() { select_building(bid); });
    cards_layout_->addWidget(card);
  }
  cards_layout_->addStretch(1);
}

void AtlasBuildingViewerWindow::sync_controls() {
  syncing_ui_ = true;
  const LightingPreset lp = controller_->lighting_preset();
  if (dusk_btn_) {
    dusk_btn_->setChecked(lp == LightingPreset::Dusk);
    dusk_btn_->setStyleSheet(pill_btn_style(lp == LightingPreset::Dusk, "#3a2230", "#e0906a",
                                            "#ffd9bf"));
  }
  if (moonlit_btn_) {
    moonlit_btn_->setChecked(lp == LightingPreset::Moonlit);
    moonlit_btn_->setStyleSheet(pill_btn_style(lp == LightingPreset::Moonlit, "#1d2740", "#6da6eb",
                                               "#cfe4ff"));
  }
  if (warm_btn_) {
    warm_btn_->setChecked(lp == LightingPreset::WarmSalon);
    warm_btn_->setStyleSheet(pill_btn_style(lp == LightingPreset::WarmSalon));
  }
  if (clay_btn_) {
    clay_btn_->setChecked(lp == LightingPreset::Clay);
    clay_btn_->setStyleSheet(
        pill_btn_style(lp == LightingPreset::Clay, "#302d2b", "#b8b0a8", "#f0eae4"));
  }
  if (wire_btn_) {
    wire_btn_->setChecked(controller_->wireframe_enabled());
    wire_btn_->setStyleSheet(pill_btn_style(controller_->wireframe_enabled(), "#1b332b", "#48b68c",
                                            "#a6f5d5"));
  }
  if (rotate_btn_) {
    const bool reduced = controller_->reduced_motion();
    rotate_btn_->setEnabled(!reduced);
    rotate_btn_->setChecked(controller_->auto_rotate() && !reduced);
    rotate_btn_->setStyleSheet(pill_btn_style(controller_->auto_rotate() && !reduced, "#18332a",
                                              "#3e9b78", "#8ae6c1"));
  }
  if (motion_btn_) {
    const bool reduced = controller_->reduced_motion();
    motion_btn_->setChecked(reduced);
    motion_btn_->setText(reduced ? QStringLiteral("Motion: Off") : QStringLiteral("Motion: On"));
    motion_btn_->setStyleSheet(pill_btn_style(reduced, "#2a2320", "#8c7565", "#e2d4c8"));
  }
  syncing_ui_ = false;
}

void AtlasBuildingViewerWindow::update_info_panel(const BuildingEntry* entry) {
  model_info_ = BuildingModelInfo{};
  if (!info_panel_) return;
  const ProvenanceKind prov = entry ? entry->provenance : ProvenanceKind::NcInternalOnly;
  info_prov_pill_->setText(QString::fromStdString(provenance_label(prov)));
  info_prov_pill_->setStyleSheet(provenance_pill_style(prov));

  if (!entry || !entry->has_model) {
    info_tris_lbl_->setText(QStringLiteral("—  (no model file)"));
    info_lods_lbl_->setText(QStringLiteral("—"));
    info_size_lbl_->setText(QStringLiteral("—"));
    info_stats_lbl_->setText(QStringLiteral("<span style='color:#9e8a78'>No model selected.</span>"));
    return;
  }

  model_info_ = describe_model_file(entry->file_path);
  const BuildingModelInfo& mi = model_info_;

  QString tris = mi.triangles > 0 ? QString::number(mi.triangles) : QStringLiteral("?");
  tris += QStringLiteral("  ·  %1").arg(format_bytes(mi.file_size_bytes));
  if (mi.material_count > 0) tris += QStringLiteral("  ·  %1 materials").arg(mi.material_count);
  if (mi.triangles > kLod0MaxTriangles) {
    tris += QStringLiteral("\nover the %1 LOD0 budget").arg(kLod0MaxTriangles);
  }
  if (!mi.ok && !mi.error.empty()) {
    tris += QStringLiteral("\nmesh read: %1").arg(QString::fromStdString(mi.error));
  }
  info_tris_lbl_->setText(tris);

  QStringList lods;
  for (int i = 0; i < 3; ++i) {
    if (!mi.lods.has(i)) {
      lods << QStringLiteral("LOD%1  missing").arg(i);
      continue;
    }
    lods << QStringLiteral("LOD%1  %2").arg(i).arg(
        mi.lod_triangles[i] >= 0 ? QStringLiteral("%1 tris").arg(mi.lod_triangles[i])
                                 : QStringLiteral("unreadable"));
  }
  info_lods_lbl_->setText(QStringLiteral("%1 of 3 present\n").arg(mi.lods.count()) +
                          lods.join(QStringLiteral("\n")));

  if (mi.has_bounds) {
    info_size_lbl_->setText(QStringLiteral("%1 × %2 footprint\n%3 tall")
                                .arg(format_metres(mi.size_m.x), format_metres(mi.size_m.z),
                                     format_metres(mi.size_m.y)));
  } else {
    info_size_lbl_->setText(QStringLiteral("? (mesh not readable)"));
  }

  if (mi.stats.present()) {
    QString html = QStringLiteral("<span style='color:#9e8a78'>%1</span><table cellspacing='0' "
                                  "cellpadding='1'>")
                       .arg(QString::fromStdString(mi.stats.path.filename().string()).toHtmlEscaped());
    for (const auto& [k, v] : mi.stats.fields) {
      html += QStringLiteral("<tr><td style='color:#bfa992;padding-right:6px'>%1</td>"
                             "<td style='color:#f0e2d0'>%2</td></tr>")
                  .arg(QString::fromStdString(k).toHtmlEscaped(),
                       QString::fromStdString(v).toHtmlEscaped());
    }
    html += QStringLiteral("</table>");
    info_stats_lbl_->setText(html);
  } else if (!mi.stats_error.empty()) {
    info_stats_lbl_->setText(QStringLiteral("<span style='color:#f7ba74'>stats file unreadable: %1</span>")
                                 .arg(QString::fromStdString(mi.stats_error).toHtmlEscaped()));
  } else {
    info_stats_lbl_->setText(
        QStringLiteral("<span style='color:#9e8a78'>No stats.json beside this model.</span>"));
  }
}

QString AtlasBuildingViewerWindow::info_triangles_text() const {
  return info_tris_lbl_ ? info_tris_lbl_->text() : QString();
}
QString AtlasBuildingViewerWindow::info_lods_text() const {
  return info_lods_lbl_ ? info_lods_lbl_->text() : QString();
}
QString AtlasBuildingViewerWindow::info_size_text() const {
  return info_size_lbl_ ? info_size_lbl_->text() : QString();
}
QString AtlasBuildingViewerWindow::info_provenance_text() const {
  return info_prov_pill_ ? info_prov_pill_->text() : QString();
}
QString AtlasBuildingViewerWindow::info_stats_text() const {
  return info_stats_lbl_ ? info_stats_lbl_->text() : QString();
}

void AtlasBuildingViewerWindow::closeEvent(QCloseEvent* event) {
  controller_->set_auto_rotate(false);
  emit window_closed();
  QWidget::closeEvent(event);
}

}  // namespace rp::dashboard::atlas_buildings
