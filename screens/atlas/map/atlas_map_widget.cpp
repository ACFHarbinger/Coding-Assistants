#include "atlas_map_widget.hpp"

#include <QFont>
#include <QFontMetrics>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QMetaObject>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPointer>
#include <QToolButton>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>

namespace rp::dashboard::atlas {

namespace {

constexpr double kWheelZoomStep = 1.18;
constexpr double kButtonZoomStep = 1.35;
constexpr double kDragThresholdPx = 5.0;

QColor color_overseer_fill() { return QColor(227, 184, 87); }       // warm antique gold
QColor color_overseer_rim() { return QColor(28, 22, 16); }          // dark ink
QColor color_draft_ring() { return QColor(126, 214, 232); }         // crisp cyan dashed ring
QColor color_inferred_fill() { return QColor(224, 122, 95, 210); }  // amber-coral hatched
QColor color_inferred_rim() { return QColor(246, 173, 120); }       // warm dashed rim
QColor color_open_fill() { return QColor(156, 136, 214, 220); }     // muted violet "?"
QColor color_selected_halo() { return QColor(255, 240, 175, 230); }
QColor color_panel_bg() { return QColor(22, 18, 28, 238); }
QColor color_panel_text() { return QColor(242, 236, 226); }
QColor color_panel_muted() { return QColor(180, 172, 164); }

QPainterPath diamond_path(double cx, double cy, double r) {
  QPainterPath path;
  path.moveTo(cx, cy - r);
  path.lineTo(cx + r, cy);
  path.lineTo(cx, cy + r);
  path.lineTo(cx - r, cy);
  path.closeSubpath();
  return path;
}

}  // namespace

AtlasMapWidget::AtlasMapWidget(QWidget* parent) : QWidget(parent) {
  setMouseTracking(true);
  setFocusPolicy(Qt::StrongFocus);
  setMinimumSize(320, 220);
  setAttribute(Qt::WA_OpaquePaintEvent, true);

  // Compact top-right zoom HUD (CPU-only child widgets, accessible & clickable).
  hud_bar_ = new QWidget(this);
  hud_bar_->setObjectName("atlasZoomHud");
  hud_bar_->setStyleSheet(
      "#atlasZoomHud { background: rgba(22, 18, 28, 215); border: 1px solid rgba(227, 184, 87, 110); "
      "border-radius: 6px; }"
      "QToolButton { background: transparent; color: #f2ece2; border: 1px solid transparent; "
      "border-radius: 4px; padding: 2px 7px; font-weight: 600; }"
      "QToolButton:hover { background: rgba(227, 184, 87, 45); border-color: rgba(227, 184, 87, 140); }"
      "QLabel { background: transparent; color: #e3b857; padding: 0 6px; font-weight: 600; }");

  auto* hud_layout = new QHBoxLayout(hud_bar_);
  hud_layout->setContentsMargins(6, 4, 6, 4);
  hud_layout->setSpacing(3);

  zoom_out_btn_ = new QToolButton(hud_bar_);
  zoom_out_btn_->setText("-");
  zoom_out_btn_->setToolTip("Zoom out (-)");
  zoom_out_btn_->setAccessibleName("Atlas Zoom Out");
  connect(zoom_out_btn_, &QToolButton::clicked, this, &AtlasMapWidget::zoom_out);

  zoom_label_ = new QLabel("100%", hud_bar_);
  zoom_label_->setAlignment(Qt::AlignCenter);
  zoom_label_->setMinimumWidth(46);

  zoom_in_btn_ = new QToolButton(hud_bar_);
  zoom_in_btn_->setText("+");
  zoom_in_btn_->setToolTip("Zoom in (+)");
  zoom_in_btn_->setAccessibleName("Atlas Zoom In");
  connect(zoom_in_btn_, &QToolButton::clicked, this, &AtlasMapWidget::zoom_in);

  fit_btn_ = new QToolButton(hud_bar_);
  fit_btn_->setText("Fit");
  fit_btn_->setToolTip("Fit map to viewport (0)");
  fit_btn_->setAccessibleName("Atlas Fit Map");
  connect(fit_btn_, &QToolButton::clicked, this, &AtlasMapWidget::fit_to_window);

  hud_layout->addWidget(zoom_out_btn_);
  hud_layout->addWidget(zoom_label_);
  hud_layout->addWidget(zoom_in_btn_);
  hud_layout->addWidget(fit_btn_);
  hud_bar_->adjustSize();
}

AtlasMapWidget::~AtlasMapWidget() {
  load_generation_.fetch_add(1);
  if (loader_thread_.joinable()) {
    loader_thread_.join();
  }
}

bool AtlasMapWidget::set_index_json(const std::string& json_text, std::string* error_out) {
  AtlasMapModel m;
  if (!parse_lore_index_json(json_text, m, error_out)) return false;
  set_model(std::move(m));
  return true;
}

bool AtlasMapWidget::set_world_map_json(const std::string& json_text, std::string* error_out) {
  AtlasMapModel m;
  if (!parse_world_map_json(json_text, m, error_out)) return false;
  set_model(std::move(m));
  return true;
}

bool AtlasMapWidget::set_atlas_json(const std::string& json_text, std::string* error_out) {
  AtlasMapModel m;
  if (!parse_atlas_json(json_text, m, error_out)) return false;
  set_model(std::move(m));
  return true;
}

void AtlasMapWidget::set_model(AtlasMapModel model) {
  model_ = std::move(model);
  // If a plate is already in memory, re-validate it against the new expected SHA-256 / size.
  if (!plate_image_.isNull() && !plate_validation_.actual_sha256.empty()) {
    const PlateValidation prev = plate_validation_;
    plate_validation_ = validate_plate_metadata(
        model_.plate, plate_validation_.actual_sha256, plate_image_.width(), plate_image_.height());
    if (prev.ok != plate_validation_.ok || prev.reason != plate_validation_.reason) {
      emit plate_validation_changed(plate_validation_.ok,
                                    QString::fromStdString(plate_validation_.reason));
    }
  }
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_plate_path_async(const QString& file_path) {
  const uint64_t gen = load_generation_.fetch_add(1) + 1;
  if (loader_thread_.joinable()) {
    loader_thread_.join();
  }
  plate_loading_ = true;
  update();

  const PlateSpec expected = model_.plate;
  const std::string path_std = file_path.toStdString();
  QPointer<AtlasMapWidget> self(this);

  loader_thread_ = std::thread([self, gen, expected, path_std]() {
    PlateValidation val = validate_plate_file(expected, path_std);
    QImage img;
    if (!path_std.empty()) {
      img.load(QString::fromStdString(path_std));
      if (img.isNull() && val.ok) {
        val.ok = false;
        val.reason = "Failed to decode plate image: " + path_std + "; refusing to draw pins.";
      }
    }
    if (!self) return;
    QMetaObject::invokeMethod(
        self,
        [self, gen, val = std::move(val), img = std::move(img)]() mutable {
          if (!self) return;
          self->apply_plate_result(gen, val, std::move(img));
        },
        Qt::QueuedConnection);
  });
}

void AtlasMapWidget::load_plate_direct(const QImage& image, const std::string& sha256_hex) {
  const uint64_t gen = load_generation_.fetch_add(1) + 1;
  if (loader_thread_.joinable()) {
    loader_thread_.join();
  }
  PlateValidation val =
      validate_plate_metadata(model_.plate, sha256_hex, image.width(), image.height());
  if (image.isNull()) {
    val.ok = false;
    val.reason = "Empty plate image; refusing to draw pins.";
  }
  apply_plate_result(gen, val, image);
}

void AtlasMapWidget::apply_plate_result(uint64_t gen, const PlateValidation& validation,
                                        QImage image) {
  if (gen != load_generation_.load()) return;
  plate_loading_ = false;
  plate_validation_ = validation;
  plate_image_ = std::move(image);

  if (!has_fitted_once_ && !plate_image_.isNull() && width() > 0 && height() > 0) {
    fit_to_window();
    has_fitted_once_ = true;
  } else {
    rebuild_layout();
    update_hud_label();
    update();
  }

  emit plate_validation_changed(plate_validation_.ok,
                                QString::fromStdString(plate_validation_.reason));
  emit plate_load_finished(plate_valid());
}

void AtlasMapWidget::set_view_state(const MapView& view) {
  view_.zoom = clamp_zoom(view.zoom);
  view_.pan_x = view.pan_x;
  view_.pan_y = view.pan_y;
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
}

void AtlasMapWidget::fit_to_window() {
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (pw <= 0 || ph <= 0 || width() <= 0 || height() <= 0) return;
  view_ = fit_view(static_cast<double>(width()), static_cast<double>(height()), pw, ph, 18.0);
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
}

void AtlasMapWidget::set_zoom(double target_zoom) {
  const double clamped = clamp_zoom(target_zoom);
  if (std::fabs(clamped - view_.zoom) < 1e-6) return;
  const double cx = static_cast<double>(width()) * 0.5;
  const double cy = static_cast<double>(height()) * 0.5;
  view_ = zoom_at(view_, clamped / view_.zoom, cx, cy);
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
}

void AtlasMapWidget::zoom_in() { set_zoom(view_.zoom * kButtonZoomStep); }

void AtlasMapWidget::zoom_out() { set_zoom(view_.zoom / kButtonZoomStep); }

bool AtlasMapWidget::focus_pin(const QString& pin_id, double target_zoom) {
  const MapPin* pin = model_.find_pin(pin_id.toStdString());
  if (!pin) return false;
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (pw <= 0 || ph <= 0) return false;

  double u = pin->u;
  double v = pin->v;
  if (auto it = layout_opts_.uv_overrides.find(pin->id); it != layout_opts_.uv_overrides.end()) {
    u = it->second.x;
    v = it->second.y;
  }

  layout_opts_.selected_pin_id = pin->id;
  view_ = focus_uv(static_cast<double>(width()), static_cast<double>(height()), pw, ph, u, v,
                   target_zoom);
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  return true;
}

bool AtlasMapWidget::focus_character(const QString& character_id, double target_zoom) {
  const auto pin_ids = model_.pin_ids_for_character(character_id.toStdString());
  if (pin_ids.empty()) return false;
  QSet<QString> hl;
  for (const auto& pid : pin_ids) hl.insert(QString::fromStdString(pid));
  set_highlighted_pins(hl);
  return focus_pin(QString::fromStdString(pin_ids.front()), target_zoom);
}

void AtlasMapWidget::set_selected_pin(const QString& pin_id) {
  const std::string next = pin_id.toStdString();
  if (layout_opts_.selected_pin_id == next) return;
  layout_opts_.selected_pin_id = next;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_hovered_pin(const QString& pin_id) {
  set_hovered_item(pin_id.toStdString());
}

void AtlasMapWidget::set_undecided_only(bool enabled) {
  if (layout_opts_.undecided_only == enabled) return;
  layout_opts_.undecided_only = enabled;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_search_query(const QString& query) {
  const std::string next = query.trimmed().toStdString();
  if (layout_opts_.search_query == next) return;
  layout_opts_.search_query = next;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_highlighted_pins(const QSet<QString>& pin_ids) {
  layout_opts_.highlighted_pin_ids.clear();
  for (const QString& id : pin_ids) {
    layout_opts_.highlighted_pin_ids.insert(id.toStdString());
  }
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_clustering_enabled(bool enabled) {
  if (layout_opts_.enable_clustering == enabled) return;
  layout_opts_.enable_clustering = enabled;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_show_hud(bool visible) {
  show_hud_ = visible;
  if (hud_bar_) hud_bar_->setVisible(visible);
  update();
}

void AtlasMapWidget::set_tile_overlay_provider(TileOverlayProvider provider, bool replaces_plate) {
  tile_overlay_provider_ = std::move(provider);
  overlay_replaces_plate_ = replaces_plate && static_cast<bool>(tile_overlay_provider_);
  update();
}

Point2D AtlasMapWidget::current_uv(const std::string& pin_id) const {
  if (auto it = layout_opts_.uv_overrides.find(pin_id); it != layout_opts_.uv_overrides.end()) {
    return it->second;
  }
  if (const MapPin* pin = model_.find_pin(pin_id)) return Point2D{pin->u, pin->v};
  return Point2D{};
}

void AtlasMapWidget::nudge_selected_by_plate_px(double dx, double dy) {
  const std::string id = layout_opts_.selected_pin_id;
  const MapPin* pin = model_.find_pin(id);
  if (!pin || plate_image_.isNull()) return;
  Point2D uv{pin->u, pin->v};
  if (auto it = layout_opts_.uv_overrides.find(id); it != layout_opts_.uv_overrides.end()) {
    uv = it->second;
  }
  const double u = std::clamp(uv.x + dx / plate_image_.width(), 0.0, 1.0);
  const double v = std::clamp(uv.y + dy / plate_image_.height(), 0.0, 1.0);
  layout_opts_.uv_overrides[id] = Point2D{u, v};
  rebuild_layout();
  update();
  emit pin_nudged(QString::fromStdString(id), u, v);
  emit nudge_finished(QString::fromStdString(id), uv.x, uv.y, u, v);
}

void AtlasMapWidget::set_nudge_mode(bool enabled) {
  nudge_mode_ = enabled;
  if (!enabled) {
    dragging_nudge_ = false;
    nudging_pin_id_.clear();
  }
  setCursor(enabled ? Qt::CrossCursor : Qt::ArrowCursor);
  update();
}

void AtlasMapWidget::set_pin_uv_override(const QString& pin_id, double u, double v) {
  layout_opts_.uv_overrides[pin_id.toStdString()] =
      Point2D{std::clamp(u, 0.0, 1.0), std::clamp(v, 0.0, 1.0)};
  rebuild_layout();
  update();
}

void AtlasMapWidget::clear_pin_uv_overrides() {
  layout_opts_.uv_overrides.clear();
  rebuild_layout();
  update();
}

void AtlasMapWidget::rebuild_layout() {
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (!plate_valid() || pw <= 0 || ph <= 0) {
    laid_out_.clear();
    hover_card_visible_ = false;
    hover_card_rect_ = QRect();
    return;
  }
  laid_out_ = layout_pins(model_.pins, view_, static_cast<double>(width()),
                          static_cast<double>(height()), pw, ph, layout_opts_);
}

void AtlasMapWidget::position_hud() {
  if (!hud_bar_) return;
  hud_bar_->adjustSize();
  const int x = std::max(10, width() - hud_bar_->width() - 12);
  hud_bar_->move(x, 12);
}

void AtlasMapWidget::update_hud_label() {
  if (!zoom_label_) return;
  const int pct = static_cast<int>(std::llround(view_.zoom * 100.0));
  zoom_label_->setText(QString("%1%").arg(pct));
  position_hud();
}

void AtlasMapWidget::set_hovered_item(std::string item_id) {
  if (layout_opts_.hovered_item_id == item_id) return;
  layout_opts_.hovered_item_id = std::move(item_id);
  rebuild_layout();
  update();
  emit pin_hovered(QString::fromStdString(layout_opts_.hovered_item_id));
}

// ---------------------------------------------------------------------------
// Painting (100% CPU QPainter)
// ---------------------------------------------------------------------------

void AtlasMapWidget::paintEvent(QPaintEvent* /*event*/) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);

  // Dark archival slate backdrop.
  p.fillRect(rect(), QColor(20, 17, 25));

  last_drawn_pin_count_ = 0;
  hover_card_visible_ = false;
  hover_card_rect_ = QRect();

  if (plate_loading_) {
    p.setPen(color_panel_text());
    p.drawText(rect(), Qt::AlignCenter, "Verifying locked world map plate (SHA-256)...");
    return;
  }

  paint_plate(p);

  // Roadmap Rule 6: refuse to draw pins when the plate's SHA-256 or size mismatches.
  if (!plate_valid()) {
    paint_hash_mismatch_banner(p);
    return;
  }

  // Optional Gemini Cross C multi-scale tile overlay (only when base plate validated).
  if (tile_overlay_provider_) {
    p.save();
    tile_overlay_provider_(p, view_, rect(), plate_image_.width(), plate_image_.height());
    p.restore();
    if (overlay_replaces_plate_) {  // keep the brass frame on top of the pyramid's plate
      p.save();
      p.setPen(QPen(QColor(227, 184, 87, 130), 1.5));
      p.setBrush(Qt::NoBrush);
      p.drawRect(QRectF(view_.pan_x, view_.pan_y, plate_image_.width() * view_.zoom,
                        plate_image_.height() * view_.zoom));
      p.restore();
    }
  }

  const LaidOutItem* hovered_item = nullptr;
  for (const auto& item : laid_out_) {
    paint_item(p, item);
    ++last_drawn_pin_count_;
    if (item.hovered) hovered_item = &item;
  }

  if (hovered_item) {
    paint_hover_card(p, *hovered_item);
  }

  if (show_hud_) {
    paint_legend(p);
  }
}

void AtlasMapWidget::paint_plate(QPainter& p) {
  if (plate_image_.isNull()) return;
  const QRectF dst(view_.pan_x, view_.pan_y,
                   static_cast<double>(plate_image_.width()) * view_.zoom,
                   static_cast<double>(plate_image_.height()) * view_.zoom);

  p.save();
  p.setRenderHint(QPainter::SmoothPixmapTransform, view_.zoom < 2.2);
  if (!plate_valid()) {
    p.setOpacity(0.28);
  }
  // With a tile pyramid attached, the provider paints the validated plate (after this frame).
  if (!(overlay_replaces_plate_ && plate_valid())) {
    p.drawImage(dst, plate_image_);
  }
  p.setOpacity(1.0);

  // Subtle brass frame around the locked plate.
  p.setPen(QPen(plate_valid() ? QColor(227, 184, 87, 130) : QColor(235, 95, 85, 210), 1.5));
  p.setBrush(Qt::NoBrush);
  p.drawRect(dst);
  p.restore();
}

void AtlasMapWidget::paint_hash_mismatch_banner(QPainter& p) {
  const int card_w = std::min(width() - 40, 560);
  const int card_h = 152;
  const QRect card((width() - card_w) / 2, (height() - card_h) / 2, card_w, card_h);

  p.save();
  p.setBrush(QColor(34, 16, 22, 242));
  p.setPen(QPen(QColor(235, 95, 85), 2.0));
  p.drawRoundedRect(card, 10, 10);

  QFont title_f = font();
  title_f.setBold(true);
  title_f.setPointSizeF(std::max(11.0, title_f.pointSizeF() + 2.0));
  p.setFont(title_f);
  p.setPen(QColor(255, 132, 122));
  p.drawText(card.adjusted(18, 14, -18, -100), Qt::AlignLeft | Qt::AlignVCenter,
             "Plate Integrity Guard: Pins Refused");

  QFont body_f = font();
  body_f.setPointSizeF(std::max(9.0, body_f.pointSizeF()));
  p.setFont(body_f);
  p.setPen(color_panel_text());
  const QString reason = plate_validation_.reason.empty()
                             ? QString("No validated locked map plate loaded.")
                             : QString::fromStdString(plate_validation_.reason);
  p.drawText(card.adjusted(18, 48, -18, -42), Qt::AlignLeft | Qt::TextWordWrap, reason);

  p.setPen(color_panel_muted());
  const QString meta = QString("Expected: %1x%2 · %3")
                           .arg(plate_validation_.expected_width)
                           .arg(plate_validation_.expected_height)
                           .arg(QString::fromStdString(
                               plate_validation_.expected_sha256.empty()
                                   ? "<none>"
                                   : plate_validation_.expected_sha256.substr(0, 16) + "..."));
  p.drawText(card.adjusted(18, card_h - 34, -18, -10), Qt::AlignLeft | Qt::AlignVCenter, meta);
  p.restore();
}

void AtlasMapWidget::paint_item(QPainter& p, const LaidOutItem& item) {
  p.save();
  if (item.dimmed && !item.selected && !item.hovered) {
    p.setOpacity(0.32);
  }

  const QPointF center(item.sx, item.sy);
  const double r = item.marker_rect.w * 0.5;

  // Selection / hover halo behind marker.
  if (item.selected || item.hovered) {
    p.setBrush(Qt::NoBrush);
    p.setPen(QPen(item.selected ? color_selected_halo() : QColor(255, 255, 255, 190),
                  item.selected ? 3.2 : 2.2));
    p.drawEllipse(center, r + 5.5, r + 5.5);
  }

  // Drop shadow for legibility on bright parchment.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 115));
  p.drawEllipse(center + QPointF(1.5, 2.0), r + 1.0, r + 1.0);

  if (item.is_cluster) {
    // Cluster badge: solid gold core if overseer-placed (else hatched), dashed outer ring
    // when any member's coordinates are drafted, bold member count inside.
    if (item.placement_confidence == PlacementConfidence::Inferred) {
      p.setBrush(QBrush(color_inferred_fill(), Qt::BDiagPattern));
      p.setPen(QPen(color_inferred_rim(), 2.0, Qt::DashLine));
    } else {
      p.setBrush(QColor(34, 26, 40, 240));
      p.setPen(QPen(color_overseer_fill(), 2.4, Qt::SolidLine));
    }
    p.drawEllipse(center, r - 2.0, r - 2.0);

    if (item.coord_confidence == CoordConfidence::Drafted) {
      QPen dash_pen(color_draft_ring(), 1.8, Qt::DashLine);
      dash_pen.setDashPattern({4.0, 3.0});
      p.setPen(dash_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 2.5, r + 2.5);
    }

    QFont count_f = font();
    count_f.setBold(true);
    count_f.setPointSizeF(std::max(9.5, count_f.pointSizeF()));
    p.setFont(count_f);
    p.setPen(color_overseer_fill());
    p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter,
               QString::number(item.member_ids.size()));
  } else {
    // Individual pin styled distinctly by BOTH placement_confidence & coord_confidence.
    if (item.placement_confidence == PlacementConfidence::Inferred) {
      // Inferred placement (e.g., Sovereign Sanctum): hatched diamond + dashed amber rim.
      const QPainterPath diamond = diamond_path(center.x(), center.y(), r + 1.5);
      p.fillPath(diamond, QColor(36, 22, 26, 225));
      p.fillPath(diamond, QBrush(color_inferred_fill(), Qt::BDiagPattern));
      QPen inf_pen(color_inferred_rim(), 2.0, Qt::DashLine);
      inf_pen.setDashPattern({4.0, 3.0});
      p.setPen(inf_pen);
      p.setBrush(Qt::NoBrush);
      p.drawPath(diamond);

      // Small tilde glyph inside diamond.
      QFont f = font();
      f.setBold(true);
      p.setFont(f);
      p.setPen(QColor(255, 242, 224));
      p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "~");
    } else if (item.placement_confidence == PlacementConfidence::Open) {
      // Open / unknown placement: dotted violet circle with "?".
      p.setBrush(color_open_fill());
      p.setPen(QPen(QColor(235, 226, 255), 2.0, Qt::DotLine));
      p.drawEllipse(center, r, r);

      QFont f = font();
      f.setBold(true);
      p.setFont(f);
      p.setPen(QColor(24, 18, 36));
      p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "?");
    } else {
      // Overseer-decided placement: solid gold medallion.
      p.setBrush(color_overseer_fill());
      p.setPen(QPen(color_overseer_rim(), 2.0, Qt::SolidLine));
      p.drawEllipse(center, r - 1.5, r - 1.5);

      // Inner dot or "?" if untyped character links exist.
      if (item.has_untyped_link) {
        QFont f = font();
        f.setBold(true);
        f.setPointSizeF(std::max(8.0, f.pointSizeF() - 1.0));
        p.setFont(f);
        p.setPen(color_overseer_rim());
        p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "?");
      } else {
        p.setBrush(QColor(255, 250, 236));
        p.setPen(Qt::NoPen);
        p.drawEllipse(center, 3.2, 3.2);
      }
    }

    // Separate visual cue for coord_confidence == Drafted or Unknown (Roadmap Rule 3).
    if (item.coord_confidence == CoordConfidence::Drafted) {
      QPen draft_pen(color_draft_ring(), 1.8, Qt::DashLine);
      draft_pen.setDashPattern({4.0, 3.0});
      p.setPen(draft_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 3.0, r + 3.0);
    } else if (item.coord_confidence == CoordConfidence::Unknown) {
      QPen unk_pen(QColor(210, 190, 255), 1.6, Qt::DotLine);
      p.setPen(unk_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 3.0, r + 3.0);
    }
  }

  // Label pill (only when AABB decluttering placed it cleanly).
  if (item.label_visible) {
    const QRectF lr(item.label_rect.x, item.label_rect.y, item.label_rect.w, item.label_rect.h);
    const bool is_inferred = (item.placement_confidence == PlacementConfidence::Inferred);
    const bool is_open = (item.placement_confidence == PlacementConfidence::Open);
    const bool is_draft_coord = (item.coord_confidence == CoordConfidence::Drafted);

    QColor bg = QColor(22, 18, 28, 224);
    QColor border = color_overseer_fill();
    Qt::PenStyle border_style = Qt::SolidLine;
    if (is_inferred) {
      border = color_inferred_rim();
      border_style = Qt::DashLine;
    } else if (is_open) {
      border = color_open_fill();
      border_style = Qt::DotLine;
    } else if (is_draft_coord) {
      border = color_draft_ring();
      border_style = Qt::DashLine;
    }
    if (item.selected) {
      bg = QColor(42, 34, 52, 245);
    }

    p.setBrush(bg);
    QPen lp(border, item.selected ? 1.8 : 1.2, border_style);
    if (border_style == Qt::DashLine) lp.setDashPattern({4.0, 3.0});
    p.setPen(lp);
    p.drawRoundedRect(lr, 5.0, 5.0);

    QFont lf = font();
    lf.setPointSizeF(std::max(8.5, lf.pointSizeF() - 0.5));
    lf.setBold(item.selected || item.is_cluster);
    p.setFont(lf);
    p.setPen(color_panel_text());

    QString text = QString::fromStdString(item.label);
    if (is_inferred && !item.is_cluster) text = "~ " + text;
    else if (is_open && !item.is_cluster) text = "? " + text;

    const QFontMetrics fm(lf);
    const QString elided = fm.elidedText(text, Qt::ElideRight, static_cast<int>(lr.width()) - 10);
    p.drawText(lr.adjusted(6, 0, -6, 0), Qt::AlignVCenter | Qt::AlignLeft, elided);
  }

  p.restore();
}

void AtlasMapWidget::paint_hover_card(QPainter& p, const LaidOutItem& item) {
  QString title = QString::fromStdString(item.label);
  QString blurb;
  QString chips;
  QString chars_line;
  QString source_line;

  if (item.is_cluster) {
    QStringList names;
    for (const auto& mid : item.member_ids) {
      if (const MapPin* mp = model_.find_pin(mid)) {
        names << QString("• %1 [%2 / %3]")
                     .arg(QString::fromStdString(mp->title))
                     .arg(QString::fromStdString(placement_confidence_label(mp->placement_confidence)))
                     .arg(QString::fromStdString(coord_confidence_label(mp->coord_confidence)));
      }
    }
    blurb = names.join("\n");
    chips = QString("Placement: %1   ·   Coords: %2")
                .arg(QString::fromStdString(placement_confidence_label(item.placement_confidence)))
                .arg(QString::fromStdString(coord_confidence_label(item.coord_confidence)));
    source_line = "Click cluster to list members · Double-click to zoom in";
  } else if (const MapPin* pin = model_.find_pin(item.id)) {
    title = QString::fromStdString(pin->title);
    blurb = QString::fromStdString(pin->description);
    chips = QString("Placement: %1   ·   Coords: %2")
                .arg(QString::fromStdString(placement_confidence_label(pin->placement_confidence)))
                .arg(QString::fromStdString(coord_confidence_label(pin->coord_confidence)));
    if (!pin->characters.empty()) {
      QStringList parts;
      for (const auto& c : pin->characters) {
        const QString role = c.role.empty() ? QString("?") : QString::fromStdString(c.role);
        parts << QString("%1 (%2)").arg(QString::fromStdString(c.id), role);
      }
      chars_line = "Linked: " + parts.join(", ");
    }
    if (!pin->source.empty()) {
      source_line = "Source: " + QString::fromStdString(pin->source);
    }
  } else {
    return;
  }

  const int card_w = std::min(330, std::max(220, width() - 28));
  const int inner_w = card_w - 24;

  QFont title_f = font();
  title_f.setBold(true);
  title_f.setPointSizeF(std::max(10.0, title_f.pointSizeF() + 0.5));
  QFont body_f = font();
  body_f.setPointSizeF(std::max(8.5, body_f.pointSizeF() - 0.5));
  QFont meta_f = font();
  meta_f.setPointSizeF(std::max(8.0, meta_f.pointSizeF() - 1.0));

  const QFontMetrics title_fm(title_f);
  const QFontMetrics body_fm(body_f);
  const QFontMetrics meta_fm(meta_f);

  const int title_h = title_fm.boundingRect(0, 0, inner_w, 60, Qt::TextWordWrap, title).height();
  const int chips_h = meta_fm.height() + 6;
  const int blurb_h =
      blurb.isEmpty() ? 0
                      : std::min(110, body_fm.boundingRect(0, 0, inner_w, 200, Qt::TextWordWrap, blurb).height());
  const int chars_h =
      chars_line.isEmpty()
          ? 0
          : std::min(48, meta_fm.boundingRect(0, 0, inner_w, 90, Qt::TextWordWrap, chars_line).height()) + 6;
  const int src_h =
      source_line.isEmpty()
          ? 0
          : std::min(40, meta_fm.boundingRect(0, 0, inner_w, 80, Qt::TextWordWrap, source_line).height()) + 6;

  const int card_h = 12 + title_h + 6 + chips_h + (blurb_h > 0 ? blurb_h + 8 : 0) + chars_h + src_h + 10;

  // Position near hovered marker, flipping inside viewport bounds so it never clips.
  int x = static_cast<int>(std::llround(item.sx + item.marker_rect.w * 0.5 + 14.0));
  int y = static_cast<int>(std::llround(item.sy - card_h * 0.35));
  if (x + card_w > width() - 12) {
    x = static_cast<int>(std::llround(item.sx - item.marker_rect.w * 0.5 - 14.0)) - card_w;
  }
  x = std::clamp(x, 12, std::max(12, width() - card_w - 12));
  y = std::clamp(y, 12, std::max(12, height() - card_h - 12));

  const QRect card(x, y, card_w, card_h);
  hover_card_visible_ = true;
  hover_card_rect_ = card;

  p.save();
  // Drop shadow
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 130));
  p.drawRoundedRect(card.translated(3, 4), 8, 8);

  const bool inferred = (item.placement_confidence == PlacementConfidence::Inferred);
  p.setBrush(color_panel_bg());
  QPen rim(inferred ? color_inferred_rim() : color_overseer_fill(), 1.5,
           inferred ? Qt::DashLine : Qt::SolidLine);
  p.setPen(rim);
  p.drawRoundedRect(card, 8, 8);

  int cy = card.top() + 10;
  p.setFont(title_f);
  p.setPen(color_panel_text());
  p.drawText(QRect(card.left() + 12, cy, inner_w, title_h + 4), Qt::TextWordWrap, title);
  cy += title_h + 6;

  p.setFont(meta_f);
  p.setPen(inferred ? color_inferred_rim()
                    : (item.coord_confidence == CoordConfidence::Drafted ? color_draft_ring()
                                                                         : color_overseer_fill()));
  p.drawText(QRect(card.left() + 12, cy, inner_w, chips_h), Qt::AlignLeft | Qt::AlignVCenter, chips);
  cy += chips_h + 4;

  if (blurb_h > 0) {
    p.setFont(body_f);
    p.setPen(color_panel_text());
    p.drawText(QRect(card.left() + 12, cy, inner_w, blurb_h + 4), Qt::TextWordWrap, blurb);
    cy += blurb_h + 8;
  }
  if (chars_h > 0) {
    p.setFont(meta_f);
    p.setPen(QColor(214, 206, 198));
    p.drawText(QRect(card.left() + 12, cy, inner_w, chars_h), Qt::TextWordWrap, chars_line);
    cy += chars_h;
  }
  if (src_h > 0) {
    p.setFont(meta_f);
    p.setPen(color_panel_muted());
    p.drawText(QRect(card.left() + 12, cy, inner_w, src_h), Qt::TextWordWrap, source_line);
  }
  p.restore();
}

void AtlasMapWidget::paint_legend(QPainter& p) {
  if (width() < 360 || height() < 240) return;

  const int leg_w = 224;
  const int leg_h = 104;
  const QRect box(12, height() - leg_h - 12, leg_w, leg_h);

  p.save();
  p.setBrush(QColor(22, 18, 28, 212));
  p.setPen(QPen(QColor(227, 184, 87, 95), 1.0));
  p.drawRoundedRect(box, 6, 6);

  QFont f = font();
  f.setPointSizeF(std::max(8.0, f.pointSizeF() - 1.2));
  p.setFont(f);

  const int x_icon = box.left() + 18;
  const int x_text = box.left() + 34;
  int y = box.top() + 18;
  const int step = 22;

  // Row 1: Overseer + reviewed
  p.setBrush(color_overseer_fill());
  p.setPen(QPen(color_overseer_rim(), 1.5));
  p.drawEllipse(QPointF(x_icon, y), 6.0, 6.0);
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Overseer (reviewed coords)");
  y += step;

  // Row 2: Overseer + drafted coords
  p.setBrush(color_overseer_fill());
  p.setPen(QPen(color_overseer_rim(), 1.2));
  p.drawEllipse(QPointF(x_icon, y), 5.0, 5.0);
  QPen draft_pen(color_draft_ring(), 1.5, Qt::DashLine);
  draft_pen.setDashPattern({3.0, 2.0});
  p.setPen(draft_pen);
  p.setBrush(Qt::NoBrush);
  p.drawEllipse(QPointF(x_icon, y), 8.0, 8.0);
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Overseer (drafted coords)");
  y += step;

  // Row 3: Inferred
  const QPainterPath d = diamond_path(x_icon, y, 7.0);
  p.fillPath(d, QBrush(color_inferred_fill(), Qt::BDiagPattern));
  p.setPen(QPen(color_inferred_rim(), 1.5, Qt::DashLine));
  p.setBrush(Qt::NoBrush);
  p.drawPath(d);
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Inferred placement (dashed)");
  y += step;

  // Row 4: Open / untyped "?"
  p.setBrush(color_open_fill());
  p.setPen(QPen(QColor(235, 226, 255), 1.4, Qt::DotLine));
  p.drawEllipse(QPointF(x_icon, y), 6.5, 6.5);
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Open / untyped (?)");

  p.restore();
}

// ---------------------------------------------------------------------------
// Input handling
// ---------------------------------------------------------------------------

void AtlasMapWidget::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  position_hud();
  if (!has_fitted_once_ && !plate_image_.isNull()) {
    fit_to_window();
  } else {
    rebuild_layout();
  }
}

void AtlasMapWidget::mousePressEvent(QMouseEvent* event) {
  if (event->button() != Qt::LeftButton && event->button() != Qt::MiddleButton) {
    QWidget::mousePressEvent(event);
    return;
  }
  setFocus(Qt::MouseFocusReason);
  press_pos_ = event->position();
  last_drag_pos_ = event->position();
  pointer_moved_during_press_ = false;

  if (nudge_mode_ && event->button() == Qt::LeftButton && plate_valid()) {
    if (auto hit = hit_test_layout(laid_out_, press_pos_.x(), press_pos_.y())) {
      if (!laid_out_[*hit].is_cluster) {
        dragging_nudge_ = true;
        nudging_pin_id_ = laid_out_[*hit].id;
        nudge_start_uv_ = current_uv(nudging_pin_id_);
        setCursor(Qt::ClosedHandCursor);
        event->accept();
        return;
      }
    }
  }

  dragging_pan_ = true;
  setCursor(Qt::ClosedHandCursor);
  event->accept();
}

void AtlasMapWidget::mouseMoveEvent(QMouseEvent* event) {
  const QPointF pos = event->position();

  if (dragging_nudge_ && !nudging_pin_id_.empty() && plate_valid()) {
    if (!pointer_moved_during_press_ && (pos - press_pos_).manhattanLength() < kDragThresholdPx) {
      event->accept();
      return;  // a click on a pin in nudge mode never moves it
    }
    const Point2D uv = screen_to_uv(view_, pos.x(), pos.y(), plate_image_.width(),
                                    plate_image_.height());
    const double u = std::clamp(uv.x, 0.0, 1.0);
    const double v = std::clamp(uv.y, 0.0, 1.0);
    layout_opts_.uv_overrides[nudging_pin_id_] = Point2D{u, v};
    pointer_moved_during_press_ = true;
    rebuild_layout();
    update();
    emit pin_nudged(QString::fromStdString(nudging_pin_id_), u, v);
    event->accept();
    return;
  }

  if (dragging_pan_) {
    const QPointF delta = pos - last_drag_pos_;
    last_drag_pos_ = pos;
    if ((pos - press_pos_).manhattanLength() >= kDragThresholdPx) {
      pointer_moved_during_press_ = true;
    }
    if (pointer_moved_during_press_) {
      view_ = pan_by(view_, delta.x(), delta.y());
      has_fitted_once_ = true;
      rebuild_layout();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
    }
    event->accept();
    return;
  }

  if (!plate_valid()) {
    set_hovered_item("");
    return;
  }

  if (auto hit = hit_test_layout(laid_out_, pos.x(), pos.y())) {
    setCursor(nudge_mode_ ? Qt::OpenHandCursor : Qt::PointingHandCursor);
    set_hovered_item(laid_out_[*hit].id);
  } else {
    setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
    set_hovered_item("");
  }
  event->accept();
}

void AtlasMapWidget::mouseReleaseEvent(QMouseEvent* event) {
  if (dragging_nudge_) {
    dragging_nudge_ = false;
    if (pointer_moved_during_press_) {
      const Point2D end = current_uv(nudging_pin_id_);
      emit nudge_finished(QString::fromStdString(nudging_pin_id_), nudge_start_uv_.x,
                          nudge_start_uv_.y, end.x, end.y);
    } else {
      layout_opts_.selected_pin_id = nudging_pin_id_;
      rebuild_layout();
      update();
      emit pin_clicked(QString::fromStdString(nudging_pin_id_));
    }
    nudging_pin_id_.clear();
    setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
    event->accept();
    return;
  }

  const bool was_pan = dragging_pan_;
  dragging_pan_ = false;
  setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);

  if (was_pan && !pointer_moved_during_press_ && event->button() == Qt::LeftButton &&
      plate_valid()) {
    const QPointF pos = event->position();
    if (auto hit = hit_test_layout(laid_out_, pos.x(), pos.y())) {
      const LaidOutItem item = laid_out_[*hit];
      if (item.is_cluster) {
        QStringList members;
        for (const auto& mid : item.member_ids) {
          members << QString::fromStdString(mid);
        }
        emit cluster_clicked(QString::fromStdString(item.id), members);
      } else {
        set_selected_pin(QString::fromStdString(item.id));
        emit pin_clicked(QString::fromStdString(item.id));
      }
    }
  }
  event->accept();
}

void AtlasMapWidget::mouseDoubleClickEvent(QMouseEvent* event) {
  if (event->button() != Qt::LeftButton || !plate_valid()) {
    QWidget::mouseDoubleClickEvent(event);
    return;
  }
  const QPointF pos = event->position();
  if (auto hit = hit_test_layout(laid_out_, pos.x(), pos.y())) {
    const LaidOutItem item = laid_out_[*hit];
    if (item.is_cluster) {
      // Expand cluster cleanly into individual pins by focusing centroid at >= 2.4x.
      const double target = std::max(2.4, view_.zoom * 1.8);
      view_ = focus_uv(static_cast<double>(width()), static_cast<double>(height()),
                       plate_image_.width(), plate_image_.height(), item.u, item.v, target);
      has_fitted_once_ = true;
      rebuild_layout();
      update_hud_label();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
      event->accept();
      return;
    }
  }
  view_ = zoom_at(view_, 1.5, pos.x(), pos.y());
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  event->accept();
}

void AtlasMapWidget::wheelEvent(QWheelEvent* event) {
  const double dy = static_cast<double>(event->angleDelta().y());
  if (std::fabs(dy) < 1e-6) {
    event->ignore();
    return;
  }
  const double steps = dy / 120.0;
  const double factor = std::pow(kWheelZoomStep, steps);
  const QPointF pos = event->position();
  view_ = zoom_at(view_, factor, pos.x(), pos.y());
  has_fitted_once_ = true;
  rebuild_layout();
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  event->accept();
}

void AtlasMapWidget::leaveEvent(QEvent* event) {
  set_hovered_item("");
  QWidget::leaveEvent(event);
}

void AtlasMapWidget::keyPressEvent(QKeyEvent* event) {
  constexpr double kKeyPanPx = 64.0;
  // Esc during a nudge drag puts the pin back where the drag started.
  if (event->key() == Qt::Key_Escape && dragging_nudge_ && !nudging_pin_id_.empty()) {
    const QString id = QString::fromStdString(nudging_pin_id_);
    layout_opts_.uv_overrides[nudging_pin_id_] = nudge_start_uv_;
    dragging_nudge_ = false;
    nudging_pin_id_.clear();
    setCursor(Qt::CrossCursor);
    rebuild_layout();
    update();
    emit pin_nudged(id, nudge_start_uv_.x, nudge_start_uv_.y);
    event->accept();
    return;
  }
  // Nudge mode: arrow keys move the selected pin by one plate pixel (Shift: ten).
  if (nudge_mode_ && !layout_opts_.selected_pin_id.empty()) {
    const double step = (event->modifiers() & Qt::ShiftModifier) ? 10.0 : 1.0;
    switch (event->key()) {
      case Qt::Key_Left: nudge_selected_by_plate_px(-step, 0.0); event->accept(); return;
      case Qt::Key_Right: nudge_selected_by_plate_px(step, 0.0); event->accept(); return;
      case Qt::Key_Up: nudge_selected_by_plate_px(0.0, -step); event->accept(); return;
      case Qt::Key_Down: nudge_selected_by_plate_px(0.0, step); event->accept(); return;
      default: break;
    }
  }
  switch (event->key()) {
    case Qt::Key_Plus:
    case Qt::Key_Equal:
      zoom_in();
      event->accept();
      return;
    case Qt::Key_Minus:
    case Qt::Key_Underscore:
      zoom_out();
      event->accept();
      return;
    case Qt::Key_0:
      fit_to_window();
      event->accept();
      return;
    case Qt::Key_Left:
    case Qt::Key_A:
      view_ = pan_by(view_, kKeyPanPx, 0.0);
      rebuild_layout();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
      event->accept();
      return;
    case Qt::Key_Right:
    case Qt::Key_D:
      view_ = pan_by(view_, -kKeyPanPx, 0.0);
      rebuild_layout();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
      event->accept();
      return;
    case Qt::Key_Up:
    case Qt::Key_W:
      view_ = pan_by(view_, 0.0, kKeyPanPx);
      rebuild_layout();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
      event->accept();
      return;
    case Qt::Key_Down:
    case Qt::Key_S:
      view_ = pan_by(view_, 0.0, -kKeyPanPx);
      rebuild_layout();
      update();
      emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
      event->accept();
      return;
    default:
      break;
  }
  QWidget::keyPressEvent(event);
}

}  // namespace rp::dashboard::atlas
