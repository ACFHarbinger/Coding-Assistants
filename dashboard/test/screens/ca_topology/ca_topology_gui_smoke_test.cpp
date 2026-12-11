// Offscreen smoke test for the ca-topology screen: a seeded graph renders (not blank,
// node colours where the core projects the nodes) in all three themes, and clicks,
// right clicks, the wheel, the window box and the orbit toggle do what the React
// view does. No server and no API client: data is fed straight to set_data().

#include <QApplication>
#include <QComboBox>
#include <QDateTime>
#include <QElapsedTimer>
#include <QImage>
#include <QMouseEvent>
#include <QWheelEvent>

#include <cmath>
#include <iostream>
#include <set>
#include <string>

#include "screens/ca_topology/ca_topology_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

using namespace rp::dashboard::ca_topology;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string iso(int64_t ms) {
  return QDateTime::fromMSecsSinceEpoch(ms, QTimeZone::UTC).toString(Qt::ISODateWithMs).toStdString();
}

TopologyData seeded(int64_t now) {
  TopologyData d;
  d.agents = {{"claude", "Claude"}, {"codex", "Codex"}, {"kimi", "Kimi"}, {"gemini", "Gemini"}, {"grok", "Grok"}};
  d.metrics = {{"claude", 420, 12000, 3000, 17}, {"codex", 90, 8000, 0, 9}};
  d.budgets = {{"grok", 10, 10, true}};
  d.messages = {
      {"m1", "claude", "codex", "message", "pending", iso(now - 5 * 60'000), "review the diff"},
      {"m2", "codex", "claude", "message", "done", iso(now - 4 * 60'000), "done"},
      {"g1", "claude", "kimi", "message", "done", iso(now - 3 * 60'000), "/goal [GOAL] write tests"},
  };
  d.wakes = {{"w1", "gemini", "pending", iso(now - 2 * 60'000)}};
  return d;
}

QColor tone(const char* hex) { return QColor(QString::fromLatin1(hex)); }

// The pixel's hue is close to the tone's (spheres are shaded, so compare hue only).
bool hue_near(const QColor& pixel, const QColor& expected) {
  const int a = pixel.hsvHue();
  const int b = expected.hsvHue();
  if (a < 0 || b < 0) return false;
  const int d = std::abs(a - b);
  return std::min(d, 360 - d) <= 20 && pixel.hsvSaturation() > 60;
}

Projected centre(const TopologyView& view, const Camera& camera, const QSize& size, const std::string& id) {
  const Frame f = project_scene(view.scene, camera, size.width(), size.height(), 0);
  for (const FrameNode& n : f.nodes)
    if (view.scene.nodes[n.index].id == id) return n.center;
  return {};
}

int distinct_colours(const QImage& img) {
  std::set<QRgb> colours;
  for (int y = 0; y < img.height(); y += 4)
    for (int x = 0; x < img.width(); x += 4) colours.insert(img.pixel(x, y));
  return static_cast<int>(colours.size());
}

void click(QWidget* w, const QPointF& at, Qt::MouseButton button) {
  QMouseEvent press(QEvent::MouseButtonPress, at, w->mapToGlobal(at), button, button, Qt::NoModifier);
  QApplication::sendEvent(w, &press);
  QMouseEvent release(QEvent::MouseButtonRelease, at, w->mapToGlobal(at), button, Qt::NoButton, Qt::NoModifier);
  QApplication::sendEvent(w, &release);
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  CaTopologyScreen screen(nullptr);
  check(screen.descriptor().id == "ca-topology", "screen id is ca-topology");
  check(screen.descriptor().group == "Agents", "screen sits in the Agents group");
  screen.attach(rp::dashboard::ScreenContext{});  // no API client: refresh is a no-op
  screen.on_activated({"ca-topology", {{"window", "7d"}}});

  CaTopologyWidget* w = screen.topology_widget();
  check(!w->uses_opengl(), "the offscreen platform gets the painter canvas");
  check(w->window_preset() == WindowPreset::k7d, "a window param selects the window");
  w->resize(1100, 820);
  w->show();
  app.processEvents();
  check(w->marks_list()->topLevelItemCount() == 0, "nothing read yet: no marks");
  check(w->detail_label()->text().contains("Not read yet"), "nothing read yet: the detail says so");

  w->set_window(WindowPreset::k24h);
  const int64_t now = QDateTime::currentMSecsSinceEpoch();
  w->set_data(seeded(now), now);
  app.processEvents();

  const TopologyView& view = w->view();
  check(view.graph.nodes.size() == 6, "the Hub and five agents");
  check(view.graph.edges.size() == 4, "msg claude->codex, msg codex->claude, goal claude->kimi, wake gemini");
  check(w->marks_list()->topLevelItemCount() == 10, "one mark row per node and edge");
  check(w->marks_list()->topLevelItem(1)->text(0).startsWith("Claude"), "mark rows name their node");
  check(w->subtitle_label()->text().contains("last 24h"), "subtitle names the window");

  // 1. The rendered frame is not blank, and node colours sit where the core projects nodes.
  const QSize size(900, 560);
  for (const char* theme : {"velvet", "obsidian", "parchment"}) {
    w->setProperty("theme_id", QString::fromLatin1(theme));
    const auto& pal = rp::dashboard::palette_for(theme);
    const QImage img = w->render_image(size);
    const std::string t(theme);
    check(!img.isNull() && img.size() == size, t + ": image size");
    check(distinct_colours(img) > 40, t + ": the frame is not blank");
    const Projected hub = centre(view, w->camera_for(size), size, "hub");
    check(hue_near(img.pixelColor(qRound(hub.x), qRound(hub.y)), tone(pal.ok)), t + ": the Hub is the ok tone");
    const Projected claude = centre(view, w->camera_for(size), size, "claude");
    const QColor claude_px = img.pixelColor(qRound(claude.x), qRound(claude.y));
    check(hue_near(claude_px, tone(pal.info)),
          t + ": an active agent is the info tone (" + claude_px.name().toStdString() + " vs " + pal.info + ")");
    const Projected grok = centre(view, w->camera_for(size), size, "grok");
    check(hue_near(img.pixelColor(qRound(grok.x), qRound(grok.y)), tone(pal.error)),
          t + ": a paused agent is the error tone");
    check(img.pixelColor(3, size.height() - 3).name() == tone(pal.bg).name() ||
              img.pixelColor(3, size.height() - 3).lightness() - tone(pal.bg).lightness() < 12,
          t + ": the background comes from the palette");
  }
  w->setProperty("theme_id", QVariant());

  // 2. The live canvas paints the same thing (the screenshot path grabs the widget).
  QWidget* canvas = w->canvas();
  const QImage grabbed = canvas->grab().toImage();
  check(distinct_colours(grabbed) > 40, "the grabbed canvas is not blank");
  const Projected hub_live = centre(view, w->camera_for(canvas->size()), canvas->size(), "hub");
  const QPointF hub_dip(hub_live.x, hub_live.y);
  const qreal dpr = grabbed.devicePixelRatio();
  check(hue_near(grabbed.pixelColor(qRound(hub_dip.x() * dpr), qRound(hub_dip.y() * dpr)),
                 tone(rp::dashboard::palette_for("velvet").ok)),
        "the grabbed canvas draws the Hub where the core projects it");

  // 3. Left click selects (React opens the mark); right click filters to its agent.
  click(canvas, hub_dip, Qt::LeftButton);
  check(w->selected() && w->selected()->id == "hub", "clicking the Hub selects it");
  check(w->detail_label()->text().contains("Shared Hub"), "the detail shows the Hub's role");
  const Projected codex_live = centre(view, w->camera_for(canvas->size()), canvas->size(), "codex");
  click(canvas, QPointF(codex_live.x, codex_live.y), Qt::LeftButton);
  check(w->selected() && w->selected()->id == "codex", "clicking an agent selects it");
  check(w->detail_label()->text().contains("Provider calls: 9 calls"), "the agent detail shows its calls");

  w->activate(Pick{DrawKind::kLink, "goal:claude->kimi"}, Qt::LeftButton);
  check(w->detail_label()->text().contains("Latest message: g1"), "a goal edge names its latest message");
  w->activate(Pick{DrawKind::kLink, "goal:claude->kimi"}, Qt::RightButton);
  check(w->agent_filter() == std::optional<std::string>("claude"), "right click filters to the sender");
  check(w->filter_chip()->isVisible() && w->filter_chip()->text().contains("Claude"), "the filter chip shows");
  check(w->view().graph.nodes.size() == 4, "the filter keeps claude and its peers codex and kimi");
  w->filter_chip()->click();
  check(!w->agent_filter() && !w->filter_chip()->isVisible(), "the chip clears the filter");

  // Right click on the canvas, through a context-menu event.
  const Projected kimi_live = centre(w->view(), w->camera_for(canvas->size()), canvas->size(), "kimi");
  const QPoint kimi_at(qRound(kimi_live.x), qRound(kimi_live.y));
  QContextMenuEvent menu(QContextMenuEvent::Mouse, kimi_at, canvas->mapToGlobal(kimi_at));
  QApplication::sendEvent(canvas, &menu);
  check(w->agent_filter() == std::optional<std::string>("kimi"), "a canvas right click filters to that agent");
  w->set_agent_filter(std::nullopt);

  // 4. Wheel zoom, double-click reset, the window box and the orbit toggle.
  check(w->auto_fit(), "the camera starts fitted to the canvas");
  const double before = w->camera_for(canvas->size()).distance;
  QWheelEvent wheel(QPointF(10, 10), canvas->mapToGlobal(QPointF(10, 10)), QPoint(), QPoint(0, 120),
                    Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
  QApplication::sendEvent(canvas, &wheel);
  check(w->camera_for(canvas->size()).distance < before && !w->auto_fit(), "the wheel zooms in");
  w->reset_camera();
  check(w->auto_fit() && std::abs(w->camera_for(canvas->size()).distance - before) < 1e-9,
        "reset restores the fitted camera");

  w->window_box()->setCurrentIndex(w->window_box()->findData(QStringLiteral("1h")));
  check(w->window_preset() == WindowPreset::k1h && w->subtitle_label()->text().contains("last 1h"),
        "the window box changes the window");

  w->orbit_button()->click();
  check(w->orbit_running(), "the orbit toggle starts the loop while visible");
  const double yaw0 = w->camera().yaw;
  QElapsedTimer timer;
  timer.start();
  while (timer.elapsed() < 120) app.processEvents(QEventLoop::AllEvents, 20);
  check(w->camera().yaw != yaw0, "the orbit turns the scene");
  screen.on_deactivated();
  check(!w->orbit_running(), "leaving the screen stops the orbit");
  w->set_orbit(true);
  w->hide();
  app.processEvents();
  check(!w->orbit_running(), "a hidden canvas pauses the orbit");
  w->set_orbit(false);

  // 5. An empty roster says so instead of drawing a graph.
  w->set_data(TopologyData{}, now);
  check(w->view().empty_roster && w->marks_list()->topLevelItemCount() == 0, "empty roster: no marks");
  check(distinct_colours(w->render_image(size)) > 1, "empty roster still paints its message");

  // 6. Deleting a visible widget mid-orbit, with a hover, tears down cleanly.
  {
    auto* doomed = new CaTopologyWidget(nullptr, CanvasBackend::kPainter);
    doomed->resize(700, 500);
    doomed->set_data(seeded(now), now);
    doomed->show();
    doomed->set_orbit(true);
    app.processEvents();
    const Projected hub_at = centre(doomed->view(), doomed->camera_for(doomed->canvas()->size()),
                                    doomed->canvas()->size(), "hub");
    QMouseEvent hover(QEvent::MouseMove, QPointF(hub_at.x, hub_at.y),
                      doomed->canvas()->mapToGlobal(QPointF(hub_at.x, hub_at.y)), Qt::NoButton, Qt::NoButton,
                      Qt::NoModifier);
    QApplication::sendEvent(doomed->canvas(), &hover);
    check(doomed->readout_label()->text().startsWith("Agents"), "hovering the Hub shows its readout");
    delete doomed;
    app.processEvents();
    check(true, "a visible, orbiting widget deletes cleanly");
  }

  const auto cmds = screen.commands();
  check(cmds.size() == 4 && cmds[0].id == "ca-topology.refresh", "four palette commands, refresh first");
  check(!screen.shortcuts().empty(), "canvas shortcuts are listed");

  if (g_failures == 0) {
    std::cout << "ca_topology_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_topology_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
