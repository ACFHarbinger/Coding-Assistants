#pragma once

// Cast map, similarity matrix and the closest pairs.

#include "dashboard/screens/cast/cast_types.hpp"
#include "dashboard/screens/cast/cast_view_base.hpp"

class QLabel;
class QSplitter;
class QTableWidget;
class QTabWidget;

namespace rp::dashboard::cast {

class Legend;
class MatrixChart;
class MatrixKey;
class ScatterChart;

class LookalikesView : public ViewBase {
  Q_OBJECT

 public:
  explicit LookalikesView(QWidget* parent = nullptr);

  void set_data(const Meta& meta, const View& view);
  void set_selected(const QString& id) override;
  void reset_layout();

  ScatterChart* map() const { return map_; }
  MatrixChart* matrix() const { return matrix_; }
  QTableWidget* pairs() const { return pairs_; }
  MatrixKey* key() const { return key_; }

 private:
  QSplitter* splitter_ = nullptr;
  QTabWidget* tabs_ = nullptr;
  Legend* legend_ = nullptr;
  ScatterChart* map_ = nullptr;
  MatrixChart* matrix_ = nullptr;
  MatrixKey* key_ = nullptr;
  QTableWidget* pairs_ = nullptr;
  QLabel* map_note_ = nullptr;
  QLabel* pairs_note_ = nullptr;
};

}  // namespace rp::dashboard::cast
