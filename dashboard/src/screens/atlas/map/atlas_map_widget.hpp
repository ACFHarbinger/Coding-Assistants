// CPU-only QPainter map canvas for the native dashboard Lore Atlas (#263, #276 U4).
// Zero OpenGL, zero GPU lock, async off-UI-thread plate decode & SHA-256 verification.
// Strict 6-layer compositing (U0 §5, U8b #284):
//   L1 Validated Base Plate / AtlasPlatePyramid (SHA-256 + size guard, Rule 6)
//   L2 Feathered Region Art Vignette Layer (55% desat on inferred, 35% at 4x/nudge, none on open)
//   L2.5 Deep-Zoom Building Layer (fades in 1.8x->2.5x+, above region art & below pins;
//        sprite from $ROGUE_PLAY_DATA/atlas/models/<region_id>/<building_id>.png or outline marker)
//   L3 Locked Confidence Halo & Drafted-Coordinate Ring (always above art, Rule 3)
//   L4 Picked Pin Medallions & Zoom-Tiered Character Portrait Pips (U1 + Rule 7 Safe Share)
//   L5 Decluttered Pin Labels (8-slot pip-aware AABB, zero overlaps at 1x/2x/4x)
//   L6 Animated Portrait / Building Hover Card, Zoom + Layers Popover HUD & Confidence Legend
#pragma once

#include <QElapsedTimer>
#include <QFont>
#include <QImage>
#include <QMap>
#include <QPointF>
#include <QRect>
#include <QSet>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <atomic>
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

#include "atlas_change_highlight.hpp"
#include "atlas_model.hpp"
#include "screens/atlas/scene/scene_nav_model.hpp"

class QCheckBox;
class QFrame;
class QLabel;
class QSlider;
class QTimer;
class QToolButton;
class QVariantAnimation;

#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
namespace rp::dashboard {
class ApiClient;
}
#endif

namespace rp::dashboard::atlas {

// Optional high-res tile overlay callback painted by AtlasPlatePyramid on top of
// (or replacing) the validated base plate and underneath region art & pins.
// Never called if the base plate fails SHA-256 / dimension validation (Rule 6).
using TileOverlayProvider = std::function<void(QPainter& painter, const MapView& view,
                                               const QRect& viewport, int plate_w, int plate_h)>;

// Async byte fetcher for U1 portraits (`GET /lore/portrait/<id>?size=thumb&safe=0|1`).
using PortraitFetcher = std::function<void(
    const QString& url_path, std::function<void(bool ok, const QByteArray& bytes)> done)>;

class AtlasMapWidget : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasMapWidget(QWidget* parent = nullptr);
  ~AtlasMapWidget() override;

  // Data loading (zero markdown parsing; consumes /lore/index v0 or world_map.json).
  bool set_index_json(const std::string& json_text, std::string* error_out = nullptr);
  bool set_world_map_json(const std::string& json_text, std::string* error_out = nullptr);
  bool set_atlas_json(const std::string& json_text, std::string* error_out = nullptr);
  void set_model(AtlasMapModel model);
  const AtlasMapModel& model() const { return model_; }

  // Asset roots & U1 portrait transport (U3 shell plugs in ApiClient + roots on attach).
#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
  void set_api_client(rp::dashboard::ApiClient* api);
#endif
  void set_portrait_fetcher(PortraitFetcher fetcher);
  void set_repo_root(const QString& repo_root);
  void set_data_root(const QString& data_root);
  // Direct test/injection helpers for portraits, U7 region art & U8b building sprites.
  void set_portrait_image(const QString& character_id, const QImage& image,
                          bool for_safe_mode = false);
  void set_region_art_image(const QString& region_id, const QImage& image);
  void set_building_sprite_image(const QString& region_id, const QString& building_id,
                                 const QImage& image);
  void clear_portrait_cache();

  // Plate loading & integrity guard (Roadmap Rule 6).
  void set_plate_path_async(const QString& file_path);
  void load_plate_direct(const QImage& image, const std::string& sha256_hex);

  bool plate_loading() const { return plate_loading_; }
  const PlateValidation& plate_validation() const { return plate_validation_; }
  bool plate_valid() const { return plate_validation_.ok && !plate_image_.isNull(); }

  // Camera & navigation (U0 §2: 280 ms OutCubic fly-to when animations_enabled && !nudge_mode).
  const MapView& view_state() const { return view_; }
  void set_view_state(const MapView& view);
  void fit_to_window();
  void set_zoom(double target_zoom);
  void zoom_in();
  void zoom_out();
  bool focus_pin(const QString& pin_id, double target_zoom = 2.4);
  bool focus_character(const QString& character_id, double target_zoom = 2.0);
  void focus_uv_at(double u, double v, double target_zoom, bool allow_animation = true);

  // Maps-style continuous zoom & LOD hooks (Lane 21).
  atlas_scene::AtlasZoomLevel current_zoom_level() const { return current_zoom_level_; }
  static QString format_zoom_hud_text(double zoom, atlas_scene::AtlasZoomLevel level);
  QString zoom_hud_text() const;
  QToolButton* street_view_hud_button() const { return street_view_btn_; }
  void request_enter_scene();
  void set_lod_hook(atlas_scene::LodCallback cb);
  void set_continuous_scene_zoom_enabled(bool enabled) { continuous_scene_zoom_enabled_ = enabled; }
  bool continuous_scene_zoom_enabled() const { return continuous_scene_zoom_enabled_; }
  bool pan_inertia_active() const { return pan_inertia_.coasting; }
  bool smooth_zoom_active() const { return smooth_zoom_.active; }

  // Selection, filtering & highlights (for Shell #264 / U3 & Graph #265 / U2).
  void set_selected_pin(const QString& pin_id);
  QString selected_pin() const { return QString::fromStdString(layout_opts_.selected_pin_id); }
  void set_hovered_pin(const QString& pin_id);
  QString hovered_item_id() const { return QString::fromStdString(layout_opts_.hovered_item_id); }

  void set_undecided_only(bool enabled);
  bool undecided_only() const { return layout_opts_.undecided_only; }

  void set_search_query(const QString& query);
  QString search_query() const { return QString::fromStdString(layout_opts_.search_query); }

  void set_highlighted_pins(const QSet<QString>& pin_ids);
  void set_clustering_enabled(bool enabled);
  void set_show_hud(bool visible);

  // U4 Controls (Safe Share Rule 7, Region Art Layer U0 §5, Pin Portraits, Motion U0 §2).
  void set_safe_share(bool enabled);
  bool safe_share() const { return safe_share_; }

  void set_animations_enabled(bool enabled);
  bool animations_enabled() const { return animations_enabled_; }
  bool is_animating() const;
  void finish_animations_now();

  void set_region_art_enabled(bool enabled);
  bool region_art_enabled() const { return region_art_enabled_; }
  void set_region_art_opacity(double opacity);  // [0.0 .. 1.0], default 0.80
  double region_art_opacity() const { return region_art_opacity_; }

  void set_pin_portraits_enabled(bool enabled);
  bool pin_portraits_enabled() const { return layout_opts_.show_pin_portraits; }

  void set_pin_medallions_enabled(bool enabled);
  bool pin_medallions_enabled() const { return layout_opts_.show_pin_medallions; }

  // #303: "Changed since…" highlight layer from GET /lore/changes.
  void set_changed_since_enabled(bool enabled);
  bool changed_since_enabled() const { return changed_since_enabled_; }
  void set_change_highlights(MapChangeHighlights highlights);
  const MapChangeHighlights& change_highlights() const { return change_highlights_; }
  QString changed_since_layers_label() const;

  // U8b (#284): deep-zoom building layer toggle & selection/hover helpers.
  void set_buildings_enabled(bool enabled);
  bool buildings_enabled() const { return buildings_enabled_; }
  void set_selected_building(const QString& region_id, const QString& building_id);
  QString selected_building_id() const { return QString::fromStdString(selected_building_id_); }
  QString selected_building_region_id() const {
    return QString::fromStdString(selected_building_region_id_);
  }
  void set_hovered_building(const QString& region_id, const QString& building_id);
  QString hovered_building_id() const { return QString::fromStdString(hovered_building_id_); }
  QString hovered_building_region_id() const {
    return QString::fromStdString(hovered_building_region_id_);
  }

  void set_layers_popover_visible(bool visible);
  bool layers_popover_visible() const;

  // Extension hooks for tiles/ (AtlasPlatePyramid + PinNudgeWorkbench + Poster Export #297).
  void set_tile_overlay_provider(TileOverlayProvider provider, bool replaces_plate = false);
  QImage validated_plate() const { return plate_valid() ? plate_image_ : QImage(); }
  void set_nudge_mode(bool enabled);
  bool nudge_mode() const { return nudge_mode_; }
  void set_pin_uv_override(const QString& pin_id, double u, double v);
  void clear_pin_uv_overrides();
  void set_building_uv_override(const QString& region_id, const QString& building_id,
                                double u, double v);
  void clear_building_uv_overrides();

  // Thread-safe value snapshot for off-UI-thread CPU QPainter poster export (#297).
  // When safe_share == true, portrait_cache NEVER contains unmasked safe=0 images for
  // characters not provably T0 (Roadmap Rule 7).
  struct ExportSnapshot {
    AtlasMapModel model;
    QImage plate_image;
    bool plate_valid = false;
    std::string plate_sha256;
    LayoutOptions layout_opts;
    std::map<std::string, Point2D> building_uv_overrides;
    bool safe_share = false;
    bool region_art_enabled = true;
    double region_art_opacity = 0.80;
    bool buildings_enabled = true;
    bool changed_since_enabled = false;
    MapChangeHighlights change_highlights;
    bool nudge_mode = false;
    std::string selected_building_region_id;
    std::string selected_building_id;
    QFont base_font;
    QMap<QString, QImage> portrait_cache;       // keyed by lowercase char_id (already Safe-Share filtered!)
    QMap<QString, QImage> medallion_cache;
    QMap<QString, QImage> medallion_desat_cache;
    QMap<QString, QImage> region_vignette_cache;
    QMap<QString, QImage> region_vignette_desat;
    QMap<QString, QImage> building_sprite_cache;
    QMap<QString, QImage> building_sprite_desat;
  };
  ExportSnapshot capture_export_snapshot() const;
  static void render_export_snapshot(
      QPainter& p,
      const ExportSnapshot& snap,
      const MapView& logical_view,
      const QRectF& logical_viewport,
      double scale,
      const TileOverlayProvider& plate_painter,
      bool include_legend,
      const std::function<void(int percent, const QString& stage)>& progress_cb = {},
      const std::atomic<bool>* cancel_flag = nullptr);

  // Read-only inspection helpers (used by GUI smoke tests & accessibility).
  const std::vector<LaidOutItem>& laid_out_items() const { return laid_out_; }
  const std::vector<LaidOutBuilding>& laid_out_buildings() const { return laid_out_buildings_; }
  bool hover_card_visible() const { return hover_card_visible_; }
  QRect hover_card_rect() const { return hover_card_rect_; }
  int drawn_pin_count() const { return last_drawn_pin_count_; }
  int drawn_region_art_count() const { return last_drawn_region_art_count_; }
  int drawn_building_count() const { return last_drawn_building_count_; }
  int drawn_portrait_pip_count() const { return last_drawn_pip_count_; }
  int drawn_changed_pin_count() const { return last_drawn_changed_pin_count_; }
  int drawn_changed_building_count() const { return last_drawn_changed_building_count_; }
  bool pulse_timer_active() const;
  QString last_hover_change_text() const { return last_hover_change_text_; }
  double hover_anim_progress() const { return hover_anim_progress_; }
  double cluster_fan_progress() const { return cluster_fan_progress_; }

 signals:
  void pin_clicked(const QString& pin_id);
  void cluster_clicked(const QString& cluster_id, const QStringList& member_pin_ids);
  void pin_hovered(const QString& pin_id);
  void building_clicked(const QString& region_id, const QString& building_id);
  void building_hovered(const QString& region_id, const QString& building_id);
  void pin_nudged(const QString& pin_id, double u, double v);
  void nudge_finished(const QString& pin_id, double from_u, double from_v, double to_u,
                      double to_v);
  void building_nudged(const QString& region_id, const QString& building_id, double u, double v);
  void building_nudge_finished(const QString& region_id, const QString& building_id,
                               double from_u, double from_v, double to_u, double to_v);
  void plate_validation_changed(bool valid, const QString& message);
  void plate_load_finished(bool valid);
  void view_changed(double zoom, double pan_x, double pan_y);
  void zoom_level_changed(int level, double zoom);
  void enter_scene_requested(const QString& region_id, double u, double v, double zoom);
  void region_art_toggled(bool enabled);
  void buildings_layer_toggled(bool enabled);
  void pin_portraits_toggled(bool enabled);
  void changed_since_toggled(bool enabled);

 protected:
  bool event(QEvent* ev) override;
  void paintEvent(QPaintEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void mouseDoubleClickEvent(QMouseEvent* event) override;
  void wheelEvent(QWheelEvent* event) override;
  void leaveEvent(QEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;

 private:
  void rebuild_layout(bool trigger_cluster_anim = false);
  void position_hud();
  void update_hud_label();
  void update_changed_since_checkbox_label();
  void apply_plate_result(uint64_t gen, const PlateValidation& validation, QImage image);
  void load_region_assets_async();
  void request_character_portrait(const std::string& char_id);
  QString portrait_cache_key(const std::string& char_id, bool safe) const;

  void animate_view_to(const MapView& target, bool allow_animation = true);
  void cancel_fly_animation();
  void step_nav_motion();
  void stop_nav_motion();
  void update_zoom_level_and_lod(bool allow_scene_enter);
  QString nearest_region_id_for_uv(double u, double v) const;
  void start_hover_animation(bool showing);
  void sync_selection_pulse_timer();
  QPointF animated_item_pos(const LaidOutItem& item) const;

  void paint_plate(QPainter& p);
  void paint_region_art_layer(QPainter& p);
  void paint_building_layer(QPainter& p);
  void paint_hash_mismatch_banner(QPainter& p);
  void paint_item(QPainter& p, const LaidOutItem& item);
  void paint_portrait_disc(QPainter& p, const QRectF& rect, const std::string& char_id,
                           double rim_width, bool show_mini_badge);
  void paint_hover_card(QPainter& p, const LaidOutItem& item);
  void paint_building_hover_card(QPainter& p, const LaidOutBuilding& bldg);
  void paint_legend(QPainter& p);
  void set_hovered_item(std::string item_id);
  void set_hovered_building_internal(std::string region_id, std::string building_id);
  static QString building_cache_key(const std::string& region_id, const std::string& building_id);
  Point2D current_uv(const std::string& pin_id) const;
  Point2D current_building_uv(const std::string& region_id, const std::string& building_id) const;
  void nudge_selected_by_plate_px(double dx, double dy);
  void nudge_selected_building_by_plate_px(double dx, double dy);

  AtlasMapModel model_;
  QImage plate_image_;
  PlateValidation plate_validation_;
  bool plate_loading_ = false;
  bool has_fitted_once_ = false;

  MapView view_;
  LayoutOptions layout_opts_;
  std::vector<LaidOutItem> laid_out_;
  std::vector<LaidOutBuilding> laid_out_buildings_;
  int last_drawn_pin_count_ = 0;
  int last_drawn_region_art_count_ = 0;
  int last_drawn_building_count_ = 0;
  int last_drawn_pip_count_ = 0;
  int last_drawn_changed_pin_count_ = 0;
  int last_drawn_changed_building_count_ = 0;
  QString last_hover_change_text_;

  bool hover_card_visible_ = false;
  QRect hover_card_rect_;

  // U4 / U8b state: Safe Share, Region Art, Deep-Zoom Buildings, Portraits & Animations
#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
  rp::dashboard::ApiClient* api_ = nullptr;
#endif
  PortraitFetcher portrait_fetcher_;
  QString repo_root_;
  QString data_root_;
  bool safe_share_ = false;
  bool animations_enabled_ = true;
  bool region_art_enabled_ = true;
  double region_art_opacity_ = 0.80;
  bool buildings_enabled_ = true;
  bool changed_since_enabled_ = false;
  MapChangeHighlights change_highlights_;
  std::string selected_building_region_id_;
  std::string selected_building_id_;
  std::string hovered_building_region_id_;
  std::string hovered_building_id_;

  // Cached decoded & processed art assets (all CPU QImage, off-thread prepared).
  QMap<QString, QImage> portrait_cache_;          // key: "<char_id>|safe=<0|1>"
  QSet<QString> portrait_in_flight_;
  QMap<QString, QImage> medallion_cache_;         // key: "<region_id>"
  QMap<QString, QImage> medallion_desat_cache_;   // key: "<region_id>" (55% desat for inferred)
  QMap<QString, QImage> region_vignette_cache_;   // key: "<region_id>" (feathered RGBA)
  QMap<QString, QImage> region_vignette_desat_;   // key: "<region_id>" (55% desat for inferred)
  QMap<QString, QImage> custom_region_art_;       // injected via set_region_art_image()
  QMap<QString, QImage> building_sprite_cache_;   // key: "<region_id>/<building_id>"
  QMap<QString, QImage> building_sprite_desat_;   // key: "<region_id>/<building_id>" (55% desat)
  QMap<QString, QImage> custom_building_sprites_; // injected via set_building_sprite_image()

  // Animation state (U0 §2: interruptible OutCubic + InOutSine selection pulse)
  QVariantAnimation* fly_anim_ = nullptr;
  MapView fly_start_view_{};
  MapView fly_target_view_{};

  QVariantAnimation* hover_anim_ = nullptr;
  double hover_anim_progress_ = 1.0;

  QVariantAnimation* cluster_anim_ = nullptr;
  double cluster_fan_progress_ = 1.0;
  std::map<std::string, Point2D> cluster_from_pos_;
  std::map<std::string, Point2D> last_pin_screen_pos_;
  bool prev_causeway_clustered_ = false;
  bool has_prev_layout_ = false;

  QTimer* pulse_timer_ = nullptr;
  QElapsedTimer pulse_clock_;
  double selection_pulse_alpha_ = 0.92;

  // Lane 21: continuous smooth zoom, pan inertia & LOD state.
  QTimer* nav_motion_timer_ = nullptr;
  QElapsedTimer nav_motion_clock_;
  QElapsedTimer pan_drag_clock_;
  atlas_scene::ZoomThresholds zoom_thresholds_;
  atlas_scene::SmoothZoomState smooth_zoom_;
  atlas_scene::PanInertiaState pan_inertia_;
  atlas_scene::AtlasZoomLevel current_zoom_level_ = atlas_scene::AtlasZoomLevel::World;
  atlas_scene::LodCallback lod_hook_;
  bool continuous_scene_zoom_enabled_ = true;

  // Interaction state
  bool dragging_pan_ = false;
  bool dragging_nudge_ = false;
  bool nudging_is_building_ = false;
  bool nudge_focus_building_ = false;
  bool pointer_moved_during_press_ = false;
  QPointF press_pos_;
  QPointF last_drag_pos_;
  std::string nudging_pin_id_;
  std::string nudging_building_region_id_;
  std::string nudging_building_id_;
  Point2D nudge_start_uv_{};
  std::map<std::string, Point2D> building_uv_overrides_;
  bool nudge_mode_ = false;

  // Extension hook for AtlasPlatePyramid.
  TileOverlayProvider tile_overlay_provider_;
  bool overlay_replaces_plate_ = false;

  // Async background workers (joined cleanly in destructor).
  std::atomic<uint64_t> load_generation_{0};
  std::atomic<uint64_t> art_generation_{0};
  std::atomic<uint64_t> portrait_generation_{0};
  std::thread loader_thread_;
  std::thread art_thread_;

  // Compact zoom + Layers HUD overlay
  QWidget* hud_bar_ = nullptr;
  QToolButton* zoom_out_btn_ = nullptr;
  QLabel* zoom_label_ = nullptr;
  QToolButton* zoom_in_btn_ = nullptr;
  QToolButton* fit_btn_ = nullptr;
  QToolButton* street_view_btn_ = nullptr;
  QToolButton* layers_btn_ = nullptr;
  QFrame* layers_popover_ = nullptr;
  QCheckBox* region_art_chk_ = nullptr;
  QCheckBox* buildings_chk_ = nullptr;
  QCheckBox* pin_portraits_chk_ = nullptr;
  QCheckBox* changed_since_chk_ = nullptr;
  QCheckBox* confidence_locked_chk_ = nullptr;
  QSlider* region_opacity_slider_ = nullptr;
  QLabel* region_opacity_label_ = nullptr;
  bool show_hud_ = true;
};

}  // namespace rp::dashboard::atlas
