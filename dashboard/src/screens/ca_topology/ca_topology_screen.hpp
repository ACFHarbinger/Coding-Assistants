#pragma once

// Qt 6 "Orion Topology" screen (id "ca-topology", lane S5): the React Work ->
// Dashboard -> Orion topology "3D Collaboration" view. Agents on a ring around the
// Hub, message, goal and wake edges, a perspective camera with the cinematic orbit,
// drag orbit and wheel zoom. The graph and camera math live in topology_core.

#include <QComboBox>
#include <QImage>
#include <QLabel>
#include <QTreeWidget>
#include <QPoint>
#include <QPushButton>
#include <QTimer>
#include <QWidget>

#include <cstdint>
#include <optional>
#include <string>

#include "core/screen.h"
#include "topology_canvas.hpp"
#include "topology_core.hpp"
#include "ui/frame/screen_status_strip.hpp"

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::ca_topology {

class CaTopologyWidget : public QWidget, public CanvasDelegate {
  Q_OBJECT

 public:
  explicit CaTopologyWidget(QWidget* parent = nullptr, CanvasBackend backend = CanvasBackend::kAuto);
  ~CaTopologyWidget() override;

  // A new client drops the replies still due from the old one.
  void set_api(rp::dashboard::ApiClient* api);
  // Reads /ca/agents, then /ca/metrics, /ca/messages, /ca/wakes and one
  // /ca/budget?agent= per agent, as the React DashboardPanel does.
  void refresh();

  // Shows `data` as of `now_ms` (the moment the lists were read).
  void set_data(TopologyData data, int64_t now_ms);
  void set_window(WindowPreset preset);
  void set_agent_filter(const std::optional<std::string>& agent_id);
  void set_orbit(bool on);
  void set_camera(const Camera& camera);  // yaw and pitch; the distance too once zoomed
  void reset_camera();                    // React's camera, fitted to the canvas
  void zoom_by(double wheel_steps);
  // Left click opens (selects) a mark; right click filters to its agent.
  void activate(const Pick& pick, Qt::MouseButton button);

  const TopologyView& view() const { return view_; }
  const TopologyData& data() const { return data_; }
  const Camera& camera() const { return camera_; }
  // The camera a `size` viewport is drawn with: until the user zooms, its distance is
  // fitted to the viewport (fit_distance).
  Camera camera_for(const QSize& size) const;
  bool auto_fit() const { return auto_fit_; }
  WindowPreset window_preset() const { return window_; }
  const std::optional<std::string>& agent_filter() const { return filter_; }
  const std::optional<Pick>& selected() const { return selected_; }
  bool orbit_running() const { return orbit_timer_.isActive(); }
  bool uses_opengl() const { return uses_opengl_; }

  // The palette of the window's "theme_id" property (MainWindow sets it), else Velvet.
  const ThemePalette& palette() const;
  // The current frame drawn into an image of `size` (tests, screenshots).
  QImage render_image(const QSize& size) const;

  // Introspection for the offscreen GUI smoke test.
  QWidget* canvas() const { return canvas_; }
  QLabel* subtitle_label() const { return subtitle_label_; }
  QLabel* readout_label() const { return readout_label_; }
  QLabel* detail_label() const { return detail_label_; }
  QTreeWidget* marks_list() const { return marks_list_; }
  QComboBox* window_box() const { return window_box_; }
  QPushButton* filter_chip() const { return filter_chip_; }
  QPushButton* orbit_button() const { return orbit_btn_; }
  QPushButton* refresh_button() const { return refresh_btn_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }
  bool reading() const { return in_flight_; }

  // CanvasDelegate
  void paint_canvas(QPainter& painter, const QSize& size) override;
  void canvas_mouse_press(QMouseEvent* event) override;
  void canvas_mouse_move(QMouseEvent* event) override;
  void canvas_mouse_release(QMouseEvent* event) override;
  void canvas_double_click(QMouseEvent* event) override;
  void canvas_wheel(QWheelEvent* event) override;
  void canvas_context_menu(QContextMenuEvent* event) override;
  void canvas_key(QKeyEvent* event) override;
  void canvas_leave() override;
  void canvas_visibility(bool visible) override;

 private:
  void build_ui(CanvasBackend backend);
  void rebuild();  // recompute the view from data, window and filter
  void show_detail();
  void sync_orbit();
  std::optional<Pick> pick_at_point(const QPoint& pos) const;
  PaintState paint_state() const;
  void fail(const QString& message);

  rp::dashboard::ApiClient* api_ = nullptr;
  int generation_ = 0;
  bool in_flight_ = false;

  TopologyData data_;
  int64_t now_ms_ = 0;
  bool loaded_ = false;
  WindowPreset window_ = kDefaultWindow;
  std::optional<std::string> filter_;
  TopologyView view_;
  Camera camera_ = default_camera();
  bool auto_fit_ = true;
  std::optional<Pick> hover_;
  std::optional<Pick> selected_;
  bool orbit_ = false;
  bool canvas_visible_ = false;
  QTimer orbit_timer_;
  std::optional<QPoint> press_pos_;
  QPoint last_drag_pos_;
  bool dragging_ = false;
  bool uses_opengl_ = false;

  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QLabel* subtitle_label_ = nullptr;
  QLabel* updated_label_ = nullptr;
  QComboBox* window_box_ = nullptr;
  QPushButton* filter_chip_ = nullptr;
  QPushButton* orbit_btn_ = nullptr;
  QPushButton* reset_btn_ = nullptr;
  QPushButton* refresh_btn_ = nullptr;
  QWidget* canvas_ = nullptr;
  QLabel* readout_label_ = nullptr;
  QLabel* detail_label_ = nullptr;
  QTreeWidget* marks_list_ = nullptr;
};

class CaTopologyScreen : public rp::dashboard::Screen {
 public:
  explicit CaTopologyScreen(QWidget* parent, CanvasBackend backend = CanvasBackend::kAuto);

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  void on_deactivated() override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

  CaTopologyWidget* topology_widget() const { return widget_; }

 private:
  CaTopologyWidget* widget_ = nullptr;
};

}  // namespace rp::dashboard::ca_topology
