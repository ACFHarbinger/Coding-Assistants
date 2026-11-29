#include "dashboard/screens/atlas/shell/atlas_completeness_card.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

namespace rp::dashboard::atlas_shell {

AtlasCompletenessCard::AtlasCompletenessCard(QWidget* parent) : QFrame(parent) {
  setObjectName(QStringLiteral("atlasCompletenessCard"));
  setFrameShape(QFrame::StyledPanel);
  setMinimumWidth(0);
  setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  setStyleSheet(QStringLiteral(
      "QFrame#atlasCompletenessCard { background: #211611; border: 1px solid #593e2e; "
      "border-radius: 10px; }"));

  auto* root = new QVBoxLayout(this);
  root->setContentsMargins(10, 8, 10, 8);
  root->setSpacing(6);

  header_btn_ = new QPushButton(QStringLiteral("▾ What's missing"), this);
  header_btn_->setObjectName(QStringLiteral("atlasCompletenessHeaderBtn"));
  header_btn_->setCursor(Qt::PointingHandCursor);
  header_btn_->setMinimumWidth(0);
  header_btn_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
  header_btn_->setStyleSheet(QStringLiteral(
      "QPushButton { background: transparent; border: none; text-align: left; "
      "color: #f6d37b; font-weight: bold; font-size: 12px; padding: 2px 0; }"
      "QPushButton:hover { color: #fce8b2; }"));
  connect(header_btn_, &QPushButton::clicked, this, [this]() { set_expanded(!expanded_); });
  root->addWidget(header_btn_);

  body_widget_ = new QWidget(this);
  body_widget_->setMinimumWidth(0);
  body_widget_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
  rows_layout_ = new QVBoxLayout(body_widget_);
  rows_layout_->setContentsMargins(0, 0, 0, 0);
  rows_layout_->setSpacing(4);
  root->addWidget(body_widget_);
}

void AtlasCompletenessCard::set_completeness(const EntityCompleteness& data) {
  data_ = data;
  rebuild_rows();
}

void AtlasCompletenessCard::clear() {
  data_ = {};
  clear_rows();
  if (header_btn_) header_btn_->setText(QStringLiteral("▾ What's missing"));
}

void AtlasCompletenessCard::set_expanded(bool expanded) {
  expanded_ = expanded;
  if (body_widget_) body_widget_->setVisible(expanded_);
  const QString chevron = expanded_ ? QStringLiteral("▾ ") : QStringLiteral("▸ ");
  if (header_btn_) {
    header_btn_->setText(chevron + QString::fromStdString(format_completeness_header(data_)));
  }
}

QString AtlasCompletenessCard::header_text() const {
  return header_btn_ ? header_btn_->text() : QString{};
}

void AtlasCompletenessCard::clear_rows() {
  if (!rows_layout_) return;
  while (QLayoutItem* item = rows_layout_->takeAt(0)) {
    if (QWidget* w = item->widget()) {
      w->hide();
      w->setParent(nullptr);
      w->deleteLater();
    }
    delete item;
  }
  rendered_rows_ = 0;
}

void AtlasCompletenessCard::rebuild_rows() {
  clear_rows();
  const QString chevron = expanded_ ? QStringLiteral("▾ ") : QStringLiteral("▸ ");
  if (header_btn_) {
    const QString hdr = chevron + QString::fromStdString(format_completeness_header(data_));
    header_btn_->setText(hdr);
    const QString hdr_color =
        (data_.applicable_count > 0 && data_.missing_count == 0 && data_.pending_count == 0)
            ? QStringLiteral("#8ae6c1")
            : QStringLiteral("#f6d37b");
    header_btn_->setStyleSheet(
        QStringLiteral("QPushButton { background: transparent; border: none; text-align: left; "
                       "color: %1; font-weight: bold; font-size: 12px; padding: 2px 0; }"
                       "QPushButton:hover { color: #fce8b2; }")
            .arg(hdr_color));
  }

  for (const auto& item : data_.items) {
    if (item.status == CompletenessStatus::NotApplicable) continue;
    ++rendered_rows_;

    auto* row = new QFrame(body_widget_);
    row->setMinimumWidth(0);
    row->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    const bool is_missing = (item.status == CompletenessStatus::Missing);
    const bool is_present = (item.status == CompletenessStatus::Present);

    const QString row_bg = is_missing ? QStringLiteral("#231610") : QStringLiteral("#18100c");
    const QString row_border =
        is_missing ? QStringLiteral("1px dashed #8c5a2b") : QStringLiteral("1px solid #3c2a1f");
    row->setStyleSheet(
        QStringLiteral("QFrame { background: %1; border: %2; border-radius: 6px; }")
            .arg(row_bg, row_border));

    auto* hlay = new QHBoxLayout(row);
    hlay->setContentsMargins(7, 5, 7, 5);
    hlay->setSpacing(7);

    const QString glyph = is_present ? QStringLiteral("✓")
                                     : (is_missing ? QStringLiteral("○") : QStringLiteral("…"));
    const QString glyph_color =
        is_present ? QStringLiteral("#7ce2b6")
                   : (is_missing ? QStringLiteral("#f7ba74") : QStringLiteral("#9c8a7a"));
    auto* icon_lbl = new QLabel(glyph, row);
    icon_lbl->setFixedWidth(14);
    icon_lbl->setAlignment(Qt::AlignHCenter | Qt::AlignTop);
    icon_lbl->setStyleSheet(
        QStringLiteral("QLabel { background: transparent; border: none; color: %1; "
                       "font-weight: bold; font-size: 13px; }")
            .arg(glyph_color));
    hlay->addWidget(icon_lbl, 0, Qt::AlignTop);

    auto* text_col = new QVBoxLayout();
    text_col->setContentsMargins(0, 0, 0, 0);
    text_col->setSpacing(1);

    auto* title_lbl = new QLabel(QString::fromStdString(item.label), row);
    title_lbl->setWordWrap(true);
    title_lbl->setMinimumWidth(0);
    title_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    title_lbl->setStyleSheet(QStringLiteral(
        "QLabel { background: transparent; border: none; color: #f2e5d5; "
        "font-weight: bold; font-size: 11px; }"));
    text_col->addWidget(title_lbl);

    auto* detail_lbl = new QLabel(QString::fromStdString(item.detail), row);
    detail_lbl->setWordWrap(true);
    detail_lbl->setMinimumWidth(0);
    detail_lbl->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Minimum);
    const QString det_color = is_missing ? QStringLiteral("#f3c692") : QStringLiteral("#baa794");
    detail_lbl->setStyleSheet(
        QStringLiteral("QLabel { background: transparent; border: none; color: %1; "
                       "font-size: 10px; }")
            .arg(det_color));
    text_col->addWidget(detail_lbl);
    hlay->addLayout(text_col, 1);

    if (item.has_open_source()) {
      auto* open_btn = new QPushButton(QStringLiteral("Open Source"), row);
      open_btn->setObjectName(QStringLiteral("atlasCompletenessOpenSourceBtn"));
      open_btn->setCursor(Qt::PointingHandCursor);
      open_btn->setFixedHeight(20);
      open_btn->setStyleSheet(QStringLiteral(
          "QPushButton { background: #261b15; color: #d9c6b2; border: 1px solid #593e2e; "
          "border-radius: 4px; padding: 0 7px; font-size: 10px; }"
          "QPushButton:hover { border-color: #f6d37b; color: #f6d37b; }"));
      const QString file = QString::fromStdString(item.open_file);
      const QString anchor = QString::fromStdString(item.open_anchor);
      const int line = item.open_line;
      connect(open_btn, &QPushButton::clicked, this,
              [this, file, anchor, line]() { emit open_source_requested(file, anchor, line); });
      hlay->addWidget(open_btn, 0, Qt::AlignVCenter);
    }

    rows_layout_->addWidget(row);
  }

  if (body_widget_) body_widget_->setVisible(expanded_);
}

}  // namespace rp::dashboard::atlas_shell
