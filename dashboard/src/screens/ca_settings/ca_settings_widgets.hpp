#pragma once

// Small widget builders for the ca-settings tabs. Colours come from the theme stylesheet
// (statCard, mutedLabel, statusPill with pillTone) or ca_tone.hpp, never from literals.
// Header-only Qt.

#include <QFont>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QPushButton>
#include <QScrollBar>
#include <QStyle>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QWidget>

#include <algorithm>
#include <string>

#include "screens/ca_overview/ca_widgets.hpp"
#include "screens/ca_settings/ca_settings_core.hpp"

namespace rp::dashboard::ca_settings {

using ca_overview_ops::card_title;
using ca_overview_ops::make_card;
using ca_overview_ops::muted_label;
using ca_overview_ops::qs;

inline void repolish(QWidget* widget) {
  widget->style()->unpolish(widget);
  widget->style()->polish(widget);
}

// A theme pill (QPushButton#statusPill). `tone` is the stylesheet's pillTone: "ok", "warn",
// "error", "muted", or "" for the plain text colour.
inline void set_pill_tone(QPushButton* pill, const char* tone) {
  pill->setProperty("pillTone", QString::fromLatin1(tone));
  repolish(pill);
}

inline QPushButton* make_pill(QWidget* parent, const char* object_name = nullptr) {
  auto* pill = new QPushButton(parent);
  pill->setObjectName("statusPill");
  if (object_name) pill->setProperty("caSettingsName", QString::fromLatin1(object_name));
  pill->setFocusPolicy(Qt::NoFocus);
  pill->setCursor(Qt::ArrowCursor);
  pill->hide();
  return pill;
}

// "Workspace Override" (plain) or "Inherited" (muted); shown only when `visible`.
inline void set_status_pill(QPushButton* pill, const std::string& status, bool visible) {
  pill->setText(qs(status_pill_text(status)));
  set_pill_tone(pill, status == "override" ? "" : "muted");
  pill->setVisible(visible);
}

// One button of a segmented choice (scope, sandbox level): a theme pill, the selected one in
// the "ok" tone and the others muted.
inline QPushButton* make_segment(QWidget* parent, const QString& text) {
  auto* button = new QPushButton(text, parent);
  button->setObjectName("statusPill");
  button->setCheckable(true);
  set_pill_tone(button, "muted");
  return button;
}

inline void set_segment(QPushButton* button, bool selected) {
  button->setChecked(selected);
  set_pill_tone(button, selected ? "ok" : "muted");
}

// A danger-zone button: the theme pill style in the error (red) or warn (amber) tone.
inline QPushButton* make_tone_button(QWidget* parent, const QString& text, bool red) {
  auto* button = new QPushButton(text, parent);
  button->setObjectName("statusPill");
  set_pill_tone(button, red ? "error" : "warn");
  return button;
}

// One FieldRow of shared.tsx: a bold label (with an optional pill after it), a muted hint, and a
// row for the controls, which is returned.
inline QHBoxLayout* add_field(QVBoxLayout* layout, QWidget* parent, const QString& label, const QString& hint,
                              QPushButton** pill_out = nullptr) {
  auto* head = new QHBoxLayout();
  auto* name = new QLabel(label, parent);
  QFont f = name->font();
  f.setBold(true);
  name->setFont(f);
  head->addWidget(name);
  if (pill_out) {
    *pill_out = make_pill(parent);
    head->addWidget(*pill_out);
  }
  head->addStretch(1);
  layout->addLayout(head);
  if (!hint.isEmpty()) layout->addWidget(muted_label(parent, hint));
  auto* controls = new QHBoxLayout();
  layout->addLayout(controls);
  layout->addSpacing(6);
  return controls;
}

// Sizes a table to its header and rows (at least one row, at most `max_rows`), so a short list
// leaves no empty pane and a long one scrolls inside the table.
inline void fit_rows(QTableWidget* table, int max_rows) {
  // Long cells elide (their full text is the tooltip) rather than add a scrollbar that would
  // cover the last row.
  table->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  int rows = std::max(1, std::min(table->rowCount(), max_rows));
  int height = table->horizontalHeader()->height() + 2 * table->frameWidth() + 4;
  for (int r = 0; r < rows; ++r) height += r < table->rowCount() ? table->rowHeight(r) : 30;
  table->setMinimumHeight(height);
  table->setMaximumHeight(height);
}

// A "Label: value" row of a grid; returns the value label.
inline QLabel* add_grid_value(QGridLayout* grid, QWidget* parent, int row, const QString& label) {
  auto* name = new QLabel(label, parent);
  name->setObjectName("mutedLabel");
  auto* value = new QLabel(parent);
  value->setTextInteractionFlags(Qt::TextSelectableByMouse);
  value->setWordWrap(true);
  grid->addWidget(name, row, 0, Qt::AlignTop);
  grid->addWidget(value, row, 1);
  return value;
}

}  // namespace rp::dashboard::ca_settings
