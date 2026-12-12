#pragma once

// Qt 6 painted widgets for the Command Telemetry screen. Each takes plain model
// data (telemetry_model.hpp) and paints the dark-navy/neon look from
// telemetry_theme.hpp. Painting only — all logic lives in the Qt-free core.

#include <QWidget>

#include <string>
#include <vector>

#include "telemetry_model.hpp"
#include "telemetry_theme.hpp"

namespace rp::dashboard::telemetry {

// One plotted line: x/y points share an index; ``color`` is a theme RGB triple.
struct PlotSeries {
  std::string label;
  std::vector<double> xs;
  std::vector<double> ys;
  theme::Rgb color{56, 224, 255};
};

class SparklineWidget : public QWidget {
  Q_OBJECT
 public:
  explicit SparklineWidget(QWidget* parent = nullptr);
  void set_series(std::vector<double> values, std::string label = {});
  const std::vector<double>& values() const { return values_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<double> values_;
  std::string label_;
};

class HeatStripWidget : public QWidget {
  Q_OBJECT
 public:
  explicit HeatStripWidget(QWidget* parent = nullptr);
  void set_bins(std::vector<double> bins);  // 0..1 intensities
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<double> bins_;
};

class FanChartWidget : public QWidget {
  Q_OBJECT
 public:
  explicit FanChartWidget(QWidget* parent = nullptr);
  void set_bands(std::vector<FanBand> bands);
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<FanBand> bands_;
};

class CloudWidget : public QWidget {
  Q_OBJECT
 public:
  explicit CloudWidget(QWidget* parent = nullptr);
  void set_points(std::vector<Point2> points);
  void rotate(double yaw_delta, double pitch_delta);
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<Point2> points_;
  double yaw_ = 0.6, pitch_ = 0.5;
};

class LiveLogWidget : public QWidget {
  Q_OBJECT
 public:
  explicit LiveLogWidget(QWidget* parent = nullptr);
  void set_events(std::vector<std::string> events);  // newest last
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<std::string> events_;
};

// Multi-series line chart with a faint grid, axis values and an optional scan line.
class LineChartWidget : public QWidget {
  Q_OBJECT
 public:
  explicit LineChartWidget(QWidget* parent = nullptr);
  void set_series(std::vector<PlotSeries> series, std::string x_label = {}, std::string y_label = {});
  void set_scan(double phase);  // 0..1 animated reveal cursor; <0 disables
  const std::vector<PlotSeries>& series() const { return series_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<PlotSeries> series_;
  std::string x_label_, y_label_;
  double scan_ = -1.0;
};

// Horizontal bars for HPO parameter importance (values 0..1, label + value text).
class BarChartWidget : public QWidget {
  Q_OBJECT
 public:
  struct Bar {
    std::string label;
    double value = 0.0;
  };
  explicit BarChartWidget(QWidget* parent = nullptr);
  void set_bars(std::vector<Bar> bars);
  const std::vector<Bar>& bars() const { return bars_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<Bar> bars_;
};

// Scatter plot for the Pareto front (highlighted points on the front).
class ScatterWidget : public QWidget {
  Q_OBJECT
 public:
  struct Point {
    double x = 0.0;
    double y = 0.0;
    bool highlight = false;
    std::string label;
  };
  explicit ScatterWidget(QWidget* parent = nullptr);
  void set_points(std::vector<Point> points, std::string x_label = {}, std::string y_label = {});
  const std::vector<Point>& points() const { return points_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<Point> points_;
  std::string x_label_, y_label_;
};

// GPU slot cards with utilisation bars; held slots breathe once ``set_pulse`` advances.
class SlotCardsWidget : public QWidget {
  Q_OBJECT
 public:
  explicit SlotCardsWidget(QWidget* parent = nullptr);
  void set_slots(std::vector<GpuSlot> rows);
  void set_pulse(double phase);  // 0..1 breathing phase for held slots
  const std::vector<GpuSlot>& slot_list() const { return slots_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  std::vector<GpuSlot> slots_;
  double pulse_ = 0.0;
};

// Small pulsing LIVE indicator.
class PulseDot : public QWidget {
  Q_OBJECT
 public:
  explicit PulseDot(QWidget* parent = nullptr);
  void set_active(bool active);
  void set_phase(double phase);
  bool active() const { return active_; }
 protected:
  void paintEvent(QPaintEvent* e) override;
 private:
  bool active_ = true;
  double phase_ = 0.0;
};

}  // namespace rp::dashboard::telemetry
