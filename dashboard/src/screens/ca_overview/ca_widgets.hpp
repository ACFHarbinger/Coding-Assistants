#pragma once

// Small widget builders shared by the ca-overview and ca-ops screens. They use the object names the
// theme stylesheet already styles (statCard, statValue, statCaption, statSub, mutedLabel),
// so nothing here sets a colour. Header-only Qt.

#include <QAbstractItemView>
#include <QFont>
#include <QFrame>
#include <QHeaderView>
#include <QLabel>
#include <QStringList>
#include <QTableWidget>
#include <QTableWidgetItem>
#include <QVBoxLayout>
#include <QWidget>

#include <string>

namespace rp::dashboard::ca_overview_ops {

inline QString qs(const std::string& text) { return QString::fromStdString(text); }

inline QLabel* card_title(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  QFont f = label->font();
  f.setBold(true);
  label->setFont(f);
  return label;
}

inline QLabel* muted_label(QWidget* parent, const QString& text) {
  auto* label = new QLabel(text, parent);
  label->setObjectName("mutedLabel");
  label->setWordWrap(true);
  return label;
}

// A card frame with a bold title; returns the frame and its layout.
inline QFrame* make_card(QWidget* parent, const QString& title, QVBoxLayout** layout_out) {
  auto* card = new QFrame(parent);
  card->setObjectName("statCard");
  card->setFrameShape(QFrame::StyledPanel);
  auto* layout = new QVBoxLayout(card);
  if (!title.isEmpty()) layout->addWidget(card_title(card, title));
  if (layout_out) *layout_out = layout;
  return card;
}

// A read-only, row-selecting table with the given headers; the last column stretches.
inline QTableWidget* make_table(QWidget* parent, const QStringList& headers, const char* object_name) {
  auto* table = new QTableWidget(0, headers.size(), parent);
  table->setObjectName(object_name);
  table->setHorizontalHeaderLabels(headers);
  table->horizontalHeader()->setStretchLastSection(true);
  table->horizontalHeader()->setSectionResizeMode(QHeaderView::Interactive);
  table->verticalHeader()->setVisible(false);
  table->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table->setSelectionBehavior(QAbstractItemView::SelectRows);
  table->setSelectionMode(QAbstractItemView::SingleSelection);
  table->setWordWrap(false);
  return table;
}

inline QTableWidgetItem* cell(const std::string& text) {
  auto* item = new QTableWidgetItem(qs(text));
  item->setToolTip(qs(text));
  return item;
}

// Right-aligned, for numbers.
inline QTableWidgetItem* num_cell(const std::string& text) {
  auto* item = cell(text);
  item->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
  return item;
}

// Sizes every column but the last to its contents, capped at `max_width` pixels.
inline void fit_columns(QTableWidget* table, int max_width = 320) {
  for (int col = 0; col + 1 < table->columnCount(); ++col) {
    table->resizeColumnToContents(col);
    if (table->columnWidth(col) > max_width) table->setColumnWidth(col, max_width);
  }
}

}  // namespace rp::dashboard::ca_overview_ops
