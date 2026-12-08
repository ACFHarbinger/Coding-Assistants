#include "atlas_poster_export.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QClipboard>
#include <QDate>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QFont>
#include <QFontMetrics>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMetaObject>
#include <QPainter>
#include <QPointer>
#include <QProgressBar>
#include <QPushButton>
#include <QRadioButton>
#include <QSaveFile>
#include <QSpinBox>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <utility>

namespace rp::dashboard::atlas_tiles {

using rp::dashboard::atlas::AtlasMapWidget;
using rp::dashboard::atlas::MapView;

namespace {

std::vector<QImage> build_fallback_pyramid_images(const QImage& plate,
                                                  const std::vector<PyramidLevel>& levels) {
  std::vector<QImage> out;
  out.reserve(levels.size());
  QImage prev = plate.convertToFormat(QImage::Format_ARGB32_Premultiplied);
  for (const auto& lv : levels) {
    if (lv.index > 0) {
      prev = prev.scaled(lv.width, lv.height, Qt::IgnoreAspectRatio, Qt::SmoothTransformation);
    }
    out.push_back(prev);
  }
  return out;
}

void paint_caption_bar(QPainter& p, const QRect& bar, const PosterCaption& cap,
                       const QFont& base_font, bool safe_share) {
  p.save();
  p.setRenderHint(QPainter::Antialiasing, true);
  p.setRenderHint(QPainter::TextAntialiasing, true);

  // Dark Velvet footer strip with antique-gold top hairline.
  p.fillRect(bar, QColor(18, 13, 22));
  p.setPen(QPen(QColor(227, 184, 87, 155), std::max(1.0, bar.height() * 0.03)));
  p.drawLine(bar.left(), bar.top(), bar.right(), bar.top());

  const int pad_x = std::max(14, bar.height() / 2);
  const int badge_px = std::clamp(static_cast<int>(std::llround(bar.height() * 0.34)), 10, 30);
  const int text_px = std::clamp(static_cast<int>(std::llround(bar.height() * 0.36)), 10, 32);

  // Left badge: "INTERNAL ONLY" (always visible, unmistakable).
  QFont badge_f = base_font;
  badge_f.setBold(true);
  badge_f.setPixelSize(badge_px);
  const QFontMetrics bfm(badge_f);
  const QString badge_q = QString::fromStdString(cap.badge_text);
  const int bw = bfm.horizontalAdvance(badge_q) + std::max(16, badge_px);
  const int bh = std::clamp(static_cast<int>(std::llround(bar.height() * 0.62)), 20, bar.height() - 8);
  const QRect badge_rect(bar.left() + pad_x, bar.top() + (bar.height() - bh) / 2, bw, bh);

  p.setBrush(QColor(58, 22, 28, 240));
  p.setPen(QPen(QColor(235, 118, 102), std::max(1.2, bar.height() * 0.032)));
  p.drawRoundedRect(badge_rect, bh * 0.28, bh * 0.28);
  p.setFont(badge_f);
  p.setPen(QColor(255, 226, 214));
  p.drawText(badge_rect, Qt::AlignCenter, badge_q);

  // Right text: dimensions, zoom, and Safe Share indicator.
  QFont text_f = base_font;
  text_f.setBold(false);
  text_f.setPixelSize(text_px);
  const QFontMetrics tfm(text_f);
  const QString right_q = QString::fromStdString(cap.right_text);
  const int rw = tfm.horizontalAdvance(right_q) + 8;
  const QRect right_rect(bar.right() - pad_x - rw, bar.top(), rw, bar.height());
  p.setFont(text_f);
  p.setPen(safe_share ? QColor(246, 173, 120) : QColor(205, 196, 184));
  p.drawText(right_rect, Qt::AlignRight | Qt::AlignVCenter, right_q);

  // Left-middle text: date + plate SHA-256 hash.
  const int left_x = badge_rect.right() + std::max(12, pad_x / 2);
  const int left_w = std::max(40, right_rect.left() - left_x - 12);
  const QString left_q =
      tfm.elidedText(QString::fromStdString(cap.left_text), Qt::ElideRight, left_w);
  p.setPen(QColor(242, 236, 226));
  p.drawText(QRect(left_x, bar.top(), left_w, bar.height()), Qt::AlignLeft | Qt::AlignVCenter,
             left_q);

  p.restore();
}

}  // namespace

QImage render_poster_image(const AtlasMapWidget::ExportSnapshot& map_snap,
                           const PyramidSnapshot& pyramid_snap,
                           const PosterExportSpec& spec,
                           QString* error_out,
                           const std::function<void(int, const QString&)>& on_progress,
                           const std::atomic<bool>* cancel_flag) {
  auto fail = [&](const QString& msg) -> QImage {
    if (error_out) *error_out = msg;
    return {};
  };
  auto cancelled = [&]() -> bool { return cancel_flag && cancel_flag->load(); };
  auto report = [&](int pct, const QString& stage) {
    if (on_progress) on_progress(pct, stage);
  };

  if (!map_snap.plate_valid || map_snap.plate_image.isNull()) {
    return fail(QStringLiteral(
        "Refusing to export poster: locked world map plate failed SHA-256 or dimension check."));
  }
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  PosterExportSpec resolved = spec;
  resolved.plate_w = map_snap.plate_image.width();
  resolved.plate_h = map_snap.plate_image.height();
  if (resolved.plate_sha256.empty()) resolved.plate_sha256 = map_snap.plate_sha256;
  // Never downgrade Safe Share below the snapshot's enforced Safe Share state!
  resolved.safe_share = resolved.safe_share || map_snap.safe_share;

  const PosterGeometry geom = compute_poster_geometry(resolved);
  if (!geom.valid) {
    return fail(QString::fromStdString(geom.error));
  }

  report(10, QStringLiteral("Preparing plate pyramid…"));
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  PyramidSnapshot pyr = pyramid_snap;
  if (!pyr.valid()) {
    pyr.levels = pyramid_levels(resolved.plate_w, resolved.plate_h);
    pyr.images = build_fallback_pyramid_images(map_snap.plate_image, pyr.levels);
  }
  if (cancelled()) return fail(QStringLiteral("Export cancelled."));

  report(20, QStringLiteral("Allocating %1×%2 poster canvas…").arg(geom.out_w).arg(geom.out_h));
  QImage canvas(geom.out_w, geom.out_h, QImage::Format_ARGB32_Premultiplied);
  if (canvas.isNull()) {
    return fail(QStringLiteral("Failed to allocate %1×%2 export image.").arg(geom.out_w).arg(geom.out_h));
  }
  canvas.fill(QColor(20, 17, 25));

  AtlasMapWidget::ExportSnapshot eff_snap = map_snap;
  if (resolved.safe_share && !eff_snap.safe_share) {
    // Defense in depth: strip any unmasked portrait cached for non-T0 characters if the user
    // enabled Safe Share inside the Export dialog while the live map had it off!
    eff_snap.safe_share = true;
    for (auto it = eff_snap.portrait_cache.begin(); it != eff_snap.portrait_cache.end();) {
      const auto* ch = eff_snap.model.find_character(it.key().toStdString());
      if (!ch || !rp::dashboard::atlas::is_tier_t0(ch->portrait.tier)) {
        it = eff_snap.portrait_cache.erase(it);
      } else {
        ++it;
      }
    }
  }

  const rp::dashboard::atlas::TileOverlayProvider plate_cb =
      [&pyr, &geom](QPainter& painter, const MapView& /*logical_view*/, const QRect& /*vp*/,
                    int pw, int ph) {
        // Sample directly from the plate pyramid at full output pixel resolution!
        painter.save();
        painter.resetTransform();
        AtlasPlatePyramid::paint_snapshot(painter, pyr, geom.plate_pixel_view,
                                          QRect(0, 0, geom.out_w, geom.map_h), pw, ph);
        painter.restore();
      };

  QPainter painter(&canvas);
  painter.setClipRect(QRect(0, 0, geom.out_w, geom.map_h));

  AtlasMapWidget::render_export_snapshot(
      painter, eff_snap, geom.logical_view, QRectF(0.0, 0.0, geom.logical_w, geom.logical_h),
      geom.scale, plate_cb, resolved.include_legend,
      [&](int sub_pct, const QString& stage) {
        // Map 0..100 from scene render into 25..85 overall progress.
        const int overall = 25 + (std::clamp(sub_pct, 0, 100) * 60) / 100;
        report(overall, stage);
      },
      cancel_flag);

  if (cancelled()) {
    painter.end();
    return fail(QStringLiteral("Export cancelled."));
  }

  report(88, QStringLiteral("Drawing caption block…"));
  painter.setClipping(false);
  painter.resetTransform();
  const PosterCaption cap = format_poster_caption(resolved, geom);
  paint_caption_bar(painter, QRect(0, geom.map_h, geom.out_w, geom.caption_h), cap,
                    eff_snap.base_font, eff_snap.safe_share);
  painter.end();

  report(92, QStringLiteral("Render complete."));
  return canvas;
}

bool save_poster_png(const QImage& image,
                     const std::filesystem::path& target_path,
                     const std::filesystem::path& repo_root,
                     QString* error_out) {
  if (image.isNull()) {
    if (error_out) *error_out = QStringLiteral("Cannot save empty poster image.");
    return false;
  }
  std::string path_err;
  if (!validate_poster_export_path(target_path, repo_root, &path_err)) {
    if (error_out) *error_out = QString::fromStdString(path_err);
    return false;
  }

  std::error_code ec;
  const auto parent_dir = target_path.parent_path();
  if (!parent_dir.empty()) {
    std::filesystem::create_directories(parent_dir, ec);
    if (ec) {
      if (error_out) {
        *error_out = QStringLiteral("Could not create export directory %1: %2")
                         .arg(QString::fromStdString(parent_dir.string()))
                         .arg(QString::fromStdString(ec.message()));
      }
      return false;
    }
  }

  QSaveFile out(QString::fromStdString(target_path.string()));
  if (!out.open(QIODevice::WriteOnly)) {
    if (error_out) *error_out = out.errorString();
    return false;
  }
  if (!image.save(&out, "PNG")) {
    out.cancelWriting();
    if (error_out) *error_out = QStringLiteral("PNG encoding failed.");
    return false;
  }
  if (!out.commit()) {
    if (error_out) *error_out = out.errorString();
    return false;
  }
  return true;
}

// ===========================================================================
// AtlasPosterExporter
// ===========================================================================

AtlasPosterExporter::AtlasPosterExporter(QObject* parent) : QObject(parent) {}

AtlasPosterExporter::~AtlasPosterExporter() {
  cancel();
  join_worker();
}

void AtlasPosterExporter::join_worker() {
  if (worker_.joinable()) worker_.join();
}

void AtlasPosterExporter::cancel() {
  cancel_requested_.store(true);
  job_gen_.fetch_add(1);
}

void AtlasPosterExporter::start_export(AtlasMapWidget::ExportSnapshot map_snap,
                                       PyramidSnapshot pyramid_snap,
                                       PosterExportSpec spec,
                                       std::filesystem::path target_path,
                                       std::filesystem::path repo_root) {
  cancel();
  join_worker();

  const uint64_t gen = job_gen_.fetch_add(1) + 1;
  cancel_requested_.store(false);
  running_.store(true);

  QPointer<AtlasPosterExporter> self(this);
  worker_ = std::thread([this, self, gen, map_snap = std::move(map_snap),
                         pyramid_snap = std::move(pyramid_snap), spec = std::move(spec),
                         target_path = std::move(target_path),
                         repo_root = std::move(repo_root)]() mutable {
    auto emit_progress = [&](int pct, const QString& stage) {
      if (!self || gen != job_gen_.load()) return;
      QMetaObject::invokeMethod(
          self,
          [self, gen, pct, stage]() {
            if (!self || gen != self->job_gen_.load()) return;
            emit self->progress_changed(pct, stage);
          },
          Qt::QueuedConnection);
    };

    QString err;
    QImage img = render_poster_image(map_snap, pyramid_snap, spec, &err, emit_progress,
                                     &cancel_requested_);
    bool ok = false;
    if (!img.isNull() && !cancel_requested_.load()) {
      emit_progress(94, QStringLiteral("Writing PNG to disk…"));
      ok = save_poster_png(img, target_path, repo_root, &err);
      if (ok) emit_progress(100, QStringLiteral("Export complete."));
    }

    running_.store(false);
    const QString out_q = ok ? QString::fromStdString(target_path.string()) : QString();
    if (!self) return;
    QMetaObject::invokeMethod(
        self,
        [self, gen, ok, out_q, err]() {
          if (!self || gen != self->job_gen_.load()) return;
          emit self->finished(ok, out_q, err);
        },
        Qt::QueuedConnection);
  });
}

// ===========================================================================
// AtlasPosterExportDialog
// ===========================================================================

AtlasPosterExportDialog::AtlasPosterExportDialog(AtlasMapWidget* map,
                                                 AtlasPlatePyramid* pyramid,
                                                 std::filesystem::path repo_root,
                                                 std::filesystem::path data_root,
                                                 QString focus_label,
                                                 QWidget* parent)
    : QDialog(parent),
      map_(map),
      pyramid_(pyramid),
      repo_root_(std::move(repo_root)),
      data_root_(std::move(data_root)),
      focus_label_(std::move(focus_label)),
      date_iso_(QDate::currentDate().toString(Qt::ISODate)) {
  setWindowTitle(QStringLiteral("Export Lore Atlas Poster"));
  setModal(true);
  setMinimumWidth(540);

  if (map_ && map_->height() > 0) {
    aspect_ratio_ = static_cast<double>(std::max(1, map_->width())) /
                    static_cast<double>(std::max(1, map_->height()));
  }

  exporter_ = new AtlasPosterExporter(this);

  setStyleSheet(
      "QDialog { background: #16100d; color: #f2e6d6; }"
      "QGroupBox { background: #1d1510; border: 1px solid #4e3729; border-radius: 8px; "
      "margin-top: 10px; padding: 10px 10px 8px 10px; font-weight: bold; color: #e5b254; }"
      "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"
      "QLabel { background: transparent; color: #f2e6d6; }"
      "QRadioButton, QCheckBox { background: transparent; color: #f2e6d6; spacing: 6px; }"
      "QLineEdit, QSpinBox { background: #261b14; color: #f2e6d6; border: 1px solid #5c4130; "
      "border-radius: 4px; padding: 4px 6px; }"
      "QProgressBar { background: #261b14; border: 1px solid #5c4130; border-radius: 4px; "
      "text-align: center; color: #f2e6d6; height: 18px; }"
      "QProgressBar::chunk { background: #e5b254; border-radius: 3px; }"
      "QPushButton { background: #32231b; color: #f2e6d6; border: 1px solid #76563e; "
      "border-radius: 6px; padding: 6px 14px; font-weight: bold; }"
      "QPushButton:hover { border-color: #e5b254; }"
      "QPushButton#posterPrimaryBtn { background: #e5b254; color: #140d0a; border-color: #f6d37b; }"
      "QPushButton#posterPrimaryBtn:hover { background: #f3c66c; }"
      "QPushButton:disabled { background: #241914; color: #7e6c5e; border-color: #3a2a20; }");

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(14, 12, 14, 12);
  root->setSpacing(10);

  auto* hdr = new QLabel(
      QStringLiteral("Render the current Lore Atlas map view off-screen using CPU QPainter and the "
                     "validated plate pyramid. Saves PNGs strictly outside the repository."),
      this);
  hdr->setWordWrap(true);
  hdr->setStyleSheet(QStringLiteral("color: #c5b6a6; font-size: 12px;"));
  root->addWidget(hdr);

  // Resolution / Size box
  auto* size_box = new QGroupBox(QStringLiteral("Resolution"), this);
  auto* size_l = new QVBoxLayout(size_box);
  size_l->setSpacing(6);

  auto* preset_row = new QHBoxLayout();
  radio_2x_ = new QRadioButton(QStringLiteral("2× current view"), size_box);
  radio_4x_ = new QRadioButton(QStringLiteral("4× poster (hi-res)"), size_box);
  radio_custom_ = new QRadioButton(QStringLiteral("Custom size"), size_box);
  radio_2x_->setChecked(true);
  preset_row->addWidget(radio_2x_);
  preset_row->addWidget(radio_4x_);
  preset_row->addWidget(radio_custom_);
  preset_row->addStretch(1);
  size_l->addLayout(preset_row);

  auto* custom_row = new QHBoxLayout();
  custom_row->addWidget(new QLabel(QStringLiteral("Width:"), size_box));
  width_spin_ = new QSpinBox(size_box);
  width_spin_->setRange(kMinPosterSidePx, kMaxPosterSidePx);
  width_spin_->setSingleStep(64);
  width_spin_->setValue(2560);
  width_spin_->setSuffix(QStringLiteral(" px"));
  custom_row->addWidget(width_spin_);

  custom_row->addWidget(new QLabel(QStringLiteral("Height:"), size_box));
  height_spin_ = new QSpinBox(size_box);
  height_spin_->setRange(kMinPosterSidePx, kMaxPosterSidePx);
  height_spin_->setSingleStep(64);
  height_spin_->setValue(1440);
  height_spin_->setSuffix(QStringLiteral(" px"));
  custom_row->addWidget(height_spin_);

  lock_aspect_chk_ = new QCheckBox(QStringLiteral("Lock viewport aspect"), size_box);
  lock_aspect_chk_->setChecked(true);
  custom_row->addWidget(lock_aspect_chk_);
  custom_row->addStretch(1);
  size_l->addLayout(custom_row);

  size_summary_label_ = new QLabel(size_box);
  size_summary_label_->setStyleSheet(QStringLiteral("color: #f6d37b; font-size: 11px;"));
  size_l->addWidget(size_summary_label_);
  root->addWidget(size_box);

  // Content & Safe Share box
  auto* opt_box = new QGroupBox(QStringLiteral("Layers && Safety"), this);
  auto* opt_l = new QVBoxLayout(opt_box);
  opt_l->setSpacing(6);

  legend_chk_ = new QCheckBox(QStringLiteral("Include confidence legend"), opt_box);
  legend_chk_->setChecked(true);
  opt_l->addWidget(legend_chk_);

  safe_share_chk_ = new QCheckBox(
      QStringLiteral("Safe Share: mask all non-T0 / unknown-tier portraits (Rule 7)"), opt_box);
  const bool map_safe = map_ && map_->safe_share();
  safe_share_chk_->setChecked(map_safe);
  if (map_safe) {
    // When Safe Share is active on the map, keep it enforced in the export!
    safe_share_chk_->setEnabled(false);
  }
  opt_l->addWidget(safe_share_chk_);

  safe_note_label_ = new QLabel(opt_box);
  safe_note_label_->setWordWrap(true);
  safe_note_label_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Minimum);
  safe_note_label_->setStyleSheet(QStringLiteral("color: #b4aca4; font-size: 11px;"));
  opt_l->addWidget(safe_note_label_);

  caption_preview_label_ = new QLabel(opt_box);
  caption_preview_label_->setWordWrap(true);
  caption_preview_label_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Minimum);
  caption_preview_label_->setStyleSheet(
      QStringLiteral("background: #120c16; border: 1px solid #4e3729; border-radius: 4px; "
                     "padding: 6px 8px; color: #e2d6c8; font-family: monospace; font-size: 11px;"));
  opt_l->addWidget(caption_preview_label_);
  root->addWidget(opt_box);

  // Output path box
  auto* path_box = new QGroupBox(QStringLiteral("Output PNG (outside repo)"), this);
  auto* path_l = new QHBoxLayout(path_box);
  path_edit_ = new QLineEdit(path_box);
  browse_btn_ = new QPushButton(QStringLiteral("Browse…"), path_box);
  path_l->addWidget(path_edit_, 1);
  path_l->addWidget(browse_btn_);
  root->addWidget(path_box);

  // Progress & status (always laid out so showing progress never squishes controls above).
  progress_bar_ = new QProgressBar(this);
  progress_bar_->setRange(0, 100);
  progress_bar_->setValue(0);
  progress_bar_->setFormat(QStringLiteral("%p%"));
  root->addWidget(progress_bar_);

  status_label_ = new QLabel(this);
  status_label_->setWordWrap(true);
  status_label_->setMinimumHeight(34);
  status_label_->setStyleSheet(QStringLiteral("color: #c5b6a6; font-size: 12px;"));
  root->addWidget(status_label_);

  // Action buttons
  auto* btn_row = new QHBoxLayout();
  copy_path_btn_ = new QPushButton(QStringLiteral("Copy Path"), this);
  copy_path_btn_->setVisible(false);
  export_btn_ = new QPushButton(QStringLiteral("Export PNG"), this);
  export_btn_->setObjectName(QStringLiteral("posterPrimaryBtn"));
  cancel_btn_ = new QPushButton(QStringLiteral("Close"), this);
  btn_row->addWidget(copy_path_btn_);
  btn_row->addStretch(1);
  btn_row->addWidget(cancel_btn_);
  btn_row->addWidget(export_btn_);
  root->addLayout(btn_row);

  // Wiring
  auto sync_custom_enabled = [this]() {
    const bool is_custom = radio_custom_->isChecked();
    width_spin_->setEnabled(is_custom);
    height_spin_->setEnabled(is_custom);
    lock_aspect_chk_->setEnabled(is_custom);
    refresh_default_filename_if_untouched();
    update_preview_labels();
  };
  connect(radio_2x_, &QRadioButton::toggled, this, sync_custom_enabled);
  connect(radio_4x_, &QRadioButton::toggled, this, sync_custom_enabled);
  connect(radio_custom_, &QRadioButton::toggled, this, sync_custom_enabled);

  connect(width_spin_, &QSpinBox::valueChanged, this, [this](int w) {
    if (!updating_size_ && lock_aspect_chk_->isChecked() && aspect_ratio_ > 0.05) {
      updating_size_ = true;
      height_spin_->setValue(std::clamp(static_cast<int>(std::llround(w / aspect_ratio_)),
                                        kMinPosterSidePx, kMaxPosterSidePx));
      updating_size_ = false;
    }
    refresh_default_filename_if_untouched();
    update_preview_labels();
  });
  connect(height_spin_, &QSpinBox::valueChanged, this, [this](int h) {
    if (!updating_size_ && lock_aspect_chk_->isChecked() && aspect_ratio_ > 0.05) {
      updating_size_ = true;
      width_spin_->setValue(std::clamp(static_cast<int>(std::llround(h * aspect_ratio_)),
                                       kMinPosterSidePx, kMaxPosterSidePx));
      updating_size_ = false;
    }
    refresh_default_filename_if_untouched();
    update_preview_labels();
  });
  connect(legend_chk_, &QCheckBox::toggled, this, [this]() { update_preview_labels(); });
  connect(safe_share_chk_, &QCheckBox::toggled, this, [this]() {
    refresh_default_filename_if_untouched();
    update_preview_labels();
  });
  connect(path_edit_, &QLineEdit::textEdited, this, [this]() {
    path_user_edited_ = true;
    update_preview_labels();
  });
  connect(browse_btn_, &QPushButton::clicked, this, &AtlasPosterExportDialog::on_browse);
  connect(copy_path_btn_, &QPushButton::clicked, this, [this]() {
    if (!last_saved_path_.isEmpty()) {
      if (auto* cb = QApplication::clipboard()) cb->setText(last_saved_path_);
      status_label_->setText(QStringLiteral("Copied path: %1").arg(last_saved_path_));
    }
  });
  connect(export_btn_, &QPushButton::clicked, this, &AtlasPosterExportDialog::start_export_now);
  connect(cancel_btn_, &QPushButton::clicked, this, [this]() {
    if (exporter_->running()) {
      exporter_->cancel();
      status_label_->setText(QStringLiteral("Cancelling export…"));
    } else {
      close();
    }
  });

  connect(exporter_, &AtlasPosterExporter::progress_changed, this,
          [this](int pct, const QString& stage) {
            progress_bar_->setVisible(true);
            progress_bar_->setValue(pct);
            status_label_->setText(stage);
          });
  connect(exporter_, &AtlasPosterExporter::finished, this,
          [this](bool ok, const QString& saved_path, const QString& error) {
            set_controls_enabled(true);
            cancel_btn_->setText(QStringLiteral("Close"));
            if (ok) {
              last_saved_path_ = saved_path;
              progress_bar_->setValue(100);
              status_label_->setStyleSheet(QStringLiteral("color: #6ce0a6; font-size: 12px;"));
              status_label_->setText(QStringLiteral("Saved poster to: %1").arg(saved_path));
              copy_path_btn_->setVisible(true);
            } else {
              status_label_->setStyleSheet(QStringLiteral("color: #f08074; font-size: 12px;"));
              status_label_->setText(QStringLiteral("Export failed: %1").arg(error));
            }
            emit export_finished(ok, saved_path, error);
          });

  sync_custom_enabled();
}

AtlasPosterExportDialog::~AtlasPosterExportDialog() {
  if (exporter_) exporter_->cancel();
}

PosterExportSpec AtlasPosterExportDialog::build_spec() const {
  PosterExportSpec s;
  if (radio_4x_->isChecked()) {
    s.preset = PosterSizePreset::Scale4x;
  } else if (radio_custom_->isChecked()) {
    s.preset = PosterSizePreset::Custom;
  } else {
    s.preset = PosterSizePreset::Scale2x;
  }
  s.viewport_w = map_ ? std::max(64, map_->width()) : 1100;
  s.viewport_h = map_ ? std::max(64, map_->height()) : 700;
  s.custom_w = width_spin_->value();
  s.custom_h = height_spin_->value();
  s.include_legend = legend_chk_->isChecked();
  s.safe_share = safe_share_chk_->isChecked() || (map_ && map_->safe_share());
  s.date_iso = date_iso_.toStdString();
  s.focus_label = focus_label_.toStdString();
  if (map_) {
    s.view = map_->view_state();
    s.plate_sha256 = map_->plate_validation().actual_sha256.empty()
                         ? map_->model().plate.sha256
                         : map_->plate_validation().actual_sha256;
    const QImage plate = map_->validated_plate();
    s.plate_w = !plate.isNull() ? plate.width() : map_->model().plate.width;
    s.plate_h = !plate.isNull() ? plate.height() : map_->model().plate.height;
  }
  return s;
}

void AtlasPosterExportDialog::refresh_default_filename_if_untouched() {
  if (path_user_edited_) return;
  const PosterExportSpec spec = build_spec();
  const auto full = default_poster_export_dir(data_root_) / default_poster_filename(spec);
  path_edit_->setText(QString::fromStdString(full.string()));
}

void AtlasPosterExportDialog::update_preview_labels() {
  const PosterExportSpec spec = build_spec();
  const PosterGeometry geom = compute_poster_geometry(spec);

  if (geom.valid) {
    size_summary_label_->setText(
        QStringLiteral("Output: %1 × %2 px  (map %1 × %3 px + %4 px caption bar)")
            .arg(geom.out_w)
            .arg(geom.out_h)
            .arg(geom.map_h)
            .arg(geom.caption_h));
    const PosterCaption cap = format_poster_caption(spec, geom);
    caption_preview_label_->setText(
        QStringLiteral("[%1]  %2  |  %3")
            .arg(QString::fromStdString(cap.badge_text))
            .arg(QString::fromStdString(cap.left_text))
            .arg(QString::fromStdString(cap.right_text)));
  } else {
    size_summary_label_->setText(QString::fromStdString(geom.error));
    caption_preview_label_->setText(QStringLiteral("[INTERNAL ONLY]"));
  }

  if (spec.safe_share) {
    safe_note_label_->setText(QStringLiteral(
        "Safe Share is ON: portraits not provably T0 stay masked in the exported PNG."));
    safe_note_label_->setStyleSheet(QStringLiteral("color: #f6ad78; font-size: 11px;"));
  } else {
    safe_note_label_->setText(QStringLiteral(
        "Safe Share is OFF: cached full portraits render as shown on screen. Always marked INTERNAL ONLY."));
    safe_note_label_->setStyleSheet(QStringLiteral("color: #b4aca4; font-size: 11px;"));
  }

  std::string path_err;
  const bool path_ok =
      validate_poster_export_path(std::filesystem::path(path_edit_->text().trimmed().toStdString()),
                                  repo_root_, &path_err);
  const bool plate_ok = map_ && map_->plate_valid();
  if (!plate_ok) {
    status_label_->setStyleSheet(QStringLiteral("color: #f08074; font-size: 12px;"));
    status_label_->setText(
        QStringLiteral("Map plate has not passed SHA-256 validation; export is disabled (Rule 6)."));
  } else if (!path_ok) {
    status_label_->setStyleSheet(QStringLiteral("color: #f08074; font-size: 12px;"));
    status_label_->setText(QString::fromStdString(path_err));
  } else if (!exporter_->running() && last_saved_path_.isEmpty()) {
    status_label_->setStyleSheet(QStringLiteral("color: #c5b6a6; font-size: 12px;"));
    status_label_->setText(QStringLiteral("Ready to export."));
  }
  export_btn_->setEnabled(plate_ok && geom.valid && path_ok && !exporter_->running());
}

void AtlasPosterExportDialog::set_controls_enabled(bool enabled) {
  radio_2x_->setEnabled(enabled);
  radio_4x_->setEnabled(enabled);
  radio_custom_->setEnabled(enabled);
  const bool custom = enabled && radio_custom_->isChecked();
  width_spin_->setEnabled(custom);
  height_spin_->setEnabled(custom);
  lock_aspect_chk_->setEnabled(custom);
  legend_chk_->setEnabled(enabled);
  if (!(map_ && map_->safe_share())) {
    safe_share_chk_->setEnabled(enabled);
  }
  path_edit_->setEnabled(enabled);
  browse_btn_->setEnabled(enabled);
  export_btn_->setEnabled(enabled);
}

void AtlasPosterExportDialog::on_browse() {
  const auto def_dir = default_poster_export_dir(data_root_);
  std::error_code ec;
  std::filesystem::create_directories(def_dir, ec);
  const QString start = path_edit_->text().trimmed().isEmpty()
                            ? QString::fromStdString(def_dir.string())
                            : path_edit_->text().trimmed();
  const QString picked = QFileDialog::getSaveFileName(
      this, QStringLiteral("Save Lore Atlas Poster PNG"), start,
      QStringLiteral("PNG Images (*.png)"));
  if (!picked.isEmpty()) {
    QString final_path = picked;
    if (!final_path.endsWith(QStringLiteral(".png"), Qt::CaseInsensitive)) {
      final_path += QStringLiteral(".png");
    }
    path_user_edited_ = true;
    path_edit_->setText(final_path);
    update_preview_labels();
  }
}

void AtlasPosterExportDialog::set_preset(PosterSizePreset preset) {
  if (preset == PosterSizePreset::Scale4x) {
    radio_4x_->setChecked(true);
  } else if (preset == PosterSizePreset::Custom) {
    radio_custom_->setChecked(true);
  } else {
    radio_2x_->setChecked(true);
  }
}

void AtlasPosterExportDialog::set_custom_size(int w, int h) {
  lock_aspect_chk_->setChecked(false);
  radio_custom_->setChecked(true);
  width_spin_->setValue(w);
  height_spin_->setValue(h);
}

void AtlasPosterExportDialog::set_include_legend(bool include) {
  legend_chk_->setChecked(include);
}

void AtlasPosterExportDialog::set_safe_share_override(bool safe_share) {
  if (map_ && map_->safe_share() && !safe_share) return;  // never weaken map Safe Share
  safe_share_chk_->setChecked(safe_share);
}

void AtlasPosterExportDialog::set_output_path(const QString& path) {
  path_user_edited_ = true;
  path_edit_->setText(path);
  update_preview_labels();
}

QString AtlasPosterExportDialog::output_path() const {
  return path_edit_ ? path_edit_->text().trimmed() : QString();
}

int AtlasPosterExportDialog::progress_value() const {
  return progress_bar_ ? progress_bar_->value() : 0;
}

QString AtlasPosterExportDialog::status_text() const {
  return status_label_ ? status_label_->text() : QString();
}

void AtlasPosterExportDialog::start_export_now() {
  if (!map_ || !map_->plate_valid()) {
    update_preview_labels();
    return;
  }
  const PosterExportSpec spec = build_spec();
  const std::filesystem::path target(path_edit_->text().trimmed().toStdString());
  std::string path_err;
  if (!validate_poster_export_path(target, repo_root_, &path_err)) {
    status_label_->setStyleSheet(QStringLiteral("color: #f08074; font-size: 12px;"));
    status_label_->setText(QString::fromStdString(path_err));
    return;
  }

  last_saved_path_.clear();
  copy_path_btn_->setVisible(false);
  progress_bar_->setVisible(true);
  progress_bar_->setValue(2);
  status_label_->setStyleSheet(QStringLiteral("color: #f6d37b; font-size: 12px;"));
  status_label_->setText(QStringLiteral("Starting off-thread poster render…"));
  set_controls_enabled(false);
  cancel_btn_->setText(QStringLiteral("Cancel"));

  AtlasMapWidget::ExportSnapshot map_snap = map_->capture_export_snapshot();
  PyramidSnapshot pyr_snap = pyramid_ ? pyramid_->snapshot() : PyramidSnapshot{};
  exporter_->start_export(std::move(map_snap), std::move(pyr_snap), spec, target, repo_root_);
}

}  // namespace rp::dashboard::atlas_tiles
