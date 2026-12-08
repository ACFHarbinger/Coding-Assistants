#pragma once

// The character list beside the selected character's profile.

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QLineEdit;
class QSplitter;
class QTableWidget;

namespace rp::dashboard::cast {

class ProfilePanel;

class CharactersView : public ViewBase {
  Q_OBJECT

 public:
  explicit CharactersView(QWidget* parent = nullptr);

  void set_data(const View& view);
  void set_selected(const QString& id) override;
  void reset_layout();
  void focus_filter();

  QTableWidget* list() const { return list_; }
  QLineEdit* filter() const { return filter_; }
  ProfilePanel* profile() const { return profile_; }

 private:
  void fill();

  View view_;
  QString selected_;
  QSplitter* splitter_ = nullptr;
  QLineEdit* filter_ = nullptr;
  QTableWidget* list_ = nullptr;
  ProfilePanel* profile_ = nullptr;
};

}  // namespace rp::dashboard::cast
