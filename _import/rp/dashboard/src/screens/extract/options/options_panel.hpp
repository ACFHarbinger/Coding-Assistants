#pragma once

#include "options_model.hpp"

#include <QWidget>

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QSpinBox;

namespace rp::dashboard::extract {

class ExtractOptionsPanel : public QWidget {
    Q_OBJECT

  public:
    explicit ExtractOptionsPanel(QWidget* parent = nullptr);

    ExtractOptionsState options() const;
    void set_options(const ExtractOptionsState& opts);

    ExtractSettings settings() const;
    void set_settings(const ExtractSettings& settings);

    void set_source_path(const std::string& path, bool is_folder);
    void set_range(const std::optional<TimeRangeMs>& range);
    void set_cuts(const std::vector<CutSegmentMs>& cuts);

  signals:
    void options_changed(const rp::dashboard::extract::ExtractOptionsState& opts);
    void out_dir_changed(const QString& new_out_dir);
    void open_out_dir_requested(const QString& out_dir);
    void settings_applied(const rp::dashboard::extract::ExtractSettings& settings);

  private slots:
    void on_browse_out_dir();
    void on_browse_default_out_dir();
    void on_control_changed();
    void on_apply_settings();

  private:
    void update_validation_ui();

    ExtractOptionsState state_;
    ExtractSettings settings_;

    // Options controls
    QComboBox* mode_combo_{nullptr};
    QSpinBox* interval_spin_{nullptr};
    QComboBox* scene_thresh_combo_{nullptr};
    QComboBox* size_combo_{nullptr};
    QCheckBox* vertical_check_{nullptr};
    QComboBox* bit_depth_combo_{nullptr};
    QSpinBox* max_frames_spin_{nullptr};
    QComboBox* tier_combo_{nullptr};
    QCheckBox* catalog_check_{nullptr};
    QLineEdit* out_dir_edit_{nullptr};
    QPushButton* out_dir_browse_{nullptr};
    QLabel* mode_summary_label_{nullptr};
    QLabel* out_dir_error_label_{nullptr};

    // Extract Settings controls (applied live)
    QSpinBox* seek_step_spin_{nullptr};
    QSpinBox* gif_colors_spin_{nullptr};
    QSpinBox* fps_clamp_spin_{nullptr};
    QSpinBox* threads_spin_{nullptr};
    QSpinBox* thumb_size_spin_{nullptr};
    QSpinBox* recents_limit_spin_{nullptr};
    QLineEdit* default_out_dir_edit_{nullptr};
    QPushButton* default_out_browse_{nullptr};
    QPushButton* apply_settings_btn_{nullptr};

    bool syncing_{false};
};

}  // namespace rp::dashboard::extract
