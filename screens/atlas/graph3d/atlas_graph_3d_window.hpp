#pragma once

// Standalone pop-out 3D relationship graph window for the Lore Atlas (#274, lane U2).
//
// Built with Qt Quick 3D (View3D embedded in QQuickWidget) inside an independent top-level
// QWidget window (draggable/maximizable on a second monitor). Strictly lazy on demand
// (Roadmap Rule 9): opening the main Atlas screen never instantiates this window or Qt Quick 3D.

#include <QElapsedTimer>
#include <QHash>
#include <QImage>
#include <QObject>
#include <QQuickImageProvider>
#include <QString>
#include <QTimer>
#include <QVariantList>
#include <QVector3D>
#include <QWidget>

#include <cstdint>
#include <filesystem>
#include <memory>
#include <string>

#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_geometry.hpp"
#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

class QLabel;
class QPushButton;
class QQuickWidget;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas_graph_3d {

struct PortraitCacheEntry {
  QImage image;
  bool masked = false;
  bool loaded = false;
};

// Renders crisp 160x160 circular portrait medallions (with confidence rim, selection halo,
// face-weighted crop, T0 Safe Share mask, or "?" monogram fallback) for Qt Quick 3D nodes.
class AtlasPortraitImageProvider : public QQuickImageProvider {
 public:
  AtlasPortraitImageProvider();

  void set_layout(const Graph3DLayout& layout);
  void set_portrait_image(const QString& id, const QImage& img, bool masked);
  void clear_portraits();

  QImage requestImage(const QString& id, QSize* size, const QSize& requested_size) override;

 private:
  struct NodeVisualMeta {
    QString display;
    QString kind;
    QString monogram;
    QString accent_hex;
    ConfidenceVisual conf = ConfidenceVisual::Decided;
    bool has_portrait = false;
  };

  QHash<QString, NodeVisualMeta> meta_;
  QHash<QString, PortraitCacheEntry> cache_;
};

// QML bridge driving the View3D camera, 1-hop edge geometries, pickable nodes,
// and 2D screen-space labels.
class Graph3DController : public QObject {
  Q_OBJECT
  Q_PROPERTY(QVector3D camPos READ cam_pos NOTIFY camera_changed)
  Q_PROPERTY(double camYawDeg READ cam_yaw_deg NOTIFY camera_changed)
  Q_PROPERTY(double camPitchDeg READ cam_pitch_deg NOTIFY camera_changed)
  Q_PROPERTY(int cameraRev READ camera_rev NOTIFY camera_changed)
  Q_PROPERTY(QVariantList nodesModel READ nodes_model NOTIFY scene_changed)
  Q_PROPERTY(QVariantList activeEdgeLabelsModel READ active_edge_labels_model NOTIFY scene_changed)
  Q_PROPERTY(double backgroundEdgeOpacity READ background_edge_opacity NOTIFY scene_changed)
  Q_PROPERTY(bool reducedMotion READ reduced_motion NOTIFY motion_changed)
  Q_PROPERTY(bool labelsVisible READ labels_visible NOTIFY labels_visibility_changed)
  Q_PROPERTY(QString emptyMessage READ empty_message NOTIFY empty_message_changed)
  Q_PROPERTY(float innerRingRadius READ inner_ring_radius CONSTANT)
  Q_PROPERTY(float midRingRadius READ mid_ring_radius CONSTANT)
  Q_PROPERTY(float outerRingRadius READ outer_ring_radius CONSTANT)
  Q_PROPERTY(float floorY READ floor_y CONSTANT)

  Q_PROPERTY(QObject* solidBgGeometry READ solid_bg_geometry CONSTANT)
  Q_PROPERTY(QObject* dashedBgGeometry READ dashed_bg_geometry CONSTANT)
  Q_PROPERTY(QObject* bidirBgGeometry READ bidir_bg_geometry CONSTANT)
  Q_PROPERTY(QObject* undirBgGeometry READ undir_bg_geometry CONSTANT)
  Q_PROPERTY(QObject* solidActiveGeometry READ solid_active_geometry CONSTANT)
  Q_PROPERTY(QObject* dashedActiveGeometry READ dashed_active_geometry CONSTANT)
  Q_PROPERTY(QObject* bidirActiveGeometry READ bidir_active_geometry CONSTANT)
  Q_PROPERTY(QObject* undirActiveGeometry READ undir_active_geometry CONSTANT)

 public:
  explicit Graph3DController(QObject* parent = nullptr);

  void set_index(const rp::dashboard::atlas_shell::AtlasIndex& index);
  void set_filters(const QString& query, bool undecided_only, bool show_mechanics);
  void set_safe_share(bool safe_share);
  void set_selected_id(const QString& id);
  void set_reduced_motion(bool reduced);
  void set_auto_orbit(bool enabled);
  void set_portrait_image(const QString& id, const QImage& img, bool masked);
  void clear_portraits();
  QImage medallion_image_for(const QString& id) const;

  Q_INVOKABLE void orbitBy(double delta_yaw_deg, double delta_pitch_deg);
  Q_INVOKABLE void panBy(double dx_pixels, double dy_pixels, double viewport_height);
  Q_INVOKABLE void zoomBy(double scale_factor);
  Q_INVOKABLE void resetCamera();
  Q_INVOKABLE void applyCameraPreset(int preset, double viewport_aspect);
  Q_INVOKABLE void focusSelected();
  Q_INVOKABLE void focusNode(const QString& id);
  Q_INVOKABLE void selectFromPick(const QString& object_name);
  Q_INVOKABLE void focusFromPick(const QString& object_name);
  Q_INVOKABLE void hoverFromPick(const QString& object_name);

  QVector3D cam_pos() const;
  double cam_yaw_deg() const { return camera_.yaw_deg; }
  double cam_pitch_deg() const { return camera_.pitch_deg; }
  int camera_rev() const { return camera_rev_; }
  QVariantList nodes_model() const { return nodes_model_; }
  QVariantList active_edge_labels_model() const { return active_edge_labels_model_; }
  double background_edge_opacity() const { return view_state_.background_edge_opacity; }
  bool reduced_motion() const { return reduced_motion_; }
  bool auto_orbit() const { return auto_orbit_; }
  bool labels_visible() const { return labels_visible_; }
  QString empty_message() const { return empty_message_; }
  void set_labels_visible(bool visible);
  void set_empty_message(const QString& message);

  float inner_ring_radius() const { return static_cast<float>(layout_.inner_ring_radius); }
  float mid_ring_radius() const { return static_cast<float>(layout_.mid_ring_radius); }
  float outer_ring_radius() const { return static_cast<float>(layout_.outer_ring_radius); }
  float floor_y() const { return static_cast<float>(layout_.floor_y); }

  QObject* solid_bg_geometry() const { return solid_bg_; }
  QObject* dashed_bg_geometry() const { return dashed_bg_; }
  QObject* bidir_bg_geometry() const { return bidir_bg_; }
  QObject* undir_bg_geometry() const { return undir_bg_; }
  QObject* solid_active_geometry() const { return solid_active_; }
  QObject* dashed_active_geometry() const { return dashed_active_; }
  QObject* bidir_active_geometry() const { return bidir_active_; }
  QObject* undir_active_geometry() const { return undir_active_; }

  const Graph3DLayout& layout() const { return layout_; }
  const Graph3DViewState& view_state() const { return view_state_; }
  const OrbitCamera3D& camera() const { return camera_; }
  QString selected_id() const { return QString::fromStdString(filter_.selected_id); }

 signals:
  void camera_changed();
  void camera_nudged();
  void scene_changed();
  void motion_changed();
  void labels_visibility_changed();
  void empty_message_changed();
  void node_selected_by_user(const QString& id);
  void selection_cleared_by_user();

 private:
  void rebuild_scene();
  void refresh_node_textures();
  QImage render_medallion(const Graph3DNode& node, bool selected) const;
  void start_fly_to(const OrbitCamera3D& destination);
  void on_anim_tick();
  static QString parse_picked_node_id(const QString& object_name);

  rp::dashboard::atlas_shell::AtlasIndex index_;
  Graph3DLayout layout_;
  Graph3DFilter filter_;
  Graph3DViewState view_state_;
  bool safe_share_ = false;
  int texture_rev_ = 1;
  QHash<QString, PortraitCacheEntry> portrait_cache_;

  OrbitCamera3D camera_;
  OrbitCamera3D fly_from_;
  OrbitCamera3D fly_to_;
  bool flying_ = false;
  QElapsedTimer fly_clock_;
  QTimer anim_timer_;
  int camera_rev_ = 1;
  bool reduced_motion_ = false;
  bool auto_orbit_ = false;
  bool labels_visible_ = true;
  QString empty_message_;

  QVariantList nodes_model_;
  QVariantList active_edge_labels_model_;

  EdgeRibbonGeometry* solid_bg_ = nullptr;
  EdgeRibbonGeometry* dashed_bg_ = nullptr;
  EdgeRibbonGeometry* bidir_bg_ = nullptr;
  EdgeRibbonGeometry* undir_bg_ = nullptr;
  EdgeRibbonGeometry* solid_active_ = nullptr;
  EdgeRibbonGeometry* dashed_active_ = nullptr;
  EdgeRibbonGeometry* bidir_active_ = nullptr;
  EdgeRibbonGeometry* undir_active_ = nullptr;
};

// Independent top-level pop-out window hosting the Qt Quick 3D relationship graph.
class AtlasGraph3DWindow : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasGraph3DWindow(QWidget* parent = nullptr);
  ~AtlasGraph3DWindow() override;

  void set_api_client(rp::dashboard::ApiClient* api);
  void set_repo_root(std::filesystem::path repo_root);

  // Synced state setters (called by AtlasWidget or standalone demo/tests).
  void set_index(const rp::dashboard::atlas_shell::AtlasIndex& index);
  void set_selected_id(const QString& id);
  void set_filters(const QString& query, bool undecided_only, bool show_mechanics);
  void set_safe_share(bool safe_share);
  void set_reduced_motion(bool reduced);
  void set_auto_orbit(bool enabled);

  // Camera actions.
  void reset_camera();
  void focus_selected();
  void fit_camera();
  void apply_camera_preset(CameraPreset preset);
  int active_view_preset() const { return active_view_preset_; }

  // Inspection getters for tests and sync checks.
  QString selected_id() const { return controller_->selected_id(); }
  bool show_mechanics() const { return show_mechanics_; }
  bool undecided_only() const { return undecided_only_; }
  bool safe_share() const { return safe_share_; }
  bool reduced_motion() const { return reduced_motion_; }
  bool auto_orbit() const { return auto_orbit_; }
  bool labels_visible() const;
  void set_labels_visible(bool visible);
  QString empty_state_text() const;
  QString search_query() const { return query_; }
  const Graph3DLayout& layout() const { return controller_->layout(); }
  const Graph3DViewState& view_state() const { return controller_->view_state(); }
  const OrbitCamera3D& camera() const { return controller_->camera(); }
  QQuickWidget* quick_widget() const { return quick_widget_; }
  bool quick_ready() const;
  QString selection_summary_text() const;

 signals:
  void entity_selected(const QString& id);
  void jump_on_map_requested(const QString& id);
  void show_mechanics_toggled(bool enabled);
  void undecided_only_toggled(bool enabled);
  void safe_share_toggled(bool enabled);
  void window_closed();

 protected:
  void closeEvent(QCloseEvent* event) override;

 private:
  void build_ui();
  void setup_shortcuts();
  void sync_header_buttons();
  void sync_view_buttons();
  void refresh_bottom_bar();
  void refresh_empty_state();
  void load_portraits();
  void apply_offline_portrait(const Graph3DNode& node);

  rp::dashboard::ApiClient* api_ = nullptr;
  std::filesystem::path repo_root_;
  uint64_t portrait_fetch_gen_ = 0;

  QString query_;
  bool undecided_only_ = false;
  bool show_mechanics_ = false;  // Roadmap Rule 4: defaults OFF
  bool safe_share_ = false;      // Roadmap Rule 7: safe=1 masks above-T0 server-side
  bool reduced_motion_ = false;
  bool auto_orbit_ = false;
  bool syncing_ui_ = false;
  bool index_set_ = false;
  int active_view_preset_ = -1;

  Graph3DController* controller_ = nullptr;
  AtlasPortraitImageProvider* portrait_provider_ = nullptr;  // Owned by QQmlEngine
  QQuickWidget* quick_widget_ = nullptr;

  // Header controls.
  QPushButton* gdd_btn_ = nullptr;
  QPushButton* safe_btn_ = nullptr;
  QPushButton* undecided_btn_ = nullptr;
  QPushButton* orbit_btn_ = nullptr;
  QPushButton* motion_btn_ = nullptr;
  QPushButton* focus_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* fit_btn_ = nullptr;
  QPushButton* front_btn_ = nullptr;
  QPushButton* quarter_btn_ = nullptr;
  QPushButton* top_btn_ = nullptr;
  QPushButton* labels_btn_ = nullptr;
  QLabel* renderer_badge_ = nullptr;
  QLabel* empty_fallback_ = nullptr;

  // Bottom bar controls.
  QLabel* selection_badge_ = nullptr;
  QLabel* selection_summary_ = nullptr;
  QPushButton* jump_map_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_graph_3d
