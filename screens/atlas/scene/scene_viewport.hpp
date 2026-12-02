// Qt 6 Widgets street-scene viewport (Lane 21 nav + Lane 30 building placement).
// Renders sky, cobble ground, the street-corner surroundings, and buildings placed from
// Atlas `world_uv`. Walk/Orbit camera, breadcrumbs, deep-link export. No crowds.
//
// Buildings with a discovered GLB (override dir, repo game/art/models/atlas/, then
// $ROGUE_PLAY_DATA/atlas/models/) are drawn from their real mesh, 1:1 in metres, with the
// same QPainter software projection as the rest of the scene: per-building painter's sort,
// back-face culling, flat dusk shading. LOD0/1/2 is picked by camera distance. Buildings
// without a readable GLB keep the lane-30 box + roof.
//
// Layout order on every change (location, sites, model roots): place sites from world_uv ->
// footprints from LOD0 mesh bounds / stats.json / kind table -> overlap report -> street
// corner and paths around the final footprints -> (on entering) camera framing.
#pragma once

#include <QPointF>
#include <QString>
#include <QWidget>

#include <filesystem>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "scene_nav_model.hpp"
#include "scene_placement.hpp"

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

  void set_repo_root(std::filesystem::path repo_root);
  void set_world_map_path(std::filesystem::path world_map);
  void set_sites(std::vector<BuildingSite> sites);
  void set_detail_level(AtlasZoomLevel level);
  const std::vector<BuildingSite>& sites() const { return sites_; }
  const std::vector<SurroundingPiece>& surroundings() const { return surroundings_; }
  AtlasZoomLevel detail_level() const { return detail_level_; }
  int placed_building_count() const;

  // GLB discovery roots. Defaults: resolve_default_data_root() and $RP_ATLAS_MODELS_DIR.
  void set_data_root(std::filesystem::path data_root);
  void set_models_override_root(std::filesystem::path override_root);

  // One entry per site (same order as sites()).
  struct SiteModel {
    atlas_buildings::LodSet lods;                // empty: draw the box fallback
    atlas_buildings::ProvenanceKind provenance = atlas_buildings::ProvenanceKind::Unknown;
    std::string display_path;
    // Fit of the LOD0 mesh onto the site: centre (x/z) and floor (y) in model space. The
    // site footprint is the mesh's own bounds, so scale is always 1 (real metres).
    double centre_x = 0.0;
    double centre_z = 0.0;
    double floor_y = 0.0;
    double scale = 1.0;
    double radius_m = 0.0;   // half the placed bounds diagonal
    double height_m = 0.0;   // placed height
    bool mesh_ok = false;    // LOD0 loaded and has triangles
  };
  const std::vector<SiteModel>& site_models() const { return site_models_; }
  int glb_building_count() const;
  // Footprint pairs closer than kOverlapPaddingM after the model footprints were applied.
  // Reported in the HUD and with qWarning; models are still drawn 1:1.
  const std::vector<OverlapHit>& overlaps() const { return overlaps_; }
  // The Orbit framing used on entering the location (and by Reset).
  const SceneFraming& home_framing() const { return home_framing_; }
  QString hud_text() const;
  // LOD level each site would draw with the current camera (-1 = box fallback).
  std::vector<int> current_lod_choices() const;
  int current_lod_for(const std::string& site_id) const;
  int last_frame_triangles() const { return last_frame_triangles_; }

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
  void reload_placements();
  // Footprints from the models, then overlaps and surroundings from those footprints.
  void refresh_layout();
  void resolve_site_models();
  void frame_location();
  void apply_framing(const SceneFraming& framing);
  std::filesystem::path resolve_world_map() const;
  std::filesystem::path effective_repo_root() const;
  std::shared_ptr<const atlas_buildings::MeshData> mesh_for(const std::filesystem::path& p);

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

  std::filesystem::path repo_root_;
  std::filesystem::path world_map_path_;
  std::vector<BuildingSite> sites_;
  std::vector<SurroundingPiece> surroundings_;
  AtlasZoomLevel detail_level_ = AtlasZoomLevel::Scene;
  bool sites_overridden_ = false;

  std::filesystem::path data_root_;
  std::filesystem::path override_root_;
  std::vector<SiteModel> site_models_;
  std::vector<OverlapHit> overlaps_;
  SceneFraming home_framing_;
  std::map<std::string, std::shared_ptr<const atlas_buildings::MeshData>> mesh_cache_;
  int last_frame_triangles_ = 0;
};

}  // namespace rp::dashboard::atlas_scene
