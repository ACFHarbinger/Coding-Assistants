#pragma once

// Bench Lab step 2: the Annotate tab. Pick an image of a run (OG per shot, then every
// variant), draw bbox / polyline / point defects with a label, defect text, severity and
// note, and save the run's sidecar through PUT /research/bench/runs/<run>/annotations.

#include <QWidget>

#include "bench_annotate_model.hpp"
#include "bench_model.hpp"
#include "bench_widgets.hpp"

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;

namespace rp::dashboard::research {
class ResearchClient;
}

namespace rp::dashboard::research::bench {

class AnnotationCanvas : public ImageCanvas {
  Q_OBJECT

 public:
  enum class Tool { Select = 0, BBox = 1, Polyline = 2, Point = 3 };
  explicit AnnotationCanvas(QWidget* parent = nullptr);

  void set_annotations(const AnnotationSet* set, const ImageRef& image) {
    set_ = set;
    image_ref_ = image;
    update();
  }
  void set_tool(Tool tool);
  Tool tool() const { return tool_; }
  void set_selected(int index) {
    selected_ = index;
    update();
  }
  int selected() const { return selected_; }
  // Tests: drive the tools with normalised image coordinates.
  void press_at(double x, double y);
  void drag_to(double x, double y);
  void release_at(double x, double y);
  void finish_polyline();
  const std::vector<Point>& draft() const { return draft_; }

 signals:
  void shape_drawn(int shape, const std::vector<Point>& points);  // Annotation::Shape as int
  void picked(int index);

 protected:
  void paint_overlay(QPainter& painter) override;
  void mousePressEvent(QMouseEvent* event) override;
  void mouseMoveEvent(QMouseEvent* event) override;
  void mouseReleaseEvent(QMouseEvent* event) override;
  void mouseDoubleClickEvent(QMouseEvent* event) override;
  void keyPressEvent(QKeyEvent* event) override;

 private:
  QPointF to_widget(const Point& p) const;
  const AnnotationSet* set_ = nullptr;
  ImageRef image_ref_;
  Tool tool_ = Tool::BBox;
  int selected_ = -1;
  bool dragging_ = false;
  std::vector<Point> draft_;
};

class AnnotateView : public QWidget {
  Q_OBJECT

 public:
  explicit AnnotateView(ResearchClient* client, QWidget* parent = nullptr);

  void open_run(const QString& run);  // GET compare + annotations
  void select_image(int row);
  void save();                        // PUT the whole set
  void delete_selected();

  const AnnotationSet& annotations() const { return set_; }
  const QString& run() const { return run_; }
  bool dirty() const { return dirty_; }
  AnnotationCanvas* canvas() const { return canvas_; }
  QListWidget* image_list() const { return images_; }
  QListWidget* item_list() const { return items_; }
  const std::vector<ImageRef>& image_refs() const { return refs_; }
  QString error_text() const;
  void set_label(const QString& label);
  void set_defect(const QString& text);
  void set_severity(int severity);

 signals:
  void status_message(const QString& text);
  void saved(const QString& run, int count);

 private:
  void rebuild_images();
  void refresh_counts();
  void rebuild_items();
  void sync_form_to(int index);
  void add_shape(int shape, const std::vector<Point>& points);
  void edit_selected();
  void mark_dirty(bool dirty);

  ResearchClient* client_;
  QString run_;
  BenchCompare compare_;
  AnnotationSet set_;
  std::vector<ImageRef> refs_;
  int current_ = -1;
  bool dirty_ = false;
  bool syncing_ = false;

  QLabel* header_ = nullptr;
  QListWidget* images_ = nullptr;
  AnnotationCanvas* canvas_ = nullptr;
  QComboBox* tool_ = nullptr;
  QComboBox* label_ = nullptr;
  QLineEdit* defect_ = nullptr;
  QSpinBox* severity_ = nullptr;
  QLineEdit* note_ = nullptr;
  QListWidget* items_ = nullptr;
  QPushButton* save_ = nullptr;
  QLabel* error_ = nullptr;
};

}  // namespace rp::dashboard::research::bench
