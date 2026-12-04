#pragma once

#include <QPointer>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <string>

#include "dashboard/core/screen.h"
#include "dashboard/screens/extract/export/export_panel.hpp"
#include "../screens/common/screen_status_strip.hpp"
#include "dashboard/screens/extract/extract_screen_session.hpp"
#include "dashboard/screens/extract/folder/folder_media_grid.hpp"
#include "dashboard/screens/extract/gallery/gallery_panel.hpp"
#include "dashboard/screens/extract/image_cutter/image_cutter_panel.hpp"
#include "dashboard/screens/extract/options/options_panel.hpp"
#include "dashboard/screens/extract/player/extract_player_widget.hpp"
#include "dashboard/screens/extract/queue/queue_panel.hpp"
#include "dashboard/screens/extract/recents/recents_panel.hpp"

class QDragEnterEvent;
class QDropEvent;
class QGroupBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QSplitter;
class QTabWidget;
class QTimer;

namespace rp::dashboard {

class ApiClient;

// Unified native Extract screen widget (#227) merging #217's ExtractPlayerWidget
// (left: libmpv OpenGL, multi-video tabs, scrub bar, frame step, A/B, shortcuts)
// with #218's Options/Settings, Export, Queue, Recents, and Gallery/Lightbox
// side panels (right), drag-and-drop file/folder open, Probe, live job polling,
// and full ExtractScreenSession persistence across screen switches & restarts.
class ExtractScreenWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ExtractScreenWidget(QWidget* parent = nullptr);
  ~ExtractScreenWidget() override;

  extract::ExtractPlayerWidget* player() const { return player_; }
  extract::ExtractOptionsPanel* options_panel() const { return options_panel_; }
  extract::ExtractExportPanel* export_panel() const { return export_panel_; }
  extract::ExtractQueuePanel* queue_panel() const { return queue_panel_; }
  extract::ExtractRecentsPanel* recents_panel() const { return recents_panel_; }
  extract::ExtractGalleryPanel* gallery_panel() const { return gallery_panel_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  extract::FolderMediaGridWidget* folder_media_grid() const { return folder_media_grid_; }
  extract::ImageCutterPanel* image_cutter_panel() const { return image_cutter_panel_; }
  QTabWidget* mode_tabs() const { return mode_tabs_; }
  QTabWidget* side_tabs() const { return side_tabs_; }
  QSplitter* gallery_splitter() const { return gallery_splitter_; }
  QSplitter* main_splitter() const { return splitter_; }
  QLabel* probe_label() const { return probe_label_; }
  void reset_layout_state();

  // Opens local video(s) or an episode folder directly. Never resets other tabs.
  void open_video_file(const QString& path, bool start_paused = true);
  void open_episode_folder(const QString& folder_path);
  void open_dropped_paths(const QStringList& local_paths);
  void probe_active_source();

  // Captures and restores the full shared session (selected video, tabs,
  // range, cuts, options, settings, queue hold, recents, right tab, splitter).
  extract::ExtractScreenSession capture_session() const;
  void restore_session(const extract::ExtractScreenSession& session);

  QString active_source_path() const;
  bool active_source_is_folder() const { return active_is_folder_; }

  void set_api_client(ApiClient* api);
  void set_data_root(std::string data_root);
  void set_last_browse_dir(const QString& dir) { last_browse_dir_ = dir; }
  QString last_browse_dir() const { return last_browse_dir_; }
  void poll_server_jobs();

  // Triggers the same code paths as clicking the corresponding UI actions.
  void submit_snapshot_now();
  void open_snapshot_frame_picker();
  void submit_extract_now();
  void submit_export_now(extract::ExportFormat format);
  void load_run_frames(const QString& job_id);
  void load_output_folder_gallery(const QString& dir_path);
  void browse_video_dialog();
  void browse_folder_dialog();
  void load_default_output_folder_gallery();
  QListWidget* folder_media_list() const {
    return folder_media_grid_ ? folder_media_grid_->list_widget() : nullptr;
  }

  std::string last_extract_job_id() const { return last_extract_job_id_; }
  std::string last_export_job_id() const { return last_export_job_id_; }
  std::string last_snapshot_path() const { return last_snapshot_path_; }
  std::string last_export_output_path() const { return last_export_output_path_; }

 signals:
  void send_to_stitch_requested(const QString& inputs_param);
  void compare_in_inspect_requested(const QString& path_a, const QString& path_b);
  void status_message(const QString& msg);
  void session_dirty();

 protected:
  void dragEnterEvent(QDragEnterEvent* event) override;
  void dropEvent(QDropEvent* event) override;

 private slots:
  void on_browse_video();
  void on_browse_folder();
  void on_load_path_clicked();
  void on_probe_clicked();
  void on_player_video_changed(const QString& path);
  void on_player_range_changed(qint64 start_ms, qint64 end_ms, bool valid, qint64 effective_ms);
  void on_player_cuts_changed();
  void on_options_changed(const rp::dashboard::extract::ExtractOptionsState& opts);
  void on_settings_applied(const rp::dashboard::extract::ExtractSettings& settings);
  void on_snapshot_requested(const QString& json_payload);
  void on_extract_requested(const QString& json_body);
  void on_export_job_requested(const QString& format, const QString& json_payload);
  void on_hold_current_requested(rp::dashboard::extract::HoldKind kind);
  void on_start_hold_item(const rp::dashboard::extract::HoldItem& item);
  void on_cancel_server_job(const QString& job_id);
  void on_load_job_config(const rp::dashboard::extract::ExtractOptionsState& opts);
  void on_view_job_frames(const QString& job_id);
  void on_load_recent_config(const rp::dashboard::extract::LoadedRecentConfig& cfg);
  void on_add_recent_to_queue(const rp::dashboard::extract::RecentEntry& entry);
  void on_delete_paths_requested(const QString& json_payload);
  void on_hover_thumbnail_requested(qint64 ts_ms, int width);

 private:
  void build_ui();
  void wire_signals();
  void scan_folder_media(const QString& folder_path);
  std::string resolve_effective_extract_root() const;
  static std::string current_iso_utc();
  void sync_cuts_from_player();
  void set_status(const QString& msg);

  QTabWidget* mode_tabs_ = nullptr;
  QSplitter* gallery_splitter_ = nullptr;
  QSplitter* splitter_ = nullptr;
  QLineEdit* source_edit_ = nullptr;
  QLabel* probe_label_ = nullptr;
  extract::FolderMediaGridWidget* folder_media_grid_ = nullptr;
  extract::ExtractPlayerWidget* player_ = nullptr;
  extract::ImageCutterPanel* image_cutter_panel_ = nullptr;

  QTabWidget* side_tabs_ = nullptr;
  extract::ExtractOptionsPanel* options_panel_ = nullptr;
  extract::ExtractExportPanel* export_panel_ = nullptr;
  extract::ExtractQueuePanel* queue_panel_ = nullptr;
  extract::ExtractRecentsPanel* recents_panel_ = nullptr;
  extract::ExtractGalleryPanel* gallery_panel_ = nullptr;

  QTimer* job_poll_timer_ = nullptr;
  std::string active_run_id_;
  std::string active_export_id_;
  std::string last_extract_job_id_;
  std::string last_export_job_id_;
  std::string last_snapshot_path_;
  std::string last_export_output_path_;
  std::string active_folder_path_;
  std::string data_root_;
  QString last_browse_dir_;
  bool active_is_folder_ = false;
  bool restoring_session_ = false;

  ApiClient* api_ = nullptr;
};

// `rp::dashboard::Screen` adapter registered with MainWindow under id `"extract"`.
class ExtractScreen final : public Screen {
 public:
  explicit ExtractScreen(QWidget* parent = nullptr);
  ~ExtractScreen() override;

  ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_.data(); }
  void attach(const ScreenContext& ctx) override;
  void on_activated(const NavigationRequest& request) override;
  void on_deactivated() override;
  bool can_close() override;
  std::vector<ScreenCommand> commands() override;
  std::vector<ShortcutHint> shortcuts() const override;
  void on_layout_reset() override;

  void open_video(const QString& path, bool start_paused = true);
  void open_folder(const QString& dir_path);
  void open_dropped_paths(const QStringList& local_paths);

  ExtractScreenWidget* extract_widget() const { return widget_.data(); }
  extract::ExtractPlayerWidget* player() const { return widget_ ? widget_->player() : nullptr; }
  extract::ExtractOptionsPanel* options_panel() const {
    return widget_ ? widget_->options_panel() : nullptr;
  }
  extract::ExtractExportPanel* export_panel() const {
    return widget_ ? widget_->export_panel() : nullptr;
  }
  extract::ExtractQueuePanel* queue_panel() const {
    return widget_ ? widget_->queue_panel() : nullptr;
  }
  extract::ExtractRecentsPanel* recents_panel() const {
    return widget_ ? widget_->recents_panel() : nullptr;
  }
  extract::ExtractGalleryPanel* gallery_panel() const {
    return widget_ ? widget_->gallery_panel() : nullptr;
  }

 private:
  void persist_session();
  void load_persisted_session_once();

  QPointer<ExtractScreenWidget> widget_;
  ScreenContext ctx_{};
  bool session_loaded_ = false;
};

}  // namespace rp::dashboard
