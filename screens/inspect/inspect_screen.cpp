#include "inspect_screen.hpp"

#include <QComboBox>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QJsonObject>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QMouseEvent>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPainter>
#include <QPointer>
#include <QPushButton>
#include <QSlider>
#include <QSpinBox>
#include <QTimer>
#include <QUrl>
#include <QUrlQuery>
#include <QVBoxLayout>
#include <QWheelEvent>

#include <cstring>

namespace rp::dashboard::inspect {

InspectCanvasWidget::InspectCanvasWidget(QWidget* parent) : QWidget(parent) {
    setMouseTracking(true);
    setMinimumSize(320, 240);
}

Img InspectCanvasWidget::to_core_img(const QImage& qimg) {
    if (qimg.isNull()) return {};
    const QImage rgba = qimg.convertToFormat(QImage::Format_RGBA8888);
    Img out;
    out.width = rgba.width();
    out.height = rgba.height();
    out.data.resize(static_cast<size_t>(out.width) * static_cast<size_t>(out.height) * 4);
    for (int y = 0; y < out.height; ++y) {
        std::memcpy(out.data.data() + static_cast<size_t>(y) * static_cast<size_t>(out.width) * 4,
                    rgba.constScanLine(y),
                    static_cast<size_t>(out.width) * 4);
    }
    return out;
}

QImage InspectCanvasWidget::from_core_img(const Img& img) {
    if (img.width <= 0 || img.height <= 0 || img.data.empty()) return {};
    QImage out(img.width, img.height, QImage::Format_RGBA8888);
    for (int y = 0; y < img.height; ++y) {
        std::memcpy(out.scanLine(y),
                    img.data.data() + static_cast<size_t>(y) * static_cast<size_t>(img.width) * 4,
                    static_cast<size_t>(img.width) * 4);
    }
    return out;
}

void InspectCanvasWidget::set_images(const QImage& a, const QImage& b) {
    img_a_ = a;
    img_b_ = b;
    core_a_ = to_core_img(a);
    core_b_ = to_core_img(b);
    recompute_derived();
    fit_to_viewport();
    update();
}

void InspectCanvasWidget::set_mode(Mode mode) {
    mode_ = mode;
    fit_to_viewport();
    update();
}

void InspectCanvasWidget::set_swipe_ratio(double ratio) {
    swipe_ratio_ = std::clamp(ratio, 0.0, 1.0);
    update();
}

void InspectCanvasWidget::set_diff_gain(double gain) {
    diff_gain_ = std::clamp(gain, 1.0, 16.0);
    if (!core_a_.data.empty() && !core_b_.data.empty()) {
        const Img b_fit = same_size(core_a_, core_b_) ? core_b_ : fit_to_size(core_b_, core_a_.width, core_a_.height);
        diff_img_ = from_core_img(diff_heatmap(core_a_, b_fit, diff_gain_));
    }
    update();
}

void InspectCanvasWidget::fit_to_viewport() {
    const int iw = !img_a_.isNull() ? img_a_.width() : img_b_.width();
    const int ih = !img_a_.isNull() ? img_a_.height() : img_b_.height();
    if (iw <= 0 || ih <= 0) return;
    const double vw = (panel_count(mode_) == 2) ? (width() * 0.5) : static_cast<double>(width());
    view_ = fit_view(std::max(1.0, vw), std::max(1.0, static_cast<double>(height())), iw, ih);
    update();
}

void InspectCanvasWidget::zoom_actual() {
    const int iw = !img_a_.isNull() ? img_a_.width() : img_b_.width();
    const int ih = !img_a_.isNull() ? img_a_.height() : img_b_.height();
    if (iw <= 0 || ih <= 0) return;
    const double vw = (panel_count(mode_) == 2) ? (width() * 0.5) : static_cast<double>(width());
    view_ = actual_view(std::max(1.0, vw), std::max(1.0, static_cast<double>(height())), iw, ih);
    update();
}

void InspectCanvasWidget::toggle_blink() {
    blink_show_b_ = !blink_show_b_;
    if (mode_ == Mode::Blink) update();
}

void InspectCanvasWidget::recompute_derived() {
    metrics_.reset();
    diff_img_ = QImage();
    edges_img_ = QImage();

    if (core_a_.data.empty() || core_b_.data.empty()) {
        emit metrics_updated("Load both Image A and Image B to compute metrics.");
        return;
    }

    const Img b_fit = same_size(core_a_, core_b_) ? core_b_ : fit_to_size(core_b_, core_a_.width, core_a_.height);
    DiffMetrics m;
    if (diff_metrics(core_a_, b_fit, m)) {
        metrics_ = m;
        emit metrics_updated(
            QString("MAE %1 · PSNR %2 dB · SSIM %3 · GMSD %4 · ΔE %5 · Changed %6%")
                .arg(m.mae, 0, 'f', 2)
                .arg(m.psnr, 0, 'f', 2)
                .arg(m.ssim, 0, 'f', 4)
                .arg(m.gmsd, 0, 'f', 4)
                .arg(m.delta_e, 0, 'f', 2)
                .arg(m.changed_pct, 0, 'f', 2));
    }
    diff_img_ = from_core_img(diff_heatmap(core_a_, b_fit, diff_gain_));
    edges_img_ = from_core_img(edge_overlay(sobel_edges(core_a_), sobel_edges(b_fit)));
}

void InspectCanvasWidget::paintEvent(QPaintEvent* /*event*/) {
    QPainter p(this);
    p.fillRect(rect(), QColor(18, 18, 22));

    auto draw_in_rect = [&](const QImage& img, const QRect& box, const QString& badge) {
        p.save();
        p.setClipRect(box);
        if (!img.isNull()) {
            const QRectF dst(box.left() + view_.x, box.top() + view_.y,
                             img.width() * view_.zoom, img.height() * view_.zoom);
            p.drawImage(dst, img);
        } else {
            p.setPen(QColor(150, 150, 160));
            p.drawText(box, Qt::AlignCenter, "No image (" + badge + ")");
        }
        p.setPen(Qt::white);
        p.drawText(box.adjusted(8, 8, -8, -8), Qt::AlignLeft | Qt::AlignTop, badge);
        p.restore();
    };

    if (mode_ == Mode::Side) {
        const int half = width() / 2;
        draw_in_rect(img_a_, QRect(0, 0, half, height()), "A");
        draw_in_rect(img_b_, QRect(half, 0, width() - half, height()), "B");
        p.setPen(QPen(QColor(90, 90, 100), 1));
        p.drawLine(half, 0, half, height());
    } else if (mode_ == Mode::Swipe) {
        const int split_x = static_cast<int>(width() * swipe_ratio_);
        draw_in_rect(img_b_, rect(), "");
        p.save();
        p.setClipRect(QRect(0, 0, split_x, height()));
        draw_in_rect(img_a_, rect(), "A");
        p.restore();
        p.setPen(Qt::white);
        p.drawText(rect().adjusted(8, 8, -8, -8), Qt::AlignRight | Qt::AlignTop, "B");
        p.setPen(QPen(QColor(240, 200, 60), 2));
        p.drawLine(split_x, 0, split_x, height());
    } else if (mode_ == Mode::Blink) {
        draw_in_rect(blink_show_b_ ? img_b_ : img_a_, rect(), blink_show_b_ ? "Blink: B" : "Blink: A");
    } else if (mode_ == Mode::Diff) {
        draw_in_rect(img_a_, rect(), "");
        draw_in_rect(diff_img_, rect(), QString("Diff heatmap (%1x)").arg(diff_gain_, 0, 'f', 0));
    } else if (mode_ == Mode::Edges) {
        draw_in_rect(edges_img_, rect(), "Edges (Cyan=A, Coral=B)");
    } else if (mode_ == Mode::AOnly) {
        draw_in_rect(img_a_, rect(), "A");
    } else if (mode_ == Mode::BOnly) {
        draw_in_rect(img_b_, rect(), "B");
    }
}

void InspectCanvasWidget::wheelEvent(QWheelEvent* event) {
    const double factor = wheel_factor(-event->angleDelta().y());
    const QPointF pt = event->position();
    const double local_x = (mode_ == Mode::Side && pt.x() > width() * 0.5) ? (pt.x() - width() * 0.5) : pt.x();
    view_ = zoom_at(view_, factor, local_x, pt.y());
    update();
}

void InspectCanvasWidget::mousePressEvent(QMouseEvent* event) {
    if (event->button() == Qt::LeftButton) {
        dragging_ = true;
        last_mouse_ = event->position();
    }
}

void InspectCanvasWidget::mouseMoveEvent(QMouseEvent* event) {
    const QPointF pt = event->position();
    if (dragging_) {
        const QPointF delta = pt - last_mouse_;
        last_mouse_ = pt;
        view_ = pan_by(view_, delta.x(), delta.y());
        update();
    }
    const double local_x = (mode_ == Mode::Side && pt.x() > width() * 0.5) ? (pt.x() - width() * 0.5) : pt.x();
    const auto [ix, iy] = screen_to_image(view_, local_x, pt.y());
    const auto pa = pixel_at(core_a_, ix, iy);
    const auto pb = pixel_at(core_b_, ix, iy);
    const auto cd = channel_diff(pa, pb);
    QString msg = QString("(%1, %2) A: %3 | B: %4")
                      .arg(ix)
                      .arg(iy)
                      .arg(QString::fromStdString(pixel_text(pa)),
                           QString::fromStdString(pixel_text(pb)));
    if (cd.has_value()) {
        msg += QString(" | Δ(%1,%2,%3)").arg(cd->r).arg(cd->g).arg(cd->b);
    }
    emit pixel_probed(msg);
}

void InspectCanvasWidget::mouseReleaseEvent(QMouseEvent* /*event*/) {
    dragging_ = false;
}

void InspectCanvasWidget::resizeEvent(QResizeEvent* event) {
    QWidget::resizeEvent(event);
    fit_to_viewport();
}

InspectWidget::InspectWidget(QWidget* parent) : QWidget(parent) {
    build_ui();
}

void InspectWidget::build_ui() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(8, 8, 8, 8);

    // Source bar
    auto* src_row = new QHBoxLayout();
    a_edit_ = new QLineEdit(this);
    a_edit_->setPlaceholderText("Image A (root:path or local file)");
    auto* browse_a = new QPushButton("A…", this);
    b_edit_ = new QLineEdit(this);
    b_edit_->setPlaceholderText("Image B (root:path or local file)");
    auto* browse_b = new QPushButton("B…", this);
    auto* load_btn = new QPushButton("Load", this);
    src_row->addWidget(new QLabel("A:", this));
    src_row->addWidget(a_edit_, 1);
    src_row->addWidget(browse_a);
    src_row->addWidget(new QLabel("B:", this));
    src_row->addWidget(b_edit_, 1);
    src_row->addWidget(browse_b);
    src_row->addWidget(load_btn);
    root->addLayout(src_row);

    // Mode & View bar
    auto* mode_row = new QHBoxLayout();
    mode_combo_ = new QComboBox(this);
    for (const auto& [m, label] : all_modes()) {
        mode_combo_->addItem(QString::fromStdString(label), QString::fromStdString(mode_id(m)));
    }
    auto* fit_btn = new QPushButton("Fit", this);
    auto* one_btn = new QPushButton("1:1", this);
    swipe_slider_ = new QSlider(Qt::Horizontal, this);
    swipe_slider_->setRange(0, 100);
    swipe_slider_->setValue(50);
    swipe_slider_->setMaximumWidth(180);
    gain_spin_ = new QSpinBox(this);
    gain_spin_->setRange(1, 16);
    gain_spin_->setValue(4);
    gain_spin_->setSuffix("x");

    mode_row->addWidget(new QLabel("Mode:", this));
    mode_row->addWidget(mode_combo_);
    mode_row->addWidget(fit_btn);
    mode_row->addWidget(one_btn);
    mode_row->addWidget(new QLabel("Swipe:", this));
    mode_row->addWidget(swipe_slider_);
    mode_row->addWidget(new QLabel("Diff gain:", this));
    mode_row->addWidget(gain_spin_);
    mode_row->addStretch(1);
    root->addLayout(mode_row);

    // Canvas
    canvas_ = new InspectCanvasWidget(this);
    root->addWidget(canvas_, 1);

    metrics_label_ = new QLabel("Load Image A and Image B to compare.", this);
    probe_label_ = new QLabel(this);
    root->addWidget(metrics_label_);
    root->addWidget(probe_label_);

    // Rating / verdict bar (rates Image B against Image A)
    auto* rate_row = new QHBoxLayout();
    score_combo_ = new QComboBox(this);
    const auto& labels = score_labels();
    for (size_t i = 0; i < labels.size(); ++i) {
        score_combo_->addItem(QString("%1 — %2").arg(i).arg(QString::fromStdString(labels[i])), static_cast<int>(i));
    }
    score_combo_->setCurrentIndex(2);
    note_edit_ = new QLineEdit(this);
    note_edit_->setPlaceholderText("Verdict note for B…");
    auto* keep_btn = new QPushButton("Keep B", this);
    auto* maybe_btn = new QPushButton("Maybe B", this);
    auto* reject_btn = new QPushButton("Reject B", this);
    rate_row->addWidget(new QLabel("Score:", this));
    rate_row->addWidget(score_combo_);
    rate_row->addWidget(note_edit_, 1);
    rate_row->addWidget(keep_btn);
    rate_row->addWidget(maybe_btn);
    rate_row->addWidget(reject_btn);
    root->addLayout(rate_row);

    status_label_ = new QLabel(this);
    root->addWidget(status_label_);
    status_strip_ = new rp::dashboard::common::ScreenStatusStrip(this);
    root->insertWidget(0, status_strip_);
    connect(status_strip_, &rp::dashboard::common::ScreenStatusStrip::retry_clicked, this,
            [this] { on_load_refs(); });

    blink_timer_ = new QTimer(this);
    blink_timer_->setInterval(500);
    connect(blink_timer_, &QTimer::timeout, canvas_, &InspectCanvasWidget::toggle_blink);

    connect(browse_a, &QPushButton::clicked, this, &InspectWidget::on_browse_a);
    connect(browse_b, &QPushButton::clicked, this, &InspectWidget::on_browse_b);
    connect(load_btn, &QPushButton::clicked, this, &InspectWidget::on_load_refs);
    connect(mode_combo_, qOverload<int>(&QComboBox::currentIndexChanged), this, [this]() {
        const auto m = parse_mode(mode_combo_->currentData().toString().toStdString()).value_or(Mode::Side);
        canvas_->set_mode(m);
        if (m == Mode::Blink) blink_timer_->start();
        else blink_timer_->stop();
    });
    connect(fit_btn, &QPushButton::clicked, canvas_, &InspectCanvasWidget::fit_to_viewport);
    connect(one_btn, &QPushButton::clicked, canvas_, &InspectCanvasWidget::zoom_actual);
    connect(swipe_slider_, &QSlider::valueChanged, this, [this](int v) {
        canvas_->set_swipe_ratio(static_cast<double>(v) / 100.0);
    });
    connect(gain_spin_, qOverload<int>(&QSpinBox::valueChanged), this, [this](int v) {
        canvas_->set_diff_gain(static_cast<double>(v));
    });
    connect(canvas_, &InspectCanvasWidget::metrics_updated, metrics_label_, &QLabel::setText);
    connect(canvas_, &InspectCanvasWidget::pixel_probed, probe_label_, &QLabel::setText);
    connect(keep_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("keep"); });
    connect(maybe_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("maybe"); });
    connect(reject_btn, &QPushButton::clicked, this, [this]() { on_submit_verdict("reject"); });
}

void InspectWidget::set_base_url(const std::string& origin, const std::string& auth_header) {
    base_origin_ = origin;
    auth_header_ = auth_header;
}

#if RP_INSPECT_HAS_API_CLIENT
void InspectWidget::set_api_client(rp::dashboard::ApiClient* api) {
    api_ = api;
    if (api_) {
        base_origin_ = api_->base_url().origin;
        auth_header_ = api_->auth().authorization_header;
    }
}
#endif

void InspectWidget::set_status(const QString& msg) {
    status_label_->setText(msg);
    emit status_message(msg);
}

void InspectWidget::load_local_pair(const QString& path_a, const QString& path_b) {
    a_edit_->setText(path_a);
    b_edit_->setText(path_b);
    ref_a_.reset();
    ref_b_.reset();
    img_a_.load(path_a);
    img_b_.load(path_b);
    canvas_->set_images(img_a_, img_b_);
    status_strip_->settle();
    set_status("Loaded local pair for Inspect.");
}

void InspectWidget::load_images_direct(const QImage& a, const QImage& b,
                                       const std::optional<InspectRef>& ref_a,
                                       const std::optional<InspectRef>& ref_b) {
    ref_a_ = ref_a;
    ref_b_ = ref_b;
    if (ref_a_) a_edit_->setText(QString::fromStdString(ref_text(*ref_a_)));
    if (ref_b_) b_edit_->setText(QString::fromStdString(ref_text(*ref_b_)));
    img_a_ = a;
    img_b_ = b;
    canvas_->set_images(img_a_, img_b_);
}

void InspectWidget::apply_navigation_params(const std::optional<InspectRef>& a,
                                            const std::optional<InspectRef>& b,
                                            const std::string& worktree) {
    worktree_ = worktree;
    int fetches = 0;
    if (a.has_value()) {
        ref_a_ = a;
        a_edit_->setText(QString::fromStdString(ref_text(*a)));
        ++fetches;
    }
    if (b.has_value()) {
        ref_b_ = b;
        b_edit_->setText(QString::fromStdString(ref_text(*b)));
        ++fetches;
    }
    if (fetches == 0) {
        in_flight_ = 0;
        status_strip_->set_empty(QStringLiteral("No comparison loaded"),
                                 QStringLiteral("Use Inspect from the Review or Gallery screen to "
                                                "open two images side by side here."));
        return;
    }
    status_strip_->set_loading(QStringLiteral("Loading images for comparison…"));
    in_flight_ += fetches;
    if (a.has_value()) fetch_ref(true, *a);
    if (b.has_value()) fetch_ref(false, *b);
}

void InspectWidget::reload_current() { apply_navigation_params(ref_a_, ref_b_, worktree_); }

void InspectWidget::set_mode(Mode mode) {
    canvas_->set_mode(mode);
    if (int idx = mode_combo_->findData(QString::fromStdString(mode_id(mode))); idx >= 0) {
        mode_combo_->blockSignals(true);
        mode_combo_->setCurrentIndex(idx);
        mode_combo_->blockSignals(false);
    }
}

void InspectWidget::fetch_ref(bool is_a, const InspectRef& ref) {
    QUrlQuery q;
    q.addQueryItem("root", QString::fromStdString(ref.root));
    q.addQueryItem("path", QString::fromStdString(ref.path));
    if (!worktree_.empty()) q.addQueryItem("worktree", QString::fromStdString(worktree_));
    const QString route = "/media/file?" + q.toString(QUrl::FullyEncoded);

    QPointer<InspectWidget> guard(this);
#if RP_INSPECT_HAS_API_CLIENT
    if (api_) {
        api_->get_bytes(route, [guard, is_a](const rp::dashboard::ApiResponse& r) {
            if (!guard) return;
            if (!r.ok) {
                guard->in_flight_ = 0;
                guard->set_status("Failed to fetch image: " + r.error);
                guard->status_strip_->set_error(QStringLiteral("Failed to fetch image: %1").arg(r.error));
                return;
            }
            QImage loaded;
            if (loaded.loadFromData(r.raw_body)) {
                if (is_a) guard->img_a_ = loaded;
                else guard->img_b_ = loaded;
                guard->canvas_->set_images(guard->img_a_, guard->img_b_);
                if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) guard->status_strip_->settle();
                guard->set_status(is_a ? "Loaded Image A." : "Loaded Image B.");
            } else if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) {
                guard->status_strip_->settle();
            }
        });
        return;
    }
#endif
    QNetworkRequest req(QUrl(QString::fromStdString(base_origin_) + route));
    if (!auth_header_.empty()) req.setRawHeader("Authorization", QByteArray::fromStdString(auth_header_));
    auto* reply = nam_.get(req);
    connect(reply, &QNetworkReply::finished, this, [guard, reply, is_a]() {
        const bool ok = (reply->error() == QNetworkReply::NoError);
        const QByteArray bytes = reply->readAll();
        const QString err = reply->errorString();
        reply->deleteLater();
        if (!guard) return;
        if (!ok) {
            guard->in_flight_ = 0;
            guard->status_strip_->set_error(QStringLiteral("Failed to fetch image: %1").arg(err));
            return;
        }
        QImage loaded;
        if (loaded.loadFromData(bytes)) {
            if (is_a) guard->img_a_ = loaded;
            else guard->img_b_ = loaded;
            guard->canvas_->set_images(guard->img_a_, guard->img_b_);
            if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) guard->status_strip_->settle();
        } else if (guard->in_flight_ > 0 && --guard->in_flight_ == 0) {
            guard->status_strip_->settle();
        }
    });
}

void InspectWidget::keyPressEvent(QKeyEvent* event) {
    if (event->key() == Qt::Key_BracketLeft) {
        const Mode next = next_mode(canvas_->mode(), -1);
        if (int idx = mode_combo_->findData(QString::fromStdString(mode_id(next))); idx >= 0) {
            mode_combo_->setCurrentIndex(idx);
        }
        return;
    }
    if (event->key() == Qt::Key_BracketRight) {
        const Mode next = next_mode(canvas_->mode(), 1);
        if (int idx = mode_combo_->findData(QString::fromStdString(mode_id(next))); idx >= 0) {
            mode_combo_->setCurrentIndex(idx);
        }
        return;
    }
    QWidget::keyPressEvent(event);
}

void InspectWidget::on_browse_a() {
    const QString f = QFileDialog::getOpenFileName(this, "Select Image A", QString(), "Images (*.png *.jpg *.jpeg *.webp)");
    if (!f.isEmpty()) {
        a_edit_->setText(f);
        ref_a_.reset();
        img_a_.load(f);
        canvas_->set_images(img_a_, img_b_);
    }
}

void InspectWidget::on_browse_b() {
    const QString f = QFileDialog::getOpenFileName(this, "Select Image B", QString(), "Images (*.png *.jpg *.jpeg *.webp)");
    if (!f.isEmpty()) {
        b_edit_->setText(f);
        ref_b_.reset();
        img_b_.load(f);
        canvas_->set_images(img_a_, img_b_);
    }
}

void InspectWidget::on_load_refs() {
    const std::string raw_a = a_edit_->text().trimmed().toStdString();
    const std::string raw_b = b_edit_->text().trimmed().toStdString();
    if (!raw_a.empty()) {
        if (auto r = parse_ref(raw_a)) {
            ref_a_ = r;
            fetch_ref(true, *r);
        } else {
            ref_a_.reset();
            img_a_.load(QString::fromStdString(raw_a));
        }
    }
    if (!raw_b.empty()) {
        if (auto r = parse_ref(raw_b)) {
            ref_b_ = r;
            fetch_ref(false, *r);
        } else {
            ref_b_.reset();
            img_b_.load(QString::fromStdString(raw_b));
        }
    }
    canvas_->set_images(img_a_, img_b_);
}

void InspectWidget::on_submit_verdict(const QString& verdict) {
    if (!ref_b_.has_value()) {
        set_status("Image B must be a media root ref (root:path) to save a verdict.");
        return;
    }
    const std::string note = rating_note(ref_a_, mode_id(canvas_->mode()), note_edit_->text().toStdString());
    QJsonObject payload;
    payload["root"] = QString::fromStdString(ref_b_->root);
    payload["path"] = QString::fromStdString(ref_b_->path);
    payload["verdict"] = verdict;
    payload["score"] = score_combo_->currentData().toInt();
    payload["note"] = QString::fromStdString(note);
    payload["watched_all"] = true;
    if (!worktree_.empty()) payload["worktree"] = QString::fromStdString(worktree_);

#if RP_INSPECT_HAS_API_CLIENT
    if (api_) {
        QPointer<InspectWidget> guard(this);
        api_->post_json("/media/verdict", payload, [guard, verdict](const rp::dashboard::ApiResponse& r) {
            if (!guard) return;
            if (!r.ok) guard->set_status("Verdict failed: " + r.error);
            else guard->set_status("Saved Inspect verdict (" + verdict + ") for Image B.");
        });
        return;
    }
#endif
    set_status("Verdict ready (" + verdict + ") — connect control API to save.");
}

#if RP_INSPECT_HAS_CORE_SCREEN
InspectScreen::InspectScreen(QWidget* parent) : parent_(parent) {}

rp::dashboard::ScreenDescriptor InspectScreen::descriptor() const {
    return {
        "inspect",
        "Inspect",
        "Art Review",
        "Compare two images: side-by-side, swipe, blink, difference heatmap, edges, and metrics",
    };
}

QWidget* InspectScreen::widget() {
    if (!widget_) widget_ = new InspectWidget(parent_);
    return widget_;
}

void InspectScreen::attach(const rp::dashboard::ScreenContext& ctx) {
    ctx_ = ctx;
    if (!widget_) widget_ = new InspectWidget(parent_);
#if RP_INSPECT_HAS_API_CLIENT
    widget_->set_api_client(ctx_.api);
#endif
    QObject::connect(widget_, &InspectWidget::status_message, widget_, [this](const QString& msg) {
        if (ctx_.set_status) ctx_.set_status(msg.toStdString());
    });
}

void InspectScreen::on_activated(const rp::dashboard::NavigationRequest& request) {
    if (!widget_) return;
#if RP_INSPECT_HAS_API_CLIENT
    if (ctx_.api) widget_->set_api_client(ctx_.api);
#endif
    std::string raw_a;
    std::string raw_b;
    std::string wt;
    if (auto it = request.params.find("a"); it != request.params.end()) raw_a = it->second;
    if (auto it = request.params.find("b"); it != request.params.end()) raw_b = it->second;
    if (auto it = request.params.find("worktree"); it != request.params.end()) wt = it->second;

    const std::optional<InspectRef> ra = raw_a.empty() ? std::nullopt : parse_ref(raw_a);
    const std::optional<InspectRef> rb = raw_b.empty() ? std::nullopt : parse_ref(raw_b);
    if (ra.has_value() || rb.has_value()) {
        widget_->apply_navigation_params(ra, rb, wt);
    } else if (!raw_a.empty() || !raw_b.empty()) {
        widget_->load_local_pair(QString::fromStdString(raw_a), QString::fromStdString(raw_b));
    } else {
        widget_->reload_current();
    }
}

void InspectScreen::on_deactivated() {}
#endif

}  // namespace rp::dashboard::inspect
