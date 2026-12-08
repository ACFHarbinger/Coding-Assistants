#pragma once

// Sketch a new character: trait pickers, a live what-if, suggestions that can be
// rerolled, a card stub (of the pickers or of a suggestion) and the HTML explorer.

#include <QJsonObject>
#include <QJsonValue>
#include <QMap>

#include <vector>

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QComboBox;
class QFormLayout;
class QLabel;
class QListWidget;
class QPushButton;
class QSpinBox;
class QSplitter;
class QTableWidget;
class QTimer;
class QTreeWidget;

namespace rp::dashboard::cast {

class BarChart;

class DesignerView : public ViewBase {
  Q_OBJECT

 public:
  explicit DesignerView(QWidget* parent = nullptr);

  void set_meta(const Meta& meta);
  void set_filter_category(const QString& category);  // seeds the stub's category
  void set_selected(const QString& id) override;
  void reset_layout();

  QJsonObject traits() const;  // field path -> value, as the service expects
  void set_traits(const QJsonObject& traits);
  void set_trait(const QString& path, const QJsonValue& value);
  QString stub_category() const;

  void flush_whatif();  // send a pending what-if now
  void request_suggestions();
  void reroll();
  void copy_stub();             // of the pickers
  void copy_suggestion_stub();  // of the chosen suggestion
  void use_suggestion();

  void show_whatif(const Sketch& sketch);
  void show_whatif_message(const QString& text);
  void show_suggestions(const Suggestions& suggestions);
  void show_suggest_message(const QString& text);
  void show_status(const QString& text);

  int seed() const;
  QTableWidget* neighbours() const { return neighbours_; }
  QTreeWidget* suggestion_tree() const { return suggestions_; }
  QString whatif_summary() const;
  QString status() const;

 signals:
  void whatif_requested(const QJsonObject& traits);
  void suggest_requested(const QJsonObject& fixed, int count, int seed);
  // `source` names the suggestion the traits come from; empty: they come from the pickers.
  void stub_requested(const QJsonObject& traits, const QString& category, const QString& source);
  void html_requested();

 private:
  QWidget* build_pickers(QWidget* parent);
  QWidget* build_results(QWidget* parent);
  void traits_changed();
  int chosen_suggestion() const;
  void enable_suggestion_actions();

  Meta meta_;
  QSplitter* splitter_ = nullptr;
  QFormLayout* form_ = nullptr;
  QMap<QString, QComboBox*> singles_;
  QMap<QString, QListWidget*> multis_;
  QComboBox* stub_category_ = nullptr;
  QTimer* debounce_ = nullptr;
  QLabel* whatif_summary_ = nullptr;
  QTableWidget* neighbours_ = nullptr;
  BarChart* deltas_ = nullptr;
  QSpinBox* count_ = nullptr;
  QSpinBox* seed_ = nullptr;
  QTreeWidget* suggestions_ = nullptr;
  QPushButton* use_ = nullptr;
  QPushButton* copy_suggestion_ = nullptr;
  QLabel* suggest_note_ = nullptr;
  QLabel* status_ = nullptr;
  std::vector<Sketch> sketches_;
  QString selected_;
};

}  // namespace rp::dashboard::cast
