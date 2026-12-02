// Qt 6 Widgets empty placeholder scene viewport for Maps-style continuous zoom (Lane 21).
#include "scene_viewport.hpp"

#include <QApplication>
#include <QClipboard>
#include <QFrame>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLinearGradient>
#include <QMouseEvent>
#include <QNativeGestureEvent>
#include <QPainter>
#include <QPen>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <cmath>

namespace rp::dashboard::atlas_scene {

AtlasSceneViewport::AtlasSceneViewport(QWidget* parent) : QWidget(parent) {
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

void AtlasSceneViewport::update_hud_labels() {
  const bool is_walk = (camera_.mode == CameraMode::Walk);
  mode_btn_->setText(is_walk ? QStringLiteral("Mode: Walk") : QStringLiteral("Mode: Orbit"));
  const Vec3 eye = camera_.eye_position();
  hud_label_->setText(
      QStringLiteral("Empty Placeholder Scene · %1 · eye(%2, %3, %4) · yaw %5° pitch %6° · "
                     "WASD/Arrows: move · Drag: %7 · Tab: toggle Walk/Orbit · Wheel out / Esc: map")
          .arg(is_walk ? QStringLiteral("Walk") : QStringLiteral("Orbit"))
          .arg(eye.x, 0, 'f', 1)
          .arg(eye.y, 0, 'f', 1)
          .arg(eye.z, 0, 'f', 1)
          .arg(camera_.yaw_deg, 0, 'f', 0)
          .arg(camera_.pitch_deg, 0, 'f', 0)
          .arg(is_walk ? QStringLiteral("look") : QStringLiteral("orbit")));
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
  rebuild_breadcrumbs();
  update_hud_labels();
  if (lod_hook_) {
    lod_hook_(AtlasZoomLevel::Scene, lod_for_level(AtlasZoomLevel::Scene, zoom, thresholds_), zoom);
  }
  update();
}

void AtlasSceneViewport::apply_deep_link(const SceneLocationLink& link,
                                         const QString& region_name) {
  camera_.mode = link.camera_mode;
  camera_.yaw_deg = link.yaw_deg;
  camera_.pitch_deg = link.pitch_deg;
  camera_.distance = link.distance;
  enter_location(QString::fromStdString(link.region_id),
                 region_name.isEmpty() ? QString::fromStdString(link.region_id) : region_name,
                 link.u, link.v, link.zoom);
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

  // 1. Sky gradient (empty placeholder sky).
  QLinearGradient sky(0.0, 0.0, 0.0, std::max(1.0, horizon_y));
  sky.setColorAt(0.0, QColor(14, 24, 44));
  sky.setColorAt(0.65, QColor(36, 58, 92));
  sky.setColorAt(1.0, QColor(102, 134, 168));
  p.fillRect(QRectF(0.0, 0.0, w, std::max(0.0, horizon_y)), sky);

  // 2. Blank ground plane gradient.
  QLinearGradient ground(0.0, std::max(0.0, horizon_y), 0.0, h);
  ground.setColorAt(0.0, QColor(34, 44, 56));
  ground.setColorAt(0.25, QColor(24, 31, 41));
  ground.setColorAt(1.0, QColor(15, 19, 26));
  p.fillRect(QRectF(0.0, std::max(0.0, horizon_y), w, std::max(0.0, h - horizon_y)), ground);

  // 3. Perspective 3D ground grid (empty placeholder — zero buildings/crowds/street props).
  const double grid_half = 80.0;
  const double minor_step = 4.0;
  const int major_every = 5;  // 20m major lines
  const int count = static_cast<int>(grid_half / minor_step);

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

  for (int i = -count; i <= count; ++i) {
    const double coord = static_cast<double>(i) * minor_step;
    const bool is_axis = (i == 0);
    const bool is_major = (i % major_every == 0);
    const QPen& pen_x = is_axis ? axis_z_pen : (is_major ? major_pen : minor_pen);
    const QPen& pen_z = is_axis ? axis_x_pen : (is_major ? major_pen : minor_pen);
    draw_line({coord, 0.0, -grid_half}, {coord, 0.0, grid_half}, pen_x);
    draw_line({-grid_half, 0.0, coord}, {grid_half, 0.0, coord}, pen_z);
  }

  // Horizon hairline.
  if (horizon_y >= 0.0 && horizon_y <= h) {
    p.setPen(QPen(QColor(168, 200, 232, 110), 1.0));
    p.drawLine(QPointF(0.0, horizon_y), QPointF(w, horizon_y));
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
