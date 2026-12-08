#pragma once

// Pairing graph and palette clashes.

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QLabel;
class QSplitter;
class QTableWidget;

namespace rp::dashboard::cast {

class GraphChart;
class Legend;

class RelationsView : public ViewBase {
  Q_OBJECT

 public:
  explicit RelationsView(QWidget* parent = nullptr);

  void set_data(const Meta& meta, const View& view);
  void set_selected(const QString& id) override;
  void reset_layout();

  GraphChart* graph() const { return graph_; }
  QTableWidget* pairings() const { return pairings_; }
  QTableWidget* clashes() const { return clashes_; }
  QString graph_note() const;

 private:
  QSplitter* splitter_ = nullptr;
  Legend* legend_ = nullptr;
  GraphChart* graph_ = nullptr;
  QLabel* graph_note_ = nullptr;
  QTableWidget* pairings_ = nullptr;
  QTableWidget* clashes_ = nullptr;
};

}  // namespace rp::dashboard::cast
