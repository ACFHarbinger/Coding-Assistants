#pragma once

// Off-UI-thread CPU QPainter character sheet PNG card exporter & Velvet dialog
// for the Lore Atlas (#309, parent #269).
// Reuses #297's path validation, default $ROGUE_PLAY_DATA/atlas/exports/ folder,
// and atomic QSaveFile PNG writer (zero OpenGL, zero GPU lock, strict Rule 7 Safe Share).

#include <QDialog>
#include <QFont>
#include <QImage>
#include <QObject>
#include <QString>

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <thread>

#include "dashboard/screens/atlas/shell/atlas_char_sheet_model.hpp"

class QCheckBox;
class QLabel;
class QLineEdit;
class QProgressBar;
class QPushButton;
class QRadioButton;

namespace rp::dashboard::atlas_shell {

// Thread-safe value snapshot captured on the UI thread before handing off to the worker.
// Rule 7 hard boundary: when `safe_share` is ON, `portrait_image` NEVER holds unmasked
// safe=0 pixels for any character not provably T0.
struct CharacterSheetExportSnapshot {
  CharacterSheetData data;
  bool safe_share = false;
  bool show_mechanics = false;
  QImage portrait_image;            // Already Safe-Share-filtered on capture
  bool portrait_is_server_mask = false;
  QFont base_font;
};

// Pure CPU QPainter off-screen PNG card renderer (thread-safe: operates only on value snapshots).
QImage render_character_sheet_image(
    const CharacterSheetExportSnapshot& snap,
    const CharacterSheetSpec& spec,
    QString* error_out = nullptr,
    const std::function<void(int percent, const QString& stage)>& on_progress = {},
    const std::atomic<bool>* cancel_flag = nullptr);

// Runs render_character_sheet_image() + #297's save_poster_png() on a dedicated CPU worker thread,
// emitting queued progress and completion signals back to the UI thread.
class AtlasCharacterSheetExporter : public QObject {
  Q_OBJECT

 public:
  explicit AtlasCharacterSheetExporter(QObject* parent = nullptr);
  ~AtlasCharacterSheetExporter() override;

  void start_export(CharacterSheetExportSnapshot snap,
                    CharacterSheetSpec spec,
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

// Velvet-styled "Export character sheet…" dialog hosted by AtlasWidget (Inspector / Ctrl+K).
class AtlasCharacterSheetExportDialog : public QDialog {
  Q_OBJECT

 public:
  AtlasCharacterSheetExportDialog(CharacterSheetExportSnapshot snap,
                                  std::filesystem::path repo_root,
                                  std::filesystem::path data_root,
                                  QWidget* parent = nullptr);
  ~AtlasCharacterSheetExportDialog() override;

  // Programmatic controls (used by smoke tests & Wayland verification).
  void set_scale(int scale);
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
  CharacterSheetSpec build_spec() const;
  void update_preview_labels();
  void refresh_default_filename_if_untouched();
  void set_controls_enabled(bool enabled);
  void on_browse();

  CharacterSheetExportSnapshot snap_;
  std::filesystem::path repo_root_;
  std::filesystem::path data_root_;
  QString date_iso_;
  bool path_user_edited_ = false;
  QString last_saved_path_;

  AtlasCharacterSheetExporter* exporter_ = nullptr;
  QRadioButton* scale_1x_radio_ = nullptr;
  QRadioButton* scale_2x_radio_ = nullptr;
  QCheckBox* safe_share_chk_ = nullptr;
  QLineEdit* path_edit_ = nullptr;
  QPushButton* browse_btn_ = nullptr;
  QLabel* preview_label_ = nullptr;
  QLabel* status_label_ = nullptr;
  QProgressBar* progress_bar_ = nullptr;
  QPushButton* export_btn_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell
