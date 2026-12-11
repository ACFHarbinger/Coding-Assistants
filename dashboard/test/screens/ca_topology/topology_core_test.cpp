// ca-topology core: time windows, parsing, coverage, the constellation graph, the 3D
// scene, the camera and picking. Cases named "<file>: <test>" are ported from the
// React tests under src/components/panels/dashboard/orion/.

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

#include "screens/ca_topology/topology_core.hpp"

namespace {

using namespace rp::dashboard::ca_topology;

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

bool near(double a, double b, double eps = 1e-6) { return std::fabs(a - b) <= eps; }

constexpr int64_t kMin = 60'000;
constexpr int64_t kHour = 60 * kMin;

// Epoch ms as the store writes it: RFC 3339 with milliseconds and "+00:00".
std::string iso(int64_t ms) {
  const std::time_t secs = static_cast<std::time_t>(ms / 1000);
  std::tm tm{};
  gmtime_r(&secs, &tm);
  char buf[64];
  std::snprintf(buf, sizeof buf, "%04d-%02d-%02dT%02d:%02d:%02d.%03d+00:00", tm.tm_year + 1900, tm.tm_mon + 1,
                tm.tm_mday, tm.tm_hour, tm.tm_min, tm.tm_sec, static_cast<int>(ms % 1000));
  return buf;
}

const GraphNode* node(const Constellation& g, const std::string& id) {
  for (const GraphNode& n : g.nodes)
    if (n.id == id) return &n;
  return nullptr;
}

const GraphEdge* edge(const Constellation& g, const std::string& id) {
  for (const GraphEdge& e : g.edges)
    if (e.id == id) return &e;
  return nullptr;
}

// ListCoverageWindows.test.tsx probe(): claude, codex, kimi; `m` claude -> codex
// messages and `w` codex wakes, one a minute from 30 s ago (the first ten wakes pending).
TopologyData probe(int64_t now, std::size_t m = kMessageListLimit, std::size_t w = kWakeListLimit) {
  TopologyData d;
  d.agents = {{"claude", "Claude"}, {"codex", "Codex"}, {"kimi", "Kimi"}};
  d.metrics = {{"claude", 40, 1200, 300, 7}, {"codex", 10, 800, 0, 3}};
  for (std::size_t i = 0; i < m; ++i) {
    d.messages.push_back({"m" + std::to_string(i), "claude", "codex", "message", "done",
                          iso(now - static_cast<int64_t>(i) * kMin - kMin / 2), "hello " + std::to_string(i)});
  }
  for (std::size_t i = 0; i < w; ++i) {
    d.wakes.push_back({"w" + std::to_string(i), "codex", i < 10 ? "pending" : "delivered",
                       iso(now - static_cast<int64_t>(i) * kMin - kMin / 2)});
  }
  return d;
}

void test_time() {
  check(parse_hub_time("2026-12-02T12:00:00+00:00") == 1796212800000LL, "RFC 3339 with +00:00");
  check(parse_hub_time("2026-12-02T12:00:00Z") == 1796212800000LL, "RFC 3339 with Z");
  check(parse_hub_time("2026-12-02T12:00:00.123+00:00") == 1796212800123LL, "3 fraction digits");
  check(parse_hub_time("2026-12-02T12:00:00.123456+00:00") == 1796212800123LL, "6 fraction digits truncate");
  check(parse_hub_time("2026-12-02T12:00:00.123456789+00:00") == 1796212800123LL, "9 fraction digits truncate");
  check(parse_hub_time("2026-12-02T12:00:00.5Z") == 1796212800500LL, "one fraction digit is tenths");
  check(parse_hub_time("2026-12-02T14:30:00+02:30") == 1796212800000LL, "a positive offset");
  check(parse_hub_time("2026-12-02T09:00:00-03:00") == 1796212800000LL, "a negative offset");
  check(parse_hub_time("2026-12-02") == 1796169600000LL, "a date alone is UTC midnight");
  check(parse_hub_time("1970-01-01T00:00:00+00:00") == 0, "the epoch");
  check(parse_hub_time("2024-02-29T00:00:00Z").has_value(), "a leap day");
  check(!parse_hub_time("2026-02-29T00:00:00Z"), "not a leap year");
  check(!parse_hub_time("not a time"), "garbage");
  check(!parse_hub_time(""), "empty");
  check(!parse_hub_time("2026-12-02T25:00:00Z"), "hour 25");
  check(!parse_hub_time("2026-12-02T12:00:00+00:00x"), "trailing text");
  check(parse_hub_time(iso(1796212800123LL)) == 1796212800123LL, "test iso() round trip");

  const int64_t now = 1796212800000LL;
  check(window_since_ms(WindowPreset::k1h, now) == now - kHour, "1h window start");
  check(window_since_ms(WindowPreset::k30d, now) == now - 30 * 24 * kHour, "30d window start");
  check(!window_since_ms(WindowPreset::kAll, now), "all has no start");
  check(in_hub_window(iso(now - kHour), WindowPreset::k1h, now), "the window start is inside");
  check(!in_hub_window(iso(now - kHour - 1), WindowPreset::k1h, now), "before the start is outside");
  check(!in_hub_window(iso(now + 1), WindowPreset::kAll, now), "after now is outside, even in all");
  check(!in_hub_window("", WindowPreset::kAll, now), "no timestamp is outside");
  check(hub_window_label(WindowPreset::k24h) == "last 24h", "window label");
  check(hub_window_label(WindowPreset::kAll) == "all time", "all label");
  check(parse_window("7d") == WindowPreset::k7d && !parse_window("2d"), "window ids");
  // hubWindow.ts: presets 1h, 24h, 7d, 30d, all; default 24h
  // (LiveOrionTopology.test.tsx: "defaults to the 24h window with the five Activity presets").
  check(window_presets().size() == 5 && kDefaultWindow == WindowPreset::k24h, "five presets, 24h default");
}

void test_parsing() {
  std::vector<Agent> agents;
  check(parse_agents(R"([{"id":"cross/claude","display_name":"Claude","created_at":"x","team_member":true},
                          {"id":"codex","display_name":"Codex"}, 7])",
                     agents),
        "agents parse");
  check(agents.size() == 2 && agents[0].id == "cross/claude" && agents[1].display_name == "Codex",
        "agent rows read, non-objects skipped");
  std::string error;
  check(!parse_agents(R"({"error":"x"})", agents, &error) && !error.empty(), "an object is not an agent list");
  check(!parse_agents("not json", agents, &error) && error.find("not JSON") != std::string::npos, "bad JSON");

  std::vector<Metric> metrics;
  check(parse_metrics(R"([{"agent_id":"claude","lines_written":40,"tokens_used":1200,"tokens_cached":300,
                           "provider_calls":12345,"output_chars":9,"updated_at":"t"}])",
                      metrics) &&
            metrics.size() == 1 && metrics[0].provider_calls == 12345 && metrics[0].tokens_used == 1200,
        "metrics parse");

  std::optional<Budget> budget;
  check(parse_budget("null", budget) && !budget, "a null budget");
  check(parse_budget(R"({"agent_id":"claude","limit_units":10,"spent_units":2.5,"paused":true})", budget) &&
            budget && budget->paused && near(budget->spent_units, 2.5) && near(budget->limit_units, 10),
        "a budget");
  check(!parse_budget("[]", budget, &error), "an array is not a budget");

  std::vector<Message> messages;
  check(parse_messages(R"([{"id":"m1","from_agent":"a","to_agent":"b","kind":"message","status":"pending",
                            "created_at":"2026-12-02T12:00:00+00:00","body":"/goal [GOAL] x","task_id":null}])",
                       messages) &&
            messages.size() == 1 && is_goal_message(messages[0]) && messages[0].status == "pending",
        "messages parse");
  std::vector<Wake> wakes;
  check(parse_wakes(R"([{"id":"w1","target_agent":"b","status":"pending","created_at":null}])", wakes) &&
            wakes.size() == 1 && wakes[0].created_at.empty(),
        "wakes parse; a null time reads empty");

  check(budget_path("cross/claude") == "/ca/budget?agent=cross%2Fclaude", "agent ids are URL-encoded");
}

void test_coverage() {
  // ListCoverageWindows.test.tsx: "listCoverage: the one window-aware rule (#382)".
  const int64_t now = parse_hub_time("2026-12-02T12:00:00Z").value();
  auto rows = [&](std::size_t limit, int64_t oldest) {
    std::vector<std::string> out(limit - 1, iso(now));
    out.push_back(iso(oldest));
    return out;
  };
  // "a list below its cap is complete in every window"
  for (WindowPreset preset : {WindowPreset::k1h, WindowPreset::k24h, WindowPreset::kAll}) {
    const ListCoverage c = list_coverage(rows(kMessageListLimit - 1, now - 30 * 24 * kHour), kMessageListLimit, preset, now);
    check(!c.coverage_start && !c.partial, "below the cap is complete (" + window_id(preset) + ")");
  }
  // "at the cap a window is exact when it starts at or after the oldest loaded row, else
  // partial; `all` is always partial"
  const auto boundary = rows(kWakeListLimit, now - kHour);
  const ListCoverage exact = list_coverage(boundary, kWakeListLimit, WindowPreset::k1h, now);
  check(exact.coverage_start == now - kHour && !exact.partial, "a 1h window from the oldest row is exact");
  check(list_coverage(boundary, kWakeListLimit, WindowPreset::k24h, now).partial, "24h reaches past coverage");
  check(list_coverage(boundary, kWakeListLimit, WindowPreset::kAll, now).partial, "all is partial at the cap");
  check(list_coverage(rows(kWakeListLimit, now - kHour + 1), kWakeListLimit, WindowPreset::k1h, now).partial,
        "one ms short of the window is partial");
  // "at the cap with no parseable timestamp, every window is partial"
  const std::vector<std::string> blank(kMessageListLimit, "not a time");
  for (WindowPreset preset : {WindowPreset::k1h, WindowPreset::k30d, WindowPreset::kAll}) {
    const ListCoverage c = list_coverage(blank, kMessageListLimit, preset, now);
    check(c.coverage_start == kNoCoverage && c.partial, "no parseable time: partial (" + window_id(preset) + ")");
  }
  // "each list is judged on its own" (the coverage half of that test)
  std::vector<Message> m;
  for (const std::string& at : rows(kMessageListLimit, now - 3 * kHour)) m.push_back({"", "a", "b", "", "done", at, ""});
  std::vector<Wake> w;
  for (const std::string& at : rows(kWakeListLimit - 1, now - 48 * kHour)) w.push_back({"", "b", "done", at});
  const Coverage c = topology_coverage(m, w, WindowPreset::k24h, now);
  check(c.messages_partial && !c.wakes_partial && c.messages_coverage_start == now - 3 * kHour &&
            !c.wakes_coverage_start,
        "each list is judged on its own");
  check(partial_lists_label(c) == std::string("messages"), "partial label names the messages");
  check(partial_lists_label(Coverage{true, true, 0, 0}) == std::string("messages and wakes"), "both lists");
  check(!partial_lists_label(Coverage{}), "nothing partial");
}

void test_constellation() {
  const int64_t now = parse_hub_time("2026-12-02T12:00:00Z").value();

  // ListCoverageWindows.test.tsx "Constellation coverage (#382)": "partial: Kimi is
  // neither idle nor quiet, edge counts are floors".
  {
    const TopologyView v = build_view(probe(now), WindowPreset::k24h, now, std::nullopt);
    const GraphNode* kimi = node(v.graph, "kimi");
    check(kimi && kimi->tone == Tone::kUnknown, "partial: Kimi is unknown, not idle");
    check(kimi && kimi->role == "No loaded events (last 24h; older rows not loaded)", "partial: Kimi's role");
    const GraphEdge* msg = edge(v.graph, "msg:claude->codex");
    check(msg && format_mark_value(msg->mark) == "\xE2\x89\xA5 200 messages", "partial: messages are a floor");
    check(msg && msg->mark.provenance == Provenance::kEstimated, "partial: the floor is estimated");
    const GraphEdge* wake = edge(v.graph, "wake:codex");
    check(wake && format_mark_value(wake->mark) == "\xE2\x89\xA5 100 wakes", "partial: wakes are a floor");
    check(wake && wake->active && wake->source == "hub", "pending wakes make an active edge from the Hub");
    check(v.subtitle.find("only the newest messages and wakes are loaded") != std::string::npos,
          "partial: the subtitle says which lists are cut");
  }
  // "exact: in a 1h window inside coverage Kimi is quiet and edge counts are measured"
  {
    const TopologyView v = build_view(probe(now), WindowPreset::k1h, now, std::nullopt);
    const GraphNode* kimi = node(v.graph, "kimi");
    check(kimi && kimi->tone == Tone::kIdle && kimi->role == "Quiet (last 1h)", "exact: Kimi is quiet");
    const GraphEdge* msg = edge(v.graph, "msg:claude->codex");
    check(msg && format_mark_value(msg->mark) == "60 messages" && msg->mark.provenance == Provenance::kMeasured,
          "exact: 60 messages, measured");
    check(msg && !msg->active, "done messages make an inactive edge");
    const GraphEdge* wake = edge(v.graph, "wake:codex");
    check(wake && format_mark_value(wake->mark) == "60 wakes", "exact: 60 wakes");
    check(v.subtitle.find("only the newest") == std::string::npos, "exact: no partial note");
    const GraphNode* claude = node(v.graph, "claude");
    check(claude && claude->tone == Tone::kCyan && claude->role == "Active (last 1h)", "claude is active");
    check(claude && claude->metric == "7 calls" && claude->mark.value == 7.0, "provider calls on the agent mark");
    check(kimi && kimi->metric == "\xE2\x80\x94" && format_mark_value(kimi->mark) == "\xE2\x80\x94",
          "no metric row reads as an em dash");
    check(msg && msg->mark.target_kind == "message" && msg->mark.target_id == "m0",
          "the edge opens its latest message");
    check(wake && wake->mark.target_id == "w0", "the wake edge opens its latest wake");
  }

  // sceneModel.test.ts: "keeps one node per agent plus the Hub, and one link per pair
  // rather than per message".
  {
    TopologyData d;
    d.agents = {{"claude", "Claude"}, {"codex", "Codex"}};
    const std::string at = iso(now - kMin);
    d.messages = {{"m1", "claude", "codex", "message", "done", at, ""},
                  {"m2", "claude", "codex", "message", "done", at, ""},
                  {"g1", "claude", "codex", "message", "pending", at, "/goal [GOAL] review"}};
    d.wakes = {{"w1", "codex", "pending", iso(now - kMin)}};
    const TopologyView v = build_view(d, WindowPreset::k24h, now, std::nullopt);
    std::vector<std::string> node_ids, link_ids;
    for (const ScenePoint& p : v.scene.nodes) node_ids.push_back(p.id);
    for (const SceneLink& l : v.scene.links) link_ids.push_back(l.id);
    check((node_ids == std::vector<std::string>{"hub", "claude", "codex"}), "scene nodes: the Hub, then agents");
    check((link_ids == std::vector<std::string>{"msg:claude->codex", "goal:claude->codex", "wake:codex"}),
          "one link per pair and type, in first-seen order, then wakes");
    check(near(v.scene.nodes[0].position.x, 0) && near(v.scene.nodes[0].position.y, 0) &&
              near(v.scene.nodes[0].position.z, 0),
          "the Hub sits at the origin");
    check(!near(v.scene.nodes[1].position.x, 0), "claude sits off the origin");
    check(near(v.scene.nodes[1].position.x, kRingRadius) && near(v.scene.nodes[2].position.x, -kRingRadius),
          "two agents on opposite sides of the ring");
    check(near(v.scene.nodes[0].radius, 0.34) && near(v.scene.nodes[1].radius, 0.22), "node radii");
    const GraphEdge* goal = edge(v.graph, "goal:claude->codex");
    // LiveOrionTopology.test.tsx: "constellation draws goal sends as their own edges".
    check(goal && format_mark_value(goal->mark) == "1 goals" && goal->active, "goal sends are their own edge");
    check(edge(v.graph, "msg:claude->codex")->mark.value == 2.0, "the goal row is not on the message edge");
    check(v.marks.size() == 6, "one mark per node and edge");
    check(v.marks[0].kind == "hub" && format_mark_value(v.marks[0]) == "2 agents", "the Hub mark is the roster");
  }

  // ConstellationView.tsx rules: self-sends, unknown agents, out-of-window rows, a paused budget.
  {
    TopologyData d;
    d.agents = {{"a", "A"}, {"b", "B"}};
    d.budgets = {{"b", 10, 10, true}};
    d.messages = {{"1", "a", "a", "message", "done", iso(now - kMin), ""},
                  {"2", "a", "ghost", "message", "done", iso(now - kMin), ""},
                  {"3", "a", "b", "message", "done", iso(now - 2 * 24 * kHour), ""}};
    const Constellation g = build_constellation(d, WindowPreset::k24h, now, Coverage{});
    check(g.edges.empty(), "self-sends, unknown agents and old rows draw no edge");
    check(node(g, "b")->tone == Tone::kCrit && node(g, "b")->role == "Paused by budget", "a paused budget is crit");
    check(node(g, "b")->data[2].second == "10/10", "budget readout");
    check(node(g, "a")->tone == Tone::kCyan, "a self-send still marks the sender active");
    check(build_constellation(TopologyData{}, WindowPreset::k24h, now, Coverage{}).nodes.empty(),
          "no agents, no Hub");
    check(build_view(TopologyData{}, WindowPreset::k24h, now, std::nullopt).empty_roster, "empty roster");
  }

  // filterTopologyData with keepPeers (the 3D view registers filterKeepsPeers).
  {
    TopologyData d;
    d.agents = {{"a", "A"}, {"b", "B"}, {"c", "C"}};
    d.metrics = {{"a", 1, 1, 0, 1}, {"c", 1, 1, 0, 1}};
    d.messages = {{"1", "a", "b", "message", "done", iso(now - kMin), ""},
                  {"2", "c", "b", "message", "done", iso(now - kMin), ""}};
    d.wakes = {{"w", "c", "pending", iso(now - kMin)}};
    const TopologyData f = filter_topology_data(d, std::string("a"), true);
    check(f.agents.size() == 2 && f.agents[1].id == "b", "the filter keeps a and its peer b");
    check(f.messages.size() == 1 && f.wakes.empty() && f.metrics.size() == 1, "c's rows are dropped");
    check(filter_topology_data(d, std::string("a"), false).agents.size() == 1, "without peers only a stays");
    const TopologyView v = build_view(d, WindowPreset::k24h, now, std::string("a"));
    check(v.graph.nodes.size() == 3 && v.graph.edges.size() == 1, "the filtered view: Hub, a, b and one edge");
  }
}

void test_formats() {
  check(format_grouped(0) == "0" && format_grouped(999) == "999" && format_grouped(1000) == "1,000" &&
            format_grouped(1234567) == "1,234,567" && format_grouped(-1234) == "-1,234",
        "grouped integers");
  check(format_number(1234.56, 1) == "1,234.6" && format_number(2.0, 1) == "2" && format_number(0.05, 1) == "0.1",
        "one fraction digit, half away from zero");
  check(js_number(2.5) == "2.5" && js_number(10) == "10" && js_number(0.1) == "0.1" && js_number(-0.0) == "0",
        "Number#toString");
  Mark m;
  m.label = "Wakes";
  m.value = 3;
  m.unit = "wakes";
  m.bucket = "last 24h";
  check(format_mark_value(m) == "3 wakes", "a measured count");
  check(mark_readout(m) == "Wakes: 3 wakes \xC2\xB7 last 24h \xC2\xB7 measured", "the readout line");
  m.provenance = Provenance::kUnknown;
  check(format_mark_value(m) == "\xE2\x80\x94", "unknown provenance is an em dash");
  m.provenance = Provenance::kMeasured;
  m.value.reset();
  check(format_mark_value(m) == "\xE2\x80\x94", "no value is an em dash");
}

void test_theme() {
  for (std::string_view id : rp::dashboard::known_theme_ids()) {
    const auto& pal = rp::dashboard::palette_for(id);
    const std::string theme(id);
    check(std::string(tone_hex(pal, Tone::kOk)) == pal.ok, theme + ": ok tone");
    check(std::string(tone_hex(pal, Tone::kCrit)) == pal.error, theme + ": crit tone");
    check(std::string(tone_hex(pal, Tone::kCyan)) == pal.info, theme + ": active tone");
    check(std::string(tone_hex(pal, Tone::kUnknown)) == pal.text_muted, theme + ": unknown tone");
    check(std::string(link_hex(pal, true)) == pal.info && std::string(link_hex(pal, false)) == pal.text_muted,
          theme + ": link tones");
  }
}

void test_camera() {
  // mountWebglScene.ts: PerspectiveCamera(42) at (0, 3.4, 6.8) looking at the origin.
  const Camera cam = default_camera();
  const Vec3 eye = camera_position(cam);
  check(near(eye.x, 0) && near(eye.y, 3.4) && near(eye.z, 6.8), "default camera at (0, 3.4, 6.8)");
  check(near(cam.fov_degrees, 42.0), "42 degree field of view");

  const double w = 800, h = 600;
  const Projected origin = project(cam, Vec3{}, w, h);
  check(origin.visible && near(origin.x, 400) && near(origin.y, 300), "the origin projects to the centre");
  check(near(origin.depth, std::hypot(3.4, 6.8)), "depth of the origin is the camera distance");
  // A unit height at the origin spans (h/2)/tan(21 deg) * cos(pitch) / distance pixels.
  const Projected up = project(cam, Vec3{0, 1, 0}, w, h);
  check(up.y < origin.y, "up is up on screen");
  const Projected right = project(cam, Vec3{kRingRadius, 0, 0}, w, h);
  check(right.x > origin.x && near(right.y, origin.y), "+x is to the right, on the horizon line");
  const Projected front = project(cam, Vec3{0, 0, kRingRadius}, w, h);
  const Projected back = project(cam, Vec3{0, 0, -kRingRadius}, w, h);
  check(front.y > origin.y && back.y < origin.y, "the near ring point is lower than the far one");
  check(front.depth < back.depth && front.scale > back.scale, "nearer is larger");

  // The cinematic orbit turns the scene about Y: a quarter turn moves +x to the back
  // (three.js rotation.y = pi/2 sends (r, 0, 0) to (0, 0, -r)).
  Camera turned = cam;
  for (int i = 0; i < 1000; ++i) turned = orbit_step(turned);
  check(near(turned.yaw, std::remainder(1000 * kOrbitRadiansPerFrame, 2 * 3.14159265358979323846)),
        "orbit adds 0.008 rad a frame");
  Camera quarter = cam;
  quarter.yaw = 3.14159265358979323846 / 2;
  const Projected moved = project(quarter, Vec3{kRingRadius, 0, 0}, w, h);
  check(near(moved.x, back.x, 1e-6) && near(moved.y, back.y, 1e-6), "a quarter turn moves +x to the back");

  // orbitPolicy.test.ts: "runs the orbit loop only while the toggle is on, the view is
  // visible, and motion is allowed".
  check(!orbit_loop_allowed(false, true, false), "orbit off");
  check(!orbit_loop_allowed(true, false, false), "hidden");
  check(!orbit_loop_allowed(true, true, true), "reduced motion");
  check(orbit_loop_allowed(true, true, false), "on, visible, motion allowed");

  // Drag orbit and zoom stay inside their limits.
  const Camera steep = drag_camera(cam, 0, 10'000);
  check(near(steep.pitch, kMaxPitch), "pitch clamps at the top");
  check(near(drag_camera(cam, 0, -10'000).pitch, kMinPitch), "pitch clamps at the bottom");
  check(near(drag_camera(cam, 100, 0).yaw, 100 * kDragRadiansPerPixel), "drag turns the scene");
  check(near(zoom_camera(cam, 1).distance, cam.distance * 0.9), "one wheel step zooms 10%");
  check(near(zoom_camera(cam, 100).distance, kMinDistance) && near(zoom_camera(cam, -100).distance, kMaxDistance),
        "zoom clamps");
  check(!project(cam, Vec3{0, 3.4, 6.8}, w, h).visible, "a point at the camera is not drawn");

  // fit_camera: the ring fills the viewport at any yaw, centred; only the aspect ratio
  // counts.
  const Camera fitted = fit_camera(cam, w, h);
  check(near(fitted.pitch, cam.pitch) && near(fitted.yaw, cam.yaw), "the fit keeps pitch and yaw");
  check(fitted.distance >= kMinDistance && fitted.distance <= kMaxDistance, "the fit stays inside the zoom limits");
  check(fitted.shift_y < 0, "the fit lifts the ring, which sits below the centre");
  for (double yaw : {0.0, 0.7, 2.1, 4.0}) {
    Camera spin = fitted;
    spin.yaw = yaw;
    double y0 = h, y1 = 0;
    bool inside = true;
    for (int s = 0; s < 36; ++s) {
      const double t = 2 * 3.14159265358979323846 * s / 36;
      const Projected p = project(spin, Vec3{std::cos(t) * kRingRadius, 0, std::sin(t) * kRingRadius}, w, h);
      inside = inside && p.x > 0 && p.x < w && p.y > 0 && p.y < h;
      y0 = std::min(y0, p.y);
      y1 = std::max(y1, p.y);
    }
    check(inside, "the fitted ring stays in view at yaw " + std::to_string(yaw));
    check(std::fabs((y0 + y1) / 2 - h / 2) < h * 0.05, "the fitted ring is centred at yaw " + std::to_string(yaw));
  }
  Camera spun = cam;
  spun.yaw = 1.3;
  check(near(fit_camera(spun, w, h).distance, fitted.distance), "the fit does not depend on the yaw");
  check(near(fit_camera(cam, 1600, 1200).distance, fitted.distance, 1e-6), "only the aspect ratio counts");
  check(fit_camera(cam, 300, 600).distance > fitted.distance, "a narrow viewport is farther");

  // A canvas narrower than about 0.4:1 needs more than the zoom limit; the fit goes past
  // it (to kMaxFitDistance at most) rather than clip the ring.
  for (const auto& [nw, nh] : {std::pair{200.0, 2000.0}, std::pair{320.0, 1200.0}, std::pair{120.0, 1200.0}}) {
    const Camera thin = fit_camera(cam, nw, nh);
    bool in_view = thin.distance <= kMaxFitDistance;
    for (double yaw : {0.0, 0.9, 2.4}) {
      Camera spin = thin;
      spin.yaw = yaw;
      for (int s = 0; s < 36; ++s) {
        const double t = 2 * 3.14159265358979323846 * s / 36;
        const Projected p = project(spin, Vec3{std::cos(t) * kRingRadius, 0, std::sin(t) * kRingRadius}, nw, nh);
        in_view = in_view && p.visible && p.x > 0 && p.x < nw && p.y > 0 && p.y < nh;
      }
    }
    check(in_view, "a " + std::to_string(int(nw)) + "x" + std::to_string(int(nh)) + " canvas keeps the ring in view");
  }
  const Camera thin = fit_camera(cam, 200, 2000);
  check(thin.distance > kMaxDistance, "a 1:10 canvas fits past the zoom limit");
  check(zoom_camera(thin, 1).distance < thin.distance, "a far fitted camera still zooms in");
  check(near(zoom_camera(thin, -5).distance, thin.distance), "and does not zoom farther out");
}

void test_frame_and_pick() {
  const int64_t now = parse_hub_time("2026-12-02T12:00:00Z").value();
  TopologyData d;
  d.agents = {{"claude", "Claude"}, {"codex", "Codex"}, {"kimi", "Kimi"}, {"gemini", "Gemini"}};
  d.messages = {{"m1", "claude", "codex", "message", "pending", iso(now - kMin), ""}};
  d.wakes = {{"w1", "kimi", "pending", iso(now - kMin)}};
  const TopologyView v = build_view(d, WindowPreset::k24h, now, std::nullopt);
  const Camera cam = default_camera();
  const double w = 900, h = 600;
  const Frame f = project_scene(v.scene, cam, w, h);
  check(f.nodes.size() == 5 && f.links.size() == 2, "every node and link is in view");
  check(f.ring.size() == 73, "the ring is closed (72 segments)");
  check(f.draw_order.size() == 7, "one draw item per node and link");
  bool far_to_near = true;
  for (std::size_t i = 1; i < f.draw_order.size(); ++i)
    far_to_near = far_to_near && f.draw_order[i - 1].depth >= f.draw_order[i].depth;
  check(far_to_near, "draw order runs far to near");
  // Each sphere's on-screen radius is its world radius at its depth; the Hub is larger.
  bool sized = true;
  double hub_world = 0, agent_world = 0;
  for (const FrameNode& n : f.nodes) {
    const ScenePoint& p = v.scene.nodes[n.index];
    sized = sized && n.radius_px > 0 && near(n.radius_px, p.radius * n.center.scale, 1e-9);
    (p.hub ? hub_world : agent_world) = n.radius_px / n.center.scale;
  }
  check(sized, "every sphere's radius is its world radius times its depth scale");
  check(near(hub_world, kHubRadius) && near(agent_world, kAgentRadius) && hub_world > agent_world,
        "the Hub is drawn larger than an agent");

  auto center_of = [&](const std::string& id) {
    for (const FrameNode& n : f.nodes)
      if (v.scene.nodes[n.index].id == id) return n.center;
    return Projected{};
  };
  const Projected hub = center_of("hub");
  const auto hit_hub = pick_at(v.scene, f, hub.x, hub.y);
  check(hit_hub && hit_hub->kind == DrawKind::kNode && hit_hub->id == "hub", "clicking the Hub picks it");
  const Projected claude = center_of("claude");
  const auto hit_claude = pick_at(v.scene, f, claude.x, claude.y);
  check(hit_claude && hit_claude->id == "claude", "clicking an agent picks it, not the link ending there");
  const Projected codex = center_of("codex");
  const auto hit_link = pick_at(v.scene, f, (claude.x + codex.x) / 2, (claude.y + codex.y) / 2);
  check(hit_link && hit_link->kind == DrawKind::kLink && hit_link->id == "msg:claude->codex",
        "the middle of a link picks the link");
  check(!pick_at(v.scene, f, 2, 2), "an empty corner picks nothing");
  const Mark* mark = mark_for(v.graph, *hit_link);
  check(mark && mark->agent_id == "claude" && mark->label == "Messages", "the link's mark");
  check(mark_for(v.graph, Pick{DrawKind::kNode, "nobody"}) == nullptr, "an unknown id has no mark");
}

// place_labels on a crowded ring of 17 agents (a full roster, more than CA seeds): each placed
// tag is nearer its own sphere than any other by kLabelClearance, stays in view, overlaps
// no tag, and most names still get one at every turn of the orbit.
void test_labels() {
  const int64_t now = parse_hub_time("2026-12-02T12:00:00Z").value();
  TopologyData d;
  const char* names[] = {"Claude",   "Codex",  "Gemini", "Grok",      "Cursor",  "Kimi",
                         "llama.cpp", "Ollama", "Qwen",   "Muse Code", "Hermes",  "OpenCode",
                         "Vibe",     "Mistral", "Copilot", "Aider",    "Continue"};
  for (const char* n : names) {
    std::string id(n);
    std::transform(id.begin(), id.end(), id.begin(), [](unsigned char c) { return std::tolower(c); });
    d.agents.push_back({id, n});
  }
  const TopologyView v = build_view(d, WindowPreset::k24h, now, std::nullopt);
  auto sizes_for = [&](const Frame& f) {
    std::vector<LabelSize> sizes;
    for (const FrameNode& fn : f.nodes) {
      const ScenePoint& p = v.scene.nodes[fn.index];
      sizes.push_back({7.0 * static_cast<double>(p.label.size()) + 10.0, 19.0, p.hub});
    }
    return sizes;
  };
  auto gap = [](const LabelBox& b, const FrameNode& n) {
    const double dx = std::max({b.x - n.center.x, 0.0, n.center.x - (b.x + b.width)});
    const double dy = std::max({b.y - n.center.y, 0.0, n.center.y - (b.y + b.height)});
    return std::hypot(dx, dy) - std::max(3.0, n.radius_px);
  };

  for (const auto& [w, h] : {std::pair{900.0, 560.0}, std::pair{1100.0, 700.0}, std::pair{640.0, 480.0}}) {
    bool owned = true, in_view = true, apart = true, hub_named = true;
    std::size_t fewest = 99;
    for (int step = 0; step < 24; ++step) {
      Camera cam = fit_camera(default_camera(), w, h);
      cam.yaw = step * (2 * std::acos(-1.0) / 24);
      const Frame f = project_scene(v.scene, cam, w, h);
      const auto boxes = place_labels(v.scene, f, sizes_for(f));
      std::size_t placed = 0;
      for (std::size_t i = 0; i < boxes.size(); ++i) {
        if (!boxes[i]) {
          hub_named = hub_named && !v.scene.nodes[f.nodes[i].index].hub;
          continue;
        }
        ++placed;
        const LabelBox& b = *boxes[i];
        in_view = in_view && b.x >= 0 && b.y >= 0 && b.x + b.width <= w && b.y + b.height <= h;
        const double own = gap(b, f.nodes[i]);
        for (std::size_t j = 0; j < f.nodes.size(); ++j) {
          if (j == i) continue;
          owned = owned && gap(b, f.nodes[j]) >= std::max(0.0, own) + kLabelClearance - 1e-9;
          if (j < i && boxes[j]) {
            const LabelBox& o = *boxes[j];
            apart = apart && !(b.x < o.x + o.width && o.x < b.x + b.width && b.y < o.y + o.height &&
                               o.y < b.y + b.height);
          }
        }
      }
      fewest = std::min(fewest, placed);
    }
    const std::string at = std::to_string(static_cast<int>(w)) + "x" + std::to_string(static_cast<int>(h));
    check(hub_named, at + ": the Hub always has its tag");
    check(owned, at + ": every tag is nearer its own sphere than any other");
    check(in_view, at + ": every tag is in view");
    check(apart, at + ": no two tags overlap");
    const std::size_t want = w >= 900 ? 18 : 12;  // all of them on a screen-sized canvas
    check(fewest >= want, at + ": at least " + std::to_string(want) + " of 18 names are tagged at every turn (fewest " +
                              std::to_string(fewest) + ")");
  }

  // A must-tag node with no free spot still gets one, clamped into the viewport.
  TopologyData two;
  two.agents = {{"a", "A"}, {"b", "B"}};
  const TopologyView tv = build_view(two, WindowPreset::k24h, now, std::nullopt);
  const Frame tiny = project_scene(tv.scene, fit_camera(default_camera(), 60, 40), 60, 40);
  std::vector<LabelSize> big;
  for (const FrameNode& fn : tiny.nodes) big.push_back({200, 30, tv.scene.nodes[fn.index].hub});
  const auto tiny_boxes = place_labels(tv.scene, tiny, big);
  std::size_t tagged = 0;
  for (std::size_t i = 0; i < tiny_boxes.size(); ++i) {
    if (!tiny_boxes[i]) continue;
    ++tagged;
    check(tv.scene.nodes[tiny.nodes[i].index].hub && tiny_boxes[i]->x >= 2 && tiny_boxes[i]->y >= 2,
          "only the Hub is tagged when nothing fits, at a clamped spot");
  }
  check(tagged == 1, "a must tag is placed even with no free spot");
  check(place_labels(tv.scene, tiny, {}).size() == tiny.nodes.size(), "a size list of the wrong length tags nothing");
}

}  // namespace

int main() {
  test_time();
  test_parsing();
  test_coverage();
  test_constellation();
  test_formats();
  test_theme();
  test_camera();
  test_frame_and_pick();
  test_labels();
  if (g_failures == 0) {
    std::cout << "ca_topology_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "ca_topology_core_tests: " << g_failures << " of " << g_checks << " checks failed\n";
  return 1;
}
