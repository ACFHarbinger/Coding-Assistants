#include "workspace_screen.hpp"

#include <QCheckBox>
#include <QFileDialog>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPushButton>
#include <QScrollArea>
#include <QTableWidget>
#include <QVBoxLayout>

#include <cmath>

namespace rp::desk::stitch {

MatchGraphWidget::MatchGraphWidget(QWidget* parent) : QWidget(parent) {
    setMinimumSize(240, 212);
    setCursor(Qt::PointingHandCursor);
}

void MatchGraphWidget::set_layout_data(const MatchGraphLayout& layout) {
    layout_ = layout;
    setMinimumSize(static_cast<int>(std::ceil(layout_.width)),
                   static_cast<int>(std::ceil(layout_.height)));
    resize(minimumSize());
    update();
}

QSize MatchGraphWidget::sizeHint() const {
    return QSize(static_cast<int>(std::ceil(layout_.width)),
                 static_cast<int>(std::ceil(layout_.height)));
}

void MatchGraphWidget::paintEvent(QPaintEvent* /*event*/) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing, true);
    p.fillRect(rect(), palette().window());

    const QColor panel_bg = palette().window().color();
    const QColor col_ok(46, 160, 67);
    const QColor col_warn(210, 153, 34);
    const QColor col_muted(130, 130, 140);
    const QColor col_danger(218, 54, 51);
    const QColor col_text = palette().windowText().color();

    // Draw edges first
    for (const auto& e : layout_.edges) {
        const QColor colour = e.disabled ? col_muted : (e.weak ? col_warn : col_ok);
        QPen pen(colour, e.weak ? 2.5 : 1.8);
        if (e.disabled || !e.valid) pen.setStyle(Qt::DashLine);
        p.setOpacity(e.disabled ? 0.5 : 0.95);
        p.setPen(pen);
        p.setBrush(Qt::NoBrush);

        QPainterPath path;
        path.moveTo(e.x1, e.y1);
        path.quadTo(e.ctrl_x, e.ctrl_y, e.x2, e.y2);
        p.drawPath(path);

        // Label with crisp background halo so overlapping arcs remain legible
        p.setOpacity(1.0);
        const QString lbl = QString::fromStdString(e.label);
        const QFontMetrics fm(p.font());
        const QRect text_rect = fm.boundingRect(lbl);
        const QPointF center(e.ctrl_x, e.label_y);
        const QRectF halo(center.x() - text_rect.width() * 0.5 - 4.0,
                          center.y() - text_rect.height() + 1.0,
                          text_rect.width() + 8.0,
                          text_rect.height() + 2.0);
        p.fillRect(halo, panel_bg);
        p.setPen(colour);
        p.drawText(halo, Qt::AlignCenter, lbl);
    }

    // Draw nodes
    p.setOpacity(1.0);
    for (const auto& n : layout_.nodes) {
        p.setBrush(palette().base());
        p.setPen(QPen(n.enabled ? col_text : col_danger, 2.0));
        p.drawEllipse(QPointF(n.cx, n.cy), n.radius, n.radius);

        p.setPen(col_text);
        p.drawText(QRectF(n.cx - n.radius, n.cy - n.radius, n.radius * 2.0, n.radius * 2.0),
                   Qt::AlignCenter, QString::number(n.index));
        p.setPen(col_muted);
        p.drawText(QRectF(n.cx - 56.0, n.cy + n.radius + 4.0, 112.0, 20.0),
                   Qt::AlignHCenter | Qt::AlignTop, QString::fromStdString(n.label));
    }
}

void MatchGraphWidget::mousePressEvent(QMouseEvent* event) {
    const QPointF pt = event->position();
    double best_dist = 24.0;
    std::string hit_key;
    for (const auto& e : layout_.edges) {
        const double dx = pt.x() - e.ctrl_x;
        const double dy = pt.y() - e.apex_y;
        const double dist = std::hypot(dx, dy);
        if (dist < best_dist) {
            best_dist = dist;
            hit_key = e.key;
        }
    }
    if (!hit_key.empty()) {
        emit edge_toggled(QString::fromStdString(hit_key));
    }
    QWidget::mousePressEvent(event);
}

StitchWorkspaceWidget::StitchWorkspaceWidget(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);

    // --- Load bar ---
    auto* load_row = new QHBoxLayout();
    path_edit_ = new QLineEdit(this);
    path_edit_->setPlaceholderText("/path/to/name_stitch1.png");
    auto* browse_btn = new QPushButton("Browse…", this);
    auto* load_btn = new QPushButton("Load", this);
    load_row->addWidget(path_edit_, 1);
    load_row->addWidget(browse_btn);
    load_row->addWidget(load_btn);
    root->addLayout(load_row);

    summary_label_ = new QLabel("Load an ASP stitched panorama to inspect its match graph and poses.", this);
    summary_label_->setWordWrap(true);
    root->addWidget(summary_label_);

    // --- Match graph in scrollable viewport ---
    auto* graph_box = new QGroupBox("Match Graph (click an edge apex to disable/enable)", this);
    auto* graph_layout = new QVBoxLayout(graph_box);
    graph_scroll_ = new QScrollArea(graph_box);
    graph_scroll_->setWidgetResizable(false);
    graph_widget_ = new MatchGraphWidget(graph_scroll_);
    graph_scroll_->setWidget(graph_widget_);
    graph_layout->addWidget(graph_scroll_);
    root->addWidget(graph_box, 1);

    // --- Per-frame adjustments table ---
    auto* tbl_box = new QGroupBox("Per-Frame Pose Adjustments", this);
    auto* tbl_layout = new QVBoxLayout(tbl_box);
    frames_table_ = new QTableWidget(0, 7, tbl_box);
    frames_table_->setHorizontalHeaderLabels(
        {"#", "Frame", "Enabled", "Base (tx, ty, s)", "dtx (px)", "dty (px)", "dscale"});
    frames_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    frames_table_->horizontalHeader()->setStretchLastSection(true);
    tbl_layout->addWidget(frames_table_);
    root->addWidget(tbl_box, 1);

    validation_label_ = new QLabel(this);
    validation_label_->setStyleSheet("color: #d9534f;");
    validation_label_->setWordWrap(true);
    validation_label_->hide();
    root->addWidget(validation_label_);

    // --- Actions & Before/After ---
    auto* act_row = new QHBoxLayout();
    auto* reset_btn = new QPushButton("Reset Edits", this);
    rerun_btn_ = new QPushButton("Save Adjustments & Re-run", this);
    rerun_btn_->setEnabled(false);
    ab_btn_ = new QPushButton("Inspect A/B", this);
    ab_btn_->setEnabled(false);
    act_row->addWidget(reset_btn);
    act_row->addWidget(rerun_btn_);
    act_row->addWidget(ab_btn_);
    root->addLayout(act_row);

    result_label_ = new QLabel(this);
    result_label_->setWordWrap(true);
    root->addWidget(result_label_);

    connect(browse_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_browse_output);
    connect(load_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_load_clicked);
    connect(graph_widget_, &MatchGraphWidget::edge_toggled, this, &StitchWorkspaceWidget::on_edge_toggled);
    connect(frames_table_, &QTableWidget::cellChanged, this, &StitchWorkspaceWidget::on_table_cell_changed);
    connect(reset_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_reset_all);
    connect(rerun_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_save_and_rerun);
    connect(ab_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_open_ab);
}

void StitchWorkspaceWidget::set_path_draft(const QString& path) {
    path_edit_->setText(path);
}

void StitchWorkspaceWidget::apply_workspace_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::desk::extract::json_parse(json_text, parsed)) return;
    data_ = WorkspaceData::from_json(parsed);
    edits_.clear();
    disabled_edges_.clear();
    saved_.reset();
    rerun_.reset();
    path_edit_->setText(QString::fromStdString(data_.output_path));

    if (data_.summary.present) {
        summary_label_->setText(
            QString("%1/%2 valid edges · %3 inliers · %4 outliers · mean residual %5 px")
                .arg(data_.summary.valid_edges)
                .arg(data_.summary.total_edges)
                .arg(data_.summary.inlier_edges)
                .arg(data_.summary.outlier_edges)
                .arg(data_.summary.mean_residual_px, 0, 'f', 3));
    } else {
        summary_label_->setText(QString("Loaded %1 (%2 frames)")
                                    .arg(QString::fromStdString(data_.output_path))
                                    .arg(data_.frames.size()));
    }

    rebuild_graph();
    rebuild_table();
    update_validation_ui();
}

void StitchWorkspaceWidget::apply_saved_adjustments_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::desk::extract::json_parse(json_text, parsed)) return;
    saved_ = SavedAdjustmentsResult::from_json(parsed);
    if (!saved_->adjustments_path.empty()) {
        const JsonValue body = build_rerun_payload(saved_->adjustments_path);
        emit rerun_requested(QString::fromStdString(rp::desk::extract::json_stringify(body)));
    }
}

void StitchWorkspaceWidget::apply_rerun_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::desk::extract::json_parse(json_text, parsed)) return;
    rerun_ = RerunResult::from_json(parsed);
    result_label_->setText(
        QString("Re-run complete: %1 (%2x%3, %4/%5 frames enabled)")
            .arg(QString::fromStdString(rerun_->output_path))
            .arg(rerun_->width)
            .arg(rerun_->height)
            .arg(rerun_->enabled_frames)
            .arg(rerun_->total_frames));
    const std::string ab = inspect_ab_target(data_.output_path, rerun_->output_path);
    ab_btn_->setEnabled(!ab.empty());
}

EditValidationResult StitchWorkspaceWidget::current_validation() const {
    return validate_frame_edits(data_.frames, edits_);
}

void StitchWorkspaceWidget::on_browse_output() {
    const QString chosen = QFileDialog::getOpenFileName(
        this, "Select Stitched Panorama or Sidecar", path_edit_->text(),
        "Stitch Outputs (*.png *.json);;All Files (*)");
    if (!chosen.isEmpty()) {
        path_edit_->setText(chosen);
        emit load_workspace_requested(chosen);
    }
}

void StitchWorkspaceWidget::on_load_clicked() {
    const QString target = path_edit_->text().trimmed();
    if (!target.isEmpty()) emit load_workspace_requested(target);
}

void StitchWorkspaceWidget::on_edge_toggled(const QString& key) {
    const std::string k = key.toStdString();
    if (disabled_edges_.count(k)) disabled_edges_.erase(k);
    else disabled_edges_.insert(k);
    rebuild_graph();
    update_validation_ui();
}

void StitchWorkspaceWidget::on_table_cell_changed(int row, int column) {
    if (syncing_table_ || row < 0 || static_cast<size_t>(row) >= data_.frames.size()) return;
    const int idx = data_.frames[static_cast<size_t>(row)].index;
    auto* item = frames_table_->item(row, column);
    if (!item) return;

    if (column == 2) {
        edits_[idx].enabled = (item->checkState() == Qt::Checked);
        rebuild_graph();
    } else if (column == 4) {
        edits_[idx].dtx = item->text().toStdString();
    } else if (column == 5) {
        edits_[idx].dty = item->text().toStdString();
    } else if (column == 6) {
        edits_[idx].dscale = item->text().toStdString();
    }
    update_validation_ui();
}

void StitchWorkspaceWidget::on_reset_all() {
    edits_.clear();
    disabled_edges_.clear();
    rebuild_graph();
    rebuild_table();
    update_validation_ui();
}

void StitchWorkspaceWidget::on_save_and_rerun() {
    if (data_.output_path.empty() || !current_validation().ok()) return;
    const JsonValue body = build_adjustments_payload(data_, edits_, disabled_edges_);
    emit save_adjustments_requested(QString::fromStdString(rp::desk::extract::json_stringify(body)));
}

void StitchWorkspaceWidget::on_open_ab() {
    if (!rerun_.has_value()) return;
    const std::string ab = inspect_ab_target(data_.output_path, rerun_->output_path);
    if (!ab.empty()) emit inspect_ab_requested(QString::fromStdString(ab));
}

void StitchWorkspaceWidget::rebuild_graph() {
    graph_widget_->set_layout_data(compute_match_graph_layout(data_, edits_, disabled_edges_));
}

void StitchWorkspaceWidget::rebuild_table() {
    syncing_table_ = true;
    frames_table_->setRowCount(static_cast<int>(data_.frames.size()));
    for (size_t i = 0; i < data_.frames.size(); ++i) {
        const auto& f = data_.frames[i];
        const int r = static_cast<int>(i);

        auto* idx_item = new QTableWidgetItem(QString::number(f.index));
        idx_item->setFlags(idx_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 0, idx_item);

        auto* name_item = new QTableWidgetItem(QString::fromStdString(f.path));
        name_item->setFlags(name_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 1, name_item);

        auto* en_item = new QTableWidgetItem();
        en_item->setFlags((en_item->flags() & ~Qt::ItemIsEditable) | Qt::ItemIsUserCheckable);
        en_item->setCheckState(f.enabled ? Qt::Checked : Qt::Unchecked);
        frames_table_->setItem(r, 2, en_item);

        auto* base_item = new QTableWidgetItem(
            QString("(%1, %2, %3)")
                .arg(f.base_tx, 0, 'f', 1)
                .arg(f.base_ty, 0, 'f', 1)
                .arg(f.base_scale, 0, 'f', 3));
        base_item->setFlags(base_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 3, base_item);

        frames_table_->setItem(r, 4, new QTableWidgetItem(QString::number(f.dtx, 'f', 2)));
        frames_table_->setItem(r, 5, new QTableWidgetItem(QString::number(f.dty, 'f', 2)));
        frames_table_->setItem(r, 6, new QTableWidgetItem(QString::number(f.dscale, 'f', 4)));
    }
    syncing_table_ = false;
}

void StitchWorkspaceWidget::update_validation_ui() {
    const auto val = current_validation();
    if (val.ok()) {
        validation_label_->hide();
    } else {
        QStringList lines;
        for (const auto& e : val.errors) lines << QString::fromStdString(e);
        validation_label_->setText(lines.join("\n"));
        validation_label_->show();
    }
    rerun_btn_->setEnabled(!data_.output_path.empty() && !data_.frames.empty() && val.ok());
}

#if RP_DESK_WS_HAS_CORE_SCREEN
rp::desk::ScreenDescriptor StitchWorkspaceScreen::descriptor() const {
    return {
        "stitch-workspace",
        "Stitch Workspace",
        "Dataset & Models",
        "Inspect ASP match graph and refine per-frame poses",
    };
}

QWidget* StitchWorkspaceScreen::widget() {
    if (!widget_) widget_ = new StitchWorkspaceWidget();
    return widget_;
}

void StitchWorkspaceScreen::attach(const rp::desk::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new StitchWorkspaceWidget();
    QObject::connect(widget_, &StitchWorkspaceWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void StitchWorkspaceScreen::on_activated(const rp::desk::NavigationRequest& req) {
    if (!widget_) return;
    auto it = req.params.find("path");
    if (it != req.params.end() && !it->second.empty()) {
        const QString p = QString::fromStdString(it->second);
        widget_->set_path_draft(p);
        emit widget_->load_workspace_requested(p);
    }
}

void StitchWorkspaceScreen::on_deactivated() {}
#endif

}  // namespace rp::desk::stitch
