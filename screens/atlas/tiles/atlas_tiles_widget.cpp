#include "atlas_tiles_widget.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QClipboard>
#include <QFontDatabase>
#include <QHBoxLayout>
#include <QLabel>
#include <QMetaObject>
#include <QPainter>
#include <QPlainTextEdit>
#include <QPointer>
#include <QPushButton>
#include <QSaveFile>
#include <QShortcut>
#include <QStringList>
#include <QVBoxLayout>

#include <fstream>
#include <iterator>
#include <utility>

#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"

namespace rp::dashboard::atlas_tiles {

using rp::dashboard::atlas::AtlasMapWidget;
using rp::dashboard::atlas::MapView;

// ===========================================================================
// AtlasPlatePyramid
// ===========================================================================

namespace {

std::vector<QImage> build_levels(const QImage& plate, const std::vector<PyramidLevel>& levels) {
  std::vector<QImage> out;
  out.reserve(levels.size());
  QImage prev = plate.convertToFormat(QImage::Format_ARGB32_Premultiplied);
  for (const auto& lv : levels) {
    if (lv.index > 0) {
      // Each level from the previous one: repeated smooth halving filters like a mipmap.
      prev = prev.scaled(lv.width, lv.height, Qt::IgnoreAspectRatio, Qt::SmoothTransformation);
    }
    out.push_back(prev);
  }
  return out;
}

}  // namespace

AtlasPlatePyramid::AtlasPlatePyramid(QObject* parent) : QObject(parent) {}

AtlasPlatePyramid::~AtlasPlatePyramid() {
  ++generation_;
  if (worker_.joinable()) worker_.join();
  if (map_) map_->set_tile_overlay_provider(nullptr);
}

void AtlasPlatePyramid::attach(AtlasMapWidget* map) {
  map_ = map;
  if (!map_) return;
  QPointer<AtlasMapWidget> guard(map_);
  connect(map_, &AtlasMapWidget::plate_load_finished, this, [this, guard](bool valid) {
    if (!guard) return;
    ready_ = false;
    guard->set_tile_overlay_provider(nullptr);  // the map draws the plate until rebuilt
    emit ready_changed(false);
    if (valid) build_from(guard->validated_plate());
  });
  connect(map_, &QObject::destroyed, this, [this]() { map_ = nullptr; });
  const QImage plate = map_->validated_plate();
  if (!plate.isNull()) build_from(plate);
}

void AtlasPlatePyramid::build_from(const QImage& plate) {
  const uint64_t gen = ++generation_;
  if (worker_.joinable()) worker_.join();
  if (plate.isNull()) return;
  const auto levels = pyramid_levels(plate.width(), plate.height());
  levels_ = levels;
  QPointer<AtlasPlatePyramid> self(this);
  worker_ = std::thread([this, self, gen, plate, levels]() {
    std::vector<QImage> images = build_levels(plate, levels);
    if (gen != generation_.load()) return;
    QMetaObject::invokeMethod(
        this,
        [this, self, gen, images = std::move(images)]() mutable {
          if (self) install(gen, std::move(images));
        },
        Qt::QueuedConnection);
  });
}

void AtlasPlatePyramid::build_now(const QImage& plate) {
  const uint64_t gen = ++generation_;
  if (worker_.joinable()) worker_.join();
  levels_ = pyramid_levels(plate.width(), plate.height());
  install(gen, build_levels(plate, levels_));
}

void AtlasPlatePyramid::install(uint64_t gen, std::vector<QImage> images) {
  if (gen != generation_.load()) return;
  images_ = std::move(images);
  ready_ = !images_.empty();
  if (map_ && ready_) {
    map_->set_tile_overlay_provider(
        [this](QPainter& p, const MapView& view, const QRect& viewport, int pw, int ph) {
          paint(p, view, viewport, pw, ph);
        },
        /*replaces_plate=*/true);
  }
  emit ready_changed(ready_);
}

QSize AtlasPlatePyramid::level_size(int i) const {
  if (i < 0 || i >= level_count()) return {};
  return images_[static_cast<std::size_t>(i)].size();
}

PyramidSnapshot AtlasPlatePyramid::snapshot() const {
  PyramidSnapshot s;
  if (!ready_ || images_.size() != levels_.size()) return s;
  s.levels = levels_;
  s.images = images_;
  return s;
}

int AtlasPlatePyramid::paint_snapshot(QPainter& p, const PyramidSnapshot& snap,
                                      const MapView& view, const QRect& viewport, int plate_w,
                                      int plate_h) {
  if (!snap.valid()) return -1;
  const std::size_t li = std::min(choose_level(snap.levels, view.zoom), snap.images.size() - 1);
  const LevelDraw d = visible_region(snap.levels[li], plate_w, plate_h, view, viewport.width(),
                                     viewport.height());
  if (!d.visible) return static_cast<int>(li);
  p.save();
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  p.drawImage(QRectF(d.dst_x + viewport.left(), d.dst_y + viewport.top(), d.dst_w, d.dst_h),
              snap.images[li], QRectF(d.src_x, d.src_y, d.src_w, d.src_h));
  p.restore();
  return static_cast<int>(li);
}

void AtlasPlatePyramid::paint(QPainter& p, const MapView& view, const QRect& viewport, int plate_w,
                              int plate_h) {
  if (!ready_ || images_.empty()) return;
  const std::size_t li = std::min(choose_level(levels_, view.zoom), images_.size() - 1);
  const LevelDraw d = visible_region(levels_[li], plate_w, plate_h, view, viewport.width(),
                                     viewport.height());
  last_level_ = static_cast<int>(li);
  if (!d.visible) return;
  p.save();
  p.setRenderHint(QPainter::SmoothPixmapTransform, true);
  p.drawImage(QRectF(d.dst_x + viewport.left(), d.dst_y + viewport.top(), d.dst_w, d.dst_h),
              images_[li], QRectF(d.src_x, d.src_y, d.src_w, d.src_h));
  p.restore();
}

// ===========================================================================
// PinNudgeWorkbench
// ===========================================================================

PinNudgeWorkbench::PinNudgeWorkbench(QWidget* parent) : QWidget(parent) {
  auto* lay = new QVBoxLayout(this);
  lay->setContentsMargins(10, 8, 10, 10);
  lay->setSpacing(6);

  auto* title = new QLabel(QStringLiteral("Pin nudge workbench"), this);
  QFont tf = title->font();
  tf.setBold(true);
  title->setFont(tf);
  lay->addWidget(title);

  auto* help = new QLabel(
      QStringLiteral("Drag a pin or zoomed-in building, or click one and use the arrow keys "
                     "(Shift: 10 px). Nothing is written until you save (Ctrl+S). Undo Ctrl+Z, "
                     "redo Ctrl+Shift+Z; Esc during a drag puts the spot back. Only "
                     "world_map.json changes."),
      this);
  help->setWordWrap(true);
  lay->addWidget(help);

  reviewed_check_ = new QCheckBox(QStringLiteral("Mark moved spots as reviewed by Overseer Cross"),
                                  this);
  reviewed_check_->setToolTip(QStringLiteral(
      "Off: a moved spot becomes \"drafted\" (roadmap rule 3). On: it becomes "
      "\"overseer_reviewed\". Only tick this when Overseer Cross placed the pin or building."));
  connect(reviewed_check_, &QCheckBox::toggled, this, [this]() { refresh_preview(); });
  lay->addWidget(reviewed_check_);

  summary_ = new QLabel(this);
  summary_->setWordWrap(true);
  lay->addWidget(summary_);

  diff_view_ = new QPlainTextEdit(this);
  diff_view_->setReadOnly(true);
  diff_view_->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
  diff_view_->setLineWrapMode(QPlainTextEdit::NoWrap);
  diff_view_->setMinimumHeight(120);
  diff_view_->setMaximumHeight(220);
  lay->addWidget(diff_view_);

  auto* row = new QHBoxLayout();
  undo_btn_ = new QPushButton(QStringLiteral("Undo"), this);
  undo_btn_->setToolTip(QStringLiteral("Undo the last move (Ctrl+Z)"));
  redo_btn_ = new QPushButton(QStringLiteral("Redo"), this);
  redo_btn_->setToolTip(QStringLiteral("Redo (Ctrl+Shift+Z or Ctrl+Y)"));
  copy_btn_ = new QPushButton(QStringLiteral("Copy diff"), this);
  reset_btn_ = new QPushButton(QStringLiteral("Discard unsaved"), this);
  reset_btn_->setToolTip(QStringLiteral("Put every unsaved pin or building back (undoable)"));
  save_btn_ = new QPushButton(QStringLiteral("Save (Ctrl+S)"), this);
  // Two rows so the panel never grows wider than the inspector (Save must stay visible).
  row->addWidget(undo_btn_);
  row->addWidget(redo_btn_);
  row->addStretch(1);
  row->addWidget(save_btn_);
  lay->addLayout(row);
  auto* row2 = new QHBoxLayout();
  row2->addWidget(copy_btn_);
  row2->addWidget(reset_btn_);
  row2->addStretch(1);
  lay->addLayout(row2);

  connect(undo_btn_, &QPushButton::clicked, this, [this]() { undo(); });
  connect(redo_btn_, &QPushButton::clicked, this, [this]() { redo(); });
  connect(copy_btn_, &QPushButton::clicked, this, [this]() {
    if (auto* cb = QApplication::clipboard()) cb->setText(diff_text());
  });
  connect(reset_btn_, &QPushButton::clicked, this, [this]() { discard_unsaved(); });
  connect(save_btn_, &QPushButton::clicked, this, [this]() { save_from_ui(); });

  // Window-wide while the workbench is shown (a hidden widget's shortcuts never fire).
  auto bind = [this](const QKeySequence& seq, auto fn) {
    auto* sc = new QShortcut(seq, this);
    sc->setContext(Qt::WindowShortcut);
    connect(sc, &QShortcut::activated, this, fn);
  };
  bind(QKeySequence(Qt::CTRL | Qt::Key_S), [this]() { save_from_ui(); });
  bind(QKeySequence(Qt::CTRL | Qt::Key_Z), [this]() { undo(); });
  bind(QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_Z), [this]() { redo(); });
  bind(QKeySequence(Qt::CTRL | Qt::Key_Y), [this]() { redo(); });

  setVisible(false);
  refresh_preview();
}

void PinNudgeWorkbench::attach(AtlasMapWidget* map) {
  map_ = map;
  if (!map_) return;
  connect(map_, &AtlasMapWidget::pin_nudged, this,
          [this](const QString& id, double u, double v) { record_nudge(id, u, v); });
  connect(map_, &AtlasMapWidget::nudge_finished, this,
          [this](const QString& id, double fu, double fv, double tu, double tv) {
            record_gesture(id, fu, fv, tu, tv);
          });
  connect(map_, &AtlasMapWidget::building_nudged, this,
          [this](const QString& rid, const QString& bid, double u, double v) {
            record_building_nudge(rid, bid, u, v);
          });
  connect(map_, &AtlasMapWidget::building_nudge_finished, this,
          [this](const QString& rid, const QString& bid, double fu, double fv, double tu,
                 double tv) { record_building_gesture(rid, bid, fu, fv, tu, tv); });
}

void PinNudgeWorkbench::set_world_map_path(std::filesystem::path path) {
  world_map_path_ = std::move(path);
  refresh_preview();
}

void PinNudgeWorkbench::set_active(bool on) {
  if (active_ == on) return;
  active_ = on;
  if (map_) map_->set_nudge_mode(on);
  setVisible(on);
  emit active_changed(on);
}

bool PinNudgeWorkbench::mark_reviewed() const {
  return reviewed_check_ && reviewed_check_->isChecked();
}

void PinNudgeWorkbench::set_mark_reviewed(bool on) {
  if (reviewed_check_) reviewed_check_->setChecked(on);
}

std::string PinNudgeWorkbench::region_for(const QString& pin_id) const {
  std::string region = pin_id.toStdString();
  if (map_) {
    if (const auto* pin = map_->model().find_pin(region); pin && !pin->region_id.empty()) {
      region = pin->region_id;
    }
  }
  return region;
}

void PinNudgeWorkbench::remember_origin(const std::string& region) {
  if (origins_.count(region)) return;
  std::ifstream in(world_map_path_, std::ios::binary);
  const std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  std::map<std::string, RegionOrigin> all;
  if (read_region_origins(text, all)) {
    if (auto it = all.find(region); it != all.end()) origins_[region] = it->second;
  }
}

void PinNudgeWorkbench::record_nudge(const QString& pin_id, double u, double v) {
  const std::string region = region_for(pin_id);
  remember_origin(region);
  pin_for_region_[region] = pin_id.toStdString();
  edits_[region] = UvEdit{u, v};
  just_saved_ = false;
  refresh_preview();
}

void PinNudgeWorkbench::record_gesture(const QString& pin_id, double from_u, double from_v,
                                       double to_u, double to_v) {
  NudgeStep step{pin_id.toStdString(), region_for(pin_id), UvEdit{from_u, from_v},
                 UvEdit{to_u, to_v}, /*is_building=*/false, {}, {}};
  pin_for_region_[step.region_id] = step.pin_id;
  remember_origin(step.region_id);
  edits_[step.region_id] = step.after;
  history_.record(std::move(step));
  just_saved_ = false;
  refresh_preview();
}

void PinNudgeWorkbench::record_building_nudge(const QString& region_id, const QString& building_id,
                                              double u, double v) {
  const std::string rid = region_for(region_id);
  const std::string bid = building_id.toStdString();
  const std::string key = building_edit_key(rid, bid);
  remember_origin(key);
  edits_[key] = UvEdit{u, v};
  just_saved_ = false;
  refresh_preview();
}

void PinNudgeWorkbench::record_building_gesture(const QString& region_id,
                                                const QString& building_id, double from_u,
                                                double from_v, double to_u, double to_v) {
  const std::string rid = region_for(region_id);
  const std::string bid = building_id.toStdString();
  const std::string key = building_edit_key(rid, bid);
  NudgeStep step{key, key, UvEdit{from_u, from_v}, UvEdit{to_u, to_v}, /*is_building=*/true,
                 region_id.toStdString(), bid};
  remember_origin(key);
  edits_[key] = step.after;
  history_.record(std::move(step));
  just_saved_ = false;
  refresh_preview();
}

void PinNudgeWorkbench::apply_position(const NudgeStep& step, const UvEdit& uv) {
  edits_[step.region_id] = uv;
  if (map_) {
    if (step.is_building) {
      map_->set_building_uv_override(QString::fromStdString(step.building_region_id),
                                     QString::fromStdString(step.building_id), uv.u, uv.v);
    } else {
      map_->set_pin_uv_override(QString::fromStdString(step.pin_id), uv.u, uv.v);
    }
  }
  just_saved_ = false;
  refresh_preview();
}

bool PinNudgeWorkbench::undo() {
  NudgeStep step;
  if (!active_ || !history_.undo(step)) return false;
  apply_position(step, step.before);
  return true;
}

bool PinNudgeWorkbench::redo() {
  NudgeStep step;
  if (!active_ || !history_.redo(step)) return false;
  apply_position(step, step.after);
  return true;
}

void PinNudgeWorkbench::discard_unsaved() {
  if (!map_) return;
  // The map model holds the saved positions (the index is rebuilt from world_map.json).
  for (const auto& [key, uv] : std::map<std::string, UvEdit>(edits_)) {
    std::string rid, bid;
    if (split_building_edit_key(key, rid, bid)) {
      const auto* bldg = map_->model().find_building(rid, bid);
      if (!bldg) continue;
      record_building_gesture(QString::fromStdString(bldg->region_id),
                              QString::fromStdString(bldg->id), uv.u, uv.v, bldg->u, bldg->v);
      map_->set_building_uv_override(QString::fromStdString(bldg->region_id),
                                     QString::fromStdString(bldg->id), bldg->u, bldg->v);
      continue;
    }
    const auto it = pin_for_region_.find(key);
    const std::string pin_id = it != pin_for_region_.end() ? it->second : key;
    const auto* pin = map_->model().find_pin(pin_id);
    if (!pin) continue;
    record_gesture(QString::fromStdString(pin_id), uv.u, uv.v, pin->u, pin->v);
    map_->set_pin_uv_override(QString::fromStdString(pin_id), pin->u, pin->v);
  }
  refresh_preview();
}

void PinNudgeWorkbench::save_from_ui() {
  if (!active_) return;
  QString err;
  if (!save(&err) && err != QStringLiteral("Nothing to save.")) emit save_failed(err);
}

WorldMapPatch PinNudgeWorkbench::current_patch(QString* error) const {
  std::ifstream in(world_map_path_, std::ios::binary);
  if (!in.is_open()) {
    if (error) *error = QStringLiteral("Cannot read %1").arg(QString::fromStdString(world_map_path_.string()));
    return {};
  }
  const std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  WorldMapPatch patch = patch_world_map(text, edits_, mark_reviewed(), 4, &origins_);
  if (!patch.ok && error) *error = QString::fromStdString(patch.error);
  return patch;
}

QString PinNudgeWorkbench::diff_text() const { return diff_view_ ? diff_view_->toPlainText() : QString(); }

void PinNudgeWorkbench::refresh_preview() {
  const int before = pending_;
  pending_ = 0;
  undo_btn_->setEnabled(history_.can_undo());
  redo_btn_->setEnabled(history_.can_redo());
  copy_btn_->setEnabled(false);
  reset_btn_->setEnabled(false);
  save_btn_->setEnabled(false);
  struct Notify {
    PinNudgeWorkbench* w;
    int before;
    ~Notify() {
      if (w->pending_ != before) emit w->pending_changed(w->pending_);
    }
  } notify{this, before};
  if (edits_.empty()) {
    summary_->setText(just_saved_
                          ? QStringLiteral("Saved. Ctrl+Z still undoes; save again to restore.")
                          : QStringLiteral("No pins or buildings moved yet."));
    diff_view_->clear();
    return;
  }
  QString err;
  const WorldMapPatch patch = current_patch(&err);
  if (!patch.ok) {
    summary_->setText(QStringLiteral("<span style='color:#eb5f55'>Cannot preview: %1</span>")
                          .arg(err.toHtmlEscaped()));
    diff_view_->clear();
    return;
  }
  QStringList moved;
  int demoted = 0;
  for (const auto& ch : patch.changes) {
    moved << QString::fromStdString(ch.id);
    if (ch.old_coord_confidence == "overseer_reviewed" && ch.new_coord_confidence == "drafted") {
      ++demoted;
    }
  }
  pending_ = static_cast<int>(patch.changes.size());
  reset_btn_->setEnabled(pending_ > 0);
  QString text = moved.isEmpty()
                     ? QStringLiteral("Spots are back where the file has them; nothing to save.")
                     : QStringLiteral("%1 unsaved: %2").arg(moved.size()).arg(moved.join(", "));
  if (demoted > 0) {
    text += QStringLiteral("<br><span style='color:#f7ba74'>%1 reviewed spot(s) become drafted "
                           "until Overseer Cross reviews them again.</span>")
                .arg(demoted);
  }
  summary_->setText(text);
  QStringList lines;
  for (const auto& l : patch.diff) lines << QString::fromStdString(l);
  diff_view_->setPlainText(lines.join('\n'));
  copy_btn_->setEnabled(!patch.changes.empty());
  save_btn_->setEnabled(!patch.changes.empty());
}

bool PinNudgeWorkbench::save(QString* error) {
  QString err;
  // Re-read and re-patch the file as it is now, so edits made meanwhile are kept.
  const WorldMapPatch patch = current_patch(&err);
  if (!patch.ok) {
    if (error) *error = err;
    return false;
  }
  if (patch.changes.empty()) {
    if (error) *error = QStringLiteral("Nothing to save.");
    return false;
  }
  QSaveFile f(QString::fromStdString(world_map_path_.string()));
  if (!f.open(QIODevice::WriteOnly)) {
    if (error) *error = f.errorString();
    return false;
  }
  f.write(patch.text.data(), static_cast<qint64>(patch.text.size()));
  if (!f.commit()) {
    if (error) *error = f.errorString();
    return false;
  }
  const int n = static_cast<int>(patch.changes.size());
  edits_.clear();  // the map keeps showing the new spots until the index reloads
  just_saved_ = true;  // history is kept: undo after a save makes the old spot pending again
  refresh_preview();
  emit saved(n);
  return true;
}

void PinNudgeWorkbench::reset() {
  edits_.clear();
  history_.clear();
  origins_.clear();
  just_saved_ = false;
  if (map_) {
    map_->clear_pin_uv_overrides();
    map_->clear_building_uv_overrides();
  }
  refresh_preview();
}

}  // namespace rp::dashboard::atlas_tiles
