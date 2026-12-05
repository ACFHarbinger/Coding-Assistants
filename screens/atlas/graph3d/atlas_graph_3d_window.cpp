#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_window.hpp"

#include <QCloseEvent>
#include <QColor>
#include <QFileInfo>
#include <QFont>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QImageReader>
#include <QKeySequence>
#include <QLabel>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPushButton>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQmlError>
#include <QQuickWidget>
#include <QRadialGradient>
#include <QShortcut>
#include <QUrl>
#include <QUrlQuery>
#include <QVBoxLayout>
#include <QVariantMap>

#include <algorithm>
#include <cmath>
#include <utility>

#include "dashboard/core/api/api_client.hpp"

static void init_atlas_graph_3d_resources() { Q_INIT_RESOURCE(atlas_graph_3d); }

namespace rp::dashboard::atlas_graph_3d {
namespace {

constexpr int kPortraitTexSize = 160;
constexpr double kFlyDurationMs = 320.0;

QString button_style(bool active, const QString& active_bg = "#3d2914",
                     const QString& active_border = "#d9a74a",
                     const QString& active_fg = "#fbe2a1") {
  if (active) {
    return QStringLiteral(
               "QPushButton { background: %1; color: %3; border: 1px solid %2; "
               "border-radius: 6px; padding: 4px 10px; font-weight: 600; font-size: 11px; }"
               "QPushButton:hover { background: #4c331a; }")
        .arg(active_bg, active_border, active_fg);
  }
  return QStringLiteral(
      "QPushButton { background: #211813; color: #d8c7b5; border: 1px solid #4a3527; "
      "border-radius: 6px; padding: 4px 10px; font-size: 11px; }"
      "QPushButton:hover { background: #2e221b; border-color: #8c6a4a; color: #f6e7d4; }"
      "QPushButton:disabled { color: #6e5c4e; border-color: #32241c; }");
}

QColor edge_style_color(const std::string& style) {
  if (style == "dashed") return QColor("#f7a54a");
  if (style == "bidirectional") return QColor("#5ee2b0");
  if (style == "undirected") return QColor("#cba4ff");
  return QColor("#e8d5b8");
}

QImage build_safe_mask_placeholder(const QString& monogram) {
  QImage img(kPortraitTexSize, kPortraitTexSize, QImage::Format_ARGB32_Premultiplied);
  img.fill(Qt::transparent);
  QPainter p(&img);
  p.setRenderHint(QPainter::Antialiasing, true);

  QRadialGradient bg(kPortraitTexSize * 0.5, kPortraitTexSize * 0.45, kPortraitTexSize * 0.5);
  bg.setColorAt(0.0, QColor("#2a2433"));
  bg.setColorAt(1.0, QColor("#141118"));
  p.setBrush(bg);
  p.setPen(Qt::NoPen);
  p.drawEllipse(0, 0, kPortraitTexSize, kPortraitTexSize);

  // Subtle diagonal hatch + T0 SAFE shield label.
  p.setPen(QPen(QColor(158, 134, 196, 48), 2.0));
  for (int i = -kPortraitTexSize; i < kPortraitTexSize * 2; i += 16) {
    p.drawLine(i, 0, i - kPortraitTexSize, kPortraitTexSize);
  }

  QFont f;
  f.setPixelSize(34);
  f.setBold(true);
  p.setFont(f);
  p.setPen(QColor("#d9c8f4"));
  p.drawText(QRect(0, 26, kPortraitTexSize, 62), Qt::AlignCenter,
             monogram.isEmpty() ? QStringLiteral("?") : monogram);

  QFont sub;
  sub.setPixelSize(13);
  sub.setBold(true);
  p.setFont(sub);
  p.setPen(QColor("#a678e2"));
  p.drawText(QRect(0, 96, kPortraitTexSize, 26), Qt::AlignCenter, QStringLiteral("T0 MASK"));
  return img;
}

}  // namespace

// ===========================================================================
// AtlasPortraitImageProvider
// ===========================================================================
AtlasPortraitImageProvider::AtlasPortraitImageProvider()
    : QQuickImageProvider(QQuickImageProvider::Image) {}

void AtlasPortraitImageProvider::set_layout(const Graph3DLayout& layout) {
  meta_.clear();
  for (const auto& n : layout.nodes) {
    NodeVisualMeta m;
    m.display = QString::fromStdString(n.display);
    m.kind = QString::fromStdString(n.kind);
    m.monogram = QString::fromStdString(n.monogram);
    m.accent_hex = QString::fromStdString(n.accent_hex);
    m.conf = n.confidence_visual;
    m.has_portrait = n.has_portrait;
    meta_.insert(QString::fromStdString(n.id), m);
  }
}

void AtlasPortraitImageProvider::set_portrait_image(const QString& id, const QImage& img,
                                                    bool masked) {
  PortraitCacheEntry entry;
  entry.image = img;
  entry.masked = masked;
  entry.loaded = !img.isNull();
  cache_.insert(id, entry);
}

void AtlasPortraitImageProvider::clear_portraits() { cache_.clear(); }

QImage AtlasPortraitImageProvider::requestImage(const QString& raw_id, QSize* size,
                                                const QSize& requested_size) {
  Q_UNUSED(requested_size);
  const QUrl u(QStringLiteral("image://atlas_portraits/") + raw_id);
  QString node_id = u.path();
  if (node_id.startsWith('/')) node_id.remove(0, 1);
  const QUrlQuery q(u);
  const bool selected = (q.queryItemValue(QStringLiteral("selected")) == QStringLiteral("1"));
  const bool safe = (q.queryItemValue(QStringLiteral("safe")) == QStringLiteral("1"));

  const NodeVisualMeta meta = meta_.value(node_id);
  const QColor accent(meta.accent_hex.isEmpty() ? QStringLiteral("#8c7565") : meta.accent_hex);

  QImage out(kPortraitTexSize, kPortraitTexSize, QImage::Format_ARGB32_Premultiplied);
  out.fill(Qt::transparent);

  QPainter p(&out);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);

  const qreal pad = selected ? 14.0 : 10.0;
  const QRectF disc(pad, pad, kPortraitTexSize - 2.0 * pad, kPortraitTexSize - 2.0 * pad);

  // Outer luminous halo when selected.
  if (selected) {
    QRadialGradient glow(kPortraitTexSize * 0.5, kPortraitTexSize * 0.5, kPortraitTexSize * 0.5);
    glow.setColorAt(0.72, QColor(246, 211, 123, 185));
    glow.setColorAt(0.92, QColor(246, 211, 123, 70));
    glow.setColorAt(1.0, QColor(246, 211, 123, 0));
    p.setPen(Qt::NoPen);
    p.setBrush(glow);
    p.drawEllipse(QRectF(1.0, 1.0, kPortraitTexSize - 2.0, kPortraitTexSize - 2.0));
  }

  // Dark obsidian base disc.
  QRadialGradient disc_bg(disc.center().x(), disc.center().y() - 12.0, disc.width() * 0.65);
  disc_bg.setColorAt(0.0, QColor("#2c211b"));
  disc_bg.setColorAt(1.0, QColor("#140e0c"));
  p.setPen(Qt::NoPen);
  p.setBrush(disc_bg);
  p.drawEllipse(disc);

  // Portrait image (or masked / monogram fallback) clipped cleanly inside the circular frame.
  const QRectF inner = disc.adjusted(4.0, 4.0, -4.0, -4.0);
  const auto it = cache_.constFind(node_id);
  if (it != cache_.constEnd() && it->loaded && !it->image.isNull()) {
    QPainterPath clip;
    clip.addEllipse(inner);
    p.save();
    p.setClipPath(clip);
    const QImage& src = it->image;
    // Top-weighted square face crop so character heads frame naturally in circles.
    const int side = std::min(src.width(), src.height());
    const int sx = (src.width() - side) / 2;
    const int sy = std::min(std::max(0, (src.height() - side) / 6), src.height() - side);
    p.drawImage(inner, src, QRect(sx, sy, side, side));
    p.restore();
  } else if (safe && meta.has_portrait) {
    QPainterPath clip;
    clip.addEllipse(inner);
    p.save();
    p.setClipPath(clip);
    p.drawImage(inner, build_safe_mask_placeholder(meta.monogram));
    p.restore();
  } else {
    // Rich monogram / "?" mystery medallion.
    QRadialGradient mg(inner.center().x(), inner.center().y() - 10.0, inner.width() * 0.6);
    QColor c0 = accent;
    c0.setAlpha(68);
    mg.setColorAt(0.0, c0);
    mg.setColorAt(1.0, QColor(20, 14, 12, 235));
    p.setBrush(mg);
    p.setPen(Qt::NoPen);
    p.drawEllipse(inner);

    QFont mf;
    mf.setPixelSize(meta.monogram == QStringLiteral("?") ? 56 : 44);
    mf.setBold(true);
    p.setFont(mf);
    p.setPen(selected ? QColor("#fff4d6") : QColor("#f2e3d0"));
    p.drawText(inner, Qt::AlignCenter,
               meta.monogram.isEmpty() ? QStringLiteral("?") : meta.monogram);
  }

  // Confidence-coded rim (Roadmap Rule 3):
  //   Decided  -> solid accent rim
  //   Inferred -> dashed amber rim
  //   Open     -> dotted slate rim
  QPen rim_pen(selected ? QColor("#f6d37b") : accent, selected ? 6.0 : 5.0);
  rim_pen.setCapStyle(Qt::RoundCap);
  if (meta.conf == ConfidenceVisual::Inferred) {
    rim_pen.setStyle(Qt::DashLine);
    rim_pen.setDashPattern({4.0, 2.5});
  } else if (meta.conf == ConfidenceVisual::Open) {
    rim_pen.setStyle(Qt::DotLine);
    rim_pen.setDashPattern({1.4, 2.4});
  }
  p.setBrush(Qt::NoBrush);
  p.setPen(rim_pen);
  p.drawEllipse(disc.adjusted(2.5, 2.5, -2.5, -2.5));

  if (size) *size = out.size();
  return out;
}

// ===========================================================================
// Graph3DController
// ===========================================================================
Graph3DController::Graph3DController(QObject* parent) : QObject(parent) {
  register_graph_3d_qml_types();

  solid_bg_ = new EdgeRibbonGeometry();
  dashed_bg_ = new EdgeRibbonGeometry();
  bidir_bg_ = new EdgeRibbonGeometry();
  undir_bg_ = new EdgeRibbonGeometry();
  solid_active_ = new EdgeRibbonGeometry();
  dashed_active_ = new EdgeRibbonGeometry();
  bidir_active_ = new EdgeRibbonGeometry();
  undir_active_ = new EdgeRibbonGeometry();

  solid_bg_->setParent(this);
  dashed_bg_->setParent(this);
  bidir_bg_->setParent(this);
  undir_bg_->setParent(this);
  solid_active_->setParent(this);
  dashed_active_->setParent(this);
  bidir_active_->setParent(this);
  undir_active_->setParent(this);

  anim_timer_.setInterval(16);
  connect(&anim_timer_, &QTimer::timeout, this, &Graph3DController::on_anim_tick);
}

void Graph3DController::set_index(const rp::dashboard::atlas_shell::AtlasIndex& index) {
  index_ = index;
  layout_ = layout_graph_3d(index_);
  ++texture_rev_;
  rebuild_scene();
}

void Graph3DController::set_filters(const QString& query, bool undecided_only,
                                    bool show_mechanics) {
  filter_.query = query.toStdString();
  filter_.undecided_only = undecided_only;
  filter_.show_mechanics = show_mechanics;
  rebuild_scene();
}

void Graph3DController::set_safe_share(bool safe_share) {
  if (safe_share_ == safe_share) return;
  safe_share_ = safe_share;
  refresh_node_textures();
  rebuild_scene();
}

void Graph3DController::set_selected_id(const QString& id) {
  const std::string next = id.toStdString();
  if (filter_.selected_id == next) return;
  filter_.selected_id = next;
  refresh_node_textures();
  rebuild_scene();
}

void Graph3DController::set_reduced_motion(bool reduced) {
  if (reduced_motion_ == reduced) return;
  reduced_motion_ = reduced;
  if (reduced_motion_) {
    auto_orbit_ = false;
    if (flying_) {
      flying_ = false;
      camera_ = fly_to_;
      ++camera_rev_;
      emit camera_changed();
    }
    anim_timer_.stop();
  }
  emit motion_changed();
}

void Graph3DController::set_auto_orbit(bool enabled) {
  const bool next = enabled && !reduced_motion_;
  if (auto_orbit_ == next) return;
  auto_orbit_ = next;
  if (auto_orbit_ && !anim_timer_.isActive()) {
    anim_timer_.start();
  } else if (!auto_orbit_ && !flying_) {
    anim_timer_.stop();
  }
  emit motion_changed();
}

void Graph3DController::set_portrait_image(const QString& id, const QImage& img, bool masked) {
  PortraitCacheEntry entry;
  entry.image = img;
  entry.masked = masked;
  entry.loaded = !img.isNull();
  portrait_cache_.insert(id, entry);
  ++texture_rev_;
  rebuild_scene();
}

void Graph3DController::clear_portraits() {
  portrait_cache_.clear();
  ++texture_rev_;
  rebuild_scene();
}

QImage Graph3DController::medallion_image_for(const QString& id) const {
  const int ni = find_node_3d_index(layout_, id.toStdString());
  if (ni < 0) return {};
  const auto& n = layout_.nodes[static_cast<std::size_t>(ni)];
  const bool is_sel = (!filter_.selected_id.empty() &&
                       (n.id == filter_.selected_id || n.mermaid_id == filter_.selected_id));
  return render_medallion(n, is_sel);
}

QImage Graph3DController::render_medallion(const Graph3DNode& node, bool selected) const {
  const QString nid = QString::fromStdString(node.id);
  const QColor accent(node.accent_hex.empty() ? QStringLiteral("#8c7565")
                                              : QString::fromStdString(node.accent_hex));

  QImage out(kPortraitTexSize, kPortraitTexSize, QImage::Format_RGBA8888_Premultiplied);
  out.fill(Qt::transparent);

  QPainter p(&out);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);

  const qreal pad = selected ? 14.0 : 9.0;
  const QRectF disc(pad, pad, kPortraitTexSize - 2.0 * pad, kPortraitTexSize - 2.0 * pad);

  if (selected) {
    QRadialGradient glow(kPortraitTexSize * 0.5, kPortraitTexSize * 0.5, kPortraitTexSize * 0.5);
    glow.setColorAt(0.72, QColor(246, 211, 123, 210));
    glow.setColorAt(0.92, QColor(246, 211, 123, 85));
    glow.setColorAt(1.0, QColor(246, 211, 123, 0));
    p.setPen(Qt::NoPen);
    p.setBrush(glow);
    p.drawEllipse(QRectF(1.0, 1.0, kPortraitTexSize - 2.0, kPortraitTexSize - 2.0));
  }

  QRadialGradient disc_bg(disc.center().x(), disc.center().y() - 12.0, disc.width() * 0.65);
  disc_bg.setColorAt(0.0, QColor("#2c211b"));
  disc_bg.setColorAt(1.0, QColor("#140e0c"));
  p.setPen(Qt::NoPen);
  p.setBrush(disc_bg);
  p.drawEllipse(disc);

  const QRectF inner = disc.adjusted(4.5, 4.5, -4.5, -4.5);
  const auto it = portrait_cache_.constFind(nid);
  if (it != portrait_cache_.constEnd() && it->loaded && !it->image.isNull()) {
    QPainterPath clip;
    clip.addEllipse(inner);
    p.save();
    p.setClipPath(clip);
    const QImage& src = it->image;
    // Top-weighted square face crop so character heads frame naturally in circular medallions.
    const int side = std::min(src.width(), src.height());
    const int sx = (src.width() - side) / 2;
    const int sy = std::min(std::max(0, (src.height() - side) / 8), src.height() - side);
    p.drawImage(inner, src, QRect(sx, sy, side, side));
    p.restore();
  } else if (safe_share_ && node.has_portrait) {
    QPainterPath clip;
    clip.addEllipse(inner);
    p.save();
    p.setClipPath(clip);
    p.drawImage(inner, build_safe_mask_placeholder(QString::fromStdString(node.monogram)));
    p.restore();
  } else {
    QRadialGradient mg(inner.center().x(), inner.center().y() - 10.0, inner.width() * 0.6);
    QColor c0 = accent;
    c0.setAlpha(85);
    mg.setColorAt(0.0, c0);
    mg.setColorAt(1.0, QColor(20, 14, 12, 240));
    p.setBrush(mg);
    p.setPen(Qt::NoPen);
    p.drawEllipse(inner);

    const QString mono = QString::fromStdString(node.monogram.empty() ? "?" : node.monogram);
    QFont mf;
    mf.setPixelSize(mono == QStringLiteral("?") ? 56 : 44);
    mf.setBold(true);
    p.setFont(mf);
    p.setPen(selected ? QColor("#fff4d6") : QColor("#f2e3d0"));
    p.drawText(inner, Qt::AlignCenter, mono);
  }

  // Confidence-coded rim (Roadmap Rule 3).
  QPen rim_pen(selected ? QColor("#f6d37b") : accent, selected ? 6.5 : 5.5);
  rim_pen.setCapStyle(Qt::RoundCap);
  if (node.confidence_visual == ConfidenceVisual::Inferred) {
    rim_pen.setStyle(Qt::DashLine);
    rim_pen.setDashPattern({3.8, 2.4});
  } else if (node.confidence_visual == ConfidenceVisual::Open) {
    rim_pen.setStyle(Qt::DotLine);
    rim_pen.setDashPattern({1.3, 2.3});
  }
  p.setBrush(Qt::NoBrush);
  p.setPen(rim_pen);
  p.drawEllipse(disc.adjusted(2.5, 2.5, -2.5, -2.5));
  p.end();

  return out.convertToFormat(QImage::Format_RGBA8888);
}

void Graph3DController::refresh_node_textures() { ++texture_rev_; }

QVector3D Graph3DController::cam_pos() const {
  const Vec3 e = camera_.eye_position();
  return QVector3D(static_cast<float>(e.x), static_cast<float>(e.y), static_cast<float>(e.z));
}

void Graph3DController::orbitBy(double delta_yaw_deg, double delta_pitch_deg) {
  flying_ = false;
  camera_.orbit_by(delta_yaw_deg, delta_pitch_deg);
  ++camera_rev_;
  emit camera_changed();
  emit camera_nudged();
}

void Graph3DController::panBy(double dx_pixels, double dy_pixels, double viewport_height) {
  flying_ = false;
  camera_.pan_by(dx_pixels, dy_pixels, viewport_height);
  ++camera_rev_;
  emit camera_changed();
  emit camera_nudged();
}

void Graph3DController::zoomBy(double scale_factor) {
  flying_ = false;
  camera_.zoom_by(scale_factor);
  ++camera_rev_;
  emit camera_changed();
  emit camera_nudged();
}

void Graph3DController::resetCamera() {
  OrbitCamera3D dest;
  dest.reset();
  start_fly_to(dest);
}

void Graph3DController::applyCameraPreset(int preset, double viewport_aspect) {
  if (preset < static_cast<int>(CameraPreset::Reset) ||
      preset > static_cast<int>(CameraPreset::Top)) {
    return;
  }
  const OrbitCamera3D dest =
      camera_for_preset(static_cast<CameraPreset>(preset), layout_, viewport_aspect);
  start_fly_to(dest);
}

void Graph3DController::set_labels_visible(bool visible) {
  if (labels_visible_ == visible) return;
  labels_visible_ = visible;
  emit labels_visibility_changed();
}

void Graph3DController::set_empty_message(const QString& message) {
  if (empty_message_ == message) return;
  empty_message_ = message;
  emit empty_message_changed();
}

void Graph3DController::focusSelected() {
  if (filter_.selected_id.empty()) {
    resetCamera();
    return;
  }
  focusNode(QString::fromStdString(filter_.selected_id));
}

void Graph3DController::focusNode(const QString& id) {
  const int idx = find_node_3d_index(layout_, id.toStdString());
  if (idx < 0) return;
  OrbitCamera3D dest = camera_;
  dest.focus_on(layout_.nodes[static_cast<std::size_t>(idx)].position, 340.0);
  start_fly_to(dest);
}

QString Graph3DController::parse_picked_node_id(const QString& object_name) {
  static const QString kPrefix = QStringLiteral("node:");
  if (object_name.startsWith(kPrefix)) {
    return object_name.mid(kPrefix.size());
  }
  return {};
}

void Graph3DController::selectFromPick(const QString& object_name) {
  const QString id = parse_picked_node_id(object_name);
  if (id.isEmpty()) {
    if (!filter_.selected_id.empty()) {
      filter_.selected_id.clear();
      refresh_node_textures();
      rebuild_scene();
      emit selection_cleared_by_user();
    }
    return;
  }
  filter_.selected_id = id.toStdString();
  refresh_node_textures();
  rebuild_scene();
  emit node_selected_by_user(id);
}

void Graph3DController::focusFromPick(const QString& object_name) {
  const QString id = parse_picked_node_id(object_name);
  if (id.isEmpty()) return;
  filter_.selected_id = id.toStdString();
  refresh_node_textures();
  rebuild_scene();
  focusNode(id);
  emit node_selected_by_user(id);
}

void Graph3DController::hoverFromPick(const QString& object_name) {
  const std::string next = parse_picked_node_id(object_name).toStdString();
  if (filter_.hovered_id == next) return;
  filter_.hovered_id = next;
  rebuild_scene();
}

void Graph3DController::start_fly_to(const OrbitCamera3D& destination) {
  if (reduced_motion_) {
    flying_ = false;
    camera_ = destination;
    ++camera_rev_;
    emit camera_changed();
    return;
  }
  fly_from_ = camera_;
  fly_to_ = destination;
  flying_ = true;
  fly_clock_.restart();
  if (!anim_timer_.isActive()) anim_timer_.start();
}

void Graph3DController::on_anim_tick() {
  bool dirty = false;
  if (flying_) {
    const double t = static_cast<double>(fly_clock_.elapsed()) / kFlyDurationMs;
    camera_ = lerp_camera(fly_from_, fly_to_, t, reduced_motion_);
    if (t >= 1.0) flying_ = false;
    dirty = true;
  } else if (auto_orbit_ && !reduced_motion_) {
    // 6 deg/sec gentle orbital drift (16ms * 6 / 1000 = 0.096 deg/frame).
    camera_.orbit_by(0.096, 0.0);
    dirty = true;
  }

  if (dirty) {
    ++camera_rev_;
    emit camera_changed();
  }
  if (!flying_ && !auto_orbit_) {
    anim_timer_.stop();
  }
}

void Graph3DController::rebuild_scene() {
  apply_graph_3d_filter(index_, layout_, filter_, view_state_);

  // 1. Build 8 batched 3D ribbon geometries (4 §7 styles x active/background buckets).
  std::vector<RibbonCurveSpec> solid_bg, dashed_bg, bidir_bg, undir_bg;
  std::vector<RibbonCurveSpec> solid_act, dashed_act, bidir_act, undir_act;

  active_edge_labels_model_.clear();

  for (std::size_t ei : view_state_.visible_edges) {
    const auto& e = layout_.edges[ei];
    const bool active = view_state_.edge_is_incident[ei];
    RibbonCurveSpec spec;
    spec.p0 = e.p0;
    spec.ctrl = e.ctrl;
    spec.p1 = e.p1;
    spec.dashed = (e.style == "dashed");
    spec.bidirectional = (e.style == "bidirectional");

    auto& bucket = [&]() -> std::vector<RibbonCurveSpec>& {
      if (e.style == "dashed") return active ? dashed_act : dashed_bg;
      if (e.style == "bidirectional") return active ? bidir_act : bidir_bg;
      if (e.style == "undirected") return active ? undir_act : undir_bg;
      return active ? solid_act : solid_bg;
    }();
    bucket.push_back(spec);

    // Emit screen-space 1-hop edge labels ONLY for active/incident edges whose label is
    // non-empty after Rule 4 mechanics stripping. Stagger `t` so incident hubs never pile up.
    if (active) {
      const std::string lbl = edge_display_label(e, filter_.show_mechanics);
      if (!lbl.empty()) {
        static constexpr double kStaggerT[] = {0.50, 0.34, 0.66, 0.42, 0.58, 0.28, 0.72};
        static constexpr double kStaggerY[] = {12.0, -18.0, 34.0, -34.0, 4.0};
        const std::size_t rank = static_cast<std::size_t>(active_edge_labels_model_.size());
        const double t_sample = kStaggerT[rank % (sizeof(kStaggerT) / sizeof(kStaggerT[0]))];
        const Vec3 mid = eval_edge_3d(e, t_sample);
        const double y_stagger = kStaggerY[rank % (sizeof(kStaggerY) / sizeof(kStaggerY[0]))];
        QVariantMap em;
        em.insert(QStringLiteral("x"), mid.x);
        em.insert(QStringLiteral("y"), mid.y + y_stagger);
        em.insert(QStringLiteral("z"), mid.z);
        em.insert(QStringLiteral("text"), QString::fromStdString(lbl));
        em.insert(QStringLiteral("color"), edge_style_color(e.style).name());
        active_edge_labels_model_.push_back(em);
      }
    }
  }

  solid_bg_->set_curves(solid_bg, 1.05f);
  dashed_bg_->set_curves(dashed_bg, 1.10f);
  bidir_bg_->set_curves(bidir_bg, 0.95f);
  undir_bg_->set_curves(undir_bg, 1.05f);
  solid_active_->set_curves(solid_act, 1.75f);
  dashed_active_->set_curves(dashed_act, 1.75f);
  bidir_active_->set_curves(bidir_act, 1.55f);
  undir_active_->set_curves(undir_act, 1.75f);

  // 2. Build QML node list for pickable billboard discs + 2D projected nameplates.
  nodes_model_.clear();
  nodes_model_.reserve(static_cast<qsizetype>(view_state_.visible_nodes.size()));
  for (std::size_t ni : view_state_.visible_nodes) {
    const auto& n = layout_.nodes[ni];
    const QString nid = QString::fromStdString(n.id);
    const bool is_sel = (!filter_.selected_id.empty() &&
                         (n.id == filter_.selected_id || n.mermaid_id == filter_.selected_id));
    const bool is_hov = (!filter_.hovered_id.empty() &&
                         (n.id == filter_.hovered_id || n.mermaid_id == filter_.hovered_id));

    QString label = QString::fromStdString(n.display);
    if (n.confidence_visual == ConfidenceVisual::Inferred) {
      label = QStringLiteral("~ ") + label;
    } else if (n.confidence_visual == ConfidenceVisual::Open &&
               !label.contains(QChar('?'))) {
      label += QStringLiteral(" (?)");
    }

    QVariantMap nm;
    nm.insert(QStringLiteral("id"), nid);
    nm.insert(QStringLiteral("display"), QString::fromStdString(n.display));
    nm.insert(QStringLiteral("labelText"), label);
    nm.insert(QStringLiteral("accentHex"), QString::fromStdString(n.accent_hex));
    nm.insert(QStringLiteral("x"), n.position.x);
    nm.insert(QStringLiteral("y"), n.position.y);
    nm.insert(QStringLiteral("z"), n.position.z);
    nm.insert(QStringLiteral("radius"), n.radius);
    nm.insert(QStringLiteral("opacity"), view_state_.node_opacity[ni]);
    nm.insert(QStringLiteral("selected"), is_sel);
    nm.insert(QStringLiteral("hovered"), is_hov);
    nm.insert(QStringLiteral("neighbor"), static_cast<bool>(view_state_.node_is_neighbor[ni]));
    nm.insert(QStringLiteral("textureRev"), texture_rev_);
    nodes_model_.push_back(nm);
  }

  emit scene_changed();
}

// ===========================================================================
// AtlasGraph3DWindow
// ===========================================================================
AtlasGraph3DWindow::AtlasGraph3DWindow(QWidget* parent)
    : QWidget(parent, Qt::Window) {
  init_atlas_graph_3d_resources();
  setWindowTitle(QStringLiteral("Rogue Play Atlas — 3D Relationship Graph (§7)"));
  resize(1160, 760);
  setMinimumSize(720, 480);

  controller_ = new Graph3DController(this);
  connect(controller_, &Graph3DController::node_selected_by_user, this,
          [this](const QString& id) {
            refresh_bottom_bar();
            emit entity_selected(id);
          });
  connect(controller_, &Graph3DController::selection_cleared_by_user, this,
          [this]() { refresh_bottom_bar(); });
  connect(controller_, &Graph3DController::scene_changed, this,
          [this]() { refresh_bottom_bar(); });
  connect(controller_, &Graph3DController::motion_changed, this,
          [this]() { sync_header_buttons(); });
  connect(controller_, &Graph3DController::camera_nudged, this, [this]() {
    if (active_view_preset_ < 0) return;
    active_view_preset_ = -1;
    sync_view_buttons();
  });

  build_ui();
  setup_shortcuts();
  sync_header_buttons();
  refresh_bottom_bar();
  refresh_empty_state();
}

AtlasGraph3DWindow::~AtlasGraph3DWindow() {
  // Unload the QML scene before Qt destroys child `controller_` so QML bindings never
  // evaluate against a null context property during teardown.
  if (quick_widget_) {
    quick_widget_->setSource(QUrl());
  }
}

void AtlasGraph3DWindow::build_ui() {
  setStyleSheet(QStringLiteral(
      "QWidget#AtlasGraph3DWindow { background: #140f0c; color: #f0e2d0; }"));
  setObjectName(QStringLiteral("AtlasGraph3DWindow"));

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(0);

  // --- Compact Top Control Strip ---
  auto* top_bar = new QWidget(this);
  top_bar->setStyleSheet(QStringLiteral(
      "background: #1b1410; border-bottom: 1px solid #3c2b20;"));
  auto* top_lay = new QHBoxLayout(top_bar);
  top_lay->setContentsMargins(12, 7, 12, 7);
  top_lay->setSpacing(8);

  auto* title_lbl = new QLabel(QStringLiteral("3D Graph (§7)"), top_bar);
  QFont tf = title_lbl->font();
  tf.setBold(true);
  tf.setPointSize(11);
  title_lbl->setFont(tf);
  title_lbl->setStyleSheet(QStringLiteral("color: #f6d37b; border: none;"));
  top_lay->addWidget(title_lbl);

  auto* sync_pill = new QLabel(QStringLiteral("⇄ Synced with Atlas"), top_bar);
  sync_pill->setStyleSheet(QStringLiteral(
      "background: #172e25; color: #8ae6c1; border: 1px solid #3e9b78; "
      "border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 600;"));
  top_lay->addWidget(sync_pill);

  top_lay->addSpacing(6);

  gdd_btn_ = new QPushButton(QStringLiteral("GDD: OFF"), top_bar);
  gdd_btn_->setCheckable(true);
  gdd_btn_->setToolTip(
      QStringLiteral("Show GDD / Mechanics clauses on §7 edges (G). Off by default."));
  connect(gdd_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (syncing_ui_) return;
    show_mechanics_ = on;
    controller_->set_filters(query_, undecided_only_, show_mechanics_);
    sync_header_buttons();
    emit show_mechanics_toggled(on);
  });
  top_lay->addWidget(gdd_btn_);

  safe_btn_ = new QPushButton(QStringLiteral("Safe Share: Off"), top_bar);
  safe_btn_->setCheckable(true);
  safe_btn_->setToolTip(QStringLiteral(
      "Safe Share mode: requests ?safe=1 so the control server masks portraits above T0."));
  connect(safe_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (syncing_ui_) return;
    set_safe_share(on);
    emit safe_share_toggled(on);
  });
  top_lay->addWidget(safe_btn_);

  undecided_btn_ = new QPushButton(QStringLiteral("Undecided (U)"), top_bar);
  undecided_btn_->setCheckable(true);
  undecided_btn_->setToolTip(
      QStringLiteral("Filter to inferred / open / dashed relationships (U)"));
  connect(undecided_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (syncing_ui_) return;
    undecided_only_ = on;
    controller_->set_filters(query_, undecided_only_, show_mechanics_);
    sync_header_buttons();
    emit undecided_only_toggled(on);
  });
  top_lay->addWidget(undecided_btn_);

  top_lay->addStretch(1);

  orbit_btn_ = new QPushButton(QStringLiteral("Auto-Orbit"), top_bar);
  orbit_btn_->setCheckable(true);
  orbit_btn_->setToolTip(QStringLiteral("Gentle 6°/s orbit (disabled when Motion is Off)"));
  connect(orbit_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (syncing_ui_) return;
    set_auto_orbit(on);
  });
  top_lay->addWidget(orbit_btn_);

  motion_btn_ = new QPushButton(QStringLiteral("Motion: On"), top_bar);
  motion_btn_->setCheckable(true);
  motion_btn_->setToolTip(
      QStringLiteral("Reduced motion: disables auto-orbit, pulse halo, and eases fly-to instantly"));
  connect(motion_btn_, &QPushButton::toggled, this, [this](bool off) {
    if (syncing_ui_) return;
    set_reduced_motion(off);
  });
  top_lay->addWidget(motion_btn_);

  focus_btn_ = new QPushButton(QStringLiteral("Focus (F)"), top_bar);
  focus_btn_->setStyleSheet(button_style(false));
  focus_btn_->setToolTip(QStringLiteral("Fly camera to selected node (F)"));
  connect(focus_btn_, &QPushButton::clicked, this, [this]() { focus_selected(); });
  top_lay->addWidget(focus_btn_);

  reset_btn_ = new QPushButton(QStringLiteral("Reset (R)"), top_bar);
  reset_btn_->setStyleSheet(button_style(false));
  reset_btn_->setToolTip(QStringLiteral("Reset 3D orbit camera to overview (R)"));
  connect(reset_btn_, &QPushButton::clicked, this, [this]() { reset_camera(); });
  top_lay->addWidget(reset_btn_);

  renderer_badge_ = new QLabel(QStringLiteral("Qt Quick 3D · GPU"), top_bar);
  renderer_badge_->setStyleSheet(QStringLiteral(
      "background: #231a29; color: #cfb5f5; border: 1px solid #593e7a; "
      "border-radius: 9px; padding: 2px 9px; font-size: 11px;"));
  top_lay->addWidget(renderer_badge_);

  root->addWidget(top_bar);

  // View strip: fit and three orbit presets. Keys stay clear of R, F, G, U, and Esc.
  auto* view_bar = new QWidget(this);
  view_bar->setObjectName(QStringLiteral("atlasGraph3DViewBar"));
  view_bar->setStyleSheet(QStringLiteral(
      "background: #140f0c; border-bottom: 1px solid #3c2b20;"));
  auto* view_lay = new QHBoxLayout(view_bar);
  view_lay->setContentsMargins(12, 5, 12, 5);
  view_lay->setSpacing(6);

  auto* view_kicker = new QLabel(QStringLiteral("VIEW"), view_bar);
  view_kicker->setStyleSheet(QStringLiteral(
      "color: #d9a74a; font-size: 10px; font-weight: 700; letter-spacing: 0.8px; border: none;"));
  view_lay->addWidget(view_kicker);

  auto add_view_btn = [&](const QString& label, const QString& tip) {
    auto* btn = new QPushButton(label, view_bar);
    btn->setCheckable(true);
    btn->setToolTip(tip);
    btn->setStyleSheet(button_style(false));
    view_lay->addWidget(btn);
    return btn;
  };
  fit_btn_ = add_view_btn(QStringLiteral("Fit (0)"),
                          QStringLiteral("Frame the whole relationship graph (0 or Home)"));
  connect(fit_btn_, &QPushButton::clicked, this, [this]() { fit_camera(); });
  front_btn_ = add_view_btn(QStringLiteral("Front (1)"),
                            QStringLiteral("Look along the rings from the front (1)"));
  connect(front_btn_, &QPushButton::clicked, this, [this]() {
    apply_camera_preset(CameraPreset::Front);
  });
  quarter_btn_ = add_view_btn(QStringLiteral("3/4 (2)"),
                              QStringLiteral("Three-quarter orbit, the easiest read of the rings (2)"));
  connect(quarter_btn_, &QPushButton::clicked, this, [this]() {
    apply_camera_preset(CameraPreset::ThreeQuarter);
  });
  top_btn_ = add_view_btn(QStringLiteral("Top (3)"),
                          QStringLiteral("Look down on the rings (3)"));
  connect(top_btn_, &QPushButton::clicked, this, [this]() {
    apply_camera_preset(CameraPreset::Top);
  });

  view_lay->addSpacing(8);
  labels_btn_ = new QPushButton(QStringLiteral("Labels: On"), view_bar);
  labels_btn_->setCheckable(true);
  labels_btn_->setChecked(true);
  labels_btn_->setToolTip(QStringLiteral(
      "Show or hide node names and 1-hop edge labels in the 3D view (L). "
      "The selected name stays in the bar below."));
  connect(labels_btn_, &QPushButton::toggled, this, [this](bool on) {
    if (syncing_ui_) return;
    set_labels_visible(on);
  });
  view_lay->addWidget(labels_btn_);
  view_lay->addStretch(1);
  root->addWidget(view_bar);

  // --- Central Qt Quick 3D Viewport ---
  quick_widget_ = new QQuickWidget(this);
  quick_widget_->setResizeMode(QQuickWidget::SizeRootObjectToView);
  quick_widget_->setClearColor(QColor("#120d0b"));

  portrait_provider_ = new AtlasPortraitImageProvider();
  quick_widget_->engine()->addImageProvider(QStringLiteral("atlas_portraits"), portrait_provider_);
  quick_widget_->rootContext()->setContextProperty(QStringLiteral("graph3dController"),
                                                   controller_);
  quick_widget_->setSource(QUrl(QStringLiteral("qrc:/atlas_graph_3d/qml/AtlasGraph3D.qml")));

  if (quick_widget_->status() == QQuickWidget::Error) {
    renderer_badge_->setText(QStringLiteral("Qt Quick 3D · Fallback"));
  }
  connect(quick_widget_, &QQuickWidget::statusChanged, this,
          [this](QQuickWidget::Status) { refresh_empty_state(); });

  auto* stage = new QWidget(this);
  auto* stage_grid = new QGridLayout(stage);
  stage_grid->setContentsMargins(0, 0, 0, 0);
  stage_grid->setSpacing(0);
  stage_grid->addWidget(quick_widget_, 0, 0);

  empty_fallback_ = new QLabel(stage);
  empty_fallback_->setObjectName(QStringLiteral("atlasGraph3DEmptyState"));
  empty_fallback_->setWordWrap(true);
  empty_fallback_->setAlignment(Qt::AlignCenter);
  empty_fallback_->setMaximumWidth(460);
  empty_fallback_->setAttribute(Qt::WA_TransparentForMouseEvents, true);
  empty_fallback_->setStyleSheet(QStringLiteral(
      "QLabel { color: #f6e7d4; background: rgba(20, 15, 12, 220); "
      "border: 1px solid #d9a74a; border-radius: 10px; padding: 16px 18px; font-size: 13px; }"));
  empty_fallback_->hide();
  stage_grid->addWidget(empty_fallback_, 0, 0, Qt::AlignCenter);
  root->addWidget(stage, 1);

  // --- Compact Bottom Selection & Sync Bar ---
  auto* bot_bar = new QWidget(this);
  bot_bar->setStyleSheet(QStringLiteral(
      "background: #1b1410; border-top: 1px solid #3c2b20;"));
  auto* bot_lay = new QHBoxLayout(bot_bar);
  bot_lay->setContentsMargins(12, 7, 12, 7);
  bot_lay->setSpacing(10);

  selection_badge_ = new QLabel(QStringLiteral("●"), bot_bar);
  selection_badge_->setStyleSheet(QStringLiteral("color: #d9a74a; font-size: 14px; border: none;"));
  bot_lay->addWidget(selection_badge_);

  selection_summary_ = new QLabel(
      QStringLiteral("No node selected — click any 3D medallion to inspect 1-hop relationships"),
      bot_bar);
  selection_summary_->setStyleSheet(QStringLiteral("color: #ead8c5; font-size: 12px; border: none;"));
  bot_lay->addWidget(selection_summary_, 1);

  auto* legend_lbl = new QLabel(
      QStringLiteral("<span style='color:#d9a74a'>●</span> Boss  "
                     "<span style='color:#3e9b78'>●</span> Squad 1  "
                     "<span style='color:#3aa6a6'>●</span> Squad 2  "
                     "<span style='color:#e38b3b'>●</span> Elite  "
                     "<span style='color:#a678e2'>●</span> Faction/Place  "
                     "<span style='color:#8c7565'>◌</span> Open (?)"),
      bot_bar);
  legend_lbl->setStyleSheet(QStringLiteral("color: #bfa992; font-size: 11px; border: none;"));
  bot_lay->addWidget(legend_lbl);

  jump_map_btn_ = new QPushButton(QStringLiteral("Jump on Map ⇄"), bot_bar);
  jump_map_btn_->setStyleSheet(button_style(true, "#26372d", "#48b68c", "#b8f7dc"));
  jump_map_btn_->setEnabled(false);
  jump_map_btn_->setToolTip(
      QStringLiteral("Switch the main Atlas window to Map and focus this character's region"));
  connect(jump_map_btn_, &QPushButton::clicked, this, [this]() {
    const QString sel = controller_->selected_id();
    if (!sel.isEmpty()) emit jump_on_map_requested(sel);
  });
  bot_lay->addWidget(jump_map_btn_);

  root->addWidget(bot_bar);
}

void AtlasGraph3DWindow::setup_shortcuts() {
  auto bind = [this](const QKeySequence& seq, auto fn) {
    auto* sc = new QShortcut(seq, this);
    sc->setContext(Qt::WindowShortcut);
    connect(sc, &QShortcut::activated, this, fn);
  };
  bind(QKeySequence(Qt::Key_R), [this]() { reset_camera(); });
  bind(QKeySequence(Qt::Key_F), [this]() { focus_selected(); });
  bind(QKeySequence(Qt::Key_Escape), [this]() {
    set_selected_id({});
    emit entity_selected({});
  });
  bind(QKeySequence(Qt::Key_G), [this]() { gdd_btn_->toggle(); });
  bind(QKeySequence(Qt::Key_U), [this]() { undecided_btn_->toggle(); });
  bind(QKeySequence(Qt::Key_0), [this]() { fit_camera(); });
  bind(QKeySequence(Qt::Key_Home), [this]() { fit_camera(); });
  bind(QKeySequence(Qt::Key_1), [this]() { apply_camera_preset(CameraPreset::Front); });
  bind(QKeySequence(Qt::Key_2), [this]() { apply_camera_preset(CameraPreset::ThreeQuarter); });
  bind(QKeySequence(Qt::Key_3), [this]() { apply_camera_preset(CameraPreset::Top); });
  bind(QKeySequence(Qt::Key_L), [this]() {
    if (labels_btn_) labels_btn_->toggle();
  });
}

void AtlasGraph3DWindow::set_api_client(rp::dashboard::ApiClient* api) {
  api_ = api;
  if (!controller_->layout().nodes.empty()) load_portraits();
}

void AtlasGraph3DWindow::set_repo_root(std::filesystem::path repo_root) {
  repo_root_ = std::move(repo_root);
  if (!api_ && !controller_->layout().nodes.empty()) load_portraits();
}

void AtlasGraph3DWindow::set_index(const rp::dashboard::atlas_shell::AtlasIndex& index) {
  index_set_ = true;
  controller_->set_index(index);
  controller_->clear_portraits();
  if (portrait_provider_) {
    portrait_provider_->set_layout(controller_->layout());
    portrait_provider_->clear_portraits();
  }
  load_portraits();
  refresh_bottom_bar();
  refresh_empty_state();
}

void AtlasGraph3DWindow::set_selected_id(const QString& id) {
  controller_->set_selected_id(id);
  refresh_bottom_bar();
}

void AtlasGraph3DWindow::set_filters(const QString& query, bool undecided_only,
                                     bool show_mechanics) {
  query_ = query;
  undecided_only_ = undecided_only;
  show_mechanics_ = show_mechanics;
  controller_->set_filters(query_, undecided_only_, show_mechanics_);
  sync_header_buttons();
  refresh_bottom_bar();
}

void AtlasGraph3DWindow::set_safe_share(bool safe_share) {
  if (safe_share_ == safe_share) {
    sync_header_buttons();
    return;
  }
  safe_share_ = safe_share;
  controller_->clear_portraits();
  controller_->set_safe_share(safe_share_);
  if (portrait_provider_) portrait_provider_->clear_portraits();
  load_portraits();
  sync_header_buttons();
}

void AtlasGraph3DWindow::set_reduced_motion(bool reduced) {
  reduced_motion_ = reduced;
  if (reduced_motion_) auto_orbit_ = false;
  controller_->set_reduced_motion(reduced_motion_);
  sync_header_buttons();
}

void AtlasGraph3DWindow::set_auto_orbit(bool enabled) {
  auto_orbit_ = enabled && !reduced_motion_;
  controller_->set_auto_orbit(auto_orbit_);
  sync_header_buttons();
}

void AtlasGraph3DWindow::reset_camera() {
  active_view_preset_ = -1;
  controller_->resetCamera();
  sync_view_buttons();
}

void AtlasGraph3DWindow::focus_selected() {
  active_view_preset_ = -1;
  controller_->focusSelected();
  sync_view_buttons();
}

void AtlasGraph3DWindow::fit_camera() { apply_camera_preset(CameraPreset::Fit); }

void AtlasGraph3DWindow::apply_camera_preset(CameraPreset preset) {
  active_view_preset_ = static_cast<int>(preset);
  double aspect = 16.0 / 9.0;
  if (quick_widget_ && quick_widget_->height() >= 8) {
    aspect = static_cast<double>(quick_widget_->width()) /
             static_cast<double>(quick_widget_->height());
  }
  controller_->applyCameraPreset(static_cast<int>(preset), aspect);
  sync_view_buttons();
}

bool AtlasGraph3DWindow::labels_visible() const {
  return controller_ && controller_->labels_visible();
}

void AtlasGraph3DWindow::set_labels_visible(bool visible) {
  if (!controller_) return;
  controller_->set_labels_visible(visible);
  sync_view_buttons();
}

QString AtlasGraph3DWindow::empty_state_text() const {
  return controller_ ? controller_->empty_message() : QString();
}

bool AtlasGraph3DWindow::quick_ready() const {
  return quick_widget_ && quick_widget_->status() == QQuickWidget::Ready;
}

QString AtlasGraph3DWindow::selection_summary_text() const {
  return selection_summary_ ? selection_summary_->text() : QString();
}

void AtlasGraph3DWindow::sync_header_buttons() {
  syncing_ui_ = true;
  if (gdd_btn_) {
    gdd_btn_->setChecked(show_mechanics_);
    gdd_btn_->setText(show_mechanics_ ? QStringLiteral("GDD: ON") : QStringLiteral("GDD: OFF"));
    gdd_btn_->setStyleSheet(button_style(show_mechanics_));
  }
  if (safe_btn_) {
    safe_btn_->setChecked(safe_share_);
    safe_btn_->setText(safe_share_ ? QStringLiteral("Safe Share: T0")
                                   : QStringLiteral("Safe Share: Off"));
    safe_btn_->setStyleSheet(button_style(safe_share_, "#291d38", "#a678e2", "#e4ccff"));
  }
  if (undecided_btn_) {
    undecided_btn_->setChecked(undecided_only_);
    undecided_btn_->setStyleSheet(button_style(undecided_only_, "#3b2312", "#e38b3b", "#f7ba74"));
  }
  if (orbit_btn_) {
    orbit_btn_->setEnabled(!reduced_motion_);
    orbit_btn_->setChecked(auto_orbit_ && !reduced_motion_);
    orbit_btn_->setStyleSheet(button_style(auto_orbit_ && !reduced_motion_, "#18332a", "#3e9b78",
                                           "#8ae6c1"));
  }
  if (motion_btn_) {
    motion_btn_->setChecked(reduced_motion_);
    motion_btn_->setText(reduced_motion_ ? QStringLiteral("Motion: Off")
                                         : QStringLiteral("Motion: On"));
    motion_btn_->setStyleSheet(button_style(reduced_motion_, "#2a2320", "#8c7565", "#e2d4c8"));
  }
  syncing_ui_ = false;
  sync_view_buttons();
}

void AtlasGraph3DWindow::sync_view_buttons() {
  const auto mark = [this](QPushButton* btn, CameraPreset preset) {
    if (!btn) return;
    const bool on = active_view_preset_ == static_cast<int>(preset);
    btn->setChecked(on);
    btn->setStyleSheet(button_style(on));
  };
  mark(fit_btn_, CameraPreset::Fit);
  mark(front_btn_, CameraPreset::Front);
  mark(quarter_btn_, CameraPreset::ThreeQuarter);
  mark(top_btn_, CameraPreset::Top);
  if (labels_btn_ && controller_) {
    const bool on = controller_->labels_visible();
    syncing_ui_ = true;
    labels_btn_->setChecked(on);
    labels_btn_->setText(on ? QStringLiteral("Labels: On") : QStringLiteral("Labels: Off"));
    labels_btn_->setStyleSheet(button_style(on));
    syncing_ui_ = false;
  }
}

void AtlasGraph3DWindow::refresh_empty_state() {
  if (!controller_) return;
  QString msg;
  const bool quick_err = quick_widget_ && quick_widget_->status() == QQuickWidget::Error;
  const bool quick_ok = quick_widget_ && quick_widget_->status() == QQuickWidget::Ready;
  if (quick_err) {
    msg = QStringLiteral(
        "Qt Quick 3D did not load, so the 3D scene is missing. "
        "Fit, Front, 3/4, and Top still move the camera from this window.");
  } else if (!index_set_) {
    msg = QStringLiteral(
        "Waiting for a lore index. This view needs /lore/index graph nodes and edges "
        "before it can draw the relationship map.");
  } else if (controller_->layout().nodes.empty()) {
    msg = QStringLiteral(
        "This lore index has no §7 relationship graph. Nodes and edges are missing, "
        "so there is nothing to orbit.");
  }
  controller_->set_empty_message(msg);
  if (!empty_fallback_) return;
  if (!quick_ok && !msg.isEmpty()) {
    empty_fallback_->setText(msg);
    empty_fallback_->show();
    empty_fallback_->raise();
  } else {
    empty_fallback_->hide();
  }
}

void AtlasGraph3DWindow::refresh_bottom_bar() {
  if (!selection_summary_) return;
  const QString sel = controller_->selected_id();
  const auto& layout = controller_->layout();
  const auto& vs = controller_->view_state();
  const int idx = find_node_3d_index(layout, sel.toStdString());
  if (layout.nodes.empty()) {
    selection_badge_->setStyleSheet(
        QStringLiteral("color: #8c7565; font-size: 14px; border: none;"));
    selection_summary_->setText(
        index_set_ ? QStringLiteral("Index loaded, but §7 nodes and edges are missing")
                   : QStringLiteral("Waiting for /lore/index — graph nodes and edges are missing"));
    jump_map_btn_->setEnabled(false);
    return;
  }
  if (idx < 0) {
    selection_badge_->setStyleSheet(
        QStringLiteral("color: #8c7565; font-size: 14px; border: none;"));
    selection_summary_->setText(QStringLiteral(
        "Showing %1 nodes · %2 edges — click any 3D medallion to isolate its 1-hop neighborhood")
                                    .arg(vs.visible_nodes.size())
                                    .arg(vs.visible_edges.size()));
    jump_map_btn_->setEnabled(false);
    return;
  }

  const auto& n = layout.nodes[static_cast<std::size_t>(idx)];
  selection_badge_->setStyleSheet(
      QStringLiteral("color: %1; font-size: 14px; border: none;")
          .arg(QString::fromStdString(n.accent_hex)));

  const QString conf_str =
      (n.confidence_visual == ConfidenceVisual::Inferred)
          ? QStringLiteral("inferred")
          : (n.confidence_visual == ConfidenceVisual::Open ? QStringLiteral("open (?)")
                                                           : QStringLiteral("decided"));
  const int hops = (vs.focus_node_index == idx) ? vs.incident_edge_count : n.degree;
  QString summary = QStringLiteral("%1  ·  %2  ·  %3  ·  %4 §7 edge%5")
                        .arg(QString::fromStdString(n.display),
                             QString::fromStdString(n.kind.empty() ? "?" : n.kind),
                             conf_str)
                        .arg(hops)
                        .arg(hops == 1 ? QString() : QStringLiteral("s"));
  if (safe_share_) summary += QStringLiteral("  ·  Safe Share (T0)");
  selection_summary_->setText(summary);
  jump_map_btn_->setEnabled(true);
}

void AtlasGraph3DWindow::load_portraits() {
  const uint64_t gen = ++portrait_fetch_gen_;
  const auto& layout = controller_->layout();

  if (api_) {
    // Live server mode: ALWAYS request `/lore/portrait/<id>?size=thumb&safe=0|1` so the
    // control server enforces Rule 7 masking server-side.
    for (const auto& n : layout.nodes) {
      if (!n.has_portrait) continue;
      const QString nid = QString::fromStdString(n.id);
      const QString req_path =
          QString::fromStdString(build_portrait_request_path(n.id, safe_share_, "thumb"));
      const bool req_safe = safe_share_;
      api_->get_bytes(req_path, [this, gen, nid, req_safe](const rp::dashboard::ApiResponse& resp) {
        if (gen != portrait_fetch_gen_) return;
        if (!resp.ok || resp.raw_body.isEmpty()) return;
        QImage img;
        if (!img.loadFromData(resp.raw_body)) return;
        if (portrait_provider_) portrait_provider_->set_portrait_image(nid, img, req_safe);
        controller_->set_portrait_image(nid, img, req_safe);
      });
    }
    return;
  }

  // Offline / standalone demo fallback (no control server attached):
  // Still enforces Rule 7 locally — if safe_share_ is ON and tier != "T0", never load raw image!
  for (const auto& n : layout.nodes) {
    if (!n.has_portrait || n.portrait_path.empty()) continue;
    apply_offline_portrait(n);
  }
}

void AtlasGraph3DWindow::apply_offline_portrait(const Graph3DNode& node) {
  const QString nid = QString::fromStdString(node.id);
  if (safe_share_ && node.portrait_tier != "T0") {
    const QImage masked = build_safe_mask_placeholder(QString::fromStdString(node.monogram));
    if (portrait_provider_) portrait_provider_->set_portrait_image(nid, masked, true);
    controller_->set_portrait_image(nid, masked, true);
    return;
  }
  if (repo_root_.empty()) return;
  const auto resolved =
      rp::dashboard::atlas_shell::resolve_source_path(repo_root_, node.portrait_path);
  if (!resolved.ok || !resolved.exists) return;

  // Decode-time downscale to 256px max so loading 17 stills is instant and low-RAM.
  QImageReader reader(QString::fromStdString(resolved.absolute_path.string()));
  reader.setAutoTransform(true);
  const QSize orig = reader.size();
  if (orig.isValid() && (orig.width() > 256 || orig.height() > 256)) {
    reader.setScaledSize(orig.scaled(256, 256, Qt::KeepAspectRatio));
  }
  const QImage img = reader.read();
  if (!img.isNull()) {
    if (portrait_provider_) portrait_provider_->set_portrait_image(nid, img, false);
    controller_->set_portrait_image(nid, img, false);
  }
}

void AtlasGraph3DWindow::closeEvent(QCloseEvent* event) {
  controller_->set_auto_orbit(false);
  emit window_closed();
  QWidget::closeEvent(event);
}

}  // namespace rp::dashboard::atlas_graph_3d
