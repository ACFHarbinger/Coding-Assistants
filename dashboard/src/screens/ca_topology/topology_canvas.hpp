#pragma once

// The drawing surface of ca-topology. One painter routine draws a projected frame;
// two hosts call it: a QOpenGLWidget where the platform renders OpenGL widgets (the
// React view's WebGL canvas), and a plain QWidget otherwise (offscreen, minimal, or a
// Qt without OpenGLWidgets), as the React view falls back when WebGL is unavailable.

#include <QImage>
#include <QPainter>
#include <QSize>
#include <QString>
#include <QWidget>

#include <optional>

#include "topology_core.hpp"

class QContextMenuEvent;
class QKeyEvent;
class QMouseEvent;
class QWheelEvent;

namespace rp::dashboard::ca_topology {

// What the canvas host forwards to its owner.
class CanvasDelegate {
 public:
  virtual ~CanvasDelegate() = default;
  virtual void paint_canvas(QPainter& painter, const QSize& size) = 0;
  virtual void canvas_mouse_press(QMouseEvent* event) = 0;
  virtual void canvas_mouse_move(QMouseEvent* event) = 0;
  virtual void canvas_mouse_release(QMouseEvent* event) = 0;
  virtual void canvas_double_click(QMouseEvent* event) = 0;
  virtual void canvas_wheel(QWheelEvent* event) = 0;
  virtual void canvas_context_menu(QContextMenuEvent* event) = 0;
  virtual void canvas_key(QKeyEvent* event) = 0;
  virtual void canvas_leave() = 0;
  virtual void canvas_visibility(bool visible) = 0;
};

enum class CanvasBackend { kAuto, kPainter, kOpenGl };

// True when this build has Qt OpenGLWidgets and the running platform renders them
// (not "offscreen" or "minimal"). CA_TOPOLOGY_CANVAS=painter forces the painter host.
bool opengl_canvas_available();

// Makes the host. kAuto picks OpenGL when available; kOpenGl falls back to the painter
// host when it is not. `*is_opengl` says which one was made.
QWidget* make_canvas(CanvasDelegate* delegate, CanvasBackend backend, QWidget* parent,
                     bool* is_opengl = nullptr);

// Everything one frame needs besides the scene itself.
struct PaintState {
  const ThemePalette* palette = nullptr;
  std::optional<Pick> hover;
  std::optional<Pick> selected;
  QString empty_text;  // drawn instead of the graph when set
};

// Draws `scene` through `camera` into a `size` viewport: background, the agents' ring,
// links and shaded spheres far to near, then labels.
void paint_topology(QPainter& painter, const QSize& size, const Scene& scene, const Camera& camera,
                    const PaintState& state);

// The same frame into an image (tests, screenshots).
QImage render_topology(const QSize& size, const Scene& scene, const Camera& camera,
                       const PaintState& state);

}  // namespace rp::dashboard::ca_topology
