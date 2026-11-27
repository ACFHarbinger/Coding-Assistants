#include "queue_panel.hpp"

#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QTreeWidget>
#include <QVBoxLayout>

namespace rp::desk::extract {

ExtractQueuePanel::ExtractQueuePanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);

    // --- On Hold (local editable queue with drag-and-drop reorder) ---
    auto* hold_box = new QGroupBox("On Hold", this);
    auto* hold_layout = new QVBoxLayout(hold_box);
    hold_list_ = new QListWidget(hold_box);
    hold_list_->setDragEnabled(true);
    hold_list_->setAcceptDrops(true);
    hold_list_->setDropIndicatorShown(true);
    hold_list_->setDragDropMode(QAbstractItemView::InternalMove);
    hold_layout->addWidget(hold_list_);
    connect(hold_list_->model(), &QAbstractItemModel::rowsMoved, this,
            [this](const QModelIndex&, int start, int /*end*/, const QModelIndex&, int dest) {
                const int target = (dest > start) ? (dest - 1) : dest;
                if (start >= 0 && target >= 0 && start != target) {
                    model_.move_hold(static_cast<size_t>(start), target - start);
                    refresh_ui();
                    hold_list_->setCurrentRow(target);
                    emit queue_state_changed();
                }
            });

    auto* hold_btns = new QHBoxLayout();
    auto* up_btn = new QPushButton("Up", hold_box);
    auto* down_btn = new QPushButton("Down", hold_box);
    auto* rm_btn = new QPushButton("Remove", hold_box);
    auto* clr_btn = new QPushButton("Clear", hold_box);
    auto* start_one_btn = new QPushButton("Start Selected", hold_box);
    auto* start_all_btn = new QPushButton("Start All", hold_box);
    for (auto* b : {up_btn, down_btn, rm_btn, clr_btn, start_one_btn, start_all_btn}) {
        hold_btns->addWidget(b);
    }
    hold_layout->addLayout(hold_btns);
    root->addWidget(hold_box);

    // --- In Process / Finished (server jobs) ---
    auto* jobs_box = new QGroupBox("Server Jobs (In Process / Finished)", this);
    auto* jobs_layout = new QVBoxLayout(jobs_box);
    jobs_tree_ = new QTreeWidget(jobs_box);
    jobs_tree_->setHeaderLabels({"Job", "State", "Progress", "Rate / Status"});
    jobs_tree_->header()->setSectionResizeMode(QHeaderView::ResizeToContents);
    jobs_tree_->header()->setStretchLastSection(true);
    jobs_layout->addWidget(jobs_tree_);

    auto* job_btns = new QHBoxLayout();
    auto* cancel_btn = new QPushButton("Cancel", jobs_box);
    auto* load_btn = new QPushButton("Load Config", jobs_box);
    auto* view_btn = new QPushButton("View Frames", jobs_box);
    auto* dismiss_btn = new QPushButton("Dismiss", jobs_box);
    auto* clear_fin_btn = new QPushButton("Clear Finished", jobs_box);
    for (auto* b : {cancel_btn, load_btn, view_btn, dismiss_btn, clear_fin_btn}) {
        job_btns->addWidget(b);
    }
    jobs_layout->addLayout(job_btns);
    root->addWidget(jobs_box, 1);

    summary_label_ = new QLabel(this);
    root->addWidget(summary_label_);

    connect(up_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_move_up);
    connect(down_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_move_down);
    connect(rm_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_remove_hold);
    connect(clr_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_clear_hold);
    connect(start_one_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_start_selected);
    connect(start_all_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_start_all);

    connect(cancel_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_cancel_job);
    connect(load_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_load_job_config);
    connect(view_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_view_job_frames);
    connect(dismiss_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_dismiss_job);
    connect(clear_fin_btn, &QPushButton::clicked, this, &ExtractQueuePanel::on_clear_finished);

    refresh_ui();
}

void ExtractQueuePanel::add_hold_item(const ExtractOptionsState& opts,
                                      HoldKind kind,
                                      int64_t duration_ms,
                                      const std::string& created_at) {
    model_.add_hold(opts, kind, duration_ms, created_at);
    refresh_ui();
    emit queue_state_changed();
}

void ExtractQueuePanel::retarget_hold_out_dir(const std::string& new_out_dir) {
    if (model_.retarget_hold_out_dir(new_out_dir) > 0) {
        refresh_ui();
        emit queue_state_changed();
    }
}

void ExtractQueuePanel::sync_server_jobs_json(const std::string& json_text, double now_epoch_s) {
    JsonValue parsed;
    if (!json_parse(json_text, parsed)) return;
    model_.sync_server_jobs(parsed, now_epoch_s);
    refresh_ui();
}

void ExtractQueuePanel::refresh_ui() {
    hold_list_->clear();
    for (const auto& item : model_.hold_items()) {
        auto* row = new QListWidgetItem(QString::fromStdString(item.label), hold_list_);
        row->setData(Qt::UserRole, QString::fromStdString(item.id));
    }

    jobs_tree_->clear();
    const auto active = model_.active_jobs();
    const auto finished = model_.finished_jobs();

    auto append_job = [this](const ServerJobEntry& job) {
        auto* item = new QTreeWidgetItem(jobs_tree_);
        item->setData(0, Qt::UserRole, QString::fromStdString(job.id));
        const QString title = QString::fromStdString(stem_from_path(job.payload_options.source)) +
                              " (" + QString::fromStdString(job.id.substr(0, std::min<size_t>(8, job.id.size()))) + ")";
        item->setText(0, title);
        item->setText(1, QString::fromStdString(job.state));
        if (job.progress >= 0.0) {
            item->setText(2, QString("%1%").arg(static_cast<int>(job.progress * 100.0)));
        } else {
            item->setText(2, job.is_terminal() ? "100%" : "…");
        }
        QString detail = QString::fromStdString(job.error.empty() ? job.status_text : job.error);
        if (job.rate_fps > 0.0) {
            const QString rate = QString("%1 fr/s").arg(job.rate_fps, 0, 'f', 1);
            detail = detail.isEmpty() ? rate : (rate + " · " + detail);
        }
        item->setText(3, detail);
    };

    for (const auto& j : active) append_job(j);
    for (const auto& j : finished) append_job(j);

    summary_label_->setText(
        QString("On Hold: %1 · Active: %2 · Finished: %3")
            .arg(model_.hold_items().size())
            .arg(active.size())
            .arg(finished.size()));
}

QString ExtractQueuePanel::selected_hold_id() const {
    auto* item = hold_list_->currentItem();
    return item ? item->data(Qt::UserRole).toString() : QString();
}

QString ExtractQueuePanel::selected_job_id() const {
    auto* item = jobs_tree_->currentItem();
    return item ? item->data(0, Qt::UserRole).toString() : QString();
}

void ExtractQueuePanel::on_move_up() {
    int row = hold_list_->currentRow();
    if (row > 0 && model_.move_hold(static_cast<size_t>(row), -1)) {
        refresh_ui();
        hold_list_->setCurrentRow(row - 1);
        emit queue_state_changed();
    }
}

void ExtractQueuePanel::on_move_down() {
    int row = hold_list_->currentRow();
    if (row >= 0 && model_.move_hold(static_cast<size_t>(row), 1)) {
        refresh_ui();
        hold_list_->setCurrentRow(row + 1);
        emit queue_state_changed();
    }
}

void ExtractQueuePanel::on_remove_hold() {
    const QString id = selected_hold_id();
    if (!id.isEmpty() && model_.remove_hold(id.toStdString())) {
        refresh_ui();
        emit queue_state_changed();
    }
}

void ExtractQueuePanel::on_clear_hold() {
    model_.clear_hold();
    refresh_ui();
    emit queue_state_changed();
}

void ExtractQueuePanel::on_start_selected() {
    const QString id = selected_hold_id();
    if (id.isEmpty()) return;
    if (auto item = model_.take_hold(id.toStdString())) {
        refresh_ui();
        emit queue_state_changed();
        emit start_hold_item_requested(*item);
    }
}

void ExtractQueuePanel::on_start_all() {
    auto items = model_.take_all_hold();
    if (items.empty()) return;
    refresh_ui();
    emit queue_state_changed();
    for (const auto& item : items) {
        emit start_hold_item_requested(item);
    }
}

void ExtractQueuePanel::on_cancel_job() {
    const QString id = selected_job_id();
    if (!id.isEmpty()) emit cancel_server_job_requested(id);
}

void ExtractQueuePanel::on_load_job_config() {
    const QString id = selected_job_id();
    if (id.isEmpty()) return;
    if (auto opts = model_.load_config_from_job(id.toStdString())) {
        emit load_job_config_requested(*opts);
    }
}

void ExtractQueuePanel::on_view_job_frames() {
    const QString id = selected_job_id();
    if (!id.isEmpty()) emit view_job_frames_requested(id);
}

void ExtractQueuePanel::on_dismiss_job() {
    const QString id = selected_job_id();
    if (!id.isEmpty() && model_.dismiss_finished_job(id.toStdString())) {
        refresh_ui();
        emit queue_state_changed();
    }
}

void ExtractQueuePanel::on_clear_finished() {
    if (model_.clear_finished_jobs() > 0) {
        refresh_ui();
        emit queue_state_changed();
    }
}

}  // namespace rp::desk::extract
