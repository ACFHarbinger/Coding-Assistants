#pragma once

// One character: locked art, traits, nearest look-alikes, pairs, undecided fields
// and health issues.

#include <QPixmap>

#include <vector>

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QHBoxLayout;
class QLabel;
class QScrollArea;
class QStackedWidget;
class QTableWidget;
class QToolButton;

namespace rp::dashboard::cast {

class ProfilePanel : public ViewBase {
  Q_OBJECT

 public:
  explicit ProfilePanel(QWidget* parent = nullptr);

  void show_message(const QString& title, const QString& detail = {});
  void show_profile(const Profile& profile, const Meta& meta);
  // Bytes of the n-th art lock; anything that is not an image shows as unavailable.
  void set_art(int index, const QByteArray& bytes);
  void set_selected(const QString& id) override;

  QString profile_id() const { return profile_id_; }  // empty while a message shows
  QString message() const;
  int art_count() const { return static_cast<int>(art_.size()); }
  bool art_loaded(int index) const;
  QTableWidget* traits() const { return traits_; }
  QTableWidget* neighbours() const { return neighbours_; }
  QTableWidget* pairs() const { return pairs_; }
  QTableWidget* issues() const { return issues_; }
  QString undecided_text() const;
  QScrollArea* scroll() const { return scroll_; }

 signals:
  void art_needed(const QString& id, int index);

 private:
  void fill_art(const Profile& profile);
  void fill_forms(const Profile& profile);
  void fill_traits(const Profile& profile, const Meta& meta);
  void fill_tables(const Profile& profile, const Meta& meta);
  void enlarge(int index);

  QString profile_id_;
  QString scrolled_id_;  // whose page the scroll position belongs to
  QScrollArea* scroll_ = nullptr;
  QScrollArea* art_scroll_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QLabel* message_title_ = nullptr;
  QLabel* message_detail_ = nullptr;
  QLabel* title_ = nullptr;
  QLabel* subtitle_ = nullptr;
  QHBoxLayout* forms_ = nullptr;
  QLabel* art_note_ = nullptr;
  QHBoxLayout* art_row_ = nullptr;
  std::vector<QToolButton*> art_;
  std::vector<QPixmap> pixmaps_;
  QTableWidget* traits_ = nullptr;
  QTableWidget* neighbours_ = nullptr;
  QTableWidget* pairs_ = nullptr;
  QLabel* undecided_ = nullptr;
  QTableWidget* issues_ = nullptr;
};

}  // namespace rp::dashboard::cast
