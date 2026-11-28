#include <QApplication>
#include <QDialog>
#include <QLabel>
#include <QSplitter>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS SHELL GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

constexpr const char* kFixtureJson = R"json({
  "index_version": 0,
  "plate": {
    "asset_id": "world_map.plate.base_map_locked",
    "path": "game/art/concepts/world-map/base-map-locked.png",
    "size": [1672, 941],
    "sha256": ""
  },
  "regions": [
    {
      "id": "iron_conservatory",
      "title": "The Iron Conservatory",
      "aliases": ["Iron Conservatory"],
      "description": "Nocturnal duelling academy on the causeway island.",
      "world_uv": [0.598, 0.243],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {
          "id": "thalassa",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_1_brief.md (stage-1 boss)"
        },
        {
          "id": "unknown_guest",
          "role": "",
          "confidence": "open",
          "source": "open lore question"
        }
      ]
    },
    {
      "id": "quicksilver_gallery",
      "title": "The Quicksilver Gallery",
      "aliases": ["Quicksilver Gallery"],
      "description": "Mirrored gallery on the causeway island.",
      "world_uv": [0.606, 0.258],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": []
    },
    {
      "id": "annex",
      "title": "The Annex",
      "aliases": ["Annex"],
      "description": "Squad home base on the causeway island.",
      "world_uv": [0.627, 0.260],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": []
    },
    {
      "id": "sovereign_sanctum",
      "title": "The Sovereign Sanctum",
      "aliases": ["Sanctum"],
      "description": "Position inferred west of the eastern empire.",
      "world_uv": [0.664, 0.347],
      "placement_confidence": "inferred",
      "coord_confidence": "drafted",
      "source": "inferred (Rogue Play draft)",
      "characters": [
        {
          "id": "vaelen",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_3_brief.md"
        }
      ]
    }
  ],
  "characters": [
    {
      "id": "thalassa",
      "name": "Thalassa",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Grand Arbiter Thalassa"],
      "brief": {
        "file": "docs/design/characters/boss_1_brief.md",
        "anchor": "#boss-1-design-brief",
        "quote": "Grand Arbiter Thalassa",
        "line": null
      },
      "lore": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#61-grand-arbiter-thalassa",
        "quote": "**Name:** **Thalassa**",
        "line": 4
      },
      "links": [
        {
          "region_id": "iron_conservatory",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_1_brief.md"
        }
      ]
    }
  ],
  "factions": [],
  "graph": {
    "source_anchor": "#7-relationship-map",
    "nodes": [
      {"id": "thalassa", "display": "Thalassa", "mermaid_id": "Thalassa", "kind": "boss", "subgraph": "bosses", "line": null},
      {"id": "charlotte", "display": "Charlotte", "mermaid_id": "Charlotte", "kind": "playable", "subgraph": "playable", "line": null}
    ],
    "edges": [
      {
        "id": "e01",
        "key": "k01",
        "from": "thalassa",
        "to": "charlotte",
        "label": "guilt and mentorship",
        "style": "solid",
        "source": {
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#7-relationship-map",
          "quote": "Thalassa -->|guilt and mentorship| Charlotte",
          "line": 4
        }
      }
    ],
    "subgraphs": []
  }
})json";

// Minimal loopback HTTP server for testing Loading -> Error(500) -> Recover(200) -> Empty(200).
class MockLoreServer {
 public:
  MockLoreServer() {
    fd_ = ::socket(AF_INET, SOCK_STREAM, 0);
    if (fd_ < 0) return;
    int yes = 1;
    ::setsockopt(fd_, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = 0;
    ::inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
    if (::bind(fd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0 ||
        ::listen(fd_, 8) != 0) {
      ::close(fd_);
      fd_ = -1;
      return;
    }
    socklen_t len = sizeof(addr);
    ::getsockname(fd_, reinterpret_cast<sockaddr*>(&addr), &len);
    port_ = ntohs(addr.sin_port);
  }

  ~MockLoreServer() { stop(); }

  int port() const { return port_; }

  void serve_sequence(std::vector<std::pair<int, std::string>> responses) {
    responses_ = std::move(responses);
    thread_ = std::thread([this]() {
      for (const auto& [code, body] : responses_) {
        const int client = ::accept(fd_, nullptr, nullptr);
        if (client < 0) break;
        char buf[1024];
        (void)::recv(client, buf, sizeof(buf), 0);
        const std::string status_text = (code == 200) ? "OK" : "Internal Server Error";
        const std::string reply = "HTTP/1.1 " + std::to_string(code) + " " + status_text +
                                  "\r\nContent-Type: application/json\r\nContent-Length: " +
                                  std::to_string(body.size()) + "\r\nConnection: close\r\n\r\n" +
                                  body;
        (void)::send(client, reply.data(), reply.size(), 0);
        ::close(client);
      }
    });
  }

  void stop() {
    if (fd_ >= 0) {
      ::shutdown(fd_, SHUT_RDWR);
      ::close(fd_);
      fd_ = -1;
    }
    if (thread_.joinable()) thread_.join();
  }

 private:
  int fd_ = -1;
  int port_ = 0;
  std::vector<std::pair<int, std::string>> responses_;
  std::thread thread_;
};

void wait_until(QApplication& app, const std::function<bool()>& pred, int max_ms = 2000) {
  for (int elapsed = 0; elapsed < max_ms && !pred(); elapsed += 10) {
    app.processEvents();
    ::usleep(10000);
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto tmp = std::filesystem::temp_directory_path() /
                   ("rp_atlas_shell_gui_smoke_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp / "docs" / "design" / "bibles", ec);
  std::filesystem::create_directories(tmp / "docs" / "design" / "characters", ec);
  {
    std::ofstream f(tmp / "docs" / "design" / "bibles" / "lore_bible.md");
    f << "# Lore Bible\n\n## 6.1 Grand Arbiter Thalassa\n**Name:** **Thalassa**\n";
  }
  {
    std::ofstream f(tmp / "docs" / "design" / "characters" / "boss_1_brief.md");
    f << "# Boss 1 Design Brief\nGrand Arbiter Thalassa\n";
  }

  rp::dashboard::common::LayoutStore::set_backing_file(
      rp::dashboard::common::LayoutStore::backing_file_for_data_root(tmp.string()));
  rp::dashboard::common::LayoutStore::clear_all();

  using StripState = rp::dashboard::common::ScreenStatusStrip::State;

  // 1. Test all 4 ScreenStatusStrip states against a live loopback mock server:
  //    Loading -> Error (HTTP 500) -> Recover (HTTP 200 valid) -> Empty (HTTP 200 empty).
  MockLoreServer server;
  check(server.port() > 0, "mock loopback HTTP server started");
  server.serve_sequence({
      {500, R"({"error":"lore index is not servable"})"},
      {200, kFixtureJson},
      {200, R"({"index_version":0,"regions":[],"characters":[],"factions":[],"graph":{"nodes":[],"edges":[]}})"},
  });

  rp::dashboard::ApiClient api(tmp);
  api.set_base_url("http://127.0.0.1:" + std::to_string(server.port()));

  rp::dashboard::atlas_shell::AtlasScreen screen;
  rp::dashboard::ScreenContext ctx;
  ctx.api = &api;
  ctx.data_root = tmp.string();
  ctx.repo_root = tmp.string();
  screen.attach(ctx);

  auto* w = screen.atlas_widget();
  check(w != nullptr, "AtlasScreen exposes AtlasWidget");
  check(!w->show_mechanics(), "Show GDD / Mechanics defaults OFF (Roadmap Rule 4)");
  check(!w->mechanics_section_visible(), "Mechanics section hidden by default");

  // Pending deep link queued before /lore/index responds.
  screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?pin=sovereign_sanctum"));
  check(w->status_strip()->state() == StripState::Loading,
        "ScreenStatusStrip enters Loading state while fetching /lore/index");

  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Error; });
  check(w->status_strip()->state() == StripState::Error,
        "ScreenStatusStrip enters Error state on HTTP 500");
  check(w->status_strip()->text().contains("lore index is not servable"),
        "Error strip surfaces server 500 message");

  // Retry / Recover -> HTTP 200 valid index -> strip clears & pending deep link applies!
  w->reload();
  wait_until(app, [&]() { return w->index_loaded() && w->status_strip()->state() == StripState::Hidden; });
  check(w->status_strip()->state() == StripState::Hidden,
        "ScreenStatusStrip clears cleanly on recovery");
  check(w->selected_id() == "sovereign_sanctum" &&
            w->inspector_title() == "The Sovereign Sanctum",
        "Pending deep link #/atlas?pin=sovereign_sanctum applied on recovery");
  check(w->inspector_confidence_summary().contains("Placement: Inferred") &&
            w->inspector_confidence_summary().contains("Coords: Drafted"),
        "Inspector shows split placement_confidence and coord_confidence");

  // 2. Causeway Island (3) click list.
  w->open_causeway_cluster_list();
  check(w->causeway_list_visible(), "Causeway Island (3) click list opens");
  const QStringList cw_titles = w->causeway_listed_titles();
  check(cw_titles.size() == 3 && cw_titles.contains("The Iron Conservatory") &&
            cw_titles.contains("The Quicksilver Gallery") && cw_titles.contains("The Annex"),
        "Causeway click list lists all 3 Causeway Island sites");

  // 3. Deep link #/atlas?who=thalassa + Open source read-only jump.
  screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
  check(w->selected_id() == "thalassa" && w->inspector_title() == "Thalassa",
        "Deep link #/atlas?who=thalassa selects Thalassa");
  check(w->active_deep_link() == "#/atlas?who=thalassa", "Active deep link reflects who=thalassa");

  QString sig_file;
  int sig_line = 0;
  QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::source_open_requested,
                   [&](const QString& f, const QString&, int line) {
                     sig_file = f;
                     sig_line = line;
                   });
  check(w->open_selected_source(true), "Open source opens cited markdown file inside repo");
  check(sig_file == "docs/design/bibles/lore_bible.md" && sig_line == 4,
        "Open source emits exact file and line");
  check(w->active_source_dialog() != nullptr, "Open source displays read-only source preview dialog");
  if (w->active_source_dialog()) w->active_source_dialog()->close();

  // 4. Ctrl+K commands & F1 shortcuts.
  const auto cmds = screen.commands();
  bool found_sanctum_cmd = false;
  bool found_thalassa_cmd = false;
  bool found_mech_cmd = false;
  for (const auto& cmd : cmds) {
    if (cmd.id == "atlas.pin.sovereign_sanctum") found_sanctum_cmd = true;
    if (cmd.id == "atlas.who.thalassa") found_thalassa_cmd = true;
    if (cmd.id == "atlas.filter.mechanics") {
      found_mech_cmd = true;
      cmd.invoke();
    }
  }
  check(found_sanctum_cmd && found_thalassa_cmd && found_mech_cmd,
        "Ctrl+K commands include dynamic pins, characters, and mechanics toggle");
  check(w->show_mechanics() && w->mechanics_section_visible(),
        "Ctrl+K mechanics toggle reveals GDD/Mechanics section");
  check(screen.shortcuts().size() >= 5, "F1 shortcuts list Atlas bindings");

  // 4b. Lane B (#263): pin-nudge workbench toggles the map's nudge mode; Graph view ends it.
  w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
  w->set_nudge_mode(true);
  check(w->nudge_mode() && w->map_widget()->nudge_mode() && w->nudge_workbench() != nullptr &&
            w->plate_pyramid() != nullptr,
        "Nudge pins turns on the workbench and the map's nudge mode");
  w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
  check(!w->nudge_mode() && !w->map_widget()->nudge_mode(), "switching to Graph ends nudging");
  bool found_nudge_cmd = false;
  for (const auto& cmd : screen.commands()) {
    if (cmd.id == "atlas.nudge") found_nudge_cmd = true;
  }
  check(found_nudge_cmd, "Ctrl+K has the nudge workbench toggle");

  // 5. Lane D (#265) graph widget is hosted in the Graph view.
  w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
  check(w->graph_widget() != nullptr &&
            w->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Graph,
        "AtlasWidget hosts the lane-D graph widget in Graph view");

  // 6. LayoutStore persistence & on_layout_reset().
  w->set_undecided_only(true);
  w->set_search_query("Sanctum");
  {
    rp::dashboard::atlas_shell::AtlasScreen screen2;
    auto* w2 = screen2.atlas_widget();
    check(w2->undecided_only() && w2->search_query() == "Sanctum" &&
              w2->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Graph,
          "LayoutStore restores Atlas view, undecided_only, and search across instances");
    screen2.on_layout_reset();
    check(!w2->undecided_only() && !w2->show_mechanics() && w2->search_query().isEmpty() &&
              w2->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map,
          "on_layout_reset restores clean Atlas defaults (including mechanics OFF)");
  }

  // 7. Empty state on third server response.
  w->reload();
  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Empty; });
  check(w->status_strip()->state() == StripState::Empty,
        "ScreenStatusStrip enters Empty state when /lore/index returns 0 entities");

  server.stop();

  // 8. Server-down transport error on closed port.
  w->reload();
  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Error; });
  check(w->status_strip()->state() == StripState::Error,
        "ScreenStatusStrip enters Error state when control server is down");

  std::filesystem::remove_all(tmp, ec);
  if (g_failures > 0) {
    std::cerr << "atlas_shell_gui_smoke FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_shell_gui_smoke: PASS\n";
  return 0;
}
