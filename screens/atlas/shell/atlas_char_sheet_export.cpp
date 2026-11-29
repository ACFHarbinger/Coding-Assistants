#include "dashboard/screens/atlas/shell/atlas_char_sheet_export.hpp"

#include <QCheckBox>
#include <QDate>
#include <QDir>
#include <QFileDialog>
#include <QFont>
#include <QFontMetrics>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMetaObject>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QPointer>
#include <QProgressBar>
#include <QPushButton>
#include <QRadialGradient>
#include <QRadioButton>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <utility>

#include "dashboard/screens/atlas/tiles/atlas_poster_export.hpp"
#include "dashboard/screens/atlas/tiles/atlas_poster_model.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

QColor color_gold() { return QColor(227, 184, 87); }
QColor color_emerald() { return QColor(86, 196, 146); }
QColor color_amber() { return QColor(246, 173, 120); }
QColor color_violet() { return QColor(156, 136, 214); }
QColor color_cream() { return QColor(244, 236, 224); }
QColor color_muted() { return QColor(180, 166, 152); }

QColor confidence_rim_color(const std::string& conf) {
  const QString low = QString::fromStdString(conf).trimmed().toLower();
  if (low == QStringLiteral("overseer")) return color_gold();
  if (low == QStringLiteral("doc")) return color_emerald();
  if (low == QStringLiteral("inferred")) return color_amber();
  return color_violet();
}

Qt::PenStyle confidence_pen_style(const std::string& conf) {
  const QString low = QString::fromStdString(conf).trimmed().toLower();
  if (low == QStringLiteral("inferred")) return Qt::DashLine;
  if (low.startsWith(QStringLiteral("open")) || low == QStringLiteral("?")) return Qt::DotLine;
  return Qt::SolidLine;
}

QImage crop_head_portrait(const QImage& src, int target_px) {
  if (src.isNull() || target_px <= 0) return {};
  const int w = src.width();
  const int h = src.height();
  QRect crop;
  if (h > static_cast<int>(w * 1.15)) {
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

int draw_pill(QPainter& p,
              int x,
              int y,
              const QString& text,
              const QFont& f,
              const QColor& fg,
              const QColor& bg,
              const QColor& border,
              Qt::PenStyle pen_style = Qt::SolidLine) {
  const QFontMetrics fm(f);
  const int w = fm.horizontalAdvance(text) + 22;
  const int h = 28;
  const QRectF r(x, y, w, h);
  p.save();
  p.setBrush(bg);
  QPen pen(border, 1.4, pen_style);
  if (pen_style == Qt::DashLine) pen.setDashPattern({4.0, 3.0});
  p.setPen(pen);
  p.drawRoundedRect(r, 14.0, 14.0);
  p.setFont(f);
  p.setPen(fg);
  p.drawText(r, Qt::AlignCenter, text);
  p.restore();
  return w;
}

void draw_edge_style_glyph(QPainter& p, const QRectF& box, const CharacterSheetRelationship& rel) {
  p.save();
  const double cy = box.center().y();
  const double x0 = box.left() + 5.0;
  const double x1 = box.right() - 5.0;

  QColor col = color_gold();
  Qt::PenStyle st = Qt::SolidLine;
  if (rel.style == "dashed") {
    col = color_amber();
    st = Qt::DashLine;
  } else if (rel.style == "bidirectional") {
    col = color_emerald();
  } else if (rel.style == "undirected") {
    col = color_violet();
  }

  QPen pen(col, 2.2, st, Qt::RoundCap, Qt::RoundJoin);
  if (st == Qt::DashLine) pen.setDashPattern({5.0, 3.0});
  p.setPen(pen);
  p.drawLine(QPointF(x0, cy), QPointF(x1, cy));

  auto draw_arrow = [&](double tip_x, double dir) {
    p.setPen(Qt::NoPen);
    p.setBrush(col);
    QPainterPath head;
    head.moveTo(tip_x, cy);
    head.lineTo(tip_x - dir * 7.5, cy - 4.5);
    head.lineTo(tip_x - dir * 7.5, cy + 4.5);
    head.closeSubpath();
    p.drawPath(head);
  };

  if (rel.style == "bidirectional") {
    draw_arrow(x1, 1.0);
    draw_arrow(x0, -1.0);
  } else if (rel.style == "undirected") {
    p.setPen(Qt::NoPen);
    p.setBrush(col);
    p.drawEllipse(QPointF(x0, cy), 3.2, 3.2);
    p.drawEllipse(QPointF(x1, cy), 3.2, 3.2);
  } else {
    if (rel.outgoing) {
      draw_arrow(x1, 1.0);
    } else {
      draw_arrow(x0, -1.0);
    }
  }
  p.restore();
}

void paint_sheet_caption_bar(QPainter& p,
                             const QRectF& bar,
                             const CharacterSheetCaption& cap,
                             const QFont& base_font,
                             bool safe_share) {
  p.save();
  p.fillRect(bar, QColor(18, 13, 22));
  p.setPen(QPen(QColor(227, 184, 87, 165), 1.5));
  p.drawLine(bar.topLeft(), bar.topRight());

  const double pad_x = 22.0;
  QFont badge_f = base_font;
  badge_f.setBold(true);
  badge_f.setPixelSize(13);
  const QFontMetrics bfm(badge_f);
  const QString badge_q = QString::fromStdString(cap.badge_text);
  const double bw = bfm.horizontalAdvance(badge_q) + 22.0;
  const double bh = 30.0;
  const QRectF badge_rect(bar.left() + pad_x, bar.top() + (bar.height() - bh) * 0.5, bw, bh);

  p.setBrush(QColor(58, 22, 28, 244));
  p.setPen(QPen(QColor(235, 118, 102), 1.4));
  p.drawRoundedRect(badge_rect, 7.0, 7.0);
  p.setFont(badge_f);
  p.setPen(QColor(255, 226, 214));
  p.drawText(badge_rect, Qt::AlignCenter, badge_q);

  QFont text_f = base_font;
  text_f.setBold(false);
  text_f.setPixelSize(13);
  const QFontMetrics tfm(text_f);
  const QString right_q = QString::fromStdString(cap.right_text);
  const double rw = tfm.horizontalAdvance(right_q) + 10.0;
  const QRectF right_rect(bar.right() - pad_x - rw, bar.top(), rw, bar.height());
  p.setFont(text_f);
  p.setPen(safe_share ? color_amber() : QColor(205, 196, 184));
  p.drawText(right_rect, Qt::AlignRight | Qt::AlignVCenter, right_q);

  const double left_x = badge_rect.right() + 14.0;
  const double left_w = std::max(60.0, right_rect.left() - left_x - 14.0);
  const QString left_q = tfm.elidedText(QString::fromStdString(cap.left_text), Qt::ElideRight,
                                        static_cast<int>(left_w));
  p.setPen(color_cream());
  p.drawText(QRectF(left_x, bar.top(), left_w, bar.height()), Qt::AlignLeft | Qt::AlignVCenter,
             left_q);
  p.restore();
}

}  // namespace

QImage render_character_sheet_image(
    const CharacterSheetExportSnapshot& snap,
    const CharacterSheetSpec& spec,
    QString* error_out,
    const std::function<void(int percent, const QString& stage)>& on_progress,
    const std::atomic<bool>* cancel_flag) {
  auto fail = [&](const QString& msg) -> QImage {
    if (error_out) *error_out = msg;
    return {};
  };
  auto cancelled = [&]() { return cancel_flag && cancel_flag->load(); };
  auto report = [&](int pct, const QString& stage) {
    if (on_progress) on_progress(pct, stage);
  };

  if (snap.data.id.empty() && snap.data.name.empty()) {
    return fail(QStringLiteral("Cannot export character sheet: no character selected."));
  }
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  // Never downgrade Safe Share below the snapshot's enforced Safe Share state (Rule 7).
  CharacterSheetSpec eff_spec = spec;
  eff_spec.scale = std::clamp(spec.scale, 1, 2);
  eff_spec.safe_share = spec.safe_share || snap.safe_share;

  CharacterSheetData eff_data = snap.data;
  eff_data.portrait_state = portrait_visual_state(eff_data.portrait, eff_spec.safe_share);
  eff_data.portrait_tier_badge = portrait_tier_badge(eff_data.portrait, eff_spec.safe_share);

  // Rule 7 Defense in Depth: NEVER paint unmasked above-T0 or unknown-tier pixels when Safe Share
  // is active!
  QImage eff_portrait = snap.portrait_image;
  if (eff_spec.safe_share && eff_data.portrait_state == PortraitVisualState::SafeMasked &&
      !snap.portrait_is_server_mask) {
    eff_portrait = QImage();
  }
  if (eff_data.portrait_state == PortraitVisualState::Missing) {
    eff_portrait = QImage();
  }

  const auto [out_w, out_h] = compute_character_sheet_dimensions(eff_data, eff_spec.scale);
  const double lw = static_cast<double>(out_w) / eff_spec.scale;
  const double lh = static_cast<double>(out_h) / eff_spec.scale;

  report(15, QStringLiteral("Allocating %1×%2 character sheet…").arg(out_w).arg(out_h));
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  QImage canvas(out_w, out_h, QImage::Format_ARGB32_Premultiplied);
  if (canvas.isNull()) {
    return fail(QStringLiteral("Failed to allocate %1×%2 image.").arg(out_w).arg(out_h));
  }
  canvas.fill(QColor(20, 13, 10));

  QPainter p(&canvas);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  p.scale(static_cast<double>(eff_spec.scale), static_cast<double>(eff_spec.scale));

  const double caption_h = 54.0;
  const double body_h = lh - caption_h;

  // Velvet backdrop with subtle warm radial highlight behind the portrait.
  QRadialGradient bg_glow(QPointF(175.0, 175.0), 460.0);
  bg_glow.setColorAt(0.0, QColor(58, 36, 26, 135));
  bg_glow.setColorAt(1.0, QColor(20, 13, 10, 0));
  p.fillRect(QRectF(0.0, 0.0, lw, body_h), bg_glow);

  // Outer antique-gold card frame.
  const QRectF frame(24.0, 22.0, lw - 48.0, body_h - 42.0);
  p.setBrush(QColor(28, 19, 15, 242));
  p.setPen(QPen(QColor(227, 184, 87, 175), 1.8));
  p.drawRoundedRect(frame, 14.0, 14.0);
  p.setBrush(Qt::NoBrush);
  p.setPen(QPen(QColor(227, 184, 87, 55), 1.0));
  p.drawRoundedRect(frame.adjusted(6.0, 6.0, -6.0, -6.0), 10.0, 10.0);

  report(35, QStringLiteral("Drawing portrait & character header…"));
  if (cancelled()) {
    p.end();
    return fail(QStringLiteral("Export cancelled."));
  }

  // ---- 1. Hero Portrait Disc (220x220 logical px, left) ----
  const double pad = 54.0;
  const double portrait_d = 216.0;
  const QRectF portrait_rect(pad, 52.0, portrait_d, portrait_d);
  const QColor rim_col = confidence_rim_color(eff_data.confidence);
  const Qt::PenStyle rim_st = confidence_pen_style(eff_data.confidence);

  // Soft portrait drop shadow.
  p.setPen(Qt::NoPen);
  p.setBrush(QColor(0, 0, 0, 150));
  p.drawEllipse(portrait_rect.translated(3.0, 5.0));

  QPainterPath clip;
  clip.addEllipse(portrait_rect);

  if (eff_data.portrait_state == PortraitVisualState::Missing) {
    // Anonymous or unportraited character: crisp dotted "?" monogram (Rule 5).
    p.setBrush(QColor(34, 28, 44, 245));
    QPen mp(color_violet(), 3.2, Qt::DotLine);
    p.setPen(mp);
    p.drawEllipse(portrait_rect);

    QFont qf = snap.base_font;
    qf.setBold(true);
    qf.setPixelSize(84);
    p.setFont(qf);
    p.setPen(QColor(226, 218, 242));
    p.drawText(portrait_rect, Qt::AlignCenter,
               QString::fromStdString(eff_data.portrait_initials.empty()
                                          ? "?"
                                          : eff_data.portrait_initials));
  } else if (eff_data.portrait_state == PortraitVisualState::SafeMasked) {
    // Rule 7 Safe Share mask: frosted dark-velvet hatched disc + unmistakable "T0 MASK" badge.
    p.save();
    p.setClipPath(clip);
    if (!eff_portrait.isNull() && snap.portrait_is_server_mask) {
      const QImage cropped = crop_head_portrait(eff_portrait, static_cast<int>(portrait_d * eff_spec.scale));
      p.drawImage(portrait_rect, cropped);
      p.fillRect(portrait_rect, QColor(24, 18, 28, 128));
    } else {
      p.fillRect(portrait_rect, QColor(36, 24, 34, 248));
      p.fillRect(portrait_rect, QBrush(QColor(246, 173, 120, 48), Qt::BDiagPattern));
    }
    p.restore();

    QPen mpen(color_amber(), 3.4, Qt::DashLine);
    mpen.setDashPattern({6.0, 4.0});
    p.setPen(mpen);
    p.setBrush(Qt::NoBrush);
    p.drawEllipse(portrait_rect);

    QFont mf = snap.base_font;
    mf.setBold(true);
    mf.setPixelSize(26);
    p.setFont(mf);
    p.setPen(QColor(255, 218, 174));
    p.drawText(portrait_rect.adjusted(10, 0, -10, -18), Qt::AlignCenter, QStringLiteral("T0 MASK"));

    QFont sf = snap.base_font;
    sf.setPixelSize(12);
    p.setFont(sf);
    p.setPen(color_muted());
    p.drawText(portrait_rect.adjusted(12, 34, -12, 0), Qt::AlignCenter,
               QStringLiteral("Safe Share active"));
  } else if (!eff_portrait.isNull()) {
    const QImage cropped =
        crop_head_portrait(eff_portrait, static_cast<int>(portrait_d * eff_spec.scale));
    p.save();
    p.setClipPath(clip);
    p.drawImage(portrait_rect, cropped);
    p.restore();

    QPen rpen(rim_col, 3.6, rim_st);
    if (rim_st == Qt::DashLine) rpen.setDashPattern({6.0, 4.0});
    p.setPen(rpen);
    p.setBrush(Qt::NoBrush);
    p.drawEllipse(portrait_rect);
  } else {
    // Portrait available in index, but image bytes not cached yet -> crisp monogram fallback.
    p.setBrush(QColor(34, 26, 38, 245));
    QPen rpen(rim_col, 3.2, rim_st);
    p.setPen(rpen);
    p.drawEllipse(portrait_rect);
    QFont mf = snap.base_font;
    mf.setBold(true);
    mf.setPixelSize(68);
    p.setFont(mf);
    p.setPen(color_cream());
    p.drawText(portrait_rect, Qt::AlignCenter, QString::fromStdString(eff_data.portrait_initials));
  }

  // Bottom tier badge overlapping lower rim of portrait disc.
  if (!eff_data.portrait_tier_badge.empty()) {
    QFont bf = snap.base_font;
    bf.setBold(true);
    bf.setPixelSize(12);
    const QString btxt = QString::fromStdString(eff_data.portrait_tier_badge);
    const QFontMetrics bfm(bf);
    const double bw = std::max(58.0, bfm.horizontalAdvance(btxt) + 22.0);
    const QRectF brect(portrait_rect.center().x() - bw * 0.5, portrait_rect.bottom() - 16.0, bw,
                       24.0);
    const bool is_mask = (eff_data.portrait_state == PortraitVisualState::SafeMasked);
    p.setBrush(is_mask ? QColor(52, 28, 22, 248) : QColor(22, 16, 26, 244));
    p.setPen(QPen(is_mask ? color_amber() : rim_col, 1.5));
    p.drawRoundedRect(brect, 11.0, 11.0);
    p.setFont(bf);
    p.setPen(is_mask ? QColor(255, 220, 178) : color_cream());
    p.drawText(brect, Qt::AlignCenter, btxt);
  }

  // ---- 2. Header Text & Metadata Chips (right of portrait) ----
  const int meta_x = static_cast<int>(portrait_rect.right() + 34.0);
  const int meta_w = static_cast<int>(frame.right() - 32.0) - meta_x;
  int cy = 54;

  QFont eyebrow_f = snap.base_font;
  eyebrow_f.setBold(true);
  eyebrow_f.setPixelSize(11);
  p.setFont(eyebrow_f);
  p.setPen(color_gold());
  p.drawText(QRect(meta_x, cy, meta_w, 16), Qt::AlignLeft | Qt::AlignVCenter,
             QStringLiteral("LORE ATLAS · CHARACTER SHEET"));
  cy += 20;

  QFont name_f = snap.base_font;
  name_f.setBold(true);
  name_f.setPixelSize(34);
  const QFontMetrics nfm(name_f);
  p.setFont(name_f);
  p.setPen(color_cream());
  const QString name_q = nfm.elidedText(QString::fromStdString(eff_data.name), Qt::ElideRight, meta_w);
  p.drawText(QRect(meta_x, cy, meta_w, 44), Qt::AlignLeft | Qt::AlignVCenter, name_q);
  cy += 50;

  // Chip row: Kind, Confidence, optional Squad, and Open Questions (#302).
  QFont chip_f = snap.base_font;
  chip_f.setBold(true);
  chip_f.setPixelSize(12);
  int cx = meta_x;

  cx += draw_pill(p, cx, cy, QString::fromStdString(eff_data.kind_label), chip_f,
                  QColor(240, 184, 255), QColor(44, 30, 47), QColor(141, 88, 163)) +
        10;

  cx += draw_pill(p, cx, cy,
                  QStringLiteral("Confidence: %1").arg(QString::fromStdString(eff_data.confidence)),
                  chip_f, rim_col, QColor(rim_col.red(), rim_col.green(), rim_col.blue(), 34),
                  rim_col, rim_st) +
        10;

  if (eff_data.squad > 0) {
    cx += draw_pill(p, cx, cy, QStringLiteral("Squad %1").arg(eff_data.squad), chip_f,
                    QColor(169, 212, 255), QColor(29, 44, 59), QColor(76, 127, 176)) +
          10;
  }

  const QColor oq_col =
      !eff_data.open_questions_loaded
          ? color_muted()
          : (eff_data.open_questions_count > 0 ? color_amber() : color_emerald());
  const QString oq_text = QString::fromStdString(eff_data.open_questions_summary);
  const int oq_w = QFontMetrics(chip_f).horizontalAdvance(oq_text) + 22;
  if (cx + oq_w > meta_x + meta_w) {
    cy += 34;
    cx = meta_x;
  }
  draw_pill(p, cx, cy, oq_text, chip_f, oq_col,
            QColor(oq_col.red(), oq_col.green(), oq_col.blue(), 30), oq_col);
  cy += 40;

  if (!eff_data.aliases.empty()) {
    QStringList al;
    for (const auto& a : eff_data.aliases) al << QString::fromStdString(a);
    QFont af = snap.base_font;
    af.setPixelSize(13);
    p.setFont(af);
    p.setPen(color_muted());
    p.drawText(QRect(meta_x, cy, meta_w, 22), Qt::AlignLeft | Qt::AlignVCenter,
               QStringLiteral("Aliases: %1").arg(al.join(QStringLiteral(", "))));
    cy += 24;
  }

  // Clean bio quote.
  QFont bio_f = snap.base_font;
  bio_f.setPixelSize(14);
  p.setFont(bio_f);
  p.setPen(QColor(226, 214, 200));
  const int bio_max_h = std::max(44, static_cast<int>(portrait_rect.bottom()) - cy + 16);
  p.drawText(QRect(meta_x, cy, meta_w, bio_max_h), Qt::AlignLeft | Qt::AlignTop | Qt::TextWordWrap,
             QString::fromStdString(eff_data.bio_quote));

  // Divider below hero header.
  int sec_y = static_cast<int>(portrait_rect.bottom() + 34.0);
  const int sec_x = static_cast<int>(pad);
  const int sec_w = static_cast<int>(lw - pad * 2.0);

  auto draw_section_header = [&](const QString& title) {
    QFont shf = snap.base_font;
    shf.setBold(true);
    shf.setPixelSize(12);
    p.setFont(shf);
    p.setPen(color_gold());
    p.drawText(QRect(sec_x, sec_y, sec_w, 20), Qt::AlignLeft | Qt::AlignVCenter, title);
    p.setPen(QPen(QColor(227, 184, 87, 85), 1.0));
    p.drawLine(sec_x, sec_y + 23, sec_x + sec_w, sec_y + 23);
    sec_y += 32;
  };

  // ---- 3. Home Pin & Linked Regions ----
  report(55, QStringLiteral("Drawing home pin & linked regions…"));
  draw_section_header(QStringLiteral("HOME PIN & LINKED REGIONS (%1)").arg(eff_data.home_pins.size()));
  QFont row_f = snap.base_font;
  row_f.setPixelSize(14);
  QFont small_f = snap.base_font;
  small_f.setPixelSize(12);

  if (eff_data.home_pins.empty()) {
    p.setFont(row_f);
    p.setPen(color_muted());
    p.drawText(QRect(sec_x + 4, sec_y, sec_w - 8, 28), Qt::AlignLeft | Qt::AlignVCenter,
               QStringLiteral("Home Pin: ? (open lore question — no map pin linked)"));
    sec_y += 34;
  } else {
    const int show_pins = std::min<int>(static_cast<int>(eff_data.home_pins.size()), 4);
    for (int i = 0; i < show_pins; ++i) {
      const auto& hp = eff_data.home_pins[static_cast<std::size_t>(i)];
      const QRectF rbox(sec_x, sec_y, sec_w, 30.0);
      p.setBrush(QColor(36, 25, 19, 232));
      p.setPen(QPen(QColor(92, 66, 48), 1.0));
      p.drawRoundedRect(rbox, 6.0, 6.0);

      QFont bold_r = row_f;
      bold_r.setBold(true);
      p.setFont(bold_r);
      p.setPen(color_cream());
      const QString prefix = (i == 0) ? QStringLiteral("★ ") : QStringLiteral("• ");
      p.drawText(rbox.adjusted(12, 0, -240, 0), Qt::AlignLeft | Qt::AlignVCenter,
                 prefix + QString::fromStdString(hp.region_title));

      p.setFont(small_f);
      p.setPen(color_amber());
      p.drawText(rbox.adjusted(sec_w - 230, 0, -12, 0), Qt::AlignRight | Qt::AlignVCenter,
                 QStringLiteral("[%1]  ·  %2")
                     .arg(QString::fromStdString(hp.role), QString::fromStdString(hp.confidence)));
      sec_y += 34;
    }
  }
  sec_y += 18;

  // ---- 4. §7 Relationships with drawn edge styles ----
  report(72, QStringLiteral("Drawing §7 relationships…"));
  if (cancelled()) {
    p.end();
    return fail(QStringLiteral("Export cancelled."));
  }
  draw_section_header(
      QStringLiteral("§7 RELATIONSHIPS (%1)").arg(eff_data.relationships.size()));

  if (eff_data.relationships.empty()) {
    p.setFont(row_f);
    p.setPen(color_muted());
    p.drawText(QRect(sec_x + 4, sec_y, sec_w - 8, 30), Qt::AlignLeft | Qt::AlignVCenter,
               QStringLiteral("No §7 relationships recorded in lore index."));
    sec_y += 40;
  } else {
    const int max_rels = 14;
    const int show_rels = std::min<int>(static_cast<int>(eff_data.relationships.size()), max_rels);
    for (int i = 0; i < show_rels; ++i) {
      const auto& rel = eff_data.relationships[static_cast<std::size_t>(i)];
      const QRectF rbox(sec_x, sec_y, sec_w, 38.0);
      p.setBrush(QColor(34, 23, 18, 234));
      p.setPen(QPen(QColor(82, 58, 42), 1.0));
      p.drawRoundedRect(rbox, 7.0, 7.0);

      // Drawn vector edge-style glyph.
      draw_edge_style_glyph(p, QRectF(rbox.left() + 10.0, rbox.top() + 5.0, 48.0, 28.0), rel);

      // Peer name.
      QFont peer_f = row_f;
      peer_f.setBold(true);
      const QFontMetrics pfm(peer_f);
      const QString peer_q = QString::fromStdString(rel.peer_name);
      const int peer_w = std::min(260, pfm.horizontalAdvance(peer_q) + 10);
      p.setFont(peer_f);
      p.setPen(color_cream());
      p.drawText(QRectF(rbox.left() + 68.0, rbox.top(), peer_w, rbox.height()),
                 Qt::AlignLeft | Qt::AlignVCenter,
                 pfm.elidedText(peer_q, Qt::ElideRight, peer_w));

      // Edge style tag pill.
      QColor st_col = color_gold();
      if (rel.style == "dashed") st_col = color_amber();
      else if (rel.style == "bidirectional") st_col = color_emerald();
      else if (rel.style == "undirected") st_col = color_violet();

      QFont st_f = small_f;
      st_f.setBold(true);
      const QString st_txt = QString::fromStdString(rel.style_label);
      const int st_w = QFontMetrics(st_f).horizontalAdvance(st_txt) + 16;
      const QRectF st_rect(rbox.left() + 76.0 + peer_w, rbox.top() + 8.0, st_w, 22.0);
      p.setBrush(QColor(st_col.red(), st_col.green(), st_col.blue(), 28));
      p.setPen(QPen(st_col, 1.0, rel.style == "dashed" ? Qt::DashLine : Qt::SolidLine));
      p.drawRoundedRect(st_rect, 5.0, 5.0);
      p.setFont(st_f);
      p.setPen(st_col);
      p.drawText(st_rect, Qt::AlignCenter, st_txt);

      // Relationship label (Rule 4 mechanics-stripped unless Show GDD ON).
      const double lbl_x = st_rect.right() + 14.0;
      const double lbl_w = std::max(40.0, rbox.right() - 12.0 - lbl_x);
      if (!rel.label.empty()) {
        p.setFont(small_f);
        p.setPen(QColor(216, 200, 184));
        const QFontMetrics lfm(small_f);
        p.drawText(QRectF(lbl_x, rbox.top(), lbl_w, rbox.height()),
                   Qt::AlignLeft | Qt::AlignVCenter,
                   lfm.elidedText(QString::fromStdString(rel.label), Qt::ElideRight,
                                  static_cast<int>(lbl_w)));
      }
      sec_y += 44;
    }
    if (static_cast<int>(eff_data.relationships.size()) > max_rels) {
      p.setFont(small_f);
      p.setPen(color_muted());
      p.drawText(QRect(sec_x + 4, sec_y, sec_w - 8, 22), Qt::AlignLeft | Qt::AlignVCenter,
                 QStringLiteral("+%1 more §7 relationships in Atlas")
                     .arg(static_cast<int>(eff_data.relationships.size()) - max_rels));
      sec_y += 26;
    }
  }
  sec_y += 18;

  // ---- 5. Source Citations (Read-Only) ----
  report(86, QStringLiteral("Drawing source citations…"));
  draw_section_header(QStringLiteral("SOURCE CITATIONS (READ-ONLY)"));
  QFont mono_f = snap.base_font;
  mono_f.setFamily(QStringLiteral("monospace"));
  mono_f.setPixelSize(12);
  const QFontMetrics mfm(mono_f);
  p.setFont(mono_f);
  p.setPen(color_muted());
  const int show_src = std::min<int>(static_cast<int>(eff_data.source_citations.size()), 6);
  for (int i = 0; i < show_src; ++i) {
    const QString sline =
        mfm.elidedText(QString::fromStdString(eff_data.source_citations[static_cast<std::size_t>(i)]),
                       Qt::ElideRight, sec_w - 8);
    p.drawText(QRect(sec_x + 4, sec_y, sec_w - 8, 22), Qt::AlignLeft | Qt::AlignVCenter, sline);
    sec_y += 26;
  }

  // ---- 6. Mandatory Footer Caption Bar ("INTERNAL ONLY") ----
  report(94, QStringLiteral("Drawing caption bar…"));
  const CharacterSheetCaption cap = format_character_sheet_caption(eff_data, eff_spec, out_w, out_h);
  paint_sheet_caption_bar(p, QRectF(0.0, body_h, lw, caption_h), cap, snap.base_font,
                          eff_spec.safe_share);

  p.end();
  report(100, QStringLiteral("Character sheet rendered."));
  return canvas;
}

// ---------------------------------------------------------------------------
// Off-UI-thread AtlasCharacterSheetExporter
// ---------------------------------------------------------------------------

AtlasCharacterSheetExporter::AtlasCharacterSheetExporter(QObject* parent) : QObject(parent) {}

AtlasCharacterSheetExporter::~AtlasCharacterSheetExporter() {
  cancel();
  join_worker();
}

void AtlasCharacterSheetExporter::cancel() { cancel_requested_.store(true); }

void AtlasCharacterSheetExporter::join_worker() {
  if (worker_.joinable()) worker_.join();
  running_.store(false);
}

void AtlasCharacterSheetExporter::start_export(CharacterSheetExportSnapshot snap,
                                               CharacterSheetSpec spec,
                                               std::filesystem::path target_path,
                                               std::filesystem::path repo_root) {
  cancel();
  join_worker();

  const uint64_t gen = job_gen_.fetch_add(1) + 1;
  cancel_requested_.store(false);
  running_.store(true);

  QPointer<AtlasCharacterSheetExporter> self(this);
  worker_ = std::thread([self, gen, snap = std::move(snap), spec = std::move(spec),
                         target_path = std::move(target_path),
                         repo_root = std::move(repo_root)]() mutable {
    auto emit_progress = [&](int pct, const QString& stage) {
      if (!self || self->job_gen_.load() != gen) return;
      QMetaObject::invokeMethod(
          self,
          [self, gen, pct, stage]() {
            if (self && self->job_gen_.load() == gen) emit self->progress_changed(pct, stage);
          },
          Qt::QueuedConnection);
    };
    auto emit_done = [&](bool ok, const QString& saved, const QString& err) {
      if (!self || self->job_gen_.load() != gen) return;
      self->running_.store(false);
      QMetaObject::invokeMethod(
          self,
          [self, gen, ok, saved, err]() {
            if (self && self->job_gen_.load() == gen) emit self->finished(ok, saved, err);
          },
          Qt::QueuedConnection);
    };

    // Validate output path strictly outside repo BEFORE rendering (reusing #297 guard).
    std::string path_err;
    if (!rp::dashboard::atlas_tiles::validate_poster_export_path(target_path, repo_root,
                                                                 &path_err)) {
      emit_done(false, {}, QString::fromStdString(path_err));
      return;
    }

    QString render_err;
    const QImage img = render_character_sheet_image(
        snap, spec, &render_err,
        [&](int pct, const QString& st) { emit_progress((pct * 90) / 100, st); },
        self ? &self->cancel_requested_ : nullptr);
    if (img.isNull()) {
      emit_done(false, {}, render_err.isEmpty() ? QStringLiteral("Render failed.") : render_err);
      return;
    }
    if (self && self->cancel_requested_.load()) {
      emit_done(false, {}, QStringLiteral("Export cancelled."));
      return;
    }

    emit_progress(95, QStringLiteral("Writing PNG file…"));
    QString save_err;
    if (!rp::dashboard::atlas_tiles::save_poster_png(img, target_path, repo_root, &save_err)) {
      emit_done(false, {}, save_err);
      return;
    }

    emit_progress(100, QStringLiteral("Saved character sheet PNG."));
    emit_done(true, QString::fromStdString(target_path.string()), {});
  });
}

// ---------------------------------------------------------------------------
// Velvet "Export character sheet…" Dialog
// ---------------------------------------------------------------------------

AtlasCharacterSheetExportDialog::AtlasCharacterSheetExportDialog(
    CharacterSheetExportSnapshot snap,
    std::filesystem::path repo_root,
    std::filesystem::path data_root,
    QWidget* parent)
    : QDialog(parent),
      snap_(std::move(snap)),
      repo_root_(std::move(repo_root)),
      data_root_(std::move(data_root)),
      date_iso_(QDate::currentDate().toString(Qt::ISODate)) {
  setWindowTitle(QStringLiteral("Export Character Sheet — %1")
                     .arg(QString::fromStdString(snap_.data.name)));
  setMinimumWidth(520);
  setStyleSheet(
      "QDialog { background: #140d0a; color: #f0e2d0; }"
      "QGroupBox { border: 1px solid #463022; border-radius: 8px; margin-top: 10px; "
      "padding: 12px 10px 10px 10px; font-weight: bold; color: #e3b857; }"
      "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }"
      "QLabel { background: transparent; color: #e8dac8; }"
      "QLineEdit { background: #221711; color: #f4ece0; border: 1px solid #593e2c; "
      "border-radius: 5px; padding: 5px 8px; font-family: monospace; font-size: 12px; }"
      "QRadioButton, QCheckBox { background: transparent; color: #f0e2d0; spacing: 6px; }"
      "QProgressBar { background: #221711; border: 1px solid #4d3627; border-radius: 5px; "
      "text-align: center; color: #f0e2d0; height: 18px; }"
      "QProgressBar::chunk { background: #e3b857; border-radius: 4px; }"
      "QPushButton { background: #36251b; color: #f2e6d6; border: 1px solid #6b4e39; "
      "border-radius: 6px; padding: 6px 14px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e3b857; }"
      "QPushButton:disabled { opacity: 0.45; }");

  exporter_ = new AtlasCharacterSheetExporter(this);
  connect(exporter_, &AtlasCharacterSheetExporter::progress_changed, this,
          [this](int pct, const QString& stage) {
            if (progress_bar_) progress_bar_->setValue(pct);
            if (status_label_) status_label_->setText(stage);
          });
  connect(exporter_, &AtlasCharacterSheetExporter::finished, this,
          [this](bool ok, const QString& saved_path, const QString& error) {
            set_controls_enabled(true);
            if (ok) {
              last_saved_path_ = saved_path;
              if (progress_bar_) progress_bar_->setValue(100);
              if (status_label_) {
                status_label_->setStyleSheet("color: #56c492; font-weight: bold;");
                status_label_->setText(QStringLiteral("Saved: %1").arg(saved_path));
              }
            } else {
              if (status_label_) {
                status_label_->setStyleSheet("color: #f08a7e; font-weight: bold;");
                status_label_->setText(error.isEmpty() ? QStringLiteral("Export failed.") : error);
              }
            }
            emit export_finished(ok, saved_path, error);
          });

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(16, 14, 16, 14);
  root->setSpacing(10);

  // Card summary header.
  auto* hdr = new QLabel(
      QStringLiteral("<b>%1</b> · %2 · Confidence: %3 · %4")
          .arg(QString::fromStdString(snap_.data.name),
               QString::fromStdString(snap_.data.kind_label),
               QString::fromStdString(snap_.data.confidence),
               QString::fromStdString(snap_.data.open_questions_summary)),
      this);
  hdr->setWordWrap(true);
  root->addWidget(hdr);

  // Scale & Safe Share group.
  auto* opts_box = new QGroupBox(QStringLiteral("Card Options"), this);
  auto* opts_lay = new QVBoxLayout(opts_box);
  opts_lay->setSpacing(8);

  auto* scale_row = new QHBoxLayout();
  scale_1x_radio_ = new QRadioButton(QStringLiteral("Standard (1× · 1200 px wide)"), opts_box);
  scale_2x_radio_ = new QRadioButton(QStringLiteral("HiDPI Print (2× · 2400 px wide)"), opts_box);
  scale_1x_radio_->setChecked(true);
  connect(scale_1x_radio_, &QRadioButton::toggled, this, [this](bool on) {
    if (on) {
      refresh_default_filename_if_untouched();
      update_preview_labels();
    }
  });
  connect(scale_2x_radio_, &QRadioButton::toggled, this, [this](bool on) {
    if (on) {
      refresh_default_filename_if_untouched();
      update_preview_labels();
    }
  });
  scale_row->addWidget(scale_1x_radio_);
  scale_row->addWidget(scale_2x_radio_);
  scale_row->addStretch(1);
  opts_lay->addLayout(scale_row);

  safe_share_chk_ = new QCheckBox(
      QStringLiteral("Safe Share (mask portraits above T0 / unknown tier — Rule 7)"), opts_box);
  safe_share_chk_->setChecked(snap_.safe_share);
  if (snap_.safe_share) {
    safe_share_chk_->setEnabled(false);
    safe_share_chk_->setToolTip(
        QStringLiteral("Atlas Safe Share is ON; export cannot unmask >T0 portraits."));
  }
  connect(safe_share_chk_, &QCheckBox::toggled, this, [this]() {
    refresh_default_filename_if_untouched();
    update_preview_labels();
  });
  opts_lay->addWidget(safe_share_chk_);

  preview_label_ = new QLabel(opts_box);
  preview_label_->setStyleSheet("color: #b4a698; font-size: 11px;");
  preview_label_->setWordWrap(true);
  opts_lay->addWidget(preview_label_);
  root->addWidget(opts_box);

  // Output path group (defaults to $ROGUE_PLAY_DATA/atlas/exports/, never inside repo).
  auto* dest_box = new QGroupBox(QStringLiteral("Destination (outside repository)"), this);
  auto* dest_lay = new QHBoxLayout(dest_box);
  path_edit_ = new QLineEdit(dest_box);
  connect(path_edit_, &QLineEdit::textEdited, this, [this]() { path_user_edited_ = true; });
  dest_lay->addWidget(path_edit_, 1);
  browse_btn_ = new QPushButton(QStringLiteral("Browse…"), dest_box);
  connect(browse_btn_, &QPushButton::clicked, this, &AtlasCharacterSheetExportDialog::on_browse);
  dest_lay->addWidget(browse_btn_);
  root->addWidget(dest_box);

  progress_bar_ = new QProgressBar(this);
  progress_bar_->setRange(0, 100);
  progress_bar_->setValue(0);
  root->addWidget(progress_bar_);

  status_label_ = new QLabel(QStringLiteral("Ready to render off-thread CPU PNG card."), this);
  status_label_->setWordWrap(true);
  status_label_->setStyleSheet("color: #b4a698; font-size: 11px;");
  root->addWidget(status_label_);

  auto* btn_row = new QHBoxLayout();
  btn_row->addStretch(1);
  cancel_btn_ = new QPushButton(QStringLiteral("Close"), this);
  connect(cancel_btn_, &QPushButton::clicked, this, [this]() {
    if (exporter_ && exporter_->running()) {
      exporter_->cancel();
    } else {
      reject();
    }
  });
  btn_row->addWidget(cancel_btn_);

  export_btn_ = new QPushButton(QStringLiteral("Export PNG"), this);
  export_btn_->setStyleSheet(
      "QPushButton { background: #e3b857; color: #180f0a; border: 1px solid #f4d380; "
      "border-radius: 6px; padding: 6px 18px; font-weight: bold; }"
      "QPushButton:hover { background: #f0ca70; }");
  connect(export_btn_, &QPushButton::clicked, this,
          &AtlasCharacterSheetExportDialog::start_export_now);
  btn_row->addWidget(export_btn_);
  root->addLayout(btn_row);

  refresh_default_filename_if_untouched();
  update_preview_labels();
}

AtlasCharacterSheetExportDialog::~AtlasCharacterSheetExportDialog() {
  if (exporter_) exporter_->cancel();
}

void AtlasCharacterSheetExportDialog::set_scale(int scale) {
  if (scale >= 2) {
    if (scale_2x_radio_) scale_2x_radio_->setChecked(true);
  } else {
    if (scale_1x_radio_) scale_1x_radio_->setChecked(true);
  }
  refresh_default_filename_if_untouched();
  update_preview_labels();
}

void AtlasCharacterSheetExportDialog::set_safe_share_override(bool safe_share) {
  const bool eff = safe_share || snap_.safe_share;
  if (safe_share_chk_) safe_share_chk_->setChecked(eff);
  refresh_default_filename_if_untouched();
  update_preview_labels();
}

void AtlasCharacterSheetExportDialog::set_output_path(const QString& path) {
  path_user_edited_ = true;
  if (path_edit_) path_edit_->setText(path);
}

QString AtlasCharacterSheetExportDialog::output_path() const {
  return path_edit_ ? path_edit_->text().trimmed() : QString();
}

int AtlasCharacterSheetExportDialog::progress_value() const {
  return progress_bar_ ? progress_bar_->value() : 0;
}

QString AtlasCharacterSheetExportDialog::status_text() const {
  return status_label_ ? status_label_->text() : QString();
}

CharacterSheetSpec AtlasCharacterSheetExportDialog::build_spec() const {
  CharacterSheetSpec spec;
  spec.scale = (scale_2x_radio_ && scale_2x_radio_->isChecked()) ? 2 : 1;
  spec.safe_share = snap_.safe_share || (safe_share_chk_ && safe_share_chk_->isChecked());
  spec.show_mechanics = snap_.show_mechanics;
  spec.date_iso = date_iso_.toStdString();
  return spec;
}

void AtlasCharacterSheetExportDialog::refresh_default_filename_if_untouched() {
  if (path_user_edited_ || !path_edit_) return;
  const CharacterSheetSpec spec = build_spec();
  const auto dir = rp::dashboard::atlas_tiles::default_poster_export_dir(data_root_);
  const std::string fname =
      default_character_sheet_filename(snap_.data.id, spec.date_iso, spec.scale, spec.safe_share);
  path_edit_->setText(QString::fromStdString((dir / fname).string()));
}

void AtlasCharacterSheetExportDialog::update_preview_labels() {
  if (!preview_label_) return;
  const CharacterSheetSpec spec = build_spec();
  const auto [w, h] = compute_character_sheet_dimensions(snap_.data, spec.scale);
  const QString portrait_note =
      (portrait_visual_state(snap_.data.portrait, spec.safe_share) ==
       PortraitVisualState::SafeMasked)
          ? QStringLiteral("Portrait masked (T0 MASK)")
          : (snap_.data.portrait_state == PortraitVisualState::Missing
                 ? QStringLiteral("Portrait placeholder ('?' monogram)")
                 : QStringLiteral("Portrait included (%1)")
                       .arg(QString::fromStdString(snap_.data.portrait_tier_badge)));
  preview_label_->setText(QStringLiteral("Output: %1×%2 PNG · %3 · %4 §7 links · INTERNAL ONLY bar")
                              .arg(w)
                              .arg(h)
                              .arg(portrait_note)
                              .arg(snap_.data.relationships.size()));
}

void AtlasCharacterSheetExportDialog::set_controls_enabled(bool enabled) {
  if (scale_1x_radio_) scale_1x_radio_->setEnabled(enabled);
  if (scale_2x_radio_) scale_2x_radio_->setEnabled(enabled);
  if (safe_share_chk_) safe_share_chk_->setEnabled(enabled && !snap_.safe_share);
  if (path_edit_) path_edit_->setEnabled(enabled);
  if (browse_btn_) browse_btn_->setEnabled(enabled);
  if (export_btn_) export_btn_->setEnabled(enabled);
  if (cancel_btn_) cancel_btn_->setText(enabled ? QStringLiteral("Close") : QStringLiteral("Cancel"));
}

void AtlasCharacterSheetExportDialog::on_browse() {
  const QString current = output_path();
  const QString chosen = QFileDialog::getSaveFileName(
      this, QStringLiteral("Export Character Sheet PNG"), current,
      QStringLiteral("PNG Images (*.png)"));
  if (!chosen.isEmpty()) {
    set_output_path(chosen.endsWith(QStringLiteral(".png"), Qt::CaseInsensitive)
                        ? chosen
                        : (chosen + QStringLiteral(".png")));
  }
}

void AtlasCharacterSheetExportDialog::start_export_now() {
  if (!exporter_ || exporter_->running()) return;
  const QString dest = output_path();
  if (dest.isEmpty()) {
    if (status_label_) status_label_->setText(QStringLiteral("Please choose an output PNG path."));
    return;
  }
  set_controls_enabled(false);
  if (progress_bar_) progress_bar_->setValue(5);
  if (status_label_) {
    status_label_->setStyleSheet("color: #d8c6b2;");
    status_label_->setText(QStringLiteral("Starting off-thread PNG render…"));
  }
  exporter_->start_export(snap_, build_spec(), std::filesystem::path(dest.toStdString()),
                          repo_root_);
}

}  // namespace rp::dashboard::atlas_shell
