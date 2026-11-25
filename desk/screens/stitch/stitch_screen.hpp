#pragma once

#include "stitch_model.hpp"

#include <QWidget>

#if __has_include("desk/core/screen.h")
#include "desk/core/screen.h"
#define RP_DESK_HAS_CORE_SCREEN 1
#else
#define RP_DESK_HAS_CORE_SCREEN 0
#endif

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;

namespace rp::desk::stitch {

class StitchWidget : public QWidget {
    Q_OBJECT

  public:
    explicit StitchWidget(QWidget* parent = nullptr);

    StitchFormState form_state() const;
    void set_form_state(const StitchFormState& state);
    void apply_inputs_param(const std::string& inputs_param);
    void apply_extract_run_frames_json(const std::string& run_id,
                                       const std::vector<std::string>& frame_ids,
                                       const std::string& json_text);
    void set_known_output_paths(const std::vector<std::string>& paths);
    void apply_job_json(const std::string& json_text);

  signals:
    void fetch_extract_run_frames_requested(const QString& run_id, const QStringList& frame_ids);
    void submit_stitch_job_requested(const QString& json_body);
    void cancel_stitch_job_requested(const QString& job_id);
    void open_workspace_requested(const QString& output_path);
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

  private:
    void rebuild_inputs_list();
    void refresh_ui();

    StitchFormState state_;
    std::vector<std::string> known_outputs_;
    std::optional<StitchJobRecord> active_job_;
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
    QLabel* result_label_{nullptr};
    QPushButton* submit_btn_{nullptr};
    QPushButton* cancel_btn_{nullptr};
    QPushButton* workspace_btn_{nullptr};
    QPushButton* copy_out_btn_{nullptr};
};

#if RP_DESK_HAS_CORE_SCREEN
class StitchScreen : public rp::desk::Screen {
  public:
    rp::desk::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::desk::ScreenContext& ctx) override;
    void on_activated(const rp::desk::NavigationRequest& req) override;
    void on_deactivated() override;

  private:
    StitchWidget* widget_{nullptr};
    rp::desk::ScreenContext ctx_{};
};

std::unique_ptr<rp::desk::Screen> create_stitch_screen(QWidget* parent = nullptr);
#endif

}  // namespace rp::desk::stitch
