#pragma once

// Compare view: score trends across builds or prototypes (GET /playtests/compare),
// drawn with QPainter as a line or bar chart.

#include <QWidget>

#include <vector>

#include "playtests_model.hpp"

class QComboBox;
class QLabel;

namespace rp::dashboard {
class ApiClient;
}
namespace rp::dashboard::common {
class ScreenStatusStrip;
}

namespace rp::dashboard::playtests {

class ChartWidget : public QWidget {
  Q_OBJECT
 public:
  enum class Kind { Line, Bar };
  explicit ChartWidget(QWidget* parent = nullptr);
  void set_points(std::vector<ChartPoint> points, const QString& title);
  void set_kind(Kind kind);
  const std::vector<ChartPoint>& points() const { return points_; }
  QSize minimumSizeHint() const override { return {320, 220}; }

 protected:
  void paintEvent(QPaintEvent*) override;

 private:
  std::vector<ChartPoint> points_;
  QString title_;
  Kind kind_ = Kind::Line;
};

class CompareView : public QWidget {
  Q_OBJECT
 public:
  explicit CompareView(QWidget* parent = nullptr);
  void set_api(rp::dashboard::ApiClient* api) { api_ = api; }
  void reload();
  void set_groups(const std::vector<CompareGroup>& groups);
  const ChartWidget* chart() const { return chart_; }

 private:
  void rerender();

  rp::dashboard::ApiClient* api_ = nullptr;
  rp::dashboard::common::ScreenStatusStrip* status_ = nullptr;
  QComboBox* group_box_ = nullptr;
  QComboBox* metric_box_ = nullptr;
  QComboBox* kind_box_ = nullptr;
  ChartWidget* chart_ = nullptr;
  std::vector<CompareGroup> groups_;
  int generation_ = 0;
};

}  // namespace rp::dashboard::playtests
