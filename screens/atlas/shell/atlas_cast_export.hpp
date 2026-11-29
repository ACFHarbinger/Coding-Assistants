#pragma once

// Off-UI-thread CPU QPainter cast batch exporter (all matched #309 character sheets +
// one contact-sheet PNG) and Velvet dialog for the Lore Atlas (#315, parent #269).
// Reuses #309's render_character_sheet_image() and #297's save_poster_png() (atomic
// QSaveFile writes strictly outside repo_root, zero OpenGL, strict Rule 7 Safe Share).

#include <QDialog>
#include <QImage>
#include <QObject>
#include <QString>
#include <QStringList>

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <thread>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_cast_export_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_char_sheet_export.hpp"

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QProgressBar;
class QPushButton;
class QRadioButton;

namespace rp::dashboard::atlas_shell {

struct CastExportResult {
  bool ok = false;
  bool cancelled = false;
  QString output_dir;
  QString contact_sheet_path;
  QStringList sheet_paths;
  QString error;
};

// Pure CPU QPainter off-screen contact-sheet PNG renderer (thread-safe: operates only on
// value snapshots). Enforces Roadmap Rule 7 Safe Share defense-in-depth on every tile.
QImage render_contact_sheet_image(
    const std::vector<CharacterSheetExportSnapshot>& snaps,
    const CastExportSpec& spec,
    QString* error_out = nullptr,
    const std::function<void(int percent, const QString& stage)>& on_progress = {},
    const std::atomic<bool>* cancel_flag = nullptr);

// Runs per-character #309 sheet renders + contact-sheet render + atomic PNG writes on a
// dedicated CPU worker thread, emitting queued progress and completion signals to the UI thread.
class AtlasCastExporter : public QObject {
  Q_OBJECT

 public:
  explicit AtlasCastExporter(QObject* parent = nullptr);
  ~AtlasCastExporter() override;

  void start_export(std::vector<CharacterSheetExportSnapshot> snaps,
                    CastExportSpec spec,
                    std::filesystem::path target_dir,
                    std::filesystem::path repo_root);
  void cancel();
  bool running() const { return running_.load(); }

 signals:
  void progress_changed(int done_steps, int total_steps, int percent, const QString& stage);
  void finished(const rp::dashboard::atlas_shell::CastExportResult& result);

 private:
  void join_worker();

  std::atomic<uint64_t> job_gen_{0};
  std::atomic<bool> cancel_requested_{false};
  std::atomic<bool> running_{false};
  std::thread worker_;
};

// Velvet-styled "Export cast sheets…" dialog hosted by AtlasWidget (Tools ▾ / Ctrl+K).
class AtlasCastExportDialog : public QDialog {
  Q_OBJECT

 public:
  using CountProvider = std::function<int(const CastExportFilter&)>;
  using SnapshotProvider = std::function<std::vector<CharacterSheetExportSnapshot>(
      const CastExportFilter&, bool force_safe_share)>;

  AtlasCastExportDialog(CountProvider count_provider,
                        SnapshotProvider snapshot_provider,
                        bool atlas_safe_share,
                        bool show_mechanics,
                        std::filesystem::path repo_root,
                        std::filesystem::path data_root,
                        QWidget* parent = nullptr);
  ~AtlasCastExportDialog() override;

  // Programmatic controls (used by smoke tests & live Wayland verification).
  void set_kind_filter(const QString& kind);
  void set_squad_filter(int squad);
  void set_scale(int scale);
  void set_safe_share_override(bool safe_share);
  void set_output_dir(const QString& dir_path);
  QString output_dir() const;
  CastExportFilter current_filter() const;
  int matched_count() const { return matched_count_; }
  bool is_exporting() const { return exporter_ && exporter_->running(); }
  int progress_value() const;
  QString status_text() const;
  const CastExportResult& last_result() const { return last_result_; }
  void start_export_now();
  void cancel_export_now();

 signals:
  void export_finished(const rp::dashboard::atlas_shell::CastExportResult& result);

 private:
  CastExportSpec build_spec() const;
  void update_preview_labels();
  void refresh_default_dir_if_untouched();
  void set_controls_enabled(bool enabled);
  void on_browse();

  CountProvider count_provider_;
  SnapshotProvider snapshot_provider_;
  bool atlas_safe_share_ = false;
  bool show_mechanics_ = false;
  std::filesystem::path repo_root_;
  std::filesystem::path data_root_;
  QString date_iso_;
  bool dir_user_edited_ = false;
  int matched_count_ = 0;
  CastExportResult last_result_;

  AtlasCastExporter* exporter_ = nullptr;
  QComboBox* kind_combo_ = nullptr;
  QComboBox* squad_combo_ = nullptr;
  QRadioButton* scale_1x_radio_ = nullptr;
  QRadioButton* scale_2x_radio_ = nullptr;
  QCheckBox* safe_share_chk_ = nullptr;
  QLineEdit* dir_edit_ = nullptr;
  QPushButton* browse_btn_ = nullptr;
  QLabel* preview_label_ = nullptr;
  QLabel* status_label_ = nullptr;
  QProgressBar* progress_bar_ = nullptr;
  QPushButton* export_btn_ = nullptr;
  QPushButton* cancel_btn_ = nullptr;
};

}  // namespace rp::dashboard::atlas_shell

Q_DECLARE_METATYPE(rp::dashboard::atlas_shell::CastExportResult)
