#pragma once

#include "export/export_panel.hpp"
#include "extract_screen_session.hpp"
#include "gallery/gallery_panel.hpp"
#include "options/options_panel.hpp"
#include "player/extract_player_widget.hpp"
#include "queue/queue_panel.hpp"
#include "recents/recents_panel.hpp"

#include <QWidget>

#include <memory>
#include <string>

#if __has_include("desk/core/screen.h")
#include "desk/core/screen.h"
#define RP_EXTRACT_HAS_CORE_SCREEN 1
#else
#define RP_EXTRACT_HAS_CORE_SCREEN 0
#endif

#if __has_include("desk/core/api/api_client.hpp")
#include "desk/core/api/api_client.hpp"
#define RP_EXTRACT_HAS_API_CLIENT 1
#else
#define RP_EXTRACT_HAS_API_CLIENT 0
#endif

class QDragEnterEvent;
class QDropEvent;
class QLabel;
class QSplitter;
class QTabWidget;
class QTimer;

namespace rp::desk::extract {

// Coherent Extract screen widget gluing #217's ExtractPlayerWidget (left)
// with #218's Options/Settings, Export, Queue, Recents, and Gallery/Lightbox
// side panels (right), shared session state, and drag-and-drop file/folder open.
class ExtractScreenWidget : public QWidget {
    Q_OBJECT

  public:
    explicit ExtractScreenWidget(QWidget* parent = nullptr);
    ~ExtractScreenWidget() override;

    ExtractPlayerWidget* player() { return player_; }
    ExtractOptionsPanel* options_panel() { return options_panel_; }
    ExtractExportPanel* export_panel() { return export_panel_; }
    ExtractQueuePanel* queue_panel() { return queue_panel_; }
    ExtractRecentsPanel* recents_panel() { return recents_panel_; }
    ExtractGalleryPanel* gallery_panel() { return gallery_panel_; }
    QTabWidget* side_tabs() { return side_tabs_; }

    // Opens local video(s) or an episode folder directly. Never resets other tabs.
    void open_video_file(const QString& path, bool start_paused = true);
    void open_episode_folder(const QString& folder_path);
    void open_dropped_paths(const QStringList& local_paths);

    // Captures and restores the full shared session (selected video, tabs,
    // range, cuts, options, settings, queue hold, recents, right tab).
    ExtractScreenSession capture_session() const;
    void restore_session(const ExtractScreenSession& session);

    QString active_source_path() const;
    bool active_source_is_folder() const { return active_is_folder_; }

#if RP_EXTRACT_HAS_API_CLIENT
    void set_api_client(rp::desk::ApiClient* api);
#endif

  signals:
    void send_to_stitch_requested(const QString& inputs_param);
    void status_message(const QString& msg);
    void session_dirty();

  protected:
    void dragEnterEvent(QDragEnterEvent* event) override;
    void dropEvent(QDropEvent* event) override;

  private slots:
    void on_browse_video();
    void on_browse_folder();
    void on_probe_clicked();
    void on_player_video_changed(const QString& path);
    void on_player_range_changed(qint64 start_ms, qint64 end_ms, bool valid, qint64 effective_ms);
    void on_player_cuts_changed();
    void on_options_changed(const rp::desk::extract::ExtractOptionsState& opts);
    void on_settings_applied(const rp::desk::extract::ExtractSettings& settings);
    void on_snapshot_requested(const QString& json_payload);
    void on_extract_requested(const QString& json_body);
    void on_export_job_requested(const QString& format, const QString& json_payload);
    void on_hold_current_requested(rp::desk::extract::HoldKind kind);
    void on_start_hold_item(const rp::desk::extract::HoldItem& item);
    void on_cancel_server_job(const QString& job_id);
    void on_load_job_config(const rp::desk::extract::ExtractOptionsState& opts);
    void on_view_job_frames(const QString& job_id);
    void on_load_recent_config(const rp::desk::extract::LoadedRecentConfig& cfg);
    void on_add_recent_to_queue(const rp::desk::extract::RecentEntry& entry);
    void on_delete_paths_requested(const QString& json_payload);
    void on_hover_thumbnail_requested(qint64 ts_ms, int width);
    void poll_server_jobs();

  private:
    void build_ui();
    void wire_signals();
    static std::string current_iso_utc();
    void sync_cuts_from_player();
    void set_status(const QString& msg);

    QSplitter* splitter_{nullptr};
    QLabel* source_label_{nullptr};
    QLabel* probe_label_{nullptr};
    ExtractPlayerWidget* player_{nullptr};

    QTabWidget* side_tabs_{nullptr};
    ExtractOptionsPanel* options_panel_{nullptr};
    ExtractExportPanel* export_panel_{nullptr};
    ExtractQueuePanel* queue_panel_{nullptr};
    ExtractRecentsPanel* recents_panel_{nullptr};
    ExtractGalleryPanel* gallery_panel_{nullptr};

    QTimer* job_poll_timer_{nullptr};
    std::string active_run_id_;
    std::string active_folder_path_;
    bool active_is_folder_{false};

#if RP_EXTRACT_HAS_API_CLIENT
    rp::desk::ApiClient* api_{nullptr};
#endif
};

#if RP_EXTRACT_HAS_CORE_SCREEN
class ExtractScreen : public rp::desk::Screen {
  public:
    explicit ExtractScreen(QWidget* parent = nullptr);

    rp::desk::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::desk::ScreenContext& ctx) override;
    void on_activated(const rp::desk::NavigationRequest& request) override;
    void on_deactivated() override;
    bool can_close() override;

    ExtractScreenWidget* extract_widget() { return widget_; }

  private:
    void persist_session();
    void load_persisted_session_once();

    QWidget* parent_{nullptr};
    ExtractScreenWidget* widget_{nullptr};
    rp::desk::ScreenContext ctx_{};
    bool session_loaded_{false};
};

// Factory for MainWindow::register_screen(...) integration (#221).
std::unique_ptr<rp::desk::Screen> create_extract_screen(QWidget* parent = nullptr);
#endif

}  // namespace rp::desk::extract
