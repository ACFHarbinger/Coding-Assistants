#include "dashboard/screens/atlas/shell/atlas_cast_export.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDate>
#include <QDir>
#include <QFileDialog>
#include <QFont>
#include <QFontMetrics>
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
#include <system_error>
#include <utility>

#include "dashboard/screens/atlas/tiles/atlas_poster_export.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

QColor color_gold() { return QColor(227, 184, 87); }
QColor color_emerald() { return QColor(86, 196, 146); }
QColor color_amber() { return QColor(246, 173, 120); }
QColor color_violet() { return QColor(156, 136, 214); }
QColor color_cream() { return QColor(244, 236, 224); }
QColor color_muted() { return QColor(180, 166, 152); }

QColor confidence_accent_color(const std::string& conf) {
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

QColor kind_badge_accent(const std::string& kind) {
  const QString low = QString::fromStdString(kind).trimmed().toLower();
  if (low == QStringLiteral("playable")) return color_gold();
  if (low == QStringLiteral("boss")) return QColor(235, 118, 102);
  if (low == QStringLiteral("elite")) return color_amber();
  if (low == QStringLiteral("figure")) return color_emerald();
  return color_violet();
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

int measure_pill_width(const QString& text, const QFont& f, int pad_x = 18) {
  return QFontMetrics(f).horizontalAdvance(text) + pad_x;
}

void draw_centered_pill(QPainter& p,
                        const QRectF& rect,
                        const QString& text,
                        const QFont& f,
                        const QColor& fg,
                        const QColor& bg,
                        const QColor& border,
                        Qt::PenStyle pen_style = Qt::SolidLine) {
  p.save();
  p.setBrush(bg);
  QPen pen(border, 1.25, pen_style);
  if (pen_style == Qt::DashLine) pen.setDashPattern({4.0, 3.0});
  if (pen_style == Qt::DotLine) pen.setDashPattern({2.0, 3.0});
  p.setPen(pen);
  p.drawRoundedRect(rect, rect.height() * 0.5, rect.height() * 0.5);
  p.setFont(f);
  p.setPen(fg);
  p.drawText(rect, Qt::AlignCenter, text);
  p.restore();
}

void paint_contact_footer_bar(QPainter& p,
                              const QRectF& bar,
                              const ContactSheetCaption& cap,
                              const QFont& base_font,
                              bool safe_share) {
  p.save();
  p.fillRect(bar, QColor(18, 13, 22));
  p.setPen(QPen(QColor(227, 184, 87, 165), 1.5));
  p.drawLine(bar.topLeft(), bar.topRight());

  const double pad_x = 24.0;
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

void paint_contact_tile(QPainter& p,
                        const ContactSheetTileRect& tr,
                        const CharacterSheetExportSnapshot& snap,
                        bool spec_safe_share,
                        int scale,
                        const QFont& base_font) {
  const bool eff_safe = spec_safe_share || snap.safe_share;
  const PortraitVisualState pstate = portrait_visual_state(snap.data.portrait, eff_safe);
  const std::string tier_badge = portrait_tier_badge(snap.data.portrait, eff_safe);

  // Rule 7 defense-in-depth: NEVER paint unmasked above-T0 / unknown-tier pixels when Safe Share
  // is active!
  QImage eff_portrait = snap.portrait_image;
  if (eff_safe && pstate == PortraitVisualState::SafeMasked && !snap.portrait_is_server_mask) {
    eff_portrait = QImage();
  }
  if (pstate == PortraitVisualState::Missing) {
    eff_portrait = QImage();
  }

  const QColor conf_col = confidence_accent_color(snap.data.confidence);
  const Qt::PenStyle conf_pen = confidence_pen_style(snap.data.confidence);

  const QRectF card(tr.x, tr.y, tr.w, tr.h);
  p.save();
  p.setBrush(QColor(30, 22, 37, 245));
  p.setPen(QPen(QColor(82, 62, 92, 220), 1.3));
  p.drawRoundedRect(card, 14.0, 14.0);

  // Subtle top accent hairline keyed to confidence color.
  p.save();
  QPainterPath clip_card;
  clip_card.addRoundedRect(card.adjusted(1.0, 1.0, -1.0, -1.0), 13.0, 13.0);
  p.setClipPath(clip_card);
  p.fillRect(QRectF(card.left(), card.top(), card.width(), 4.0),
             QColor(conf_col.red(), conf_col.green(), conf_col.blue(), 190));
  p.restore();

  // Centered circular portrait medallion (136x136 logical px).
  const double d = 136.0;
  const double px = card.center().x() - d * 0.5;
  const double py = card.top() + 20.0;
  const QRectF circle(px, py, d, d);

  p.save();
  QPainterPath circle_clip;
  circle_clip.addEllipse(circle);
  p.setClipPath(circle_clip);

  if (pstate == PortraitVisualState::SafeMasked) {
    if (!eff_portrait.isNull() && snap.portrait_is_server_mask) {
      const QImage cropped =
          crop_head_portrait(eff_portrait, static_cast<int>(std::llround(d * scale)));
      p.drawImage(circle, cropped);
      p.fillRect(circle, QColor(24, 16, 30, 75));
    } else {
      QRadialGradient veil(circle.center(), d * 0.65);
      veil.setColorAt(0.0, QColor(62, 46, 72));
      veil.setColorAt(1.0, QColor(28, 20, 36));
      p.fillRect(circle, veil);
      // Subtle diagonal veil lines to read immediately as Safe Share mask.
      p.setPen(QPen(QColor(246, 173, 120, 36), 2.0));
      for (double offset = -d; offset < d * 1.5; offset += 16.0) {
        p.drawLine(QPointF(circle.left() + offset, circle.top()),
                   QPointF(circle.left() + offset - d * 0.7, circle.bottom()));
      }
    }
    QFont mask_f = base_font;
    mask_f.setBold(true);
    mask_f.setPixelSize(14);
    p.setFont(mask_f);
    p.setPen(color_amber());
    p.drawText(circle.adjusted(8, 0, -8, -10), Qt::AlignCenter, QStringLiteral("SAFE SHARE"));
    QFont sub_f = base_font;
    sub_f.setPixelSize(11);
    p.setFont(sub_f);
    p.setPen(QColor(225, 205, 190));
    p.drawText(circle.adjusted(8, 22, -8, 0), Qt::AlignCenter, QStringLiteral("T0 MASK"));
  } else if (pstate == PortraitVisualState::Missing || eff_portrait.isNull()) {
    QRadialGradient mg(circle.center(), d * 0.65);
    mg.setColorAt(0.0, QColor(52, 40, 74));
    mg.setColorAt(1.0, QColor(26, 20, 40));
    p.fillRect(circle, mg);
    QFont qf = base_font;
    qf.setBold(true);
    qf.setPixelSize(48);
    p.setFont(qf);
    p.setPen(color_violet());
    const QString initials = snap.data.portrait_initials.empty()
                                 ? QStringLiteral("?")
                                 : QString::fromStdString(snap.data.portrait_initials);
    p.drawText(circle, Qt::AlignCenter, initials);
  } else {
    const QImage cropped =
        crop_head_portrait(eff_portrait, static_cast<int>(std::llround(d * scale)));
    p.drawImage(circle, cropped);
  }
  p.restore();

  // Medallion outer ring keyed to confidence (or amber for Safe Share masked).
  QColor rim_col = (pstate == PortraitVisualState::SafeMasked) ? color_amber() : conf_col;
  Qt::PenStyle rim_style =
      (pstate == PortraitVisualState::Missing) ? Qt::DotLine : conf_pen;
  QPen rim_pen(rim_col, 2.8, rim_style);
  if (rim_style == Qt::DashLine) rim_pen.setDashPattern({5.0, 3.0});
  if (rim_style == Qt::DotLine) rim_pen.setDashPattern({2.0, 3.5});
  p.setBrush(Qt::NoBrush);
  p.setPen(rim_pen);
  p.drawEllipse(circle.adjusted(1.4, 1.4, -1.4, -1.4));

  // Tier pill anchored at bottom-right of medallion.
  {
    QFont tf = base_font;
    tf.setBold(true);
    tf.setPixelSize(10);
    const QString tq = QString::fromStdString(tier_badge.empty() ? "?" : tier_badge);
    const int tw = std::max(30, measure_pill_width(tq, tf, 14));
    const QRectF trect(circle.right() - tw + 6.0, circle.bottom() - 22.0, tw, 20.0);
    const bool is_mask = (pstate == PortraitVisualState::SafeMasked);
    const QColor tbg = is_mask ? QColor(58, 34, 24, 245) : QColor(24, 18, 32, 245);
    const QColor tborder = is_mask ? color_amber() : color_gold();
    const QColor tfg = is_mask ? color_amber() : color_cream();
    draw_centered_pill(p, trect, tq, tf, tfg, tbg, tborder);
  }

  // Character name (up to 2 lines, bold cream, centered).
  QFont name_f = base_font;
  name_f.setBold(true);
  name_f.setPixelSize(16);
  p.setFont(name_f);
  p.setPen(color_cream());
  const QRectF name_rect(card.left() + 14.0, circle.bottom() + 12.0, card.width() - 28.0, 44.0);
  const QString raw_name = QString::fromStdString(snap.data.name.empty() ? snap.data.id
                                                                         : snap.data.name);
  p.drawText(name_rect, Qt::AlignHCenter | Qt::AlignVCenter | Qt::TextWordWrap, raw_name);

  // Kind (+ Squad) pill row.
  QFont pill_f = base_font;
  pill_f.setBold(true);
  pill_f.setPixelSize(11);
  const QString kind_q = QString::fromStdString(
      snap.data.kind_label.empty() ? display_character_kind(snap.data.kind)
                                   : snap.data.kind_label);
  const QColor kind_col = kind_badge_accent(snap.data.kind);
  const int kw = measure_pill_width(kind_q, pill_f, 16);
  const bool has_squad = (snap.data.squad > 0);
  const QString squad_q = has_squad ? QStringLiteral("Squad %1").arg(snap.data.squad) : QString();
  const int sw = has_squad ? measure_pill_width(squad_q, pill_f, 16) : 0;
  const int row_gap = has_squad ? 8 : 0;
  const double row_w = kw + row_gap + sw;
  const double row_x = card.center().x() - row_w * 0.5;
  const double row_y = name_rect.bottom() + 8.0;

  draw_centered_pill(p, QRectF(row_x, row_y, kw, 22.0), kind_q, pill_f, kind_col,
                     QColor(kind_col.red(), kind_col.green(), kind_col.blue(), 28), kind_col);
  if (has_squad) {
    draw_centered_pill(p, QRectF(row_x + kw + row_gap, row_y, sw, 22.0), squad_q, pill_f,
                       color_gold(), QColor(58, 42, 20, 220), color_gold());
  }

  // Confidence chip row.
  const QString conf_q = QString::fromStdString(display_confidence(snap.data.confidence));
  const int cw = measure_pill_width(conf_q, pill_f, 18);
  const double conf_y = row_y + 28.0;
  draw_centered_pill(p, QRectF(card.center().x() - cw * 0.5, conf_y, cw, 22.0), conf_q, pill_f,
                     conf_col, QColor(conf_col.red(), conf_col.green(), conf_col.blue(), 24),
                     conf_col, conf_pen);

  // Subtle canon metadata footer inside tile (home pins / relationships / open questions).
  QStringList meta_parts;
  if (!snap.data.home_pins.empty()) {
    meta_parts << QStringLiteral("%1 pin%2")
                      .arg(snap.data.home_pins.size())
                      .arg(snap.data.home_pins.size() == 1 ? "" : "s");
  }
  if (!snap.data.relationships.empty()) {
    meta_parts << QStringLiteral("%1 link%2")
                      .arg(snap.data.relationships.size())
                      .arg(snap.data.relationships.size() == 1 ? "" : "s");
  }
  if (snap.data.open_questions_loaded && snap.data.open_questions_count > 0) {
    meta_parts << QStringLiteral("%1 open Q%2")
                      .arg(snap.data.open_questions_count)
                      .arg(snap.data.open_questions_count == 1 ? "" : "s");
  }
  if (!meta_parts.isEmpty()) {
    QFont meta_f = base_font;
    meta_f.setPixelSize(11);
    p.setFont(meta_f);
    p.setPen(color_muted());
    p.drawText(QRectF(card.left() + 12.0, conf_y + 26.0, card.width() - 24.0, 20.0),
               Qt::AlignCenter, meta_parts.join(QStringLiteral(" · ")));
  }

  p.restore();
}

}  // namespace

QImage render_contact_sheet_image(
    const std::vector<CharacterSheetExportSnapshot>& snaps,
    const CastExportSpec& spec,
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

  if (snaps.empty()) {
    return fail(QStringLiteral("Cannot render contact sheet: no characters matched the filter."));
  }
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  CastExportSpec eff_spec = spec;
  eff_spec.scale = std::clamp(spec.scale, 1, 2);
  bool any_snap_safe = false;
  for (const auto& s : snaps) {
    if (s.safe_share) {
      any_snap_safe = true;
      break;
    }
  }
  eff_spec.safe_share = spec.safe_share || any_snap_safe;

  const ContactSheetLayout layout = compute_contact_sheet_layout(
      static_cast<int>(snaps.size()), eff_spec.contact_columns, eff_spec.scale);

  report(10, QStringLiteral("Allocating %1×%2 contact sheet…").arg(layout.out_w).arg(layout.out_h));
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  QImage img(layout.out_w, layout.out_h, QImage::Format_ARGB32_Premultiplied);
  if (img.isNull()) {
    return fail(QStringLiteral("Failed to allocate contact sheet image buffer."));
  }
  img.fill(QColor(15, 11, 19));

  QPainter p(&img);
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  p.scale(layout.scale, layout.scale);

  const QFont base_font = snaps.front().base_font;
  const double lw = static_cast<double>(layout.logical_w);
  const double lh = static_cast<double>(layout.logical_h);

  // Velvet atmospheric background.
  QRadialGradient bg(QPointF(lw * 0.5, 140.0), std::max(lw, lh) * 0.85);
  bg.setColorAt(0.0, QColor(36, 24, 44));
  bg.setColorAt(0.55, QColor(20, 14, 26));
  bg.setColorAt(1.0, QColor(13, 9, 17));
  p.fillRect(QRectF(0, 0, lw, lh), bg);

  // Subtle gold perimeter frame.
  p.setPen(QPen(QColor(227, 184, 87, 90), 1.5));
  p.setBrush(Qt::NoBrush);
  p.drawRect(QRectF(0.75, 0.75, lw - 1.5, lh - 1.5));

  // Header band.
  const double pad = static_cast<double>(layout.outer_pad);
  QFont eyebrow_f = base_font;
  eyebrow_f.setBold(true);
  eyebrow_f.setPixelSize(12);
  eyebrow_f.setLetterSpacing(QFont::PercentageSpacing, 112.0);
  p.setFont(eyebrow_f);
  p.setPen(color_gold());
  p.drawText(QRectF(pad, 20.0, lw - pad * 2.0, 20.0), Qt::AlignLeft | Qt::AlignVCenter,
             QStringLiteral("LORE ATLAS · CAST CONTACT SHEET"));

  QFont title_f = base_font;
  title_f.setBold(true);
  title_f.setPixelSize(28);
  p.setFont(title_f);
  p.setPen(color_cream());
  const QString filter_q = QString::fromStdString(format_cast_filter_label(eff_spec.filter));
  p.drawText(QRectF(pad, 44.0, lw - pad * 2.0 - 260.0, 38.0), Qt::AlignLeft | Qt::AlignVCenter,
             filter_q);

  // Right-aligned header summary pills (count + optional Safe Share badge).
  QFont hpill_f = base_font;
  hpill_f.setBold(true);
  hpill_f.setPixelSize(12);
  const QString count_q = QStringLiteral("%1 character%2")
                              .arg(snaps.size())
                              .arg(snaps.size() == 1 ? "" : "s");
  double rx = lw - pad;
  if (eff_spec.safe_share) {
    const QString safe_q = QStringLiteral("SAFE SHARE · T0 MASK");
    const int sw = measure_pill_width(safe_q, hpill_f, 20);
    rx -= sw;
    draw_centered_pill(p, QRectF(rx, 48.0, sw, 28.0), safe_q, hpill_f, color_amber(),
                       QColor(60, 34, 24, 240), color_amber());
    rx -= 10.0;
  }
  {
    const int cw = measure_pill_width(count_q, hpill_f, 20);
    rx -= cw;
    draw_centered_pill(p, QRectF(rx, 48.0, cw, 28.0), count_q, hpill_f, color_gold(),
                       QColor(46, 34, 24, 240), color_gold());
  }

  // Header gold divider line.
  p.setPen(QPen(QColor(227, 184, 87, 130), 1.4));
  p.drawLine(QPointF(pad, layout.header_h - 6.0), QPointF(lw - pad, layout.header_h - 6.0));

  // Paint character tiles.
  const std::size_t n = snaps.size();
  for (std::size_t i = 0; i < n; ++i) {
    if (cancelled()) return fail(QStringLiteral("Export cancelled."));
    paint_contact_tile(p, layout.tiles[i], snaps[i], eff_spec.safe_share, layout.scale, base_font);
    const int pct = 15 + static_cast<int>((75.0 * static_cast<double>(i + 1)) /
                                          static_cast<double>(n));
    report(pct, QStringLiteral("Contact sheet tile %1/%2…").arg(i + 1).arg(n));
  }

  // Mandatory INTERNAL ONLY footer bar.
  const ContactSheetCaption cap = format_contact_sheet_caption(eff_spec, layout);
  const QRectF footer(0.0, lh - layout.footer_h, lw, layout.footer_h);
  paint_contact_footer_bar(p, footer, cap, base_font, eff_spec.safe_share);

  p.end();
  report(95, QStringLiteral("Contact sheet rendered."));
  return img;
}

// ===========================================================================
// AtlasCastExporter (off-UI-thread batch worker)
// ===========================================================================
AtlasCastExporter::AtlasCastExporter(QObject* parent) : QObject(parent) {
  qRegisterMetaType<rp::dashboard::atlas_shell::CastExportResult>(
      "rp::dashboard::atlas_shell::CastExportResult");
}

AtlasCastExporter::~AtlasCastExporter() {
  cancel();
  join_worker();
}

void AtlasCastExporter::cancel() { cancel_requested_.store(true); }

void AtlasCastExporter::join_worker() {
  if (worker_.joinable()) {
    worker_.join();
  }
  running_.store(false);
}

void AtlasCastExporter::start_export(std::vector<CharacterSheetExportSnapshot> snaps,
                                     CastExportSpec spec,
                                     std::filesystem::path target_dir,
                                     std::filesystem::path repo_root) {
  cancel();
  join_worker();

  cancel_requested_.store(false);
  running_.store(true);
  const uint64_t gen = ++job_gen_;
  QPointer<AtlasCastExporter> self(this);

  worker_ = std::thread([this, self, gen, snaps = std::move(snaps), spec = std::move(spec),
                         target_dir = std::move(target_dir),
                         repo_root = std::move(repo_root)]() mutable {
    auto emit_progress = [&](int done_steps, int total_steps, int pct, const QString& stage) {
      if (!self || job_gen_.load() != gen) return;
      QMetaObject::invokeMethod(
          self,
          [self, gen, done_steps, total_steps, pct, stage]() {
            if (!self || self->job_gen_.load() != gen) return;
            emit self->progress_changed(done_steps, total_steps, pct, stage);
          },
          Qt::QueuedConnection);
    };
    auto emit_done = [&](CastExportResult res) {
      running_.store(false);
      if (!self || job_gen_.load() != gen) return;
      QMetaObject::invokeMethod(
          self,
          [self, gen, res = std::move(res)]() {
            if (!self || self->job_gen_.load() != gen) return;
            emit self->finished(res);
          },
          Qt::QueuedConnection);
    };

    CastExportResult res;
    res.output_dir = QString::fromStdString(target_dir.string());

    if (snaps.empty()) {
      res.error = QStringLiteral("No characters matched the selected cast filter.");
      emit_done(std::move(res));
      return;
    }

    std::string dir_err;
    if (!validate_cast_export_dir(target_dir, repo_root, &dir_err)) {
      res.error = QString::fromStdString(dir_err);
      emit_done(std::move(res));
      return;
    }

    std::error_code ec;
    std::filesystem::create_directories(target_dir, ec);
    if (ec) {
      res.error = QStringLiteral("Could not create export folder %1: %2")
                      .arg(res.output_dir, QString::fromStdString(ec.message()));
      emit_done(std::move(res));
      return;
    }

    spec.scale = std::clamp(spec.scale, 1, 2);
    const int n = static_cast<int>(snaps.size());
    const int total_steps = n + 1;  // N character sheets + 1 contact sheet

    for (int i = 0; i < n; ++i) {
      if (cancel_requested_.load() || job_gen_.load() != gen) {
        res.cancelled = true;
        res.error = QStringLiteral("Cast export cancelled after %1/%2 sheets.").arg(i).arg(n);
        emit_done(std::move(res));
        return;
      }

      const auto& snap = snaps[static_cast<std::size_t>(i)];
      const QString display_name = QString::fromStdString(
          snap.data.name.empty() ? snap.data.id : snap.data.name);
      const int pct_start = static_cast<int>((100.0 * static_cast<double>(i)) / total_steps);
      emit_progress(i, total_steps, pct_start,
                    QStringLiteral("Rendering sheet %1/%2: %3…").arg(i + 1).arg(n).arg(display_name));

      CharacterSheetSpec char_spec;
      char_spec.scale = spec.scale;
      char_spec.safe_share = spec.safe_share || snap.safe_share;
      char_spec.show_mechanics = spec.show_mechanics;
      char_spec.date_iso = spec.date_iso;

      QString err;
      const QImage card =
          render_character_sheet_image(snap, char_spec, &err, {}, &cancel_requested_);
      if (cancel_requested_.load() || job_gen_.load() != gen) {
        res.cancelled = true;
        res.error = QStringLiteral("Cast export cancelled.");
        emit_done(std::move(res));
        return;
      }
      if (card.isNull()) {
        res.error = err.isEmpty()
                        ? QStringLiteral("Failed to render character sheet for %1.").arg(display_name)
                        : err;
        emit_done(std::move(res));
        return;
      }

      const std::filesystem::path card_path =
          target_dir / cast_member_sheet_filename(snap.data.id, char_spec.scale, char_spec.safe_share);
      if (!rp::dashboard::atlas_tiles::save_poster_png(card, card_path, repo_root, &err)) {
        res.error = err.isEmpty() ? QStringLiteral("Failed to write PNG for %1.").arg(display_name)
                                  : err;
        emit_done(std::move(res));
        return;
      }
      res.sheet_paths.push_back(QString::fromStdString(card_path.string()));
    }

    if (cancel_requested_.load() || job_gen_.load() != gen) {
      res.cancelled = true;
      res.error = QStringLiteral("Cast export cancelled before contact sheet.");
      emit_done(std::move(res));
      return;
    }

    const int pct_contact = static_cast<int>((100.0 * static_cast<double>(n)) / total_steps);
    emit_progress(n, total_steps, pct_contact, QStringLiteral("Rendering contact sheet…"));

    QString cs_err;
    const QImage contact =
        render_contact_sheet_image(snaps, spec, &cs_err, {}, &cancel_requested_);
    if (cancel_requested_.load() || job_gen_.load() != gen) {
      res.cancelled = true;
      res.error = QStringLiteral("Cast export cancelled.");
      emit_done(std::move(res));
      return;
    }
    if (contact.isNull()) {
      res.error = cs_err.isEmpty() ? QStringLiteral("Failed to render contact sheet.") : cs_err;
      emit_done(std::move(res));
      return;
    }

    bool any_safe = spec.safe_share;
    for (const auto& s : snaps) {
      if (s.safe_share) any_safe = true;
    }
    const std::filesystem::path cs_path =
        target_dir / contact_sheet_filename(spec.scale, any_safe);
    if (!rp::dashboard::atlas_tiles::save_poster_png(contact, cs_path, repo_root, &cs_err)) {
      res.error = cs_err.isEmpty() ? QStringLiteral("Failed to save contact sheet PNG.") : cs_err;
      emit_done(std::move(res));
      return;
    }

    res.contact_sheet_path = QString::fromStdString(cs_path.string());
    res.ok = true;
    emit_progress(total_steps, total_steps, 100,
                  QStringLiteral("Exported %1 sheets + contact sheet.").arg(n));
    emit_done(std::move(res));
  });
}

// ===========================================================================
// AtlasCastExportDialog (Velvet modal dialog)
// ===========================================================================
AtlasCastExportDialog::AtlasCastExportDialog(CountProvider count_provider,
                                             SnapshotProvider snapshot_provider,
                                             bool atlas_safe_share,
                                             bool show_mechanics,
                                             std::filesystem::path repo_root,
                                             std::filesystem::path data_root,
                                             QWidget* parent)
    : QDialog(parent),
      count_provider_(std::move(count_provider)),
      snapshot_provider_(std::move(snapshot_provider)),
      atlas_safe_share_(atlas_safe_share),
      show_mechanics_(show_mechanics),
      repo_root_(std::move(repo_root)),
      data_root_(std::move(data_root)),
      date_iso_(QDate::currentDate().toString(Qt::ISODate)),
      exporter_(new AtlasCastExporter(this)) {
  setWindowTitle(QStringLiteral("Export Cast Sheets & Contact Sheet"));
  setMinimumWidth(640);
  setStyleSheet(
      "QDialog { background: #17101c; color: #f2e6d6; }"
      "QGroupBox { color: #e5b254; font-weight: bold; border: 1px solid #4c3852; "
      "border-radius: 8px; margin-top: 10px; padding: 10px; }"
      "QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }"
      "QLabel { color: #e8dccb; }"
      "QComboBox, QLineEdit { background: #24192b; color: #f2e6d6; border: 1px solid #6b4e73; "
      "border-radius: 6px; padding: 5px 8px; }"
      "QComboBox:focus, QLineEdit:focus { border-color: #e5b254; }"
      "QRadioButton, QCheckBox { color: #f2e6d6; spacing: 6px; }"
      "QProgressBar { background: #24192b; border: 1px solid #594162; border-radius: 6px; "
      "text-align: center; color: #f2e6d6; height: 20px; }"
      "QProgressBar::chunk { background: #e5b254; border-radius: 5px; }"
      "QPushButton { background: #2c1f34; color: #f2e6d6; border: 1px solid #76563e; "
      "border-radius: 8px; padding: 6px 14px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; color: #f6d37b; }"
      "QPushButton:disabled { color: #7f7386; border-color: #3f3146; }"
      "QPushButton#primaryExportBtn { background: #4a3518; color: #f6d37b; "
      "border: 1px solid #e5b254; }"
      "QPushButton#primaryExportBtn:hover { background: #604520; }");

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(16, 14, 16, 14);
  root->setSpacing(10);

  auto* subtitle = new QLabel(
      QStringLiteral("Exports one character sheet PNG per matched cast member plus one contact "
                     "sheet PNG into a dated folder outside the repository."),
      this);
  subtitle->setWordWrap(true);
  subtitle->setStyleSheet(QStringLiteral("color: #c8b9c9; font-size: 12px;"));
  root->addWidget(subtitle);

  // Filter group: Kind + Squad.
  auto* filter_box = new QGroupBox(QStringLiteral("Cast Filter"), this);
  auto* filter_row = new QHBoxLayout(filter_box);
  filter_row->setSpacing(10);

  filter_row->addWidget(new QLabel(QStringLiteral("Kind:"), filter_box));
  kind_combo_ = new QComboBox(filter_box);
  kind_combo_->addItem(QStringLiteral("All kinds"), QStringLiteral(""));
  kind_combo_->addItem(QStringLiteral("Playable"), QStringLiteral("playable"));
  kind_combo_->addItem(QStringLiteral("Boss"), QStringLiteral("boss"));
  kind_combo_->addItem(QStringLiteral("Elite"), QStringLiteral("elite"));
  kind_combo_->addItem(QStringLiteral("Figure"), QStringLiteral("figure"));
  kind_combo_->addItem(QStringLiteral("Anonymous"), QStringLiteral("anonymous"));
  filter_row->addWidget(kind_combo_, 1);

  filter_row->addWidget(new QLabel(QStringLiteral("Squad:"), filter_box));
  squad_combo_ = new QComboBox(filter_box);
  squad_combo_->addItem(QStringLiteral("All squads"), 0);
  squad_combo_->addItem(QStringLiteral("Squad 1"), 1);
  squad_combo_->addItem(QStringLiteral("Squad 2"), 2);
  filter_row->addWidget(squad_combo_, 1);
  root->addWidget(filter_box);

  // Options group: Resolution + Safe Share.
  auto* opt_box = new QGroupBox(QStringLiteral("Render Options"), this);
  auto* opt_col = new QVBoxLayout(opt_box);
  opt_col->setSpacing(8);

  auto* scale_row = new QHBoxLayout();
  scale_1x_radio_ = new QRadioButton(QStringLiteral("1× Standard"), opt_box);
  scale_2x_radio_ = new QRadioButton(QStringLiteral("2× HiDPI"), opt_box);
  scale_1x_radio_->setChecked(true);
  scale_row->addWidget(scale_1x_radio_);
  scale_row->addWidget(scale_2x_radio_);
  scale_row->addStretch(1);
  opt_col->addLayout(scale_row);

  safe_share_chk_ = new QCheckBox(
      QStringLiteral("Safe Share (T0 mask on above-T0 / unknown portraits on sheets and contact sheet)"),
      opt_box);
  safe_share_chk_->setChecked(atlas_safe_share_);
  if (atlas_safe_share_) {
    safe_share_chk_->setEnabled(false);
    safe_share_chk_->setToolTip(
        QStringLiteral("Safe Share is active in the Lore Atlas and cannot be downgraded for export."));
  }
  opt_col->addWidget(safe_share_chk_);
  root->addWidget(opt_box);

  // Destination folder group.
  auto* dir_box = new QGroupBox(QStringLiteral("Destination Folder (outside repository)"), this);
  auto* dir_row = new QHBoxLayout(dir_box);
  dir_edit_ = new QLineEdit(dir_box);
  browse_btn_ = new QPushButton(QStringLiteral("Browse…"), dir_box);
  dir_row->addWidget(dir_edit_, 1);
  dir_row->addWidget(browse_btn_);
  root->addWidget(dir_box);

  // Preview + progress.
  preview_label_ = new QLabel(this);
  preview_label_->setWordWrap(true);
  preview_label_->setStyleSheet(QStringLiteral("color: #f6d37b; font-size: 12px; font-weight: bold;"));
  root->addWidget(preview_label_);

  progress_bar_ = new QProgressBar(this);
  progress_bar_->setRange(0, 100);
  progress_bar_->setValue(0);
  root->addWidget(progress_bar_);

  status_label_ = new QLabel(QStringLiteral("Ready to export."), this);
  status_label_->setWordWrap(true);
  status_label_->setStyleSheet(QStringLiteral("color: #c8b9c9; font-size: 12px;"));
  root->addWidget(status_label_);

  // Buttons.
  auto* btn_row = new QHBoxLayout();
  btn_row->addStretch(1);
  cancel_btn_ = new QPushButton(QStringLiteral("Close"), this);
  export_btn_ = new QPushButton(QStringLiteral("Export Cast"), this);
  export_btn_->setObjectName(QStringLiteral("primaryExportBtn"));
  btn_row->addWidget(cancel_btn_);
  btn_row->addWidget(export_btn_);
  root->addLayout(btn_row);

  // Connections.
  connect(kind_combo_, &QComboBox::currentIndexChanged, this, [this]() {
    refresh_default_dir_if_untouched();
    update_preview_labels();
  });
  connect(squad_combo_, &QComboBox::currentIndexChanged, this, [this]() {
    refresh_default_dir_if_untouched();
    update_preview_labels();
  });
  connect(scale_1x_radio_, &QRadioButton::toggled, this, [this]() { update_preview_labels(); });
  connect(scale_2x_radio_, &QRadioButton::toggled, this, [this]() { update_preview_labels(); });
  connect(safe_share_chk_, &QCheckBox::toggled, this, [this]() {
    refresh_default_dir_if_untouched();
    update_preview_labels();
  });
  connect(dir_edit_, &QLineEdit::textEdited, this, [this]() { dir_user_edited_ = true; });
  connect(browse_btn_, &QPushButton::clicked, this, [this]() { on_browse(); });
  connect(export_btn_, &QPushButton::clicked, this, [this]() { start_export_now(); });
  connect(cancel_btn_, &QPushButton::clicked, this, [this]() {
    if (is_exporting()) {
      cancel_export_now();
    } else {
      reject();
    }
  });

  connect(exporter_, &AtlasCastExporter::progress_changed, this,
          [this](int /*done_steps*/, int /*total_steps*/, int pct, const QString& stage) {
            progress_bar_->setValue(pct);
            status_label_->setText(stage);
          });
  connect(exporter_, &AtlasCastExporter::finished, this, [this](const CastExportResult& res) {
    last_result_ = res;
    set_controls_enabled(true);
    if (res.ok) {
      progress_bar_->setValue(100);
      status_label_->setText(QStringLiteral("Saved %1 character sheets + contact sheet to %2")
                                 .arg(res.sheet_paths.size())
                                 .arg(res.output_dir));
    } else if (res.cancelled) {
      status_label_->setText(res.error.isEmpty() ? QStringLiteral("Cast export cancelled.")
                                                 : res.error);
    } else {
      status_label_->setText(QStringLiteral("Export failed: %1").arg(res.error));
    }
    emit export_finished(res);
  });

  refresh_default_dir_if_untouched();
  update_preview_labels();
}

AtlasCastExportDialog::~AtlasCastExportDialog() {
  if (exporter_) exporter_->cancel();
}

void AtlasCastExportDialog::set_kind_filter(const QString& kind) {
  const QString low = kind.trimmed().toLower();
  const int idx = kind_combo_->findData(low);
  if (idx >= 0) {
    kind_combo_->setCurrentIndex(idx);
  }
}

void AtlasCastExportDialog::set_squad_filter(int squad) {
  const int idx = squad_combo_->findData(squad);
  if (idx >= 0) {
    squad_combo_->setCurrentIndex(idx);
  }
}

void AtlasCastExportDialog::set_scale(int scale) {
  if (scale >= 2) {
    scale_2x_radio_->setChecked(true);
  } else {
    scale_1x_radio_->setChecked(true);
  }
}

void AtlasCastExportDialog::set_safe_share_override(bool safe_share) {
  if (atlas_safe_share_) {
    safe_share_chk_->setChecked(true);
    return;
  }
  safe_share_chk_->setChecked(safe_share);
}

void AtlasCastExportDialog::set_output_dir(const QString& dir_path) {
  dir_user_edited_ = true;
  dir_edit_->setText(dir_path);
}

QString AtlasCastExportDialog::output_dir() const { return dir_edit_->text().trimmed(); }

CastExportFilter AtlasCastExportDialog::current_filter() const {
  CastExportFilter f;
  if (kind_combo_) {
    f.kind = kind_combo_->currentData().toString().toStdString();
  }
  if (squad_combo_) {
    f.squad = squad_combo_->currentData().toInt();
  }
  return f;
}

int AtlasCastExportDialog::progress_value() const { return progress_bar_->value(); }

QString AtlasCastExportDialog::status_text() const { return status_label_->text(); }

CastExportSpec AtlasCastExportDialog::build_spec() const {
  CastExportSpec spec;
  spec.filter = current_filter();
  spec.scale = scale_2x_radio_->isChecked() ? 2 : 1;
  spec.safe_share = atlas_safe_share_ || safe_share_chk_->isChecked();
  spec.show_mechanics = show_mechanics_;
  spec.date_iso = date_iso_.toStdString();
  return spec;
}

void AtlasCastExportDialog::refresh_default_dir_if_untouched() {
  if (dir_user_edited_) return;
  const CastExportSpec spec = build_spec();
  const auto def_dir =
      default_cast_export_dir(data_root_, spec.date_iso, spec.filter, spec.safe_share);
  dir_edit_->setText(QString::fromStdString(def_dir.string()));
}

void AtlasCastExportDialog::update_preview_labels() {
  const CastExportSpec spec = build_spec();
  matched_count_ = count_provider_ ? count_provider_(spec.filter) : 0;
  const ContactSheetLayout layout = compute_contact_sheet_layout(matched_count_, 0, spec.scale);
  if (matched_count_ <= 0) {
    preview_label_->setText(QStringLiteral("0 characters matched this filter."));
    export_btn_->setEnabled(!is_exporting() && false);
    return;
  }
  const QString safe_note =
      spec.safe_share ? QStringLiteral(" · Safe Share T0 MASK ON") : QString();
  preview_label_->setText(
      QStringLiteral("%1 character%2 matched → %1 sheet PNG%2 + 1 contact sheet (%3×%4 px, %5×%6 grid)%7")
          .arg(matched_count_)
          .arg(QString(matched_count_ == 1 ? "" : "s"), QString::number(layout.out_w),
               QString::number(layout.out_h), QString::number(layout.columns),
               QString::number(layout.rows), safe_note));
  if (!is_exporting()) {
    export_btn_->setEnabled(true);
  }
}

void AtlasCastExportDialog::set_controls_enabled(bool enabled) {
  kind_combo_->setEnabled(enabled);
  squad_combo_->setEnabled(enabled);
  scale_1x_radio_->setEnabled(enabled);
  scale_2x_radio_->setEnabled(enabled);
  safe_share_chk_->setEnabled(enabled && !atlas_safe_share_);
  dir_edit_->setEnabled(enabled);
  browse_btn_->setEnabled(enabled);
  export_btn_->setEnabled(enabled && matched_count_ > 0);
  cancel_btn_->setText(enabled ? QStringLiteral("Close") : QStringLiteral("Cancel Export"));
}

void AtlasCastExportDialog::on_browse() {
  const QString start_dir = dir_edit_->text().trimmed().isEmpty()
                                ? QDir::homePath()
                                : dir_edit_->text().trimmed();
  const QString chosen = QFileDialog::getExistingDirectory(
      this, QStringLiteral("Choose Cast Export Folder"), start_dir);
  if (!chosen.isEmpty()) {
    set_output_dir(chosen);
  }
}

void AtlasCastExportDialog::start_export_now() {
  if (is_exporting()) return;
  const CastExportSpec spec = build_spec();
  const std::filesystem::path target_dir = dir_edit_->text().trimmed().toStdString();
  std::string dir_err;
  if (!validate_cast_export_dir(target_dir, repo_root_, &dir_err)) {
    last_result_ = CastExportResult{};
    last_result_.ok = false;
    last_result_.output_dir = dir_edit_->text().trimmed();
    last_result_.error = QString::fromStdString(dir_err);
    status_label_->setText(QStringLiteral("Export blocked: %1").arg(last_result_.error));
    emit export_finished(last_result_);
    return;
  }

  std::vector<CharacterSheetExportSnapshot> snaps;
  if (snapshot_provider_) {
    snaps = snapshot_provider_(spec.filter, spec.safe_share);
  }
  if (snaps.empty()) {
    last_result_ = CastExportResult{};
    last_result_.ok = false;
    last_result_.output_dir = dir_edit_->text().trimmed();
    last_result_.error = QStringLiteral("No characters matched the selected cast filter.");
    status_label_->setText(last_result_.error);
    emit export_finished(last_result_);
    return;
  }

  progress_bar_->setValue(0);
  status_label_->setText(
      QStringLiteral("Starting cast export (%1 characters)…").arg(snaps.size()));
  set_controls_enabled(false);
  exporter_->start_export(std::move(snaps), spec, target_dir, repo_root_);
}

void AtlasCastExportDialog::cancel_export_now() {
  if (!is_exporting()) return;
  status_label_->setText(QStringLiteral("Cancelling cast export…"));
  exporter_->cancel();
}

}  // namespace rp::dashboard::atlas_shell
