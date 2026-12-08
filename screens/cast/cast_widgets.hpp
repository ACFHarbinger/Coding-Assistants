#pragma once

// Small widgets and table helpers shared by the Cast views.

#include <QIcon>
#include <QMap>
#include <QScrollArea>
#include <QString>
#include <QStringList>

#include "dashboard/screens/cast/cast_theme.hpp"

class QLabel;
class QTableWidget;
class QTableWidgetItem;
class QTreeWidget;
class QVBoxLayout;

namespace rp::dashboard::cast {

class ViewBase;

// Item data: the character a cell or tree item stands for.
inline constexpr int kIdRole = Qt::UserRole + 1;

QLabel* heading(const QString& text, QWidget* parent);
QLabel* muted_label(const QString& text, QWidget* parent);
// A titled column: heading above whatever the caller adds.
QWidget* section(const QString& title, QWidget* parent, QVBoxLayout** body);
QScrollArea* scroll_page(QWidget* content, QWidget* parent);

QTableWidget* make_table(const QStringList& headers, const QString& name, QWidget* parent);
QTableWidgetItem* cell(const QString& text, const QString& id = {}, const QString& tip = {});
// A colour square with an outline, so black and white show on every theme.
QIcon swatch_icon(const QString& hex);
// Marks the cell with the colour of its word; words without a swatch stay plain.
void set_swatch(QTableWidgetItem* item, const QString& word,
                const QMap<QString, QString>& swatches);
// Height that shows `rows` rows (all of them when there are fewer).
void fit_rows(QTableWidget* table, int rows);

// Moving to a cell or item picks its character; Enter or double click opens it.
void wire_selection(QTableWidget* table, ViewBase* view);
void wire_selection(QTreeWidget* tree, ViewBase* view);

void highlight_rows(QTableWidget* table, const QString& selected);
void highlight_items(QTreeWidget* tree, const QString& selected);

}  // namespace rp::dashboard::cast
