// Lore Atlas lane B, second half (#263): the plate pyramid painter and the pin-nudge
// workbench. CPU QPainter only (Rule 9): the pyramid is built off the UI thread and never
// touches the GPU lock.
#pragma once

#include <QImage>
#include <QObject>
#include <QString>
#include <QWidget>

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "atlas_tiles_model.hpp"

class QCheckBox;
class QLabel;
class QPainter;
class QPlainTextEdit;
class QPushButton;

namespace rp::dashboard::atlas {
class AtlasMapWidget;
}

namespace rp::dashboard::atlas_tiles {

// Thread-safe value copy of the plate pyramid for off-UI-thread poster rendering (#297).
struct PyramidSnapshot {
  std::vector<PyramidLevel> levels;
  std::vector<QImage> images;
  bool valid() const { return !levels.empty() && levels.size() == images.size(); }
};

// Smooth half-size levels of the validated plate, built off the UI thread. Once ready it
// paints the plate for the map (only the visible part, from the right level), so zoomed-out
// views are properly filtered and zoomed-in views are smooth instead of blocky.
class AtlasPlatePyramid : public QObject {
  Q_OBJECT

 public:
  explicit AtlasPlatePyramid(QObject* parent = nullptr);
  ~AtlasPlatePyramid() override;

  // Follows the map: rebuilds after each validated plate load and installs itself as the
  // map's plate painter when ready (the map keeps drawing the plate until then).
  void attach(rp::dashboard::atlas::AtlasMapWidget* map);
  void build_from(const QImage& plate);  // async
  void build_now(const QImage& plate);   // synchronous (tests)

  bool ready() const { return ready_; }
  int level_count() const { return static_cast<int>(images_.size()); }
  QSize level_size(int i) const;
  int last_level_drawn() const { return last_level_; }
  PyramidSnapshot snapshot() const;

  void paint(QPainter& p, const rp::dashboard::atlas::MapView& view, const QRect& viewport,
             int plate_w, int plate_h);
  static int paint_snapshot(QPainter& p, const PyramidSnapshot& snap,
                            const rp::dashboard::atlas::MapView& view, const QRect& viewport,
                            int plate_w, int plate_h);

 signals:
  void ready_changed(bool ready);

 private:
  void install(uint64_t gen, std::vector<QImage> images);

  rp::dashboard::atlas::AtlasMapWidget* map_ = nullptr;
  std::vector<PyramidLevel> levels_;
  std::vector<QImage> images_;
  bool ready_ = false;
  int last_level_ = -1;
  std::atomic<uint64_t> generation_{0};
  std::thread worker_;
};

// Drag pins (or use the arrow keys) and preview the world_map.json diff. Nothing is written
// until Save / Ctrl+S. Ctrl+Z / Ctrl+Shift+Z (Ctrl+Y) undo and redo whole gestures, across
// saves too; Esc during a drag puts the pin back. Saving writes JSON only, atomically,
// re-reading the file first so it never clobbers edits made meanwhile.
class PinNudgeWorkbench : public QWidget {
  Q_OBJECT

 public:
  explicit PinNudgeWorkbench(QWidget* parent = nullptr);

  void attach(rp::dashboard::atlas::AtlasMapWidget* map);
  void set_world_map_path(std::filesystem::path path);
  const std::filesystem::path& world_map_path() const { return world_map_path_; }

  bool active() const { return active_; }
  void set_active(bool on);

  // Pins whose position differs from world_map.json right now (unsaved).
  int pending_count() const { return pending_; }
  const std::map<std::string, UvEdit>& edits() const { return edits_; }
  QString diff_text() const;
  bool mark_reviewed() const;
  void set_mark_reviewed(bool on);

  // Writes the pending edits; false with *error on failure (file untouched).
  bool save(QString* error = nullptr);
  // Moves every unsaved pin back to its saved spot, as undoable steps.
  void discard_unsaved();
  // Forgets edits and history (after the index reloads from a changed file elsewhere).
  void reset();

  bool undo();
  bool redo();
  bool can_undo() const { return history_.can_undo(); }
  bool can_redo() const { return history_.can_redo(); }

  // Exposed for tests: what the map's signals do.
  void record_nudge(const QString& pin_id, double u, double v);
  void record_gesture(const QString& pin_id, double from_u, double from_v, double to_u,
                      double to_v);
  void record_building_nudge(const QString& region_id, const QString& building_id,
                             double u, double v);
  void record_building_gesture(const QString& region_id, const QString& building_id,
                               double from_u, double from_v, double to_u, double to_v);

 signals:
  void active_changed(bool active);
  void pending_changed(int unsaved);
  void save_failed(const QString& error);
  void saved(int regions);

 private:
  void refresh_preview();
  WorldMapPatch current_patch(QString* error) const;
  std::string region_for(const QString& pin_id) const;
  void apply_position(const NudgeStep& step, const UvEdit& uv);
  void save_from_ui();

  rp::dashboard::atlas::AtlasMapWidget* map_ = nullptr;
  std::filesystem::path world_map_path_;
  std::map<std::string, UvEdit> edits_;
  std::map<std::string, std::string> pin_for_region_;
  std::map<std::string, RegionOrigin> origins_;  // file state before this session's first move
  void remember_origin(const std::string& region);
  NudgeHistory history_;
  int pending_ = 0;
  bool active_ = false;
  bool just_saved_ = false;

  QLabel* summary_ = nullptr;
  QCheckBox* reviewed_check_ = nullptr;
  QPlainTextEdit* diff_view_ = nullptr;
  QPushButton* copy_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* undo_btn_ = nullptr;
  QPushButton* redo_btn_ = nullptr;
  QPushButton* save_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_tiles
