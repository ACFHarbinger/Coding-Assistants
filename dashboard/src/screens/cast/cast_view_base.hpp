#pragma once

// What every Cast view shares: the selection goes out as signals and comes back
// through set_selected, so that one character is highlighted everywhere.

#include <QString>
#include <QWidget>

namespace rp::dashboard::cast {

class ViewBase : public QWidget {
  Q_OBJECT

 public:
  using QWidget::QWidget;
  virtual void set_selected(const QString& id) = 0;

 signals:
  void character_picked(const QString& id);
  void character_opened(const QString& id);  // show the profile
};

}  // namespace rp::dashboard::cast
