// Qt-free tests of the ca-terminals core (lane S4):
//   - the layout tree, ported case by case from React's layoutTree.test.ts;
//   - the browser URL rules, from browser_pane.rs's #[cfg(test)] module and browserPane.test.tsx;
//   - the libvterm screen;
//   - the grid model against a fake CA control (layout save/load/list/delete/export/import,
//     embedded relaunch into a real /bin/sh PTY, llama.cpp 404);
//   - presence registration against a fake that keeps control's one row per (harness, workspace).

#include <poll.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <deque>
#include <filesystem>
#include <map>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#include "screens/ca_terminals/browser_policy.hpp"
#include "screens/ca_terminals/grid_layout.hpp"
#include "screens/ca_terminals/terminal_grid_model.hpp"
#include "screens/ca_terminals/terminal_screen.hpp"

namespace {

using namespace rp::dashboard::ca_terminals;
namespace json_util = rp::dashboard::json_util;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool contains(const std::string& hay, const std::string& needle) {
  return hay.find(needle) != std::string::npos;
}

NodePtr leaf(const std::string& id, const std::string& harness) { return make_leaf(id, harness); }
NodePtr split(const std::string& id, const std::string& dir, double ratio, NodePtr a, NodePtr b) {
  return make_split(id, dir, ratio, std::move(a), std::move(b));
}

std::vector<std::string> harnesses(const NodePtr& root) {
  std::vector<std::string> out;
  for (const NodePtr& l : collect_leaves(root)) out.push_back(l->harness);
  return out;
}

std::vector<std::string> ids(const NodePtr& root) {
  std::vector<std::string> out;
  for (const NodePtr& l : collect_leaves(root)) out.push_back(l->id);
  return out;
}

using Strings = std::vector<std::string>;

// ---- layoutTree.test.ts -----------------------------------------------------------------
void layout_tree_tests() {
  // "clamps ratios within valid bounds"
  check(clamp_ratio(0.5) == 0.5 && clamp_ratio(-0.2) == 0.1 && clamp_ratio(1.5) == 0.9 &&
            clamp_ratio(std::nan("")) == 0.5,
        "clampRatio");

  // computeRects: "returns empty result for null or invalid bounds"
  check(compute_rects(nullptr, {0, 0, 800, 600}).leaves.empty(), "null root: no leaves");
  check(compute_rects(leaf("l1", "claude"), {0, 0, 0, 600}).leaves.empty(), "zero width: no leaves");
  // "computes single leaf filling entire bounds"
  {
    auto res = compute_rects(leaf("l1", "claude"), {10, 20, 800, 600});
    check(res.leaves.size() == 1 && res.leaves[0].rect == Rect{10, 20, 800, 600} && res.splitters.empty(),
          "single leaf fills the bounds");
  }
  // "computes row split with splitter between children"
  {
    auto root = split("s1", "row", 0.5, leaf("l1", "grok"), leaf("l2", "claude"));
    auto res = compute_rects(root, {0, 0, 1006, 600}, 6);
    check(res.leaves.size() == 2 && res.leaves[0].node->harness == "grok" &&
              res.leaves[0].rect == Rect{0, 0, 500, 600} && res.leaves[1].rect == Rect{506, 0, 500, 600},
          "row split rects");
    check(res.splitters.size() == 1 && res.splitters[0].id == "s1" && res.splitters[0].direction == "row" &&
              res.splitters[0].rect == Rect{500, 0, 6, 600},
          "row splitter rect");
  }
  // "computes col split with splitter between children"
  {
    auto root = split("s2", "col", 0.4, leaf("l1", "chat"), leaf("l2", "gemini"));
    auto res = compute_rects(root, {0, 0, 800, 506}, 6);
    check(res.leaves[0].rect == Rect{0, 0, 800, 200} && res.leaves[1].rect == Rect{0, 206, 800, 300},
          "col split rects");
    check(res.splitters[0].direction == "col" && res.splitters[0].rect == Rect{0, 200, 800, 6},
          "col splitter rect");
  }

  // insertLeaf: "creates first leaf when root is null"
  {
    auto r = insert_leaf(nullptr, "claude");
    check(r.tree->is_leaf() && r.tree->harness == "claude" && r.tree->id == r.leaf_id, "first leaf");
    check(r.leaf_id.rfind("leaf-claude-", 0) == 0, "generated id has the leaf-<harness>- prefix");
  }
  // "allows inserting multiple instances of the same harness"
  {
    auto r = insert_leaf(leaf("l1", "claude"), "claude");
    check(!r.tree->is_leaf() && harnesses(r.tree) == Strings{"claude", "claude"} &&
              ids(r.tree)[1] == r.leaf_id && ids(r.tree)[0] == "l1",
          "two instances of one harness");
  }
  // "splits single leaf into a split node"
  {
    auto r = insert_leaf(leaf("l1", "grok"), "chat");
    check(!r.tree->is_leaf() && r.tree->first->harness == "grok" && r.tree->second->harness == "chat" &&
              r.tree->second->id == r.leaf_id,
          "split of a single leaf");
    check(r.tree->direction == "row", "a square pane splits side by side");
  }
  // "targets a specific leaf when targetLeafId is provided"
  {
    auto root = split("s1", "row", 0.5, leaf("target-leaf", "grok"), leaf("other-leaf", "claude"));
    auto r = insert_leaf(root, "muse", "target-leaf", "col");
    check(r.tree->second->is_leaf() && !r.tree->first->is_leaf() && r.tree->first->direction == "col" &&
              r.tree->first->first->harness == "grok" && r.tree->first->second->harness == "muse" &&
              r.tree->first->second->id == r.leaf_id,
          "targeted insert");
    check(r.tree->second == root->second, "untouched branch is shared");
  }

  // removeLeaf: "returns null when removing only leaf"
  {
    auto root = leaf("l1", "claude");
    check(!remove_leaf(root, "claude") && !remove_leaf(root, "l1") && remove_leaf(root, "grok") == root,
          "remove the only leaf");
  }
  // "promotes surviving sibling when removing first/second child of split"
  {
    auto root = split("s1", "row", 0.5, leaf("l1", "grok"), leaf("l2", "claude"));
    check(nodes_equal(remove_leaf(root, "grok"), leaf("l2", "claude")), "promote second");
    check(nodes_equal(remove_leaf(root, "claude"), leaf("l1", "grok")), "promote first");
  }
  // "removes deeply nested leaf and preserves other branches"
  {
    auto root = split("s1", "row", 0.5, split("s2", "col", 0.5, leaf("l1", "grok"), leaf("l2", "chat")),
                      leaf("l3", "claude"));
    auto res = remove_leaf(root, "chat");
    check(res && !res->is_leaf() && nodes_equal(res->first, leaf("l1", "grok")) &&
              nodes_equal(res->second, leaf("l3", "claude")),
          "remove a nested leaf");
  }

  // resizeSplit: "updates ratio of target split node within clamped range"
  {
    auto root = split("s1", "row", 0.5, leaf("l1", "grok"), leaf("l2", "claude"));
    check(resize_split(root, "s1", 0.7)->ratio == 0.7, "resize to 0.7");
    check(resize_split(root, "s1", 0.99)->ratio == 0.9, "resize clamps to 0.9");
    check(root->ratio == 0.5, "the old tree is unchanged");
  }

  // query and serialization
  {
    auto tree = split("s1", "row", 0.5, leaf("l1", "grok"), leaf("l2", "cursor"));
    // "collects leaves and checks harness presence"
    check(harnesses(tree) == Strings{"grok", "cursor"}, "collectLeaves order");
    check(has_harness(tree, "grok") && has_harness(tree, "cursor") && !has_harness(tree, "gemini"),
          "hasHarness");
    check(find_leaf(tree, "cursor")->id == "l2" && !find_leaf(tree, "nonexistent"), "findLeaf");
    // "serializes and deserializes cleanly"
    const std::string json = serialize_layout(tree);
    check(!json.empty() && nodes_equal(deserialize_layout(json), tree), "serialize round trip");
    // "validates layout schema and rejects invalid JSON/structure"
    json_util::JsonValue v;
    json_util::json_parse("null", v);
    check(!layout_from_json(v), "null is not a layout");
    json_util::json_parse("{}", v);
    check(!layout_from_json(v), "{} is not a layout");
    json_util::json_parse(R"({"type":"leaf"})", v);
    check(!layout_from_json(v), "a leaf needs id and harness");
    json_util::json_parse(R"({"type":"leaf","id":"1","harness":"grok"})", v);
    check(layout_from_json(v) != nullptr, "a minimal leaf is valid");
    check(!deserialize_layout("") && !deserialize_layout("invalid json {}") &&
              !deserialize_layout(R"({"type":"split","invalid":true})"),
          "invalid strings are rejected");
  }
  // "accepts optional per-pane cwd and round-trips it"
  {
    auto with_cwd = split("s1", "row", 0.5,
                          stamp_leaf(leaf("l1", "grok"), "l1", LeafPatch{{}, {}, {}, std::string("/tmp/project-a"), {}, {}}),
                          leaf("l2", "claude"));
    check(nodes_equal(deserialize_layout(serialize_layout(with_cwd)), with_cwd), "cwd round trip");
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"grok","cwd":42})"), "cwd must be a string");
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"grok","cwd":null})"), "cwd null is invalid");
  }
  // "round-trips a llama.cpp pane port and model path"
  {
    LeafPatch p;
    p.port = 8080;
    p.model_path = std::string("/models/demo.gguf");
    auto l = stamp_leaf(leaf("llama-1", "llamacpp"), "llama-1", p);
    const std::string json = serialize_layout(l);
    check(nodes_equal(deserialize_layout(json), l), "llama.cpp round trip");
    check(contains(json, "\"modelPath\":\"/models/demo.gguf\"") && contains(json, "\"port\":8080"),
          "React's JSON names and an integer port: " + json);
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"llamacpp","port":"8080"})"), "port must be a number");
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"llamacpp","modelPath":1})"), "modelPath must be a string");
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"x","kind":"tab"})"), "kind is terminal or browser");
  }

  // swapLeaves: "swaps two leaves by id or harness"
  {
    auto tree = split("s1", "row", 0.5, leaf("l1", "grok"),
                      split("s2", "col", 0.5, leaf("l2", "claude"), leaf("l3", "gemini")));
    auto before = compute_rects(tree, {0, 0, 1000, 600}).leaves;
    auto swapped = swap_leaves(tree, "grok", "gemini");
    check(harnesses(swapped) == Strings{"gemini", "claude", "grok"} && ids(swapped) == Strings{"l3", "l2", "l1"},
          "swap by harness");
    auto after = compute_rects(swapped, {0, 0, 1000, 600}).leaves;
    check(after[0].rect == before[0].rect && after[0].node->id == "l3", "swapped leaves take each other's rects");
    // "returns tree unchanged if leaf is missing or same leaf"
    check(swap_leaves(tree, "grok", "nonexistent") == tree && swap_leaves(tree, "grok", "grok") == tree &&
              swap_leaves(tree, "l1", "l1") == tree,
          "swap no-ops return the same tree");
  }

  // moveLeaf
  {
    auto simple = split("s1", "row", 0.5, leaf("l1", "grok"), leaf("l2", "claude"));
    auto m = move_leaf(simple, "claude", "grok", DropEdge::kLeft);
    check(harnesses(m) == Strings{"claude", "grok"} && m->direction == "row", "move to the left edge");
    m = move_leaf(simple, "grok", "claude", DropEdge::kRight);
    check(harnesses(m) == Strings{"claude", "grok"} && m->direction == "row", "move to the right edge");
    m = move_leaf(simple, "claude", "grok", DropEdge::kTop);
    check(harnesses(m) == Strings{"claude", "grok"} && m->direction == "col", "move to the top edge");
    m = move_leaf(simple, "claude", "grok", DropEdge::kBottom);
    check(harnesses(m) == Strings{"grok", "claude"} && m->direction == "col", "move to the bottom edge");
    auto complex = split("s1", "row", 0.5, leaf("l1", "grok"),
                         split("s2", "col", 0.5, leaf("l2", "claude"), leaf("l3", "gemini")));
    check(harnesses(move_leaf(complex, "grok", "gemini", DropEdge::kBottom)) ==
              Strings{"claude", "gemini", "grok"},
          "move across a multi-level tree");
    check(move_leaf(simple, "grok", "grok", DropEdge::kLeft) == simple &&
              move_leaf(simple, "grok", "nonexistent", DropEdge::kLeft) == simple &&
              move_leaf(simple, "nonexistent", "grok", DropEdge::kLeft) == simple,
          "move no-ops return the same tree");
  }

  // gridConstants.ts
  check(terminal_session_id("claude", "/ws") == "harness-terminal:claude:/ws", "session id");
  check(terminal_session_id("claude", "/ws", "leaf-1") == "harness-terminal:claude:/ws:leaf-1",
        "instance session id");
  check(llama_server_launch_args(8080, "/m.gguf") ==
            Strings{"--host", "127.0.0.1", "--port", "8080", "-m", "/m.gguf"},
        "llama-server argv");
  check(display_name("chat") == "Codex" && display_name("browser") == "DeepSeek GUI" &&
            display_name("llamacpp") == "llama.cpp" && display_name("x") == "x",
        "display names");
  check(all_harnesses().size() == 9 && all_harnesses().front() == "grok", "nine harnesses, grok first");
  json_util::JsonValue canvas;
  json_util::json_parse(R"({"width":100.4,"height":99999})", canvas);
  auto c = parse_canvas_size(canvas);
  check(c && c->width == 360 && c->height == 20000, "canvas clamps to the minimum and maximum");
  json_util::json_parse(R"({"width":0,"height":10})", canvas);
  check(!parse_canvas_size(canvas), "a zero canvas is rejected");
}

// ---- browser_pane.rs tests ----------------------------------------------------------------
void browser_policy_tests() {
  // home_url_is_the_deepseek_gui
  check(!browser_url_error(kDeepSeekGuiHome) && navigation_allowed(std::string(kDeepSeekGuiHome)),
        "the DeepSeek home opens");
  // rejects_non_public_targets
  for (const char* raw : {"", "http://chat.deepseek.com/", "javascript:alert(1)", "file:///etc/passwd",
                          "data:text/html,hi", "https://user:secret@chat.deepseek.com/",
                          "https://localhost/", "https://app.localhost/page", "https://tauri.localhost/",
                          "https://127.0.0.1/", "https://10.1.2.3/admin", "https://192.168.0.8/",
                          "https://[::1]/", "https://[::ffff:127.0.0.1]/", "https://[::ffff:7f00:1]/",
                          "https://[fd00::1]/", "not a url"}) {
    check(browser_url_error(raw) == std::optional<std::string>(kBrowserPaneUrlError),
          std::string("rejected: ") + raw);
  }
  // allows_other_public_https_pages
  check(!browser_url_error("https://example.com/docs?q=1#top"), "a public https page opens");
  // pane_label_rejects_path_characters
  check(!pane_label_error("leaf-browser-1") && pane_label_error("../main") && pane_label_error("leaf/browser") &&
            pane_label_error(""),
        "pane labels");
  // WHATWG host forms the url crate normalises (this port's own cases).
  for (const char* raw : {"https://LOCALHOST/", "https://localhost./", "https://0x7f.1/", "https://2130706433/",
                          "https://0177.0.0.1/", "https://%31%32%37.0.0.1/", "https://169.254.1.1/",
                          "https://172.16.0.1/", "https://224.0.0.1/", "https://255.255.255.255/",
                          "https://0.0.0.0/", "https://192.0.2.1/", "https://[fe80::1]/", "https://[ff02::1]/",
                          "https://[::]/", "  https://localhost/  ", "https://", "https://h:99999/",
                          "https://:pw@example.com/", "https://bücher.example/"}) {
    check(browser_url_error(raw).has_value(), std::string("rejected (host form): ") + raw);
  }
  for (const char* raw : {"HTTPS://Example.COM/", "https://8.8.8.8/", "https://172.32.0.1/",
                          "https://[2001:4860::8888]/", "https://@example.com/", "https://example.com:8443/x"}) {
    check(!browser_url_error(raw), std::string("allowed: ") + raw);
  }
  check(browser_url_error(std::string("https://example.com/") + std::string(2100, 'a')).has_value(),
        "longer than 2048 bytes is refused");

  // The page guard is on_navigation(navigation_allowed): no trim and no length cap, so a long
  // public redirect (an OAuth login) passes where a typed URL of that length is refused.
  // (fix round 1: the pane checked followed navigations with parse_browser_url's 2048 cap.)
  const BrowserUrlPolicy policy = default_browser_policy();
  const std::string long_redirect = "https://example.com/?q=" + std::string(2100, 'a');
  check(navigation_allowed(long_redirect), "navigation_allowed has no length cap");
  check(!page_navigation_error(policy, long_redirect), "the default page guard follows a long public redirect");
  check(policy.open(long_redirect).has_value(), "the default open check still refuses it when typed");
  for (const char* raw : {"https://localhost/", "http://example.com/", "https://u:p@example.com/",
                          "https://127.0.0.1/", "file:///etc/passwd", "https://[::1]/"}) {
    check(page_navigation_error(policy, raw) == std::optional<std::string>(kBrowserPaneUrlError),
          std::string("the page guard refuses: ") + raw);
  }
  check(page_navigation_error(BrowserUrlPolicy{}, "https://example.com/").has_value(),
        "an empty policy follows nothing");
}

// ---- libvterm screen ------------------------------------------------------------------
void screen_tests() {
  TerminalScreen screen(5, 20);
  std::string sent;
  screen.set_output([&](const std::string& s) { sent += s; });
  screen.feed("hello\r\nworld");
  check(screen.row_text(0) == "hello" && screen.row_text(1) == "world", "text lands on rows");
  check(screen.cursor_row() == 1 && screen.cursor_col() == 5, "cursor after the text");
  check(screen.take_dirty() && !screen.take_dirty(), "dirty once after a change");

  screen.feed("\x1b[31mR\x1b[0m");
  Cell red = screen.cell(1, 5);
  check(red.chars == U"R" && !red.default_fg && red.fg.r > 100 && red.fg.g < 100, "SGR 31 is red");
  check(screen.cell(0, 0).default_fg && screen.cell(0, 0).default_bg, "plain text keeps default colours");
  screen.feed("\x1b[1;4mB");
  check(screen.cell(1, 6).bold && screen.cell(1, 6).underline, "bold and underline");

  screen.feed("\x1b]0;my title\x07");
  check(screen.title() == "my title", "OSC 0 sets the title");

  sent.clear();
  screen.feed("\x1b[6n");  // cursor position report: libvterm answers through the output
  check(sent == "\x1b[2;8R", "DSR 6 is answered through the output callback: " + sent);

  sent.clear();
  screen.key(Key::kEnter);
  screen.unichar(U'a');
  screen.unichar(U'c', kModCtrl);
  screen.key(Key::kUp);
  check(sent == std::string("\ra\x03\x1b[A"), "keys encode as xterm does");

  screen.feed("\x1b[2J\x1b[H");
  for (int i = 0; i < 8; ++i) screen.feed("line" + std::to_string(i) + "\r\n");
  check(screen.scrollback_size() >= 3, "lines scrolled off the top go to the scrollback");
  check(screen.text().find("line7") != std::string::npos, "the newest line is visible");

  screen.resize(10, 40);
  check(screen.rows() == 10 && screen.cols() == 40, "resize");
  screen.feed("\x1b[2J\x1b[H\xc3\xa9t\xc3\xa9 \xe4\xb8\xad");
  check(screen.row_text(0) == "\xc3\xa9t\xc3\xa9 \xe4\xb8\xad", "UTF-8 text, a wide glyph");
  check(screen.cell(0, 4).width == 2, "the CJK glyph is two cells wide");
}

// ---- grid model against a fake control --------------------------------------------------

struct Sent {
  std::string verb, path, body;
};

class FakeControl : public CaTransport {
 public:
  using Handler = std::function<CaReply(const Sent&)>;
  void send(const std::string& verb, const std::string& path, const std::string& body,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    Sent s{verb, path, body};
    sent.push_back(s);
    done(handler ? handler(s) : CaReply{404, R"({"error":"not found"})", ""});
  }
  Handler handler;
  std::vector<Sent> sent;
};

class SessionsBackend : public PtyBackend {
 public:
  SpawnResult spawn(const std::string& id, const SpawnSpec& spec) override {
    specs.push_back(spec);
    return sessions.spawn(id, spec);
  }
  void kill(const std::string& id) override {
    killed.push_back(id);
    (void)sessions.kill(id);
  }
  PtySessions sessions;
  std::vector<SpawnSpec> specs;
  std::vector<std::string> killed;
};

json_util::JsonValue parsed(const std::string& body) {
  json_util::JsonValue v;
  json_util::json_parse(body, v);
  return v;
}

void model_tests(const std::filesystem::path& tmp) {
  FakeControl control;
  SessionsBackend backend;
  TerminalGridModel model(&control, &backend);
  int changes = 0;
  model.set_on_changed([&] { ++changes; });

  // useTerminalGridSessions: a relative workspace is refused before anything is sent.
  model.set_workspace("relative/ws");
  model.launch_harness("claude");
  check(model.message() == "Set an absolute Workspace Root before launching a harness terminal." &&
            model.message_tone() == Tone::kError && control.sent.empty(),
        "relative workspace refused");

  const std::string ws = tmp.string();
  model.set_workspace(ws);

  // Embedded relaunch: control answers the PTY launch; the dashboard spawns it. The fake
  // reply names /bin/sh, so no harness CLI ever runs.
  std::string relaunch_session;
  control.handler = [&](const Sent& s) -> CaReply {
    if (s.path == "/ca/harness/relaunch/embedded") {
      auto body = parsed(s.body);
      const std::string key = body.find("instance_key")->as_string();
      relaunch_session = "harness-terminal:claude:" + ws + ":" + key;
      return {200,
              R"({"harness":"claude","killedPid":null,"resumedSessionId":null,"sessionId":")" +
                  relaunch_session + R"(","detail":"Started a fresh claude instance session in-app",)" +
                  R"("program":"/bin/sh","args":["-c","echo relaunched; sleep 30"],"cwd":")" + ws +
                  R"(","rows":24,"cols":80})",
              ""};
    }
    if (s.path == "/ca/harness/sessions/managed") return {200, "{}", ""};
    return {404, R"({"error":"not found"})", ""};
  };
  model.launch_harness("claude");
  // Claude's presence is the Claude Channel, and its row is the Channel's: never registered.
  check(control.sent.size() == 1 && control.sent[0].verb == "POST", "claude: relaunch, no registration");
  {
    auto body = parsed(control.sent[0].body);
    check(body.find("harness")->as_string() == "claude" && body.find("workspace")->as_string() == ws &&
              body.find("instance_key")->as_string().rfind("leaf-claude-", 0) == 0 && !body.find("cwd"),
          "relaunch body: harness, workspace, instance_key (snake_case), no cwd: " + control.sent[0].body);
  }
  check(backend.specs.size() == 1 && backend.specs[0].program == "/bin/sh" && backend.specs[0].cwd == ws,
        "the PTY runs the program control returned");
  check(model.terminals().size() == 1 && model.terminals().begin()->second == relaunch_session,
        "the leaf is attached to the session id control returned");
  check(model.message() == "Started a fresh claude instance session in-app" && model.message_tone() == Tone::kOk,
        "the relaunch detail is shown");
  {
    std::string out;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
    while (out.find("relaunched") == std::string::npos && std::chrono::steady_clock::now() < deadline) {
      pollfd p{backend.sessions.master_fd(relaunch_session), POLLIN, 0};
      ::poll(&p, 1, 20);
      out += backend.sessions.read(relaunch_session);
    }
    check(out.find("relaunched") != std::string::npos, "the relaunched PTY runs");
  }
  const std::string claude_leaf = model.terminals().begin()->first;

  // A shell pane spawns $SHELL locally; no control call.
  control.sent.clear();
  model.set_shell_program("/bin/sh");
  model.launch_harness(kShellHarness);
  check(control.sent.empty() && backend.specs.back().program == "/bin/sh" && model.terminals().size() == 2,
        "a shell pane spawns without control");

  // A browser pane is a leaf with kind=browser at the DeepSeek home; no process.
  model.add_browser_pane();
  check(collect_leaves(model.layout()).size() == 3 && model.message() == "DeepSeek GUI pane added.",
        "browser pane added");
  NodePtr browser;
  for (const NodePtr& l : collect_leaves(model.layout())) {
    if (is_browser_leaf(*l)) browser = l;
  }
  check(browser && browser->url == std::optional<std::string>(kDeepSeekGuiHome), "browser leaf at the home URL");

  // Save, list, load, delete, export, import (GridLayoutMenu).
  std::string saved_body;
  control.handler = [&](const Sent& s) -> CaReply {
    if (s.verb == "POST" && s.path == "/ca/terminal-layouts") {
      saved_body = s.body;
      return {200, R"({"version":1,"name":"trio dev","savedAt":"2026-12-11T00:00:00Z","canvas":null,"layout":{}})", ""};
    }
    if (s.verb == "GET" && s.path == "/ca/terminal-layouts") {
      return {200, R"([{"name":"trio dev","savedAt":"2026-12-11T00:00:00Z","paneCount":3}])", ""};
    }
    if (s.verb == "GET" && s.path == "/ca/terminal-layouts/layout?name=trio%20dev") {
      json_util::JsonValue saved = parsed(saved_body);
      return {200, R"({"version":1,"name":"trio dev","savedAt":"x","canvas":{"width":1280.0,"height":720.0},"layout":)" +
                       json_util::json_stringify(*saved.find("layout")) + "}",
              ""};
    }
    if (s.verb == "GET" && s.path == "/ca/terminal-layouts/layout?name=broken") {
      return {200, R"({"version":1,"name":"broken","savedAt":"x","canvas":null,"layout":{"type":"split"}})", ""};
    }
    if (s.verb == "GET" && s.path == "/ca/terminal-layouts/layout?name=gone") {
      return {404, R"({"error":"Layout 'gone' not found"})", ""};
    }
    if (s.verb == "DELETE") return {200, "null", ""};
    if (s.path == "/ca/terminal-layouts/export") return {200, "{}", ""};
    if (s.path == "/ca/terminal-layouts/import") {
      return {200, R"({"version":1,"name":"ubuntu","savedAt":"x","canvas":null,"layout":{"type":"split","id":"s","direction":"row","ratio":0.5,)"
                   R"("first":{"type":"leaf","id":"a","harness":"gemini","cwd":"/p/a"},"second":{"type":"leaf","id":"b","harness":"claude","cwd":"/p/b"}}})",
              ""};
    }
    return {404, R"({"error":"not found"})", ""};
  };
  control.sent.clear();
  model.save_layout("  trio dev ");
  {
    auto body = parsed(saved_body);
    check(body.find("name")->as_string() == "trio dev" && body.find("canvas")->is_null() &&
              layout_from_json(*body.find("layout")) && nodes_equal(layout_from_json(*body.find("layout")), model.layout()),
          "save body: trimmed name, the layout tree, canvas null");
  }
  check(model.message() == "Layout \"trio dev\" saved successfully.", "save status");
  check(control.sent.size() == 2 && control.sent[1].verb == "GET", "a save refreshes the list");
  check(model.saved_layouts().size() == 1 && model.saved_layouts()[0].pane_count == 3 &&
            model.saved_layouts()[0].name == "trio dev",
        "list parsed (camelCase paneCount)");

  const NodePtr before_load = model.layout();
  model.load_layout("trio dev");
  check(nodes_equal(model.layout(), before_load) && model.message() == "Layout \"trio dev\" loaded.",
        "load restores the saved tree");
  check(model.canvas() && model.canvas()->width == 1280 && model.canvas()->height == 720, "load keeps the canvas");
  check(backend.killed.empty() && model.terminals().size() == 2, "loading the same leaves keeps their PTYs");

  const std::size_t spawns_before = backend.specs.size();
  model.load_layout("broken");
  check(model.message() == "Failed to load layout \"broken\": saved layout has an invalid tree shape",
        "invalid tree refused");
  model.load_layout("gone");
  check(model.message() == "Failed to load layout \"gone\": Layout 'gone' not found", "missing layout");

  model.export_layout("/tmp/x/grid");
  check(control.sent.back().path == "/ca/terminal-layouts/export" &&
            parsed(control.sent.back().body).find("path")->as_string() == "/tmp/x/grid" &&
            model.message() == "Layout exported to /tmp/x/grid.json.",
        "export");

  model.import_layout("/tmp/ubuntu.json");
  check(model.message() == "Layout \"ubuntu\" imported from file (2 panes). Working directories: /p/a, /p/b.",
        "import status: " + model.message());
  check(backend.specs.size() == spawns_before, "loading and importing never spawn");
  check(model.terminals().empty() && backend.killed.size() == 2, "panes not in the imported layout are closed");
  check(model.session_for("a").empty(), "imported leaves start unconnected");

  model.delete_layout("trio dev");
  check(control.sent[control.sent.size() - 2].verb == "DELETE" &&
            control.sent[control.sent.size() - 2].path == "/ca/terminal-layouts/layout?name=trio%20dev" &&
            model.message() == "Layout \"trio dev\" deleted.",
        "delete");

  // Connect on an imported leaf relaunches into it with its cwd.
  control.handler = [&](const Sent& s) -> CaReply {
    if (s.path == "/ca/harness/relaunch/embedded") {
      return {200, R"({"sessionId":"sid-a","detail":"ok","program":"/bin/sh","args":["-c","sleep 30"],"cwd":"/","rows":24,"cols":80})", ""};
    }
    return {403, R"({"error":"overseer only"})", ""};
  };
  model.launch_harness("gemini", "a");
  check(parsed(control.sent[control.sent.size() - 2].body).find("cwd")->as_string() == "/p/a",
        "Connect sends the leaf's cwd");
  check(control.sent.back().verb == "GET" && control.sent.back().path == "/ca/harness/sessions",
        "presence reads control's rows before registering");
  check(model.session_for("a") == "sid-a", "the imported leaf is connected");
  check(contains(model.message(), "Presence was not registered: Session registration needs the overseer role"),
        "a failed registration is reported: " + model.message());

  // Relaunch replies that cannot be used.
  control.handler = [](const Sent&) -> CaReply { return {200, R"({"detail":"no id"})", ""}; };
  model.launch_harness("gemini");
  check(model.message() == "Relaunch did not return an in-app terminal session id.", "no session id");
  control.handler = [](const Sent&) -> CaReply { return {400, R"({"error":"unknown harness: zz"})", ""}; };
  model.launch_harness("zz");
  check(model.message() == "unknown harness: zz", "control's refusal text is shown");
  control.handler = [](const Sent&) -> CaReply { return {0, "", "Connection refused"}; };
  model.launch_harness("grok");
  check(model.message() == "CA control is not reachable (Connection refused)", "unreachable control");

  // llama.cpp: client checks, then lane P11's route; a 404 is "not available from control yet".
  bool started = true;
  model.launch_llamacpp("  ", "8080", [&](bool ok) { started = ok; });
  check(!started && model.message() == "A model file path is required.", "model path required");
  model.launch_llamacpp("/m.gguf", "8080.5", [&](bool ok) { started = ok; });
  check(!started && model.message() == "Port must be an integer from 1 to 65535.", "port must be an integer");
  model.launch_llamacpp("/m.gguf", "0", [&](bool ok) { started = ok; });
  check(!started && model.message() == "Port must be an integer from 1 to 65535.", "port range");
  control.handler = [](const Sent&) -> CaReply { return {404, R"({"error":"not found"})", ""}; };
  model.launch_llamacpp("/m.gguf", "8081", [&](bool ok) { started = ok; });
  check(!started && model.message() == "llama.cpp launch is not available from control yet" &&
            model.message_tone() == Tone::kMuted,
        "llama.cpp route missing: " + model.message());
  {
    auto body = parsed(control.sent.back().body);
    check(control.sent.back().path == "/ca/llamacpp/launch" && body.find("model_path")->as_string() == "/m.gguf" &&
              body.find("port")->as_int() == 8081 && body.find("program")->as_string() == "llama-server" &&
              body.find("args")->as_array()->size() == 6 && body.find("rows")->as_int() == 24 &&
              body.find("session_id")->as_string().rfind("harness-terminal:llamacpp:" + ws + ":leaf-llamacpp-", 0) == 0,
          "llama.cpp body uses Rust's parameter names: " + control.sent.back().body);
  }
  control.handler = [](const Sent& s) -> CaReply {
    const std::string sid = parsed(s.body).find("session_id")->as_string();
    return {200, R"({"sessionId":")" + sid + R"(","baseUrl":"http://127.0.0.1:8082"})", ""};
  };
  const std::size_t spawns = backend.specs.size();
  model.launch_llamacpp("/m.gguf", "8082", [&](bool ok) { started = ok; });
  check(started && model.message() == "llama.cpp listening at http://127.0.0.1:8082", "llama.cpp started");
  check(backend.specs.size() == spawns, "llama.cpp runs under control, not in a dashboard PTY");
  NodePtr llama = find_leaf(model.layout(), "llamacpp");
  check(llama && llama->port == std::optional<double>(8082) && llama->model_path == std::optional<std::string>("/m.gguf"),
        "the llama.cpp leaf keeps port and model");

  // Close, maximize, drop, reset.
  model.toggle_maximize("a");
  check(model.maximized() == "a", "maximize");
  model.close_pane("a");
  check(model.maximized().empty() && !find_leaf(model.layout(), "a") && backend.killed.back() == "sid-a",
        "closing a pane kills its PTY and clears the maximize");
  const Strings before_drop = ids(model.layout());
  model.drop("b", llama->id, DropEdge::kCenter);
  check(before_drop.size() == 2 && ids(model.layout()) == Strings({before_drop[1], before_drop[0]}),
        "a centre drop swaps");
  model.drop("b", llama->id, DropEdge::kTop);
  check(ids(model.layout()) == Strings({"b", llama->id}) && model.layout()->direction == "col",
        "an edge drop moves");
  const std::size_t kills = backend.killed.size();
  model.reset_grid();
  check(!model.layout() && model.terminals().empty() && model.message() == "All grid panes closed." &&
            backend.killed.size() == kills,
        "reset clears the grid (llama.cpp is not a dashboard PTY)");
  model.save_layout("x");
  check(model.message() == "Cannot save empty layout. Open at least one harness pane first.", "empty save refused");
  model.export_layout("/tmp/y.json");
  check(model.message() == "Cannot export empty layout. Open at least one harness pane first.", "empty export refused");
  check(changes > 10, "the model reports its changes");
}

// ---- presence against a control that keeps one row per (harness, workspace) -------------
// fix round 1: the grid overwrote control's managed row with every pane, so two panes of one
// harness lost presence when the second closed, and a live worker's row was taken over.

// Control's pid_alive (harness_sessions.process_ids): any /proc entry counts, zombies included,
// so a pane's pid reads as dead only once the PTY backend has reaped it.
bool pid_running(long pid) { return pid > 0 && std::filesystem::exists("/proc/" + std::to_string(pid)); }

// Reaps what the backend killed, as PtyHub's 50 ms timer does in the app.
bool wait_reaped(SessionsBackend& backend, long pid) {
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
  while (pid_running(pid) && std::chrono::steady_clock::now() < deadline) {
    for (const std::string& id : backend.sessions.ids()) (void)backend.sessions.poll(id);
    ::usleep(10000);
  }
  return !pid_running(pid);
}

class RowControl : public CaTransport {
 public:
  struct Row {
    std::string harness, workspace, disk_session_id, mode, state;
    long managed_pid = -1;  // -1: null
  };
  void send(const std::string& verb, const std::string& path, const std::string& body,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    sent.push_back({verb, path, body});
    done(answer(verb, path, body));
  }
  CaReply answer(const std::string& verb, const std::string& path, const std::string& body) {
    if (path == "/ca/harness/relaunch/embedded") {
      auto b = parsed(body);
      const std::string harness = b.find("harness")->as_string();
      const std::string ws = b.find("workspace")->as_string();
      // (the reply runs `exec sleep 30`, so the pane's pid is the process presence checks)
      const std::string sid = "harness-terminal:" + harness + ":" + ws + ":" + b.find("instance_key")->as_string();
      return {200, R"({"sessionId":")" + sid + R"(","resumedSessionId":null,"detail":"ok","program":"/bin/sh",)"
                   R"("args":["-c","exec sleep 30"],"cwd":")" + ws + R"(","rows":24,"cols":80})", ""};
    }
    if (verb == "GET" && path == "/ca/harness/sessions") {
      json_util::JsonArray out;
      for (const auto& [key, r] : rows) {
        json_util::JsonObject o{{"harness", json_util::JsonValue(r.harness)},
                                {"workspace", json_util::JsonValue(r.workspace)},
                                {"disk_session_id", json_util::JsonValue(r.disk_session_id)},
                                {"leader_socket", json_util::JsonValue(nullptr)},
                                {"registered_at", json_util::JsonValue("2026-12-11T00:00:00Z")},
                                {"mode", json_util::JsonValue(r.mode)},
                                {"state", json_util::JsonValue(r.state)},
                                {"writer_owner", json_util::JsonValue(nullptr)},
                                {"writer_acquired_at", json_util::JsonValue(nullptr)}};
        if (r.managed_pid > 0) {
          o["managed_pid"] = json_util::JsonValue(static_cast<int64_t>(r.managed_pid));
          o["pid_alive"] = json_util::JsonValue(pid_running(r.managed_pid));
        } else {
          o["managed_pid"] = json_util::JsonValue(nullptr);
          o["pid_alive"] = json_util::JsonValue(nullptr);
        }
        out.emplace_back(std::move(o));
      }
      return {200, json_util::json_stringify(json_util::JsonValue(std::move(out))), ""};
    }
    if (verb == "POST" && path == "/ca/harness/sessions/managed") {
      auto b = parsed(body);
      Row r{b.find("harness")->as_string(), b.find("workspace")->as_string(),
            b.find("disk_session_id")->as_string(), "managed", "ready", static_cast<long>(b.find("managed_pid")->as_int())};
      rows[{r.harness, r.workspace}] = r;  // ON CONFLICT(harness, workspace) DO UPDATE
      return {200, "{}", ""};
    }
    return {404, R"({"error":"not found"})", ""};
  }
  // presence.rs registered_session_is_present for one row.
  bool present(const std::string& harness, const std::string& ws) const {
    auto it = rows.find({harness, ws});
    if (it == rows.end()) return false;
    const Row& r = it->second;
    if (r.state != "ready" && r.state != "busy" && r.state != "queued") return false;
    if (r.mode != "managed") return true;
    return r.managed_pid <= 0 || pid_running(r.managed_pid);
  }
  long row_pid(const std::string& harness, const std::string& ws) const {
    auto it = rows.find({harness, ws});
    return it == rows.end() ? 0 : it->second.managed_pid;
  }
  int posts() const {
    int n = 0;
    for (const Sent& s : sent) n += s.path == "/ca/harness/sessions/managed";
    return n;
  }
  std::map<std::pair<std::string, std::string>, Row> rows;
  std::vector<Sent> sent;
};

// Ends a pane's process as if it exited by itself, then tells the model, as the widget does.
void end_pane(TerminalGridModel& model, SessionsBackend& backend, const std::string& leaf) {
  const long pid = backend.sessions.pid(model.session_for(leaf));
  (void)backend.sessions.kill(model.session_for(leaf));
  check(wait_reaped(backend, pid), "the ended pane's child is reaped");
  model.note_exit(leaf, "exited (code 1)");
}

// RowControl's answers, delivered only when the test says so (the real transport is async).
class QueuedControl : public CaTransport {
 public:
  explicit QueuedControl(RowControl* rows) : rows_(rows) {}
  void send(const std::string& verb, const std::string& path, const std::string& body,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    queue.push_back({{verb, path, body}, std::move(done)});
  }
  // Delivers the oldest queued request to `path`; false when there is none.
  bool deliver(const std::string& path) {
    for (auto it = queue.begin(); it != queue.end(); ++it) {
      if (it->first.path != path) continue;
      auto item = std::move(*it);
      queue.erase(it);
      rows_->sent.push_back(item.first);
      item.second(rows_->answer(item.first.verb, item.first.path, item.first.body));
      return true;
    }
    return false;
  }
  std::deque<std::pair<Sent, rp::dashboard::ca_overview_ops::CaReplyFn>> queue;

 private:
  RowControl* rows_;
};

std::vector<std::string> leaves_of(const TerminalGridModel& model, const std::string& harness) {
  std::vector<std::string> out;
  for (const NodePtr& l : collect_leaves(model.layout())) {
    if (l->harness == harness) out.push_back(l->id);
  }
  return out;
}

void presence_tests(const std::filesystem::path& tmp) {
  const std::string ws = tmp.string();
  RowControl control;
  SessionsBackend backend;
  TerminalGridModel model(&control, &backend);
  model.set_workspace(ws);

  // Two Gemini panes: one row, held by the first; the second pane does not take it over.
  model.launch_harness("gemini");
  model.launch_harness("gemini");
  auto gem = leaves_of(model, "gemini");
  check(gem.size() == 2, "two gemini panes");
  const long first_pid = backend.sessions.pid(model.session_for(gem[0]));
  const long second_pid = backend.sessions.pid(model.session_for(gem[1]));
  check(control.posts() == 1 && control.row_pid("gemini", ws) == first_pid, "one registration, the first pane's pid");
  {
    auto reg = parsed(control.sent[2].body);
    check(control.sent[1].verb == "GET" && control.sent[1].path == "/ca/harness/sessions" &&
              control.sent[2].path == "/ca/harness/sessions/managed" &&
              reg.find("harness")->as_string() == "gemini" && reg.find("workspace")->as_string() == ws &&
              reg.find("disk_session_id")->as_string() == model.session_for(gem[0]) &&
              reg.find("managed_pid")->as_int() == first_pid,
          "GET then POST {harness, workspace, disk_session_id, managed_pid}: " + control.sent[2].body);
  }
  check(control.present("gemini", ws), "gemini present");
  // Closing the second pane leaves presence true (the first is still running).
  model.close_pane(gem[1]);
  check(control.present("gemini", ws) && control.posts() == 1, "closing the non-owner keeps presence");

  // Two panes again; closing the owner hands the row to the other live pane.
  model.launch_harness("gemini");
  gem = leaves_of(model, "gemini");
  check(gem.size() == 2 && control.posts() == 1, "a new second pane does not register while the first runs");
  const long third_pid = backend.sessions.pid(model.session_for(gem[1]));
  model.close_pane(gem[0]);
  check(wait_reaped(backend, first_pid), "the closed owner's child is reaped");
  check(control.posts() == 2 && control.row_pid("gemini", ws) == third_pid, "closing the owner hands the row over");
  check(control.present("gemini", ws), "gemini still present after the owner closed");
  (void)second_pid;

  // The owner exits by itself with another pane running: handed over as well.
  model.launch_harness("gemini");
  gem = leaves_of(model, "gemini");
  const long fourth_pid = backend.sessions.pid(model.session_for(gem[1]));
  end_pane(model, backend, gem[0]);
  check(control.row_pid("gemini", ws) == fourth_pid && control.present("gemini", ws),
        "an exited owner hands the row to the running pane");
  // The last pane exits: the row names a dead pid, which control reports as not present.
  end_pane(model, backend, gem[1]);
  check(!control.present("gemini", ws), "no gemini pane running: not present");
  // The last pane is closed (killed and reaped): not present either.
  const auto ended = leaves_of(model, "gemini");  // exited panes stay in the grid
  model.launch_harness("gemini");
  std::string last;
  for (const std::string& l : leaves_of(model, "gemini")) {
    if (std::find(ended.begin(), ended.end(), l) == ended.end()) last = l;
  }
  const long last_pid = backend.sessions.pid(model.session_for(last));
  check(control.row_pid("gemini", ws) == last_pid && control.present("gemini", ws), "a lone pane registers again");
  model.close_pane(last);
  check(wait_reaped(backend, last_pid) && !control.present("gemini", ws), "closing the last pane: not present");

  // A live managed row that is not the grid's (a control worker) is never overwritten.
  control.rows[{"kimi", ws}] = {"kimi", ws, "kimi-disk-session", "managed", "ready", static_cast<long>(::getpid())};
  const int posts_before = control.posts();
  model.launch_harness("kimi");
  check(control.posts() == posts_before && control.row_pid("kimi", ws) == ::getpid() &&
            control.rows[{"kimi", ws}].disk_session_id == "kimi-disk-session",
        "a live managed worker's row is left alone");
  // An observed row (discovery) is present already: left alone too.
  control.rows[{"qwen", ws}] = {"qwen", ws, "qwen-disk", "observed", "ready", -1};
  model.launch_harness("qwen");
  check(control.posts() == posts_before && control.rows[{"qwen", ws}].mode == "observed",
        "an observed row is left alone");
  // A stopped row is free: the pane registers.
  control.rows[{"cursor", ws}] = {"cursor", ws, "cursor-disk", "managed", "stopped", -1};
  model.launch_harness("cursor");
  check(control.posts() == posts_before + 1 && control.present("cursor", ws), "a stopped row is taken");

  // Claude, Hermes and the shell never read or write the rows.
  const std::size_t calls = control.sent.size();
  model.launch_harness("claude");
  model.launch_harness("hermes");
  model.set_shell_program("/bin/sh");
  model.launch_harness(kShellHarness);
  check(control.sent.size() == calls + 2 && control.sent[calls].path == "/ca/harness/relaunch/embedded" &&
            control.sent[calls + 1].path == "/ca/harness/relaunch/embedded" && !control.rows.count({"claude", ws}),
        "claude and hermes relaunch without touching registrations");
  model.reset_grid();
}

// The same rules when control answers later, as the dashboard's HTTP client does.
void presence_async_tests(const std::filesystem::path& tmp) {
  const std::string ws = tmp.string();
  const std::string relaunch = "/ca/harness/relaunch/embedded";
  const std::string list = "/ca/harness/sessions";
  const std::string reg = "/ca/harness/sessions/managed";

  {
    // A pane ends while its GET is pending; a second pane launched meanwhile was skipped
    // (one registration per row at a time). The second pane must get the row.
    RowControl rows;
    QueuedControl control(&rows);
    SessionsBackend backend;
    TerminalGridModel model(&control, &backend);
    model.set_workspace(ws);
    model.launch_harness("vibe");
    check(control.deliver(relaunch), "vibe A relaunched");
    model.launch_harness("vibe");
    check(control.deliver(relaunch), "vibe B relaunched");
    const auto vibe = leaves_of(model, "vibe");
    const long b_pid = backend.sessions.pid(model.session_for(vibe[1]));
    check(control.queue.size() == 1 && control.queue.front().first.path == list, "only A's GET is in flight");
    end_pane(model, backend, vibe[0]);
    check(control.deliver(list), "A's GET answered after A ended");
    check(control.deliver(list) && control.deliver(reg), "B reads the rows and registers");
    check(rows.row_pid("vibe", ws) == b_pid && rows.present("vibe", ws), "the running pane holds the row");
    model.reset_grid();
  }
  {
    // A pane ends while its POST is pending: the row lands on a dead pid, then goes to the
    // other running pane.
    RowControl rows;
    QueuedControl control(&rows);
    SessionsBackend backend;
    TerminalGridModel model(&control, &backend);
    model.set_workspace(ws);
    model.launch_harness("muse");
    check(control.deliver(relaunch) && control.deliver(list), "muse A relaunched, rows read");
    model.launch_harness("muse");
    check(control.deliver(relaunch), "muse B relaunched");
    const auto muse = leaves_of(model, "muse");
    const long b_pid = backend.sessions.pid(model.session_for(muse[1]));
    end_pane(model, backend, muse[0]);
    check(control.deliver(reg), "A's registration lands after A ended");
    check(control.deliver(list) && control.deliver(reg), "the row is handed to B");
    check(rows.row_pid("muse", ws) == b_pid && rows.present("muse", ws), "the running pane holds the row");
    check(control.queue.empty(), "nothing else is sent");
    model.reset_grid();
  }
}

}  // namespace

int main() {
  const auto tmp = std::filesystem::temp_directory_path() /
                   ("ca_terminals_core_" + std::to_string(::getpid()));
  std::filesystem::create_directories(tmp);
  ::setenv("HOME", tmp.c_str(), 1);  // the PTY children never see the real HOME
  ::setenv("CA_HOME", (tmp / "ca").c_str(), 1);
  layout_tree_tests();
  browser_policy_tests();
  if (TerminalScreen::emulates()) {
    screen_tests();
  } else {
    // Built without libvterm: the screen shows the notice and passes keys through.
    TerminalScreen screen(4, 40);
    std::string out;
    screen.set_output([&](const std::string& bytes) { out += bytes; });
    screen.feed("ignored");
    screen.unichar(U'x');
    screen.key(Key::kEnter);
    check(screen.text().rfind(std::string(kNoTerminalEmulator).substr(0, 40), 0) == 0 && out == "x\r",
          "without libvterm the pane says so and keys still reach the PTY");
    std::cout << "ca_terminals_core_tests: built without libvterm; the libvterm screen tests were skipped\n";
  }
  model_tests(tmp);
  presence_tests(tmp);
  presence_async_tests(tmp);
  std::filesystem::remove_all(tmp);
  if (g_failures == 0) {
    std::cout << "ca_terminals_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_terminals_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
