#include "gallery_panel.hpp"

#include "lightbox_dialog.hpp"
#include "screens/extract/options/options_model.hpp"

#include <QApplication>
#include <QClipboard>
#include <QComboBox>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QIcon>
#include <QInputDialog>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMenu>
#include <QMessageBox>
#include <QMouseEvent>
#include <QPushButton>
#include <QRubberBand>
#include <QSlider>
#include <QTimer>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <algorithm>

namespace rp::dashboard::extract {

ExtractGalleryPanel::ExtractGalleryPanel(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);

    // Row 1: Search + Sort toolbar
    auto* top_bar = new QHBoxLayout();
    search_edit_ = new QLineEdit(this);
    search_edit_->setPlaceholderText("Filter frames… (-exclude, \"phrase\", a|b)");
    search_edit_->setClearButtonEnabled(true);

    sort_combo_ = new QComboBox(this);
    sort_combo_->addItem("Name (natural)", static_cast<int>(GallerySortField::Name));
    sort_combo_->addItem("Timestamp", static_cast<int>(GallerySortField::Time));
    sort_combo_->addItem("Date modified", static_cast<int>(GallerySortField::Date));
    sort_combo_->addItem("File size", static_cast<int>(GallerySortField::Size));
    sort_combo_->addItem("Extension", static_cast<int>(GallerySortField::Extension));

    sort_dir_btn_ = new QPushButton("Asc", this);

    top_bar->addWidget(search_edit_, 1);
    top_bar->addWidget(sort_combo_);
    top_bar->addWidget(sort_dir_btn_);
    root->addLayout(top_bar);

    // Row 2: Thumbnail size slider
    auto* size_bar = new QHBoxLayout();
    auto* size_lbl = new QLabel("Thumb size:", this);
    thumb_slider_ = new QSlider(Qt::Horizontal, this);
    thumb_slider_->setRange(64, 512);
    thumb_slider_->setSingleStep(16);
    thumb_slider_->setValue(thumb_size_px_);
    thumb_slider_->setToolTip("Thumbnail size (64–512 px; or Ctrl+Wheel)");
    size_bar->addWidget(size_lbl);
    size_bar->addWidget(thumb_slider_, 1);
    root->addLayout(size_bar);

    // Row 3: Gallery actions (dedicated row so labels never clip at narrow pane widths)
    auto* action_bar = new QHBoxLayout();
    auto* load_dir_btn = new QPushButton("Load Folder", this);
    load_dir_btn->setToolTip("Load existing frames/clips from the active output folder");
    auto* compare_btn = new QPushButton("Compare (C)", this);
    compare_btn->setToolTip("Compare 2 selected frames in Inspect (shortcut: C)");
    auto* stitch_btn = new QPushButton("Send to Stitcher", this);

    action_bar->addWidget(load_dir_btn);
    action_bar->addWidget(compare_btn);
    action_bar->addWidget(stitch_btn);
    action_bar->addStretch(1);
    root->addLayout(action_bar);

    // Thumbnail grid with QRubberBand marquee selection
    grid_view_ = new QListWidget(this);
    grid_view_->setViewMode(QListView::IconMode);
    grid_view_->setResizeMode(QListView::Adjust);
    grid_view_->setMovement(QListView::Static);
    grid_view_->setSelectionMode(QAbstractItemView::ExtendedSelection);
    grid_view_->setWrapping(true);
    grid_view_->setSpacing(8);
    grid_view_->setContextMenuPolicy(Qt::CustomContextMenu);
    grid_view_->viewport()->installEventFilter(this);
    rubber_band_ = new QRubberBand(QRubberBand::Rectangle, grid_view_->viewport());
    root->addWidget(grid_view_, 1);

    status_label_ = new QLabel(this);
    root->addWidget(status_label_);

    search_debounce_ = new QTimer(this);
    search_debounce_->setSingleShot(true);
    search_debounce_->setInterval(300);

    connect(search_edit_, &QLineEdit::textChanged, this, [this]() { search_debounce_->start(); });
    connect(search_debounce_, &QTimer::timeout, this, &ExtractGalleryPanel::rebuild_view);
    connect(sort_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, &ExtractGalleryPanel::rebuild_view);
    connect(sort_dir_btn_, &QPushButton::clicked, this, [this]() {
        sort_ascending_ = !sort_ascending_;
        sort_dir_btn_->setText(sort_ascending_ ? "Asc" : "Desc");
        rebuild_view();
    });
    connect(thumb_slider_, &QSlider::valueChanged, this, [this](int px) {
        if (px != thumb_size_px_) set_thumbnail_size(px);
    });
    connect(load_dir_btn, &QPushButton::clicked, this, &ExtractGalleryPanel::load_output_dir_requested);
    connect(compare_btn, &QPushButton::clicked, this, &ExtractGalleryPanel::on_compare_selected);
    connect(stitch_btn, &QPushButton::clicked, this, &ExtractGalleryPanel::on_send_to_stitch);
    connect(grid_view_, &QListWidget::customContextMenuRequested, this, &ExtractGalleryPanel::on_context_menu);
    connect(grid_view_, &QListWidget::itemDoubleClicked, this, &ExtractGalleryPanel::on_open_lightbox);

    set_thumbnail_size(thumb_size_px_);
}

void ExtractGalleryPanel::set_items(const std::vector<GalleryItem>& items, const std::string& run_id) {
    all_items_ = items;
    run_id_ = run_id;
    selection_.clear();
    rebuild_view();
}

void ExtractGalleryPanel::append_item(const GalleryItem& item) {
    for (const auto& existing : all_items_) {
        if (existing.path == item.path) return;
    }
    all_items_.push_back(item);
    rebuild_view();
}

void ExtractGalleryPanel::set_thumbnail_size(int px) {
    thumb_size_px_ = std::clamp(px, 64, 512);
    if (thumb_slider_ && thumb_slider_->value() != thumb_size_px_) {
        thumb_slider_->blockSignals(true);
        thumb_slider_->setValue(thumb_size_px_);
        thumb_slider_->blockSignals(false);
    }
    grid_view_->setIconSize(QSize(thumb_size_px_, thumb_size_px_));
    grid_view_->setGridSize(QSize(thumb_size_px_ + 24, thumb_size_px_ + 44));
    emit thumbnail_size_changed(thumb_size_px_);
    update_status_bar();
}

std::vector<GalleryItem> ExtractGalleryPanel::selected_items() const {
    return selection_.selected_items(visible_items_);
}

void ExtractGalleryPanel::apply_delete_response_json(const std::string& json_text) {
    json_util::JsonValue parsed;
    if (!json_util::json_parse(json_text, parsed)) return;
    const DeleteSummary summary = parse_delete_response(parsed);
    if (!summary.moved.empty()) {
        std::set<std::string> moved_set(summary.moved.begin(), summary.moved.end());
        all_items_.erase(
            std::remove_if(all_items_.begin(), all_items_.end(),
                           [&](const GalleryItem& item) { return moved_set.count(item.path) > 0; }),
            all_items_.end());
        selection_.clear();
        rebuild_view();
    }
    emit status_message(QString::fromStdString(summary.message));
    if (summary.partial_failure) {
        QString detail = QString::fromStdString(summary.message) + "\n\nSkipped files:";
        for (const auto& [path, reason] : summary.skipped) {
            detail += "\n• " + QString::fromStdString(path) + " (" + QString::fromStdString(reason) + ")";
        }
        QMessageBox::warning(this, "Partial Deletion Failure", detail);
    }
}

bool ExtractGalleryPanel::eventFilter(QObject* watched, QEvent* event) {
    if (watched == grid_view_->viewport()) {
        if (event->type() == QEvent::Wheel) {
            auto* we = static_cast<QWheelEvent*>(event);
            if (we->modifiers() & Qt::ControlModifier) {
                const int step = we->angleDelta().y() > 0 ? 16 : -16;
                set_thumbnail_size(thumb_size_px_ + step);
                return true;
            }
        } else if (event->type() == QEvent::MouseButtonPress) {
            auto* me = static_cast<QMouseEvent*>(event);
            if (me->button() == Qt::LeftButton) {
                QListWidgetItem* hit = grid_view_->itemAt(me->pos());
                if (hit) {
                    const int row = grid_view_->row(hit);
                    if (row >= 0) {
                        selection_.apply_click(
                            visible_items_,
                            static_cast<size_t>(row),
                            (me->modifiers() & Qt::ControlModifier) != 0,
                            (me->modifiers() & Qt::ShiftModifier) != 0);
                        sync_list_selection_from_state();
                        return true;
                    }
                } else {
                    dragging_marquee_ = true;
                    rubber_origin_ = me->pos();
                    rubber_band_->setGeometry(QRect(rubber_origin_, QSize()));
                    rubber_band_->show();
                    return true;
                }
            }
        } else if (event->type() == QEvent::MouseMove && dragging_marquee_) {
            auto* me = static_cast<QMouseEvent*>(event);
            const QRect rect = QRect(rubber_origin_, me->pos()).normalized();
            rubber_band_->setGeometry(rect);
            std::vector<size_t> hits;
            for (int i = 0; i < grid_view_->count(); ++i) {
                if (rect.intersects(grid_view_->visualItemRect(grid_view_->item(i)))) {
                    hits.push_back(static_cast<size_t>(i));
                }
            }
            selection_.apply_marquee(visible_items_, hits, (me->modifiers() & Qt::ControlModifier) != 0);
            sync_list_selection_from_state();
            return true;
        } else if (event->type() == QEvent::MouseButtonRelease && dragging_marquee_) {
            dragging_marquee_ = false;
            rubber_band_->hide();
            return true;
        }
    }
    return QWidget::eventFilter(watched, event);
}

void ExtractGalleryPanel::keyPressEvent(QKeyEvent* event) {
    const bool ctrl = (event->modifiers() & Qt::ControlModifier) != 0;
    const bool shift = (event->modifiers() & Qt::ShiftModifier) != 0;
    if (event->key() == Qt::Key_F2) {
        on_rename_selected();
        return;
    }
    if (ctrl && shift && event->key() == Qt::Key_C) {
        on_copy_to_folder();
        return;
    }
    if (ctrl && event->key() == Qt::Key_E) {
        on_export_paths_list();
        return;
    }
    if (ctrl && event->key() == Qt::Key_A) {
        selection_.select_all(visible_items_);
        sync_list_selection_from_state();
        return;
    }
    if (ctrl && event->key() == Qt::Key_D) {
        selection_.clear();
        sync_list_selection_from_state();
        return;
    }
    if (!ctrl && !shift && event->key() == Qt::Key_C) {
        on_compare_selected();
        return;
    }
    if (event->key() == Qt::Key_Delete) {
        on_delete_selected();
        return;
    }
    if (event->key() == Qt::Key_Return || event->key() == Qt::Key_Enter || event->key() == Qt::Key_Space) {
        on_open_lightbox();
        return;
    }
    if (event->key() == Qt::Key_Right || event->key() == Qt::Key_Down) {
        selection_.move_focus(visible_items_, 1, shift);
        sync_list_selection_from_state();
        return;
    }
    if (event->key() == Qt::Key_Left || event->key() == Qt::Key_Up) {
        selection_.move_focus(visible_items_, -1, shift);
        sync_list_selection_from_state();
        return;
    }
    QWidget::keyPressEvent(event);
}

void ExtractGalleryPanel::rebuild_view() {
    const auto field = static_cast<GallerySortField>(sort_combo_->currentData().toInt());
    visible_items_ = filter_and_sort_gallery(
        all_items_, search_edit_->text().toStdString(), field, sort_ascending_);

    grid_view_->clear();
    for (const auto& item : visible_items_) {
        QString label = QString::fromStdString(item.name);
        if (item.t_ms.has_value()) {
            label += "\n" + QString::fromStdString(format_time_ms(*item.t_ms));
        }
        auto* lw = new QListWidgetItem(QIcon(QString::fromStdString(item.path)), label, grid_view_);
        lw->setData(Qt::UserRole, QString::fromStdString(item.id));
        lw->setToolTip(QString::fromStdString(item.path));
    }
    sync_list_selection_from_state();
}

void ExtractGalleryPanel::sync_list_selection_from_state() {
    grid_view_->blockSignals(true);
    for (int i = 0; i < grid_view_->count(); ++i) {
        auto* lw = grid_view_->item(i);
        const std::string id = lw->data(Qt::UserRole).toString().toStdString();
        lw->setSelected(selection_.selected_ids.count(id) > 0);
        if (id == selection_.focused_id) {
            grid_view_->setCurrentRow(i);
        }
    }
    grid_view_->blockSignals(false);
    update_status_bar();
}

void ExtractGalleryPanel::update_status_bar() {
    status_label_->setText(
        QString("Showing %1 of %2 · Selected: %3 · Thumb: %4 px")
            .arg(visible_items_.size())
            .arg(all_items_.size())
            .arg(selection_.selected_ids.size())
            .arg(thumb_size_px_));
}

void ExtractGalleryPanel::on_context_menu(const QPoint& pos) {
    if (auto* hit = grid_view_->itemAt(pos)) {
        const int row = grid_view_->row(hit);
        if (row >= 0 && static_cast<size_t>(row) < visible_items_.size()) {
            if (!selection_.selected_ids.count(visible_items_[static_cast<size_t>(row)].id)) {
                selection_.apply_click(visible_items_, static_cast<size_t>(row), false, false);
                sync_list_selection_from_state();
            }
        }
    }
    const auto sel = selected_items();
    if (sel.empty()) return;

    QMenu menu(this);
    auto* act_jump = menu.addAction("Jump to Source Time");
    act_jump->setEnabled(sel.size() == 1 && sel.front().t_ms.has_value());
    auto* act_reload = menu.addAction("Reload Extraction Params");
    act_reload->setEnabled(!run_id_.empty());
    auto* act_full = menu.addAction("View Full Size (Lightbox)");
    menu.addSeparator();
    auto* act_rename = menu.addAction("Rename (F2)");
    act_rename->setEnabled(sel.size() == 1);
    auto* act_copy_dir = menu.addAction("Copy to Folder (Ctrl+Shift+C)");
    auto* act_copy_path = menu.addAction(sel.size() == 1 ? "Copy Path" : "Copy Paths");
    auto* act_export_list = menu.addAction("Export Selected Paths (.txt / .csv)… (Ctrl+E)");
    menu.addSeparator();
    auto* act_compare = menu.addAction("Compare Selected (C)");
    act_compare->setEnabled(sel.size() >= 2);
    auto* act_stitch = menu.addAction("Send to Stitcher");
    auto* act_delete = menu.addAction("Delete to Trash…");

    QAction* chosen = menu.exec(grid_view_->viewport()->mapToGlobal(pos));
    if (chosen == act_jump && sel.front().t_ms.has_value()) {
        emit jump_to_source_time_requested(*sel.front().t_ms);
    } else if (chosen == act_reload) {
        emit reload_extraction_params_requested(QString::fromStdString(run_id_));
    } else if (chosen == act_full) {
        on_open_lightbox();
    } else if (chosen == act_rename) {
        on_rename_selected();
    } else if (chosen == act_copy_dir) {
        on_copy_to_folder();
    } else if (chosen == act_copy_path) {
        on_copy_paths();
    } else if (chosen == act_export_list) {
        on_export_paths_list();
    } else if (chosen == act_compare) {
        on_compare_selected();
    } else if (chosen == act_stitch) {
        on_send_to_stitch();
    } else if (chosen == act_delete) {
        on_delete_selected();
    }
}

void ExtractGalleryPanel::open_lightbox_at(size_t start_idx) {
    if (visible_items_.empty() || start_idx >= visible_items_.size()) return;
    const auto& chosen = visible_items_[start_idx];
    const std::string ext = chosen.extension();
    if (chosen.kind == "video" || ext == "mp4" || ext == "mkv" || ext == "webm" || ext == "mov") {
        emit open_video_requested(QString::fromStdString(chosen.path));
        return;
    }
    if (!lightbox_) {
        lightbox_ = new LightboxDialog(this);
        connect(lightbox_, &LightboxDialog::jump_to_source_time_requested,
                this, &ExtractGalleryPanel::jump_to_source_time_requested);
        connect(lightbox_, &LightboxDialog::delete_item_requested, this, [this](const QString& path) {
            const json_util::JsonValue payload = build_delete_payload({path.toStdString()});
            emit delete_paths_requested(QString::fromStdString(json_util::json_stringify(payload)));
        });
    }
    lightbox_->open_items(visible_items_, start_idx);
    lightbox_->show();
    lightbox_->raise();
}

void ExtractGalleryPanel::on_open_lightbox() {
    if (visible_items_.empty()) return;
    size_t start_idx = 0;
    for (size_t i = 0; i < visible_items_.size(); ++i) {
        if (visible_items_[i].id == selection_.focused_id || selection_.selected_ids.count(visible_items_[i].id)) {
            start_idx = i;
            break;
        }
    }
    open_lightbox_at(start_idx);
}

void ExtractGalleryPanel::on_rename_selected() {
    const auto sel = selected_items();
    if (sel.size() != 1) return;
    bool ok = false;
    const QString next = QInputDialog::getText(
        this, "Rename Frame", "New filename:", QLineEdit::Normal,
        QString::fromStdString(sel.front().name), &ok);
    if (!ok) return;

    const RenameResult res = rename_frame_file(sel.front().path, next.toStdString());
    if (!res.ok) {
        QMessageBox::warning(this, "Rename Failed", QString::fromStdString(res.error));
        return;
    }
    for (auto& item : all_items_) {
        if (item.path == sel.front().path) {
            item.path = res.new_path;
            item.name = next.trimmed().toStdString();
            break;
        }
    }
    rebuild_view();
    emit status_message("Renamed to " + next.trimmed());
}

void ExtractGalleryPanel::on_copy_to_folder() {
    const auto sel = selected_items();
    if (sel.empty()) return;
    const QString dest = QFileDialog::getExistingDirectory(this, "Copy Selected Frames to Folder");
    if (dest.isEmpty()) return;

    std::vector<std::string> paths;
    paths.reserve(sel.size());
    for (const auto& item : sel) paths.push_back(item.path);

    const CopyToFolderResult res = copy_frames_to_folder(paths, dest.toStdString());
    if (!res.error.empty()) {
        QMessageBox::warning(this, "Copy to Folder Refused", QString::fromStdString(res.error));
        return;
    }
    const QString msg = QString("Copied %1 file(s) to %2%3")
                            .arg(res.copied_paths.size())
                            .arg(dest)
                            .arg(res.failed.empty() ? QString() : QString(" (%1 failed)").arg(res.failed.size()));
    emit status_message(msg);
}

void ExtractGalleryPanel::on_copy_paths() {
    const auto sel = selected_items();
    if (sel.empty() || !QApplication::clipboard()) return;
    QStringList lines;
    for (const auto& item : sel) lines << QString::fromStdString(item.path);
    QApplication::clipboard()->setText(lines.join("\n"));
    emit status_message(QString("Copied %1 path(s) to clipboard.").arg(sel.size()));
}

void ExtractGalleryPanel::on_export_paths_list() {
    const auto sel = selected_items();
    const auto& targets = sel.empty() ? visible_items_ : sel;
    if (targets.empty()) return;

    QString filter;
    const QString out = QFileDialog::getSaveFileName(
        this, "Export Frame Paths", "frames.txt",
        "Text List (*.txt);;CSV Table (*.csv)", &filter);
    if (out.isEmpty()) return;

    const bool as_csv = out.endsWith(".csv", Qt::CaseInsensitive) || filter.contains("CSV", Qt::CaseInsensitive);
    std::string err;
    if (!export_paths_list(targets, out.toStdString(), as_csv, &err)) {
        QMessageBox::warning(this, "Export Failed", QString::fromStdString(err));
        return;
    }
    emit status_message(QString("Exported %1 path(s) to %2").arg(targets.size()).arg(out));
}

void ExtractGalleryPanel::on_delete_selected() {
    const auto sel = selected_items();
    if (sel.empty()) return;
    const auto reply = QMessageBox::question(
        this, "Move to Trash",
        QString("Move %1 selected file(s) to extract/_trash?").arg(sel.size()),
        QMessageBox::Yes | QMessageBox::No, QMessageBox::No);
    if (reply != QMessageBox::Yes) return;

    std::vector<std::string> paths;
    paths.reserve(sel.size());
    for (const auto& item : sel) paths.push_back(item.path);
    const json_util::JsonValue payload = build_delete_payload(paths);
    emit delete_paths_requested(QString::fromStdString(json_util::json_stringify(payload)));
}

void ExtractGalleryPanel::select_indices(const std::vector<size_t>& indices) {
    selection_.clear();
    for (size_t idx : indices) {
        if (idx < visible_items_.size()) {
            selection_.selected_ids.insert(visible_items_[idx].id);
            selection_.focused_id = visible_items_[idx].id;
            selection_.anchor_id = visible_items_[idx].id;
        }
    }
    sync_list_selection_from_state();
}

void ExtractGalleryPanel::trigger_compare_selected() {
    on_compare_selected();
}

void ExtractGalleryPanel::on_compare_selected() {
    const auto sel = selected_items();
    if (sel.size() < 2) {
        emit status_message("Select at least 2 frames to compare in Inspect (C).");
        return;
    }
    emit compare_selected_requested(QString::fromStdString(sel[0].path),
                                    QString::fromStdString(sel[1].path));
}

void ExtractGalleryPanel::on_send_to_stitch() {
    const auto sel = selected_items();
    const auto& targets = sel.empty() ? visible_items_ : sel;
    if (targets.empty()) return;
    const std::string param = build_stitch_inputs_param(run_id_, targets);
    if (!param.empty()) {
        emit send_to_stitch_requested(QString::fromStdString(param));
    }
}

}  // namespace rp::dashboard::extract
