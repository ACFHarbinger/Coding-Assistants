// Offscreen smoke test for the ca-topology screen: a seeded graph renders (not blank,
// node colours where the core projects the nodes) in all three themes, and clicks,
// right clicks, the wheel, the window box and the orbit toggle do what the React
// view does. Sections 1-6 feed data straight to set_data(); section 7 reads it from a
// fake CA control on 127.0.0.1 port 0 through the dashboard's ApiClient.

#include <QApplication>
#include <QComboBox>
#include <QDateTime>
#include <QElapsedTimer>
#include <QHostAddress>
#include <QImage>
#include <QMouseEvent>
#include <QPointer>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimeZone>
#include <QWheelEvent>

#include <algorithm>
#include <cmath>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "net/api_client.hpp"

#include "screens/ca_topology/ca_topology_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

using namespace rp::dashboard::ca_topology;

int g_failures = 0;
int g_qt_warnings = 0;
QtMessageHandler g_previous_handler = nullptr;

// Counts Qt warnings (and worse) so teardown can assert none were logged.
void count_warnings(QtMsgType type, const QMessageLogContext& context, const QString& message) {
  if (type != QtDebugMsg && type != QtInfoMsg) ++g_qt_warnings;
  if (g_previous_handler) g_previous_handler(type, context, message);
}

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string iso(int64_t ms) {
  return QDateTime::fromMSecsSinceEpoch(ms, QTimeZone::utc()).toString(Qt::ISODateWithMs).toStdString();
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


// A fake CA control: answers GET <path> (query included) from a table, records every
// path it was asked for, and can hold replies back until release().
class FakeControl : public QObject {
 public:
  FakeControl() {
    listening_ = server_.listen(QHostAddress::LocalHost, 0);
    if (!listening_)
      std::cerr << "FakeControl: cannot listen on 127.0.0.1 port 0: " << server_.errorString().toStdString()
                << "\n";
    QObject::connect(&server_, &QTcpServer::newConnection, this, [this] {
      while (QTcpSocket* sock = server_.nextPendingConnection()) {
        QObject::connect(sock, &QTcpSocket::readyRead, sock, [this, sock] { on_read(sock); });
        QObject::connect(sock, &QTcpSocket::disconnected, sock, &QObject::deleteLater);
      }
    });
  }
  void route(const std::string& path, int status, const std::string& body) { routes_[path] = {status, body}; }
  void set_hold(bool hold) { hold_ = hold; }
  void release() {
    hold_ = false;
    for (auto& [sock, path] : held_)
      if (sock) answer(sock, path);
    held_.clear();
  }
  const std::vector<std::string>& seen() const { return seen_; }
  bool listening() const { return listening_; }
  rp::dashboard::ApiTarget target() const {
    const int port = server_.serverPort();
    rp::dashboard::ParsedControlUrl url{"http", "127.0.0.1", port, "http://127.0.0.1:" + std::to_string(port)};
    return {url, {}};
  }

 private:
  void on_read(QTcpSocket* sock) {
    QByteArray& buf = buffers_[sock];
    buf += sock->readAll();
    const int end = buf.indexOf("\r\n\r\n");
    if (end < 0) return;
    const QList<QByteArray> line = buf.left(buf.indexOf("\r\n")).split(' ');
    const std::string path = line.size() > 1 ? line[1].toStdString() : std::string();
    buffers_.erase(sock);
    seen_.push_back(path);
    if (hold_) {
      held_.push_back({QPointer<QTcpSocket>(sock), path});
      return;
    }
    answer(sock, path);
  }
  void answer(QTcpSocket* sock, const std::string& path) {
    auto it = routes_.find(path);
    const int status = it == routes_.end() ? 404 : it->second.first;
    const QByteArray body =
        QByteArray::fromStdString(it == routes_.end() ? R"({"error":"no such route"})" : it->second.second);
    sock->write("HTTP/1.1 " + QByteArray::number(status) + (status == 200 ? " OK" : " Error") +
                "\r\nContent-Type: application/json\r\nContent-Length: " + QByteArray::number(body.size()) +
                "\r\nConnection: close\r\n\r\n" + body);
    sock->disconnectFromHost();
  }

  QTcpServer server_;
  std::map<std::string, std::pair<int, std::string>> routes_;
  std::map<QTcpSocket*, QByteArray> buffers_;
  std::vector<std::pair<QPointer<QTcpSocket>, std::string>> held_;
  std::vector<std::string> seen_;
  bool hold_ = false;
  bool listening_ = false;
};

// Runs the event loop until `done` or `ms` pass; returns `done()`.
bool wait_for(QApplication& app, const std::function<bool()>& done, int ms = 5000) {
  QElapsedTimer timer;
  timer.start();
  while (!done() && timer.elapsed() < ms) app.processEvents(QEventLoop::AllEvents, 20);
  return done();
}

void seed_routes(FakeControl& control) {
  control.route("/ca/agents", 200,
                R"([{"id":"claude","display_name":"Claude"},{"id":"cross/cursor","display_name":"Cursor"},)"
                R"({"id":"grok","display_name":"Grok"}])");
  control.route("/ca/metrics", 200,
                R"([{"agent_id":"claude","lines_written":40,"tokens_used":1200,"tokens_cached":300,"provider_calls":12}])");
  control.route("/ca/messages", 200,
                R"([{"id":"m1","from_agent":"claude","to_agent":"grok","kind":"message","status":"pending",)"
                R"("created_at":"2026-12-02T12:00:00+00:00","body":"hi","task_id":null}])");
  control.route("/ca/wakes", 200, R"([{"id":"w1","target_agent":"claude","status":"pending","created_at":null}])");
  control.route("/ca/budget?agent=claude", 200, "null");
  control.route("/ca/budget?agent=cross%2Fcursor", 200, "null");
  control.route("/ca/budget?agent=grok", 200,
                R"({"agent_id":"grok","limit_units":10,"spent_units":10,"paused":true})");
}

// 7. The read chain against a fake CA control.
void test_refresh_chain(QApplication& app) {
  using rp::dashboard::common::ScreenStatusStrip;
  FakeControl control;
  check(control.listening(), "the fake control listens on 127.0.0.1 (is loopback up?)");
  if (!control.listening()) return;
  seed_routes(control);
  rp::dashboard::ApiClient api(control.target());
  CaTopologyScreen screen(nullptr, CanvasBackend::kPainter);
  rp::dashboard::ScreenContext ctx;
  ctx.api = &api;
  screen.attach(ctx);
  CaTopologyWidget* w = screen.topology_widget();
  w->resize(900, 600);

  // Happy path: agents, then metrics, messages, wakes and one budget per agent.
  screen.on_activated({"ca-topology", {}});
  check(w->reading() && !w->refresh_button()->isEnabled(), "a read is in flight and Refresh waits");
  check(wait_for(app, [w] { return !w->reading(); }), "the read finishes");
  const TopologyData& d = w->data();
  check(d.agents.size() == 3 && d.metrics.size() == 1 && d.messages.size() == 1 && d.wakes.size() == 1,
        "agents, metrics, messages and wakes are read");
  check(d.budgets.size() == 1 && d.budgets[0].agent_id == "grok" && d.budgets[0].paused,
        "only the non-null budget is kept");
  const auto& seen = control.seen();
  check(std::find(seen.begin(), seen.end(), "/ca/budget?agent=cross%2Fcursor") != seen.end(),
        "a slash in an agent id is URL-encoded in the budget query");
  check(seen.size() == 7 && seen[0] == "/ca/agents", "agents first, then 3 lists and 3 budgets");
  check(w->status_strip()->state() == ScreenStatusStrip::State::Hidden && w->refresh_button()->isEnabled(),
        "a good read clears the strip and re-enables Refresh");
  check(w->view().graph.nodes.size() == 4, "the Hub and three agents are drawn");

  // One failing list: the strip shows the first error, the old data stays, Refresh comes back.
  control.route("/ca/wakes", 500, R"({"error":"store is locked"})");
  w->refresh();
  check(wait_for(app, [w] { return !w->reading(); }), "the failing read finishes");
  const QString text = w->status_strip()->text();
  check(text.contains("GET /ca/wakes"), "the strip names the failing route (" + text.toStdString() + ")");
  check(w->refresh_button()->isEnabled() && w->data().agents.size() == 3, "Refresh is back; the old data stays");

  // The agent list failing stops the read before the other lists are asked for.
  control.route("/ca/agents", 503, R"({"error":"starting"})");
  const std::size_t before = control.seen().size();
  w->refresh();
  check(wait_for(app, [w] { return !w->reading(); }), "the failing agent read finishes");
  check(control.seen().size() == before + 1 && w->status_strip()->text().contains("GET /ca/agents"),
        "an agent-list failure reads nothing else and says so");

  // Control is back: the shell re-activates the active screen, which reads again.
  seed_routes(control);
  screen.on_activated({"ca-topology", {}});
  check(wait_for(app, [w] { return !w->reading(); }) &&
            w->status_strip()->state() == ScreenStatusStrip::State::Hidden && w->data().wakes.size() == 1,
        "re-activating after a failure reads the data again");

  // A new client drops the replies still due from the old one, with no refresh after
  // the switch: the late agent list is ignored and asks the new client for nothing.
  FakeControl other;
  check(other.listening(), "the second fake control listens");
  seed_routes(other);
  other.route("/ca/agents", 200, R"([{"id":"kimi","display_name":"Kimi"}])");
  other.route("/ca/budget?agent=kimi", 200, "null");
  rp::dashboard::ApiClient other_api(other.target());
  control.route("/ca/agents", 200, R"([{"id":"stale","display_name":"Stale"}])");
  control.route("/ca/budget?agent=stale", 200, "null");
  other.route("/ca/budget?agent=stale", 200, "null");  // so an accepted stale read would complete
  control.set_hold(true);
  {
    const std::size_t asked = control.seen().size();
    w->refresh();
    check(wait_for(app, [&control, asked] { return control.seen().size() == asked + 1; }) &&
              control.seen().back() == "/ca/agents",
          "the held read asked for the agent list");
  }
  check(w->reading(), "the old client's agent read is held (no refresh after the switch)");
  w->set_api(&other_api);
  control.release();
  {
    QElapsedTimer settle;
    settle.start();
    while (settle.elapsed() < 300) app.processEvents(QEventLoop::AllEvents, 20);
  }
  check(other.seen().empty(), "a late agent list from the old client reads nothing through the new client");
  check(!w->reading() && w->data().agents.size() == 3 &&
            std::none_of(w->data().agents.begin(), w->data().agents.end(),
                         [](const Agent& a) { return a.id == "stale"; }),
        "a late agent list from the old client is ignored without a refresh");

  // The same, with a refresh on the new client before the old reply lands.
  w->set_api(&api);
  seed_routes(control);
  control.set_hold(true);
  {
    const std::size_t asked = control.seen().size();
    w->refresh();
    check(wait_for(app, [&control, asked] { return control.seen().size() == asked + 1; }) &&
              control.seen().back() == "/ca/agents",
          "the held read asked for the agent list");
  }
  check(w->reading(), "the old client's agent read is held");
  w->set_api(&other_api);
  check(!w->reading() && w->refresh_button()->isEnabled(), "switching clients ends the old read");
  w->refresh();
  check(wait_for(app, [w] { return !w->reading(); }), "the new client's read finishes");
  control.release();
  QElapsedTimer settle;
  settle.start();
  while (settle.elapsed() < 300) app.processEvents(QEventLoop::AllEvents, 20);
  check(w->data().agents.size() == 1 && w->data().agents[0].id == "kimi" && !w->reading(),
        "a late reply from the old client is ignored");
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  g_previous_handler = qInstallMessageHandler(count_warnings);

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
    QPointer<CaTopologyWidget> widget_alive(doomed);
    QPointer<QWidget> canvas_alive(doomed->canvas());
    const int warnings_before = g_qt_warnings;
    delete doomed;
    // Spin past several orbit ticks and the deferred deletes.
    QElapsedTimer after;
    after.start();
    while (after.elapsed() < 100) app.processEvents(QEventLoop::AllEvents, 10);
    check(widget_alive.isNull() && canvas_alive.isNull(), "the widget and its canvas are gone");
    check(g_qt_warnings == warnings_before, "deleting a visible, orbiting widget logs no Qt warning");
  }

  test_refresh_chain(app);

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
