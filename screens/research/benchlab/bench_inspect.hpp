#pragma once

// Bench Lab step 3: the Inspect tab, a pixel ARGB inspector. Pick an image of a run and
// an optional reference (by default the shot's OG frame). Views: RGBA over a checkerboard,
// one channel (R, G, B, A, luma; grey or tinted), or a diff heatmap (inferno) against the
// reference. Hover shows a loupe and the pixel's ARGB/HSV/luma; click pins it. Histograms
// per channel with stats, alpha coverage, and the JS divergence to the reference.

#include <QImage>
#include <QWidget>

#include <cstdint>

#include "bench_annotate_model.hpp"
#include "bench_model.hpp"
#include "bench_pixels.hpp"
#include "bench_widgets.hpp"

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QListWidget;

namespace rp::dashboard::research {
class ResearchClient;
}

namespace rp::dashboard::research::bench {

class LoupeWidget : public QWidget {
  Q_OBJECT
 public:
  explicit LoupeWidget(QWidget* parent = nullptr);
  void set_samples(const std::vector<PixelSample>& samples, int radius);
  QSize sizeHint() const override { return {200, 200}; }
  const std::vector<PixelSample>& samples() const { return samples_; }

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  std::vector<PixelSample> samples_;
  int radius_ = 7;
};

class HistogramWidget : public QWidget {
  Q_OBJECT
 public:
  explicit HistogramWidget(QWidget* parent = nullptr);
  void set_histograms(const Histograms& h);
  void set_log(bool log) {
    log_ = log;
    update();
  }
  QSize sizeHint() const override { return {300, 160}; }
  const Histograms& histograms() const { return h_; }

 protected:
  void paintEvent(QPaintEvent* event) override;

 private:
  Histograms h_;
  bool log_ = true;
};

class InspectCanvas : public ImageCanvas {
  Q_OBJECT
 public:
  explicit InspectCanvas(QWidget* parent = nullptr) : ImageCanvas(parent) { setCursor(Qt::CrossCursor); }
  void set_marker(int x, int y) {
    mx_ = x;
    my_ = y;
    update();
  }

 signals:
  void clicked(int x, int y);

 protected:
  void paint_overlay(QPainter& painter) override;
  void mousePressEvent(QMouseEvent* event) override;

 private:
  int mx_ = -1, my_ = -1;
};

class InspectView : public QWidget {
  Q_OBJECT

 public:
  enum class Mode { Rgba = 0, R = 1, G = 2, B = 3, A = 4, Luma = 5, DiffHeatmap = 6 };

  explicit InspectView(ResearchClient* client, QWidget* parent = nullptr);

  void open_run(const QString& run);
  void select_image(int row);
  void select_reference(int row);  // row in the reference list (0 = the shot's OG)
  void set_mode(Mode mode);
  void inspect_pixel(int x, int y);  // like hovering
  void pin_pixel(int x, int y);

  const QString& run() const { return run_; }
  const std::vector<ImageRef>& image_refs() const { return refs_; }
  const QImage& source() const { return src_; }
  const QImage& reference() const { return ref_; }
  const PixelSample& current_sample() const { return current_; }
  const Histograms& source_histograms() const { return hist_; }
  const DiffStats& diff_stats() const { return diff_; }
  double js_luma() const { return js_luma_; }
  InspectCanvas* canvas() const { return canvas_; }
  LoupeWidget* loupe() const { return loupe_; }
  QString readout_text() const;
  QString info_text() const;

 signals:
  void status_message(const QString& text);

 private:
  void rebuild_lists();
  void load_reference();
  void render();
  void update_stats();
  QString route_for(const ImageRef& ref) const;

  ResearchClient* client_;
  QString run_;
  BenchCompare compare_;
  std::vector<ImageRef> refs_;
  std::vector<ImageRef> ref_choices_;
  int current_row_ = -1;
  int ref_row_ = 0;
  Mode mode_ = Mode::Rgba;
  QImage src_, ref_;
  Histograms hist_, ref_hist_;
  DiffStats diff_;
  double js_luma_ = 0;
  PixelSample current_;
  bool pinned_ = false;
  bool syncing_ = false;
  uint64_t img_gen_ = 0;
  uint64_t info_gen_ = 0;
  uint64_t ref_gen_ = 0;

  QListWidget* images_ = nullptr;
  QComboBox* reference_ = nullptr;
  QComboBox* mode_box_ = nullptr;
  QCheckBox* tinted_ = nullptr;
  QDoubleSpinBox* gain_ = nullptr;
  QCheckBox* log_ = nullptr;
  InspectCanvas* canvas_ = nullptr;
  LoupeWidget* loupe_ = nullptr;
  HistogramWidget* histogram_ = nullptr;
  QLabel* readout_ = nullptr;
  QLabel* stats_ = nullptr;
  QLabel* info_ = nullptr;
};

}  // namespace rp::dashboard::research::bench
