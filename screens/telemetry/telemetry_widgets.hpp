#pragma once

// Qt 6 painted widgets for the Command Telemetry screen. Each takes plain model
// data (telemetry_model.hpp) and paints the dark-navy/neon look from
// telemetry_theme.hpp. Painting only — all logic lives in the Qt-free core.

#include <QWidget>

#include <string>
#include <vector>

#include "telemetry_model.hpp"

namespace rp::dashboard::telemetry {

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

}  // namespace rp::dashboard::telemetry
