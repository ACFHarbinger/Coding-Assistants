#include "lightbox_dialog.hpp"

#include "screens/extract/options/options_model.hpp"

#include <QApplication>
#include <QClipboard>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QMovie>
#include <QPushButton>
#include <QScrollArea>
#include <QTransform>
#include <QVBoxLayout>
#include <QWheelEvent>

namespace rp::dashboard::extract {

LightboxDialog::LightboxDialog(QWidget* parent) : QDialog(parent) {
    // Image-Toolkit's ImagePreviewWindow is a real top-level Window (minimize /
    // maximize / close), not a modal dialog that traps the Extract tab.
    setWindowFlags(Qt::Window | Qt::WindowSystemMenuHint | Qt::WindowCloseButtonHint |
                   Qt::WindowMinimizeButtonHint | Qt::WindowMaximizeButtonHint);
    setWindowModality(Qt::NonModal);
    setWindowTitle("Frame preview");
    resize(1024, 720);

    auto* root = new QVBoxLayout(this);

    auto* toolbar = new QHBoxLayout();
    auto* prev_btn = new QPushButton("Prev", this);
    auto* next_btn = new QPushButton("Next", this);
    auto* zoom_out_btn = new QPushButton("Zoom -", this);
    auto* zoom_in_btn = new QPushButton("Zoom +", this);
    auto* fit_btn = new QPushButton("Fit", this);
    auto* one_btn = new QPushButton("1:1", this);
    auto* rot_ccw_btn = new QPushButton("Rotate CCW", this);
    auto* rot_cw_btn = new QPushButton("Rotate CW", this);
    auto* copy_img_btn = new QPushButton("Copy Image", this);
    auto* copy_path_btn = new QPushButton("Copy Path", this);
    auto* jump_btn = new QPushButton("Jump to Source", this);
    auto* fs_btn = new QPushButton("Fullscreen", this);
    auto* del_btn = new QPushButton("Delete", this);

    for (auto* b : {prev_btn, next_btn, zoom_out_btn, zoom_in_btn, fit_btn, one_btn,
                    rot_ccw_btn, rot_cw_btn, copy_img_btn, copy_path_btn, jump_btn, fs_btn, del_btn}) {
        toolbar->addWidget(b);
    }
    root->addLayout(toolbar);

    scroll_area_ = new QScrollArea(this);
    scroll_area_->setAlignment(Qt::AlignCenter);
    image_label_ = new QLabel(scroll_area_);
    image_label_->setAlignment(Qt::AlignCenter);
    scroll_area_->setWidget(image_label_);
    root->addWidget(scroll_area_, 1);

    info_label_ = new QLabel(this);
    root->addWidget(info_label_);

    connect(prev_btn, &QPushButton::clicked, this, [this]() { state_.prev(); load_current(); });
    connect(next_btn, &QPushButton::clicked, this, [this]() { state_.next(); load_current(); });
    connect(zoom_out_btn, &QPushButton::clicked, this, [this]() { state_.zoom_out(); render_pixmap(); });
    connect(zoom_in_btn, &QPushButton::clicked, this, [this]() { state_.zoom_in(); render_pixmap(); });
    connect(fit_btn, &QPushButton::clicked, this, [this]() { state_.zoom_fit(); render_pixmap(); });
    connect(one_btn, &QPushButton::clicked, this, [this]() { state_.zoom_1_to_1(); render_pixmap(); });
    connect(rot_ccw_btn, &QPushButton::clicked, this, [this]() { state_.rotate_ccw(); render_pixmap(); });
    connect(rot_cw_btn, &QPushButton::clicked, this, [this]() { state_.rotate_cw(); render_pixmap(); });
    connect(copy_img_btn, &QPushButton::clicked, this, &LightboxDialog::copy_current_image);
    connect(copy_path_btn, &QPushButton::clicked, this, &LightboxDialog::copy_current_path);
    connect(jump_btn, &QPushButton::clicked, this, [this]() {
        if (state_.current_index < items_.size() && items_[state_.current_index].t_ms.has_value()) {
            emit jump_to_source_time_requested(*items_[state_.current_index].t_ms);
        }
    });
    connect(fs_btn, &QPushButton::clicked, this, [this]() {
        state_.toggle_fullscreen();
        apply_fullscreen_state();
    });
    connect(del_btn, &QPushButton::clicked, this, [this]() {
        if (state_.current_index < items_.size()) {
            emit delete_item_requested(QString::fromStdString(items_[state_.current_index].path));
        }
    });
}

void LightboxDialog::open_items(const std::vector<GalleryItem>& items, size_t start_index) {
    items_ = items;
    state_.open(start_index, items_.size());
    load_current();
}

void LightboxDialog::apply_fullscreen_state() {
    if (state_.fullscreen) {
        showFullScreen();
    } else {
        showNormal();
    }
}

void LightboxDialog::keyPressEvent(QKeyEvent* event) {
    switch (event->key()) {
        case Qt::Key_Escape:
            if (state_.fullscreen) {
                state_.toggle_fullscreen();
                apply_fullscreen_state();
                return;
            }
            close();
            return;
        case Qt::Key_Right:
            state_.next();
            load_current();
            return;
        case Qt::Key_Left:
            state_.prev();
            load_current();
            return;
        case Qt::Key_Plus:
        case Qt::Key_Equal:
            state_.zoom_in();
            render_pixmap();
            return;
        case Qt::Key_Minus:
            state_.zoom_out();
            render_pixmap();
            return;
        case Qt::Key_0:
            state_.zoom_fit();
            render_pixmap();
            return;
        case Qt::Key_1:
            state_.zoom_1_to_1();
            render_pixmap();
            return;
        case Qt::Key_R:
            if (event->modifiers() & Qt::ShiftModifier) state_.rotate_ccw();
            else state_.rotate_cw();
            render_pixmap();
            return;
        case Qt::Key_F:
        case Qt::Key_F11:
            state_.toggle_fullscreen();
            apply_fullscreen_state();
            return;
        case Qt::Key_Delete:
            if (state_.current_index < items_.size()) {
                emit delete_item_requested(QString::fromStdString(items_[state_.current_index].path));
            }
            return;
        default:
            break;
    }
    QDialog::keyPressEvent(event);
}

void LightboxDialog::wheelEvent(QWheelEvent* event) {
    if (event->angleDelta().y() > 0) {
        state_.zoom_in();
    } else if (event->angleDelta().y() < 0) {
        state_.zoom_out();
    } else {
        QDialog::wheelEvent(event);
        return;
    }
    render_pixmap();
    event->accept();
}

void LightboxDialog::resizeEvent(QResizeEvent* event) {
    QDialog::resizeEvent(event);
    if (state_.fit_to_view) render_pixmap();
}

void LightboxDialog::load_current() {
    if (movie_) {
        movie_->stop();
        image_label_->setMovie(nullptr);
        delete movie_;
        movie_ = nullptr;
    }
    if (items_.empty() || state_.current_index >= items_.size()) {
        source_pixmap_ = QPixmap();
        image_label_->setText("No image");
        info_label_->clear();
        return;
    }
    const auto& item = items_[state_.current_index];
    const QString qpath = QString::fromStdString(item.path);
    source_pixmap_.load(qpath);
    setWindowTitle(QString("Frame Lightbox — %1 (%2/%3)")
                       .arg(QString::fromStdString(item.name), QString::number(state_.current_index + 1),
                            QString::number(items_.size())));
    if (item.extension() == "gif") {
        movie_ = new QMovie(qpath, QByteArray(), this);
        if (movie_->isValid()) {
            image_label_->setMovie(movie_);
            movie_->start();
            image_label_->resize(source_pixmap_.isNull() ? QSize(480, 360) : source_pixmap_.size());
            info_label_->setText(
                QString("%1 / %2 · %3 · GIF animation (%4x%5)")
                    .arg(state_.current_index + 1)
                    .arg(items_.size())
                    .arg(QString::fromStdString(item.name), QString::number(source_pixmap_.width()),
                         QString::number(source_pixmap_.height())));
            return;
        }
        delete movie_;
        movie_ = nullptr;
    }
    render_pixmap();
}

void LightboxDialog::render_pixmap() {
    if (items_.empty() || state_.current_index >= items_.size()) return;
    const auto& item = items_[state_.current_index];

    if (source_pixmap_.isNull()) {
        image_label_->setPixmap(QPixmap());
        image_label_->setText("Unable to load: " + QString::fromStdString(item.path));
    } else {
        QPixmap px = source_pixmap_;
        if (state_.rotation_deg != 0) {
            QTransform tf;
            tf.rotate(state_.rotation_deg);
            px = px.transformed(tf, Qt::SmoothTransformation);
        }
        if (state_.fit_to_view) {
            const QSize avail = scroll_area_->viewport()->size() - QSize(16, 16);
            if (avail.width() > 16 && avail.height() > 16) {
                px = px.scaled(avail, Qt::KeepAspectRatio, Qt::SmoothTransformation);
            }
        } else {
            const QSize target(
                std::max(1, static_cast<int>(px.width() * state_.zoom)),
                std::max(1, static_cast<int>(px.height() * state_.zoom)));
            px = px.scaled(target, Qt::KeepAspectRatio, Qt::SmoothTransformation);
        }
        image_label_->setPixmap(px);
        image_label_->resize(px.size());
    }

    QString meta = QString("%1 / %2 · %3 · %4x%5 · %6 · rot %7°")
                       .arg(state_.current_index + 1)
                       .arg(items_.size())
                       .arg(QString::fromStdString(item.name), QString::number(source_pixmap_.width()),
                            QString::number(source_pixmap_.height()),
                            state_.fit_to_view
                                ? QString("Fit")
                                : QString("%1%").arg(static_cast<int>(state_.zoom * 100)),
                            QString::number(state_.rotation_deg));
    if (item.t_ms.has_value()) {
        meta += " · @ " + QString::fromStdString(format_time_ms(*item.t_ms));
    }
    info_label_->setText(meta);
}

void LightboxDialog::copy_current_image() {
    if (!source_pixmap_.isNull() && QApplication::clipboard()) {
        QApplication::clipboard()->setPixmap(source_pixmap_);
    }
}

void LightboxDialog::copy_current_path() {
    if (state_.current_index < items_.size() && QApplication::clipboard()) {
        QApplication::clipboard()->setText(QString::fromStdString(items_[state_.current_index].path));
    }
}

}  // namespace rp::dashboard::extract
