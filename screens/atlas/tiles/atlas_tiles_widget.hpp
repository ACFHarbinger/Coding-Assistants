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

  void paint(QPainter& p, const rp::dashboard::atlas::MapView& view, const QRect& viewport,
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

// Drag pins (or use the arrow keys) and preview the world_map.json diff before saving.
// Saving writes JSON only, atomically, re-reading the file first so it never clobbers edits
// made meanwhile (for example by Rogue Play Cross's lore sync).
class PinNudgeWorkbench : public QWidget {
  Q_OBJECT

 public:
  explicit PinNudgeWorkbench(QWidget* parent = nullptr);

  void attach(rp::dashboard::atlas::AtlasMapWidget* map);
  void set_world_map_path(std::filesystem::path path);
  const std::filesystem::path& world_map_path() const { return world_map_path_; }

  bool active() const { return active_; }
  void set_active(bool on);

  int pending_count() const { return static_cast<int>(edits_.size()); }
  const std::map<std::string, UvEdit>& edits() const { return edits_; }
  QString diff_text() const;
  bool mark_reviewed() const;
  void set_mark_reviewed(bool on);

  // Writes the pending edits; false with *error on failure (file untouched).
  bool save(QString* error = nullptr);
  void reset();

  // Exposed for tests: what the map's pin_nudged signal does.
  void record_nudge(const QString& pin_id, double u, double v);

 signals:
  void active_changed(bool active);
  void save_requested();  // the host confirms, then calls save()
  void saved(int regions);

 private:
  void refresh_preview();
  WorldMapPatch current_patch(QString* error) const;

  rp::dashboard::atlas::AtlasMapWidget* map_ = nullptr;
  std::filesystem::path world_map_path_;
  std::map<std::string, UvEdit> edits_;
  bool active_ = false;

  QLabel* summary_ = nullptr;
  QCheckBox* reviewed_check_ = nullptr;
  QPlainTextEdit* diff_view_ = nullptr;
  QPushButton* copy_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* save_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_tiles
