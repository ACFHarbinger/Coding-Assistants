// ca-topology drawing: one painter routine and its two hosts.

#include "topology_canvas.hpp"

#include <QColor>
#include <QFontMetrics>
#include <QGuiApplication>
#include <QHideEvent>
#include <QKeyEvent>
#include <QLinearGradient>
#include <QMouseEvent>
#include <QPainterPath>
#include <QPen>
#include <QRadialGradient>
#include <QShowEvent>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>
#include <optional>
#include <vector>

#ifdef CA_TOPOLOGY_HAS_OPENGL
#include <QOpenGLWidget>
#include <QSurfaceFormat>
#endif

namespace rp::dashboard::ca_topology {

namespace {

QColor hex(const char* value) { return QColor(QString::fromLatin1(value)); }

QColor with_alpha(QColor color, int alpha) {
  color.setAlpha(alpha);
  return color;
}

bool same_pick(const std::optional<Pick>& pick, DrawKind kind, const std::string& id) {
  return pick && pick->kind == kind && pick->id == id;
}

// Both hosts forward their events to the delegate. No Q_OBJECT: they only override
// event handlers. `Base` is QWidget (painter host) or QOpenGLWidget.
template <typename Base>
class CanvasHostBase : public Base {
 public:
  CanvasHostBase(CanvasDelegate* delegate, QWidget* parent) : Base(parent), delegate_(delegate) {
    this->setObjectName(QStringLiteral("caTopologyCanvas"));
    this->setMouseTracking(true);
    this->setFocusPolicy(Qt::StrongFocus);
    this->setMinimumSize(320, 260);
    this->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    this->setAccessibleName(QStringLiteral("3D collaboration graph"));
  }

 protected:
  void paint_frame() {
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing, true);
    delegate_->paint_canvas(painter, this->size());
  }
  void mousePressEvent(QMouseEvent* event) override { delegate_->canvas_mouse_press(event); }
  void mouseMoveEvent(QMouseEvent* event) override { delegate_->canvas_mouse_move(event); }
  void mouseReleaseEvent(QMouseEvent* event) override { delegate_->canvas_mouse_release(event); }
  void mouseDoubleClickEvent(QMouseEvent* event) override { delegate_->canvas_double_click(event); }
  void wheelEvent(QWheelEvent* event) override { delegate_->canvas_wheel(event); }
  void contextMenuEvent(QContextMenuEvent* event) override { delegate_->canvas_context_menu(event); }
  void keyPressEvent(QKeyEvent* event) override { delegate_->canvas_key(event); }
  void leaveEvent(QEvent* event) override {
    Base::leaveEvent(event);
    delegate_->canvas_leave();
  }
  void showEvent(QShowEvent* event) override {
    Base::showEvent(event);
    delegate_->canvas_visibility(true);
  }
  void hideEvent(QHideEvent* event) override {
    Base::hideEvent(event);
    delegate_->canvas_visibility(false);
  }

 private:
  CanvasDelegate* delegate_;
};

class PainterCanvasHost final : public CanvasHostBase<QWidget> {
 public:
  using CanvasHostBase::CanvasHostBase;

 protected:
  void paintEvent(QPaintEvent*) override { paint_frame(); }
};

#ifdef CA_TOPOLOGY_HAS_OPENGL
// Paints the same frame with QPainter on the widget's OpenGL framebuffer.
class GlCanvasHost final : public CanvasHostBase<QOpenGLWidget> {
 public:
  GlCanvasHost(CanvasDelegate* delegate, QWidget* parent) : CanvasHostBase(delegate, parent) {
    // QPainter antialiasing on a GL framebuffer needs a multisampled surface.
    QSurfaceFormat surface = format();
    surface.setSamples(4);
    setFormat(surface);
  }

 protected:
  void paintGL() override { paint_frame(); }
};
#endif

void draw_sphere(QPainter& p, const QPointF& c, double r, const QColor& base, bool emphasised,
                 const ThemePalette& pal) {
  // Lit from the upper left, as the scene's key light at (3, 5, 2) reads on screen.
  QRadialGradient g(c + QPointF(-r * 0.35, -r * 0.4), r * 1.35);
  g.setColorAt(0.0, base.lighter(165));
  g.setColorAt(0.45, base);
  g.setColorAt(1.0, base.darker(240));
  p.setBrush(g);
  p.setPen(emphasised ? QPen(hex(pal.text), 2.0) : QPen(with_alpha(base.darker(180), 200), 1.0));
  p.drawEllipse(c, r, r);
}

}  // namespace

bool opengl_canvas_available() {
#ifdef CA_TOPOLOGY_HAS_OPENGL
  if (qEnvironmentVariable("CA_TOPOLOGY_CANVAS") == QStringLiteral("painter")) return false;
  // Desktop platforms only: elsewhere (offscreen, minimal, vnc, eglfs...) a
  // QOpenGLWidget can come up empty with no error to fall back on.
  const QString platform = QGuiApplication::platformName();
  return platform == QStringLiteral("xcb") || platform.startsWith(QStringLiteral("wayland")) ||
         platform == QStringLiteral("windows") || platform == QStringLiteral("cocoa");
#else
  return false;
#endif
}

QWidget* make_canvas(CanvasDelegate* delegate, CanvasBackend backend, QWidget* parent, bool* is_opengl) {
  const bool gl = backend != CanvasBackend::kPainter && opengl_canvas_available();
  if (is_opengl) *is_opengl = gl;
#ifdef CA_TOPOLOGY_HAS_OPENGL
  if (gl) return new GlCanvasHost(delegate, parent);
#endif
  return new PainterCanvasHost(delegate, parent);
}

void paint_topology(QPainter& p, const QSize& size, const Scene& scene, const Camera& camera,
                    const PaintState& state) {
  const ThemePalette& pal = state.palette ? *state.palette : palette_for("velvet");
  const QRectF bounds(QPointF(0, 0), QSizeF(size));
  p.save();
  p.setRenderHint(QPainter::Antialiasing, true);

  // Background: the raised surface, darker toward the floor.
  QLinearGradient bg(bounds.topLeft(), bounds.bottomLeft());
  bg.setColorAt(0.0, hex(pal.bg_raised));
  bg.setColorAt(1.0, hex(pal.bg));
  p.fillRect(bounds, bg);
  p.setPen(QPen(hex(pal.border), 1.0));
  p.setBrush(Qt::NoBrush);
  p.drawRect(bounds.adjusted(0.5, 0.5, -0.5, -0.5));

  if (!state.empty_text.isEmpty()) {
    p.setPen(hex(pal.text_muted));
    p.drawText(bounds.adjusted(16, 16, -16, -16), Qt::AlignCenter | Qt::TextWordWrap, state.empty_text);
    p.restore();
    return;
  }

  const Frame frame = project_scene(scene, camera, size.width(), size.height());

  // The agents' ring, a floor guide.
  if (frame.ring.size() > 1) {
    QPainterPath ring;
    bool started = false;
    for (const Projected& pt : frame.ring) {
      if (!pt.visible) {
        started = false;
        continue;
      }
      if (!started) {
        ring.moveTo(pt.x, pt.y);
        started = true;
      } else {
        ring.lineTo(pt.x, pt.y);
      }
    }
    p.setPen(QPen(with_alpha(hex(pal.border), 220), 1.0, Qt::DashLine));
    p.drawPath(ring);
  }

  auto radius_of = [&](const std::string& id) {
    for (const FrameNode& n : frame.nodes)
      if (scene.nodes[n.index].id == id) return std::max(3.0, n.radius_px);
    return 0.0;
  };
  auto has_reverse = [&](const SceneLink& link) {
    for (const SceneLink& other : scene.links)
      if (other.from_id == link.to_id && other.to_id == link.from_id) return true;
    return false;
  };

  for (const DrawItem& item : frame.draw_order) {
    if (item.kind == DrawKind::kLink) {
      const FrameLink& fl = frame.links[item.index];
      const SceneLink& link = scene.links[fl.index];
      const bool hot = same_pick(state.hover, DrawKind::kLink, link.id) ||
                       same_pick(state.selected, DrawKind::kLink, link.id);
      QColor color = hex(link_hex(pal, link.active));
      const double width = (hot ? 3.0 : link.active ? 2.0 : 1.4) * std::clamp(fl.from.scale / 90.0, 0.7, 1.6);
      p.setPen(QPen(with_alpha(color, hot ? 255 : link.active ? 230 : 150), width, Qt::SolidLine, Qt::RoundCap));
      // The line runs between the spheres' rims, so it never paints over its own ends.
      // A pair with a reverse link (a -> b and b -> a) is drawn side by side.
      const double dx = fl.to.x - fl.from.x;
      const double dy = fl.to.y - fl.from.y;
      const double len = std::hypot(dx, dy);
      const double r_from = radius_of(link.from_id);
      const double r_to = radius_of(link.to_id);
      if (len <= r_from + r_to + 1.0) continue;
      const double ux = dx / len;
      const double uy = dy / len;
      const double side = has_reverse(link) ? 3.0 : 0.0;
      const QPointF a(fl.from.x + ux * r_from - uy * side, fl.from.y + uy * r_from + ux * side);
      const QPointF b(fl.to.x - ux * r_to - uy * side, fl.to.y - uy * r_to + ux * side);
      p.drawLine(a, b);
      // A short arrowhead two thirds along shows the direction (sender to recipient).
      const double ax = a.x() + (b.x() - a.x()) * 0.66;
      const double ay = a.y() + (b.y() - a.y()) * 0.66;
      const double angle = std::atan2(uy, ux);
      const double head = 4.0 + width * 1.5;
      QPolygonF arrow;
      arrow << QPointF(ax + std::cos(angle) * head, ay + std::sin(angle) * head)
            << QPointF(ax + std::cos(angle + 2.5) * head, ay + std::sin(angle + 2.5) * head)
            << QPointF(ax + std::cos(angle - 2.5) * head, ay + std::sin(angle - 2.5) * head);
      p.setBrush(with_alpha(color, hot ? 255 : 200));
      p.setPen(Qt::NoPen);
      p.drawPolygon(arrow);
    } else {
      const FrameNode& fn = frame.nodes[item.index];
      const ScenePoint& node = scene.nodes[fn.index];
      const bool hot = same_pick(state.hover, DrawKind::kNode, node.id) ||
                       same_pick(state.selected, DrawKind::kNode, node.id);
      draw_sphere(p, QPointF(fn.center.x, fn.center.y), std::max(3.0, fn.radius_px),
                  hex(tone_hex(pal, node.tone)), hot, pal);
    }
  }

  // Labels last, so no sphere covers a name. Nearer nodes place theirs first, below,
  // above, right or left of the sphere, wherever it overlaps no other label or sphere;
  // a far name with no free spot is left to the hover readout and the marks table. The
  // Hub, the hovered and the selected node always get theirs.
  const QFontMetrics fm(p.font());
  std::vector<const FrameNode*> by_depth;
  for (const FrameNode& fn : frame.nodes) by_depth.push_back(&fn);
  std::stable_sort(by_depth.begin(), by_depth.end(), [&](const FrameNode* a, const FrameNode* b) {
    const bool a_first = scene.nodes[a->index].hub;
    const bool b_first = scene.nodes[b->index].hub;
    if (a_first != b_first) return a_first;
    return a->center.depth < b->center.depth;
  });
  std::vector<QRectF> taken;
  auto sphere_box = [](const FrameNode& fn) {
    const double r = std::max(3.0, fn.radius_px) * 0.85;
    return QRectF(fn.center.x - r, fn.center.y - r, 2 * r, 2 * r);
  };
  auto free_spot = [&](const QRectF& box, const FrameNode& own) {
    if (box.left() < 1 || box.top() < 1 || box.right() > size.width() - 1 || box.bottom() > size.height() - 1)
      return false;
    for (const QRectF& t : taken)
      if (t.intersects(box)) return false;
    for (const FrameNode& other : frame.nodes)
      if (&other != &own && sphere_box(other).intersects(box)) return false;
    return true;
  };
  for (const FrameNode* fn : by_depth) {
    const ScenePoint& node = scene.nodes[fn->index];
    const QString text = QString::fromStdString(node.label);
    const double r = std::max(3.0, fn->radius_px);
    const double w = fm.horizontalAdvance(text) + 10;
    const double h = fm.height() + 4;
    const double cx = fn->center.x;
    const double cy = fn->center.y;
    const QRectF spots[] = {
        QRectF(cx - w / 2, cy + r + 3, w, h),
        QRectF(cx - w / 2, cy - r - 3 - h, w, h),
        QRectF(cx + r + 4, cy - h / 2, w, h),
        QRectF(cx - r - 4 - w, cy - h / 2, w, h),
    };
    std::optional<QRectF> box;
    for (const QRectF& spot : spots) {
      if (free_spot(spot, *fn)) {
        box = spot;
        break;
      }
    }
    const bool must = node.hub || same_pick(state.hover, DrawKind::kNode, node.id) ||
                      same_pick(state.selected, DrawKind::kNode, node.id);
    if (!box && !must) continue;
    if (!box) {
      QRectF spot = spots[0];
      spot.moveLeft(std::clamp(spot.left(), 2.0, std::max(2.0, size.width() - w - 2.0)));
      spot.moveTop(std::clamp(spot.top(), 2.0, std::max(2.0, size.height() - h - 2.0)));
      box = spot;
    }
    taken.push_back(*box);
    p.setPen(Qt::NoPen);
    p.setBrush(with_alpha(hex(pal.bg), 200));
    p.drawRoundedRect(*box, 4, 4);
    p.setPen(hex(pal.text));
    p.drawText(*box, Qt::AlignCenter, text);
  }
  p.restore();
}

QImage render_topology(const QSize& size, const Scene& scene, const Camera& camera, const PaintState& state) {
  QImage image(size, QImage::Format_ARGB32_Premultiplied);
  image.fill(Qt::transparent);
  QPainter painter(&image);
  paint_topology(painter, size, scene, camera, state);
  painter.end();
  return image;
}

}  // namespace rp::dashboard::ca_topology
