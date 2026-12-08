#pragma once

// Card health: errors first, art locks, and expression coverage.

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QLabel;
class QTableWidget;

namespace rp::dashboard::cast {

class HealthView : public ViewBase {
  Q_OBJECT

 public:
  explicit HealthView(QWidget* parent = nullptr);

  // `category` empty or "all" shows every card.
  void set_data(const Health& health, const QString& category);
  void show_message(const QString& text);
  void set_selected(const QString& id) override;

  QTableWidget* issues() const { return issues_; }
  QTableWidget* locks() const { return locks_; }
  QTableWidget* expressions() const { return expressions_; }
  QString summary() const;

 private:
  QLabel* summary_ = nullptr;
  QTableWidget* issues_ = nullptr;
  QTableWidget* locks_ = nullptr;
  QTableWidget* expressions_ = nullptr;
  QString selected_;
};

}  // namespace rp::dashboard::cast
