#pragma once

// Base of the painted charts: marks with tooltips, mouse and keyboard access, and
// the shared character selection.
//
// Keys: arrows move between marks, Space selects, Enter opens the profile.

#include <QMap>
#include <QRectF>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <vector>

#include "dashboard/screens/cast/cast_theme.hpp"

class QPainter;

namespace rp::dashboard::cast {

struct Mark {
  QRectF hit;
  QString tip;
  QString primary;  // chosen when the mark is activated; empty: ask which of `ids`
  QStringList ids;  // every character the mark stands for
  int index = 0;    // the chart's own data index
  int row = -1;     // grid charts only
  int column = -1;
};

class Chart : public QWidget {
  Q_OBJECT

 public:
  explicit Chart(QWidget* parent = nullptr);

  void set_selected(const QString& id);
  const QString& selected_id() const { return selected_; }
  // Used for the pick-one menu of a mark that stands for several characters.
  void set_names(const QMap<QString, QString>& names) { names_ = names; }

  const std::vector<Mark>& marks();  // lays the chart out first if needed
  int focused_mark() const { return focus_; }
  bool mark_is_selected(const Mark& mark) const;

 signals:
  void character_picked(const QString& id);
  void character_opened(const QString& id);

 protected:
  virtual std::vector<Mark> layout_marks() const = 0;
  virtual void paint_chart(QPainter& painter, const Colors& colors) = 0;
  virtual int step_mark(int from, int key) const;
  void invalidate();  // data or size changed
  bool is_selected(const QString& id) const;

  void paintEvent(QPaintEvent* event) override;
  void resizeEvent(QResizeEvent* event) override;
  void changeEvent(QEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseDoubleClickEvent(QMouseEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;
  void focusInEvent(QFocusEvent* event) override;
  void focusOutEvent(QFocusEvent* event) override;

  std::vector<Mark> laid_;

 private:
  int mark_at(const QPointF& pos);
  void activate(int index, bool open);
  void show_tip(int index);

  QMap<QString, QString> names_;
  QString selected_;
  int focus_ = -1;
  bool dirty_ = true;
};

}  // namespace rp::dashboard::cast
