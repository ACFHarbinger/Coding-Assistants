#pragma once

// Bench Lab Qt widgets (step 1): the Bench Lab tab, the compare view (OG-first grid of
// every variant; A/B pair view with side-by-side, flicker and abs-diff overlay) and the
// benchmark launch dialog. Data and images come from the control server through
// ResearchClient (never file paths).

#include <QDialog>
#include <QImage>
#include <QWidget>

#include <functional>

#include "bench_model.hpp"

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QGridLayout;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QScrollArea;
class QSpinBox;
class QStackedWidget;
class QTabWidget;
class QTimer;

namespace rp::dashboard::research {
class ResearchClient;
}

namespace rp::dashboard::research::bench {

class AnnotateView;
class InspectView;
class WebPanel;

// Fit-to-widget image view with a caption. Reports the image pixel under the mouse.
class ImageCanvas : public QWidget {
  Q_OBJECT

 public:
  explicit ImageCanvas(QWidget* parent = nullptr);
  void set_image(const QImage& image, const QString& caption);
  void set_placeholder(const QString& caption);
  const QImage& image() const { return image_; }
  QString caption() const { return caption_; }
  // Image rect inside the widget (for overlays drawn by subclasses).
  QRectF image_rect() const;
  QPointF to_image(const QPointF& widget_pos) const;  // normalised 0..1
  QSize sizeHint() const override { return {420, 300}; }

 signals:
  void hovered(int x, int y);  // image pixel, -1 when outside
  void clicked();

 protected:
  void paintEvent(QPaintEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void leaveEvent(QEvent* event) override;
  virtual void paint_overlay(QPainter& painter) { (void)painter; }

  QImage image_;
  QString caption_;
};

class CompareView : public QWidget {
  Q_OBJECT

 public:
  enum class Mode { Grid = 0, SideBySide = 1, Flicker = 2, Diff = 3 };
  enum class Source { Og = 0, A = 1, B = 2 };

  explicit CompareView(ResearchClient* client, QWidget* parent = nullptr);

  void reload();                  // GET /research/runs, then the selected runs
  void open_run(const QString& run_a, const QString& run_b = QString());
  void set_mode(Mode mode);
  Mode mode() const { return mode_; }
  void set_sources(Source left, Source right);
  void select_pair(int index);

  const BenchCompare& run_a() const { return a_; }
  const BenchCompare& run_b() const { return b_; }
  const std::vector<ABPair>& pairs() const { return pairs_; }
  int grid_tile_count() const { return grid_tiles_; }
  const DiffStats& last_diff() const { return diff_; }
  ImageCanvas* left_canvas() const { return left_; }
  ImageCanvas* right_canvas() const { return right_; }
  QWidget* grid_page() const { return grid_host_; }
  void flicker_step();  // tests: advance the flicker once
  QString status_text() const;

 protected:
  void hideEvent(QHideEvent* event) override;
  void showEvent(QShowEvent* event) override;

 signals:
  void status_message(const QString& text);
  void launch_requested();
  void run_loaded(const QString& name);

 private:
  void load_compare(const QString& name, bool is_a);
  void rebuild_grid();
  void rebuild_pairs();
  void load_pair_images();
  void refresh_pair_view();
  void compute_diff();
  QString image_route(Source src, const ABPair& p) const;
  QString source_caption(Source src, const ABPair& p) const;

  ResearchClient* client_;
  BenchCompare a_, b_;
  std::vector<ABPair> pairs_;
  std::vector<BenchRunRow> rows_;
  Mode mode_ = Mode::Grid;
  Source left_src_ = Source::Og;
  Source right_src_ = Source::A;
  int pair_index_ = -1;
  int grid_tiles_ = 0;
  int flicker_phase_ = 0;
  DiffStats diff_;
  QImage left_img_, right_img_;

  QComboBox* combo_a_ = nullptr;
  QComboBox* combo_b_ = nullptr;
  QComboBox* mode_box_ = nullptr;
  QComboBox* left_box_ = nullptr;
  QComboBox* right_box_ = nullptr;
  QSpinBox* amplify_ = nullptr;
  QLabel* summary_ = nullptr;
  QLabel* diff_label_ = nullptr;
  QStackedWidget* stack_ = nullptr;
  QScrollArea* grid_scroll_ = nullptr;
  QWidget* grid_host_ = nullptr;
  QGridLayout* grid_ = nullptr;
  QListWidget* pair_list_ = nullptr;
  ImageCanvas* left_ = nullptr;
  ImageCanvas* right_ = nullptr;
  QTimer* flicker_ = nullptr;
  bool populating_ = false;
  QString want_a_, want_b_;  // the runs the user (or a deep link) asked for last
};

class BenchLaunchDialog : public QDialog {
  Q_OBJECT

 public:
  BenchLaunchDialog(ResearchClient* client, const std::vector<BenchRunRow>& runs, QWidget* parent = nullptr);
  BenchLaunchForm form() const;
  void set_configs(const BenchConfigs& configs);
  QString error_text() const;
  void submit();  // validate + POST /research/runs

 signals:
  void launched(const QString& run);

 private:
  ResearchClient* client_;
  QLineEdit* name_ = nullptr;
  QLineEdit* agent_ = nullptr;
  QComboBox* config_ = nullptr;
  QComboBox* base_ = nullptr;
  QLineEdit* shots_ = nullptr;
  QLineEdit* seeds_ = nullptr;
  QComboBox* split_ = nullptr;
  QComboBox* tier_ = nullptr;
  QComboBox* suite_ = nullptr;
  QComboBox* device_ = nullptr;
  QCheckBox* use_cfg_ = nullptr;
  QDoubleSpinBox* cfg_ = nullptr;
  QCheckBox* use_steps_ = nullptr;
  QSpinBox* steps_ = nullptr;
  QLabel* error_ = nullptr;
  QPushButton* ok_ = nullptr;
};

// The Bench Lab tab: sub-tabs per tool (Compare, Annotate, Inspect, and the web tabs Analytics, Lab, Insights).
class BenchLabWidget : public QWidget {
  Q_OBJECT

 public:
  explicit BenchLabWidget(ResearchClient* client, QWidget* parent = nullptr);
  void reload();
  void open_run(const QString& run_a, const QString& run_b = QString());
  void open_launch_dialog();
  CompareView* compare() const { return compare_; }
  AnnotateView* annotate() const { return annotate_; }
  InspectView* inspect() const { return inspect_; }
  WebPanel* analytics() const { return analytics_; }
  WebPanel* lab() const { return lab_; }
  WebPanel* insights() const { return insights_; }
  QTabWidget* tabs() const { return tabs_; }
  BenchLaunchDialog* launch_dialog() const { return dialog_; }

 signals:
  void status_message(const QString& text);

 private:
  ResearchClient* client_;
  QTabWidget* tabs_ = nullptr;
  CompareView* compare_ = nullptr;
  AnnotateView* annotate_ = nullptr;
  InspectView* inspect_ = nullptr;
  WebPanel* analytics_ = nullptr;
  WebPanel* lab_ = nullptr;
  WebPanel* insights_ = nullptr;  // dashboard/web/benchlab/insights/ (data from /research/viz/*)
  BenchLaunchDialog* dialog_ = nullptr;
};

}  // namespace rp::dashboard::research::bench
