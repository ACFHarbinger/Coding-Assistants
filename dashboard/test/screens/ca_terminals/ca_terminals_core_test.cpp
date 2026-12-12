// Qt-free tests of the ca-terminals core (lane S4):
//   - the layout tree, ported case by case from React's layoutTree.test.ts;
//   - the browser URL rules, from browser_pane.rs's #[cfg(test)] module and browserPane.test.tsx;
//   - the libvterm screen;
//   - the grid model against a fake CA control (layout save/load/list/delete/export/import,
//     embedded relaunch into a real /bin/sh PTY, llama.cpp 404);
//   - presence through the PresenceRegistrar seam (the default registers nothing), and the
//     spawn serial a restart into the same leaf bumps;
//   - ControlPresenceRegistrar against a fake control that answers later (fix round 3);
//   - the 16 ANSI colours per theme (WCAG contrast of all 16 x 3), libvterm's colour indexes,
//     mouse and alternate-screen modes, and the wheel decision table (EmbeddedTerminal.tsx).

#include <poll.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <map>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#include "core/theme.hpp"
#include "screens/ca_terminals/browser_policy.hpp"
#include "screens/ca_terminals/grid_layout.hpp"
#include "screens/ca_terminals/terminal_grid_model.hpp"
#include "screens/ca_terminals/terminal_screen.hpp"
#include "screens/ca_terminals/scratch_dir.hpp"
#include "screens/ca_terminals/web_harness.hpp"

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
    check(!deserialize_layout(R"({"type":"leaf","id":"1","harness":"x","kind":"tab"})"), "kind is terminal, browser or web_app");
    LeafPatch web;
    web.kind = std::string("web_app");
    web.url = std::string("http://127.0.0.1:3080/?token=abc");
    auto ds = stamp_leaf(leaf("ds-1", "deepseek"), "ds-1", web);
    check(nodes_equal(deserialize_layout(serialize_layout(ds)), ds), "web_app round trip");
    check(is_browser_leaf(*ds) && is_web_harness("deepseek") && !is_web_harness("claude"),
          "a live web_app DeepSeek leaf is a browser leaf");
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
            display_name("deepseek") == "DeepSeek" && display_name("llamacpp") == "llama.cpp" &&
            display_name("x") == "x",
        "display names");
  check(all_harnesses().size() == 10 && all_harnesses().front() == "grok" &&
            all_harnesses().back() == "deepseek",
        "ten harnesses, grok first, official DeepSeek last");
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
  {
    const BrowserUrlPolicy web = web_harness_policy();
    check(!web.open("http://127.0.0.1:3080/?token=abc") && web.follow("http://127.0.0.1:3080/?token=abc"),
          "dsh loopback URL opens in the web harness pane");
    check(web.open("https://chat.deepseek.com/") == std::optional<std::string>(kWebHarnessUrlError),
          "the public DeepSeek GUI is not the official harness");
    check(web.open("https://user:secret@127.0.0.1/") == std::optional<std::string>(kWebHarnessUrlError),
          "web harness URLs may not carry credentials");
  }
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
  check(control.sent.back().path == "/ca/harness/relaunch/embedded" &&
            parsed(control.sent.back().body).find("cwd")->as_string() == "/p/a",
        "Connect sends the leaf's cwd");
  check(model.session_for("a") == "sid-a" && model.spawn_serial("a") == 1, "the imported leaf is connected");
  check(model.message() == std::string("ok. ") + kPresenceNotPorted,
        "the default registrar registers nothing and says so: " + model.message());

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

// ---- presence through the registrar seam; restarts into the same leaf -------------------
// fix round 2: POST /ca/harness/sessions/managed put the pane's pid in control's managed-worker
// slot, whose managed start and stop kill that pid (verified against control). The grid now
// registers nothing by default; an embedded register/unregister route plugs in as a registrar.

class FakeRegistrar : public PresenceRegistrar {
 public:
  std::string pane_started(const EmbeddedPane& pane) override {
    started.push_back(pane);
    return note;
  }
  void pane_ended(const std::string& leaf_id) override { ended.push_back(leaf_id); }
  std::vector<EmbeddedPane> started;
  std::vector<std::string> ended;
  std::string note;
};

// Control's embedded relaunch: the session id is fixed by (harness, workspace, instance_key),
// so a restart into a leaf reuses it, as hub_relaunch_harness_embedded does.
CaReply relaunch_reply(const Sent& s, const std::string& resumed) {
  if (s.path != "/ca/harness/relaunch/embedded") return {404, R"({"error":"not found"})", ""};
  auto b = parsed(s.body);
  const std::string ws = b.find("workspace")->as_string();
  const std::string sid = "harness-terminal:" + b.find("harness")->as_string() + ":" + ws + ":" +
                          b.find("instance_key")->as_string();
  return {200, R"({"sessionId":")" + sid + R"(","resumedSessionId":)" + resumed + R"(,"detail":"ok","program":"/bin/sh",)"
               R"("args":["-c","exec sleep 30"],"cwd":")" + ws + R"(","rows":24,"cols":80})", ""};
}

bool touches_registrations(const std::vector<Sent>& sent) {
  return std::any_of(sent.begin(), sent.end(),
                     [](const Sent& s) { return s.path.rfind("/ca/harness/sessions", 0) == 0; });
}

void presence_tests(const std::filesystem::path& tmp) {
  const std::string ws = tmp.string();
  {
    // The default registers nothing: no GET or POST to /ca/harness/sessions*, for any harness.
    FakeControl control;
    control.handler = [](const Sent& s) { return relaunch_reply(s, "null"); };
    SessionsBackend backend;
    TerminalGridModel model(&control, &backend);
    model.set_workspace(ws);
    for (const char* h : {"codex", "gemini", "grok", "kimi", "qwen", "cursor", "claude", "hermes"}) {
      model.launch_harness(h);
    }
    check(model.terminals().size() == 8, "eight panes started");
    check(!touches_registrations(control.sent), "the default never calls /ca/harness/sessions*");
    check(model.message() == "ok", "hermes has no presence field: no note");
    model.launch_harness("codex");
    check(model.message() == std::string("ok. ") + kPresenceNotPorted, "a presence harness says it is not registered");
    model.reset_grid();
  }

  FakeControl control;
  control.handler = [](const Sent& s) { return relaunch_reply(s, R"("disk-1")"); };
  SessionsBackend backend;
  TerminalGridModel model(&control, &backend);
  FakeRegistrar registrar;
  model.set_presence_registrar(&registrar);
  model.set_workspace(ws);

  model.launch_harness("gemini");
  const std::string leaf = model.terminals().begin()->first;
  const std::string sid = model.session_for(leaf);
  check(registrar.started.size() == 1, "a gemini pane is reported");
  {
    const EmbeddedPane& p = registrar.started[0];
    check(p.leaf_id == leaf && p.harness == "gemini" && p.workspace == ws && p.session_id == sid &&
              p.disk_session_id == "disk-1" && p.pid > 0 && p.pid == backend.sessions.pid(sid),
          "the registrar gets leaf, harness, workspace, session, resumed disk id and the pane's pid");
  }
  check(model.message() == "ok" && !touches_registrations(control.sent), "an empty note adds nothing; no route called");

  // Claude (the Claude Channel), Hermes (no field) and the shell are not reported.
  model.launch_harness("claude");
  model.launch_harness("hermes");
  model.set_shell_program("/bin/sh");
  model.launch_harness(kShellHarness);
  check(registrar.started.size() == 1, "claude, hermes and the shell are not reported");

  // An exit ends it once.
  (void)backend.sessions.kill(sid);
  model.note_exit(leaf, "exited (code 1)");
  model.note_exit(leaf, "exited (code 1)");
  check(registrar.ended == std::vector<std::string>{leaf}, "an exit is reported once");

  // Restart (Connect on the exited leaf): the same session id, a new spawn serial, a new pid.
  check(model.spawn_serial(leaf) == 1, "one start so far");
  const long old_pid = registrar.started[0].pid;
  model.launch_harness("gemini", leaf);
  check(model.session_for(leaf) == sid, "a restart reuses the leaf's session id");
  check(model.spawn_serial(leaf) == 2, "a restart bumps the spawn serial");
  check(registrar.started.size() == 2 && registrar.started[1].leaf_id == leaf &&
            registrar.started[1].pid == backend.sessions.pid(sid) && registrar.started[1].pid != old_pid,
        "the restarted process is reported with its own pid");
  // A restart of a running pane ends the old registration before the new one starts.
  model.launch_harness("gemini", leaf);
  check(registrar.ended.size() == 2 && registrar.ended[1] == leaf && registrar.started.size() == 3,
        "restarting a running pane ends, then starts");

  // Close, load without the leaf, reset: each ends what is still registered.
  model.launch_harness("codex");
  model.launch_harness("kimi");
  std::string codex, kimi;
  for (const NodePtr& l : collect_leaves(model.layout())) {
    if (l->harness == "codex") codex = l->id;
    if (l->harness == "kimi") kimi = l->id;
  }
  model.close_pane(codex);
  check(registrar.ended.back() == codex && model.spawn_serial(codex) == 0, "closing ends it and drops its serial");
  model.apply_loaded(find_leaf(model.layout(), kimi), std::nullopt);  // a layout of the kimi leaf only
  check(registrar.ended.back() == leaf, "a load without the gemini leaf ends it");
  const std::size_t ended = registrar.ended.size();
  model.reset_grid();
  check(registrar.ended.size() == ended + 1 && registrar.ended.back() == kimi, "reset ends the rest");
  model.reset_grid();
  check(registrar.ended.size() == ended + 1, "nothing is ended twice");
  // Every started pane was ended exactly once.
  std::map<std::string, int> balance;
  for (const EmbeddedPane& p : registrar.started) ++balance[p.leaf_id];
  for (const std::string& l : registrar.ended) --balance[l];
  check(std::all_of(balance.begin(), balance.end(), [](const auto& kv) { return kv.second == 0; }),
        "starts and ends balance");
  check(!touches_registrations(control.sent), "the grid itself never calls /ca/harness/sessions*");
}

// ---- the 16 ANSI colours per theme (fix round 3) ----------------------------------------
// libvterm's stock palette gave SGR 93 a contrast of 1.01 on Parchment's #fcf8f2.
void palette_tests() {
  check(parse_hex_rgb("#fcf8f2") == Rgb{0xfc, 0xf8, 0xf2} && parse_hex_rgb("221711") == Rgb{0x22, 0x17, 0x11} &&
            parse_hex_rgb("#12345") == Rgb{} && parse_hex_rgb("#zz0000") == Rgb{},
        "hex parsing");
  check(std::abs(contrast_ratio({0, 0, 0}, {255, 255, 255}) - 21.0) < 1e-9 &&
            std::abs(contrast_ratio({10, 20, 30}, {10, 20, 30}) - 1.0) < 1e-9,
        "WCAG contrast bounds");
  check(contrast_ratio({0xff, 0xff, 0x40}, parse_hex_rgb("#fcf8f2")) < 1.1,
        "the stock bright yellow is unreadable on Parchment (the bug this fixes)");
  // Every SGR foreground (30-37 and 90-97) against each theme's terminal background, which is
  // what TerminalView fills: core/theme.hpp's bg_input.
  int pairs = 0;
  for (const auto theme_id : rp::dashboard::known_theme_ids()) {
    const std::string theme(theme_id);
    const Rgb background = parse_hex_rgb(rp::dashboard::palette_for(theme).bg_input);
    const AnsiPalette& palette = ansi_palette_for(theme);
    for (int i = 0; i < 16; ++i) {
      const double ratio = contrast_ratio(palette.colors[i], background);
      ++pairs;
      check(ratio >= kMinAnsiContrast, theme + ": SGR " + std::to_string(i < 8 ? 30 + i : 82 + i) +
                                           " has contrast " + std::to_string(ratio) + " (< 4.5)");
    }
    // Colours stay distinguishable: no two of the 16 are the same.
    for (int i = 0; i < 16; ++i) {
      for (int j = i + 1; j < 16; ++j) {
        check(!(palette.colors[i] == palette.colors[j]), theme + ": ANSI " + std::to_string(i) + " and " +
                                                             std::to_string(j) + " are the same colour");
      }
    }
  }
  check(pairs == 48, "16 colours x 3 themes checked: " + std::to_string(pairs));
  check(&ansi_palette_for("unknown") == &ansi_palette_for("velvet"), "an unknown theme is Velvet");

  // Which colour a cell's text gets.
  const AnsiPalette& parchment = ansi_palette_for("parchment");
  Cell c;
  check(!cell_foreground(c, parchment), "default foreground: the theme's text colour");
  c.default_fg = false;
  c.fg = {1, 2, 3};
  c.fg_index = 11;
  check(cell_foreground(c, parchment) == std::optional<Rgb>(parchment.colors[11]),
        "an ANSI colour on the default background is the theme's");
  c.default_bg = false;
  c.bg_index = 6;
  check(cell_foreground(c, parchment) == std::optional<Rgb>(Rgb{1, 2, 3}),
        "on its own background a cell keeps libvterm's pair");
  c.default_bg = true;
  c.fg_index = -1;  // a 256-colour or RGB foreground
  check(cell_foreground(c, parchment) == std::optional<Rgb>(Rgb{1, 2, 3}), "other colours stay as libvterm resolves them");
}

// ---- libvterm: colour indexes, mouse and alternate-screen modes, wheel reports --------------
void screen_mode_tests() {
  TerminalScreen screen(6, 30, 50);
  std::string sent;
  screen.set_output([&](const std::string& s) { sent += s; });
  screen.feed("\x1b[93mY\x1b[1;34mB\x1b[0m\x1b[42mG\x1b[0m\x1b[38;5;200mX\x1b[0m");
  check(screen.cell(0, 0).fg_index == 11 && screen.cell(0, 0).default_bg, "SGR 93 keeps index 11");
  check(screen.cell(0, 1).fg_index == 12, "bold SGR 34 is bright blue (index 12)");
  check(screen.cell(0, 2).bg_index == 2 && screen.cell(0, 2).fg_index == -1 && !screen.cell(0, 2).default_bg,
        "SGR 42 keeps background index 2");
  check(screen.cell(0, 3).fg_index == -1 && !screen.cell(0, 3).default_fg, "a 256-colour index above 15 is not ANSI");

  // Scrolled off and popped back on resize: the index survives the round trip.
  screen.feed("\r\n\x1b[91mred\x1b[0m");
  for (int i = 0; i < 10; ++i) screen.feed("\r\nfill" + std::to_string(i));
  bool found = false;
  for (std::size_t i = 0; i < screen.scrollback_size(); ++i) {
    const auto& line = screen.scrollback_line(i);
    if (!line.empty() && line[0].chars == U"r" && line[0].fg_index == 9) found = true;
  }
  check(found, "the scrollback keeps the ANSI index");
  screen.resize(20, 30);
  bool popped = false;
  for (int r = 0; r < screen.rows(); ++r) {
    if (screen.row_text(r) == "red" && screen.cell(r, 0).fg_index == 9) popped = true;
  }
  check(popped, "a line popped back on resize keeps index 9");

  // Modes come from libvterm's terminal properties.
  check(!screen.mouse_reporting() && !screen.alt_screen(), "modes start off");
  sent.clear();
  screen.wheel_report(true, 0, 0);
  check(sent.empty(), "no mouse report while reporting is off");
  screen.feed("\x1b[?1049h");
  check(screen.alt_screen() && !screen.mouse_reporting(), "DECSET 1049: alternate screen");
  screen.feed("\x1b[?1000h\x1b[?1006h");
  check(screen.mouse_reporting(), "DECSET 1000: mouse reporting");
  sent.clear();
  screen.wheel_report(true, 2, 4);
  screen.wheel_report(false, 2, 4);
  check(sent == "\x1b[<64;5;3M\x1b[<65;5;3M", "SGR 1006 wheel reports, 1-based: " + sent);
  screen.feed("\x1b[?1006l");
  sent.clear();
  screen.wheel_report(false, 0, 0);
  check(sent == std::string("\x1b[M") + char(32 + 65) + char(32 + 1) + char(32 + 1), "X10 wheel-down report");
  screen.feed("\x1b[?1000l\x1b[?1049l");
  check(!screen.mouse_reporting() && !screen.alt_screen(), "DECRST turns both off");
}

// ---- the wheel: React EmbeddedTerminal.tsx attachCustomWheelEventHandler -----------------
void wheel_tests() {
  auto action = [](bool focused, const std::string& sid, bool mouse, bool alt, bool can = true) {
    WheelInput in;
    in.focused = focused;
    in.session_id = sid;
    in.mouse_reporting = mouse;
    in.alt_screen = alt;
    in.can_report_mouse = can;
    return wheel_action(in);
  };
  const std::string grok = "harness-terminal:grok:/ws:leaf-grok-1";
  const std::string claude = "harness-terminal:claude:/ws:leaf-claude-1";
  // The decision table.
  check(action(false, grok, true, true) == WheelAction::kIgnore, "unfocused: nothing (React returns false)");
  check(action(false, claude, false, false) == WheelAction::kIgnore, "unfocused plain pane: nothing");
  check(action(true, claude, false, false) == WheelAction::kScrollback, "plain shell: local scrollback");
  check(action(true, grok, false, false) == WheelAction::kArrowKeys, "Grok: arrows even on the primary screen");
  check(action(true, grok, true, true) == WheelAction::kArrowKeys, "Grok: arrows even with mouse reporting on");
  check(action(true, claude, true, false) == WheelAction::kMouseReport, "mouse reporting on: a mouse report");
  check(action(true, claude, true, true) == WheelAction::kMouseReport, "mouse reporting on the alt screen: a report");
  check(action(true, claude, true, false, false) == WheelAction::kArrowKeys, "no encoder: arrows (React's bytes)");
  check(action(true, claude, false, true) == WheelAction::kArrowKeys, "alternate screen: arrows");
  check(action(true, "xharness-terminal:grok:", false, false) == WheelAction::kScrollback,
        "the Grok prefix must start the id");

  // wheelToPtyData: steps = clamp(round(|deltaY| / 30) || 1, 1, 12).
  check(wheel_delta_y(120) == -100 && wheel_delta_y(-120) == 100 && wheel_delta_y(240) == -200,
        "a Qt notch is about 100 px of deltaY, up negative");
  check(wheel_steps(-100) == 3 && wheel_steps(100) == 3 && wheel_steps(10) == 1 && wheel_steps(0) == 1 &&
            wheel_steps(1000) == 12 && wheel_steps(45) == 2,
        "steps");
  check(wheel_arrow_bytes(wheel_delta_y(120)) == "\x1b[A\x1b[A\x1b[A", "one notch up: three ESC[A");
  check(wheel_arrow_bytes(wheel_delta_y(-120)) == "\x1b[B\x1b[B\x1b[B", "one notch down: three ESC[B");
  check(wheel_notches(120) == 1 && wheel_notches(-360) == 3 && wheel_notches(15) == 1 && wheel_notches(9000) == 12,
        "one mouse report per notch");
  check(wheel_scroll_lines(120) == 3 && wheel_scroll_lines(-120) == -3, "the scrollback moves three lines a notch");

  // applyDecPrivateModes (used without libvterm).
  DecModes m;
  apply_dec_private_modes("x\x1b[?1049h", m);
  check(m.alt && !m.mouse, "1049h: alt");
  apply_dec_private_modes("\x1b[?1000;1006h", m);
  check(m.mouse, "1000;1006h: mouse");
  apply_dec_private_modes("\x1b[?25l\x1b[?47l", m);
  check(!m.alt && m.mouse, "25l is neither; 47l: alt off");
  apply_dec_private_modes("\x1b[?1015l", m);
  check(!m.mouse, "1015l: mouse off");
  apply_dec_private_modes("\x1b[?h\x1b[1049h\x1b[?1047", m);
  check(!m.alt && !m.mouse, "malformed or non-private sequences change nothing");
}

// ---- ControlPresenceRegistrar against a fake control that answers later -------------------

class DeferredControl : public CaTransport {
 public:
  using Handler = std::function<CaReply(const Sent&)>;
  void send(const std::string& verb, const std::string& path, const std::string& body,
            rp::dashboard::ca_overview_ops::CaReplyFn done) override {
    Sent s{verb, path, body};
    sent.push_back(s);
    if (immediate || (answer_now && answer_now(s))) {
      done(handler(s));
    } else {
      queue.emplace_back(s, std::move(done));
    }
  }
  void flush() {
    auto pending = std::move(queue);
    queue.clear();
    for (auto& [s, done] : pending) done(handler(s));
  }
  std::vector<Sent> deletes() const {
    std::vector<Sent> out;
    for (const Sent& s : sent) {
      if (s.verb == "DELETE") out.push_back(s);
    }
    return out;
  }
  Handler handler;
  bool immediate = false;
  std::function<bool(const Sent&)> answer_now;  // these are answered at once, the rest on flush()
  std::vector<Sent> sent;
  std::vector<std::pair<Sent, rp::dashboard::ca_overview_ops::CaReplyFn>> queue;
};

// Control's embedded registration: ids e1, e2, ... in POST order; relaunch as in control.
CaReply embedded_control(const Sent& s, int& next_id) {
  if (s.path == "/ca/harness/sessions/embedded" && s.verb == "POST") {
    return {200, R"({"id":"e)" + std::to_string(++next_id) + R"("})", ""};
  }
  if (s.path.rfind("/ca/harness/sessions/embedded?id=", 0) == 0 && s.verb == "DELETE") return {200, "{}", ""};
  return relaunch_reply(s, "null");
}

void registrar_tests(const std::filesystem::path& tmp) {
  const std::string ws = tmp.string();
  EmbeddedPane pane{"leaf-gemini-1", "gemini", ws, "sid-1", "sid-1", 4242};
  {
    auto body = parsed(embedded_register_body(pane));
    check(body.as_object()->size() == 4 && body.find("pane_id")->as_string() == "leaf-gemini-1" &&
              body.find("pid")->as_int() == 4242 && body.find("harness")->as_string() == "gemini" &&
              body.find("workspace")->as_string() == ws,
          "register body: {pane_id, pid, harness, workspace} (no agent id): " + embedded_register_body(pane));
    check(embedded_unregister_path("e 1/x") == "/ca/harness/sessions/embedded?id=e%201%2Fx" &&
              parsed(embedded_unregister_body("e1")).find("id")->as_string() == "e1",
          "unregister: the id in the query (ApiClient drops DELETE bodies) and the body");
    check(parse_embedded_registration(R"({"id":"abc"})") == "abc" && parse_embedded_registration(R"({"id":7})") == "7" &&
              parse_embedded_registration("{}").empty() && parse_embedded_registration("nope").empty(),
          "the {id} reply");
  }

  // Register on start, unregister on exit; an answered registration is taken back at once.
  {
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) { return embedded_control(s, ids); };
    ControlPresenceRegistrar registrar(&control);
    check(registrar.pane_started(pane).empty(), "no note while the POST is out");
    check(registrar.pending() == 1 && control.sent.size() == 1 && control.sent[0].verb == "POST" &&
              control.sent[0].path == "/ca/harness/sessions/embedded",
          "one POST");
    control.flush();
    check(registrar.pending() == 0 && registrar.live_ids() == std::map<std::string, std::string>{{pane.leaf_id, "e1"}},
          "the id is kept per pane");
    registrar.pane_ended(pane.leaf_id);
    check(control.deletes().size() == 1 && control.deletes()[0].path == "/ca/harness/sessions/embedded?id=e1" &&
              parsed(control.deletes()[0].body).find("id")->as_string() == "e1" && registrar.live_ids().empty(),
          "the pane's end sends DELETE for its id");
    registrar.pane_ended(pane.leaf_id);
    check(control.deletes().size() == 1, "a second end sends nothing");

    // A pid that is not a process is not registered.
    EmbeddedPane no_pid = pane;
    no_pid.pid = -1;
    const std::size_t before = control.sent.size();
    check(registrar.pane_started(no_pid).empty() && control.sent.size() == before, "no pid: nothing sent");
  }

  // The pane ends before its POST answers: the DELETE goes out once the id lands.
  {
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) { return embedded_control(s, ids); };
    ControlPresenceRegistrar registrar(&control);
    (void)registrar.pane_started(pane);
    registrar.pane_ended(pane.leaf_id);
    check(control.deletes().empty() && registrar.pending() == 1, "nothing to delete before the id is known");
    control.flush();
    check(control.deletes().size() == 1 && control.deletes()[0].path == "/ca/harness/sessions/embedded?id=e1" &&
              registrar.pending() == 0 && registrar.live_ids().empty(),
          "the late id is unregistered at once");
  }

  // A restart in the same leaf while the first POST is out: keyed by registration, not leaf.
  {
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) { return embedded_control(s, ids); };
    ControlPresenceRegistrar registrar(&control);
    (void)registrar.pane_started(pane);
    registrar.pane_ended(pane.leaf_id);  // the model ends the old process first
    EmbeddedPane again = pane;
    again.pid = 4343;
    (void)registrar.pane_started(again);
    control.flush();  // e1 for the old process, e2 for the new one
    check(control.deletes().size() == 1 && control.deletes()[0].path == "/ca/harness/sessions/embedded?id=e1",
          "only the old registration is taken back");
    check(registrar.live_ids() == std::map<std::string, std::string>{{pane.leaf_id, "e2"}}, "the new one stays live");
  }

  // A control without the route (404): the "not available" note once, then nothing is sent.
  {
    DeferredControl control;
    control.handler = [](const Sent&) -> CaReply { return {404, R"({"error":"not found"})", ""}; };
    ControlPresenceRegistrar registrar(&control);
    std::vector<std::string> notes;
    registrar.set_note_sink([&](const std::string& n) { notes.push_back(n); });
    (void)registrar.pane_started(pane);
    control.flush();
    check(notes == std::vector<std::string>{kPresenceNotPorted} && registrar.unavailable(),
          "a 404 notes that presence is not available");
    const std::size_t before = control.sent.size();
    check(registrar.pane_started(pane) == kPresenceNotPorted && control.sent.size() == before,
          "later panes are not posted and say so at once");
    registrar.pane_ended(pane.leaf_id);
    check(control.deletes().empty() && notes.size() == 1, "nothing to take back; the note is not repeated");
  }

  // Other failures say what happened; a reply without an id too.
  {
    DeferredControl control;
    control.handler = [](const Sent&) -> CaReply { return {403, R"({"error":"overseer only"})", ""}; };
    ControlPresenceRegistrar registrar(&control);
    std::vector<std::string> notes;
    registrar.set_note_sink([&](const std::string& n) { notes.push_back(n); });
    (void)registrar.pane_started(pane);
    control.flush();
    check(notes.size() == 1 && contains(notes[0], "overseer") && !registrar.unavailable() && registrar.pending() == 0,
          "a refusal is noted: " + (notes.empty() ? std::string() : notes[0]));
    control.handler = [](const Sent&) -> CaReply { return {200, "{}", ""}; };
    (void)registrar.pane_started(pane);
    control.flush();
    check(notes.size() == 2 && notes[1] == "Workspace presence registration did not return an id.", "no id");
    registrar.pane_ended(pane.leaf_id);
    check(control.deletes().empty(), "a failed registration is not taken back");
  }
  {
    // A refused unregister is noted; a 404 for it (already gone) is not.
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) -> CaReply {
      if (s.verb == "DELETE") {
        return s.path.find("e1") != std::string::npos ? CaReply{500, R"({"error":"database is locked"})", ""}
                                                       : CaReply{404, R"({"error":"no such embedded session"})", ""};
      }
      return embedded_control(s, ids);
    };
    control.immediate = true;
    ControlPresenceRegistrar registrar(&control);
    std::vector<std::string> notes;
    registrar.set_note_sink([&](const std::string& n) { notes.push_back(n); });
    (void)registrar.pane_started(pane);
    registrar.pane_ended(pane.leaf_id);
    check(notes.size() == 1 && contains(notes[0], "database is locked"),
          "a refused unregister is noted: " + (notes.empty() ? std::string() : notes[0]));
    (void)registrar.pane_started(pane);
    registrar.pane_ended(pane.leaf_id);
    check(notes.size() == 1 && control.deletes().size() == 2, "a 404 on unregister is quiet");
  }

  // A reply after the registrar is gone does not touch freed memory (the state is shared).
  {
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) { return embedded_control(s, ids); };
    {
      ControlPresenceRegistrar registrar(&control);
      (void)registrar.pane_started(pane);
      registrar.pane_ended(pane.leaf_id);
    }
    control.flush();
    check(control.deletes().size() == 1, "the late id is still taken back");
  }

  // Through the model: notes reach the status line, and the destructor ends every registration,
  // the answered ones (DELETE now) and the pending ones (DELETE when their id lands).
  {
    DeferredControl control;
    int ids = 0;
    control.handler = [&](const Sent& s) { return embedded_control(s, ids); };
    SessionsBackend backend;
    ControlPresenceRegistrar registrar(&control);
    {
      TerminalGridModel model(&control, &backend);
      model.set_presence_registrar(&registrar);
      model.set_workspace(ws);
      // The relaunch answers at once; registrations wait for flush().
      control.answer_now = [](const Sent& s) { return s.path == "/ca/harness/relaunch/embedded"; };
      model.launch_harness("gemini");
      control.flush();
      check(control.sent.size() == 2 && control.sent[1].verb == "POST" &&
                parsed(control.sent[1].body).find("pid")->as_int() > 0,
            "a gemini pane is registered with its pid");
      check(model.message() == "ok", "no note when the registration succeeds: " + model.message());
      model.launch_harness("codex");   // its POST stays out
      model.launch_harness("claude");  // not registered at all
      check(registrar.live_ids().size() == 1 && registrar.pending() == 1, "one live, one pending");
    }
    check(control.deletes().size() == 1 && control.deletes()[0].path == "/ca/harness/sessions/embedded?id=e1",
          "the destructor takes back the answered registration");
    control.flush();
    check(control.deletes().size() == 2 && control.deletes()[1].path == "/ca/harness/sessions/embedded?id=e2" &&
              registrar.live_ids().empty() && registrar.pending() == 0,
          "and the pending one once its id lands");
  }
  {
    // A 404 note reaches the model's status line after the relaunch detail.
    DeferredControl control;
    control.handler = [](const Sent& s) -> CaReply {
      if (s.path.rfind("/ca/harness/sessions", 0) == 0) return {404, R"({"error":"not found"})", ""};
      return relaunch_reply(s, "null");
    };
    control.immediate = true;
    SessionsBackend backend;
    ControlPresenceRegistrar registrar(&control);
    TerminalGridModel model(&control, &backend);
    model.set_presence_registrar(&registrar);
    model.set_workspace(ws);
    int changes = 0;
    model.set_on_changed([&] { ++changes; });
    model.launch_harness("kimi");
    check(model.message() == std::string("ok. ") + kPresenceNotPorted, "the 404 note follows the detail: " + model.message());
    model.launch_harness("qwen");
    check(model.message() == std::string("ok. ") + kPresenceNotPorted, "and again for the next pane, from memory");
    check(changes > 2, "notes re-render");
    model.reset_grid();
  }
}

void web_harness_model_tests(const std::filesystem::path& tmp) {
  const std::string ws = tmp.string();
  FakeControl control;
  control.handler = [](const Sent& s) -> CaReply {
    if (s.path == kWebStartPath) {
      return {200,
              R"({"harness":"deepseek","workspace":"/w","url":"http://127.0.0.1:3080/?token=abc","port":3080,)"
              R"("pid":4242,"detail":"DeepSeek web app on http://127.0.0.1:3080"})",
              ""};
    }
    if (s.path == kWebStopPath) return {200, "{}", ""};
    return {404, R"({"error":"not found"})", ""};
  };
  SessionsBackend backend;
  TerminalGridModel model(&control, &backend);
  model.set_workspace(ws);
  model.launch_harness("deepseek");
  check(control.sent.size() == 1 && control.sent[0].path == kWebStartPath, "DeepSeek starts via the web route");
  check(parsed(control.sent[0].body).find("harness")->as_string() == "deepseek", "web start body names deepseek");
  check(backend.specs.empty(), "the web harness starts no PTY");
  NodePtr leaf;
  for (const NodePtr& l : collect_leaves(model.layout())) leaf = l;
  check(leaf && leaf->harness == "deepseek" && leaf->kind == std::optional<std::string>("web_app") &&
            leaf->url == std::optional<std::string>("http://127.0.0.1:3080/?token=abc"),
        "the leaf is a web_app at the printed URL");
  check(is_browser_leaf(*leaf), "the live DeepSeek leaf is a browser leaf");
  model.close_pane(leaf->id);
  check(control.sent.back().path == kWebStopPath, "closing the last DeepSeek pane stops the server");
  check(!model.layout(), "the pane is gone");
}

}  // namespace

int main() {
  rp::dashboard::test::ScratchDir scratch("ca_terminals_core_");  // first: removed last, on every path
  if (!scratch.ok()) {
    std::cerr << "ca_terminals_core_test: cannot make a temp dir\n";
    return 1;
  }
  const std::filesystem::path& tmp = scratch.path();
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
    screen.feed("\x1b[?1049h\x1b[?1000h");
    out.clear();
    screen.wheel_report(true, 0, 0);
    check(screen.alt_screen() && screen.mouse_reporting() && out.empty(),
          "without libvterm the modes come from applyDecPrivateModes and no report is encoded");
    std::cout << "ca_terminals_core_tests: built without libvterm; the libvterm screen tests were skipped\n";
  }
  palette_tests();
  wheel_tests();
  if (TerminalScreen::emulates()) screen_mode_tests();
  model_tests(tmp);
  presence_tests(tmp);
  registrar_tests(tmp);
  web_harness_model_tests(tmp);
  if (g_failures == 0) {
    std::cout << "ca_terminals_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_terminals_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
