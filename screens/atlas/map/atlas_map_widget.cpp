#include "atlas_map_widget.hpp"

#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
#include "dashboard/core/api/api_client.hpp"
#endif

#include <QCheckBox>
#include <QDir>
#include <QEasingCurve>
#include <QFileInfo>
#include <QFont>
#include <QFontMetrics>
#include <QFrame>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QMetaObject>
#include <QMouseEvent>
#include <QNativeGestureEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPointer>
#include <QRadialGradient>
#include <QSlider>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>
#include <QVariantAnimation>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>
#include <cstdlib>

namespace rp::dashboard::atlas {

namespace {

constexpr double kWheelZoomStep = 1.18;
constexpr double kButtonZoomStep = 1.35;
constexpr double kDragThresholdPx = 5.0;

QColor color_overseer_fill() { return QColor(227, 184, 87); }       // warm antique gold
QColor color_overseer_rim() { return QColor(28, 22, 16); }          // dark ink
QColor color_doc_rim() { return QColor(86, 196, 146); }             // emerald doc ring
QColor color_draft_ring() { return QColor(126, 214, 232); }         // crisp cyan dashed ring
QColor color_inferred_fill() { return QColor(224, 122, 95, 210); }  // amber-coral hatched
QColor color_inferred_rim() { return QColor(246, 173, 120); }       // warm dashed rim
QColor color_open_fill() { return QColor(156, 136, 214, 220); }     // muted violet "?"
QColor color_selected_halo() { return QColor(255, 240, 175, 235); }
QColor color_changed_ring() { return QColor(72, 224, 168); }  // luminous emerald-jade (#303)
QColor color_panel_bg() { return QColor(22, 18, 28, 242); }

void paint_pin_changed_glow(QPainter& p, const QPointF& center, double radius, bool also_selected,
                            double glow_strength) {
  const double ring_r = radius + (also_selected ? 8.6 : 6.2);
  const double glow_outer = ring_r + 6.5;
  const double s = std::clamp(glow_strength, 0.0, 1.0);

  p.save();
  QRadialGradient grad(center, glow_outer);
  grad.setColorAt(0.0, QColor(72, 224, 168, 0));
  grad.setColorAt(std::clamp((radius + 1.0) / glow_outer, 0.0, 0.85), QColor(72, 224, 168, 0));
  grad.setColorAt(std::clamp(ring_r / glow_outer, 0.1, 0.92),
                  QColor(72, 224, 168, static_cast<int>(std::llround(86.0 * s))));
  grad.setColorAt(1.0, QColor(72, 224, 168, 0));
  p.setPen(Qt::NoPen);
  p.setBrush(grad);
  p.drawEllipse(center, glow_outer, glow_outer);

  QColor ring = color_changed_ring();
  ring.setAlpha(static_cast<int>(std::llround(226.0 * s)));
  p.setBrush(Qt::NoBrush);
  p.setPen(QPen(ring, 2.0, Qt::SolidLine));
  p.drawEllipse(center, ring_r, ring_r);
  p.restore();
}

void paint_building_changed_glow(QPainter& p, const QRectF& box, bool also_selected,
                                 double glow_strength) {
  const double pad = also_selected ? 6.0 : 4.0;
  const double s = std::clamp(glow_strength, 0.0, 1.0);

  p.save();
  p.setBrush(Qt::NoBrush);
  QColor outer = color_changed_ring();
  outer.setAlpha(static_cast<int>(std::llround(68.0 * s)));
  p.setPen(QPen(outer, 5.0, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
  p.drawRoundedRect(box.adjusted(-pad - 1.2, -pad - 1.2, pad + 1.2, pad + 1.2), 8.5, 8.5);

  QColor ring = color_changed_ring();
  ring.setAlpha(static_cast<int>(std::llround(224.0 * s)));
  p.setPen(QPen(ring, 1.9, Qt::SolidLine));
  p.drawRoundedRect(box.adjusted(-pad, -pad, pad, pad), 7.5, 7.5);
  p.restore();
}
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

// Display-only strip of raw markdown emphasis markers (**bold** / __bold__) in blurbs.
QString clean_display_blurb(const std::string& raw) {
  QString s = QString::fromStdString(raw);
  s.replace("**", "");
  s.replace("__", "");
  return s;
}

// Top-weighted head-and-shoulders square crop (matching U3 AtlasAvatarWidget framing)
// scaled smoothly to target_px. Pure CPU QImage (safe off UI thread).
QImage crop_portrait_square(const QImage& src, int target_px) {
  if (src.isNull() || target_px <= 0) return {};
  const int w = src.width();
  const int h = src.height();
  QRect crop;
  if (h > static_cast<int>(w * 1.15)) {
    // Tall portrait / full-body sheet: frame upper torso & head.
    const int side = std::min(w, static_cast<int>(std::llround(h * 0.56)));
    const int x = (w - side) / 2;
    const int y = std::clamp(static_cast<int>(std::llround(h * 0.04)), 0, std::max(0, h - side));
    crop = QRect(x, y, side, side);
  } else {
    const int side = std::min(w, h);
    crop = QRect((w - side) / 2, (h - side) / 2, side, side);
  }
  return src.copy(crop)
      .scaled(target_px, target_px, Qt::KeepAspectRatioByExpanding, Qt::SmoothTransformation)
      .convertToFormat(QImage::Format_ARGB32_Premultiplied);
}

// Desaturates an ARGB32 image by factor in [0..1] (e.g. 0.55 for inferred regions).
QImage desaturate_image(const QImage& src, double amount) {
  if (src.isNull()) return {};
  const double a = std::clamp(amount, 0.0, 1.0);
  QImage img = src.convertToFormat(QImage::Format_ARGB32);
  const int h = img.height();
  const int w = img.width();
  for (int y = 0; y < h; ++y) {
    auto* row = reinterpret_cast<QRgb*>(img.scanLine(y));
    for (int x = 0; x < w; ++x) {
      const QRgb px = row[x];
      const int alpha = qAlpha(px);
      if (alpha == 0) continue;
      const int r = qRed(px);
      const int g = qGreen(px);
      const int b = qBlue(px);
      const double luma = 0.299 * r + 0.587 * g + 0.114 * b;
      const int nr = static_cast<int>(std::llround(r + (luma - r) * a));
      const int ng = static_cast<int>(std::llround(g + (luma - g) * a));
      const int nb = static_cast<int>(std::llround(b + (luma - b) * a));
      row[x] = qRgba(std::clamp(nr, 0, 255), std::clamp(ng, 0, 255), std::clamp(nb, 0, 255), alpha);
    }
  }
  return img.convertToFormat(QImage::Format_ARGB32_Premultiplied);
}

// Soft radial alpha feathering so region art vignettes blend cleanly over the parchment plate.
QImage feather_region_vignette(const QImage& src, int target_px) {
  if (src.isNull() || target_px <= 0) return {};
  const int side = std::min(src.width(), src.height());
  QImage sq = src.copy((src.width() - side) / 2, (src.height() - side) / 2, side, side)
                  .scaled(target_px, target_px, Qt::IgnoreAspectRatio, Qt::SmoothTransformation)
                  .convertToFormat(QImage::Format_ARGB32);

  const double cx = (target_px - 1) * 0.5;
  const double cy = (target_px - 1) * 0.5;
  const double max_r = target_px * 0.49;
  const double inner_r = max_r * 0.42;

  for (int y = 0; y < target_px; ++y) {
    auto* row = reinterpret_cast<QRgb*>(sq.scanLine(y));
    const double dy = static_cast<double>(y) - cy;
    for (int x = 0; x < target_px; ++x) {
      const double dx = static_cast<double>(x) - cx;
      const double dist = std::sqrt(dx * dx + dy * dy);
      double mask = 1.0;
      if (dist >= max_r) {
        mask = 0.0;
      } else if (dist > inner_r) {
        const double t = (dist - inner_r) / (max_r - inner_r);
        // Smoothstep radial fade
        const double s = t * t * (3.0 - 2.0 * t);
        mask = 1.0 - s;
      }
      const QRgb px = row[x];
      const int na = static_cast<int>(std::llround(qAlpha(px) * mask));
      row[x] = qRgba(qRed(px), qGreen(px), qBlue(px), std::clamp(na, 0, 255));
    }
  }
  return sq.convertToFormat(QImage::Format_ARGB32_Premultiplied);
}

QString default_data_root() {
  if (const char* env = std::getenv("ROGUE_PLAY_DATA"); env && *env) {
    return QString::fromLocal8Bit(env);
  }
  return QDir::homePath() + "/RoguePlay-Data";
}

// Draws one distinct, crisp CPU QPainter architectural icon per BuildingKind (U8f #292).
// Coordinates are normalized to [-1, 1] inside `box` so every glyph stays readable from
// 1.8x (~32 px) through 4x (~52 px). Unknown / null kinds render a bold "?" (Rule 5).
void paint_building_kind_icon(QPainter& p, const QRectF& box, BuildingKind kind,
                              const QColor& stroke, const QColor& fill, const QFont& base_font) {
  const double cx = box.center().x();
  const double cy = box.center().y();
  const double r = box.width() * 0.34;
  auto pt = [&](double nx, double ny) -> QPointF { return QPointF(cx + nx * r, cy + ny * r); };

  if (kind == BuildingKind::Unknown) {
    QFont qf = base_font;
    qf.setBold(true);
    qf.setPixelSize(std::max(11, static_cast<int>(std::llround(box.height() * 0.48))));
    p.setFont(qf);
    p.setPen(stroke);
    p.drawText(box, Qt::AlignCenter, "?");
    return;
  }

  const double pen_w = std::clamp(box.width() * 0.052, 1.4, 2.2);
  QPen pen(stroke, pen_w, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin);
  QPen thin(stroke, std::max(1.0, pen_w * 0.72), Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin);
  p.setPen(pen);
  p.setBrush(fill);

  switch (kind) {
    case BuildingKind::Academy: {
      // Steep academic halls with central belfry spire & flanking gables.
      QPainterPath hall;
      hall.moveTo(pt(-0.92, 0.82));
      hall.lineTo(pt(-0.92, 0.08));
      hall.lineTo(pt(-0.56, -0.26));
      hall.lineTo(pt(-0.28, -0.02));
      hall.lineTo(pt(-0.28, -0.36));
      hall.lineTo(pt(0.0, -1.00));
      hall.lineTo(pt(0.28, -0.36));
      hall.lineTo(pt(0.28, -0.02));
      hall.lineTo(pt(0.56, -0.26));
      hall.lineTo(pt(0.92, 0.08));
      hall.lineTo(pt(0.92, 0.82));
      hall.closeSubpath();
      p.drawPath(hall);
      // Central lancet arch doorway.
      p.setPen(thin);
      p.setBrush(Qt::NoBrush);
      p.drawLine(pt(-1.02, 0.82), pt(1.02, 0.82));
      p.drawRect(QRectF(pt(-0.14, 0.30), pt(0.14, 0.82)));
      break;
    }
    case BuildingKind::Courtyard: {
      // Walled open courtyard with corner piers & central fountain basin.
      p.setBrush(Qt::NoBrush);
      p.drawRoundedRect(QRectF(pt(-0.84, -0.82), pt(0.84, 0.82)), 2.0, 2.0);
      // Corner piers.
      p.setBrush(stroke);
      p.setPen(Qt::NoPen);
      const double ps = r * 0.28;
      for (double sx : {-0.84, 0.84}) {
        for (double sy : {-0.82, 0.82}) {
          const QPointF c = pt(sx, sy);
          p.drawRect(QRectF(c.x() - ps * 0.5, c.y() - ps * 0.5, ps, ps));
        }
      }
      // Central fountain basin & inner droplet.
      p.setPen(pen);
      p.setBrush(fill);
      p.drawEllipse(pt(0.0, 0.0), r * 0.42, r * 0.42);
      p.setBrush(stroke);
      p.setPen(Qt::NoPen);
      p.drawEllipse(pt(0.0, 0.0), r * 0.14, r * 0.14);
      break;
    }
    case BuildingKind::Salon: {
      // Ornate velvet salon arch with twin parted curtain swags & chandelier gem.
      QPainterPath arch;
      arch.moveTo(pt(-0.86, 0.84));
      arch.lineTo(pt(-0.86, -0.20));
      arch.quadTo(pt(-0.86, -0.92), pt(0.0, -0.92));
      arch.quadTo(pt(0.86, -0.92), pt(0.86, -0.20));
      arch.lineTo(pt(0.86, 0.84));
      p.drawPath(arch);
      // Parted velvet drapery swags left & right.
      p.setBrush(Qt::NoBrush);
      QPainterPath left_drape;
      left_drape.moveTo(pt(0.0, -0.88));
      left_drape.quadTo(pt(-0.18, -0.18), pt(-0.82, 0.08));
      left_drape.quadTo(pt(-0.56, 0.42), pt(-0.62, 0.84));
      p.drawPath(left_drape);
      QPainterPath right_drape;
      right_drape.moveTo(pt(0.0, -0.88));
      right_drape.quadTo(pt(0.18, -0.18), pt(0.82, 0.08));
      right_drape.quadTo(pt(0.56, 0.42), pt(0.62, 0.84));
      p.drawPath(right_drape);
      // Hanging chandelier diamond.
      p.setPen(thin);
      p.drawLine(pt(0.0, -0.88), pt(0.0, -0.32));
      p.setBrush(stroke);
      p.drawPath(diamond_path(cx, cy - 0.16 * r, r * 0.20));
      break;
    }
    case BuildingKind::Gallery: {
      // Vaulted glass-and-steel conservatory exam hall dome.
      QPainterPath dome;
      dome.moveTo(pt(-0.92, 0.82));
      dome.lineTo(pt(-0.92, 0.08));
      dome.cubicTo(pt(-0.92, -0.96), pt(0.92, -0.96), pt(0.92, 0.08));
      dome.lineTo(pt(0.92, 0.82));
      dome.closeSubpath();
      p.drawPath(dome);
      // Steel ribs & horizontal transom bar.
      p.setPen(thin);
      p.setBrush(Qt::NoBrush);
      p.drawLine(pt(-0.92, 0.12), pt(0.92, 0.12));
      p.drawLine(pt(0.0, -0.72), pt(0.0, 0.82));
      QPainterPath rib_l;
      rib_l.moveTo(pt(-0.46, 0.82));
      rib_l.lineTo(pt(-0.46, 0.12));
      rib_l.quadTo(pt(-0.42, -0.46), pt(0.0, -0.72));
      p.drawPath(rib_l);
      QPainterPath rib_r;
      rib_r.moveTo(pt(0.46, 0.82));
      rib_r.lineTo(pt(0.46, 0.12));
      rib_r.quadTo(pt(0.42, -0.46), pt(0.0, -0.72));
      p.drawPath(rib_r);
      break;
    }
    case BuildingKind::Compound: {
      // Fortified walled base with twin flanking crenellated towers & central gate.
      QPainterPath fort;
      fort.moveTo(pt(-0.94, 0.82));
      fort.lineTo(pt(-0.94, -0.64));
      fort.lineTo(pt(-0.46, -0.64));
      fort.lineTo(pt(-0.46, -0.18));
      fort.lineTo(pt(0.46, -0.18));
      fort.lineTo(pt(0.46, -0.64));
      fort.lineTo(pt(0.94, -0.64));
      fort.lineTo(pt(0.94, 0.82));
      fort.closeSubpath();
      p.drawPath(fort);
      // Battlement merlons & gate arch.
      p.setPen(thin);
      p.drawLine(pt(-0.94, -0.64), pt(-0.94, -0.84));
      p.drawLine(pt(-0.70, -0.64), pt(-0.70, -0.84));
      p.drawLine(pt(-0.46, -0.64), pt(-0.46, -0.84));
      p.drawLine(pt(0.46, -0.64), pt(0.46, -0.84));
      p.drawLine(pt(0.70, -0.64), pt(0.70, -0.84));
      p.drawLine(pt(0.94, -0.64), pt(0.94, -0.84));
      QPainterPath gate;
      gate.moveTo(pt(-0.22, 0.82));
      gate.lineTo(pt(-0.22, 0.30));
      gate.quadTo(pt(0.0, 0.06), pt(0.22, 0.30));
      gate.lineTo(pt(0.22, 0.82));
      p.drawPath(gate);
      break;
    }
    case BuildingKind::Hall: {
      // Sparring arena: crossed duelling blades inside octagonal training ring.
      QPainterPath ring;
      ring.moveTo(pt(-0.46, -0.86));
      ring.lineTo(pt(0.46, -0.86));
      ring.lineTo(pt(0.92, -0.38));
      ring.lineTo(pt(0.92, 0.38));
      ring.lineTo(pt(0.46, 0.86));
      ring.lineTo(pt(-0.46, 0.86));
      ring.lineTo(pt(-0.92, 0.38));
      ring.lineTo(pt(-0.92, -0.38));
      ring.closeSubpath();
      p.setPen(thin);
      p.drawPath(ring);
      // Crossed blades + crossguards.
      p.setPen(pen);
      p.drawLine(pt(-0.56, 0.56), pt(0.56, -0.56));
      p.drawLine(pt(0.56, 0.56), pt(-0.56, -0.56));
      p.drawLine(pt(-0.56, 0.22), pt(-0.22, 0.56));
      p.drawLine(pt(0.56, 0.22), pt(0.22, 0.56));
      break;
    }
    case BuildingKind::Ruins: {
      // Broken masonry wall, fractured columns & fallen rubble.
      QPainterPath ruin;
      ruin.moveTo(pt(-0.92, 0.78));
      ruin.lineTo(pt(-0.92, -0.78));
      ruin.lineTo(pt(-0.56, -0.78));
      ruin.lineTo(pt(-0.56, -0.18));
      ruin.lineTo(pt(-0.14, -0.44));
      ruin.lineTo(pt(0.14, 0.06));
      ruin.lineTo(pt(0.44, -0.22));
      ruin.lineTo(pt(0.44, 0.78));
      ruin.closeSubpath();
      p.drawPath(ruin);
      // Snapped right pillar & rubble blocks.
      p.drawRect(QRectF(pt(0.62, 0.14), pt(0.92, 0.78)));
      p.setPen(thin);
      p.drawLine(pt(-1.02, 0.78), pt(1.02, 0.78));
      p.drawLine(pt(0.58, 0.06), pt(0.94, 0.22));
      break;
    }
    case BuildingKind::Spires: {
      // Trio of slender gothic needle spires (center tallest, left needle slightly fractured).
      QPainterPath s_mid;
      s_mid.moveTo(pt(-0.26, 0.84));
      s_mid.lineTo(pt(0.0, -1.00));
      s_mid.lineTo(pt(0.26, 0.84));
      s_mid.closeSubpath();
      p.drawPath(s_mid);

      QPainterPath s_left;
      s_left.moveTo(pt(-0.88, 0.84));
      s_left.lineTo(pt(-0.62, -0.56));
      s_left.lineTo(pt(-0.46, -0.36));
      s_left.lineTo(pt(-0.34, 0.84));
      s_left.closeSubpath();
      p.drawPath(s_left);

      QPainterPath s_right;
      s_right.moveTo(pt(0.34, 0.84));
      s_right.lineTo(pt(0.60, -0.68));
      s_right.lineTo(pt(0.88, 0.84));
      s_right.closeSubpath();
      p.drawPath(s_right);

      p.setPen(thin);
      p.drawLine(pt(-0.98, 0.84), pt(0.98, 0.84));
      break;
    }
    case BuildingKind::ShrineGate: {
      // Classic curved-eave Japanese torii gate (kasagi, nuki, twin pillars, center strut).
      p.setBrush(Qt::NoBrush);
      QPainterPath kasagi;
      kasagi.moveTo(pt(-1.00, -0.78));
      kasagi.quadTo(pt(0.0, -0.44), pt(1.00, -0.78));
      p.drawPath(kasagi);
      // Secondary horizontal tie beam (nuki).
      p.drawLine(pt(-0.84, -0.26), pt(0.84, -0.26));
      // Twin splayed pillars (hashira).
      p.drawLine(pt(-0.54, -0.58), pt(-0.64, 0.86));
      p.drawLine(pt(0.54, -0.58), pt(0.64, 0.86));
      // Center tablet strut (gakuzuka).
      p.setPen(thin);
      p.drawLine(pt(0.0, -0.58), pt(0.0, -0.26));
      // Pillar base plinths.
      p.drawLine(pt(-0.80, 0.86), pt(-0.48, 0.86));
      p.drawLine(pt(0.48, 0.86), pt(0.80, 0.86));
      break;
    }
    case BuildingKind::HarbourTown: {
      // Twin stepped coastal houses above a jetty pier and wavy sea line.
      QPainterPath h1;
      h1.moveTo(pt(-0.88, 0.34));
      h1.lineTo(pt(-0.88, -0.24));
      h1.lineTo(pt(-0.46, -0.68));
      h1.lineTo(pt(-0.04, -0.24));
      h1.lineTo(pt(-0.04, 0.34));
      h1.closeSubpath();
      p.drawPath(h1);

      QPainterPath h2;
      h2.moveTo(pt(-0.04, 0.34));
      h2.lineTo(pt(-0.04, -0.06));
      h2.lineTo(pt(0.32, -0.42));
      h2.lineTo(pt(0.68, -0.06));
      h2.lineTo(pt(0.68, 0.34));
      h2.closeSubpath();
      p.drawPath(h2);

      // Jetty pier & sea wave.
      p.setBrush(Qt::NoBrush);
      p.drawLine(pt(-0.98, 0.36), pt(0.98, 0.36));
      p.setPen(thin);
      p.drawLine(pt(0.86, 0.36), pt(0.86, 0.62));
      QPainterPath wave;
      wave.moveTo(pt(-0.94, 0.76));
      wave.quadTo(pt(-0.48, 0.56), pt(0.0, 0.76));
      wave.quadTo(pt(0.48, 0.96), pt(0.94, 0.74));
      p.drawPath(wave);
      break;
    }
    case BuildingKind::Temple: {
      // Tiered roof pagoda/shrine with upturned eaves & finial spire.
      p.setBrush(fill);
      QPainterPath upper_roof;
      upper_roof.moveTo(pt(-0.76, -0.22));
      upper_roof.quadTo(pt(-0.28, -0.44), pt(0.0, -0.78));
      upper_roof.quadTo(pt(0.28, -0.44), pt(0.76, -0.22));
      upper_roof.closeSubpath();
      p.drawPath(upper_roof);

      QPainterPath lower_roof;
      lower_roof.moveTo(pt(-0.98, 0.26));
      lower_roof.quadTo(pt(-0.48, 0.08), pt(-0.42, -0.22));
      lower_roof.lineTo(pt(0.42, -0.22));
      lower_roof.quadTo(pt(0.48, 0.08), pt(0.98, 0.26));
      lower_roof.closeSubpath();
      p.drawPath(lower_roof);

      // Sanctuary hall base + finial spire.
      p.drawRect(QRectF(pt(-0.56, 0.26), pt(0.56, 0.82)));
      p.setPen(thin);
      p.drawLine(pt(0.0, -0.78), pt(0.0, -1.00));
      p.drawLine(pt(-0.82, 0.82), pt(0.82, 0.82));
      break;
    }
    case BuildingKind::Citadel: {
      // Broad fortified citadel keep crowned by a grand central dome & twin turrets.
      QPainterPath dome;
      dome.moveTo(pt(-0.48, -0.14));
      dome.cubicTo(pt(-0.48, -0.92), pt(0.48, -0.92), pt(0.48, -0.14));
      dome.closeSubpath();
      p.drawPath(dome);

      QPainterPath keep;
      keep.moveTo(pt(-0.94, 0.84));
      keep.lineTo(pt(-0.94, -0.46));
      keep.lineTo(pt(-0.58, -0.46));
      keep.lineTo(pt(-0.58, -0.14));
      keep.lineTo(pt(0.58, -0.14));
      keep.lineTo(pt(0.58, -0.46));
      keep.lineTo(pt(0.94, -0.46));
      keep.lineTo(pt(0.94, 0.84));
      keep.closeSubpath();
      p.drawPath(keep);

      p.setPen(thin);
      p.drawLine(pt(0.0, -0.76), pt(0.0, -1.00));
      p.drawLine(pt(-0.94, 0.34), pt(0.94, 0.34));
      break;
    }
    case BuildingKind::Villa: {
      // Classical terraced alchemist villa with colonnade portico & dome cupola.
      QPainterPath cupola;
      cupola.moveTo(pt(-0.38, -0.34));
      cupola.quadTo(pt(0.0, -1.02), pt(0.38, -0.34));
      cupola.closeSubpath();
      p.drawPath(cupola);

      // Pediment & portico body.
      QPainterPath roof;
      roof.moveTo(pt(-0.96, -0.04));
      roof.lineTo(pt(-0.62, -0.34));
      roof.lineTo(pt(0.62, -0.34));
      roof.lineTo(pt(0.96, -0.04));
      roof.closeSubpath();
      p.drawPath(roof);

      p.setBrush(Qt::NoBrush);
      p.drawLine(pt(-0.94, 0.82), pt(0.94, 0.82));
      p.drawLine(pt(-0.76, -0.04), pt(-0.76, 0.82));
      p.drawLine(pt(-0.26, -0.04), pt(-0.26, 0.82));
      p.drawLine(pt(0.26, -0.04), pt(0.26, 0.82));
      p.drawLine(pt(0.76, -0.04), pt(0.76, 0.82));
      break;
    }
    case BuildingKind::Unknown:
      break;
  }
}

}  // namespace

AtlasMapWidget::AtlasMapWidget(QWidget* parent) : QWidget(parent) {
  setMouseTracking(true);
  setFocusPolicy(Qt::StrongFocus);
  setMinimumSize(320, 220);
  setAttribute(Qt::WA_OpaquePaintEvent, true);

#ifdef RP_ATLAS_REPO_ROOT
  repo_root_ = QString::fromUtf8(RP_ATLAS_REPO_ROOT);
#endif
  data_root_ = default_data_root();

  // Interruptible U0 §2 animations (all snap 0 ms when animations_enabled_ == false).
  fly_anim_ = new QVariantAnimation(this);
  fly_anim_->setStartValue(0.0);
  fly_anim_->setEndValue(1.0);
  fly_anim_->setDuration(kFlyToAnimMs);
  fly_anim_->setEasingCurve(QEasingCurve::Linear);  // we apply pure ease_out_cubic()
  connect(fly_anim_, &QVariantAnimation::valueChanged, this, [this](const QVariant& val) {
    const double t = ease_out_cubic(val.toDouble());
    const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
    const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
    view_ = interpolate_map_view(fly_start_view_, fly_target_view_,
                                 static_cast<double>(width()), static_cast<double>(height()),
                                 pw, ph, t);
    rebuild_layout(/*trigger_cluster_anim=*/true);
    update_hud_label();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  });

  hover_anim_ = new QVariantAnimation(this);
  hover_anim_->setStartValue(0.0);
  hover_anim_->setEndValue(1.0);
  hover_anim_->setDuration(kHoverCardAnimMs);
  hover_anim_->setEasingCurve(QEasingCurve::Linear);
  connect(hover_anim_, &QVariantAnimation::valueChanged, this, [this](const QVariant& val) {
    hover_anim_progress_ = ease_out_cubic(val.toDouble());
    update();
  });

  cluster_anim_ = new QVariantAnimation(this);
  cluster_anim_->setStartValue(0.0);
  cluster_anim_->setEndValue(1.0);
  cluster_anim_->setDuration(kClusterFanAnimMs);
  cluster_anim_->setEasingCurve(QEasingCurve::Linear);
  connect(cluster_anim_, &QVariantAnimation::valueChanged, this, [this](const QVariant& val) {
    cluster_fan_progress_ = ease_out_cubic(val.toDouble());
    update();
  });
  connect(cluster_anim_, &QVariantAnimation::finished, this, [this]() {
    cluster_fan_progress_ = 1.0;
    cluster_from_pos_.clear();
    update();
  });

  pulse_timer_ = new QTimer(this);
  pulse_timer_->setInterval(33);
  connect(pulse_timer_, &QTimer::timeout, this, [this]() {
    const bool has_changed_glow = changed_since_enabled_ && !change_highlights_.empty();
    if (!animations_enabled_ || (layout_opts_.selected_pin_id.empty() && !has_changed_glow) ||
        !plate_valid()) {
      pulse_timer_->stop();
      selection_pulse_alpha_ = 0.92;
      return;
    }
    const double ms = static_cast<double>(pulse_clock_.elapsed() % kSelectionPulsePeriodMs);
    const double half = kSelectionPulsePeriodMs * 0.5;
    const double phase = (ms <= half) ? (ms / half) : (2.0 - ms / half);
    selection_pulse_alpha_ = 0.55 + 0.45 * ease_in_out_sine(phase);
    update();
  });

  nav_motion_timer_ = new QTimer(this);
  nav_motion_timer_->setInterval(16);
  connect(nav_motion_timer_, &QTimer::timeout, this, &AtlasMapWidget::step_nav_motion);
  smooth_zoom_.sync(view_.zoom);

  // Compact top-right zoom + Layers HUD (CPU-only child widgets, accessible & clickable).
  hud_bar_ = new QWidget(this);
  hud_bar_->setObjectName("atlasZoomHud");
  hud_bar_->setStyleSheet(
      "#atlasZoomHud { background: rgba(22, 18, 28, 224); border: 1px solid rgba(227, 184, 87, 118); "
      "border-radius: 6px; }"
      "QToolButton { background: transparent; color: #f2ece2; border: 1px solid transparent; "
      "border-radius: 4px; padding: 2px 7px; font-weight: 600; }"
      "QToolButton:hover, QToolButton:checked { background: rgba(227, 184, 87, 45); "
      "border-color: rgba(227, 184, 87, 145); }"
      "QToolButton:disabled { color: rgba(242, 236, 226, 95); }"
      "QLabel { background: transparent; color: #e3b857; padding: 0 6px; font-weight: 600; }");

  auto* hud_layout = new QHBoxLayout(hud_bar_);
  hud_layout->setContentsMargins(6, 4, 6, 4);
  hud_layout->setSpacing(3);

  zoom_out_btn_ = new QToolButton(hud_bar_);
  zoom_out_btn_->setText("-");
  zoom_out_btn_->setToolTip("Zoom out (-)");
  zoom_out_btn_->setAccessibleName("Atlas Zoom Out");
  connect(zoom_out_btn_, &QToolButton::clicked, this, &AtlasMapWidget::zoom_out);

  zoom_label_ = new QLabel(format_zoom_hud_text(view_.zoom, current_zoom_level_), hud_bar_);
  zoom_label_->setAlignment(Qt::AlignCenter);
  zoom_label_->setMinimumWidth(92);
  zoom_label_->setToolTip(
      "Active zoom tier and magnification (World < 1.35x · Region 1.35x+ · District 2.8x+ · "
      "Street 5.0x+ · Scene 7.2x+)");

  zoom_in_btn_ = new QToolButton(hud_bar_);
  zoom_in_btn_->setText("+");
  zoom_in_btn_->setToolTip("Zoom in (+)");
  zoom_in_btn_->setAccessibleName("Atlas Zoom In");
  connect(zoom_in_btn_, &QToolButton::clicked, this, &AtlasMapWidget::zoom_in);

  fit_btn_ = new QToolButton(hud_bar_);
  fit_btn_->setText("Fit");
  fit_btn_->setToolTip("Fit map to viewport (0 / Home)");
  fit_btn_->setAccessibleName("Atlas Fit Map");
  connect(fit_btn_, &QToolButton::clicked, this, &AtlasMapWidget::fit_to_window);

  street_view_btn_ = new QToolButton(hud_bar_);
  street_view_btn_->setObjectName("atlasHudStreetViewBtn");
  street_view_btn_->setText("Street");
  street_view_btn_->setToolTip(
      "Enter 3D Street View for the selected or nearest region (same as zooming past 7.2x)");
  street_view_btn_->setAccessibleName("Atlas Enter Street View");
  connect(street_view_btn_, &QToolButton::clicked, this, &AtlasMapWidget::request_enter_scene);

  layers_btn_ = new QToolButton(hud_bar_);
  layers_btn_->setText("Layers");
  layers_btn_->setCheckable(true);
  layers_btn_->setToolTip("Toggle Region Art, Buildings & Pin Portrait layers (Esc to close)");
  layers_btn_->setAccessibleName("Atlas Map Layers");
  connect(layers_btn_, &QToolButton::toggled, this, &AtlasMapWidget::set_layers_popover_visible);

  hud_layout->addWidget(zoom_out_btn_);
  hud_layout->addWidget(zoom_label_);
  hud_layout->addWidget(zoom_in_btn_);
  hud_layout->addWidget(fit_btn_);
  hud_layout->addWidget(street_view_btn_);
  hud_layout->addWidget(layers_btn_);
  hud_bar_->adjustSize();
  update_hud_label();

  // Floating Layers Popover (U0 §5.2: Region Art, Portraits on Pins, Locked Confidence Rings, Opacity).
  layers_popover_ = new QFrame(this);
  layers_popover_->setObjectName("atlasLayersPopover");
  layers_popover_->setStyleSheet(
      "#atlasLayersPopover { background: rgba(22, 18, 28, 240); "
      "border: 1px solid rgba(227, 184, 87, 150); border-radius: 8px; }"
      "QCheckBox { background: transparent; color: #f2ece2; spacing: 6px; font-size: 12px; }"
      "QCheckBox:disabled { color: #e3b857; }"
      "QLabel { background: transparent; color: #b4aca4; font-size: 11px; }");
  layers_popover_->setVisible(false);

  auto* pop_l = new QVBoxLayout(layers_popover_);
  pop_l->setContentsMargins(12, 10, 12, 10);
  pop_l->setSpacing(6);

  auto* pop_title = new QLabel("MAP LAYERS", layers_popover_);
  pop_title->setStyleSheet("color: #e3b857; font-weight: 700; font-size: 11px;");
  pop_l->addWidget(pop_title);

  region_art_chk_ = new QCheckBox("Region Art Layer", layers_popover_);
  region_art_chk_->setChecked(region_art_enabled_);
  connect(region_art_chk_, &QCheckBox::toggled, this, &AtlasMapWidget::set_region_art_enabled);
  pop_l->addWidget(region_art_chk_);

  buildings_chk_ = new QCheckBox("Buildings (1.8x+)", layers_popover_);
  buildings_chk_->setChecked(buildings_enabled_);
  buildings_chk_->setToolTip("Fade in building type icons & sprites cleanly from 1.6x (readable at 1.8x+).");
  connect(buildings_chk_, &QCheckBox::toggled, this, &AtlasMapWidget::set_buildings_enabled);
  pop_l->addWidget(buildings_chk_);

  pin_portraits_chk_ = new QCheckBox("Portraits on Pins", layers_popover_);
  pin_portraits_chk_->setChecked(layout_opts_.show_pin_portraits);
  connect(pin_portraits_chk_, &QCheckBox::toggled, this,
          &AtlasMapWidget::set_pin_portraits_enabled);
  pop_l->addWidget(pin_portraits_chk_);

  changed_since_chk_ = new QCheckBox("Changed since…", layers_popover_);
  changed_since_chk_->setChecked(changed_since_enabled_);
  changed_since_chk_->setToolTip(
      "Highlight pins and buildings whose lore changed since the chosen ref in the Changes tab "
      "(#303).");
  connect(changed_since_chk_, &QCheckBox::toggled, this,
          &AtlasMapWidget::set_changed_since_enabled);
  pop_l->addWidget(changed_since_chk_);

  confidence_locked_chk_ = new QCheckBox("Confidence Rings (Locked)", layers_popover_);
  confidence_locked_chk_->setChecked(true);
  confidence_locked_chk_->setEnabled(false);
  confidence_locked_chk_->setToolTip("Confidence styling cannot be turned off (Roadmap Rule 3).");
  pop_l->addWidget(confidence_locked_chk_);

  auto* op_row = new QHBoxLayout();
  op_row->setContentsMargins(0, 4, 0, 0);
  auto* op_cap = new QLabel("Region Art Opacity:", layers_popover_);
  region_opacity_label_ = new QLabel("80%", layers_popover_);
  region_opacity_label_->setStyleSheet("color: #f2ece2; font-weight: 600;");
  op_row->addWidget(op_cap, 1);
  op_row->addWidget(region_opacity_label_);
  pop_l->addLayout(op_row);

  region_opacity_slider_ = new QSlider(Qt::Horizontal, layers_popover_);
  region_opacity_slider_->setRange(0, 100);
  region_opacity_slider_->setValue(80);
  region_opacity_slider_->setAccessibleName("Region Art Opacity");
  connect(region_opacity_slider_, &QSlider::valueChanged, this, [this](int pct) {
    set_region_art_opacity(static_cast<double>(pct) / 100.0);
  });
  pop_l->addWidget(region_opacity_slider_);

  auto* rule_note = new QLabel("Confidence styling always stays visible (Rule 3).", layers_popover_);
  rule_note->setWordWrap(true);
  pop_l->addWidget(rule_note);

  layers_popover_->setFixedWidth(232);
  layers_popover_->adjustSize();
}

AtlasMapWidget::~AtlasMapWidget() {
  load_generation_.fetch_add(1);
  art_generation_.fetch_add(1);
  portrait_generation_.fetch_add(1);
  if (loader_thread_.joinable()) loader_thread_.join();
  if (art_thread_.joinable()) art_thread_.join();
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
  if (!plate_image_.isNull() && !plate_validation_.actual_sha256.empty()) {
    const PlateValidation prev = plate_validation_;
    plate_validation_ = validate_plate_metadata(
        model_.plate, plate_validation_.actual_sha256, plate_image_.width(), plate_image_.height());
    if (prev.ok != plate_validation_.ok || prev.reason != plate_validation_.reason) {
      emit plate_validation_changed(plate_validation_.ok,
                                    QString::fromStdString(plate_validation_.reason));
    }
  }
  load_region_assets_async();
  rebuild_layout();
  update();
}

#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
void AtlasMapWidget::set_api_client(rp::dashboard::ApiClient* api) {
  api_ = api;
  clear_portrait_cache();
  update();
}
#endif

void AtlasMapWidget::set_portrait_fetcher(PortraitFetcher fetcher) {
  portrait_fetcher_ = std::move(fetcher);
  clear_portrait_cache();
  update();
}

void AtlasMapWidget::set_repo_root(const QString& repo_root) {
  if (repo_root_ == repo_root) return;
  repo_root_ = repo_root;
  load_region_assets_async();
  clear_portrait_cache();
  update();
}

void AtlasMapWidget::set_data_root(const QString& data_root) {
  if (data_root_ == data_root) return;
  data_root_ = data_root;
  load_region_assets_async();
  update();
}

void AtlasMapWidget::set_portrait_image(const QString& character_id, const QImage& image,
                                        bool for_safe_mode) {
  const std::string cid = character_id.trimmed().toLower().toStdString();
  const QString key = portrait_cache_key(cid, for_safe_mode);
  portrait_in_flight_.remove(key);
  if (image.isNull()) {
    portrait_cache_.remove(key);
  } else {
    portrait_cache_.insert(key, crop_portrait_square(image, 76));
  }
  update();
}

void AtlasMapWidget::set_region_art_image(const QString& region_id, const QImage& image) {
  const QString rid = region_id.trimmed().toLower();
  if (image.isNull()) {
    custom_region_art_.remove(rid);
    region_vignette_cache_.remove(rid);
    region_vignette_desat_.remove(rid);
  } else {
    custom_region_art_.insert(rid, image);
    const QImage feathered = feather_region_vignette(image, 256);
    region_vignette_cache_.insert(rid, feathered);
    region_vignette_desat_.insert(rid, desaturate_image(feathered, 0.55));
  }
  update();
}

QString AtlasMapWidget::building_cache_key(const std::string& region_id,
                                           const std::string& building_id) {
  return QString::fromStdString(region_id) + "/" + QString::fromStdString(building_id);
}

void AtlasMapWidget::set_building_sprite_image(const QString& region_id, const QString& building_id,
                                               const QImage& image) {
  const QString key =
      building_cache_key(region_id.trimmed().toLower().toStdString(),
                         building_id.trimmed().toLower().toStdString());
  if (image.isNull()) {
    custom_building_sprites_.remove(key);
    building_sprite_cache_.remove(key);
    building_sprite_desat_.remove(key);
  } else {
    custom_building_sprites_.insert(key, image);
    const QImage scaled =
        image.scaled(96, 96, Qt::KeepAspectRatio, Qt::SmoothTransformation)
            .convertToFormat(QImage::Format_ARGB32_Premultiplied);
    building_sprite_cache_.insert(key, scaled);
    building_sprite_desat_.insert(key, desaturate_image(scaled, 0.55));
  }
  update();
}

void AtlasMapWidget::clear_portrait_cache() {
  portrait_generation_.fetch_add(1);
  portrait_cache_.clear();
  portrait_in_flight_.clear();
}

void AtlasMapWidget::set_plate_path_async(const QString& file_path) {
  const uint64_t gen = load_generation_.fetch_add(1) + 1;
  if (loader_thread_.joinable()) loader_thread_.join();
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
  if (loader_thread_.joinable()) loader_thread_.join();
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
    view_ = fit_view(static_cast<double>(width()), static_cast<double>(height()),
                     plate_image_.width(), plate_image_.height(), 18.0);
    has_fitted_once_ = true;
    rebuild_layout();
    update_hud_label();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  } else {
    rebuild_layout();
    update_hud_label();
    update();
  }

  sync_selection_pulse_timer();
  emit plate_validation_changed(plate_validation_.ok,
                                QString::fromStdString(plate_validation_.reason));
  emit plate_load_finished(plate_valid());
}

void AtlasMapWidget::load_region_assets_async() {
  const uint64_t gen = art_generation_.fetch_add(1) + 1;
  if (art_thread_.joinable()) art_thread_.join();

  if (model_.pins.empty() || (repo_root_.isEmpty() && data_root_.isEmpty())) return;

  struct Job {
    std::string region_id;
    QString medallion_path;
    QString region_data_path;
    QString region_repo_path;
    bool has_custom_region_art = false;
  };
  std::vector<Job> jobs;
  jobs.reserve(model_.pins.size());
  for (const auto& pin : model_.pins) {
    Job j;
    j.region_id = pin.id;
    const QString rid_q = QString::fromStdString(pin.id);
    j.has_custom_region_art = custom_region_art_.contains(rid_q);
    if (!repo_root_.isEmpty()) {
      const std::string med = picked_pin_medallion_rel_path(pin.id);
      if (!med.empty()) j.medallion_path = QDir(repo_root_).filePath(QString::fromStdString(med));
      const std::string reg_repo = region_art_rel_path_repo(pin.id);
      if (!reg_repo.empty()) {
        j.region_repo_path = QDir(repo_root_).filePath(QString::fromStdString(reg_repo));
      }
    }
    if (!data_root_.isEmpty()) {
      const std::string reg_data = region_art_rel_path_data(pin.id);
      if (!reg_data.empty()) {
        j.region_data_path = QDir(data_root_).filePath(QString::fromStdString(reg_data));
      }
    }
    jobs.push_back(std::move(j));
  }

  struct BuildingJob {
    QString key;
    QString sprite_data_path_2x;
    QString sprite_data_path;
  };
  std::vector<BuildingJob> bldg_jobs;
  for (const auto& pin : model_.pins) {
    for (const auto& b : pin.buildings) {
      const QString key = building_cache_key(pin.id, b.id);
      if (custom_building_sprites_.contains(key)) continue;
      if (data_root_.isEmpty()) continue;
      const std::string rel = building_sprite_rel_path_data(pin.id, b.id);
      const std::string rel2x = building_sprite_rel_path_data_2x(pin.id, b.id);
      if (rel.empty()) continue;
      bldg_jobs.push_back(BuildingJob{
          key,
          rel2x.empty() ? QString() : QDir(data_root_).filePath(QString::fromStdString(rel2x)),
          QDir(data_root_).filePath(QString::fromStdString(rel))});
    }
  }

  QPointer<AtlasMapWidget> self(this);
  art_thread_ = std::thread([self, gen, jobs = std::move(jobs),
                             bldg_jobs = std::move(bldg_jobs)]() {
    struct LoadedArt {
      QString region_id;
      QImage medallion;
      QImage medallion_desat;
      QImage vignette;
      QImage vignette_desat;
    };
    struct LoadedBuildingSprite {
      QString key;
      QImage sprite;
      QImage sprite_desat;
    };
    std::vector<LoadedArt> results;
    results.reserve(jobs.size());

    for (const auto& j : jobs) {
      if (!self || self->art_generation_.load() != gen) return;
      LoadedArt out;
      out.region_id = QString::fromStdString(j.region_id);

      QImage med_raw;
      if (!j.medallion_path.isEmpty() && QFileInfo::exists(j.medallion_path)) {
        med_raw.load(j.medallion_path);
        if (!med_raw.isNull()) {
          out.medallion = crop_portrait_square(med_raw, 84);
          out.medallion_desat = desaturate_image(out.medallion, 0.55);
        }
      }

      if (!j.has_custom_region_art) {
        QImage reg_raw;
        if (!j.region_data_path.isEmpty() && QFileInfo::exists(j.region_data_path)) {
          reg_raw.load(j.region_data_path);
        } else if (!j.region_repo_path.isEmpty() && QFileInfo::exists(j.region_repo_path)) {
          reg_raw.load(j.region_repo_path);
        } else if (!med_raw.isNull()) {
          // Soft feathered vignette fallback from picked medallion until U7 drops region art.
          reg_raw = med_raw;
        }
        if (!reg_raw.isNull()) {
          out.vignette = feather_region_vignette(reg_raw, 224);
          out.vignette_desat = desaturate_image(out.vignette, 0.55);
        }
      }
      if (!out.medallion.isNull() || !out.vignette.isNull()) {
        results.push_back(std::move(out));
      }
    }

    std::vector<LoadedBuildingSprite> bldg_results;
    bldg_results.reserve(bldg_jobs.size());
    for (const auto& bj : bldg_jobs) {
      if (!self || self->art_generation_.load() != gen) return;
      QString chosen;
      if (!bj.sprite_data_path_2x.isEmpty() && QFileInfo::exists(bj.sprite_data_path_2x)) {
        chosen = bj.sprite_data_path_2x;
      } else if (!bj.sprite_data_path.isEmpty() && QFileInfo::exists(bj.sprite_data_path)) {
        chosen = bj.sprite_data_path;
      }
      if (!chosen.isEmpty()) {
        QImage raw;
        if (raw.load(chosen) && !raw.isNull()) {
          LoadedBuildingSprite out;
          out.key = bj.key;
          out.sprite = raw.scaled(128, 128, Qt::KeepAspectRatio, Qt::SmoothTransformation)
                           .convertToFormat(QImage::Format_ARGB32_Premultiplied);
          out.sprite_desat = desaturate_image(out.sprite, 0.55);
          bldg_results.push_back(std::move(out));
        }
      }
    }

    if (!self || self->art_generation_.load() != gen) return;
    QMetaObject::invokeMethod(
        self,
        [self, gen, results = std::move(results), bldg_results = std::move(bldg_results)]() {
          if (!self || self->art_generation_.load() != gen) return;
          for (const auto& r : results) {
            if (!r.medallion.isNull()) {
              self->medallion_cache_.insert(r.region_id, r.medallion);
              self->medallion_desat_cache_.insert(r.region_id, r.medallion_desat);
            }
            if (!r.vignette.isNull() && !self->custom_region_art_.contains(r.region_id)) {
              self->region_vignette_cache_.insert(r.region_id, r.vignette);
              self->region_vignette_desat_.insert(r.region_id, r.vignette_desat);
            }
          }
          for (const auto& br : bldg_results) {
            if (!br.sprite.isNull() && !self->custom_building_sprites_.contains(br.key)) {
              self->building_sprite_cache_.insert(br.key, br.sprite);
              self->building_sprite_desat_.insert(br.key, br.sprite_desat);
            }
          }
          self->update();
        },
        Qt::QueuedConnection);
  });
}

QString AtlasMapWidget::portrait_cache_key(const std::string& char_id, bool safe) const {
  return QString::fromStdString(char_id) + (safe ? "|safe=1" : "|safe=0");
}

void AtlasMapWidget::request_character_portrait(const std::string& char_id) {
  const MapCharacterInfo* ch = model_.find_character(char_id);
  if (!ch || !ch->portrait.available) return;

  const QString key = portrait_cache_key(char_id, safe_share_);
  if (portrait_cache_.contains(key) || portrait_in_flight_.contains(key)) return;

  const std::string url = build_portrait_url(char_id, "thumb", safe_share_);
  if (url.empty()) return;

  const uint64_t gen = portrait_generation_.load();
  QPointer<AtlasMapWidget> self(this);

  // 1. Explicit fetcher hook (tests / custom transport).
  if (portrait_fetcher_) {
    portrait_in_flight_.insert(key);
    portrait_fetcher_(QString::fromStdString(url), [self, gen, key](bool ok, const QByteArray& bytes) {
      if (!self || self->portrait_generation_.load() != gen) return;
      self->portrait_in_flight_.remove(key);
      if (ok && !bytes.isEmpty()) {
        QImage img;
        if (img.loadFromData(bytes)) {
          self->portrait_cache_.insert(key, crop_portrait_square(img, 76));
          self->update();
        }
      }
    });
    return;
  }

  // 2. Live control server via ApiClient::get_bytes (server enforces Rule 7 safe=1 masking!).
#if defined(RP_ATLAS_MAP_HAS_API_CLIENT) && RP_ATLAS_MAP_HAS_API_CLIENT
  if (api_) {
    portrait_in_flight_.insert(key);
    api_->get_bytes(QString::fromStdString(url), [self, gen, key](const rp::dashboard::ApiResponse& resp) {
      if (!self || self->portrait_generation_.load() != gen) return;
      self->portrait_in_flight_.remove(key);
      if (resp.ok && !resp.raw_body.isEmpty()) {
        QImage img;
        if (img.loadFromData(resp.raw_body)) {
          self->portrait_cache_.insert(key, crop_portrait_square(img, 76));
          self->update();
        }
      }
    });
    return;
  }
#endif

  // 3. Offline local preview fallback (demo / standalone tests):
  //    Strict Rule 7 safety: NEVER decode raw bytes when safe_share_ && tier != T0!
  const PortraitDisplayState state = classify_portrait_state(ch->portrait, safe_share_);
  if (state == PortraitDisplayState::Missing || state == PortraitDisplayState::SafeMasked) {
    return;
  }
  if (!repo_root_.isEmpty() && !ch->portrait.path.empty()) {
    const QString abs = QDir(repo_root_).filePath(QString::fromStdString(ch->portrait.path));
    if (QFileInfo::exists(abs)) {
      QImage img(abs);
      if (!img.isNull()) {
        portrait_cache_.insert(key, crop_portrait_square(img, 76));
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Camera, navigation & interruptible animations (U0 §2)
// ---------------------------------------------------------------------------

void AtlasMapWidget::animate_view_to(const MapView& target, bool allow_animation) {
  const bool same = std::fabs(view_.zoom - target.zoom) < 1e-4 &&
                    std::fabs(view_.pan_x - target.pan_x) < 0.5 &&
                    std::fabs(view_.pan_y - target.pan_y) < 0.5;
  const bool should_anim = allow_animation && animations_enabled_ && has_fitted_once_ &&
                           !nudge_mode_ && !same && isVisible();
  if (!should_anim) {
    cancel_fly_animation();
    view_ = target;
    has_fitted_once_ = true;
    rebuild_layout(/*trigger_cluster_anim=*/allow_animation && animations_enabled_ && !nudge_mode_);
    update_zoom_level_and_lod(/*allow_scene_enter=*/false);
    update_hud_label();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
    return;
  }

  fly_anim_->stop();
  fly_start_view_ = view_;
  fly_target_view_ = target;
  fly_anim_->setDuration(kFlyToAnimMs);
  fly_anim_->start();
}

void AtlasMapWidget::cancel_fly_animation() {
  if (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) {
    fly_anim_->stop();
  }
}

void AtlasMapWidget::start_hover_animation(bool showing) {
  if (!hover_anim_) return;
  hover_anim_->stop();
  if (!showing) {
    hover_anim_progress_ = 0.0;
    return;
  }
  if (!animations_enabled_) {
    hover_anim_progress_ = 1.0;
    return;
  }
  hover_anim_progress_ = 0.0;
  hover_anim_->setDuration(kHoverCardAnimMs);
  hover_anim_->start();
}

void AtlasMapWidget::sync_selection_pulse_timer() {
  if (!pulse_timer_) return;
  const bool has_changed_glow = changed_since_enabled_ && !change_highlights_.empty();
  if (animations_enabled_ && (!layout_opts_.selected_pin_id.empty() || has_changed_glow) &&
      plate_valid()) {
    if (!pulse_timer_->isActive()) {
      pulse_clock_.restart();
      pulse_timer_->start();
    }
  } else {
    pulse_timer_->stop();
    selection_pulse_alpha_ = 0.92;
  }
}

bool AtlasMapWidget::pulse_timer_active() const {
  return pulse_timer_ && pulse_timer_->isActive();
}

QPointF AtlasMapWidget::animated_item_pos(const LaidOutItem& item) const {
  if (cluster_fan_progress_ >= 0.999 || cluster_from_pos_.empty()) {
    return QPointF(item.sx, item.sy);
  }
  auto it = cluster_from_pos_.find(item.id);
  if (it == cluster_from_pos_.end()) {
    return QPointF(item.sx, item.sy);
  }
  const Point2D p = interpolate_point(it->second, Point2D{item.sx, item.sy}, cluster_fan_progress_);
  return QPointF(p.x, p.y);
}

bool AtlasMapWidget::is_animating() const {
  return (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) ||
         (hover_anim_ && hover_anim_->state() == QAbstractAnimation::Running) ||
         (cluster_anim_ && cluster_anim_->state() == QAbstractAnimation::Running);
}

void AtlasMapWidget::finish_animations_now() {
  if (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) {
    fly_anim_->stop();
    view_ = fly_target_view_;
    has_fitted_once_ = true;
    rebuild_layout();
    update_zoom_level_and_lod(/*allow_scene_enter=*/false);
    update_hud_label();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  }
  if (hover_anim_ && hover_anim_->state() == QAbstractAnimation::Running) {
    hover_anim_->stop();
    hover_anim_progress_ = 1.0;
  }
  if (cluster_anim_ && cluster_anim_->state() == QAbstractAnimation::Running) {
    cluster_anim_->stop();
    cluster_fan_progress_ = 1.0;
    cluster_from_pos_.clear();
  }
  if (smooth_zoom_.active) {
    const double old_z = std::max(1e-6, view_.zoom);
    const double next_z = clamp_zoom(smooth_zoom_.target_zoom);
    const double ratio = next_z / old_z;
    view_.pan_x = smooth_zoom_.anchor_x - (smooth_zoom_.anchor_x - view_.pan_x) * ratio;
    view_.pan_y = smooth_zoom_.anchor_y - (smooth_zoom_.anchor_y - view_.pan_y) * ratio;
    view_.zoom = next_z;
    smooth_zoom_.sync(view_.zoom);
    has_fitted_once_ = true;
    rebuild_layout();
    update_hud_label();
    update_zoom_level_and_lod(/*allow_scene_enter=*/true);
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  }
  stop_nav_motion();
  update();
}

void AtlasMapWidget::set_view_state(const MapView& view) {
  cancel_fly_animation();
  stop_nav_motion();
  view_.zoom = clamp_zoom(view.zoom);
  view_.pan_x = view.pan_x;
  view_.pan_y = view.pan_y;
  smooth_zoom_.sync(view_.zoom);
  has_fitted_once_ = true;
  rebuild_layout();
  update_zoom_level_and_lod(/*allow_scene_enter=*/false);
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
}

void AtlasMapWidget::focus_uv_at(double u, double v, double target_zoom, bool allow_animation) {
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (pw <= 0 || ph <= 0 || width() <= 0 || height() <= 0) {
    set_zoom(target_zoom);
    return;
  }
  const MapView target = focus_uv(static_cast<double>(width()), static_cast<double>(height()),
                                  pw, ph, std::clamp(u, 0.0, 1.0), std::clamp(v, 0.0, 1.0),
                                  clamp_zoom(target_zoom));
  animate_view_to(target, allow_animation);
  if (!allow_animation || !animations_enabled_) {
    update_zoom_level_and_lod(/*allow_scene_enter=*/false);
  }
}

void AtlasMapWidget::set_lod_hook(atlas_scene::LodCallback cb) {
  lod_hook_ = std::move(cb);
  if (lod_hook_) {
    lod_hook_(current_zoom_level_,
              atlas_scene::lod_for_level(current_zoom_level_, view_.zoom, zoom_thresholds_),
              view_.zoom);
  }
}

void AtlasMapWidget::stop_nav_motion() {
  pan_inertia_.stop();
  smooth_zoom_.sync(view_.zoom);
  if (nav_motion_timer_ && nav_motion_timer_->isActive()) {
    nav_motion_timer_->stop();
  }
}

QString AtlasMapWidget::nearest_region_id_for_uv(double u, double v) const {
  if (!layout_opts_.selected_pin_id.empty()) {
    return QString::fromStdString(layout_opts_.selected_pin_id);
  }
  double best_d2 = 1e18;
  std::string best_id;
  for (const auto& pin : model_.pins) {
    const double du = pin.u - u;
    const double dv = pin.v - v;
    const double d2 = du * du + dv * dv;
    if (d2 < best_d2) {
      best_d2 = d2;
      best_id = pin.id;
    }
  }
  return QString::fromStdString(best_id);
}

void AtlasMapWidget::update_zoom_level_and_lod(bool allow_scene_enter) {
  const auto prev = current_zoom_level_;
  const auto next = atlas_scene::classify_zoom_level(view_.zoom, prev, zoom_thresholds_);
  current_zoom_level_ = next;
  if (next != prev) {
    emit zoom_level_changed(static_cast<int>(next), view_.zoom);
    if (lod_hook_) {
      lod_hook_(next, atlas_scene::lod_for_level(next, view_.zoom, zoom_thresholds_), view_.zoom);
    }
    if (allow_scene_enter && continuous_scene_zoom_enabled_ &&
        next == atlas_scene::AtlasZoomLevel::Scene && prev != atlas_scene::AtlasZoomLevel::Scene) {
      double u = 0.5;
      double v = 0.5;
      const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
      const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
      if (pw > 0 && ph > 0 && width() > 0 && height() > 0) {
        const Point2D uv = screen_to_uv(view_, static_cast<double>(width()) * 0.5,
                                        static_cast<double>(height()) * 0.5, pw, ph);
        u = std::clamp(uv.x, 0.0, 1.0);
        v = std::clamp(uv.y, 0.0, 1.0);
      }
      stop_nav_motion();
      emit enter_scene_requested(nearest_region_id_for_uv(u, v), u, v, view_.zoom);
    }
  }
}

void AtlasMapWidget::step_nav_motion() {
  const double dt = std::clamp(static_cast<double>(nav_motion_clock_.restart()) / 1000.0, 0.004, 0.05);
  bool changed = false;
  bool still_going = false;

  if (smooth_zoom_.active) {
    double px = view_.pan_x;
    double py = view_.pan_y;
    const bool z_active = smooth_zoom_.step(dt, px, py, zoom_thresholds_);
    view_.zoom = clamp_zoom(smooth_zoom_.current_zoom);
    view_.pan_x = px;
    view_.pan_y = py;
    changed = true;
    still_going = still_going || z_active;
  }

  if (pan_inertia_.coasting) {
    double dx = 0.0;
    double dy = 0.0;
    const bool p_active = pan_inertia_.step(dt, dx, dy);
    if (std::fabs(dx) > 1e-4 || std::fabs(dy) > 1e-4) {
      view_ = pan_by(view_, dx, dy);
      changed = true;
    }
    still_going = still_going || p_active;
  }

  if (changed) {
    has_fitted_once_ = true;
    rebuild_layout(/*trigger_cluster_anim=*/false);
    update_hud_label();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
    update_zoom_level_and_lod(/*allow_scene_enter=*/true);
  }
  if (!still_going && nav_motion_timer_) {
    nav_motion_timer_->stop();
  }
}

void AtlasMapWidget::fit_to_window() {
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (pw <= 0 || ph <= 0 || width() <= 0 || height() <= 0) return;
  const MapView target =
      fit_view(static_cast<double>(width()), static_cast<double>(height()), pw, ph, 18.0);
  animate_view_to(target, /*allow_animation=*/true);
}

void AtlasMapWidget::set_zoom(double target_zoom) {
  cancel_fly_animation();
  const double clamped = clamp_zoom(target_zoom);
  if (std::fabs(clamped - view_.zoom) < 1e-6) return;
  const double cx = static_cast<double>(width()) * 0.5;
  const double cy = static_cast<double>(height()) * 0.5;
  view_ = zoom_at(view_, clamped / view_.zoom, cx, cy);
  has_fitted_once_ = true;
  rebuild_layout();
  update_zoom_level_and_lod(/*allow_scene_enter=*/false);
  update_hud_label();
  update();
  emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
}

void AtlasMapWidget::zoom_in() {
  const double cx = static_cast<double>(width()) * 0.5;
  const double cy = static_cast<double>(height()) * 0.5;
  const MapView base =
      (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) ? fly_target_view_ : view_;
  animate_view_to(zoom_at(base, kButtonZoomStep, cx, cy), /*allow_animation=*/true);
}

void AtlasMapWidget::zoom_out() {
  const double cx = static_cast<double>(width()) * 0.5;
  const double cy = static_cast<double>(height()) * 0.5;
  const MapView base =
      (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) ? fly_target_view_ : view_;
  animate_view_to(zoom_at(base, 1.0 / kButtonZoomStep, cx, cy), /*allow_animation=*/true);
}

bool AtlasMapWidget::focus_pin(const QString& pin_id, double target_zoom) {
  const MapPin* pin = model_.find_pin(pin_id.toStdString());
  if (!pin) return false;
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (pw <= 0 || ph <= 0) return false;

  const Point2D uv = current_uv(pin->id);
  layout_opts_.selected_pin_id = pin->id;
  sync_selection_pulse_timer();

  const MapView target = focus_uv(static_cast<double>(width()), static_cast<double>(height()),
                                  pw, ph, uv.x, uv.y, target_zoom);
  animate_view_to(target, /*allow_animation=*/true);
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
  if (!next.empty()) nudge_focus_building_ = false;
  if (layout_opts_.selected_pin_id == next) return;
  layout_opts_.selected_pin_id = next;
  sync_selection_pulse_timer();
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
  rebuild_layout(/*trigger_cluster_anim=*/true);
  update();
}

void AtlasMapWidget::set_show_hud(bool visible) {
  show_hud_ = visible;
  if (hud_bar_) hud_bar_->setVisible(visible);
  if (!visible && layers_popover_) {
    layers_popover_->setVisible(false);
    if (layers_btn_) layers_btn_->setChecked(false);
  }
  update();
}

void AtlasMapWidget::set_safe_share(bool enabled) {
  if (safe_share_ == enabled) return;
  safe_share_ = enabled;
  portrait_generation_.fetch_add(1);
  portrait_in_flight_.clear();
  update();
}

void AtlasMapWidget::set_animations_enabled(bool enabled) {
  if (animations_enabled_ == enabled) return;
  animations_enabled_ = enabled;
  if (!enabled) {
    finish_animations_now();
  }
  sync_selection_pulse_timer();
  update();
}

void AtlasMapWidget::set_region_art_enabled(bool enabled) {
  if (region_art_enabled_ == enabled) return;
  region_art_enabled_ = enabled;
  if (region_art_chk_ && region_art_chk_->isChecked() != enabled) {
    region_art_chk_->blockSignals(true);
    region_art_chk_->setChecked(enabled);
    region_art_chk_->blockSignals(false);
  }
  emit region_art_toggled(enabled);
  update();
}

void AtlasMapWidget::set_region_art_opacity(double opacity) {
  const double clamped = std::clamp(opacity, 0.0, 1.0);
  if (std::fabs(region_art_opacity_ - clamped) < 1e-4) return;
  region_art_opacity_ = clamped;
  const int pct = static_cast<int>(std::llround(clamped * 100.0));
  if (region_opacity_slider_ && region_opacity_slider_->value() != pct) {
    region_opacity_slider_->blockSignals(true);
    region_opacity_slider_->setValue(pct);
    region_opacity_slider_->blockSignals(false);
  }
  if (region_opacity_label_) {
    region_opacity_label_->setText(QString("%1%").arg(pct));
  }
  update();
}

void AtlasMapWidget::set_pin_portraits_enabled(bool enabled) {
  if (layout_opts_.show_pin_portraits == enabled) return;
  layout_opts_.show_pin_portraits = enabled;
  if (pin_portraits_chk_ && pin_portraits_chk_->isChecked() != enabled) {
    pin_portraits_chk_->blockSignals(true);
    pin_portraits_chk_->setChecked(enabled);
    pin_portraits_chk_->blockSignals(false);
  }
  rebuild_layout();
  emit pin_portraits_toggled(enabled);
  update();
}

void AtlasMapWidget::set_pin_medallions_enabled(bool enabled) {
  if (layout_opts_.show_pin_medallions == enabled) return;
  layout_opts_.show_pin_medallions = enabled;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_changed_since_enabled(bool enabled) {
  if (changed_since_enabled_ == enabled) return;
  changed_since_enabled_ = enabled;
  if (changed_since_chk_ && changed_since_chk_->isChecked() != enabled) {
    changed_since_chk_->blockSignals(true);
    changed_since_chk_->setChecked(enabled);
    changed_since_chk_->blockSignals(false);
  }
  update_changed_since_checkbox_label();
  sync_selection_pulse_timer();
  emit changed_since_toggled(enabled);
  update();
}

void AtlasMapWidget::set_change_highlights(MapChangeHighlights highlights) {
  change_highlights_ = std::move(highlights);
  update_changed_since_checkbox_label();
  sync_selection_pulse_timer();
  update();
}

QString AtlasMapWidget::changed_since_layers_label() const {
  return changed_since_chk_ ? changed_since_chk_->text()
                            : QString::fromStdString(format_change_layers_label(change_highlights_));
}

void AtlasMapWidget::update_changed_since_checkbox_label() {
  if (!changed_since_chk_) return;
  const QString lbl = QString::fromStdString(format_change_layers_label(change_highlights_));
  if (changed_since_chk_->text() != lbl) {
    changed_since_chk_->setText(lbl);
    position_hud();
  }
}

void AtlasMapWidget::set_buildings_enabled(bool enabled) {
  if (buildings_enabled_ == enabled) return;
  buildings_enabled_ = enabled;
  if (buildings_chk_ && buildings_chk_->isChecked() != enabled) {
    buildings_chk_->blockSignals(true);
    buildings_chk_->setChecked(enabled);
    buildings_chk_->blockSignals(false);
  }
  if (!enabled) {
    set_hovered_building_internal("", "");
  }
  rebuild_layout();
  emit buildings_layer_toggled(enabled);
  update();
}

void AtlasMapWidget::set_selected_building(const QString& region_id, const QString& building_id) {
  const std::string rid = region_id.trimmed().toStdString();
  const std::string bid = building_id.trimmed().toStdString();
  nudge_focus_building_ = !bid.empty();
  if (selected_building_region_id_ == rid && selected_building_id_ == bid) return;
  selected_building_region_id_ = rid;
  selected_building_id_ = bid;
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_hovered_building(const QString& region_id, const QString& building_id) {
  set_hovered_building_internal(region_id.trimmed().toStdString(),
                                building_id.trimmed().toStdString());
}

void AtlasMapWidget::set_layers_popover_visible(bool visible) {
  if (!layers_popover_) return;
  layers_popover_->setVisible(visible && show_hud_);
  if (layers_btn_ && layers_btn_->isChecked() != (visible && show_hud_)) {
    layers_btn_->blockSignals(true);
    layers_btn_->setChecked(visible && show_hud_);
    layers_btn_->blockSignals(false);
  }
  position_hud();
}

bool AtlasMapWidget::layers_popover_visible() const {
  return layers_popover_ && layers_popover_->isVisible();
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

Point2D AtlasMapWidget::current_building_uv(const std::string& region_id,
                                            const std::string& building_id) const {
  const std::string key = building_override_key(region_id, building_id);
  if (auto it = building_uv_overrides_.find(key); it != building_uv_overrides_.end()) {
    return it->second;
  }
  if (const MapBuilding* b = model_.find_building(region_id, building_id)) {
    return Point2D{b->u, b->v};
  }
  return Point2D{};
}

void AtlasMapWidget::nudge_selected_by_plate_px(double dx, double dy) {
  const std::string id = layout_opts_.selected_pin_id;
  const MapPin* pin = model_.find_pin(id);
  if (!pin || plate_image_.isNull()) return;
  const Point2D uv = current_uv(id);
  const double u = std::clamp(uv.x + dx / plate_image_.width(), 0.0, 1.0);
  const double v = std::clamp(uv.y + dy / plate_image_.height(), 0.0, 1.0);
  layout_opts_.uv_overrides[id] = Point2D{u, v};
  rebuild_layout();
  update();
  emit pin_nudged(QString::fromStdString(id), u, v);
  emit nudge_finished(QString::fromStdString(id), uv.x, uv.y, u, v);
}

void AtlasMapWidget::nudge_selected_building_by_plate_px(double dx, double dy) {
  const std::string rid = selected_building_region_id_;
  const std::string bid = selected_building_id_;
  const MapBuilding* bldg = model_.find_building(rid, bid);
  if (!bldg || plate_image_.isNull()) return;
  const Point2D uv = current_building_uv(rid, bid);
  const double u = std::clamp(uv.x + dx / plate_image_.width(), 0.0, 1.0);
  const double v = std::clamp(uv.y + dy / plate_image_.height(), 0.0, 1.0);
  building_uv_overrides_[building_override_key(rid, bid)] = Point2D{u, v};
  rebuild_layout();
  update();
  const QString qrid = QString::fromStdString(rid);
  const QString qbid = QString::fromStdString(bid);
  emit building_nudged(qrid, qbid, u, v);
  emit building_nudge_finished(qrid, qbid, uv.x, uv.y, u, v);
}

void AtlasMapWidget::set_nudge_mode(bool enabled) {
  nudge_mode_ = enabled;
  if (enabled) {
    finish_animations_now();
  } else {
    dragging_nudge_ = false;
    nudging_is_building_ = false;
    nudging_pin_id_.clear();
    nudging_building_region_id_.clear();
    nudging_building_id_.clear();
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
  building_uv_overrides_.clear();
  rebuild_layout();
  update();
}

void AtlasMapWidget::set_building_uv_override(const QString& region_id, const QString& building_id,
                                              double u, double v) {
  const std::string key =
      building_override_key(region_id.trimmed().toStdString(), building_id.trimmed().toStdString());
  building_uv_overrides_[key] = Point2D{std::clamp(u, 0.0, 1.0), std::clamp(v, 0.0, 1.0)};
  rebuild_layout();
  update();
}

void AtlasMapWidget::clear_building_uv_overrides() {
  building_uv_overrides_.clear();
  rebuild_layout();
  update();
}

void AtlasMapWidget::rebuild_layout(bool trigger_cluster_anim) {
  const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
  const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
  if (!plate_valid() || pw <= 0 || ph <= 0) {
    laid_out_.clear();
    laid_out_buildings_.clear();
    hover_card_visible_ = false;
    hover_card_rect_ = QRect();
    has_prev_layout_ = false;
    return;
  }

  // Record previous screen positions of pins/clusters for U0 §2 Causeway cluster fan-out/collapse.
  std::map<std::string, Point2D> prev_pos = last_pin_screen_pos_;
  const bool was_clustered = prev_causeway_clustered_;

  laid_out_ = layout_pins(model_.pins, view_, static_cast<double>(width()),
                          static_cast<double>(height()), pw, ph, layout_opts_);

  BuildingLayoutOptions b_opts;
  b_opts.enabled = buildings_enabled_;
  b_opts.nudge_mode = nudge_mode_;
  b_opts.undecided_only = layout_opts_.undecided_only;
  b_opts.search_query = layout_opts_.search_query;
  b_opts.selected_region_id = selected_building_region_id_;
  b_opts.selected_building_id = selected_building_id_;
  b_opts.hovered_region_id = hovered_building_region_id_;
  b_opts.hovered_building_id = hovered_building_id_;
  b_opts.uv_overrides = building_uv_overrides_;
  laid_out_buildings_ = layout_buildings(model_.pins, view_, static_cast<double>(width()),
                                         static_cast<double>(height()), pw, ph, b_opts);

  bool now_clustered = false;
  last_pin_screen_pos_.clear();
  for (const auto& it : laid_out_) {
    last_pin_screen_pos_[it.id] = Point2D{it.sx, it.sy};
    if (it.id == "causeway_island" && it.is_cluster) {
      now_clustered = true;
      for (const auto& mid : it.member_ids) {
        last_pin_screen_pos_[mid] = Point2D{it.sx, it.sy};
      }
    }
  }

  if (trigger_cluster_anim && has_prev_layout_ && animations_enabled_ && !nudge_mode_ &&
      was_clustered != now_clustered) {
    cluster_from_pos_.clear();
    for (const auto& it : laid_out_) {
      if (auto pit = prev_pos.find(it.id); pit != prev_pos.end()) {
        cluster_from_pos_[it.id] = pit->second;
      } else if (it.is_cluster && !it.member_ids.empty()) {
        if (auto mit = prev_pos.find(it.member_ids.front()); mit != prev_pos.end()) {
          cluster_from_pos_[it.id] = mit->second;
        }
      }
    }
    if (!cluster_from_pos_.empty() && cluster_anim_) {
      cluster_anim_->stop();
      cluster_fan_progress_ = 0.0;
      cluster_anim_->setDuration(kClusterFanAnimMs);
      cluster_anim_->start();
    }
  }
  prev_causeway_clustered_ = now_clustered;
  has_prev_layout_ = true;
}

void AtlasMapWidget::position_hud() {
  if (!hud_bar_) return;
  hud_bar_->adjustSize();
  const int x = std::max(10, width() - hud_bar_->width() - 12);
  hud_bar_->move(x, 12);
  if (layers_popover_ && layers_popover_->isVisible()) {
    layers_popover_->adjustSize();
    const int px = std::max(10, width() - layers_popover_->width() - 12);
    layers_popover_->move(px, hud_bar_->geometry().bottom() + 6);
    layers_popover_->raise();
  }
}

QString AtlasMapWidget::format_zoom_hud_text(double zoom, atlas_scene::AtlasZoomLevel level) {
  const double clamped = clamp_zoom(zoom);
  return QStringLiteral("%1 · %2x")
      .arg(QString::fromStdString(atlas_scene::zoom_level_label(level)),
           QString::number(clamped, 'f', 1));
}

QString AtlasMapWidget::zoom_hud_text() const {
  return zoom_label_ ? zoom_label_->text() : QString();
}

void AtlasMapWidget::request_enter_scene() {
  double u = 0.5;
  double v = 0.5;
  QString rid;
  if (!layout_opts_.selected_pin_id.empty()) {
    rid = QString::fromStdString(layout_opts_.selected_pin_id);
    const Point2D uv = current_uv(layout_opts_.selected_pin_id);
    u = std::clamp(uv.x, 0.0, 1.0);
    v = std::clamp(uv.y, 0.0, 1.0);
  } else {
    const int pw = !plate_image_.isNull() ? plate_image_.width() : model_.plate.width;
    const int ph = !plate_image_.isNull() ? plate_image_.height() : model_.plate.height;
    if (pw > 0 && ph > 0 && width() > 0 && height() > 0) {
      const Point2D uv = screen_to_uv(view_, static_cast<double>(width()) * 0.5,
                                      static_cast<double>(height()) * 0.5, pw, ph);
      u = std::clamp(uv.x, 0.0, 1.0);
      v = std::clamp(uv.y, 0.0, 1.0);
    }
    rid = nearest_region_id_for_uv(u, v);
  }
  stop_nav_motion();
  cancel_fly_animation();
  const double target_zoom = std::max(
      view_.zoom,
      atlas_scene::default_zoom_for_level(atlas_scene::AtlasZoomLevel::Scene, zoom_thresholds_));
  emit enter_scene_requested(rid, u, v, target_zoom);
}

void AtlasMapWidget::update_hud_label() {
  if (!zoom_label_) return;
  const auto lvl =
      atlas_scene::classify_zoom_level(view_.zoom, current_zoom_level_, zoom_thresholds_);
  zoom_label_->setText(format_zoom_hud_text(view_.zoom, lvl));
  if (zoom_out_btn_) zoom_out_btn_->setEnabled(view_.zoom > kMinZoom + 1e-3);
  if (zoom_in_btn_) zoom_in_btn_->setEnabled(view_.zoom < kMaxZoom - 1e-3);
  position_hud();
}

void AtlasMapWidget::set_hovered_item(std::string item_id) {
  const bool clearing_bldg = !item_id.empty() && !hovered_building_id_.empty();
  if (layout_opts_.hovered_item_id == item_id && !clearing_bldg) return;
  const bool becoming_visible = !item_id.empty() && layout_opts_.hovered_item_id.empty();
  layout_opts_.hovered_item_id = std::move(item_id);
  if (clearing_bldg) {
    hovered_building_region_id_.clear();
    hovered_building_id_.clear();
    emit building_hovered(QString(), QString());
  }
  rebuild_layout();
  if (becoming_visible || (layout_opts_.hovered_item_id.empty() && hovered_building_id_.empty())) {
    start_hover_animation(!layout_opts_.hovered_item_id.empty());
  }
  update();
  emit pin_hovered(QString::fromStdString(layout_opts_.hovered_item_id));
}

void AtlasMapWidget::set_hovered_building_internal(std::string region_id, std::string building_id) {
  if (building_id.empty()) region_id.clear();
  const bool clearing_pin = !building_id.empty() && !layout_opts_.hovered_item_id.empty();
  if (hovered_building_region_id_ == region_id && hovered_building_id_ == building_id &&
      !clearing_pin) {
    return;
  }
  const bool becoming_visible = !building_id.empty() && hovered_building_id_.empty();
  hovered_building_region_id_ = std::move(region_id);
  hovered_building_id_ = std::move(building_id);
  if (clearing_pin) {
    layout_opts_.hovered_item_id.clear();
    emit pin_hovered(QString());
  }
  rebuild_layout();
  if (becoming_visible || (layout_opts_.hovered_item_id.empty() && hovered_building_id_.empty())) {
    start_hover_animation(!hovered_building_id_.empty());
  }
  update();
  emit building_hovered(QString::fromStdString(hovered_building_region_id_),
                        QString::fromStdString(hovered_building_id_));
}

// ---------------------------------------------------------------------------
// Painting — Strict 6-Layer Z-Order (100% CPU QPainter, U0 §5)
// ---------------------------------------------------------------------------

void AtlasMapWidget::paintEvent(QPaintEvent* /*event*/) {
  QPainter p(this);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);

  p.fillRect(rect(), QColor(20, 17, 25));

  last_drawn_pin_count_ = 0;
  last_drawn_region_art_count_ = 0;
  last_drawn_building_count_ = 0;
  last_drawn_pip_count_ = 0;
  last_drawn_changed_pin_count_ = 0;
  last_drawn_changed_building_count_ = 0;
  last_hover_change_text_.clear();
  hover_card_visible_ = false;
  hover_card_rect_ = QRect();

  if (plate_loading_) {
    p.setPen(color_panel_text());
    p.drawText(rect(), Qt::AlignCenter, "Verifying locked world map plate (SHA-256)...");
    return;
  }

  // L1: Base plate (or dimmed preview on mismatch).
  paint_plate(p);

  // Roadmap Rule 6: refuse to draw region art, buildings, AND pins on SHA-256 / size mismatch!
  if (!plate_valid()) {
    paint_hash_mismatch_banner(p);
    return;
  }

  // L1 (continued): Validated AtlasPlatePyramid / tile overlay.
  if (tile_overlay_provider_) {
    p.save();
    tile_overlay_provider_(p, view_, rect(), plate_image_.width(), plate_image_.height());
    p.restore();
    if (overlay_replaces_plate_) {
      p.save();
      p.setPen(QPen(QColor(227, 184, 87, 130), 1.5));
      p.setBrush(Qt::NoBrush);
      p.drawRect(QRectF(view_.pan_x, view_.pan_y, plate_image_.width() * view_.zoom,
                        plate_image_.height() * view_.zoom));
      p.restore();
    }
  }

  // L2: Feathered Region Art Vignette Layer (strictly beneath L2.5 buildings & L3/L4/L5 pins).
  if (region_art_enabled_ && region_art_opacity_ > 0.005) {
    paint_region_art_layer(p);
  }

  // L2.5 (U8b #284): Deep-zoom building layer (above region art, strictly below pins).
  const LaidOutBuilding* hovered_bldg = nullptr;
  if (buildings_enabled_ && !laid_out_buildings_.empty()) {
    paint_building_layer(p);
    for (const auto& b : laid_out_buildings_) {
      if (b.hovered) hovered_bldg = &b;
    }
  }

  // L3 + L4 + L5: Confidence halos, pin medallions + portrait pips, and decluttered labels.
  const LaidOutItem* hovered_item = nullptr;
  for (const auto& item : laid_out_) {
    paint_item(p, item);
    ++last_drawn_pin_count_;
    if (item.hovered) hovered_item = &item;
  }

  // L6: Animated floating portrait or building hover card + bottom-left confidence legend.
  if (hovered_item) {
    paint_hover_card(p, *hovered_item);
  } else if (hovered_bldg) {
    paint_building_hover_card(p, *hovered_bldg);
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
  if (!(overlay_replaces_plate_ && plate_valid())) {
    p.drawImage(dst, plate_image_);
  }
  p.setOpacity(1.0);

  p.setPen(QPen(plate_valid() ? QColor(227, 184, 87, 130) : QColor(235, 95, 85, 210), 1.5));
  p.setBrush(Qt::NoBrush);
  p.drawRect(dst);
  p.restore();
}

void AtlasMapWidget::paint_region_art_layer(QPainter& p) {
  const int pw = plate_image_.width();
  const int ph = plate_image_.height();
  if (pw <= 0 || ph <= 0) return;

  p.save();
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  // Clip strictly to the validated plate rect so vignettes never spill into dark margin.
  const QRectF plate_rect(view_.pan_x, view_.pan_y, pw * view_.zoom, ph * view_.zoom);
  p.setClipRect(plate_rect);

  for (const auto& pin : model_.pins) {
    if (!zoom_band_visible(pin.zoom_band, view_.zoom)) continue;
    if (layout_opts_.undecided_only && !pin.is_undecided()) continue;

    const RegionArtStyle st = compute_region_art_style(
        pin.placement_confidence, pin.coord_confidence, view_.zoom, region_art_opacity_,
        nudge_mode_);
    if (!st.allowed || st.effective_opacity <= 0.01) continue;

    const QString rid = QString::fromStdString(pin.id);
    const QImage& vig = (st.desaturation > 0.0 && region_vignette_desat_.contains(rid))
                            ? region_vignette_desat_[rid]
                            : region_vignette_cache_.value(rid);
    if (vig.isNull()) continue;

    const Point2D uv = current_uv(pin.id);
    const Point2D sc = uv_to_screen(view_, uv.x, uv.y, pw, ph);
    const double rad = std::clamp(st.radius_plate_px * view_.zoom, 34.0, 210.0);
    const QRectF target(sc.x - rad, sc.y - rad, rad * 2.0, rad * 2.0);
    if (!target.intersects(QRectF(rect()))) continue;

    p.setOpacity(st.effective_opacity);
    p.drawImage(target, vig);
    ++last_drawn_region_art_count_;
  }
  p.restore();
}

void AtlasMapWidget::paint_building_layer(QPainter& p) {
  const int pw = plate_image_.width();
  const int ph = plate_image_.height();
  if (pw <= 0 || ph <= 0 || laid_out_buildings_.empty()) return;

  p.save();
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  const QRectF plate_rect(view_.pan_x, view_.pan_y, pw * view_.zoom, ph * view_.zoom);
  p.setClipRect(plate_rect);

  for (const auto& b : laid_out_buildings_) {
    const double eff_alpha =
        b.opacity * ((b.dimmed && !b.hovered && !b.selected) ? 0.28 : 1.0);
    if (eff_alpha <= 0.01) continue;

    p.save();
    p.setOpacity(eff_alpha);

    const double scale = b.hovered ? 1.10 : (b.selected ? 1.08 : 1.0);
    const double s = b.rect.w * scale;
    const QRectF box(b.sx - s * 0.5, b.sy - s * 0.5, s, s);

    const bool is_inferred = (b.placement_confidence == PlacementConfidence::Inferred);
    const bool is_open = (b.placement_confidence == PlacementConfidence::Open);
    const bool is_drafted = (b.coord_confidence == CoordConfidence::Drafted);

    QColor frame_col = color_overseer_fill();
    Qt::PenStyle frame_style = Qt::SolidLine;
    if (is_inferred) {
      frame_col = color_inferred_rim();
      frame_style = Qt::DashLine;
    } else if (is_open) {
      frame_col = color_open_fill();
      frame_style = Qt::DotLine;
    } else if (is_drafted) {
      frame_col = color_draft_ring();
      frame_style = Qt::DashLine;
    }

    // #303: "Changed since…" subtle ring/glow on changed buildings (static when Motion OFF).
    if (changed_since_enabled_ && change_highlights_.find_building(b.region_id, b.building_id)) {
      const double glow =
          animations_enabled_ ? (0.68 + 0.32 * ((selection_pulse_alpha_ - 0.55) / 0.45)) : 0.88;
      paint_building_changed_glow(p, box, b.selected || b.hovered, glow);
      ++last_drawn_changed_building_count_;
    }

    // Hover / selection highlight halo (selection uses pulse alpha when animations enabled).
    if (b.hovered || b.selected) {
      QColor halo = b.selected ? color_selected_halo() : QColor(255, 240, 195, 225);
      if (b.selected) {
        halo.setAlphaF(static_cast<float>(selection_pulse_alpha_));
      }
      p.setBrush(Qt::NoBrush);
      p.setPen(QPen(halo, b.selected ? 2.6 : 1.9));
      p.drawRoundedRect(box.adjusted(-3.5, -3.5, 3.5, 3.5), 7.5, 7.5);
    }

    // Lookup optional sprite strictly from $ROGUE_PLAY_DATA/atlas/models/<region>/<building>.png.
    const QString key = building_cache_key(b.region_id, b.building_id);
    QImage sprite;
    if (b.sprite_allowed) {
      if (b.desaturation > 0.0 && building_sprite_desat_.contains(key)) {
        sprite = building_sprite_desat_[key];
      } else {
        sprite = building_sprite_cache_.value(key);
      }
    }

    if (!sprite.isNull()) {
      // Real picked sprite replaces the icon while keeping confidence ring visible (Rule 3).
      p.setPen(Qt::NoPen);
      p.setBrush(QColor(0, 0, 0, 115));
      p.drawEllipse(QRectF(box.left() + s * 0.14, box.bottom() - s * 0.24, s * 0.72, s * 0.26));

      QPen base_pen(frame_col, (b.hovered || b.selected) ? 2.2 : 1.8, frame_style);
      if (frame_style == Qt::DashLine) base_pen.setDashPattern({4.0, 3.0});
      p.setPen(base_pen);
      p.setBrush(b.hovered ? QColor(34, 26, 46, 130) : QColor(22, 18, 28, 95));
      p.drawRoundedRect(box.adjusted(1.0, 1.0, -1.0, -1.0), 6.0, 6.0);

      // Aspect-preserving sprite inside padded frame.
      const QRectF inner = box.adjusted(3.0, 3.0, -3.0, -3.0);
      const double aspect = static_cast<double>(sprite.width()) /
                            std::max(1.0, static_cast<double>(sprite.height()));
      QRectF dst = inner;
      if (aspect > 1.0) {
        const double h = inner.width() / aspect;
        dst = QRectF(inner.left(), inner.center().y() - h * 0.5, inner.width(), h);
      } else if (aspect < 1.0) {
        const double w = inner.height() * aspect;
        dst = QRectF(inner.center().x() - w * 0.5, inner.top(), w, inner.height());
      }
      p.drawImage(dst, sprite);
    } else {
      // Missing sprite -> distinct CPU QPainter icon for `b.kind` ("?" for null/unknown, Rule 5).
      p.setPen(Qt::NoPen);
      p.setBrush(QColor(0, 0, 0, 130));
      p.drawRoundedRect(box.translated(1.2, 1.8), 6.0, 6.0);

      p.setBrush((b.hovered || b.selected) ? QColor(36, 28, 48, 236) : QColor(22, 18, 28, 214));
      p.drawRoundedRect(box, 6.0, 6.0);

      if (is_inferred) {
        p.setBrush(QBrush(color_inferred_fill(), Qt::BDiagPattern));
        p.setPen(Qt::NoPen);
        p.drawRoundedRect(box.adjusted(2.0, 2.0, -2.0, -2.0), 4.5, 4.5);
      }

      // Outer confidence border (solid gold / cyan dashed / amber dashed / dotted violet).
      QPen border_pen(frame_col, (b.hovered || b.selected) ? 2.2 : 1.7, frame_style);
      if (frame_style == Qt::DashLine) border_pen.setDashPattern({4.0, 3.0});
      p.setPen(border_pen);
      p.setBrush(Qt::NoBrush);
      p.drawRoundedRect(box, 6.0, 6.0);

      const BuildingKind draw_kind = is_open ? BuildingKind::Unknown : b.kind;
      QColor glyph_stroke = color_overseer_fill();
      if (is_open) {
        glyph_stroke = color_open_fill();
      } else if (is_inferred) {
        // Desaturated warm ivory/amber tint matching 55% inferred desaturation rule.
        glyph_stroke = QColor(220, 198, 180);
      } else if (draw_kind == BuildingKind::Unknown) {
        glyph_stroke = color_open_fill();
      }
      const QColor glyph_fill(glyph_stroke.red(), glyph_stroke.green(), glyph_stroke.blue(),
                              is_inferred ? 24 : 42);
      paint_building_kind_icon(p, box, draw_kind, glyph_stroke, glyph_fill, font());
    }

    // Inferred '~' corner pip so inferred buildings remain unmistakable even with a sprite.
    if (is_inferred) {
      const QRectF badge(box.right() - 10.0, box.top() - 4.0, 13.0, 13.0);
      p.setBrush(QColor(34, 20, 24, 240));
      p.setPen(QPen(color_inferred_rim(), 1.1));
      p.drawEllipse(badge);
      QFont bf = font();
      bf.setBold(true);
      bf.setPixelSize(9);
      p.setFont(bf);
      p.setPen(QColor(255, 228, 204));
      p.drawText(badge, Qt::AlignCenter, "~");
    }

    // Compact title micro-pill below a selected building (when not already covered by hover card).
    if (b.selected && !b.hovered) {
      QFont cf = font();
      cf.setBold(true);
      cf.setPixelSize(10);
      const QFontMetrics cfm(cf);
      const QString cap = QString::fromStdString(b.title);
      const int cw = std::min(168, cfm.horizontalAdvance(cap) + 12);
      const QRectF cap_rect(b.sx - cw * 0.5, box.bottom() + 4.0, cw, 16.0);
      p.setBrush(QColor(28, 22, 38, 236));
      p.setPen(QPen(color_selected_halo(), 1.2));
      p.drawRoundedRect(cap_rect, 4.0, 4.0);
      p.setFont(cf);
      p.setPen(color_panel_text());
      p.drawText(cap_rect.adjusted(4, 0, -4, 0), Qt::AlignCenter,
                 cfm.elidedText(cap, Qt::ElideRight, cw - 8));
    }

    ++last_drawn_building_count_;
    p.restore();
  }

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
             "Plate Integrity Guard: Pins, Buildings & Region Art Refused");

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

void AtlasMapWidget::paint_portrait_disc(QPainter& p, const QRectF& rect,
                                         const std::string& char_id, double rim_width,
                                         bool show_mini_badge) {
  const MapCharacterInfo* ch = model_.find_character(char_id);
  const CharacterPortraitSpec empty_spec{};
  const CharacterPortraitSpec& spec = ch ? ch->portrait : empty_spec;
  const PortraitDisplayState state = classify_portrait_state(spec, safe_share_);

  // Trigger async fetch when portrait is available (server handles safe=1 mask when ApiClient set).
  if (spec.available) {
    request_character_portrait(char_id);
  }
  const QString key = portrait_cache_key(char_id, safe_share_);
  const QImage cached = portrait_cache_.value(key);

  p.save();
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);

  // Subtle dark disc shadow.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 145));
  p.drawEllipse(rect.translated(0.8, 1.2));

  QPainterPath clip;
  clip.addEllipse(rect);

  QColor rim_color = color_doc_rim();
  Qt::PenStyle rim_style = Qt::SolidLine;
  if (ch) {
    if (ch->confidence == "overseer") {
      rim_color = color_overseer_fill();
    } else if (ch->confidence == "inferred") {
      rim_color = color_inferred_rim();
      rim_style = Qt::DashLine;
    } else if (ch->confidence == "open") {
      rim_color = color_open_fill();
      rim_style = Qt::DotLine;
    }
  }

  if (state == PortraitDisplayState::Missing) {
    // Missing portrait: clean dotted "?" placeholder (never invented art).
    p.setBrush(QColor(34, 30, 44, 245));
    p.setPen(QPen(QColor(175, 166, 198), rim_width, Qt::DotLine));
    p.drawEllipse(rect);

    QFont mf = font();
    mf.setBold(true);
    mf.setPixelSize(std::max(10, static_cast<int>(rect.height() * 0.50)));
    p.setFont(mf);
    p.setPen(QColor(225, 220, 238));
    p.drawText(rect, Qt::AlignCenter, "?");
  } else if (state == PortraitDisplayState::SafeMasked) {
    // Safe-for-sharing mask (>T0 or unknown tier under safe=1): render server-returned mask
    // if present, else frosted amber-dashed T0 MASK placeholder (zero raw bytes ever shown).
    p.save();
    p.setClipPath(clip);
    if (!cached.isNull()) {
      p.drawImage(rect, cached);
      p.fillRect(rect, QColor(24, 18, 28, 105));
    } else {
      p.fillRect(rect, QColor(36, 26, 38, 245));
      p.fillRect(rect, QBrush(QColor(246, 173, 120, 42), Qt::BDiagPattern));
    }
    p.restore();

    QPen mpen(color_inferred_rim(), rim_width, Qt::DashLine);
    mpen.setDashPattern({3.0, 2.0});
    p.setPen(mpen);
    p.setBrush(Qt::NoBrush);
    p.drawEllipse(rect);

    QFont mf = font();
    mf.setBold(true);
    mf.setPixelSize(std::max(7, static_cast<int>(rect.height() * (rect.width() >= 28 ? 0.24 : 0.38))));
    p.setFont(mf);
    p.setPen(QColor(255, 214, 168));
    p.drawText(rect, Qt::AlignCenter, rect.width() >= 28 ? "T0 MASK" : "T0");
  } else if (!cached.isNull()) {
    // Normal T0 or T1/T2 (when Safe Share is OFF): circular portrait disc.
    p.save();
    p.setClipPath(clip);
    p.drawImage(rect, cached);
    p.restore();

    QPen rpen(rim_color, rim_width, rim_style);
    if (rim_style == Qt::DashLine) rpen.setDashPattern({3.0, 2.0});
    p.setPen(rpen);
    p.setBrush(Qt::NoBrush);
    p.drawEllipse(rect);

    if (show_mini_badge && rect.width() >= 30.0 && !spec.tier.empty()) {
      const QString badge_txt = QString::fromStdString(spec.tier);
      QFont bf = font();
      bf.setBold(true);
      bf.setPixelSize(8);
      p.setFont(bf);
      const QRectF badge(rect.center().x() - 12.0, rect.bottom() - 9.0, 24.0, 11.0);
      p.setBrush(QColor(20, 16, 26, 232));
      p.setPen(QPen(rim_color, 1.0));
      p.drawRoundedRect(badge, 4.0, 4.0);
      p.setPen(color_panel_text());
      p.drawText(badge, Qt::AlignCenter, badge_txt);
    }
  } else {
    // Loading or no local/server image yet -> crisp monogram disc.
    p.setBrush(QColor(34, 28, 46, 242));
    p.setPen(QPen(rim_color, rim_width, rim_style));
    p.drawEllipse(rect);

    const std::string mono = character_monogram(ch ? ch->name : char_id, false);
    QFont mf = font();
    mf.setBold(true);
    mf.setPixelSize(std::max(8, static_cast<int>(rect.height() * 0.42)));
    p.setFont(mf);
    p.setPen(color_panel_text());
    p.drawText(rect, Qt::AlignCenter, QString::fromStdString(mono));
  }

  p.restore();
}

void AtlasMapWidget::paint_item(QPainter& p, const LaidOutItem& item) {
  p.save();
  if (item.dimmed && !item.selected && !item.hovered) {
    p.setOpacity(0.32);
  }

  const QPointF center = animated_item_pos(item);
  const QPointF delta = center - QPointF(item.sx, item.sy);
  const double r = item.marker_rect.w * 0.5;

  // #303: "Changed since…" subtle ring/glow on changed pins/clusters (static when Motion OFF).
  if (changed_since_enabled_ && change_highlights_.find_item(item)) {
    const double glow =
        animations_enabled_ ? (0.68 + 0.32 * ((selection_pulse_alpha_ - 0.55) / 0.45)) : 0.88;
    paint_pin_changed_glow(p, center, r, item.selected || item.hovered, glow);
    ++last_drawn_changed_pin_count_;
  }

  // L3: Selection / hover halo (animated 2400 ms InOutSine pulse when animations_enabled_).
  if (item.selected || item.hovered) {
    QColor halo = item.selected ? color_selected_halo() : QColor(255, 255, 255, 195);
    if (item.selected) {
      halo.setAlphaF(static_cast<float>(selection_pulse_alpha_));
    }
    p.setBrush(Qt::NoBrush);
    p.setPen(QPen(halo, item.selected ? 3.2 : 2.2));
    p.drawEllipse(center, r + 5.5, r + 5.5);
  }

  // Drop shadow for crisp separation on parchment & region art.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 128));
  p.drawEllipse(center + QPointF(1.5, 2.2), r + 1.2, r + 1.2);

  const QString rid_q = QString::fromStdString(item.id);
  const QRectF disc_rect(center.x() - (r - 1.5), center.y() - (r - 1.5), (r - 1.5) * 2.0,
                         (r - 1.5) * 2.0);

  if (item.is_cluster) {
    // Cluster badge: subtle dark medallion backdrop + solid gold core + cyan dashed outer ring.
    if (item.placement_confidence == PlacementConfidence::Inferred) {
      p.setBrush(QBrush(color_inferred_fill(), Qt::BDiagPattern));
      p.setPen(QPen(color_inferred_rim(), 2.2, Qt::DashLine));
      p.drawEllipse(center, r - 1.5, r - 1.5);
    } else {
      p.save();
      QPainterPath clip;
      clip.addEllipse(disc_rect);
      p.setClipPath(clip);
      p.fillRect(disc_rect, QColor(30, 22, 38, 245));
      if (layout_opts_.show_pin_medallions && !item.member_ids.empty()) {
        const QImage lead = medallion_cache_.value(QString::fromStdString(item.member_ids.front()));
        if (!lead.isNull()) {
          p.setOpacity(p.opacity() * 0.42);
          p.drawImage(disc_rect, lead);
          p.setOpacity(1.0);
        }
      }
      p.restore();
      p.setBrush(Qt::NoBrush);
      p.setPen(QPen(color_overseer_fill(), 2.5, Qt::SolidLine));
      p.drawEllipse(center, r - 1.5, r - 1.5);
    }

    if (item.coord_confidence == CoordConfidence::Drafted) {
      QPen dash_pen(color_draft_ring(), 2.0, Qt::DashLine);
      dash_pen.setDashPattern({4.0, 3.0});
      p.setPen(dash_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 2.8, r + 2.8);
    }

    QFont count_f = font();
    count_f.setBold(true);
    count_f.setPointSizeF(std::max(10.0, count_f.pointSizeF() + 0.5));
    p.setFont(count_f);
    p.setPen(color_overseer_fill());
    p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter,
               QString::number(item.member_ids.size()));
  } else {
    // L4: Individual pin with picked medallion + L3 confidence rim strictly above art!
    if (item.placement_confidence == PlacementConfidence::Inferred) {
      const QPainterPath diamond = diamond_path(center.x(), center.y(), r + 1.5);
      p.fillPath(diamond, QColor(36, 22, 26, 232));
      if (layout_opts_.show_pin_medallions && medallion_desat_cache_.contains(rid_q)) {
        p.save();
        p.setClipPath(diamond);
        p.setRenderHint(QPainter::SmoothPixmapTransform, true);
        p.setOpacity(p.opacity() * 0.65);
        p.drawImage(QRectF(center.x() - r - 1.5, center.y() - r - 1.5, (r + 1.5) * 2.0,
                           (r + 1.5) * 2.0),
                    medallion_desat_cache_[rid_q]);
        p.restore();
      }
      p.fillPath(diamond, QBrush(color_inferred_fill(), Qt::BDiagPattern));
      QPen inf_pen(color_inferred_rim(), 2.2, Qt::DashLine);
      inf_pen.setDashPattern({4.0, 3.0});
      p.setPen(inf_pen);
      p.setBrush(Qt::NoBrush);
      p.drawPath(diamond);

      QFont f = font();
      f.setBold(true);
      p.setFont(f);
      p.setPen(QColor(255, 242, 224));
      p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "~");
    } else if (item.placement_confidence == PlacementConfidence::Open) {
      p.setBrush(color_open_fill());
      p.setPen(QPen(QColor(235, 226, 255), 2.0, Qt::DotLine));
      p.drawEllipse(center, r - 1.0, r - 1.0);

      QFont f = font();
      f.setBold(true);
      p.setFont(f);
      p.setPen(QColor(24, 18, 36));
      p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "?");
    } else {
      // Overseer-decided placement: picked circular medallion inside solid antique-gold rim!
      const QImage med = layout_opts_.show_pin_medallions ? medallion_cache_.value(rid_q) : QImage();
      if (!med.isNull()) {
        p.save();
        QPainterPath clip;
        clip.addEllipse(disc_rect);
        p.setClipPath(clip);
        p.setRenderHint(QPainter::SmoothPixmapTransform, true);
        p.drawImage(disc_rect, med);
        p.restore();

        p.setBrush(Qt::NoBrush);
        p.setPen(QPen(color_overseer_rim(), 3.6, Qt::SolidLine));
        p.drawEllipse(disc_rect);
        p.setPen(QPen(color_overseer_fill(), 2.2, Qt::SolidLine));
        p.drawEllipse(disc_rect);
      } else {
        p.setBrush(color_overseer_fill());
        p.setPen(QPen(color_overseer_rim(), 2.0, Qt::SolidLine));
        p.drawEllipse(center, r - 1.5, r - 1.5);

        p.setBrush(QColor(255, 250, 236));
        p.setPen(Qt::NoPen);
        p.drawEllipse(center, 3.2, 3.2);
      }

      if (item.has_untyped_link) {
        const QRectF qpill(center.x() - r - 2.0, center.y() - r - 2.0, 14.0, 14.0);
        p.setBrush(color_open_fill());
        p.setPen(QPen(color_overseer_rim(), 1.2));
        p.drawEllipse(qpill);
        QFont qf = font();
        qf.setBold(true);
        qf.setPixelSize(9);
        p.setFont(qf);
        p.setPen(QColor(24, 18, 36));
        p.drawText(qpill, Qt::AlignCenter, "?");
      }
    }

    // L3 (always visible): Separate visual cue for coord_confidence == Drafted or Unknown.
    if (item.coord_confidence == CoordConfidence::Drafted) {
      QPen draft_pen(color_draft_ring(), 2.0, Qt::DashLine);
      draft_pen.setDashPattern({4.0, 3.0});
      p.setPen(draft_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 3.0, r + 3.0);
    } else if (item.coord_confidence == CoordConfidence::Unknown) {
      QPen unk_pen(QColor(210, 190, 255), 1.8, Qt::DotLine);
      p.setPen(unk_pen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(center, r + 3.0, r + 3.0);
    }

    // L4 (continued): Character avatar pips on bottom-right shoulder (1 at 1x, up to 3 +N at 2x-4x).
    if (layout_opts_.show_pin_portraits && !item.pip_character_ids.empty() &&
        !item.pip_footprint_rect.empty()) {
      const double pip_d = 18.0;
      const double pip_step = 12.0;
      const double base_x = item.pip_footprint_rect.x + delta.x();
      const double base_y = item.pip_footprint_rect.y + delta.y();
      for (std::size_t k = 0; k < item.pip_character_ids.size(); ++k) {
        const QRectF pr(base_x + static_cast<double>(k) * pip_step, base_y, pip_d, pip_d);
        paint_portrait_disc(p, pr, item.pip_character_ids[k], 1.5, /*show_mini_badge=*/false);
        ++last_drawn_pip_count_;
      }
      if (item.pip_overflow_count > 0) {
        const QRectF ov(base_x + static_cast<double>(item.pip_character_ids.size()) * pip_step,
                        base_y, pip_d, pip_d);
        p.setBrush(QColor(26, 20, 34, 242));
        p.setPen(QPen(color_overseer_fill(), 1.2));
        p.drawEllipse(ov);
        QFont of = font();
        of.setBold(true);
        of.setPixelSize(8);
        p.setFont(of);
        p.setPen(color_overseer_fill());
        p.drawText(ov, Qt::AlignCenter, QString("+%1").arg(item.pip_overflow_count));
      }
    }
  }

  // L5: Decluttered Pin Label Pill (zero overlaps with medallions, pips, or sibling labels).
  if (item.label_visible) {
    const QRectF lr(item.label_rect.x + delta.x(), item.label_rect.y + delta.y(),
                    item.label_rect.w, item.label_rect.h);
    const bool is_inferred = (item.placement_confidence == PlacementConfidence::Inferred);
    const bool is_open = (item.placement_confidence == PlacementConfidence::Open);
    const bool is_draft_coord = (item.coord_confidence == CoordConfidence::Drafted);

    QColor bg = QColor(22, 18, 28, 228);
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
      bg = QColor(42, 34, 52, 246);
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
  QString source_line;
  std::vector<CharacterLink> cast_links;
  PlacementConfidence pc = item.placement_confidence;
  CoordConfidence cc = item.coord_confidence;

  if (item.is_cluster) {
    QStringList names;
    for (const auto& mid : item.member_ids) {
      if (const MapPin* mp = model_.find_pin(mid)) {
        names << QString("• %1 [%2 / %3]")
                     .arg(QString::fromStdString(mp->title))
                     .arg(QString::fromStdString(placement_confidence_label(mp->placement_confidence)))
                     .arg(QString::fromStdString(coord_confidence_label(mp->coord_confidence)));
        for (const auto& c : mp->characters) {
          cast_links.push_back(c);
        }
      }
    }
    blurb = names.join("\n");
    source_line = "Click cluster to list members · Double-click to zoom in";
  } else if (const MapPin* pin = model_.find_pin(item.id)) {
    title = QString::fromStdString(pin->title);
    blurb = clean_display_blurb(pin->description);
    cast_links = pin->characters;
    pc = pin->placement_confidence;
    cc = pin->coord_confidence;
    if (!pin->source.empty()) {
      source_line = "Source: " + QString::fromStdString(pin->source);
    }
  } else {
    return;
  }

  // Deduplicate cast_links by id while preserving order.
  std::vector<CharacterLink> unique_cast;
  std::set<std::string> seen_ids;
  for (const auto& c : cast_links) {
    if (seen_ids.insert(c.id).second) unique_cast.push_back(c);
  }

  const int card_w = std::min(364, std::max(260, width() - 28));
  const int inner_w = card_w - 24;

  QFont title_f = font();
  title_f.setBold(true);
  title_f.setPointSizeF(std::max(10.0, title_f.pointSizeF() + 0.6));
  QFont body_f = font();
  body_f.setPointSizeF(std::max(8.5, body_f.pointSizeF() - 0.4));
  QFont meta_f = font();
  meta_f.setPointSizeF(std::max(7.8, meta_f.pointSizeF() - 1.1));

  const QFontMetrics title_fm(title_f);
  const QFontMetrics body_fm(body_f);
  const QFontMetrics meta_fm(meta_f);

  const int title_h = title_fm.boundingRect(0, 0, inner_w, 60, Qt::TextWordWrap, title).height();
  const int chips_h = 20;
  const int portrait_strip_h = unique_cast.empty() ? 0 : 78;
  const int blurb_h =
      blurb.isEmpty() ? 0
                      : std::min(144, body_fm.boundingRect(0, 0, inner_w, 240, Qt::TextWordWrap, blurb).height());
  QString change_hdr;
  QString change_subj;
  int change_box_h = 0;
  if (changed_since_enabled_) {
    if (const ChangeHighlightInfo* chi = change_highlights_.find_item(item)) {
      change_hdr = QString::fromStdString(format_change_hover_header(*chi));
      change_subj = QString::fromStdString(format_change_hover_subject(*chi, 110));
      last_hover_change_text_ = change_hdr + "\n" + change_subj;
      const int ch_hdr_h =
          meta_fm.boundingRect(0, 0, inner_w - 14, 32, Qt::TextWordWrap, change_hdr).height();
      const int ch_subj_h =
          meta_fm.boundingRect(0, 0, inner_w - 14, 54, Qt::TextWordWrap, change_subj).height();
      change_box_h = 8 + ch_hdr_h + 2 + ch_subj_h + 6;
    }
  }
  const int src_h =
      source_line.isEmpty()
          ? 0
          : std::min(40, meta_fm.boundingRect(0, 0, inner_w, 80, Qt::TextWordWrap, source_line).height()) + 6;

  const int card_h = 12 + title_h + 6 + chips_h +
                     (portrait_strip_h > 0 ? portrait_strip_h + 8 : 0) +
                     (change_box_h > 0 ? change_box_h + 8 : 0) +
                     (blurb_h > 0 ? blurb_h + 8 : 0) + src_h + 10;

  const QPointF center = animated_item_pos(item);
  int x = static_cast<int>(std::llround(center.x() + item.marker_rect.w * 0.5 + 16.0));
  int y = static_cast<int>(std::llround(center.y() - card_h * 0.35));
  if (x + card_w > width() - 12) {
    x = static_cast<int>(std::llround(center.x() - item.marker_rect.w * 0.5 - 16.0)) - card_w;
  }
  x = std::clamp(x, 12, std::max(12, width() - card_w - 12));
  y = std::clamp(y, 12, std::max(12, height() - card_h - 12));

  // U0 §2: 120 ms OutCubic opacity 0->1 and Y +4->0 px rise.
  const double prog = animations_enabled_ ? std::clamp(hover_anim_progress_, 0.0, 1.0) : 1.0;
  const int y_rise = static_cast<int>(std::llround((1.0 - prog) * 4.0));
  const QRect card(x, y + y_rise, card_w, card_h);
  hover_card_visible_ = true;
  hover_card_rect_ = card;

  p.save();
  p.setOpacity(std::max(0.05, prog));

  // Drop shadow.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 145));
  p.drawRoundedRect(card.translated(3, 5), 9, 9);

  const bool inferred = (pc == PlacementConfidence::Inferred);
  p.setBrush(color_panel_bg());
  QPen rim(inferred ? color_inferred_rim() : color_overseer_fill(), 1.6,
           inferred ? Qt::DashLine : Qt::SolidLine);
  p.setPen(rim);
  p.drawRoundedRect(card, 9, 9);

  int cy = card.top() + 10;
  p.setFont(title_f);
  p.setPen(color_panel_text());
  p.drawText(QRect(card.left() + 12, cy, inner_w, title_h + 4), Qt::TextWordWrap, title);
  cy += title_h + 6;

  // Split Placement & Coords confidence pill badges (Roadmap Rule 3).
  auto draw_chip = [&](int cx, const QString& txt, const QColor& col, Qt::PenStyle ps) -> int {
    p.setFont(meta_f);
    const int w = meta_fm.horizontalAdvance(txt) + 14;
    const QRectF r(cx, cy, w, 18);
    p.setBrush(QColor(col.red(), col.green(), col.blue(), 32));
    QPen cp(col, 1.1, ps);
    if (ps == Qt::DashLine) cp.setDashPattern({3.0, 2.0});
    p.setPen(cp);
    p.drawRoundedRect(r, 4.0, 4.0);
    p.setPen(col);
    p.drawText(r, Qt::AlignCenter, txt);
    return w;
  };

  const QString p_txt = "Placement: " + QString::fromStdString(placement_confidence_label(pc));
  const QColor p_col = (pc == PlacementConfidence::Inferred)
                           ? color_inferred_rim()
                           : (pc == PlacementConfidence::Open ? color_open_fill()
                                                              : color_overseer_fill());
  const Qt::PenStyle p_st = (pc == PlacementConfidence::Overseer) ? Qt::SolidLine : Qt::DashLine;
  const int pw_chip = draw_chip(card.left() + 12, p_txt, p_col, p_st);

  const QString c_txt = "Coords: " + QString::fromStdString(coord_confidence_label(cc));
  const QColor c_col = (cc == CoordConfidence::Drafted)
                           ? color_draft_ring()
                           : (cc == CoordConfidence::Unknown ? color_open_fill()
                                                             : color_overseer_fill());
  const Qt::PenStyle c_st = (cc == CoordConfidence::OverseerReviewed) ? Qt::SolidLine : Qt::DashLine;
  draw_chip(card.left() + 18 + pw_chip, c_txt, c_col, c_st);
  cy += chips_h + 6;

  // U4 Portrait Strip: up to 4 36x36 px linked cast portraits (+N overflow).
  if (!unique_cast.empty()) {
    p.setFont(meta_f);
    p.setPen(color_panel_muted());
    p.drawText(card.left() + 12, cy + 10, QString("LINKED CAST (%1)").arg(unique_cast.size()));
    cy += 15;

    const int max_show = 4;
    const int shown = std::min(max_show, static_cast<int>(unique_cast.size()));
    const int overflow = static_cast<int>(unique_cast.size()) - shown;
    const int slot_count = shown + (overflow > 0 ? 1 : 0);
    const int col_w = inner_w / std::max(1, slot_count);

    for (int i = 0; i < shown; ++i) {
      const auto& link = unique_cast[static_cast<std::size_t>(i)];
      const MapCharacterInfo* ch = model_.find_character(link.id);
      const int sx = card.left() + 12 + i * col_w;
      const QRectF disc(sx + (col_w - 36) / 2, cy, 36.0, 36.0);
      paint_portrait_disc(p, disc, link.id, 1.8, /*show_mini_badge=*/true);

      p.setFont(meta_f);
      p.setPen(color_panel_text());
      const QString cname =
          ch && !ch->name.empty() ? QString::fromStdString(ch->name) : QString::fromStdString(link.id);
      const QString short_name = meta_fm.elidedText(cname, Qt::ElideRight, col_w - 4);
      p.drawText(QRect(sx, cy + 39, col_w, 13), Qt::AlignCenter, short_name);

      p.setPen(link.role.empty() ? color_open_fill() : color_panel_muted());
      const QString role_txt = link.role.empty() ? QString("?") : QString::fromStdString(link.role);
      p.drawText(QRect(sx, cy + 52, col_w, 14), Qt::AlignCenter,
                 meta_fm.elidedText(role_txt, Qt::ElideRight, col_w - 4));
    }

    if (overflow > 0) {
      const int sx = card.left() + 12 + shown * col_w;
      const QRectF ov(sx + (col_w - 32) / 2, cy + 2, 32.0, 32.0);
      p.setBrush(QColor(34, 28, 46, 235));
      p.setPen(QPen(color_overseer_fill(), 1.4));
      p.drawEllipse(ov);
      p.setFont(body_f);
      p.setPen(color_overseer_fill());
      p.drawText(ov, Qt::AlignCenter, QString("+%1").arg(overflow));
    }
    cy += portrait_strip_h - 15 + 8;
  }

  if (change_box_h > 0) {
    const QRect cbox(card.left() + 12, cy, inner_w, change_box_h);
    p.setBrush(QColor(22, 46, 38, 224));
    p.setPen(QPen(color_changed_ring(), 1.1));
    p.drawRoundedRect(cbox, 5.0, 5.0);
    QFont ch_hdr_f = meta_f;
    ch_hdr_f.setBold(true);
    p.setFont(ch_hdr_f);
    p.setPen(color_changed_ring());
    const int ch_hdr_h =
        meta_fm.boundingRect(0, 0, inner_w - 14, 32, Qt::TextWordWrap, change_hdr).height();
    p.drawText(QRect(cbox.left() + 7, cbox.top() + 4, inner_w - 14, ch_hdr_h + 2),
               Qt::TextWordWrap, change_hdr);
    p.setFont(meta_f);
    p.setPen(color_panel_text());
    p.drawText(QRect(cbox.left() + 7, cbox.top() + 4 + ch_hdr_h + 2, inner_w - 14,
                     change_box_h - ch_hdr_h - 8),
               Qt::TextWordWrap, change_subj);
    cy += change_box_h + 8;
  }

  if (blurb_h > 0) {
    p.setFont(body_f);
    p.setPen(color_panel_text());
    p.drawText(QRect(card.left() + 12, cy, inner_w, blurb_h + 4), Qt::TextWordWrap, blurb);
    cy += blurb_h + 8;
  }

  if (src_h > 0) {
    p.setFont(meta_f);
    p.setPen(color_panel_muted());
    p.drawText(QRect(card.left() + 12, cy, inner_w, src_h), Qt::TextWordWrap, source_line);
  }
  p.restore();
}

void AtlasMapWidget::paint_building_hover_card(QPainter& p, const LaidOutBuilding& bldg) {
  const bool is_inferred = (bldg.placement_confidence == PlacementConfidence::Inferred);
  const bool is_open = (bldg.placement_confidence == PlacementConfidence::Open);
  QString title = QString::fromStdString(bldg.title);
  if (is_inferred) title = "~ " + title;
  else if (is_open) title = "? " + title;

  const QString kind_label = QString::fromStdString(building_kind_label(bldg.kind));
  const QString subtitle =
      QString("%1 · %2").arg(kind_label, QString::fromStdString(bldg.region_title));
  const QString key = building_cache_key(bldg.region_id, bldg.building_id);
  const bool has_sprite = bldg.sprite_allowed && building_sprite_cache_.contains(key);
  const QString action_hint =
      has_sprite
          ? QString("Sprite linked · Click to open in 3D Building Viewer ↗")
          : QString("Type icon (%1) · Click to open in 3D Building Viewer ↗")
                .arg(bldg.kind == BuildingKind::Unknown
                         ? QString("?")
                         : QString::fromStdString(building_kind_id(bldg.kind)));
  const QString source_line =
      bldg.source.empty() ? QString() : ("Source: " + QString::fromStdString(bldg.source));

  const int card_w = std::min(340, std::max(248, width() - 28));
  const int inner_w = card_w - 24;

  QFont title_f = font();
  title_f.setBold(true);
  title_f.setPointSizeF(std::max(10.0, title_f.pointSizeF() + 0.4));
  QFont sub_f = font();
  sub_f.setPointSizeF(std::max(8.2, sub_f.pointSizeF() - 0.6));
  QFont meta_f = font();
  meta_f.setPointSizeF(std::max(7.8, meta_f.pointSizeF() - 1.1));

  const QFontMetrics title_fm(title_f);
  const QFontMetrics sub_fm(sub_f);
  const QFontMetrics meta_fm(meta_f);

  const int title_h = title_fm.boundingRect(0, 0, inner_w, 48, Qt::TextWordWrap, title).height();
  const int sub_h = sub_fm.boundingRect(0, 0, inner_w, 32, Qt::TextWordWrap, subtitle).height();
  const int chips_h = 20;
  const int hint_h =
      meta_fm.boundingRect(0, 0, inner_w, 44, Qt::TextWordWrap, action_hint).height() + 2;
  QString change_hdr;
  QString change_subj;
  int change_box_h = 0;
  if (changed_since_enabled_) {
    if (const ChangeHighlightInfo* chi =
            change_highlights_.find_building(bldg.region_id, bldg.building_id)) {
      change_hdr = QString::fromStdString(format_change_hover_header(*chi));
      change_subj = QString::fromStdString(format_change_hover_subject(*chi, 110));
      last_hover_change_text_ = change_hdr + "\n" + change_subj;
      const int ch_hdr_h =
          meta_fm.boundingRect(0, 0, inner_w - 14, 32, Qt::TextWordWrap, change_hdr).height();
      const int ch_subj_h =
          meta_fm.boundingRect(0, 0, inner_w - 14, 54, Qt::TextWordWrap, change_subj).height();
      change_box_h = 8 + ch_hdr_h + 2 + ch_subj_h + 6;
    }
  }
  const int src_h =
      source_line.isEmpty()
          ? 0
          : std::min(84, meta_fm.boundingRect(0, 0, inner_w, 120, Qt::TextWordWrap, source_line).height()) +
                6;

  const int card_h = 10 + title_h + 2 + sub_h + 6 + chips_h +
                     (change_box_h > 0 ? change_box_h + 6 : 0) + 6 + hint_h + src_h + 10;

  int x = static_cast<int>(std::llround(bldg.sx + bldg.rect.w * 0.5 + 14.0));
  int y = static_cast<int>(std::llround(bldg.sy - card_h * 0.40));
  if (x + card_w > width() - 12) {
    x = static_cast<int>(std::llround(bldg.sx - bldg.rect.w * 0.5 - 14.0)) - card_w;
  }
  x = std::clamp(x, 12, std::max(12, width() - card_w - 12));
  y = std::clamp(y, 12, std::max(12, height() - card_h - 12));

  const double prog = animations_enabled_ ? std::clamp(hover_anim_progress_, 0.0, 1.0) : 1.0;
  const int y_rise = static_cast<int>(std::llround((1.0 - prog) * 4.0));
  const QRect card(x, y + y_rise, card_w, card_h);
  hover_card_visible_ = true;
  hover_card_rect_ = card;

  p.save();
  p.setOpacity(std::max(0.05, prog));

  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 145));
  p.drawRoundedRect(card.translated(3, 5), 9, 9);

  const bool drafted = (bldg.coord_confidence == CoordConfidence::Drafted);
  QColor rim_col = color_overseer_fill();
  Qt::PenStyle rim_style = Qt::SolidLine;
  if (is_inferred) {
    rim_col = color_inferred_rim();
    rim_style = Qt::DashLine;
  } else if (drafted) {
    rim_col = color_draft_ring();
    rim_style = Qt::DashLine;
  }
  p.setBrush(color_panel_bg());
  QPen rim(rim_col, 1.5, rim_style);
  if (rim_style == Qt::DashLine) rim.setDashPattern({4.0, 3.0});
  p.setPen(rim);
  p.drawRoundedRect(card, 9, 9);

  int cy = card.top() + 10;
  p.setFont(title_f);
  p.setPen(color_panel_text());
  p.drawText(QRect(card.left() + 12, cy, inner_w, title_h + 4), Qt::TextWordWrap, title);
  cy += title_h + 2;

  p.setFont(sub_f);
  p.setPen(color_overseer_fill());
  p.drawText(QRect(card.left() + 12, cy, inner_w, sub_h + 2), Qt::TextWordWrap, subtitle);
  cy += sub_h + 6;

  auto draw_chip = [&](int cx, const QString& txt, const QColor& col, Qt::PenStyle ps) -> int {
    p.setFont(meta_f);
    const int w = meta_fm.horizontalAdvance(txt) + 14;
    const QRectF r(cx, cy, w, 18);
    p.setBrush(QColor(col.red(), col.green(), col.blue(), 32));
    QPen cp(col, 1.1, ps);
    if (ps == Qt::DashLine) cp.setDashPattern({3.0, 2.0});
    p.setPen(cp);
    p.drawRoundedRect(r, 4.0, 4.0);
    p.setPen(col);
    p.drawText(r, Qt::AlignCenter, txt);
    return w;
  };

  const QString p_txt =
      "Placement: " + QString::fromStdString(placement_confidence_label(bldg.placement_confidence));
  const QColor p_col = is_inferred ? color_inferred_rim()
                                   : (is_open ? color_open_fill() : color_overseer_fill());
  const Qt::PenStyle p_st =
      (bldg.placement_confidence == PlacementConfidence::Overseer) ? Qt::SolidLine : Qt::DashLine;
  const int pw_chip = draw_chip(card.left() + 12, p_txt, p_col, p_st);

  const QString c_txt =
      "Coords: " + QString::fromStdString(coord_confidence_label(bldg.coord_confidence));
  const QColor c_col = drafted ? color_draft_ring()
                               : (bldg.coord_confidence == CoordConfidence::Unknown
                                      ? color_open_fill()
                                      : color_overseer_fill());
  const Qt::PenStyle c_st = (bldg.coord_confidence == CoordConfidence::OverseerReviewed)
                                ? Qt::SolidLine
                                : Qt::DashLine;
  draw_chip(card.left() + 18 + pw_chip, c_txt, c_col, c_st);
  cy += chips_h + 6;

  if (change_box_h > 0) {
    const QRect cbox(card.left() + 12, cy, inner_w, change_box_h);
    p.setBrush(QColor(22, 46, 38, 224));
    p.setPen(QPen(color_changed_ring(), 1.1));
    p.drawRoundedRect(cbox, 5.0, 5.0);
    QFont ch_hdr_f = meta_f;
    ch_hdr_f.setBold(true);
    p.setFont(ch_hdr_f);
    p.setPen(color_changed_ring());
    const int ch_hdr_h =
        meta_fm.boundingRect(0, 0, inner_w - 14, 32, Qt::TextWordWrap, change_hdr).height();
    p.drawText(QRect(cbox.left() + 7, cbox.top() + 4, inner_w - 14, ch_hdr_h + 2),
               Qt::TextWordWrap, change_hdr);
    p.setFont(meta_f);
    p.setPen(color_panel_text());
    p.drawText(QRect(cbox.left() + 7, cbox.top() + 4 + ch_hdr_h + 2, inner_w - 14,
                     change_box_h - ch_hdr_h - 8),
               Qt::TextWordWrap, change_subj);
    cy += change_box_h + 6;
  }

  p.setFont(meta_f);
  p.setPen(QColor(227, 198, 128));
  p.drawText(QRect(card.left() + 12, cy, inner_w, hint_h + 2), Qt::TextWordWrap, action_hint);
  cy += hint_h + 4;

  if (src_h > 0) {
    p.setPen(color_panel_muted());
    p.drawText(QRect(card.left() + 12, cy, inner_w, src_h), Qt::TextWordWrap, source_line);
  }
  p.restore();
}

void AtlasMapWidget::paint_legend(QPainter& p) {
  if (width() < 360 || height() < 240) return;

  const bool show_changed_row = changed_since_enabled_ && !change_highlights_.empty();
  const int leg_w = show_changed_row ? 276 : 252;
  const int leg_h = show_changed_row ? 146 : 124;
  const QRect box(12, height() - leg_h - 12, leg_w, leg_h);

  p.save();
  p.setBrush(QColor(22, 18, 28, 218));
  p.setPen(QPen(QColor(227, 184, 87, 100), 1.0));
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
  p.drawText(x_text, y + 4, "Inferred placement (55% desat)");
  y += step;

  // Row 4: Open / untyped "?"
  p.setBrush(color_open_fill());
  p.setPen(QPen(QColor(235, 226, 255), 1.4, Qt::DotLine));
  p.drawEllipse(QPointF(x_icon, y), 6.5, 6.5);
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Open / untyped (?)");
  y += step;

  // Row 5: Deep-zoom building type icons & sprites (readable at 1.8x+)
  const QRectF bldg_box(x_icon - 7.5, y - 7.5, 15.0, 15.0);
  p.setBrush(QColor(22, 18, 28, 224));
  QPen bldg_pen(color_draft_ring(), 1.3, Qt::DashLine);
  bldg_pen.setDashPattern({3.0, 2.0});
  p.setPen(bldg_pen);
  p.drawRoundedRect(bldg_box, 3.0, 3.0);
  paint_building_kind_icon(p, bldg_box, BuildingKind::Academy, color_overseer_fill(),
                           QColor(227, 184, 87, 45), font());
  p.setPen(color_panel_text());
  p.drawText(x_text, y + 4, "Building icon / sprite (1.8x+)");

  if (show_changed_row) {
    y += step;
    p.setBrush(QColor(72, 224, 168, 42));
    p.setPen(QPen(color_changed_ring(), 1.8, Qt::SolidLine));
    p.drawEllipse(QPointF(x_icon, y), 7.0, 7.0);
    p.setPen(color_changed_ring());
    const QFontMetrics lfm(f);
    const QString ch_lbl = QString::fromStdString(format_change_legend_label(change_highlights_));
    p.drawText(x_text, y + 4, lfm.elidedText(ch_lbl, Qt::ElideRight, leg_w - 42));
  }

  p.restore();
}

// ---------------------------------------------------------------------------
// Thread-safe off-UI-thread poster export snapshot & renderer (#297)
// ---------------------------------------------------------------------------

AtlasMapWidget::ExportSnapshot AtlasMapWidget::capture_export_snapshot() const {
  ExportSnapshot snap;
  snap.model = model_;
  snap.plate_image = plate_image_;
  snap.plate_valid = plate_valid();
  snap.plate_sha256 = plate_validation_.actual_sha256.empty() ? model_.plate.sha256
                                                             : plate_validation_.actual_sha256;
  snap.layout_opts = layout_opts_;
  // Posters are static exports: never freeze transient hover highlight into the frame.
  snap.layout_opts.hovered_item_id.clear();
  snap.building_uv_overrides = building_uv_overrides_;
  snap.safe_share = safe_share_;
  snap.region_art_enabled = region_art_enabled_;
  snap.region_art_opacity = region_art_opacity_;
  snap.buildings_enabled = buildings_enabled_;
  snap.changed_since_enabled = changed_since_enabled_;
  snap.change_highlights = change_highlights_;
  snap.nudge_mode = nudge_mode_;
  snap.selected_building_region_id = selected_building_region_id_;
  snap.selected_building_id = selected_building_id_;
  snap.base_font = font();

  snap.medallion_cache = medallion_cache_;
  snap.medallion_desat_cache = medallion_desat_cache_;
  snap.region_vignette_cache = region_vignette_cache_;
  snap.region_vignette_desat = region_vignette_desat_;
  snap.building_sprite_cache = building_sprite_cache_;
  snap.building_sprite_desat = building_sprite_desat_;

  // Rule 7 Safe Share hard boundary: when safe_share_ is ON, NEVER copy unmasked safe=0
  // portrait pixels for any character that is not provably T0!
  auto copy_char_portrait = [&](const std::string& cid) {
    const QString cid_q = QString::fromStdString(cid);
    if (snap.portrait_cache.contains(cid_q)) return;
    const MapCharacterInfo* ch = model_.find_character(cid);
    const CharacterPortraitSpec empty_spec{};
    const CharacterPortraitSpec& spec = ch ? ch->portrait : empty_spec;
    const PortraitDisplayState state = classify_portrait_state(spec, safe_share_);
    if (state == PortraitDisplayState::Missing) return;

    if (safe_share_) {
      const QImage safe_img = portrait_cache_.value(portrait_cache_key(cid, true));
      if (!safe_img.isNull()) {
        snap.portrait_cache.insert(cid_q, safe_img);
      } else if (state == PortraitDisplayState::NormalT0) {
        const QImage t0_img = portrait_cache_.value(portrait_cache_key(cid, false));
        if (!t0_img.isNull()) snap.portrait_cache.insert(cid_q, t0_img);
      }
      // SafeMasked with no cached server mask -> leave empty so renderer draws frosted T0 MASK.
    } else {
      const QImage img = portrait_cache_.value(portrait_cache_key(cid, false));
      if (!img.isNull()) snap.portrait_cache.insert(cid_q, img);
    }
  };

  for (const auto& [cid, _] : model_.characters) {
    copy_char_portrait(cid);
  }
  for (const auto& pin : model_.pins) {
    for (const auto& link : pin.characters) {
      std::string low = link.id;
      std::transform(low.begin(), low.end(), low.begin(),
                     [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
      if (!low.empty()) copy_char_portrait(low);
    }
  }
  return snap;
}

void AtlasMapWidget::render_export_snapshot(
    QPainter& p,
    const ExportSnapshot& snap,
    const MapView& logical_view,
    const QRectF& logical_viewport,
    double scale,
    const TileOverlayProvider& plate_painter,
    bool include_legend,
    const std::function<void(int percent, const QString& stage)>& progress_cb,
    const std::atomic<bool>* cancel_flag) {
  auto cancelled = [&]() { return cancel_flag && cancel_flag->load(); };
  auto report = [&](int pct, const QString& stage) {
    if (progress_cb) progress_cb(pct, stage);
  };

  if (!snap.plate_valid || snap.plate_image.isNull() || scale <= 0.0) return;

  const int pw = snap.plate_image.width();
  const int ph = snap.plate_image.height();
  const double lw = logical_viewport.width();
  const double lh = logical_viewport.height();

  p.save();
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  p.scale(scale, scale);

  // L1: Base plate (via AtlasPlatePyramid at full output pixel resolution when provided).
  report(10, QStringLiteral("Drawing world map plate…"));
  if (cancelled()) {
    p.restore();
    return;
  }
  const QRectF plate_rect(logical_view.pan_x, logical_view.pan_y,
                          static_cast<double>(pw) * logical_view.zoom,
                          static_cast<double>(ph) * logical_view.zoom);
  if (plate_painter) {
    plate_painter(p, logical_view,
                  QRect(0, 0, static_cast<int>(std::llround(lw)),
                        static_cast<int>(std::llround(lh))),
                  pw, ph);
  } else {
    p.drawImage(plate_rect, snap.plate_image);
  }
  p.setPen(QPen(QColor(227, 184, 87, 130), 1.5));
  p.setBrush(Qt::NoBrush);
  p.drawRect(plate_rect);

  // L2: Feathered Region Art Vignette Layer (strictly beneath L2.5 buildings & L3/L4/L5 pins).
  report(30, QStringLiteral("Drawing region art vignettes…"));
  if (cancelled()) {
    p.restore();
    return;
  }
  if (snap.region_art_enabled && snap.region_art_opacity > 0.005) {
    p.save();
    p.setClipRect(plate_rect);
    for (const auto& pin : snap.model.pins) {
      if (!zoom_band_visible(pin.zoom_band, logical_view.zoom)) continue;
      if (snap.layout_opts.undecided_only && !pin.is_undecided()) continue;
      const RegionArtStyle st = compute_region_art_style(
          pin.placement_confidence, pin.coord_confidence, logical_view.zoom,
          snap.region_art_opacity, snap.nudge_mode);
      if (!st.allowed || st.effective_opacity <= 0.01) continue;

      const QString rid = QString::fromStdString(pin.id);
      const QImage& vig = (st.desaturation > 0.0 && snap.region_vignette_desat.contains(rid))
                              ? snap.region_vignette_desat[rid]
                              : snap.region_vignette_cache.value(rid);
      if (vig.isNull()) continue;

      double u = pin.u;
      double v = pin.v;
      if (auto it = snap.layout_opts.uv_overrides.find(pin.id);
          it != snap.layout_opts.uv_overrides.end()) {
        u = it->second.x;
        v = it->second.y;
      }
      const Point2D sc = uv_to_screen(logical_view, u, v, pw, ph);
      const double rad = std::clamp(st.radius_plate_px * logical_view.zoom, 34.0, 210.0);
      const QRectF target(sc.x - rad, sc.y - rad, rad * 2.0, rad * 2.0);
      if (!target.intersects(logical_viewport)) continue;

      p.setOpacity(st.effective_opacity);
      p.drawImage(target, vig);
    }
    p.restore();
  }

  // L2.5: Deep-zoom building layer (above region art, below pins).
  report(50, QStringLiteral("Drawing deep-zoom buildings…"));
  if (cancelled()) {
    p.restore();
    return;
  }
  if (snap.buildings_enabled) {
    BuildingLayoutOptions b_opts;
    b_opts.enabled = true;
    b_opts.nudge_mode = snap.nudge_mode;
    b_opts.undecided_only = snap.layout_opts.undecided_only;
    b_opts.search_query = snap.layout_opts.search_query;
    b_opts.selected_region_id = snap.selected_building_region_id;
    b_opts.selected_building_id = snap.selected_building_id;
    b_opts.uv_overrides = snap.building_uv_overrides;
    const auto laid_buildings =
        layout_buildings(snap.model.pins, logical_view, lw, lh, pw, ph, b_opts);

    if (!laid_buildings.empty()) {
      p.save();
      p.setClipRect(plate_rect);
      for (const auto& b : laid_buildings) {
        const double eff_alpha = b.opacity * ((b.dimmed && !b.selected) ? 0.28 : 1.0);
        if (eff_alpha <= 0.01) continue;

        p.save();
        p.setOpacity(eff_alpha);
        const double bscale = b.selected ? 1.08 : 1.0;
        const double s = b.rect.w * bscale;
        const QRectF box(b.sx - s * 0.5, b.sy - s * 0.5, s, s);

        const bool is_inferred = (b.placement_confidence == PlacementConfidence::Inferred);
        const bool is_open = (b.placement_confidence == PlacementConfidence::Open);
        const bool is_drafted = (b.coord_confidence == CoordConfidence::Drafted);

        QColor frame_col = color_overseer_fill();
        Qt::PenStyle frame_style = Qt::SolidLine;
        if (is_inferred) {
          frame_col = color_inferred_rim();
          frame_style = Qt::DashLine;
        } else if (is_open) {
          frame_col = color_open_fill();
          frame_style = Qt::DotLine;
        } else if (is_drafted) {
          frame_col = color_draft_ring();
          frame_style = Qt::DashLine;
        }

        if (snap.changed_since_enabled &&
            snap.change_highlights.find_building(b.region_id, b.building_id)) {
          paint_building_changed_glow(p, box, b.selected, 0.88);
        }

        if (b.selected) {
          p.setBrush(Qt::NoBrush);
          p.setPen(QPen(color_selected_halo(), 2.4));
          p.drawRoundedRect(box.adjusted(-3.5, -3.5, 3.5, 3.5), 7.5, 7.5);
        }

        const QString key = building_cache_key(b.region_id, b.building_id);
        QImage sprite;
        if (b.sprite_allowed) {
          if (b.desaturation > 0.0 && snap.building_sprite_desat.contains(key)) {
            sprite = snap.building_sprite_desat[key];
          } else {
            sprite = snap.building_sprite_cache.value(key);
          }
        }

        if (!sprite.isNull()) {
          p.setPen(Qt::NoPen);
          p.setBrush(QColor(0, 0, 0, 115));
          p.drawEllipse(QRectF(box.left() + s * 0.14, box.bottom() - s * 0.24, s * 0.72, s * 0.26));

          QPen base_pen(frame_col, b.selected ? 2.2 : 1.8, frame_style);
          if (frame_style == Qt::DashLine) base_pen.setDashPattern({4.0, 3.0});
          p.setPen(base_pen);
          p.setBrush(QColor(22, 18, 28, 95));
          p.drawRoundedRect(box.adjusted(1.0, 1.0, -1.0, -1.0), 6.0, 6.0);

          const QRectF inner = box.adjusted(3.0, 3.0, -3.0, -3.0);
          const double aspect = static_cast<double>(sprite.width()) /
                                std::max(1.0, static_cast<double>(sprite.height()));
          QRectF dst = inner;
          if (aspect > 1.0) {
            const double h = inner.width() / aspect;
            dst = QRectF(inner.left(), inner.center().y() - h * 0.5, inner.width(), h);
          } else if (aspect < 1.0) {
            const double w = inner.height() * aspect;
            dst = QRectF(inner.center().x() - w * 0.5, inner.top(), w, inner.height());
          }
          p.drawImage(dst, sprite);
        } else {
          p.setPen(Qt::NoPen);
          p.setBrush(QColor(0, 0, 0, 130));
          p.drawRoundedRect(box.translated(1.2, 1.8), 6.0, 6.0);
          p.setBrush(b.selected ? QColor(36, 28, 48, 236) : QColor(22, 18, 28, 214));
          p.drawRoundedRect(box, 6.0, 6.0);

          if (is_inferred) {
            p.setBrush(QBrush(color_inferred_fill(), Qt::BDiagPattern));
            p.setPen(Qt::NoPen);
            p.drawRoundedRect(box.adjusted(2.0, 2.0, -2.0, -2.0), 4.5, 4.5);
          }

          QPen border_pen(frame_col, b.selected ? 2.2 : 1.7, frame_style);
          if (frame_style == Qt::DashLine) border_pen.setDashPattern({4.0, 3.0});
          p.setPen(border_pen);
          p.setBrush(Qt::NoBrush);
          p.drawRoundedRect(box, 6.0, 6.0);

          const BuildingKind draw_kind = is_open ? BuildingKind::Unknown : b.kind;
          QColor glyph_stroke = color_overseer_fill();
          if (is_open || draw_kind == BuildingKind::Unknown) {
            glyph_stroke = color_open_fill();
          } else if (is_inferred) {
            glyph_stroke = QColor(220, 198, 180);
          }
          const QColor glyph_fill(glyph_stroke.red(), glyph_stroke.green(), glyph_stroke.blue(),
                                  is_inferred ? 24 : 42);
          paint_building_kind_icon(p, box, draw_kind, glyph_stroke, glyph_fill, snap.base_font);
        }

        if (is_inferred) {
          const QRectF badge(box.right() - 10.0, box.top() - 4.0, 13.0, 13.0);
          p.setBrush(QColor(34, 20, 24, 240));
          p.setPen(QPen(color_inferred_rim(), 1.1));
          p.drawEllipse(badge);
          QFont bf = snap.base_font;
          bf.setBold(true);
          bf.setPixelSize(9);
          p.setFont(bf);
          p.setPen(QColor(255, 228, 204));
          p.drawText(badge, Qt::AlignCenter, "~");
        }

        if (b.selected) {
          QFont cf = snap.base_font;
          cf.setBold(true);
          cf.setPixelSize(10);
          const QFontMetrics cfm(cf);
          const QString cap = QString::fromStdString(b.title);
          const int cw = std::min(168, cfm.horizontalAdvance(cap) + 12);
          const QRectF cap_rect(b.sx - cw * 0.5, box.bottom() + 4.0, cw, 16.0);
          p.setBrush(QColor(28, 22, 38, 236));
          p.setPen(QPen(color_selected_halo(), 1.2));
          p.drawRoundedRect(cap_rect, 4.0, 4.0);
          p.setFont(cf);
          p.setPen(color_panel_text());
          p.drawText(cap_rect.adjusted(4, 0, -4, 0), Qt::AlignCenter,
                     cfm.elidedText(cap, Qt::ElideRight, cw - 8));
        }

        p.restore();
      }
      p.restore();
    }
  }

  // L3 + L4 + L5: Pins, medallions, Safe-Share-filtered portrait pips & decluttered labels.
  report(72, QStringLiteral("Drawing pins, portraits & labels…"));
  if (cancelled()) {
    p.restore();
    return;
  }
  const auto laid_items =
      layout_pins(snap.model.pins, logical_view, lw, lh, pw, ph, snap.layout_opts);

  auto draw_export_portrait = [&](const QRectF& rect, const std::string& char_id,
                                  double rim_width) {
    const MapCharacterInfo* ch = snap.model.find_character(char_id);
    const CharacterPortraitSpec empty_spec{};
    const CharacterPortraitSpec& spec = ch ? ch->portrait : empty_spec;
    const PortraitDisplayState state = classify_portrait_state(spec, snap.safe_share);
    const QImage cached = snap.portrait_cache.value(QString::fromStdString(char_id));

    p.save();
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(0, 0, 0, 145));
    p.drawEllipse(rect.translated(0.8, 1.2));

    QPainterPath clip;
    clip.addEllipse(rect);

    QColor rim_color = color_doc_rim();
    Qt::PenStyle rim_style = Qt::SolidLine;
    if (ch) {
      if (ch->confidence == "overseer") {
        rim_color = color_overseer_fill();
      } else if (ch->confidence == "inferred") {
        rim_color = color_inferred_rim();
        rim_style = Qt::DashLine;
      } else if (ch->confidence == "open") {
        rim_color = color_open_fill();
        rim_style = Qt::DotLine;
      }
    }

    if (state == PortraitDisplayState::Missing) {
      p.setBrush(QColor(34, 30, 44, 245));
      p.setPen(QPen(QColor(175, 166, 198), rim_width, Qt::DotLine));
      p.drawEllipse(rect);
      QFont mf = snap.base_font;
      mf.setBold(true);
      mf.setPixelSize(std::max(10, static_cast<int>(rect.height() * 0.50)));
      p.setFont(mf);
      p.setPen(QColor(225, 220, 238));
      p.drawText(rect, Qt::AlignCenter, "?");
    } else if (state == PortraitDisplayState::SafeMasked) {
      // Safe Share active: draw ONLY server-supplied safe mask (if cached) or frosted T0 MASK.
      p.save();
      p.setClipPath(clip);
      if (!cached.isNull()) {
        p.drawImage(rect, cached);
        p.fillRect(rect, QColor(24, 18, 28, 105));
      } else {
        p.fillRect(rect, QColor(36, 26, 38, 245));
        p.fillRect(rect, QBrush(QColor(246, 173, 120, 42), Qt::BDiagPattern));
      }
      p.restore();

      QPen mpen(color_inferred_rim(), rim_width, Qt::DashLine);
      mpen.setDashPattern({3.0, 2.0});
      p.setPen(mpen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(rect);

      QFont mf = snap.base_font;
      mf.setBold(true);
      mf.setPixelSize(
          std::max(7, static_cast<int>(rect.height() * (rect.width() >= 28 ? 0.24 : 0.38))));
      p.setFont(mf);
      p.setPen(QColor(255, 214, 168));
      p.drawText(rect, Qt::AlignCenter, rect.width() >= 28 ? "T0 MASK" : "T0");
    } else if (!cached.isNull()) {
      p.save();
      p.setClipPath(clip);
      p.drawImage(rect, cached);
      p.restore();
      QPen rpen(rim_color, rim_width, rim_style);
      if (rim_style == Qt::DashLine) rpen.setDashPattern({3.0, 2.0});
      p.setPen(rpen);
      p.setBrush(Qt::NoBrush);
      p.drawEllipse(rect);
    } else {
      p.setBrush(QColor(34, 28, 46, 242));
      p.setPen(QPen(rim_color, rim_width, rim_style));
      p.drawEllipse(rect);
      const std::string mono = character_monogram(ch ? ch->name : char_id, false);
      QFont mf = snap.base_font;
      mf.setBold(true);
      mf.setPixelSize(std::max(8, static_cast<int>(rect.height() * 0.42)));
      p.setFont(mf);
      p.setPen(color_panel_text());
      p.drawText(rect, Qt::AlignCenter, QString::fromStdString(mono));
    }
    p.restore();
  };

  for (const auto& item : laid_items) {
    p.save();
    if (item.dimmed && !item.selected) p.setOpacity(0.32);

    const QPointF center(item.sx, item.sy);
    const double r = item.marker_rect.w * 0.5;
    if (snap.changed_since_enabled && snap.change_highlights.find_item(item)) {
      paint_pin_changed_glow(p, center, r, item.selected, 0.88);
    }
    if (item.selected) {
      p.setBrush(Qt::NoBrush);
      p.setPen(QPen(color_selected_halo(), 3.0));
      p.drawEllipse(center, r + 5.5, r + 5.5);
    }

    p.setPen(Qt::NoPen);
    p.setBrush(QColor(0, 0, 0, 128));
    p.drawEllipse(center + QPointF(1.5, 2.2), r + 1.2, r + 1.2);

    const QString rid_q = QString::fromStdString(item.id);
    const QRectF disc_rect(center.x() - (r - 1.5), center.y() - (r - 1.5), (r - 1.5) * 2.0,
                           (r - 1.5) * 2.0);

    if (item.is_cluster) {
      if (item.placement_confidence == PlacementConfidence::Inferred) {
        p.setBrush(QBrush(color_inferred_fill(), Qt::BDiagPattern));
        p.setPen(QPen(color_inferred_rim(), 2.2, Qt::DashLine));
        p.drawEllipse(center, r - 1.5, r - 1.5);
      } else {
        p.save();
        QPainterPath clip;
        clip.addEllipse(disc_rect);
        p.setClipPath(clip);
        p.fillRect(disc_rect, QColor(30, 22, 38, 245));
        if (snap.layout_opts.show_pin_medallions && !item.member_ids.empty()) {
          const QImage lead =
              snap.medallion_cache.value(QString::fromStdString(item.member_ids.front()));
          if (!lead.isNull()) {
            p.setOpacity(p.opacity() * 0.42);
            p.drawImage(disc_rect, lead);
            p.setOpacity(1.0);
          }
        }
        p.restore();
        p.setBrush(Qt::NoBrush);
        p.setPen(QPen(color_overseer_fill(), 2.5, Qt::SolidLine));
        p.drawEllipse(center, r - 1.5, r - 1.5);
      }
      if (item.coord_confidence == CoordConfidence::Drafted) {
        QPen dash_pen(color_draft_ring(), 2.0, Qt::DashLine);
        dash_pen.setDashPattern({4.0, 3.0});
        p.setPen(dash_pen);
        p.setBrush(Qt::NoBrush);
        p.drawEllipse(center, r + 2.8, r + 2.8);
      }
      QFont count_f = snap.base_font;
      count_f.setBold(true);
      count_f.setPointSizeF(std::max(10.0, count_f.pointSizeF() + 0.5));
      p.setFont(count_f);
      p.setPen(color_overseer_fill());
      p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter,
                 QString::number(item.member_ids.size()));
    } else {
      if (item.placement_confidence == PlacementConfidence::Inferred) {
        const QPainterPath diamond = diamond_path(center.x(), center.y(), r + 1.5);
        p.fillPath(diamond, QColor(36, 22, 26, 232));
        if (snap.layout_opts.show_pin_medallions && snap.medallion_desat_cache.contains(rid_q)) {
          p.save();
          p.setClipPath(diamond);
          p.setOpacity(p.opacity() * 0.65);
          p.drawImage(QRectF(center.x() - r - 1.5, center.y() - r - 1.5, (r + 1.5) * 2.0,
                             (r + 1.5) * 2.0),
                      snap.medallion_desat_cache[rid_q]);
          p.restore();
        }
        p.fillPath(diamond, QBrush(color_inferred_fill(), Qt::BDiagPattern));
        QPen inf_pen(color_inferred_rim(), 2.2, Qt::DashLine);
        inf_pen.setDashPattern({4.0, 3.0});
        p.setPen(inf_pen);
        p.setBrush(Qt::NoBrush);
        p.drawPath(diamond);
        QFont f = snap.base_font;
        f.setBold(true);
        p.setFont(f);
        p.setPen(QColor(255, 242, 224));
        p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "~");
      } else if (item.placement_confidence == PlacementConfidence::Open) {
        p.setBrush(color_open_fill());
        p.setPen(QPen(QColor(235, 226, 255), 2.0, Qt::DotLine));
        p.drawEllipse(center, r - 1.0, r - 1.0);
        QFont f = snap.base_font;
        f.setBold(true);
        p.setFont(f);
        p.setPen(QColor(24, 18, 36));
        p.drawText(QRectF(center.x() - r, center.y() - r, 2.0 * r, 2.0 * r), Qt::AlignCenter, "?");
      } else {
        const QImage med =
            snap.layout_opts.show_pin_medallions ? snap.medallion_cache.value(rid_q) : QImage();
        if (!med.isNull()) {
          p.save();
          QPainterPath clip;
          clip.addEllipse(disc_rect);
          p.setClipPath(clip);
          p.drawImage(disc_rect, med);
          p.restore();
          p.setBrush(Qt::NoBrush);
          p.setPen(QPen(color_overseer_rim(), 3.6, Qt::SolidLine));
          p.drawEllipse(disc_rect);
          p.setPen(QPen(color_overseer_fill(), 2.2, Qt::SolidLine));
          p.drawEllipse(disc_rect);
        } else {
          p.setBrush(color_overseer_fill());
          p.setPen(QPen(color_overseer_rim(), 2.0, Qt::SolidLine));
          p.drawEllipse(center, r - 1.5, r - 1.5);
          p.setBrush(QColor(255, 250, 236));
          p.setPen(Qt::NoPen);
          p.drawEllipse(center, 3.2, 3.2);
        }
        if (item.has_untyped_link) {
          const QRectF qpill(center.x() - r - 2.0, center.y() - r - 2.0, 14.0, 14.0);
          p.setBrush(color_open_fill());
          p.setPen(QPen(color_overseer_rim(), 1.2));
          p.drawEllipse(qpill);
          QFont qf = snap.base_font;
          qf.setBold(true);
          qf.setPixelSize(9);
          p.setFont(qf);
          p.setPen(QColor(24, 18, 36));
          p.drawText(qpill, Qt::AlignCenter, "?");
        }
      }

      if (item.coord_confidence == CoordConfidence::Drafted) {
        QPen draft_pen(color_draft_ring(), 2.0, Qt::DashLine);
        draft_pen.setDashPattern({4.0, 3.0});
        p.setPen(draft_pen);
        p.setBrush(Qt::NoBrush);
        p.drawEllipse(center, r + 3.0, r + 3.0);
      } else if (item.coord_confidence == CoordConfidence::Unknown) {
        p.setPen(QPen(QColor(210, 190, 255), 1.8, Qt::DotLine));
        p.setBrush(Qt::NoBrush);
        p.drawEllipse(center, r + 3.0, r + 3.0);
      }

      if (snap.layout_opts.show_pin_portraits && !item.pip_character_ids.empty() &&
          !item.pip_footprint_rect.empty()) {
        const double pip_d = 18.0;
        const double pip_step = 12.0;
        const double base_x = item.pip_footprint_rect.x;
        const double base_y = item.pip_footprint_rect.y;
        for (std::size_t k = 0; k < item.pip_character_ids.size(); ++k) {
          const QRectF pr(base_x + static_cast<double>(k) * pip_step, base_y, pip_d, pip_d);
          draw_export_portrait(pr, item.pip_character_ids[k], 1.5);
        }
        if (item.pip_overflow_count > 0) {
          const QRectF ov(base_x + static_cast<double>(item.pip_character_ids.size()) * pip_step,
                          base_y, pip_d, pip_d);
          p.setBrush(QColor(26, 20, 34, 242));
          p.setPen(QPen(color_overseer_fill(), 1.2));
          p.drawEllipse(ov);
          QFont of = snap.base_font;
          of.setBold(true);
          of.setPixelSize(8);
          p.setFont(of);
          p.setPen(color_overseer_fill());
          p.drawText(ov, Qt::AlignCenter, QString("+%1").arg(item.pip_overflow_count));
        }
      }
    }

    if (item.label_visible) {
      const QRectF lr(item.label_rect.x, item.label_rect.y, item.label_rect.w, item.label_rect.h);
      const bool is_inferred = (item.placement_confidence == PlacementConfidence::Inferred);
      const bool is_open = (item.placement_confidence == PlacementConfidence::Open);
      const bool is_draft_coord = (item.coord_confidence == CoordConfidence::Drafted);

      QColor bg = item.selected ? QColor(42, 34, 52, 246) : QColor(22, 18, 28, 228);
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

      p.setBrush(bg);
      QPen lp(border, item.selected ? 1.8 : 1.2, border_style);
      if (border_style == Qt::DashLine) lp.setDashPattern({4.0, 3.0});
      p.setPen(lp);
      p.drawRoundedRect(lr, 5.0, 5.0);

      QFont lf = snap.base_font;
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

  // Optional bottom-left confidence legend (mirrors paint_legend exactly).
  report(90, QStringLiteral("Drawing confidence legend…"));
  if (include_legend && lw >= 360.0 && lh >= 240.0) {
    const bool show_changed_row = snap.changed_since_enabled && !snap.change_highlights.empty();
    const int leg_w = show_changed_row ? 276 : 252;
    const int leg_h = show_changed_row ? 146 : 124;
    const QRect box(12, static_cast<int>(std::llround(lh)) - leg_h - 12, leg_w, leg_h);

    p.save();
    p.setBrush(QColor(22, 18, 28, 218));
    p.setPen(QPen(QColor(227, 184, 87, 100), 1.0));
    p.drawRoundedRect(box, 6, 6);

    QFont f = snap.base_font;
    f.setPointSizeF(std::max(8.0, f.pointSizeF() - 1.2));
    p.setFont(f);

    const int x_icon = box.left() + 18;
    const int x_text = box.left() + 34;
    int y = box.top() + 18;
    const int step = 22;

    p.setBrush(color_overseer_fill());
    p.setPen(QPen(color_overseer_rim(), 1.5));
    p.drawEllipse(QPointF(x_icon, y), 6.0, 6.0);
    p.setPen(color_panel_text());
    p.drawText(x_text, y + 4, "Overseer (reviewed coords)");
    y += step;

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

    const QPainterPath d = diamond_path(x_icon, y, 7.0);
    p.fillPath(d, QBrush(color_inferred_fill(), Qt::BDiagPattern));
    p.setPen(QPen(color_inferred_rim(), 1.5, Qt::DashLine));
    p.setBrush(Qt::NoBrush);
    p.drawPath(d);
    p.setPen(color_panel_text());
    p.drawText(x_text, y + 4, "Inferred placement (55% desat)");
    y += step;

    p.setBrush(color_open_fill());
    p.setPen(QPen(QColor(235, 226, 255), 1.4, Qt::DotLine));
    p.drawEllipse(QPointF(x_icon, y), 6.5, 6.5);
    p.setPen(color_panel_text());
    p.drawText(x_text, y + 4, "Open / untyped (?)");
    y += step;

    const QRectF bldg_box(x_icon - 7.5, y - 7.5, 15.0, 15.0);
    p.setBrush(QColor(22, 18, 28, 224));
    QPen bldg_pen(color_draft_ring(), 1.3, Qt::DashLine);
    bldg_pen.setDashPattern({3.0, 2.0});
    p.setPen(bldg_pen);
    p.drawRoundedRect(bldg_box, 3.0, 3.0);
    paint_building_kind_icon(p, bldg_box, BuildingKind::Academy, color_overseer_fill(),
                             QColor(227, 184, 87, 45), snap.base_font);
    p.setPen(color_panel_text());
    p.drawText(x_text, y + 4, "Building icon / sprite (1.8x+)");

    if (show_changed_row) {
      y += step;
      p.setBrush(QColor(72, 224, 168, 42));
      p.setPen(QPen(color_changed_ring(), 1.8, Qt::SolidLine));
      p.drawEllipse(QPointF(x_icon, y), 7.0, 7.0);
      p.setPen(color_changed_ring());
      const QFontMetrics lfm(f);
      const QString ch_lbl =
          QString::fromStdString(format_change_legend_label(snap.change_highlights));
      p.drawText(x_text, y + 4, lfm.elidedText(ch_lbl, Qt::ElideRight, leg_w - 42));
    }

    p.restore();
  }

  p.restore();
  report(100, QStringLiteral("Map scene rendered."));
}

// ---------------------------------------------------------------------------
// Input handling (cancels fly-to immediately on user input; preserves Nudge!)
// ---------------------------------------------------------------------------

void AtlasMapWidget::resizeEvent(QResizeEvent* event) {
  QWidget::resizeEvent(event);
  position_hud();
  if (!has_fitted_once_ && !plate_image_.isNull()) {
    view_ = fit_view(static_cast<double>(width()), static_cast<double>(height()),
                     plate_image_.width(), plate_image_.height(), 18.0);
    has_fitted_once_ = true;
    rebuild_layout();
    update_hud_label();
  } else {
    rebuild_layout();
  }
}

void AtlasMapWidget::mousePressEvent(QMouseEvent* event) {
  if (event->button() != Qt::LeftButton && event->button() != Qt::MiddleButton) {
    QWidget::mousePressEvent(event);
    return;
  }
  cancel_fly_animation();
  setFocus(Qt::MouseFocusReason);
  press_pos_ = event->position();
  last_drag_pos_ = event->position();
  pointer_moved_during_press_ = false;

  if (nudge_mode_ && event->button() == Qt::LeftButton && plate_valid()) {
    if (auto hit = hit_test_layout(laid_out_, press_pos_.x(), press_pos_.y())) {
      if (!laid_out_[*hit].is_cluster) {
        dragging_nudge_ = true;
        nudging_is_building_ = false;
        nudge_focus_building_ = false;
        nudging_pin_id_ = laid_out_[*hit].id;
        nudge_start_uv_ = current_uv(nudging_pin_id_);
        setCursor(Qt::ClosedHandCursor);
        event->accept();
        return;
      }
    } else if (buildings_enabled_ && !laid_out_buildings_.empty()) {
      if (auto bhit = hit_test_buildings(laid_out_buildings_, press_pos_.x(), press_pos_.y())) {
        const LaidOutBuilding& b = laid_out_buildings_[*bhit];
        dragging_nudge_ = true;
        nudging_is_building_ = true;
        nudge_focus_building_ = true;
        nudging_building_region_id_ = b.region_id;
        nudging_building_id_ = b.building_id;
        nudge_start_uv_ = current_building_uv(b.region_id, b.building_id);
        setCursor(Qt::ClosedHandCursor);
        event->accept();
        return;
      }
    }
  }

  dragging_pan_ = true;
  stop_nav_motion();
  pan_inertia_.begin_drag();
  pan_drag_clock_.restart();
  setCursor(Qt::ClosedHandCursor);
  event->accept();
}

void AtlasMapWidget::mouseMoveEvent(QMouseEvent* event) {
  const QPointF pos = event->position();

  if (dragging_nudge_ && plate_valid()) {
    if (!pointer_moved_during_press_ && (pos - press_pos_).manhattanLength() < kDragThresholdPx) {
      event->accept();
      return;
    }
    const Point2D uv = screen_to_uv(view_, pos.x(), pos.y(), plate_image_.width(),
                                    plate_image_.height());
    const double u = std::clamp(uv.x, 0.0, 1.0);
    const double v = std::clamp(uv.y, 0.0, 1.0);
    if (nudging_is_building_ && !nudging_building_id_.empty()) {
      building_uv_overrides_[building_override_key(nudging_building_region_id_,
                                                   nudging_building_id_)] = Point2D{u, v};
      selected_building_region_id_ = nudging_building_region_id_;
      selected_building_id_ = nudging_building_id_;
      nudge_focus_building_ = true;
      pointer_moved_during_press_ = true;
      rebuild_layout();
      update();
      emit building_nudged(QString::fromStdString(nudging_building_region_id_),
                           QString::fromStdString(nudging_building_id_), u, v);
      event->accept();
      return;
    }
    if (!nudging_is_building_ && !nudging_pin_id_.empty()) {
      layout_opts_.uv_overrides[nudging_pin_id_] = Point2D{u, v};
      pointer_moved_during_press_ = true;
      rebuild_layout();
      update();
      emit pin_nudged(QString::fromStdString(nudging_pin_id_), u, v);
      event->accept();
      return;
    }
  }

  if (dragging_pan_) {
    const QPointF delta = pos - last_drag_pos_;
    last_drag_pos_ = pos;
    if ((pos - press_pos_).manhattanLength() >= kDragThresholdPx) {
      pointer_moved_during_press_ = true;
    }
    if (pointer_moved_during_press_) {
      cancel_fly_animation();
      const double dt = std::max(0.004, static_cast<double>(pan_drag_clock_.restart()) / 1000.0);
      pan_inertia_.sample_drag(delta.x(), delta.y(), dt);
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
    set_hovered_building_internal("", "");
    return;
  }

  // Hit-testing mirrors Z-order: pins/clusters sit ABOVE buildings, so pins win first.
  if (auto hit = hit_test_layout(laid_out_, pos.x(), pos.y())) {
    setCursor(nudge_mode_ ? Qt::OpenHandCursor : Qt::PointingHandCursor);
    set_hovered_item(laid_out_[*hit].id);
  } else if (buildings_enabled_ && !laid_out_buildings_.empty()) {
    if (auto bhit = hit_test_buildings(laid_out_buildings_, pos.x(), pos.y())) {
      setCursor(nudge_mode_ ? Qt::OpenHandCursor : Qt::PointingHandCursor);
      const LaidOutBuilding& b = laid_out_buildings_[*bhit];
      set_hovered_building_internal(b.region_id, b.building_id);
    } else {
      setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
      set_hovered_item("");
      set_hovered_building_internal("", "");
    }
  } else {
    setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
    set_hovered_item("");
    set_hovered_building_internal("", "");
  }
  event->accept();
}

void AtlasMapWidget::mouseReleaseEvent(QMouseEvent* event) {
  if (dragging_nudge_) {
    dragging_nudge_ = false;
    if (nudging_is_building_) {
      const std::string rid = nudging_building_region_id_;
      const std::string bid = nudging_building_id_;
      nudging_is_building_ = false;
      nudging_building_region_id_.clear();
      nudging_building_id_.clear();
      if (pointer_moved_during_press_) {
        const Point2D end = current_building_uv(rid, bid);
        emit building_nudge_finished(QString::fromStdString(rid), QString::fromStdString(bid),
                                     nudge_start_uv_.x, nudge_start_uv_.y, end.x, end.y);
      } else {
        selected_building_region_id_ = rid;
        selected_building_id_ = bid;
        nudge_focus_building_ = true;
        rebuild_layout();
        update();
      }
    } else {
      if (pointer_moved_during_press_) {
        const Point2D end = current_uv(nudging_pin_id_);
        emit nudge_finished(QString::fromStdString(nudging_pin_id_), nudge_start_uv_.x,
                            nudge_start_uv_.y, end.x, end.y);
      } else {
        layout_opts_.selected_pin_id = nudging_pin_id_;
        nudge_focus_building_ = false;
        sync_selection_pulse_timer();
        rebuild_layout();
        update();
        emit pin_clicked(QString::fromStdString(nudging_pin_id_));
      }
      nudging_pin_id_.clear();
    }
    setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
    event->accept();
    return;
  }

  const bool was_pan = dragging_pan_;
  dragging_pan_ = false;
  setCursor(nudge_mode_ ? Qt::CrossCursor : Qt::ArrowCursor);
  if (was_pan && pointer_moved_during_press_ && animations_enabled_) {
    pan_inertia_.release_drag();
    if (pan_inertia_.coasting && nav_motion_timer_) {
      nav_motion_clock_.restart();
      if (!nav_motion_timer_->isActive()) nav_motion_timer_->start();
    }
  } else {
    pan_inertia_.stop();
  }

  if (was_pan && !pointer_moved_during_press_ && event->button() == Qt::LeftButton &&
      plate_valid()) {
    const QPointF pos = event->position();
    if (auto hit = hit_test_layout(laid_out_, pos.x(), pos.y())) {
      const LaidOutItem item = laid_out_[*hit];
      selected_building_region_id_.clear();
      selected_building_id_.clear();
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
    } else if (!nudge_mode_ && buildings_enabled_ && !laid_out_buildings_.empty()) {
      if (auto bhit = hit_test_buildings(laid_out_buildings_, pos.x(), pos.y())) {
        const LaidOutBuilding b = laid_out_buildings_[*bhit];
        selected_building_region_id_ = b.region_id;
        selected_building_id_ = b.building_id;
        set_selected_pin(QString::fromStdString(b.region_id));
        rebuild_layout();
        update();
        emit building_clicked(QString::fromStdString(b.region_id),
                              QString::fromStdString(b.building_id));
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
      const double target_z = std::max(2.4, view_.zoom * 1.8);
      const MapView target = focus_uv(static_cast<double>(width()), static_cast<double>(height()),
                                      plate_image_.width(), plate_image_.height(), item.u, item.v,
                                      target_z);
      animate_view_to(target, /*allow_animation=*/true);
      event->accept();
      return;
    }
  }
  animate_view_to(zoom_at(view_, 1.5, pos.x(), pos.y()), /*allow_animation=*/true);
  event->accept();
}

bool AtlasMapWidget::event(QEvent* ev) {
  if (ev->type() == QEvent::NativeGesture) {
    auto* ng = static_cast<QNativeGestureEvent*>(ev);
    if (ng->gestureType() == Qt::ZoomNativeGesture) {
      cancel_fly_animation();
      const QPointF pos = ng->position();
      const double factor = std::max(0.5, 1.0 + ng->value());
      if (animations_enabled_) {
        if (!smooth_zoom_.active) smooth_zoom_.sync(view_.zoom);
        smooth_zoom_.add_pinch_factor(factor, pos.x(), pos.y(), zoom_thresholds_);
        nav_motion_clock_.restart();
        if (nav_motion_timer_ && !nav_motion_timer_->isActive()) nav_motion_timer_->start();
      } else {
        view_ = zoom_at(view_, factor, pos.x(), pos.y());
        smooth_zoom_.sync(view_.zoom);
        has_fitted_once_ = true;
        rebuild_layout(/*trigger_cluster_anim=*/true);
        update_hud_label();
        update();
        emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
        update_zoom_level_and_lod(/*allow_scene_enter=*/true);
      }
      ng->accept();
      return true;
    }
  }
  return QWidget::event(ev);
}

void AtlasMapWidget::wheelEvent(QWheelEvent* event) {
  const double dy = static_cast<double>(event->angleDelta().y());
  if (std::fabs(dy) < 1e-6) {
    event->ignore();
    return;
  }
  cancel_fly_animation();
  const QPointF pos = event->position();
  if (animations_enabled_) {
    if (!smooth_zoom_.active) smooth_zoom_.sync(view_.zoom);
    smooth_zoom_.add_wheel_delta(dy, pos.x(), pos.y(), zoom_thresholds_);
    nav_motion_clock_.restart();
    if (nav_motion_timer_ && !nav_motion_timer_->isActive()) nav_motion_timer_->start();
  } else {
    const double steps = dy / 120.0;
    const double factor = std::pow(kWheelZoomStep, steps);
    view_ = zoom_at(view_, factor, pos.x(), pos.y());
    smooth_zoom_.sync(view_.zoom);
    has_fitted_once_ = true;
    rebuild_layout(/*trigger_cluster_anim=*/true);
    update_hud_label();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
    update_zoom_level_and_lod(/*allow_scene_enter=*/true);
  }
  event->accept();
}

void AtlasMapWidget::leaveEvent(QEvent* event) {
  set_hovered_item("");
  set_hovered_building_internal("", "");
  QWidget::leaveEvent(event);
}

void AtlasMapWidget::keyPressEvent(QKeyEvent* event) {
  constexpr double kKeyPanPx = 64.0;
  // Esc during a nudge drag puts the pin or building back where the drag started.
  if (event->key() == Qt::Key_Escape && dragging_nudge_) {
    if (nudging_is_building_ && !nudging_building_id_.empty()) {
      const QString rid = QString::fromStdString(nudging_building_region_id_);
      const QString bid = QString::fromStdString(nudging_building_id_);
      building_uv_overrides_[building_override_key(nudging_building_region_id_,
                                                   nudging_building_id_)] = nudge_start_uv_;
      dragging_nudge_ = false;
      nudging_is_building_ = false;
      nudging_building_region_id_.clear();
      nudging_building_id_.clear();
      setCursor(Qt::CrossCursor);
      rebuild_layout();
      update();
      emit building_nudged(rid, bid, nudge_start_uv_.x, nudge_start_uv_.y);
      event->accept();
      return;
    }
    if (!nudging_is_building_ && !nudging_pin_id_.empty()) {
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
  }
  if (event->key() == Qt::Key_Escape) {
    if (layers_popover_visible()) {
      set_layers_popover_visible(false);
      event->accept();
      return;
    }
    if (!selected_building_id_.empty() || !layout_opts_.selected_pin_id.empty()) {
      set_selected_building(QString(), QString());
      set_selected_pin(QString());
      event->accept();
      return;
    }
  }
  // Nudge mode: arrow keys move the selected building (when visible) or pin by one plate px (Shift: ten).
  if (nudge_mode_) {
    const bool bldg_active = nudge_focus_building_ && buildings_enabled_ &&
                             !laid_out_buildings_.empty() && !selected_building_id_.empty();
    if (bldg_active || !layout_opts_.selected_pin_id.empty()) {
      const double step = (event->modifiers() & Qt::ShiftModifier) ? 10.0 : 1.0;
      auto move_target = [&](double dx, double dy) {
        if (bldg_active) {
          nudge_selected_building_by_plate_px(dx, dy);
        } else {
          nudge_selected_by_plate_px(dx, dy);
        }
      };
      switch (event->key()) {
        case Qt::Key_Left: move_target(-step, 0.0); event->accept(); return;
        case Qt::Key_Right: move_target(step, 0.0); event->accept(); return;
        case Qt::Key_Up: move_target(0.0, -step); event->accept(); return;
        case Qt::Key_Down: move_target(0.0, step); event->accept(); return;
        default: break;
      }
    }
  }
  const double pan_step = (event->modifiers() & Qt::ShiftModifier) ? (kKeyPanPx * 2.0) : kKeyPanPx;
  auto pan_map = [&](double dx, double dy) {
    stop_nav_motion();
    if (animations_enabled_ && !event->isAutoRepeat() && isVisible()) {
      const MapView base =
          (fly_anim_ && fly_anim_->state() == QAbstractAnimation::Running) ? fly_target_view_ : view_;
      animate_view_to(pan_by(base, dx, dy), /*allow_animation=*/true);
      return;
    }
    cancel_fly_animation();
    view_ = pan_by(view_, dx, dy);
    rebuild_layout();
    update();
    emit view_changed(view_.zoom, view_.pan_x, view_.pan_y);
  };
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
    case Qt::Key_Home:
      fit_to_window();
      event->accept();
      return;
    case Qt::Key_Left:
    case Qt::Key_A:
      pan_map(pan_step, 0.0);
      event->accept();
      return;
    case Qt::Key_Right:
    case Qt::Key_D:
      pan_map(-pan_step, 0.0);
      event->accept();
      return;
    case Qt::Key_Up:
    case Qt::Key_W:
      pan_map(0.0, pan_step);
      event->accept();
      return;
    case Qt::Key_Down:
    case Qt::Key_S:
      pan_map(0.0, -pan_step);
      event->accept();
      return;
    default:
      break;
  }
  QWidget::keyPressEvent(event);
}

}  // namespace rp::dashboard::atlas
