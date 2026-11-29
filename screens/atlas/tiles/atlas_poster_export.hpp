// Off-UI-thread CPU QPainter poster exporter & Velvet dialog for the Lore Atlas (#297).
// Zero OpenGL, zero GPU lock, honours Rule 6 (plate hash guard) & Rule 7 (Safe Share).
#pragma once

#include <QDialog>
#include <QImage>
#include <QObject>
#include <QString>

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <thread>

#include "atlas_poster_model.hpp"
#include "atlas_tiles_widget.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"

class QCheckBox;
class QLabel;
class QLineEdit;
class QProgressBar;
class QPushButton;
class QRadioButton;
class QSpinBox;

namespace rp::dashboard::atlas_tiles {

// Pure CPU QPainter off-screen poster renderer (thread-safe: operates only on value snapshots).
// Renders plate via AtlasPlatePyramid, region art, buildings, pins, portrait pips (honouring
// Safe Share), labels, optional legend, and the mandatory caption block ("INTERNAL ONLY").
QImage render_poster_image(
    const rp::dashboard::atlas::AtlasMapWidget::ExportSnapshot& map_snap,
    const PyramidSnapshot& pyramid_snap,
    const PosterExportSpec& spec,
    QString* error_out = nullptr,
    const std::function<void(int percent, const QString& stage)>& on_progress = {},
    const std::atomic<bool>* cancel_flag = nullptr);

// Validates target_path outside repo_root, ensures parent dir exists, and saves PNG atomically.
bool save_poster_png(const QImage& image,
                     const std::filesystem::path& target_path,
                     const std::filesystem::path& repo_root,
                     QString* error_out = nullptr);

// Runs render_poster_image() + save_poster_png() on a dedicated CPU worker thread, emitting
// queued progress and completion signals back to the UI thread.
class AtlasPosterExporter : public QObject {
  Q_OBJECT

 public:
  explicit AtlasPosterExporter(QObject* parent = nullptr);
  ~AtlasPosterExporter() override;

  void start_export(rp::dashboard::atlas::AtlasMapWidget::ExportSnapshot map_snap,
                    PyramidSnapshot pyramid_snap,
                    PosterExportSpec spec,
                    std::filesystem::path target_path,
                    std::filesystem::path repo_root);
  void cancel();
  bool running() const { return running_.load(); }

 signals:
  void progress_changed(int percent, const QString& stage);
  void finished(bool ok, const QString& saved_path, const QString& error);

 private:
  void join_worker();

  std::atomic<uint64_t> job_gen_{0};
  std::atomic<bool> cancel_requested_{false};
  std::atomic<bool> running_{false};
  std::thread worker_;
};

// Velvet-styled "Export view…" dialog hosted by AtlasWidget (Tools ▾ / Ctrl+K).
class AtlasPosterExportDialog : public QDialog {
  Q_OBJECT

 public:
  AtlasPosterExportDialog(rp::dashboard::atlas::AtlasMapWidget* map,
                          AtlasPlatePyramid* pyramid,
                          std::filesystem::path repo_root,
                          std::filesystem::path data_root,
                          QString focus_label = {},
                          QWidget* parent = nullptr);
  ~AtlasPosterExportDialog() override;

  // Programmatic controls (used by smoke tests & Wayland verification).
  void set_preset(PosterSizePreset preset);
  void set_custom_size(int w, int h);
  void set_include_legend(bool include);
  void set_safe_share_override(bool safe_share);
  void set_output_path(const QString& path);
  QString output_path() const;
  QString last_saved_path() const { return last_saved_path_; }
  bool is_exporting() const { return exporter_ && exporter_->running(); }
  int progress_value() const;
  QString status_text() const;
  void start_export_now();

 signals:
  void export_finished(bool ok, const QString& saved_path, const QString& error);

 private:
  PosterExportSpec build_spec() const;
  void update_preview_labels();
  void refresh_default_filename_if_untouched();
  void set_controls_enabled(bool enabled);
  void on_browse();

  rp::dashboard::atlas::AtlasMapWidget* map_ = nullptr;
  AtlasPlatePyramid* pyramid_ = nullptr;
  std::filesystem::path repo_root_;
  std::filesystem::path data_root_;
  QString focus_label_;
  QString date_iso_;
  bool path_user_edited_ = false;
  bool updating_size_ = false;
  double aspect_ratio_ = 16.0 / 9.0;
  QString last_saved_path_;

  AtlasPosterExporter* exporter_ = nullptr;

  QRadioButton* radio_2x_ = nullptr;
  QRadioButton* radio_4x_ = nullptr;
  QRadioButton* radio_custom_ = nullptr;
  QSpinBox* width_spin_ = nullptr;
  QSpinBox* height_spin_ = nullptr;
  QCheckBox* lock_aspect_chk_ = nullptr;
  QLabel* size_summary_label_ = nullptr;
  QCheckBox* legend_chk_ = nullptr;
  QCheckBox* safe_share_chk_ = nullptr;
  QLabel* safe_note_label_ = nullptr;
  QLabel* caption_preview_label_ = nullptr;
  QLineEdit* path_edit_ = nullptr;
  QPushButton* browse_btn_ = nullptr;
  QProgressBar* progress_bar_ = nullptr;
  QLabel* status_label_ = nullptr;
  QPushButton* copy_path_btn_ = nullptr;
  QPushButton* export_btn_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_tiles
