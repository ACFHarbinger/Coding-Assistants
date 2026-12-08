#pragma once

// Small widgets and table helpers shared by the Cast views.

#include <QComboBox>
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

// A combo box that the wheel never changes: scrolling past it scrolls the page it is on.
// Its open list and the keyboard work as usual.
class PickerBox : public QComboBox {
 public:
  explicit PickerBox(QWidget* parent = nullptr);

 protected:
  void wheelEvent(QWheelEvent* event) override;
};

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
// A line inside the table while it has no rows; empty `none` shows nothing.
void note_empty(QTableWidget* table, const QString& none);
QString empty_note(const QTableWidget* table);  // the line on show, if any
// For a table whose last column holds long text: it wraps into the room the other columns
// leave and never gets narrower than `min_width` (the table then scrolls sideways).
// With `whole`, the table is as tall as its rows.
void wrap_last_column(QTableWidget* table, int min_width, bool whole = false);
void refit_wrapped(QTableWidget* table);  // after the rows change; else does nothing

// Moving to a cell or item picks its character; Enter or double click opens it.
void wire_selection(QTableWidget* table, ViewBase* view);
void wire_selection(QTreeWidget* tree, ViewBase* view);

void highlight_rows(QTableWidget* table, const QString& selected);
void highlight_items(QTreeWidget* tree, const QString& selected);

}  // namespace rp::dashboard::cast
