#pragma once

// Qt-free core of the "ca-topology" screen (lane S5): the React Work -> Dashboard ->
// Orion topology "3D Collaboration" view (src/components/panels/dashboard/orion/
// collaboration3d/ and ConstellationView.tsx), ported. It reads the same five lists
// the React DashboardPanel loads (GET /ca/agents, /ca/metrics, /ca/budget?agent=,
// /ca/messages, /ca/wakes), builds the same graph (one node per agent plus the Hub;
// one edge per sender->recipient pair and type, one wake edge per target), lays it
// out on the same ring, and projects it through the same perspective camera. The
// widget only draws what this file computes.

#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "core/json/json_util.hpp"
#include "core/theme.hpp"

namespace rp::dashboard::ca_topology {

inline constexpr const char* kScreenId = "ca-topology";

// ---------------------------------------------------------------- time windows
// hubWindow.ts: presets 1h, 24h, 7d, 30d, all; the default is 24h.

enum class WindowPreset { k1h, k24h, k7d, k30d, kAll };

inline constexpr WindowPreset kDefaultWindow = WindowPreset::k24h;

std::vector<WindowPreset> window_presets();       // in menu order
std::string window_id(WindowPreset preset);       // "1h", "24h", "7d", "30d", "all"
std::optional<WindowPreset> parse_window(const std::string& id);
std::string hub_window_label(WindowPreset preset);  // "last 24h", "all time"

// Start of the window in epoch ms; nullopt for `all`.
std::optional<int64_t> window_since_ms(WindowPreset preset, int64_t now_ms);

// Epoch ms of an RFC 3339 timestamp as the store writes it (0/3/6/9 fraction digits,
// "+00:00" or "Z"; a date alone is UTC midnight). nullopt when it does not parse.
std::optional<int64_t> parse_hub_time(const std::string& value);

// True when the timestamp parses and falls inside [since, now].
bool in_hub_window(const std::string& value, WindowPreset preset, int64_t now_ms);

// ---------------------------------------------------------------- data
// The fields of each route's rows that the view reads (topologyTypes.ts).

struct Agent {
  std::string id;
  std::string display_name;
};

struct Metric {
  std::string agent_id;
  int64_t lines_written = 0;
  int64_t tokens_used = 0;
  int64_t tokens_cached = 0;
  int64_t provider_calls = 0;
};

struct Budget {
  std::string agent_id;
  double limit_units = 0.0;
  double spent_units = 0.0;
  bool paused = false;
};

struct Message {
  std::string id;
  std::string from_agent;
  std::string to_agent;
  std::string kind;
  std::string status;
  std::string created_at;
  std::string body;
};

struct Wake {
  std::string id;
  std::string target_agent;
  std::string status;
  std::string created_at;
};

struct TopologyData {
  std::vector<Agent> agents;
  std::vector<Metric> metrics;
  std::vector<Budget> budgets;
  std::vector<Message> messages;
  std::vector<Wake> wakes;
};

// Each reads one route's JSON reply. A reply that is not the expected shape gives
// false and `error`; rows that are not objects are skipped.
bool parse_agents(const std::string& json, std::vector<Agent>& out, std::string* error = nullptr);
bool parse_metrics(const std::string& json, std::vector<Metric>& out, std::string* error = nullptr);
// GET /ca/budget?agent= returns one budget or null; null leaves `out` empty.
bool parse_budget(const std::string& json, std::optional<Budget>& out, std::string* error = nullptr);
bool parse_messages(const std::string& json, std::vector<Message>& out, std::string* error = nullptr);
bool parse_wakes(const std::string& json, std::vector<Wake>& out, std::string* error = nullptr);

// The path of each read. Agent ids go in the query, URL-encoded.
std::string budget_path(const std::string& agent_id);

// ---------------------------------------------------------------- coverage
// The message list is the newest 200 rows and the wake list the newest 100. A list at
// its cap covers only rows at or after its oldest loaded row (listCoverage).

inline constexpr std::size_t kMessageListLimit = 200;
inline constexpr std::size_t kWakeListLimit = 100;
// Stands in for JS Infinity: a capped list in which no row has a parseable time.
inline constexpr int64_t kNoCoverage = INT64_MAX;

struct ListCoverage {
  std::optional<int64_t> coverage_start;  // nullopt when the list is below its cap
  bool partial = false;
};

struct Coverage {
  bool messages_partial = false;
  bool wakes_partial = false;
  std::optional<int64_t> messages_coverage_start;
  std::optional<int64_t> wakes_coverage_start;
};

ListCoverage list_coverage(const std::vector<std::string>& created_at, std::size_t limit,
                           WindowPreset preset, int64_t now_ms);
// Pass the unfiltered lists: the backend cap applies before any agent filter.
Coverage topology_coverage(const std::vector<Message>& messages, const std::vector<Wake>& wakes,
                           WindowPreset preset, int64_t now_ms);
bool any_partial(const Coverage& coverage);
// "messages", "wakes", "messages and wakes", or nullopt.
std::optional<std::string> partial_lists_label(const Coverage& coverage);

// Accepted goal sends are message rows whose body starts with "/goal [GOAL]".
inline constexpr const char* kGoalBodyPrefix = "/goal [GOAL]";
bool is_goal_message(const Message& message);

// Narrow the data to one agent; `keep_peers` keeps its direct message peers (the
// graph views, including this one, register with filterKeepsPeers).
TopologyData filter_topology_data(const TopologyData& data, const std::optional<std::string>& agent_id,
                                  bool keep_peers = true);

// ---------------------------------------------------------------- graph

enum class Provenance { kMeasured, kEstimated, kUnknown };
std::string provenance_name(Provenance provenance);  // "measured", "estimated", "unknown"

// Status tones of ConstellationNode, mapped to theme colours by tone_hex().
enum class Tone { kOk, kWarn, kCrit, kCyan, kIdle, kUnknown };

// OrionMark: the value behind one node or edge, its window and its provenance.
struct Mark {
  std::string kind;  // "hub", "agent", "message", "wake"
  std::string id;
  std::string label;
  std::optional<double> value;  // nullopt renders as an em dash
  std::string unit;
  std::string bucket;  // e.g. "last 24h", "lifetime (not windowed)"
  Provenance provenance = Provenance::kMeasured;
  std::string display;   // pre-formatted value, e.g. "≥ 3 messages"; empty when unset
  std::string agent_id;  // right click filters to it; empty for none
  std::string target_kind;  // "agent", "message", "wake"; empty when the mark opens nothing
  std::string target_id;
};

struct GraphNode {
  std::string id;
  std::string label;
  std::string role;
  int tier = 1;  // 0 is the Hub
  Tone tone = Tone::kIdle;
  std::string metric;
  std::string metric_label;
  std::vector<std::pair<std::string, std::string>> data;  // readout rows, in order
  std::optional<double> angle;  // degrees on the ring
  Mark mark;
};

struct GraphEdge {
  std::string id;  // "msg:a->b", "goal:a->b", "wake:b"
  std::string source;
  std::string target;
  std::string label;
  bool active = false;  // a pending row in the pair
  Mark mark;
};

struct Constellation {
  std::vector<GraphNode> nodes;  // the Hub first, then agents in roster order
  std::vector<GraphEdge> edges;  // messages and goals in first-seen order, then wakes
};

// buildConstellation (ConstellationView.tsx). `data` is already filtered; `coverage`
// comes from the unfiltered lists.
Constellation build_constellation(const TopologyData& data, WindowPreset preset, int64_t now_ms,
                                  const Coverage& coverage);

// formatMarkValue: "12 calls", "≥ 3 messages", or an em dash.
std::string format_mark_value(const Mark& mark);
// The readout of one mark: "Messages: 2 messages · last 24h · measured".
std::string mark_readout(const Mark& mark);

// Number formats of the React view (en-US toLocaleString and Number#toString).
std::string format_grouped(int64_t value);                      // 12,345
std::string format_number(double value, int max_fraction_digits);  // 1,234.5
std::string js_number(double value);                               // 2.5, 10, 0.1

// ---------------------------------------------------------------- 3D scene
// sceneModel.ts: the Hub at the origin, agents on a ring of radius 2.4 in the XZ plane.

inline constexpr double kRingRadius = 2.4;
inline constexpr double kHubRadius = 0.34;
inline constexpr double kAgentRadius = 0.22;

struct Vec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
};

struct ScenePoint {
  std::string id;
  std::string label;
  Vec3 position;
  double radius = kAgentRadius;
  Tone tone = Tone::kIdle;
  bool hub = false;
};

struct SceneLink {
  std::string id;
  std::string from_id;
  std::string to_id;
  Vec3 from;
  Vec3 to;
  bool active = false;
};

struct Scene {
  std::vector<ScenePoint> nodes;
  std::vector<SceneLink> links;
};

Scene collaboration_scene(const Constellation& graph);

// One reply of the whole view: the graph, its scene, and the header texts.
struct TopologyView {
  Coverage coverage;
  Constellation graph;
  Scene scene;
  std::string subtitle;  // "Agents, messages, goals, and Hub wakes · last 24h[ · ...]"
  std::vector<Mark> marks;  // node marks, then edge marks
  bool empty_roster = false;
};

TopologyView build_view(const TopologyData& all, WindowPreset preset, int64_t now_ms,
                        const std::optional<std::string>& agent_filter);

// Theme colour of a tone or a link: ok, warn, error, info (active), text_muted (idle).
const char* tone_hex(const ThemePalette& palette, Tone tone);
const char* link_hex(const ThemePalette& palette, bool active);

// ---------------------------------------------------------------- camera
// mountWebglScene.ts: a 42 degree perspective camera at (0, 3.4, 6.8) looking at the
// origin. The cinematic orbit turns the scene about Y by 0.008 rad a frame. Drag
// orbit and wheel zoom are additions of the Qt screen.

inline constexpr double kFovDegrees = 42.0;
inline constexpr double kNear = 0.1;
inline constexpr double kFar = 100.0;
inline constexpr double kOrbitRadiansPerFrame = 0.008;
inline constexpr double kLinePickThreshold = 0.18;  // world units, as the raycaster's
inline constexpr double kMinDistance = 3.0;
inline constexpr double kMaxDistance = 20.0;
// The fit may go past the zoom limit (a tall, narrow canvas needs it), short of the far plane.
inline constexpr double kMaxFitDistance = 90.0;
inline constexpr double kMinPitch = -1.4;  // radians, about 80 degrees
inline constexpr double kMaxPitch = 1.4;
inline constexpr double kDragRadiansPerPixel = 0.01;

struct Camera {
  double yaw = 0.0;     // scene turn about Y (the React root group's rotation.y)
  double pitch = 0.0;   // camera elevation above the XZ plane
  double distance = 0.0;
  double fov_degrees = kFovDegrees;
  double shift_y = 0.0;  // screen-space shift, a fraction of the viewport height
};

Camera default_camera();  // (0, 3.4, 6.8): pitch atan2(3.4, 6.8), distance |(3.4, 6.8)|
Vec3 camera_position(const Camera& camera);
Camera orbit_step(Camera camera, double radians = kOrbitRadiansPerFrame);
Camera drag_camera(Camera camera, double dx_px, double dy_px);
// One step = 1/0.9 closer, inside [kMinDistance, kMaxDistance]; a fitted camera that is
// already farther than kMaxDistance may zoom in but not farther out.
Camera zoom_camera(Camera camera, double wheel_steps);

// The camera fitted to a width x height viewport: the distance at which the whole ring
// (and the Hub) fills `fill` of it, and the vertical shift that centres the ring (it
// sits below the centre at React's camera). Pitch and yaw are kept; the distance is at
// least kMinDistance and, for very narrow canvases, may pass kMaxDistance up to
// kMaxFitDistance. The result does not depend on the yaw, so the cinematic
// orbit does not breathe. The Qt canvas is larger than React's fixed 420 px one, so the
// screen starts fitted.
Camera fit_camera(const Camera& camera, double width, double height, double fill = 0.84);

// orbitPolicy.ts: the loop runs only while the toggle is on, the view is visible and
// reduced motion was not asked for.
bool orbit_loop_allowed(bool orbit, bool visible, bool reduced_motion);

struct Projected {
  double x = 0.0;
  double y = 0.0;
  double depth = 0.0;  // distance along the view axis
  double scale = 0.0;  // pixels per world unit at that depth
  bool visible = false;  // inside the near and far planes
};

// Turns `p` by the camera yaw and projects it to a width x height viewport (y down).
Projected project(const Camera& camera, const Vec3& p, double width, double height);

struct FrameNode {
  std::size_t index = 0;  // into Scene::nodes
  Projected center;
  double radius_px = 0.0;
};

struct FrameLink {
  std::size_t index = 0;  // into Scene::links
  Projected from;
  Projected to;
};

enum class DrawKind { kNode, kLink };

struct DrawItem {
  DrawKind kind = DrawKind::kNode;
  std::size_t index = 0;  // into Frame::nodes or Frame::links
  double depth = 0.0;
};

struct Frame {
  double width = 0.0;
  double height = 0.0;
  std::vector<FrameNode> nodes;
  std::vector<FrameLink> links;
  std::vector<Projected> ring;     // the agents' ring, closed, for a floor guide
  std::vector<DrawItem> draw_order;  // far to near (painter's algorithm)
};

Frame project_scene(const Scene& scene, const Camera& camera, double width, double height,
                    int ring_segments = 72);

struct Pick {
  DrawKind kind = DrawKind::kNode;
  std::string id;  // node or link id
};

// The nearest node or link under (x, y), as the raycaster picks: a node within its
// projected radius, or a link within kLinePickThreshold world units.
std::optional<Pick> pick_at(const Scene& scene, const Frame& frame, double x, double y);

// The mark of a picked node or link (nullptr when the id is unknown).
const Mark* mark_for(const Constellation& graph, const Pick& pick);

// ---------------------------------------------------------------- labels
// Name tags for the painter (an addition of the Qt screen; three.js draws none).

struct LabelSize {
  double width = 0.0;   // the tag's box, text and padding, in pixels
  double height = 0.0;
  bool must = false;    // the Hub, the hovered and the selected node always get a tag
};

struct LabelBox {
  double x = 0.0;  // top-left, pixels
  double y = 0.0;
  double width = 0.0;
  double height = 0.0;
};

// A gap a tag keeps from every sphere but its own, beyond its gap to its own.
inline constexpr double kLabelClearance = 6.0;

// One tag box per Frame::nodes entry (`sizes` is parallel to it), or none. The Hub and
// nearer nodes choose first. Each tries, in turn, outward from the Hub along its own
// screen direction, then below, above, right and left of its sphere. A spot is taken
// only when it stays in the viewport, overlaps no other tag or sphere, and is nearer
// its own sphere than any other by kLabelClearance, so a name never reads as a
// neighbour's. A node with no such spot gets no tag (the hover readout and the marks
// table still name it), unless `must`: then the outward spot, clamped to the viewport.
std::vector<std::optional<LabelBox>> place_labels(const Scene& scene, const Frame& frame,
                                                  const std::vector<LabelSize>& sizes);

}  // namespace rp::dashboard::ca_topology
