#pragma once

// Who covers what per squad, and who staffs each wing.

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QLabel;
class QSplitter;
class QTreeWidget;

namespace rp::dashboard::cast {

class SquadsView : public ViewBase {
  Q_OBJECT

 public:
  explicit SquadsView(QWidget* parent = nullptr);

  void set_data(const Composition& composition);
  void show_message(const QString& text);
  void set_selected(const QString& id) override;
  void reset_layout();

  QTreeWidget* squads() const { return squads_; }
  QTreeWidget* wings() const { return wings_; }

 private:
  QSplitter* splitter_ = nullptr;
  QLabel* note_ = nullptr;
  QTreeWidget* squads_ = nullptr;
  QTreeWidget* wings_ = nullptr;
  QString selected_;
};

}  // namespace rp::dashboard::cast
