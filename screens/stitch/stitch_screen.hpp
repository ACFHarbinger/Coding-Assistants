#pragma once

#include "stitch_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QTimer>
#include <QWidget>

#include <memory>
#include <optional>
#include <string>
#include <vector>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_HAS_CORE_SCREEN 1
#else
#define RP_DASHBOARD_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_STITCH_HAS_API_CLIENT 1
#else
#define RP_STITCH_HAS_API_CLIENT 0
#endif

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;

namespace rp::dashboard::stitch {

class StitchWidget : public QWidget {
    Q_OBJECT

  public:
    explicit StitchWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_STITCH_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    StitchFormState form_state() const;
    void set_form_state(const StitchFormState& state);
    void apply_inputs_param(const std::string& inputs_param);
    void apply_extract_run_frames_json(const std::string& run_id,
                                       const std::vector<std::string>& frame_ids,
                                       const std::string& json_text);
    void set_known_output_paths(const std::vector<std::string>& paths);
    void apply_job_json(const std::string& json_text);
    void apply_recent_jobs_json(const std::string& json_text);
    void refresh_recent_jobs();
    void submit_current_job();

    const std::optional<StitchJobRecord>& active_job() const { return active_job_; }
    const std::vector<StitchJobRecord>& recent_jobs() const { return recent_jobs_; }

  signals:
    void fetch_extract_run_frames_requested(const QString& run_id, const QStringList& frame_ids);
    void submit_stitch_job_requested(const QString& json_body);
    void cancel_stitch_job_requested(const QString& job_id);
    void open_workspace_requested(const QString& output_path);
    void open_inspect_requested(const QString& target_uri);
    void status_message(const QString& msg);

  private slots:
    void on_add_images();
    void on_add_draft();
    void on_move_up();
    void on_move_down();
    void on_remove_input();
    void on_reverse_inputs();
    void on_clear_inputs();
    void on_browse_out_dir();
    void on_control_changed();
    void on_submit();
    void on_cancel();
    void on_copy_output_path();
    void on_open_workspace();
    void on_open_inspect();
    void on_recent_job_selected();
    void on_poll_active_job();

  private:
    void rebuild_inputs_list();
    void rebuild_recent_jobs_list();
    void update_preview_pixmap();
    void refresh_ui();
    void fetch_extract_run_frames_http(const std::string& run_id,
                                       const std::vector<std::string>& frame_ids);
    void submit_stitch_job_http(const std::string& json_body);
    void cancel_stitch_job_http(const std::string& job_id);
    void get_raw(const std::string& path,
                 std::function<void(bool, const QByteArray&, const QString&)> cb);
    void post_json_raw(const std::string& path, const std::string& body,
                       std::function<void(bool, const std::string&, const QString&)> cb);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    QNetworkAccessManager nam_;
#if RP_STITCH_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    StitchFormState state_;
    std::vector<std::string> known_outputs_;
    std::optional<StitchJobRecord> active_job_;
    std::vector<StitchJobRecord> recent_jobs_;
    QTimer poll_timer_;
    bool syncing_{false};

    QListWidget* inputs_list_{nullptr};
    QLineEdit* path_draft_edit_{nullptr};
    QComboBox* mode_combo_{nullptr};
    QSpinBox* spacing_spin_{nullptr};
    QComboBox* align_combo_{nullptr};
    QSpinBox* gif_ms_spin_{nullptr};
    QSpinBox* grid_rows_spin_{nullptr};
    QSpinBox* grid_cols_spin_{nullptr};
    QComboBox* pan_engine_combo_{nullptr};
    QComboBox* pan_mode_combo_{nullptr};
    QLineEdit* out_dir_edit_{nullptr};
    QLineEdit* stem_edit_{nullptr};
    QComboBox* tier_combo_{nullptr};
    QCheckBox* catalog_check_{nullptr};
    QLabel* planned_label_{nullptr};
    QLabel* error_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
    QLabel* result_label_{nullptr};
    QLabel* preview_label_{nullptr};
    QLabel* sidecar_label_{nullptr};
    QListWidget* recent_list_{nullptr};
    QPushButton* submit_btn_{nullptr};
    QPushButton* cancel_btn_{nullptr};
    QPushButton* workspace_btn_{nullptr};
    QPushButton* inspect_btn_{nullptr};
    QPushButton* copy_out_btn_{nullptr};
};

#if RP_DASHBOARD_HAS_CORE_SCREEN
class StitchScreen : public rp::dashboard::Screen {
  public:
    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& req) override;
    void on_deactivated() override;
    std::vector<rp::dashboard::ScreenCommand> commands() override;

  private:
    StitchWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};

std::unique_ptr<rp::dashboard::Screen> create_stitch_screen(QWidget* parent = nullptr);
#endif

}  // namespace rp::dashboard::stitch
