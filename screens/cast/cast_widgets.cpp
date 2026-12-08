#include "dashboard/screens/cast/cast_widgets.hpp"

#include <QHeaderView>
#include <QLabel>
#include <QPainter>
#include <QPixmap>
#include <QScrollArea>
#include <QTableWidget>
#include <QTreeWidget>
#include <QTreeWidgetItemIterator>
#include <QVBoxLayout>

#include <algorithm>

#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

namespace rp::dashboard::cast {

QLabel* heading(const QString& text, QWidget* parent) {
  auto* label = new QLabel(text, parent);
  QFont font = label->font();
  font.setBold(true);
  label->setFont(font);
  return label;
}

QLabel* muted_label(const QString& text, QWidget* parent) {
  auto* label = new QLabel(text, parent);
  label->setObjectName(QStringLiteral("mutedLabel"));
  label->setTextFormat(Qt::PlainText);
  label->setWordWrap(true);
  return label;
}

QWidget* section(const QString& title, QWidget* parent, QVBoxLayout** body) {
  auto* box = new QWidget(parent);
  auto* layout = new QVBoxLayout(box);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->setSpacing(4);
  layout->addWidget(heading(title, box));
  *body = layout;
  return box;
}

QScrollArea* scroll_page(QWidget* content, QWidget* parent) {
  auto* area = new QScrollArea(parent);
  area->setWidgetResizable(true);
  area->setFrameShape(QFrame::NoFrame);
  area->setWidget(content);
  return area;
}

QTableWidget* make_table(const QStringList& headers, const QString& name, QWidget* parent) {
  auto* table = new QTableWidget(0, static_cast<int>(headers.size()), parent);
  table->setObjectName(name);
  table->setAccessibleName(name);
  table->setHorizontalHeaderLabels(headers);
  table->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table->setSelectionMode(QAbstractItemView::SingleSelection);
  table->setTabKeyNavigation(false);  // Tab leaves the table
  table->setWordWrap(false);
  table->verticalHeader()->setVisible(false);
  table->verticalHeader()->setDefaultSectionSize(table->fontMetrics().height() + 10);
  table->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
  table->horizontalHeader()->setStretchLastSection(true);
  table->horizontalHeader()->setHighlightSections(false);
  return table;
}

QTableWidgetItem* cell(const QString& text, const QString& id, const QString& tip) {
  auto* item = new QTableWidgetItem(text);
  item->setData(kIdRole, id);
  item->setToolTip(tip.isEmpty() ? text : tip);
  return item;
}

QIcon swatch_icon(const QString& hex) {
  if (hex.isEmpty()) return {};
  QPixmap pixmap(12, 12);
  pixmap.fill(QColor(0x8a, 0x8a, 0x8a));
  QPainter painter(&pixmap);
  painter.fillRect(1, 1, 10, 10, QColor(hex));
  painter.end();
  return QIcon(pixmap);
}

void set_swatch(QTableWidgetItem* item, const QString& word,
                const QMap<QString, QString>& swatches) {
  const QString hex = swatch_for(word, swatches);
  if (!hex.isEmpty()) item->setIcon(swatch_icon(hex));
}

void fit_rows(QTableWidget* table, int rows) {
  const int shown = std::max(1, std::min(rows, table->rowCount()));
  const int row = table->verticalHeader()->defaultSectionSize();
  table->setMinimumHeight(table->horizontalHeader()->sizeHint().height() + shown * row + 20);
}

void wire_selection(QTableWidget* table, ViewBase* view) {
  auto pick = [view](QTableWidgetItem* item) {
    const QString id = item ? item->data(kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_picked(id);
  };
  QObject::connect(table, &QTableWidget::currentItemChanged, view,
                   [pick](QTableWidgetItem* current, QTableWidgetItem*) { pick(current); });
  QObject::connect(table, &QTableWidget::itemClicked, view, pick);
  QObject::connect(table, &QTableWidget::itemActivated, view, [view](QTableWidgetItem* item) {
    const QString id = item ? item->data(kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_opened(id);
  });
}

void wire_selection(QTreeWidget* tree, ViewBase* view) {
  auto pick = [view](QTreeWidgetItem* item) {
    const QString id = item ? item->data(0, kIdRole).toString() : QString();
    if (!id.isEmpty()) emit view->character_picked(id);
  };
  QObject::connect(tree, &QTreeWidget::currentItemChanged, view,
                   [pick](QTreeWidgetItem* current, QTreeWidgetItem*) { pick(current); });
  QObject::connect(tree, &QTreeWidget::itemClicked, view,
                   [pick](QTreeWidgetItem* item, int) { pick(item); });
  QObject::connect(tree, &QTreeWidget::itemActivated, view,
                   [view](QTreeWidgetItem* item, int) {
                     const QString id = item ? item->data(0, kIdRole).toString() : QString();
                     if (!id.isEmpty()) emit view->character_opened(id);
                   });
}

void highlight_rows(QTableWidget* table, const QString& selected) {
  const QColor tint = selection_tint(theme_colors(table));
  for (int row = 0; row < table->rowCount(); ++row) {
    bool match = false;
    for (int column = 0; column < table->columnCount(); ++column) {
      const auto* item = table->item(row, column);
      match = match || (item && matches_selection(selected, item->data(kIdRole).toString()));
    }
    for (int column = 0; column < table->columnCount(); ++column) {
      auto* item = table->item(row, column);
      if (!item) continue;
      QFont font = table->font();
      font.setBold(match);
      item->setFont(font);
      item->setBackground(match ? QBrush(tint) : QBrush());
    }
  }
}

void highlight_items(QTreeWidget* tree, const QString& selected) {
  const QColor tint = selection_tint(theme_colors(tree));
  for (QTreeWidgetItemIterator it(tree); *it; ++it) {
    const bool match = matches_selection(selected, (*it)->data(0, kIdRole).toString());
    QFont font = tree->font();
    font.setBold(match);
    (*it)->setFont(0, font);
    (*it)->setBackground(0, match ? QBrush(tint) : QBrush());
  }
}

}  // namespace rp::dashboard::cast
