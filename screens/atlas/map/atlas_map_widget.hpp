// CPU-only QPainter map canvas for the native dashboard Lore Atlas (#263, lane B).
// Zero OpenGL, zero GPU lock, async off-UI-thread plate decode & SHA-256 verification.
// Exposes clean hooks for:
//   - Gemini Cross B (#264 Atlas shell: deep links, Ctrl+K, click panel, causeway list, LayoutStore)
//   - Gemini Cross C (#263 lane B: multi-scale tile overlay provider, pin-nudge workbench)
//   - Cursor Cross   (#265 lane D: bidirectional §7 graph selection / highlight sync)
#pragma once

#include <QImage>
#include <QPointF>
#include <QRect>
#include <QSet>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <atomic>
#include <cstdint>
#include <functional>
#include <string>
#include <thread>
#include <vector>

#include "atlas_model.hpp"

class QToolButton;
class QLabel;

namespace rp::dashboard::atlas {

// Optional high-res tile overlay callback painted by Gemini Cross C's tile pyramid
// on top of the validated base plate (and underneath pins). Never called if the
// base plate fails SHA-256 / dimension validation (Roadmap Rule 6).
using TileOverlayProvider = std::function<void(QPainter& painter, const MapView& view,
                                               const QRect& viewport, int plate_w, int plate_h)>;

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

  // Plate loading & integrity guard (Roadmap Rule 6).
  // Async loader computes SHA-256 + PNG IHDR check and decodes QImage off the UI thread.
  void set_plate_path_async(const QString& file_path);
  // Synchronous direct loader for tests / pre-loaded plates (still runs hash+size guard!).
  void load_plate_direct(const QImage& image, const std::string& sha256_hex);

  bool plate_loading() const { return plate_loading_; }
  const PlateValidation& plate_validation() const { return plate_validation_; }
  bool plate_valid() const { return plate_validation_.ok && !plate_image_.isNull(); }

  // Camera & navigation.
  const MapView& view_state() const { return view_; }
  void set_view_state(const MapView& view);
  void fit_to_window();
  void set_zoom(double target_zoom);
  void zoom_in();
  void zoom_out();
  bool focus_pin(const QString& pin_id, double target_zoom = 2.4);
  bool focus_character(const QString& character_id, double target_zoom = 2.0);

  // Selection, filtering & highlights (for Shell #264 & Graph #265).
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

  // Extension hooks for Gemini Cross C (tiles + pin-nudge workbench).
  // replaces_plate: the provider paints the whole validated plate itself (tile pyramid), so the
  // widget skips its own full-image draw. The provider still runs only after the hash guard.
  void set_tile_overlay_provider(TileOverlayProvider provider, bool replaces_plate = false);
  // The validated plate (null until the SHA-256 / size guard passes).
  QImage validated_plate() const { return plate_valid() ? plate_image_ : QImage(); }
  void set_nudge_mode(bool enabled);
  bool nudge_mode() const { return nudge_mode_; }
  void set_pin_uv_override(const QString& pin_id, double u, double v);
  void clear_pin_uv_overrides();

  // Read-only layout inspection (used by GUI smoke tests & accessibility).
  const std::vector<LaidOutItem>& laid_out_items() const { return laid_out_; }
  bool hover_card_visible() const { return hover_card_visible_; }
  QRect hover_card_rect() const { return hover_card_rect_; }
  int drawn_pin_count() const { return last_drawn_pin_count_; }

 signals:
  void pin_clicked(const QString& pin_id);
  void cluster_clicked(const QString& cluster_id, const QStringList& member_pin_ids);
  void pin_hovered(const QString& pin_id);
  void pin_nudged(const QString& pin_id, double u, double v);
  // One whole nudge gesture (a drag, or one arrow-key step): where it started and ended.
  void nudge_finished(const QString& pin_id, double from_u, double from_v, double to_u,
                      double to_v);
  void plate_validation_changed(bool valid, const QString& message);
  void plate_load_finished(bool valid);
  void view_changed(double zoom, double pan_x, double pan_y);

 protected:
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
  void rebuild_layout();
  void position_hud();
  void update_hud_label();
  void apply_plate_result(uint64_t gen, const PlateValidation& validation, QImage image);
  void paint_plate(QPainter& p);
  void paint_hash_mismatch_banner(QPainter& p);
  void paint_item(QPainter& p, const LaidOutItem& item);
  void paint_hover_card(QPainter& p, const LaidOutItem& item);
  void paint_legend(QPainter& p);
  void set_hovered_item(std::string item_id);

  AtlasMapModel model_;
  QImage plate_image_;
  PlateValidation plate_validation_;
  bool plate_loading_ = false;
  bool has_fitted_once_ = false;

  MapView view_;
  LayoutOptions layout_opts_;
  std::vector<LaidOutItem> laid_out_;
  int last_drawn_pin_count_ = 0;

  bool hover_card_visible_ = false;
  QRect hover_card_rect_;

  // Interaction state
  bool dragging_pan_ = false;
  bool dragging_nudge_ = false;
  bool pointer_moved_during_press_ = false;
  QPointF press_pos_;
  QPointF last_drag_pos_;
  std::string nudging_pin_id_;
  Point2D nudge_start_uv_{};  // where the dragged pin was before this drag (Esc restores it)
  Point2D current_uv(const std::string& pin_id) const;
  bool nudge_mode_ = false;

  // Extension hook for Gemini Cross C's multi-scale tile pyramid.
  TileOverlayProvider tile_overlay_provider_;
  bool overlay_replaces_plate_ = false;
  void nudge_selected_by_plate_px(double dx, double dy);

  // Async background plate loader (joined cleanly in destructor).
  std::atomic<uint64_t> load_generation_{0};
  std::thread loader_thread_;

  // Compact zoom HUD overlay
  QWidget* hud_bar_ = nullptr;
  QToolButton* zoom_out_btn_ = nullptr;
  QLabel* zoom_label_ = nullptr;
  QToolButton* zoom_in_btn_ = nullptr;
  QToolButton* fit_btn_ = nullptr;
  bool show_hud_ = true;
};

}  // namespace rp::dashboard::atlas
