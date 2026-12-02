// Qt 6 Widgets empty placeholder scene viewport for Maps-style continuous zoom (Lane 21).
// Renders a blank ground plane, sky gradient, and perspective 3D grid (zero street
// content, crowds, or buildings) with Walk/Orbit camera, keyboard controls,
// clickable breadcrumb bar, and deep-link export.
#pragma once

#include <QPointF>
#include <QString>
#include <QWidget>

#include <vector>

#include "scene_nav_model.hpp"

class QHBoxLayout;
class QLabel;
class QPushButton;

namespace rp::dashboard::atlas_scene {

class AtlasSceneViewport : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasSceneViewport(QWidget* parent = nullptr);

  void enter_location(const QString& region_id,
                      const QString& region_name,
                      double u,
                      double v,
                      double zoom = 7.5,
                      const QString& district_label = QString());
  void apply_deep_link(const SceneLocationLink& link, const QString& region_name = QString());

  SceneLocationLink current_location_link() const;
  QString current_deep_link() const;

  const SceneCamera& camera() const { return camera_; }
  SceneCamera& mutable_camera() { return camera_; }
  CameraMode camera_mode() const { return camera_.mode; }
  void set_camera_mode(CameraMode mode);
  void toggle_camera_mode();
  void reset_camera();

  void set_lod_hook(LodCallback cb);
  const std::vector<BreadcrumbItem>& breadcrumbs() const { return breadcrumbs_; }
  const QString& region_id() const { return region_id_; }
  double location_u() const { return u_; }
  double location_v() const { return v_; }

 signals:
  void breadcrumb_clicked(int level, double target_zoom);
  void exit_to_map_requested(double target_zoom);
  void camera_mode_changed(int mode);
  void deep_link_copied(const QString& uri);

 protected:
  bool event(QEvent* ev) override;
  void paintEvent(QPaintEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;

 private:
  void build_overlay_bar();
  void rebuild_breadcrumbs();
  void update_hud_labels();

  ZoomThresholds thresholds_;
  SceneCamera camera_;
  LodCallback lod_hook_;
  std::vector<BreadcrumbItem> breadcrumbs_;

  QString region_id_;
  QString region_name_;
  QString district_label_;
  double u_ = 0.5;
  double v_ = 0.5;
  double entry_zoom_ = 7.5;

  bool dragging_orbit_ = false;
  bool dragging_pan_ = false;
  QPointF last_mouse_pos_;

  QWidget* top_bar_ = nullptr;
  QHBoxLayout* breadcrumb_layout_ = nullptr;
  QPushButton* mode_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* link_btn_ = nullptr;
  QLabel* hud_label_ = nullptr;
};

}  // namespace rp::dashboard::atlas_scene
