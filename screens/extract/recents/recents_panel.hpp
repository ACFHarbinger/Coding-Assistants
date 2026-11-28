#pragma once

#include "recents_model.hpp"

#include <QWidget>

class QLabel;
class QListWidget;
class QSpinBox;

namespace rp::dashboard::extract {

class ExtractRecentsPanel : public QWidget {
    Q_OBJECT

  public:
    explicit ExtractRecentsPanel(QWidget* parent = nullptr);

    RecentsModel& model() { return model_; }
    const RecentsModel& model() const { return model_; }

    void record_run(RecentRunKind kind,
                    const ExtractOptionsState& opts,
                    const ExtractSettings& settings,
                    const std::string& saved_at,
                    int64_t snapshot_t_ms = 0,
                    int64_t video_duration_ms = 0);
    void apply_recents_limit(int limit);
    void refresh_ui();

  signals:
    void load_recent_config_requested(const rp::dashboard::extract::LoadedRecentConfig& config);
    void add_recent_to_queue_requested(const rp::dashboard::extract::RecentEntry& entry);
    void recents_changed();

  private slots:
    void on_load_selected();
    void on_add_selected_to_queue();
    void on_add_n_to_queue();
    void on_delete_selected();
    void on_clear_all();
    void on_context_menu(const QPoint& pos);

  private:
    QString selected_id() const;

    RecentsModel model_;
    QListWidget* list_{nullptr};
    QSpinBox* add_n_spin_{nullptr};
    QLabel* notice_label_{nullptr};
};

}  // namespace rp::dashboard::extract
