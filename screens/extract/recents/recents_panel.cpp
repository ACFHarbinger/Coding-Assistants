#include "recents_panel.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QMenu>
#include <QPushButton>
#include <QSpinBox>
#include <QVBoxLayout>

namespace rp::dashboard::extract {

ExtractRecentsPanel::ExtractRecentsPanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);

    list_ = new QListWidget(this);
    list_->setContextMenuPolicy(Qt::CustomContextMenu);
    root->addWidget(list_, 1);

    auto* row1 = new QHBoxLayout();
    auto* load_btn = new QPushButton("Load Config", this);
    auto* queue_btn = new QPushButton("Add to Queue", this);
    auto* del_btn = new QPushButton("Delete", this);
    auto* clear_btn = new QPushButton("Clear", this);
    row1->addWidget(load_btn);
    row1->addWidget(queue_btn);
    row1->addWidget(del_btn);
    row1->addWidget(clear_btn);
    root->addLayout(row1);

    auto* row2 = new QHBoxLayout();
    add_n_spin_ = new QSpinBox(this);
    add_n_spin_->setRange(1, 100);
    add_n_spin_->setValue(5);
    auto* add_n_btn = new QPushButton("Add N Most Recent to Queue", this);
    row2->addWidget(new QLabel("Count:", this));
    row2->addWidget(add_n_spin_);
    row2->addWidget(add_n_btn, 1);
    root->addLayout(row2);

    notice_label_ = new QLabel(this);
    notice_label_->setWordWrap(true);
    root->addWidget(notice_label_);

    connect(load_btn, &QPushButton::clicked, this, &ExtractRecentsPanel::on_load_selected);
    connect(queue_btn, &QPushButton::clicked, this, &ExtractRecentsPanel::on_add_selected_to_queue);
    connect(del_btn, &QPushButton::clicked, this, &ExtractRecentsPanel::on_delete_selected);
    connect(clear_btn, &QPushButton::clicked, this, &ExtractRecentsPanel::on_clear_all);
    connect(add_n_btn, &QPushButton::clicked, this, &ExtractRecentsPanel::on_add_n_to_queue);
    connect(list_, &QListWidget::itemDoubleClicked, this, &ExtractRecentsPanel::on_load_selected);
    connect(list_, &QListWidget::customContextMenuRequested, this, &ExtractRecentsPanel::on_context_menu);

    refresh_ui();
}

void ExtractRecentsPanel::record_run(RecentRunKind kind,
                                     const ExtractOptionsState& opts,
                                     const ExtractSettings& settings,
                                     const std::string& saved_at,
                                     int64_t snapshot_t_ms,
                                     int64_t video_duration_ms) {
    model_.record(kind, opts, settings, saved_at, snapshot_t_ms, video_duration_ms);
    refresh_ui();
    emit recents_changed();
}

void ExtractRecentsPanel::apply_recents_limit(int limit) {
    model_.apply_limit(limit);
    refresh_ui();
    emit recents_changed();
}

void ExtractRecentsPanel::refresh_ui() {
    list_->clear();
    const auto& entries = model_.entries();
    for (size_t i = 0; i < entries.size(); ++i) {
        auto* item = new QListWidgetItem(
            QString::fromStdString(format_recent_label(i + 1, entries[i])), list_);
        item->setData(Qt::UserRole, QString::fromStdString(entries[i].id));
    }
}

QString ExtractRecentsPanel::selected_id() const {
    auto* item = list_->currentItem();
    return item ? item->data(Qt::UserRole).toString() : QString();
}

void ExtractRecentsPanel::on_load_selected() {
    const QString id = selected_id();
    if (id.isEmpty()) return;
    if (auto cfg = model_.load_config(id.toStdString())) {
        emit load_recent_config_requested(*cfg);
    }
}

void ExtractRecentsPanel::on_add_selected_to_queue() {
    const QString id = selected_id();
    if (id.isEmpty()) return;
    const auto res = model_.pick_single(id.toStdString());
    notice_label_->setText(QString::fromStdString(res.notice));
    for (const auto& entry : res.picked) {
        emit add_recent_to_queue_requested(entry);
    }
}

void ExtractRecentsPanel::on_add_n_to_queue() {
    const auto res = model_.pick_n_most_recent(static_cast<size_t>(add_n_spin_->value()));
    notice_label_->setText(QString::fromStdString(
        res.notice.empty()
            ? ("Queued " + std::to_string(res.picked.size()) + " recent item(s).")
            : res.notice));
    for (const auto& entry : res.picked) {
        emit add_recent_to_queue_requested(entry);
    }
}

void ExtractRecentsPanel::on_delete_selected() {
    const QString id = selected_id();
    if (!id.isEmpty() && model_.remove(id.toStdString())) {
        refresh_ui();
        emit recents_changed();
    }
}

void ExtractRecentsPanel::on_clear_all() {
    model_.clear();
    notice_label_->clear();
    refresh_ui();
    emit recents_changed();
}

void ExtractRecentsPanel::on_context_menu(const QPoint& pos) {
    if (!list_->itemAt(pos)) return;
    QMenu menu(this);
    auto* act_queue = menu.addAction("Add to Queue");
    auto* act_load = menu.addAction("Load Config");
    menu.addSeparator();
    auto* act_del = menu.addAction("Delete");

    QAction* chosen = menu.exec(list_->viewport()->mapToGlobal(pos));
    if (chosen == act_queue) on_add_selected_to_queue();
    else if (chosen == act_load) on_load_selected();
    else if (chosen == act_del) on_delete_selected();
}

}  // namespace rp::dashboard::extract
