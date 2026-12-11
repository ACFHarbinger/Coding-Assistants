#pragma once

// Small Qt pieces the S2 Agents screens share. Header-only, no Q_OBJECT. Colours come
// from the app stylesheet (core/theme.cpp) through object names and properties:
// QFrame#offlineBanner for a refusal or error, QPushButton#statusPill[pillTone=...] for a
// status badge, QLabel#mutedLabel / #statCaption / #statValue for text.

#include <QFont>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QString>
#include <QStyle>
#include <QVBoxLayout>

#include "screens/ca_tasks/ca_reply.hpp"

namespace rp::dashboard::ca_work {

// A banner for a failed reply. Hidden while empty; the text is selectable so a 403
// message can be copied. A read that succeeds clears it only with clear_since(), so a
// write's refusal that lands while a background read is out is not wiped by that read.
class ProblemBanner {
 public:
  ProblemBanner() = default;  // build later with ProblemBanner(parent)
  explicit ProblemBanner(QWidget* parent) {
    frame_ = new QFrame(parent);
    frame_->setObjectName(QStringLiteral("offlineBanner"));
    auto* row = new QHBoxLayout(frame_);
    row->setContentsMargins(10, 6, 10, 6);
    label_ = new QLabel(frame_);
    label_->setObjectName(QStringLiteral("caProblemText"));
    label_->setWordWrap(true);
    label_->setTextInteractionFlags(Qt::TextSelectableByMouse);
    row->addWidget(label_, 1);
    frame_->hide();
  }

  QFrame* frame() const { return frame_; }
  QLabel* label() const { return label_; }
  QString text() const { return !frame_ || frame_->isHidden() ? QString() : label_->text(); }

  void show_text(const QString& text) {
    label_->setText(text);
    frame_->setVisible(!text.isEmpty());
    ++shown_;
  }
  void show_reply(int status, const QString& server_error, const QString& transport_error) {
    show_text(QString::fromStdString(
        describe_reply(status, server_error.toStdString(), transport_error.toStdString()).text));
  }
  void clear() { show_text(QString()); }

  // Take before sending a read; after it succeeds, clear_since(mark) clears the banner only
  // when nothing was shown in between.
  int mark() const { return shown_; }
  void clear_since(int mark) {
    if (shown_ == mark) clear();
  }

 private:
  QFrame* frame_ = nullptr;
  QLabel* label_ = nullptr;
  int shown_ = 0;
};

// A flat, themed badge: tone is "ok", "warn", "error" or "muted".
inline QPushButton* make_pill(QWidget* parent) {
  auto* pill = new QPushButton(parent);
  pill->setObjectName(QStringLiteral("statusPill"));
  pill->setFocusPolicy(Qt::NoFocus);
  pill->setFlat(true);
  return pill;
}

inline void set_pill(QPushButton* pill, const QString& text, const QString& tone) {
  pill->setText(text);
  pill->setProperty("pillTone", tone);
  pill->style()->unpolish(pill);
  pill->style()->polish(pill);
}

inline QLabel* bold_label(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setStyleSheet(QStringLiteral("background: transparent;"));  // sits on themed frames
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

inline QLabel* muted_label(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName(QStringLiteral("mutedLabel"));
  label->setWordWrap(true);
  return label;
}

// A small stat tile (caption over a value) on a themed QFrame#pipelineRow.
struct StatTile {
  QFrame* frame = nullptr;
  QLabel* value = nullptr;
  QLabel* caption = nullptr;
};

inline StatTile make_stat(QWidget* parent, const QString& caption) {
  StatTile tile;
  tile.frame = new QFrame(parent);
  tile.frame->setObjectName(QStringLiteral("pipelineRow"));
  auto* col = new QVBoxLayout(tile.frame);
  col->setContentsMargins(10, 6, 10, 6);
  col->setSpacing(0);
  tile.caption = new QLabel(caption, tile.frame);
  tile.caption->setObjectName(QStringLiteral("statCaption"));
  tile.value = new QLabel(QStringLiteral("-"), tile.frame);
  tile.value->setObjectName(QStringLiteral("statValue"));
  col->addWidget(tile.caption);
  col->addWidget(tile.value);
  return tile;
}

}  // namespace rp::dashboard::ca_work
