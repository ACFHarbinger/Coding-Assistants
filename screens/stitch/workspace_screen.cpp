#include "workspace_screen.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QMouseEvent>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPainter>
#include <QPainterPath>
#include <QPixmap>
#include <QPointer>
#include <QPushButton>
#include <QRandomGenerator>
#include <QScrollArea>
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QUrl>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <queue>

namespace rp::dashboard::stitch {

// ============================================================================
// MatchGraphWidget
// ============================================================================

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

// ============================================================================
// HitlOverlayWidget (Hybrid HITL interactive overlap & drag-nudge canvas)
// ============================================================================

HitlOverlayWidget::HitlOverlayWidget(QWidget* parent) : QWidget(parent) {
    setMinimumSize(460, 300);
    setCursor(Qt::OpenHandCursor);
}

void HitlOverlayWidget::set_pair(const QImage& ref_img, double ref_tx, double ref_ty, double ref_scale,
                                 const QImage& tgt_img, double tgt_tx, double tgt_ty, double tgt_scale) {
    ref_img_ = ref_img;
    ref_tx_ = ref_tx;
    ref_ty_ = ref_ty;
    ref_scale_ = std::max(0.05, ref_scale);
    tgt_img_ = tgt_img;
    tgt_tx_ = tgt_tx;
    tgt_ty_ = tgt_ty;
    tgt_scale_ = std::max(0.05, tgt_scale);
    update();
}

void HitlOverlayWidget::set_blend_mode(BlendMode mode) {
    blend_ = mode;
    update();
}

void HitlOverlayWidget::set_alpha(double alpha) {
    alpha_ = std::clamp(alpha, 0.05, 0.95);
    update();
}

void HitlOverlayWidget::paintEvent(QPaintEvent* /*event*/) {
    QPainter p(this);
    p.setRenderHint(QPainter::SmoothPixmapTransform, true);
    p.fillRect(rect(), QColor(20, 18, 26));

    if (ref_img_.isNull() && tgt_img_.isNull()) {
        p.setPen(QColor(170, 165, 180));
        p.drawText(rect(), Qt::AlignCenter,
                   "Load an ASP stitch workspace to interactively inspect and nudge overlapping frames.");
        return;
    }

    const double rx0 = ref_tx_;
    const double ry0 = ref_ty_;
    const double rw = ref_img_.isNull() ? 0.0 : ref_img_.width() * ref_scale_;
    const double rh = ref_img_.isNull() ? 0.0 : ref_img_.height() * ref_scale_;

    const double tx0 = tgt_tx_;
    const double ty0 = tgt_ty_;
    const double tw = tgt_img_.isNull() ? 0.0 : tgt_img_.width() * tgt_scale_;
    const double th = tgt_img_.isNull() ? 0.0 : tgt_img_.height() * tgt_scale_;

    const double min_x = std::min(rx0, tx0);
    const double min_y = std::min(ry0, ty0);
    const double max_x = std::max(rx0 + rw, tx0 + tw);
    const double max_y = std::max(ry0 + rh, ty0 + th);
    const double span_w = std::max(1.0, max_x - min_x);
    const double span_h = std::max(1.0, max_y - min_y);

    const double pad = 16.0;
    const double avail_w = std::max(1.0, width() - pad * 2.0);
    const double avail_h = std::max(1.0, height() - pad * 2.0);
    const double fit = std::min(avail_w / span_w, avail_h / span_h);
    last_scale_fit_ = std::max(0.01, fit);

    const double ox = (width() - span_w * fit) * 0.5 - min_x * fit;
    const double oy = (height() - span_h * fit) * 0.5 - min_y * fit;

    const QRectF ref_rect(ox + rx0 * fit, oy + ry0 * fit, rw * fit, rh * fit);
    const QRectF tgt_rect(ox + tx0 * fit, oy + ty0 * fit, tw * fit, th * fit);

    if (!ref_img_.isNull()) {
        p.setOpacity(1.0);
        p.drawImage(ref_rect, ref_img_);
        p.setPen(QPen(QColor(88, 166, 255), 1.5, Qt::DashLine));
        p.setBrush(Qt::NoBrush);
        p.drawRect(ref_rect);
    }

    if (!tgt_img_.isNull()) {
        if (blend_ == BlendMode::Difference) {
            p.setCompositionMode(QPainter::CompositionMode_Difference);
            p.setOpacity(1.0);
            p.drawImage(tgt_rect, tgt_img_);
            p.setCompositionMode(QPainter::CompositionMode_SourceOver);
        } else if (blend_ == BlendMode::Checkerboard) {
            p.save();
            QPainterPath clip;
            const int cell = 32;
            for (int y = static_cast<int>(tgt_rect.top()); y < static_cast<int>(tgt_rect.bottom()); y += cell) {
                for (int x = static_cast<int>(tgt_rect.left()); x < static_cast<int>(tgt_rect.right()); x += cell) {
                    if ((((x - static_cast<int>(tgt_rect.left())) / cell) +
                         ((y - static_cast<int>(tgt_rect.top())) / cell)) % 2 == 0) {
                        clip.addRect(x, y, cell, cell);
                    }
                }
            }
            p.setClipPath(clip);
            p.setOpacity(1.0);
            p.drawImage(tgt_rect, tgt_img_);
            p.restore();
        } else {
            p.setOpacity(alpha_);
            p.drawImage(tgt_rect, tgt_img_);
        }
        p.setOpacity(1.0);
        p.setPen(QPen(QColor(245, 158, 11), 2.0));
        p.setBrush(Qt::NoBrush);
        p.drawRect(tgt_rect);
    }

    p.setOpacity(1.0);
    p.setPen(QColor(220, 220, 230));
    p.drawText(QRectF(10, 6, width() - 20, 22), Qt::AlignLeft | Qt::AlignVCenter,
               "Drag orange target frame to nudge dtx/dty · Blue dashed = Reference · Orange = Target");
}

void HitlOverlayWidget::mousePressEvent(QMouseEvent* event) {
    if (event->button() == Qt::LeftButton && !tgt_img_.isNull()) {
        dragging_ = true;
        last_pos_ = event->position();
        setCursor(Qt::ClosedHandCursor);
    }
    QWidget::mousePressEvent(event);
}

void HitlOverlayWidget::mouseMoveEvent(QMouseEvent* event) {
    if (dragging_) {
        const QPointF delta = event->position() - last_pos_;
        last_pos_ = event->position();
        const double dx_px = delta.x() / last_scale_fit_;
        const double dy_px = delta.y() / last_scale_fit_;
        if (std::abs(dx_px) > 0.05 || std::abs(dy_px) > 0.05) {
            emit nudged_delta(dx_px, dy_px);
        }
    }
    QWidget::mouseMoveEvent(event);
}

void HitlOverlayWidget::mouseReleaseEvent(QMouseEvent* event) {
    if (dragging_) {
        dragging_ = false;
        setCursor(Qt::OpenHandCursor);
    }
    QWidget::mouseReleaseEvent(event);
}

// ============================================================================
// ClusterPreviewWidget (Animation Clusters overlap & motion cluster boxes)
// ============================================================================

ClusterPreviewWidget::ClusterPreviewWidget(QWidget* parent) : QWidget(parent) {
    setMinimumSize(420, 260);
}

void ClusterPreviewWidget::set_cluster_view(const QImage& base_img, const QImage& diff_overlay,
                                            const std::vector<MotionClusterBox>& clusters,
                                            int overlap_x, int overlap_y) {
    base_img_ = base_img;
    diff_overlay_ = diff_overlay;
    clusters_ = clusters;
    overlap_x_ = overlap_x;
    overlap_y_ = overlap_y;
    update();
}

void ClusterPreviewWidget::paintEvent(QPaintEvent* /*event*/) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing, true);
    p.fillRect(rect(), QColor(20, 18, 26));

    if (base_img_.isNull()) {
        p.setPen(QColor(170, 165, 180));
        p.drawText(rect(), Qt::AlignCenter,
                   "Select an analyzed frame pair to inspect foreground motion / animation clusters.");
        return;
    }

    const double pad = 12.0;
    const double fit = std::min((width() - pad * 2.0) / std::max(1, base_img_.width()),
                                (height() - pad * 2.0) / std::max(1, base_img_.height()));
    const double dw = base_img_.width() * fit;
    const double dh = base_img_.height() * fit;
    const double ox = (width() - dw) * 0.5;
    const double oy = (height() - dh) * 0.5;

    p.drawImage(QRectF(ox, oy, dw, dh), base_img_);

    if (!diff_overlay_.isNull()) {
        p.setOpacity(0.55);
        p.drawImage(QRectF(ox + overlap_x_ * fit, oy + overlap_y_ * fit,
                           diff_overlay_.width() * fit, diff_overlay_.height() * fit),
                    diff_overlay_);
        p.setOpacity(1.0);
    }

    p.setPen(QPen(QColor(244, 63, 94), 2.0));
    p.setBrush(QColor(244, 63, 94, 42));
    for (size_t i = 0; i < clusters_.size(); ++i) {
        const auto& c = clusters_[i];
        const QRectF r(ox + (overlap_x_ + c.x) * fit,
                       oy + (overlap_y_ + c.y) * fit,
                       c.w * fit, c.h * fit);
        p.drawRect(r);
        p.drawText(r.topLeft() + QPointF(3, 13),
                   QString("C%1 (%2×%3)").arg(i + 1).arg(c.w).arg(c.h));
    }
}

// ============================================================================
// StitchWorkspaceWidget
// ============================================================================

StitchWorkspaceWidget::StitchWorkspaceWidget(QWidget* parent) : QWidget(parent) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);
    root->setSpacing(6);

    // --- Shared top Load bar ---
    auto* load_row = new QHBoxLayout();
    path_edit_ = new QLineEdit(this);
    path_edit_->setPlaceholderText("/path/to/name_stitch1.png (ASP panorama or sidecar .json)");
    auto* browse_btn = new QPushButton("Browse…", this);
    auto* load_btn = new QPushButton("Load", this);
    load_row->addWidget(path_edit_, 1);
    load_row->addWidget(browse_btn);
    load_row->addWidget(load_btn);
    root->addLayout(load_row);

    summary_label_ = new QLabel(
        "Load an ASP stitched panorama to inspect Match Graph, Adjustments, Hybrid HITL, Animation Clusters, and Blind A/B.",
        this);
    summary_label_->setWordWrap(true);
    root->addWidget(summary_label_);

    // --- 5 ASP Feature Tabs ---
    tabs_ = new QTabWidget(this);
    build_match_graph_tab();
    build_adjustments_tab();
    build_hitl_tab();
    build_clusters_tab();
    build_blind_ab_tab();
    root->addWidget(tabs_, 1);

    status_label_ = new QLabel(this);
    status_label_->setWordWrap(true);
    root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->insertWidget(0, status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { load_workspace(path_edit_->text()); });

    connect(browse_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_browse_output);
    connect(load_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_load_clicked);
}

void StitchWorkspaceWidget::build_match_graph_tab() {
    auto* page = new QWidget(tabs_);
    auto* layout = new QVBoxLayout(page);

    auto* graph_box = new QGroupBox("Pairwise Match Graph (click an edge apex to disable/enable)", page);
    auto* graph_layout = new QVBoxLayout(graph_box);
    graph_scroll_ = new QScrollArea(graph_box);
    graph_scroll_->setWidgetResizable(false);
    graph_scroll_->setMinimumHeight(230);
    graph_widget_ = new MatchGraphWidget(graph_scroll_);
    graph_scroll_->setWidget(graph_widget_);
    graph_layout->addWidget(graph_scroll_);
    layout->addWidget(graph_box, 3);

    auto* edge_box = new QGroupBox("Edge Diagnostics (inliers / outliers / residuals)", page);
    auto* edge_layout = new QVBoxLayout(edge_box);
    edges_table_ = new QTableWidget(0, 8, edge_box);
    edges_table_->setHorizontalHeaderLabels(
        {"Pair", "Span", "Source", "NCC Peak", "PSR", "Residual (px)", "Verdict", "Enabled"});
    edges_table_->verticalHeader()->setVisible(false);
    edges_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    edges_table_->horizontalHeader()->setStretchLastSection(true);
    edge_layout->addWidget(edges_table_);
    layout->addWidget(edge_box, 2);

    connect(graph_widget_, &MatchGraphWidget::edge_toggled, this, &StitchWorkspaceWidget::on_edge_toggled);
    connect(edges_table_, &QTableWidget::cellChanged, this, &StitchWorkspaceWidget::on_edge_table_changed);

    tabs_->addTab(page, "1. Match Graph");
}

void StitchWorkspaceWidget::build_adjustments_tab() {
    auto* page = new QWidget(tabs_);
    auto* layout = new QVBoxLayout(page);

    auto* splitter = new QSplitter(Qt::Vertical, page);

    auto* top_box = new QGroupBox("Per-Frame Pose Adjustments (dtx / dty / dscale / enabled / note)", splitter);
    auto* top_layout = new QVBoxLayout(top_box);
    frames_table_ = new QTableWidget(0, 8, top_box);
    frames_table_->setHorizontalHeaderLabels(
        {"#", "Frame", "Enabled", "Base (tx, ty, s)", "dtx (px)", "dty (px)", "dscale", "Note"});
    frames_table_->verticalHeader()->setVisible(false);
    frames_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    frames_table_->horizontalHeader()->setStretchLastSection(true);
    top_layout->addWidget(frames_table_, 1);

    versions_label_ = new QLabel("Adjustment versions: none", top_box);
    versions_label_->setWordWrap(true);
    top_layout->addWidget(versions_label_);

    validation_label_ = new QLabel(top_box);
    validation_label_->setStyleSheet("color: #f87171;");
    validation_label_->setWordWrap(true);
    validation_label_->hide();
    top_layout->addWidget(validation_label_);

    auto* act_row = new QHBoxLayout();
    auto* reset_btn = new QPushButton("Reset Edits", top_box);
    rerun_btn_ = new QPushButton("Save Adjustments && Re-run", top_box);
    rerun_btn_->setEnabled(false);
    load_rerun_btn_ = new QPushButton("Load Re-run Output", top_box);
    load_rerun_btn_->setEnabled(false);
    ab_btn_ = new QPushButton("Inspect A/B", top_box);
    ab_btn_->setEnabled(false);
    act_row->addWidget(reset_btn);
    act_row->addWidget(rerun_btn_);
    act_row->addWidget(load_rerun_btn_);
    act_row->addWidget(ab_btn_);
    top_layout->addLayout(act_row);

    result_label_ = new QLabel(top_box);
    result_label_->setWordWrap(true);
    top_layout->addWidget(result_label_);
    splitter->addWidget(top_box);

    auto* prev_box = new QGroupBox("Before / After Panorama Preview", splitter);
    auto* prev_row = new QHBoxLayout(prev_box);
    orig_preview_label_ = new QLabel("Original panorama", prev_box);
    orig_preview_label_->setAlignment(Qt::AlignCenter);
    orig_preview_label_->setMinimumHeight(140);
    orig_preview_label_->setStyleSheet("border: 1px solid rgba(255,255,255,0.12); background: rgba(0,0,0,0.2);");
    rerun_preview_label_ = new QLabel("Re-run panorama (not yet run)", prev_box);
    rerun_preview_label_->setAlignment(Qt::AlignCenter);
    rerun_preview_label_->setMinimumHeight(140);
    rerun_preview_label_->setStyleSheet("border: 1px solid rgba(255,255,255,0.12); background: rgba(0,0,0,0.2);");
    prev_row->addWidget(orig_preview_label_, 1);
    prev_row->addWidget(rerun_preview_label_, 1);
    splitter->addWidget(prev_box);

    splitter->setStretchFactor(0, 3);
    splitter->setStretchFactor(1, 2);
    layout->addWidget(splitter, 1);

    connect(frames_table_, &QTableWidget::cellChanged, this, &StitchWorkspaceWidget::on_table_cell_changed);
    connect(reset_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_reset_all);
    connect(rerun_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_save_and_rerun);
    connect(load_rerun_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_load_rerun_output);
    connect(ab_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_open_ab);

    tabs_->addTab(page, "2. Adjustments");
}

void StitchWorkspaceWidget::build_hitl_tab() {
    auto* page = new QWidget(tabs_);
    auto* layout = new QVBoxLayout(page);

    auto* top_row = new QHBoxLayout();
    hitl_ref_combo_ = new QComboBox(page);
    hitl_tgt_combo_ = new QComboBox(page);
    hitl_blend_combo_ = new QComboBox(page);
    hitl_blend_combo_->addItem("Onion-Skin (50%)", 0);
    hitl_blend_combo_->addItem("Difference", 1);
    hitl_blend_combo_->addItem("Checkerboard", 2);
    auto* worst_btn = new QPushButton("Jump to Worst Edge", page);

    top_row->addWidget(new QLabel("Reference:", page));
    top_row->addWidget(hitl_ref_combo_, 1);
    top_row->addWidget(new QLabel("Target (editable):", page));
    top_row->addWidget(hitl_tgt_combo_, 1);
    top_row->addWidget(new QLabel("Overlay:", page));
    top_row->addWidget(hitl_blend_combo_);
    top_row->addWidget(worst_btn);
    layout->addLayout(top_row);

    hitl_canvas_ = new HitlOverlayWidget(page);
    layout->addWidget(hitl_canvas_, 1);

    hitl_pose_label_ = new QLabel("Select a reference and target frame to inspect or drag-nudge pose.", page);
    hitl_pose_label_->setWordWrap(true);
    layout->addWidget(hitl_pose_label_);

    auto* nudge_row1 = new QHBoxLayout();
    auto* left5 = new QPushButton("← 5px", page);
    auto* left1 = new QPushButton("← 1px", page);
    auto* right1 = new QPushButton("1px →", page);
    auto* right5 = new QPushButton("5px →", page);
    auto* up5 = new QPushButton("↑ 5px", page);
    auto* up1 = new QPushButton("↑ 1px", page);
    auto* down1 = new QPushButton("1px ↓", page);
    auto* down5 = new QPushButton("5px ↓", page);
    for (auto* b : {left5, left1, right1, right5, up5, up1, down1, down5}) {
        b->setMaximumWidth(96);
        nudge_row1->addWidget(b);
    }
    nudge_row1->addStretch(1);
    layout->addLayout(nudge_row1);

    auto* nudge_row2 = new QHBoxLayout();
    auto* sc_down = new QPushButton("Scale -0.01", page);
    auto* sc_up = new QPushButton("Scale +0.01", page);
    auto* tog_en = new QPushButton("Toggle Enabled", page);
    nudge_row2->addWidget(sc_down);
    nudge_row2->addWidget(sc_up);
    nudge_row2->addWidget(tog_en);
    nudge_row2->addStretch(1);
    layout->addLayout(nudge_row2);

    auto* note_row = new QHBoxLayout();
    hitl_note_edit_ = new QLineEdit(page);
    hitl_note_edit_->setPlaceholderText("HITL alignment note for target frame…");
    auto* save_hitl_btn = new QPushButton("Apply Note && Re-run Stitch", page);
    note_row->addWidget(hitl_note_edit_, 1);
    note_row->addWidget(save_hitl_btn);
    layout->addLayout(note_row);

    connect(hitl_ref_combo_, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &StitchWorkspaceWidget::on_hitl_selection_changed);
    connect(hitl_tgt_combo_, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &StitchWorkspaceWidget::on_hitl_selection_changed);
    connect(hitl_blend_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this](int idx) {
        if (idx == 1) hitl_canvas_->set_blend_mode(HitlOverlayWidget::BlendMode::Difference);
        else if (idx == 2) hitl_canvas_->set_blend_mode(HitlOverlayWidget::BlendMode::Checkerboard);
        else hitl_canvas_->set_blend_mode(HitlOverlayWidget::BlendMode::OnionSkin);
    });
    connect(worst_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_hitl_jump_worst);
    connect(hitl_canvas_, &HitlOverlayWidget::nudged_delta, this,
            [this](double dx, double dy) { on_hitl_nudge(dx, dy, 0.0); });

    connect(left5, &QPushButton::clicked, this, [this]() { on_hitl_nudge(-5.0, 0.0, 0.0); });
    connect(left1, &QPushButton::clicked, this, [this]() { on_hitl_nudge(-1.0, 0.0, 0.0); });
    connect(right1, &QPushButton::clicked, this, [this]() { on_hitl_nudge(1.0, 0.0, 0.0); });
    connect(right5, &QPushButton::clicked, this, [this]() { on_hitl_nudge(5.0, 0.0, 0.0); });
    connect(up5, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, -5.0, 0.0); });
    connect(up1, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, -1.0, 0.0); });
    connect(down1, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, 1.0, 0.0); });
    connect(down5, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, 5.0, 0.0); });
    connect(sc_down, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, 0.0, -0.01); });
    connect(sc_up, &QPushButton::clicked, this, [this]() { on_hitl_nudge(0.0, 0.0, 0.01); });
    connect(tog_en, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_hitl_toggle_enabled);
    connect(save_hitl_btn, &QPushButton::clicked, this, [this]() {
        const int tgt_idx = hitl_tgt_combo_->currentData().toInt();
        if (!hitl_note_edit_->text().trimmed().isEmpty()) {
            edits_[tgt_idx].note = hitl_note_edit_->text().trimmed().toStdString();
            rebuild_table();
        }
        on_save_and_rerun();
    });

    tabs_->addTab(page, "3. Hybrid HITL");
}

void StitchWorkspaceWidget::build_clusters_tab() {
    auto* page = new QWidget(tabs_);
    auto* layout = new QVBoxLayout(page);

    auto* ctrl = new QHBoxLayout();
    cluster_thresh_spin_ = new QSpinBox(page);
    cluster_thresh_spin_->setRange(4, 128);
    cluster_thresh_spin_->setValue(24);
    auto* run_btn = new QPushButton("Analyze Animation Clusters", page);
    auto* dis_btn = new QPushButton("Disable Frame B in Adjustments", page);
    auto* note_btn = new QPushButton("Annotate Motion Frame", page);
    ctrl->addWidget(new QLabel("Motion L1 threshold:", page));
    ctrl->addWidget(cluster_thresh_spin_);
    ctrl->addWidget(run_btn);
    ctrl->addWidget(dis_btn);
    ctrl->addWidget(note_btn);
    ctrl->addStretch(1);
    layout->addLayout(ctrl);

    cluster_summary_label_ = new QLabel(
        "Detects foreground animation / moving-character clusters across overlapping aligned frames.",
        page);
    cluster_summary_label_->setWordWrap(true);
    layout->addWidget(cluster_summary_label_);

    auto* split = new QSplitter(Qt::Horizontal, page);
    cluster_table_ = new QTableWidget(0, 6, split);
    cluster_table_->setHorizontalHeaderLabels(
        {"Pair", "Overlap (px)", "Moving %", "Clusters", "Severity", "Largest Cluster"});
    cluster_table_->verticalHeader()->setVisible(false);
    cluster_table_->setSelectionBehavior(QAbstractItemView::SelectRows);
    cluster_table_->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    cluster_table_->horizontalHeader()->setStretchLastSection(true);
    split->addWidget(cluster_table_);

    cluster_preview_ = new ClusterPreviewWidget(split);
    split->addWidget(cluster_preview_);
    split->setStretchFactor(0, 4);
    split->setStretchFactor(1, 5);
    layout->addWidget(split, 1);

    connect(run_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::analyze_animation_clusters);
    connect(cluster_table_, &QTableWidget::currentCellChanged,
            this, [this](int, int, int, int) { on_cluster_pair_selected(); });
    connect(dis_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_cluster_disable_frame);
    connect(note_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_cluster_annotate_frame);

    tabs_->addTab(page, "4. Animation Clusters");
}

void StitchWorkspaceWidget::build_blind_ab_tab() {
    auto* page = new QWidget(tabs_);
    auto* layout = new QVBoxLayout(page);

    auto* cand_box = new QGroupBox("Blind A/B Candidates (ASP vs OpenCV or Original vs Re-run)", page);
    auto* cand_v = new QVBoxLayout(cand_box);

    auto* row_x = new QHBoxLayout();
    ab_x_edit_ = new QLineEdit(cand_box);
    ab_x_edit_->setPlaceholderText("Candidate X (e.g. ASP panorama PNG)");
    auto* br_x = new QPushButton("Browse X…", cand_box);
    row_x->addWidget(new QLabel("Candidate X:", cand_box));
    row_x->addWidget(ab_x_edit_, 1);
    row_x->addWidget(br_x);
    cand_v->addLayout(row_x);

    auto* row_y = new QHBoxLayout();
    ab_y_edit_ = new QLineEdit(cand_box);
    ab_y_edit_->setPlaceholderText("Candidate Y (e.g. Re-run or OpenCV panorama PNG)");
    auto* br_y = new QPushButton("Browse Y…", cand_box);
    auto* sib_btn = new QPushButton("Find Sibling", cand_box);
    row_y->addWidget(new QLabel("Candidate Y:", cand_box));
    row_y->addWidget(ab_y_edit_, 1);
    row_y->addWidget(br_y);
    row_y->addWidget(sib_btn);
    cand_v->addLayout(row_y);

    auto* start_row = new QHBoxLayout();
    auto* start_btn = new QPushButton("Start Randomized Blind A/B", cand_box);
    ab_view_combo_ = new QComboBox(cand_box);
    ab_view_combo_->addItem("Side-by-Side (A | B)", 0);
    ab_view_combo_->addItem("Option A Only", 1);
    ab_view_combo_->addItem("Option B Only", 2);
    ab_view_combo_->addItem("Pixel Difference", 3);
    ab_inspect_btn_ = new QPushButton("Open in Inspect (A/B)", cand_box);
    auto* packs_btn = new QPushButton("Open Blind Packs", cand_box);
    start_row->addWidget(start_btn);
    start_row->addWidget(ab_view_combo_);
    start_row->addWidget(ab_inspect_btn_);
    start_row->addWidget(packs_btn);
    start_row->addStretch(1);
    cand_v->addLayout(start_row);
    layout->addWidget(cand_box);

    // Visual A / B panels
    auto* vis_row = new QHBoxLayout();
    auto* col_a = new QVBoxLayout();
    ab_title_a_label_ = new QLabel("Option A (hidden)", page);
    ab_img_a_label_ = new QLabel("Start Blind A/B to display Option A", page);
    ab_img_a_label_->setAlignment(Qt::AlignCenter);
    ab_img_a_label_->setMinimumSize(300, 200);
    ab_img_a_label_->setStyleSheet("border: 1px solid rgba(255,255,255,0.12); background: rgba(0,0,0,0.22);");
    col_a->addWidget(ab_title_a_label_);
    col_a->addWidget(ab_img_a_label_, 1);

    auto* col_b = new QVBoxLayout();
    ab_title_b_label_ = new QLabel("Option B (hidden)", page);
    ab_img_b_label_ = new QLabel("Start Blind A/B to display Option B", page);
    ab_img_b_label_->setAlignment(Qt::AlignCenter);
    ab_img_b_label_->setMinimumSize(300, 200);
    ab_img_b_label_->setStyleSheet("border: 1px solid rgba(255,255,255,0.12); background: rgba(0,0,0,0.22);");
    col_b->addWidget(ab_title_b_label_);
    col_b->addWidget(ab_img_b_label_, 1);

    vis_row->addLayout(col_a, 1);
    vis_row->addLayout(col_b, 1);
    layout->addLayout(vis_row, 1);

    // Overseer 0-4 rating & separate veto controls (matches pipeline/src/stitch/blind_ab.py)
    auto* rate_box = new QGroupBox("Blind Rating (0–4 quality + separate vetoes before Reveal)", page);
    auto* rate_v = new QVBoxLayout(rate_box);
    auto* r1 = new QHBoxLayout();
    ab_pref_combo_ = new QComboBox(rate_box);
    ab_pref_combo_->addItem("Prefer A", "A");
    ab_pref_combo_->addItem("Tie", "tie");
    ab_pref_combo_->addItem("Prefer B", "B");
    ab_score_a_spin_ = new QSpinBox(rate_box);
    ab_score_a_spin_->setRange(0, 4);
    ab_score_a_spin_->setValue(3);
    ab_score_b_spin_ = new QSpinBox(rate_box);
    ab_score_b_spin_->setRange(0, 4);
    ab_score_b_spin_->setValue(3);
    ab_a_torn_chk_ = new QCheckBox("A: Torn face veto", rate_box);
    ab_a_dup_chk_ = new QCheckBox("A: Duplicated body veto", rate_box);
    ab_b_torn_chk_ = new QCheckBox("B: Torn face veto", rate_box);
    ab_b_dup_chk_ = new QCheckBox("B: Duplicated body veto", rate_box);
    r1->addWidget(new QLabel("Preference:", rate_box));
    r1->addWidget(ab_pref_combo_);
    r1->addWidget(new QLabel("Score A (0-4):", rate_box));
    r1->addWidget(ab_score_a_spin_);
    r1->addWidget(new QLabel("Score B (0-4):", rate_box));
    r1->addWidget(ab_score_b_spin_);
    r1->addStretch(1);
    rate_v->addLayout(r1);

    auto* r1b = new QHBoxLayout();
    r1b->addWidget(ab_a_torn_chk_);
    r1b->addWidget(ab_a_dup_chk_);
    r1b->addWidget(ab_b_torn_chk_);
    r1b->addWidget(ab_b_dup_chk_);
    r1b->addStretch(1);
    rate_v->addLayout(r1b);

    auto* r2 = new QHBoxLayout();
    ab_note_edit_ = new QLineEdit(rate_box);
    ab_note_edit_->setPlaceholderText("Overseer blind review note…");
    ab_record_btn_ = new QPushButton("Record Blind Rating", rate_box);
    ab_record_btn_->setEnabled(false);
    ab_reveal_btn_ = new QPushButton("Reveal Identities", rate_box);
    ab_reveal_btn_->setEnabled(false);
    r2->addWidget(ab_note_edit_, 1);
    r2->addWidget(ab_record_btn_);
    r2->addWidget(ab_reveal_btn_);
    rate_v->addLayout(r2);

    ab_result_label_ = new QLabel(rate_box);
    ab_result_label_->setWordWrap(true);
    rate_v->addWidget(ab_result_label_);
    layout->addWidget(rate_box);

    connect(br_x, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_browse_x);
    connect(br_y, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_browse_y);
    connect(sib_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_find_sibling);
    connect(start_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_start_clicked);
    connect(ab_view_combo_, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &StitchWorkspaceWidget::on_ab_view_mode_changed);
    connect(ab_record_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_record_clicked);
    connect(ab_reveal_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_reveal_clicked);
    connect(ab_inspect_btn_, &QPushButton::clicked, this, &StitchWorkspaceWidget::on_ab_open_inspect_clicked);
    connect(packs_btn, &QPushButton::clicked, this, &StitchWorkspaceWidget::open_blind_packs_requested);

    tabs_->addTab(page, "5. Blind A/B");
}

void StitchWorkspaceWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_WS_HAS_API_CLIENT
void StitchWorkspaceWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void StitchWorkspaceWidget::set_status(const QString& msg) {
    status_label_->setText(msg);
    emit status_message(msg);
}

void StitchWorkspaceWidget::get_raw(const std::string& path,
                                    std::function<void(bool, const QByteArray&, const QString&)> cb) {
    QPointer<StitchWorkspaceWidget> guard(this);
#if RP_WS_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(QString::fromStdString(path),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body, r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, bytes, err);
    });
}

void StitchWorkspaceWidget::post_json_raw(const std::string& path, const std::string& body,
                                          std::function<void(bool, const std::string&, const QString&)> cb) {
    QPointer<StitchWorkspaceWidget> guard(this);
#if RP_WS_HAS_API_CLIENT
    if (api_) {
        const auto doc = QJsonDocument::fromJson(QByteArray::fromStdString(body));
        api_->post_json(QString::fromStdString(path), doc.object(),
                        [guard, cb = std::move(cb)](const rp::dashboard::ApiResponse& r) {
                            if (guard) cb(r.ok, r.raw_body.toStdString(), r.error);
                        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_ + path)));
    req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.post(req, QByteArray::fromStdString(body));
    connect(reply, &QNetworkReply::finished, this, [guard, reply, cb = std::move(cb)]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const std::string resp = reply->readAll().toStdString();
        const QString err = ok ? QString() : reply->errorString();
        reply->deleteLater();
        if (guard) cb(ok, resp, err);
    });
}

void StitchWorkspaceWidget::set_path_draft(const QString& path) {
    path_edit_->setText(path);
}

void StitchWorkspaceWidget::reload_current() {
    const QString trimmed = path_edit_->text().trimmed();
    if (trimmed.isEmpty()) {
        in_flight_ = 0;
        status_strip_->set_empty(QStringLiteral("No workspace loaded"),
                                 QStringLiteral("Open a stitch output from the Stitch screen "
                                                "(Open Workspace) or paste an output path above."));
        return;
    }
    load_workspace(trimmed);
}

void StitchWorkspaceWidget::load_workspace(const QString& output_path) {
    const QString trimmed = output_path.trimmed();
    if (trimmed.isEmpty()) {
        reload_current();
        return;
    }
    path_edit_->setText(trimmed);
    emit load_workspace_requested(trimmed);
    status_strip_->set_loading(QStringLiteral("Loading the stitch workspace…"));
    ++in_flight_;
    const std::string route = "/stitch/workspace?path=" +
                              rp::dashboard::extract::url_encode(trimmed.toStdString());
    get_raw(route, [this](bool ok, const QByteArray& bytes, const QString& err) {
        if (!ok) {
            in_flight_ = 0;
            status_strip_->set_error(QStringLiteral("Workspace load failed: %1").arg(err));
            set_status("Workspace load failed: " + err);
            return;
        }
        apply_workspace_json(bytes.toStdString());
        if (in_flight_ > 0 && --in_flight_ == 0) status_strip_->settle();
        set_status("Loaded ASP stitch workspace.");
    });
}

void StitchWorkspaceWidget::apply_workspace_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    data_ = WorkspaceData::from_json(parsed);
    edits_.clear();
    disabled_edges_.clear();
    saved_.reset();
    rerun_.reset();
    path_edit_->setText(QString::fromStdString(data_.output_path));
    ab_x_edit_->setText(QString::fromStdString(data_.output_path));

    if (data_.summary.present) {
        QString text = QString("%1/%2 valid edges · %3 inliers · %4 outliers · mean residual %5 px · mode=%6 · anchor=#%7")
                           .arg(data_.summary.valid_edges)
                           .arg(data_.summary.total_edges)
                           .arg(data_.summary.inlier_edges)
                           .arg(data_.summary.outlier_edges)
                           .arg(data_.summary.mean_residual_px, 0, 'f', 3)
                           .arg(QString::fromStdString(data_.pan_mode.empty() ? "asp" : data_.pan_mode))
                           .arg(data_.anchor);
        if (!data_.summary.blending_mode.empty()) {
            text += QString(" · blend=%1").arg(QString::fromStdString(data_.summary.blending_mode));
        }
        if (data_.summary.animation_cluster_count > 0) {
            text += QString(" · masked clusters=%1 (%2%)")
                        .arg(data_.summary.animation_cluster_count)
                        .arg(data_.summary.animation_cluster_pct, 0, 'f', 1);
        }
        summary_label_->setText(text);
    } else {
        summary_label_->setText(QString("Loaded %1 (%2 frames)")
                                    .arg(QString::fromStdString(data_.output_path))
                                    .arg(data_.frames.size()));
    }

    if (data_.adjustment_versions.empty()) {
        versions_label_->setText("Adjustment versions: original only");
    } else {
        QStringList vs;
        for (const auto& v : data_.adjustment_versions) vs << QString::fromStdString(v);
        versions_label_->setText("Adjustment versions: " + vs.join(", "));
    }

    rebuild_graph();
    rebuild_edge_table();
    rebuild_table();
    update_validation_ui();
    update_adjustment_previews();
    rebuild_hitl_combos();
    analyze_animation_clusters();
    load_rerun_btn_->setEnabled(false);
    ab_btn_->setEnabled(false);
}

void StitchWorkspaceWidget::apply_saved_adjustments_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    saved_ = SavedAdjustmentsResult::from_json(parsed);
    if (!saved_->adjustments_path.empty()) {
        const std::string vname = QFileInfo(QString::fromStdString(saved_->adjustments_path)).fileName().toStdString();
        if (std::find(data_.adjustment_versions.begin(), data_.adjustment_versions.end(), vname) ==
            data_.adjustment_versions.end()) {
            data_.adjustment_versions.push_back(vname);
        }
        QStringList vs;
        for (const auto& v : data_.adjustment_versions) vs << QString::fromStdString(v);
        versions_label_->setText("Adjustment versions: " + vs.join(", "));
        const JsonValue body = build_rerun_payload(saved_->adjustments_path);
        const std::string body_str = rp::dashboard::extract::json_stringify(body);
        emit rerun_requested(QString::fromStdString(body_str));
        set_status(QString("Saved adjustments v%1 — re-compositing panorama…").arg(saved_->version));
        post_json_raw("/stitch/rerun", body_str,
                      [this](bool ok, const std::string& resp, const QString& err) {
                          if (!ok) {
                              set_status("Re-run failed: " + err);
                              return;
                          }
                          apply_rerun_json(resp);
                          set_status("Re-run complete.");
                      });
    }
}

void StitchWorkspaceWidget::apply_rerun_json(const std::string& json_text) {
    JsonValue parsed;
    if (!rp::dashboard::extract::json_parse(json_text, parsed)) return;
    rerun_ = RerunResult::from_json(parsed);
    result_label_->setText(
        QString("Re-run complete: %1 (%2×%3, %4/%5 frames enabled)")
            .arg(QString::fromStdString(rerun_->output_path))
            .arg(rerun_->width)
            .arg(rerun_->height)
            .arg(rerun_->enabled_frames)
            .arg(rerun_->total_frames));
    const std::string ab = inspect_local_ab_target(data_.output_path, rerun_->output_path);
    ab_btn_->setEnabled(!ab.empty());
    load_rerun_btn_->setEnabled(!rerun_->output_path.empty());
    ab_y_edit_->setText(QString::fromStdString(rerun_->output_path));
    update_adjustment_previews();
}

EditValidationResult StitchWorkspaceWidget::current_validation() const {
    return validate_frame_edits(data_.frames, edits_);
}

void StitchWorkspaceWidget::set_frame_delta(int frame_index, double dtx, double dty, double dscale,
                                            std::optional<bool> enabled,
                                            std::optional<std::string> note) {
    auto& ed = edits_[frame_index];
    ed.dtx = QString::number(dtx, 'f', 2).toStdString();
    ed.dty = QString::number(dty, 'f', 2).toStdString();
    ed.dscale = QString::number(dscale, 'f', 4).toStdString();
    if (enabled.has_value()) ed.enabled = *enabled;
    if (note.has_value()) ed.note = *note;
    rebuild_graph();
    rebuild_table();
    update_validation_ui();
    refresh_hitl_canvas();
}

void StitchWorkspaceWidget::save_and_rerun() {
    on_save_and_rerun();
}

void StitchWorkspaceWidget::on_browse_output() {
    const QString chosen = QFileDialog::getOpenFileName(
        this, "Select Stitched Panorama or Sidecar", path_edit_->text(),
        "Stitch Outputs (*.png *.json);;All Files (*)");
    if (!chosen.isEmpty()) {
        load_workspace(chosen);
    }
}

void StitchWorkspaceWidget::on_load_clicked() {
    const QString target = path_edit_->text().trimmed();
    if (!target.isEmpty()) load_workspace(target);
}

void StitchWorkspaceWidget::on_edge_toggled(const QString& key) {
    const std::string k = key.toStdString();
    if (disabled_edges_.count(k)) disabled_edges_.erase(k);
    else disabled_edges_.insert(k);
    rebuild_graph();
    rebuild_edge_table();
    update_validation_ui();
}

void StitchWorkspaceWidget::on_edge_table_changed(int row, int column) {
    if (syncing_edges_ || column != 7 || row < 0 || static_cast<size_t>(row) >= data_.edges.size()) return;
    auto* item = edges_table_->item(row, column);
    if (!item) return;
    const auto& e = data_.edges[static_cast<size_t>(row)];
    const std::string k = edge_key(e.src_index, e.dst_index);
    if (item->checkState() == Qt::Checked) disabled_edges_.erase(k);
    else disabled_edges_.insert(k);
    rebuild_graph();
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
    } else if (column == 7) {
        edits_[idx].note = item->text().toStdString();
    }
    update_validation_ui();
    refresh_hitl_canvas();
}

void StitchWorkspaceWidget::on_reset_all() {
    edits_.clear();
    disabled_edges_.clear();
    rebuild_graph();
    rebuild_edge_table();
    rebuild_table();
    update_validation_ui();
    refresh_hitl_canvas();
}

void StitchWorkspaceWidget::on_save_and_rerun() {
    if (data_.output_path.empty() || !current_validation().ok()) return;
    const JsonValue body = build_adjustments_payload(data_, edits_, disabled_edges_);
    const std::string body_str = rp::dashboard::extract::json_stringify(body);
    emit save_adjustments_requested(QString::fromStdString(body_str));
    set_status("Saving adjustments sidecar…");
    post_json_raw("/stitch/adjustments", body_str,
                  [this](bool ok, const std::string& resp, const QString& err) {
                      if (!ok) {
                          set_status("Save adjustments failed: " + err);
                          return;
                      }
                      apply_saved_adjustments_json(resp);
                  });
}

void StitchWorkspaceWidget::on_load_rerun_output() {
    if (rerun_.has_value() && !rerun_->output_path.empty()) {
        load_workspace(QString::fromStdString(rerun_->output_path));
    }
}

void StitchWorkspaceWidget::on_open_ab() {
    if (!rerun_.has_value()) return;
    const std::string ab = inspect_local_ab_target(data_.output_path, rerun_->output_path);
    if (!ab.empty()) emit inspect_ab_requested(QString::fromStdString(ab));
}

void StitchWorkspaceWidget::rebuild_graph() {
    graph_widget_->set_layout_data(compute_match_graph_layout(data_, edits_, disabled_edges_));
}

void StitchWorkspaceWidget::rebuild_edge_table() {
    syncing_edges_ = true;
    edges_table_->setRowCount(static_cast<int>(data_.edges.size()));
    for (size_t i = 0; i < data_.edges.size(); ++i) {
        const auto& e = data_.edges[i];
        const int r = static_cast<int>(i);
        const std::string k = edge_key(e.src_index, e.dst_index);
        const bool is_disabled = disabled_edges_.count(k) > 0;

        auto make_ro = [](const QString& txt) {
            auto* it = new QTableWidgetItem(txt);
            it->setFlags(it->flags() & ~Qt::ItemIsEditable);
            return it;
        };
        edges_table_->setItem(r, 0, make_ro(QString("#%1 → #%2").arg(e.src_index).arg(e.dst_index)));
        edges_table_->setItem(r, 1, make_ro(QString::number(e.span)));
        edges_table_->setItem(r, 2, make_ro(QString::fromStdString(e.source.empty() ? "adjacent" : e.source)));
        edges_table_->setItem(r, 3, make_ro(e.ncc_peak.has_value() ? QString::number(*e.ncc_peak, 'f', 3) : "—"));
        edges_table_->setItem(r, 4, make_ro(e.psr.has_value() ? QString::number(*e.psr, 'f', 2) : "—"));
        edges_table_->setItem(r, 5, make_ro(e.residual_px.has_value() ? QString::number(*e.residual_px, 'f', 3) : "—"));
        const QString verdict = !e.valid ? "rejected" : (!e.inlier ? "outlier" : "inlier");
        edges_table_->setItem(r, 6, make_ro(verdict));

        auto* en_it = new QTableWidgetItem();
        en_it->setFlags((en_it->flags() & ~Qt::ItemIsEditable) | Qt::ItemIsUserCheckable);
        en_it->setCheckState(is_disabled ? Qt::Unchecked : Qt::Checked);
        edges_table_->setItem(r, 7, en_it);
    }
    syncing_edges_ = false;
}

void StitchWorkspaceWidget::rebuild_table() {
    syncing_table_ = true;
    frames_table_->setRowCount(static_cast<int>(data_.frames.size()));
    for (size_t i = 0; i < data_.frames.size(); ++i) {
        const auto& f = data_.frames[i];
        auto ed_it = edits_.find(f.index);
        const FrameEdit* ed = (ed_it == edits_.end()) ? nullptr : &ed_it->second;
        const int r = static_cast<int>(i);

        auto* idx_item = new QTableWidgetItem(QString::number(f.index));
        idx_item->setFlags(idx_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 0, idx_item);

        auto* name_item = new QTableWidgetItem(QFileInfo(QString::fromStdString(f.path)).fileName());
        name_item->setToolTip(QString::fromStdString(f.path));
        name_item->setFlags(name_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 1, name_item);

        auto* en_item = new QTableWidgetItem();
        en_item->setFlags((en_item->flags() & ~Qt::ItemIsEditable) | Qt::ItemIsUserCheckable);
        en_item->setCheckState(effective_enabled(f, ed) ? Qt::Checked : Qt::Unchecked);
        frames_table_->setItem(r, 2, en_item);

        auto* base_item = new QTableWidgetItem(
            QString("(%1, %2, %3)")
                .arg(f.base_tx, 0, 'f', 1)
                .arg(f.base_ty, 0, 'f', 1)
                .arg(f.base_scale, 0, 'f', 3));
        base_item->setFlags(base_item->flags() & ~Qt::ItemIsEditable);
        frames_table_->setItem(r, 3, base_item);

        frames_table_->setItem(r, 4, new QTableWidgetItem(QString::number(effective_dtx(f, ed), 'f', 2)));
        frames_table_->setItem(r, 5, new QTableWidgetItem(QString::number(effective_dty(f, ed), 'f', 2)));
        frames_table_->setItem(r, 6, new QTableWidgetItem(QString::number(effective_dscale(f, ed), 'f', 4)));
        frames_table_->setItem(r, 7, new QTableWidgetItem(QString::fromStdString(effective_note(f, ed))));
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

void StitchWorkspaceWidget::update_adjustment_previews() {
    if (!data_.output_path.empty()) {
        QPixmap orig(QString::fromStdString(data_.output_path));
        if (!orig.isNull()) {
            orig_preview_label_->setPixmap(orig.scaled(420, 180, Qt::KeepAspectRatio, Qt::SmoothTransformation));
            orig_preview_label_->setToolTip(QString::fromStdString(data_.output_path));
        }
    }
    if (rerun_.has_value() && !rerun_->output_path.empty()) {
        QPixmap rr(QString::fromStdString(rerun_->output_path));
        if (!rr.isNull()) {
            rerun_preview_label_->setPixmap(rr.scaled(420, 180, Qt::KeepAspectRatio, Qt::SmoothTransformation));
            rerun_preview_label_->setToolTip(QString::fromStdString(rerun_->output_path));
        }
    } else {
        rerun_preview_label_->setPixmap(QPixmap());
        rerun_preview_label_->setText("Re-run panorama (not yet run)");
    }
}

// ============================================================================
// Hybrid HITL Implementation
// ============================================================================

void StitchWorkspaceWidget::rebuild_hitl_combos() {
    hitl_ref_combo_->blockSignals(true);
    hitl_tgt_combo_->blockSignals(true);
    hitl_ref_combo_->clear();
    hitl_tgt_combo_->clear();
    for (const auto& f : data_.frames) {
        const QString lbl = QString("#%1 · %2").arg(f.index).arg(QFileInfo(QString::fromStdString(f.path)).fileName());
        hitl_ref_combo_->addItem(lbl, f.index);
        hitl_tgt_combo_->addItem(lbl, f.index);
    }
    if (data_.frames.size() >= 2) {
        hitl_ref_combo_->setCurrentIndex(0);
        hitl_tgt_combo_->setCurrentIndex(1);
    }
    hitl_ref_combo_->blockSignals(false);
    hitl_tgt_combo_->blockSignals(false);
    refresh_hitl_canvas();
}

void StitchWorkspaceWidget::on_hitl_selection_changed() {
    refresh_hitl_canvas();
}

void StitchWorkspaceWidget::on_hitl_jump_worst() {
    const auto worst = find_worst_edge(data_);
    if (!worst.has_value()) {
        set_status("No edges available in match graph.");
        return;
    }
    const int ref_pos = hitl_ref_combo_->findData(worst->src_index);
    const int tgt_pos = hitl_tgt_combo_->findData(worst->dst_index);
    if (ref_pos >= 0) hitl_ref_combo_->setCurrentIndex(ref_pos);
    if (tgt_pos >= 0) hitl_tgt_combo_->setCurrentIndex(tgt_pos);
    set_status(QString("Focused worst edge #%1 → #%2 (residual %3 px).")
                   .arg(worst->src_index)
                   .arg(worst->dst_index)
                   .arg(worst->residual_px.value_or(0.0), 0, 'f', 3));
}

void StitchWorkspaceWidget::on_hitl_nudge(double dx, double dy, double dscale) {
    if (data_.frames.empty() || hitl_tgt_combo_->currentIndex() < 0) return;
    const int tgt_idx = hitl_tgt_combo_->currentData().toInt();
    for (const auto& f : data_.frames) {
        if (f.index != tgt_idx) continue;
        auto it = edits_.find(f.index);
        const FrameEdit* ed = (it == edits_.end()) ? nullptr : &it->second;
        const double nx = effective_dtx(f, ed) + dx;
        const double ny = effective_dty(f, ed) + dy;
        const double ns = effective_dscale(f, ed) + dscale;
        set_frame_delta(tgt_idx, nx, ny, ns);
        return;
    }
}

void StitchWorkspaceWidget::on_hitl_toggle_enabled() {
    if (data_.frames.empty() || hitl_tgt_combo_->currentIndex() < 0) return;
    const int tgt_idx = hitl_tgt_combo_->currentData().toInt();
    for (const auto& f : data_.frames) {
        if (f.index != tgt_idx) continue;
        auto it = edits_.find(f.index);
        const FrameEdit* ed = (it == edits_.end()) ? nullptr : &it->second;
        edits_[tgt_idx].enabled = !effective_enabled(f, ed);
        rebuild_graph();
        rebuild_table();
        update_validation_ui();
        refresh_hitl_canvas();
        return;
    }
}

void StitchWorkspaceWidget::refresh_hitl_canvas() {
    if (data_.frames.empty() || hitl_ref_combo_->currentIndex() < 0 || hitl_tgt_combo_->currentIndex() < 0) {
        hitl_canvas_->set_pair(QImage(), 0, 0, 1, QImage(), 0, 0, 1);
        return;
    }
    const int ref_idx = hitl_ref_combo_->currentData().toInt();
    const int tgt_idx = hitl_tgt_combo_->currentData().toInt();
    const WsFrame* rf = nullptr;
    const WsFrame* tf = nullptr;
    for (const auto& f : data_.frames) {
        if (f.index == ref_idx) rf = &f;
        if (f.index == tgt_idx) tf = &f;
    }
    if (!rf || !tf) return;

    auto get_ed = [this](int idx) -> const FrameEdit* {
        auto it = edits_.find(idx);
        return it == edits_.end() ? nullptr : &it->second;
    };
    const FrameEdit* red = get_ed(rf->index);
    const FrameEdit* ted = get_ed(tf->index);

    const double rtx = rf->base_tx + effective_dtx(*rf, red);
    const double rty = rf->base_ty + effective_dty(*rf, red);
    const double rsc = rf->base_scale + effective_dscale(*rf, red);

    const double ttx = tf->base_tx + effective_dtx(*tf, ted);
    const double tty = tf->base_ty + effective_dty(*tf, ted);
    const double tsc = tf->base_scale + effective_dscale(*tf, ted);

    QImage rimg(QString::fromStdString(rf->path));
    QImage timg(QString::fromStdString(tf->path));
    hitl_canvas_->set_pair(rimg, rtx, rty, rsc, timg, ttx, tty, tsc);

    hitl_pose_label_->setText(
        QString("Target #%1 (%2): effective=(%3, %4, scale %5) · delta=(dtx=%6, dty=%7, dscale=%8)")
            .arg(tf->index)
            .arg(effective_enabled(*tf, ted) ? "enabled" : "DISABLED")
            .arg(ttx, 0, 'f', 1)
            .arg(tty, 0, 'f', 1)
            .arg(tsc, 0, 'f', 3)
            .arg(effective_dtx(*tf, ted), 0, 'f', 2)
            .arg(effective_dty(*tf, ted), 0, 'f', 2)
            .arg(effective_dscale(*tf, ted), 0, 'f', 4));
    hitl_note_edit_->setText(QString::fromStdString(effective_note(*tf, ted)));
}

// ============================================================================
// Animation Clusters Implementation (pixel-level overlap motion detector)
// ============================================================================

void StitchWorkspaceWidget::analyze_animation_clusters() {
    motion_summaries_.clear();
    cluster_table_->setRowCount(0);

    if (data_.frames.size() < 2) {
        cluster_summary_label_->setText("Need at least 2 frames loaded to analyze animation clusters.");
        cluster_preview_->set_cluster_view(QImage(), QImage(), {}, 0, 0);
        return;
    }

    const int thresh = cluster_thresh_spin_->value();
    constexpr int kBlock = 8;
    int animated_pairs = 0;

    for (size_t i = 0; i + 1 < data_.frames.size(); ++i) {
        const auto& fa = data_.frames[i];
        const auto& fb = data_.frames[i + 1];
        QImage ia(QString::fromStdString(fa.path));
        QImage ib(QString::fromStdString(fb.path));
        if (ia.isNull() || ib.isNull()) continue;
        ia = ia.convertToFormat(QImage::Format_RGBA8888);
        ib = ib.convertToFormat(QImage::Format_RGBA8888);

        auto ed_a_it = edits_.find(fa.index);
        auto ed_b_it = edits_.find(fb.index);
        const double ax = fa.base_tx + effective_dtx(fa, ed_a_it == edits_.end() ? nullptr : &ed_a_it->second);
        const double ay = fa.base_ty + effective_dty(fa, ed_a_it == edits_.end() ? nullptr : &ed_a_it->second);
        const double bx = fb.base_tx + effective_dtx(fb, ed_b_it == edits_.end() ? nullptr : &ed_b_it->second);
        const double by = fb.base_ty + effective_dty(fb, ed_b_it == edits_.end() ? nullptr : &ed_b_it->second);

        const int ox0 = static_cast<int>(std::round(std::max(ax, bx)));
        const int oy0 = static_cast<int>(std::round(std::max(ay, by)));
        const int ox1 = static_cast<int>(std::round(std::min(ax + ia.width(), bx + ib.width())));
        const int oy1 = static_cast<int>(std::round(std::min(ay + ia.height(), by + ib.height())));
        const int ow = ox1 - ox0;
        const int oh = oy1 - oy0;
        if (ow < kBlock || oh < kBlock) continue;

        const int gx = ow / kBlock;
        const int gy = oh / kBlock;
        std::vector<uint8_t> hot(static_cast<size_t>(gx * gy), 0);
        std::vector<double> diff_val(static_cast<size_t>(gx * gy), 0.0);
        int hot_blocks = 0;

        for (int by_i = 0; by_i < gy; ++by_i) {
            for (int bx_i = 0; bx_i < gx; ++bx_i) {
                double sum = 0.0;
                int cnt = 0;
                for (int py = 0; py < kBlock; py += 2) {
                    const int ya = static_cast<int>(std::round(oy0 - ay)) + by_i * kBlock + py;
                    const int yb = static_cast<int>(std::round(oy0 - by)) + by_i * kBlock + py;
                    if (ya < 0 || ya >= ia.height() || yb < 0 || yb >= ib.height()) continue;
                    const uchar* row_a = ia.constScanLine(ya);
                    const uchar* row_b = ib.constScanLine(yb);
                    for (int px = 0; px < kBlock; px += 2) {
                        const int xa = static_cast<int>(std::round(ox0 - ax)) + bx_i * kBlock + px;
                        const int xb = static_cast<int>(std::round(ox0 - bx)) + bx_i * kBlock + px;
                        if (xa < 0 || xa >= ia.width() || xb < 0 || xb >= ib.width()) continue;
                        const int d = (std::abs(row_a[xa * 4 + 0] - row_b[xb * 4 + 0]) +
                                       std::abs(row_a[xa * 4 + 1] - row_b[xb * 4 + 1]) +
                                       std::abs(row_a[xa * 4 + 2] - row_b[xb * 4 + 2])) / 3;
                        sum += d;
                        ++cnt;
                    }
                }
                const double mean_d = cnt > 0 ? sum / cnt : 0.0;
                const size_t idx = static_cast<size_t>(by_i * gx + bx_i);
                diff_val[idx] = mean_d;
                if (mean_d >= thresh) {
                    hot[idx] = 1;
                    ++hot_blocks;
                }
            }
        }

        // Connected-component clustering of hot blocks
        std::vector<uint8_t> vis(hot.size(), 0);
        std::vector<MotionClusterBox> clusters;
        for (int by_i = 0; by_i < gy; ++by_i) {
            for (int bx_i = 0; bx_i < gx; ++bx_i) {
                const size_t start = static_cast<size_t>(by_i * gx + bx_i);
                if (!hot[start] || vis[start]) continue;
                std::queue<std::pair<int, int>> q;
                q.push({bx_i, by_i});
                vis[start] = 1;
                int minx = bx_i, maxx = bx_i, miny = by_i, maxy = by_i;
                int bcnt = 0;
                double dsum = 0.0;
                while (!q.empty()) {
                    auto [cx, cy] = q.front();
                    q.pop();
                    ++bcnt;
                    dsum += diff_val[static_cast<size_t>(cy * gx + cx)];
                    minx = std::min(minx, cx);
                    maxx = std::max(maxx, cx);
                    miny = std::min(miny, cy);
                    maxy = std::max(maxy, cy);
                    static constexpr int kDx[4] = {-1, 1, 0, 0};
                    static constexpr int kDy[4] = {0, 0, -1, 1};
                    for (int k = 0; k < 4; ++k) {
                        const int nx = cx + kDx[k];
                        const int ny = cy + kDy[k];
                        if (nx < 0 || nx >= gx || ny < 0 || ny >= gy) continue;
                        const size_t nidx = static_cast<size_t>(ny * gx + nx);
                        if (hot[nidx] && !vis[nidx]) {
                            vis[nidx] = 1;
                            q.push({nx, ny});
                        }
                    }
                }
                if (bcnt >= 2) {
                    clusters.push_back({
                        minx * kBlock,
                        miny * kBlock,
                        (maxx - minx + 1) * kBlock,
                        (maxy - miny + 1) * kBlock,
                        bcnt,
                        dsum / bcnt,
                    });
                }
            }
        }

        std::sort(clusters.begin(), clusters.end(), [](const auto& a, const auto& b) {
            return a.block_count > b.block_count;
        });

        FramePairMotionSummary s;
        s.frame_a = fa.index;
        s.frame_b = fb.index;
        s.overlap_w = ow;
        s.overlap_h = oh;
        s.moving_pct = (gx * gy > 0) ? (100.0 * hot_blocks / (gx * gy)) : 0.0;
        s.severity = classify_motion_severity(s.moving_pct);
        s.clusters = std::move(clusters);
        if (s.severity == "animated_foreground") ++animated_pairs;
        motion_summaries_.push_back(std::move(s));
    }

    cluster_table_->setRowCount(static_cast<int>(motion_summaries_.size()));
    for (size_t i = 0; i < motion_summaries_.size(); ++i) {
        const auto& s = motion_summaries_[i];
        const int r = static_cast<int>(i);
        auto ro = [](const QString& txt) {
            auto* it = new QTableWidgetItem(txt);
            it->setFlags(it->flags() & ~Qt::ItemIsEditable);
            return it;
        };
        cluster_table_->setItem(r, 0, ro(QString("#%1 ↔ #%2").arg(s.frame_a).arg(s.frame_b)));
        cluster_table_->setItem(r, 1, ro(QString("%1×%2").arg(s.overlap_w).arg(s.overlap_h)));
        cluster_table_->setItem(r, 2, ro(QString::number(s.moving_pct, 'f', 1) + "%"));
        cluster_table_->setItem(r, 3, ro(QString::number(s.clusters.size())));
        cluster_table_->setItem(r, 4, ro(QString::fromStdString(s.severity)));
        const QString largest = s.clusters.empty()
                                    ? "none"
                                    : QString("%1×%2 @ (%3,%4)")
                                          .arg(s.clusters[0].w)
                                          .arg(s.clusters[0].h)
                                          .arg(s.clusters[0].x)
                                          .arg(s.clusters[0].y);
        cluster_table_->setItem(r, 5, ro(largest));
    }

    cluster_summary_label_->setText(
        QString("Analyzed %1 overlapping frame pair(s) (threshold=%2): %3 animated-foreground pair(s).")
            .arg(motion_summaries_.size())
            .arg(thresh)
            .arg(animated_pairs));
    if (!motion_summaries_.empty()) {
        cluster_table_->selectRow(0);
        on_cluster_pair_selected();
    }
}

void StitchWorkspaceWidget::on_cluster_pair_selected() {
    const int row = cluster_table_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= motion_summaries_.size()) return;
    const auto& s = motion_summaries_[static_cast<size_t>(row)];
    const WsFrame* fa = nullptr;
    const WsFrame* fb = nullptr;
    for (const auto& f : data_.frames) {
        if (f.index == s.frame_a) fa = &f;
        if (f.index == s.frame_b) fb = &f;
    }
    if (!fa || !fb) return;

    QImage ia(QString::fromStdString(fa->path));
    QImage ib(QString::fromStdString(fb->path));
    if (ia.isNull() || ib.isNull()) return;
    ia = ia.convertToFormat(QImage::Format_RGBA8888);
    ib = ib.convertToFormat(QImage::Format_RGBA8888);

    auto ed_a = edits_.find(fa->index);
    auto ed_b = edits_.find(fb->index);
    const double ax = fa->base_tx + effective_dtx(*fa, ed_a == edits_.end() ? nullptr : &ed_a->second);
    const double ay = fa->base_ty + effective_dty(*fa, ed_a == edits_.end() ? nullptr : &ed_a->second);
    const double bx = fb->base_tx + effective_dtx(*fb, ed_b == edits_.end() ? nullptr : &ed_b->second);
    const double by = fb->base_ty + effective_dty(*fb, ed_b == edits_.end() ? nullptr : &ed_b->second);

    const int ox0 = static_cast<int>(std::round(std::max(ax, bx)));
    const int oy0 = static_cast<int>(std::round(std::max(ay, by)));
    const int rel_ax = static_cast<int>(std::round(ox0 - ax));
    const int rel_ay = static_cast<int>(std::round(oy0 - ay));
    const int rel_bx = static_cast<int>(std::round(ox0 - bx));
    const int rel_by = static_cast<int>(std::round(oy0 - by));

    QImage heat(s.overlap_w, s.overlap_h, QImage::Format_RGBA8888);
    heat.fill(Qt::transparent);
    const int thresh = cluster_thresh_spin_->value();
    for (int y = 0; y < s.overlap_h; ++y) {
        const int ya = rel_ay + y;
        const int yb = rel_by + y;
        if (ya < 0 || ya >= ia.height() || yb < 0 || yb >= ib.height()) continue;
        const uchar* ra = ia.constScanLine(ya);
        const uchar* rb = ib.constScanLine(yb);
        uchar* dst = heat.scanLine(y);
        for (int x = 0; x < s.overlap_w; ++x) {
            const int xa = rel_ax + x;
            const int xb = rel_bx + x;
            if (xa < 0 || xa >= ia.width() || xb < 0 || xb >= ib.width()) continue;
            const int d = (std::abs(ra[xa * 4 + 0] - rb[xb * 4 + 0]) +
                           std::abs(ra[xa * 4 + 1] - rb[xb * 4 + 1]) +
                           std::abs(ra[xa * 4 + 2] - rb[xb * 4 + 2])) / 3;
            if (d >= thresh) {
                dst[x * 4 + 0] = 244;
                dst[x * 4 + 1] = 63;
                dst[x * 4 + 2] = 94;
                dst[x * 4 + 3] = static_cast<uchar>(std::min(220, d * 2));
            }
        }
    }
    cluster_preview_->set_cluster_view(ia, heat, s.clusters, rel_ax, rel_ay);
}

void StitchWorkspaceWidget::on_cluster_disable_frame() {
    const int row = cluster_table_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= motion_summaries_.size()) return;
    const int fb_idx = motion_summaries_[static_cast<size_t>(row)].frame_b;
    edits_[fb_idx].enabled = false;
    edits_[fb_idx].note = "Disabled due to animation cluster";
    rebuild_graph();
    rebuild_table();
    update_validation_ui();
    set_status(QString("Disabled frame #%1 in Adjustments (save & re-run to apply).").arg(fb_idx));
}

void StitchWorkspaceWidget::on_cluster_annotate_frame() {
    const int row = cluster_table_->currentRow();
    if (row < 0 || static_cast<size_t>(row) >= motion_summaries_.size()) return;
    const auto& s = motion_summaries_[static_cast<size_t>(row)];
    edits_[s.frame_b].note =
        QString("motion=%1% (%2 clusters, %3)")
            .arg(s.moving_pct, 0, 'f', 1)
            .arg(s.clusters.size())
            .arg(QString::fromStdString(s.severity))
            .toStdString();
    rebuild_table();
    set_status(QString("Annotated frame #%1 with animation cluster metadata.").arg(s.frame_b));
}

// ============================================================================
// Blind A/B Implementation (randomized A/B + 0-4 ratings + separate vetoes)
// ============================================================================

void StitchWorkspaceWidget::on_ab_browse_x() {
    const QString f = QFileDialog::getOpenFileName(this, "Pick Candidate X Stitch", ab_x_edit_->text(), "Images (*.png *.jpg *.gif)");
    if (!f.isEmpty()) ab_x_edit_->setText(f);
}

void StitchWorkspaceWidget::on_ab_browse_y() {
    const QString f = QFileDialog::getOpenFileName(this, "Pick Candidate Y Stitch", ab_y_edit_->text(), "Images (*.png *.jpg *.gif)");
    if (!f.isEmpty()) ab_y_edit_->setText(f);
}

void StitchWorkspaceWidget::on_ab_find_sibling() {
    const QFileInfo fi(ab_x_edit_->text().trimmed());
    if (!fi.exists()) {
        set_status("Set Candidate X to an existing stitch file first.");
        return;
    }
    const QStringList pngs = fi.dir().entryList({"*.png"}, QDir::Files, QDir::Time);
    for (const QString& name : pngs) {
        const QString full = fi.dir().filePath(name);
        if (full != fi.absoluteFilePath()) {
            ab_y_edit_->setText(full);
            set_status("Found sibling stitch: " + name);
            return;
        }
    }
    set_status("No sibling .png found in " + fi.dir().absolutePath());
}

void StitchWorkspaceWidget::start_blind_ab(const QString& path_x, const QString& path_y,
                                           std::optional<bool> force_swap) {
    ab_x_edit_->setText(path_x);
    ab_y_edit_->setText(path_y);
    const QString lx = QFileInfo(path_x).fileName();
    const QString ly = QFileInfo(path_y).fileName();
    const bool swap = force_swap.has_value() ? *force_swap : (QRandomGenerator::global()->bounded(2) == 1);
    blind_ab_.start(path_x.toStdString(), lx.toStdString(),
                    path_y.toStdString(), ly.toStdString(), swap);
    ab_record_btn_->setEnabled(blind_ab_.active);
    ab_reveal_btn_->setEnabled(blind_ab_.active);
    ab_result_label_->setText(blind_ab_.active
                                  ? "Blind A/B active — identities hidden. Rate Option A & Option B, then click Reveal."
                                  : "Provide two valid image paths to start Blind A/B.");
    refresh_blind_ab_ui();
}

void StitchWorkspaceWidget::on_ab_start_clicked() {
    start_blind_ab(ab_x_edit_->text().trimmed(), ab_y_edit_->text().trimmed());
}

void StitchWorkspaceWidget::on_ab_view_mode_changed() {
    refresh_blind_ab_ui();
}

void StitchWorkspaceWidget::record_blind_ab_rating(const QString& preference, int score_a, int score_b,
                                                   bool a_torn_face, bool a_dup_body,
                                                   bool b_torn_face, bool b_dup_body,
                                                   const QString& note) {
    if (!blind_ab_.active) return;
    BlindAbRating r;
    r.preference = preference.toStdString();
    r.score_a = std::clamp(score_a, 0, 4);
    r.score_b = std::clamp(score_b, 0, 4);
    r.a_torn_face = a_torn_face;
    r.a_duplicated_body = a_dup_body;
    r.b_torn_face = b_torn_face;
    r.b_duplicated_body = b_dup_body;
    r.note = note.toStdString();
    blind_ab_.rating = r;
    ab_result_label_->setText(
        QString("Recorded blind rating: pref=%1 · A=%2/4 (vetoes: %3) · B=%4/4 (vetoes: %5). Click Reveal Identities to unblind.")
            .arg(preference)
            .arg(r.score_a)
            .arg((r.a_torn_face || r.a_duplicated_body) ? "YES" : "none")
            .arg(r.score_b)
            .arg((r.b_torn_face || r.b_duplicated_body) ? "YES" : "none"));
    set_status("Blind A/B rating recorded (still blinded).");
}

void StitchWorkspaceWidget::on_ab_record_clicked() {
    record_blind_ab_rating(ab_pref_combo_->currentData().toString(),
                           ab_score_a_spin_->value(), ab_score_b_spin_->value(),
                           ab_a_torn_chk_->isChecked(), ab_a_dup_chk_->isChecked(),
                           ab_b_torn_chk_->isChecked(), ab_b_dup_chk_->isChecked(),
                           ab_note_edit_->text().trimmed());
}

void StitchWorkspaceWidget::reveal_blind_ab() {
    if (!blind_ab_.active) return;
    blind_ab_.revealed = true;
    const QString summary = QString("REVEALED — Option A = %1 | Option B = %2 | Winner = %3")
                                .arg(QString::fromStdString(blind_ab_.option_a_label()))
                                .arg(QString::fromStdString(blind_ab_.option_b_label()))
                                .arg(QString::fromStdString(blind_ab_.winner_identity()));
    blind_history_.push_back(summary.toStdString());
    ab_result_label_->setText(summary);
    refresh_blind_ab_ui();
    set_status(summary);
}

void StitchWorkspaceWidget::on_ab_reveal_clicked() {
    reveal_blind_ab();
}

void StitchWorkspaceWidget::on_ab_open_inspect_clicked() {
    const std::string ax = ab_x_edit_->text().trimmed().toStdString();
    const std::string ay = ab_y_edit_->text().trimmed().toStdString();
    const std::string uri = inspect_local_ab_target(ax, ay);
    if (!uri.empty()) emit inspect_ab_requested(QString::fromStdString(uri));
}

void StitchWorkspaceWidget::refresh_blind_ab_ui() {
    if (!blind_ab_.active) return;
    ab_title_a_label_->setText(blind_ab_.revealed
                                   ? "Option A — " + QString::fromStdString(blind_ab_.option_a_label())
                                   : "Option A (blind)");
    ab_title_b_label_->setText(blind_ab_.revealed
                                   ? "Option B — " + QString::fromStdString(blind_ab_.option_b_label())
                                   : "Option B (blind)");

    const QImage ia(QString::fromStdString(blind_ab_.option_a_path()));
    const QImage ib(QString::fromStdString(blind_ab_.option_b_path()));
    const int mode = ab_view_combo_->currentIndex();
    const QSize sz(460, 240);

    if (mode == 1) {
        ab_img_a_label_->setVisible(true);
        ab_img_b_label_->setVisible(false);
        if (!ia.isNull()) ab_img_a_label_->setPixmap(QPixmap::fromImage(ia).scaled(sz * 1.4, Qt::KeepAspectRatio, Qt::SmoothTransformation));
    } else if (mode == 2) {
        ab_img_a_label_->setVisible(false);
        ab_img_b_label_->setVisible(true);
        if (!ib.isNull()) ab_img_b_label_->setPixmap(QPixmap::fromImage(ib).scaled(sz * 1.4, Qt::KeepAspectRatio, Qt::SmoothTransformation));
    } else if (mode == 3 && !ia.isNull() && !ib.isNull()) {
        ab_img_a_label_->setVisible(true);
        ab_img_b_label_->setVisible(true);
        const QImage a4 = ia.convertToFormat(QImage::Format_RGBA8888);
        const QImage b4 = ib.scaled(a4.size(), Qt::IgnoreAspectRatio, Qt::SmoothTransformation)
                              .convertToFormat(QImage::Format_RGBA8888);
        QImage diff(a4.size(), QImage::Format_RGBA8888);
        for (int y = 0; y < a4.height(); ++y) {
            const uchar* ra = a4.constScanLine(y);
            const uchar* rb = b4.constScanLine(y);
            uchar* rd = diff.scanLine(y);
            for (int x = 0; x < a4.width(); ++x) {
                rd[x * 4 + 0] = static_cast<uchar>(std::min(255, std::abs(ra[x * 4 + 0] - rb[x * 4 + 0]) * 4));
                rd[x * 4 + 1] = static_cast<uchar>(std::min(255, std::abs(ra[x * 4 + 1] - rb[x * 4 + 1]) * 4));
                rd[x * 4 + 2] = static_cast<uchar>(std::min(255, std::abs(ra[x * 4 + 2] - rb[x * 4 + 2]) * 4));
                rd[x * 4 + 3] = 255;
            }
        }
        ab_img_a_label_->setPixmap(QPixmap::fromImage(ia).scaled(sz, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        ab_img_b_label_->setPixmap(QPixmap::fromImage(diff).scaled(sz, Qt::KeepAspectRatio, Qt::SmoothTransformation));
    } else {
        ab_img_a_label_->setVisible(true);
        ab_img_b_label_->setVisible(true);
        if (!ia.isNull()) ab_img_a_label_->setPixmap(QPixmap::fromImage(ia).scaled(sz, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        else ab_img_a_label_->setText("Could not load Option A");
        if (!ib.isNull()) ab_img_b_label_->setPixmap(QPixmap::fromImage(ib).scaled(sz, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        else ab_img_b_label_->setText("Could not load Option B");
    }
}

// ============================================================================
// StitchWorkspaceScreen (rp::dashboard::Screen adapter)
// ============================================================================

#if RP_DASHBOARD_WS_HAS_CORE_SCREEN
rp::dashboard::ScreenDescriptor StitchWorkspaceScreen::descriptor() const {
    return {"stitch-workspace", "Stitch Workspace", "Dataset & Models",
            "ASP Match Graph, Adjustments, Hybrid HITL, Animation Clusters, and Blind A/B"};
}

QWidget* StitchWorkspaceScreen::widget() {
    if (!widget_) widget_ = new StitchWorkspaceWidget();
    return widget_;
}

void StitchWorkspaceScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new StitchWorkspaceWidget();
#if RP_WS_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &StitchWorkspaceWidget::inspect_ab_requested, widget_, [this](const QString& target) {
        if (ctx_.navigate) {
            ctx_.navigate(rp::dashboard::parse_navigation_uri(target.toStdString()));
        }
    });
    QObject::connect(widget_, &StitchWorkspaceWidget::open_blind_packs_requested, widget_, [this]() {
        if (ctx_.navigate) {
            ctx_.navigate(rp::dashboard::NavigationRequest{"blind", {}});
        }
    });
    QObject::connect(widget_, &StitchWorkspaceWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void StitchWorkspaceScreen::on_activated(const rp::dashboard::NavigationRequest& req) {
    if (!widget_) return;
#if RP_WS_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    auto it = req.params.find("path");
    if (it != req.params.end() && !it->second.empty()) {
        widget_->load_workspace(QString::fromStdString(it->second));
    } else {
        widget_->reload_current();
    }
}

void StitchWorkspaceScreen::on_deactivated() {}
#endif

}  // namespace rp::dashboard::stitch
