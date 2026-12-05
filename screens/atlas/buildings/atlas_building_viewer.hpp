#pragma once

// Standalone Qt Quick 3D glTF/GLB Building Model Viewer window for the Lore Atlas
// (#278, lane U6). Opens strictly on demand from the Region side panel (Rule 9).
// Loads local `.glb` / `.gltf` files only; never starts Blender or ComfyUI.

#include <QElapsedTimer>
#include <QObject>
#include <QQuick3DGeometry>
#include <QString>
#include <QTimer>
#include <QUrl>
#include <QVector3D>
#include <QWidget>

#include <filesystem>
#include <string>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

class QFrame;
class QLabel;
class QLineEdit;
class QPushButton;
class QQuickWidget;
class QVBoxLayout;

namespace rp::dashboard::atlas_buildings {

// Procedural concentric warm-gold turntable plinth rendered underneath the loaded glTF model.
class TurntablePlinthGeometry : public QQuick3DGeometry {
  Q_OBJECT
  Q_PROPERTY(float radius READ radius WRITE set_radius NOTIFY geometry_changed)
  Q_PROPERTY(float plinthY READ plinth_y WRITE set_plinth_y NOTIFY geometry_changed)

 public:
  explicit TurntablePlinthGeometry(QQuick3DObject* parent = nullptr);

  float radius() const { return radius_; }
  void set_radius(float r);

  float plinth_y() const { return plinth_y_; }
  void set_plinth_y(float y);

 signals:
  void geometry_changed();

 private:
  void rebuild();

  float radius_ = 5.5f;
  float plinth_y_ = 0.0f;
};

// QML controller driving the View3D turntable camera, RuntimeLoader glTF source,
// lighting preset, wireframe/clay overrides, and empty placeholder state.
class BuildingViewerController : public QObject {
  Q_OBJECT
  Q_PROPERTY(QVector3D camPos READ cam_pos NOTIFY camera_changed)
  Q_PROPERTY(double camYawDeg READ cam_yaw_deg NOTIFY camera_changed)
  Q_PROPERTY(double camPitchDeg READ cam_pitch_deg NOTIFY camera_changed)
  Q_PROPERTY(float clipNear READ clip_near NOTIFY camera_changed)
  Q_PROPERTY(float clipFar READ clip_far NOTIFY camera_changed)
  Q_PROPERTY(QUrl modelSourceUrl READ model_source_url NOTIFY source_changed)
  Q_PROPERTY(bool hasModel READ has_model NOTIFY model_changed)
  Q_PROPERTY(bool modelLoaded READ model_loaded NOTIFY model_changed)
  Q_PROPERTY(QString modelError READ model_error NOTIFY model_changed)
  Q_PROPERTY(int lightingPreset READ lighting_preset_int NOTIFY shading_changed)
  Q_PROPERTY(bool wireframeEnabled READ wireframe_enabled NOTIFY shading_changed)
  Q_PROPERTY(bool clayOverride READ clay_override NOTIFY shading_changed)
  Q_PROPERTY(bool reducedMotion READ reduced_motion NOTIFY motion_changed)
  Q_PROPERTY(float plinthRadius READ plinth_radius NOTIFY model_changed)
  Q_PROPERTY(float plinthY READ plinth_y NOTIFY model_changed)
  Q_PROPERTY(QString placeholderHeadline READ placeholder_headline NOTIFY model_changed)
  Q_PROPERTY(QString placeholderHint READ placeholder_hint NOTIFY model_changed)
  Q_PROPERTY(QString placeholderStatus READ placeholder_status NOTIFY model_changed)

 public:
  explicit BuildingViewerController(QObject* parent = nullptr);

  void load_local_model(const std::filesystem::path& file_path, const QString& expected_hint,
                        bool force_reload = false);
  void set_empty_placeholder(const QString& headline, const QString& expected_hint,
                             const QString& status_note);

  void set_lighting_preset(LightingPreset preset);
  void set_camera_view_preset(CameraViewPreset preset);
  void set_wireframe_enabled(bool enabled);
  void set_reduced_motion(bool reduced);
  void set_auto_rotate(bool enabled);

  Q_INVOKABLE void orbitBy(double delta_yaw_deg, double delta_pitch_deg);
  Q_INVOKABLE void panBy(double dx_pixels, double dy_pixels, double viewport_height);
  Q_INVOKABLE void zoomBy(double scale_factor);
  Q_INVOKABLE void resetCamera();
  // Frames camera + plinth from bounds known before the GPU loader reports (does not mark
  // the model loaded). Used with the Qt-free mesh bounds on every selection.
  void prime_bounds(const Vec3& bounds_min, const Vec3& bounds_max);
  Q_INVOKABLE void onModelReady(const QVector3D& bounds_min, const QVector3D& bounds_max);
  Q_INVOKABLE void onModelError(const QString& err);

  QVector3D cam_pos() const;
  double cam_yaw_deg() const { return camera_.yaw_deg; }
  double cam_pitch_deg() const { return camera_.pitch_deg; }
  float clip_near() const { return static_cast<float>(std::max(0.05, camera_.model_radius * 0.01)); }
  float clip_far() const { return static_cast<float>(std::max(200.0, camera_.model_radius * 80.0)); }

  QUrl model_source_url() const { return model_source_url_; }
  bool has_model() const { return has_model_; }
  bool model_loaded() const { return model_loaded_; }
  QString model_error() const { return model_error_; }
  int lighting_preset_int() const { return static_cast<int>(preset_); }
  LightingPreset lighting_preset() const { return preset_; }
  int active_view_preset_int() const { return active_view_preset_; }
  bool wireframe_enabled() const { return wireframe_enabled_; }
  bool clay_override() const { return preset_ == LightingPreset::Clay; }
  bool reduced_motion() const { return reduced_motion_; }
  bool auto_rotate() const { return auto_rotate_; }
  float plinth_radius() const { return plinth_radius_; }
  float plinth_y() const { return plinth_y_; }
  QString placeholder_headline() const { return placeholder_headline_; }
  QString placeholder_hint() const { return placeholder_hint_; }
  QString placeholder_status() const { return placeholder_status_; }
  const TurntableCamera3D& camera() const { return camera_; }

 signals:
  void camera_changed();
  void source_changed();
  void model_changed();
  void shading_changed();
  void motion_changed();
  void view_preset_changed();
  void load_finished(bool ok, const QString& error);

 private:
  void start_fly_to(const TurntableCamera3D& destination);
  void on_anim_tick();
  void set_active_view_preset_int(int next);

  // Turntable speed (deg/s) and the ease-in after it starts, so it never jumps.
  static constexpr double kTurntableDegPerSec = 9.0;
  static constexpr double kTurntableEaseInMs = 700.0;

  TurntableCamera3D camera_;
  TurntableCamera3D fly_from_;
  TurntableCamera3D fly_to_;
  bool flying_ = false;
  QElapsedTimer fly_clock_;
  QElapsedTimer spin_clock_;   // since auto-rotate started (ease-in)
  QElapsedTimer frame_clock_;  // since the previous tick (frame-rate independent speed)
  QTimer anim_timer_;

  QUrl model_source_url_;
  bool has_model_ = false;
  bool model_loaded_ = false;
  QString model_error_;
  LightingPreset preset_ = LightingPreset::Dusk;
  int active_view_preset_ = static_cast<int>(CameraViewPreset::Iso);
  bool wireframe_enabled_ = false;
  bool reduced_motion_ = false;
  bool auto_rotate_ = false;
  float plinth_radius_ = 5.8f;
  float plinth_y_ = -0.02f;

  QString placeholder_headline_;
  QString placeholder_hint_;
  QString placeholder_status_;
};

// Independent top-level Qt Quick 3D glTF Building Viewer window (opens lazily on demand).
class AtlasBuildingViewerWindow : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasBuildingViewerWindow(QWidget* parent = nullptr);
  ~AtlasBuildingViewerWindow() override;

  void set_data_root(std::filesystem::path data_root);
  void set_repo_root(std::filesystem::path repo_root);
  // Dev override root (`$RP_ATLAS_MODELS_DIR` by default); scanned before repo and data dir.
  void set_models_override_root(std::filesystem::path override_root);
  const std::filesystem::path& models_override_root() const { return override_root_; }

  // Opens a region by discovering its local glTF/GLB models under
  // `$ROGUE_PLAY_DATA/atlas/models/<region_id>/` (and repo path if cleared).
  void load_region(const QString& region_id, const QString& region_title = {},
                   const QString& placement_confidence = {},
                   const QString& coord_confidence = {});

  // Opens `region_id` (keeping the full region list in the sidebar) and selects + frames
  // `building_id` specifically, displaying its name and confidence chips (U8c #285).
  // When `building_id` is empty, delegates to `load_region(...)`. When `building_id` has no
  // local `.glb`/`.gltf`, displays the per-building missing-model placeholder while keeping
  // sibling region models selectable.
  bool open_building(const QString& region_id, const QString& building_id,
                     const QString& region_title = {},
                     const QString& region_placement_confidence = {},
                     const QString& region_coord_confidence = {},
                     const QString& building_title = {},
                     const QString& building_placement_confidence = {},
                     const QString& building_coord_confidence = {},
                     const QString& building_source = {});

  // Selects one building from the loaded region catalog (or enters empty placeholder).
  bool select_building(const QString& building_id);

  // Re-scans the current region's GLBs on disk and re-selects the active building,
  // forcing a fresh reload even if the same file path was already loaded.
  bool reload_current_region();

  // Steps selection by `delta` (+1 next / -1 previous) across currently visible buildings.
  bool step_building(int delta);

  // Directly loads a single local `.glb`/`.gltf` file (validated local-only).
  bool load_local_file(const std::filesystem::path& file_path, const QString& title = {},
                       ProvenanceKind provenance = ProvenanceKind::NcInternalOnly);

  void set_lighting_preset(LightingPreset preset);
  void set_camera_view_preset(CameraViewPreset preset);
  void set_wireframe_enabled(bool enabled);
  void set_reduced_motion(bool reduced);
  void set_auto_rotate(bool enabled);
  void reset_camera();
  void set_info_panel_visible(bool visible);
  bool is_info_panel_visible() const;
  void set_building_filter(const QString& text);
  QString building_filter() const;
  int visible_building_card_count() const { return visible_building_card_count_; }

  // Inspection getters for tests and sync checks.
  const RegionBuildingsCatalog& catalog() const { return catalog_; }
  QString active_region_id() const { return QString::fromStdString(catalog_.region_id); }
  QString active_building_id() const { return active_building_id_; }
  bool has_active_model() const { return controller_->has_model(); }
  bool model_loaded() const { return controller_->model_loaded(); }
  QString model_error() const { return controller_->model_error(); }
  LightingPreset lighting_preset() const { return controller_->lighting_preset(); }
  bool wireframe_enabled() const { return controller_->wireframe_enabled(); }
  bool reduced_motion() const { return controller_->reduced_motion(); }
  bool auto_rotate() const { return controller_->auto_rotate(); }
  const TurntableCamera3D& camera() const { return controller_->camera(); }
  QQuickWidget* quick_widget() const { return quick_widget_; }
  bool quick_ready() const;
  QString provenance_text() const;
  QString source_path_text() const;
  QString active_building_title() const;
  QString active_building_confidence_summary() const;
  QString placeholder_headline() const { return controller_->placeholder_headline(); }
  QString placeholder_hint() const { return controller_->placeholder_hint(); }

  // Info panel (right of the viewport) for the selected model.
  const BuildingModelInfo& model_info() const { return model_info_; }
  QString info_triangles_text() const;
  QString info_lods_text() const;
  QString info_size_text() const;
  QString info_provenance_text() const;
  QString info_stats_text() const;

 signals:
  void building_selected(const QString& region_id, const QString& building_id);
  void window_closed();

 protected:
  void closeEvent(QCloseEvent* event) override;

 private:
  void build_ui();
  void setup_shortcuts();
  bool select_building_impl(const QString& building_id, bool force_reload);
  void rebuild_building_cards();
  void sync_controls();
  void update_header_for_selection(const BuildingEntry* entry);
  void update_info_panel(const BuildingEntry* entry);

  std::filesystem::path data_root_;
  std::filesystem::path repo_root_;
  std::filesystem::path override_root_;
  BuildingModelInfo model_info_;
  RegionBuildingsCatalog catalog_;
  QString active_building_id_;
  bool syncing_ui_ = false;
  bool info_panel_visible_ = true;
  int visible_building_card_count_ = 0;

  BuildingViewerController* controller_ = nullptr;
  QQuickWidget* quick_widget_ = nullptr;

  // Left region buildings sidebar.
  QLabel* region_title_lbl_ = nullptr;
  QPushButton* prev_building_btn_ = nullptr;
  QPushButton* next_building_btn_ = nullptr;
  QLabel* placement_chip_ = nullptr;
  QLabel* coord_chip_ = nullptr;
  QLineEdit* filter_edit_ = nullptr;
  QVBoxLayout* cards_layout_ = nullptr;

  // Viewport header & toolbar.
  QLabel* viewer_title_lbl_ = nullptr;
  QLabel* building_placement_chip_ = nullptr;
  QLabel* building_coord_chip_ = nullptr;
  QLabel* provenance_badge_ = nullptr;
  QLabel* renderer_badge_ = nullptr;
  QPushButton* dusk_btn_ = nullptr;
  QPushButton* moonlit_btn_ = nullptr;
  QPushButton* warm_btn_ = nullptr;
  QPushButton* clay_btn_ = nullptr;
  QPushButton* wire_btn_ = nullptr;
  QPushButton* reload_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* rotate_btn_ = nullptr;
  QPushButton* motion_btn_ = nullptr;
  QPushButton* info_btn_ = nullptr;
  QPushButton* cam_iso_btn_ = nullptr;
  QPushButton* cam_front_btn_ = nullptr;
  QPushButton* cam_right_btn_ = nullptr;
  QPushButton* cam_back_btn_ = nullptr;
  QPushButton* cam_left_btn_ = nullptr;
  QPushButton* cam_top_btn_ = nullptr;

  // Info panel.
  QFrame* info_panel_ = nullptr;
  QLabel* info_tris_lbl_ = nullptr;
  QLabel* info_lods_lbl_ = nullptr;
  QLabel* info_size_lbl_ = nullptr;
  QLabel* info_prov_pill_ = nullptr;
  QLabel* info_stats_lbl_ = nullptr;

  // Footer.
  QLabel* source_file_lbl_ = nullptr;
};

void register_building_viewer_qml_types();

}  // namespace rp::dashboard::atlas_buildings
