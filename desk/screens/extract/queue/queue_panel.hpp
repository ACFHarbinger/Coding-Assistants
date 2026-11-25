#pragma once

#include "queue_model.hpp"

#include <QWidget>

class QLabel;
class QListWidget;
class QPushButton;
class QTreeWidget;

namespace rp::desk::extract {

class ExtractQueuePanel : public QWidget {
    Q_OBJECT

  public:
    explicit ExtractQueuePanel(QWidget* parent = nullptr);

    ExtractQueueModel& model() { return model_; }
    const ExtractQueueModel& model() const { return model_; }

    void add_hold_item(const ExtractOptionsState& opts, HoldKind kind, int64_t duration_ms, const std::string& created_at);
    void retarget_hold_out_dir(const std::string& new_out_dir);
    void sync_server_jobs_json(const std::string& json_text, double now_epoch_s = 0.0);
    void refresh_ui();

  signals:
    void start_hold_item_requested(const rp::desk::extract::HoldItem& item);
    void cancel_server_job_requested(const QString& job_id);
    void load_job_config_requested(const rp::desk::extract::ExtractOptionsState& opts);
    void view_job_frames_requested(const QString& job_id);
    void queue_state_changed();

  private slots:
    void on_move_up();
    void on_move_down();
    void on_remove_hold();
    void on_clear_hold();
    void on_start_selected();
    void on_start_all();
    void on_cancel_job();
    void on_load_job_config();
    void on_view_job_frames();
    void on_dismiss_job();
    void on_clear_finished();

  private:
    QString selected_hold_id() const;
    QString selected_job_id() const;

    ExtractQueueModel model_;
    QListWidget* hold_list_{nullptr};
    QTreeWidget* jobs_tree_{nullptr};
    QLabel* summary_label_{nullptr};
};

}  // namespace rp::desk::extract
