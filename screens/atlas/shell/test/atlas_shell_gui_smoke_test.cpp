#include <QApplication>
#include <QBuffer>
#include <QDialog>
#include <QImage>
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
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS SHELL GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string make_tiny_png(QColor color) {
  QImage img(16, 16, QImage::Format_RGBA8888);
  img.fill(color);
  QByteArray ba;
  QBuffer buf(&ba);
  buf.open(QIODevice::WriteOnly);
  img.save(&buf, "PNG");
  return std::string(ba.constData(), static_cast<size_t>(ba.size()));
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
      "portrait": {
        "available": false,
        "tier": null,
        "path": null,
        "url_thumb": null,
        "url_full": null,
        "source": null
      },
      "links": [
        {
          "region_id": "iron_conservatory",
          "role": "encounter",
          "confidence": "doc",
          "source": "docs/design/characters/boss_1_brief.md"
        }
      ]
    },
    {
      "id": "charlotte",
      "name": "Charlotte",
      "kind": "playable",
      "squad": 1,
      "confidence": "overseer",
      "aliases": [],
      "brief": null,
      "lore": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#charlotte",
        "quote": "**Charlotte** leads Squad 1",
        "line": 4
      },
      "portrait": {
        "available": true,
        "tier": null,
        "path": "game/art/concepts/character-1/neutral-locked.jpg",
        "url_thumb": "/lore/portrait/charlotte?size=thumb&safe=0",
        "url_full": "/lore/portrait/charlotte?size=full&safe=0",
        "source": {"file": "game/art/concepts/character-1/neutral-locked.jpg", "manifest": null}
      },
      "links": []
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

// Loopback mock server serving /lore/index sequence AND /lore/portrait/<id> bytes.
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
        ::listen(fd_, 16) != 0) {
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
  int portrait_requests() const { return portrait_requests_.load(); }
  int safe_portrait_requests() const { return safe_portrait_requests_.load(); }

  void start(std::vector<std::pair<int, std::string>> index_responses, std::string normal_png,
             std::string masked_png) {
    index_responses_ = std::move(index_responses);
    normal_png_ = std::move(normal_png);
    masked_png_ = std::move(masked_png);
    running_ = true;
    thread_ = std::thread([this]() {
      size_t idx_pos = 0;
      while (running_) {
        const int client = ::accept(fd_, nullptr, nullptr);
        if (client < 0) break;
        char buf[2048] = {};
        const ssize_t n = ::recv(client, buf, sizeof(buf) - 1, 0);
        const std::string req(n > 0 ? buf : "", n > 0 ? static_cast<size_t>(n) : 0);

        int code = 200;
        std::string content_type = "application/json";
        std::string body = "{}";

        if (req.find("GET /lore/portrait/") != std::string::npos) {
          ++portrait_requests_;
          content_type = "image/png";
          if (req.find("safe=1") != std::string::npos) {
            ++safe_portrait_requests_;
            body = masked_png_;
          } else {
            body = normal_png_;
          }
        } else if (idx_pos < index_responses_.size()) {
          code = index_responses_[idx_pos].first;
          body = index_responses_[idx_pos].second;
          ++idx_pos;
        } else {
          code = 200;
          body = R"({"index_version":0,"regions":[],"characters":[],"factions":[],"graph":{"nodes":[],"edges":[]}})";
        }

        const std::string status_text = (code == 200) ? "OK" : "Internal Server Error";
        const std::string reply = "HTTP/1.1 " + std::to_string(code) + " " + status_text +
                                  "\r\nContent-Type: " + content_type +
                                  "\r\nContent-Length: " + std::to_string(body.size()) +
                                  "\r\nConnection: close\r\n\r\n" + body;
        (void)::send(client, reply.data(), reply.size(), 0);
        ::close(client);
      }
    });
  }

  void stop() {
    running_ = false;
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
  std::atomic<bool> running_{false};
  std::atomic<int> portrait_requests_{0};
  std::atomic<int> safe_portrait_requests_{0};
  std::vector<std::pair<int, std::string>> index_responses_;
  std::string normal_png_;
  std::string masked_png_;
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
  using PortraitState = rp::dashboard::atlas_shell::PortraitVisualState;

  MockLoreServer server;
  check(server.port() > 0, "mock loopback HTTP server started");
  server.start(
      {
          {500, R"({"error":"lore index is not servable"})"},
          {200, kFixtureJson},
          {200, R"({"index_version":0,"regions":[],"characters":[],"factions":[],"graph":{"nodes":[],"edges":[]}})"},
      },
      make_tiny_png(QColor("#3e9b78")), make_tiny_png(QColor("#ee9442")));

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
  check(w->animations_enabled(), "Animations default ON (U0 §2)");
  check(!w->safe_share(), "Safe Share defaults OFF");

  // 1. Loading -> Error(500) -> Recover(200) + pending deep link.
  screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?pin=sovereign_sanctum"));
  check(w->status_strip()->state() == StripState::Loading,
        "ScreenStatusStrip enters Loading state while fetching /lore/index");

  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Error; });
  check(w->status_strip()->state() == StripState::Error,
        "ScreenStatusStrip enters Error state on HTTP 500");
  check(w->status_strip()->text().contains("lore index is not servable"),
        "Error strip surfaces server 500 message");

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
  check(w->open_gaps_count() >= 2, "Open Gaps tab populates undecided regions & missing portraits");

  // 2. Causeway Island (3) click list.
  w->open_causeway_cluster_list();
  check(w->causeway_list_visible(), "Causeway Island (3) click list opens");
  const QStringList cw_titles = w->causeway_listed_titles();
  check(cw_titles.size() == 3 && cw_titles.contains("The Iron Conservatory") &&
            cw_titles.contains("The Quicksilver Gallery") && cw_titles.contains("The Annex"),
        "Causeway click list lists all 3 Causeway Island sites");

  // 3. Deep link #/atlas?who=thalassa (missing portrait -> '?' + stripped ** prose + Open source).
  screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
  check(w->selected_id() == "thalassa" && w->inspector_title() == "Thalassa",
        "Deep link #/atlas?who=thalassa selects Thalassa");
  check(w->hero_portrait_state() == PortraitState::Missing,
        "Thalassa missing portrait renders Missing '?' state");
  check(!w->inspector_description().contains("**") &&
            w->inspector_description().contains("Name: Thalassa"),
        "Inspector strips raw markdown ** markers for display without editing markdown");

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

  // 3b. U3 Side-panel portrait fetch via U1 route + Safe Share toggle (safe=0 -> safe=1).
  screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=charlotte"));
  wait_until(app, [&]() { return w->hero_portrait_has_image() && server.portrait_requests() >= 1; });
  check(w->hero_portrait_has_image() && server.portrait_requests() >= 1,
        "Charlotte side-panel header fetches portrait bytes from /lore/portrait/charlotte");
  check(w->hero_portrait_state() == PortraitState::NormalHigherTier,
        "Null-tier portrait displays normally when Safe Share is OFF");

  bool safe_signal_seen = false;
  QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::safe_share_changed,
                   [&](bool on) { safe_signal_seen = on; });
  w->set_safe_share(true);
  wait_until(app, [&]() { return server.safe_portrait_requests() >= 1; });
  check(safe_signal_seen && w->safe_share() && server.safe_portrait_requests() >= 1 &&
            w->hero_portrait_state() == PortraitState::SafeMasked,
        "Safe Share ON re-fetches portrait with safe=1 and switches state to SafeMasked");
  w->set_safe_share(false);

  // 4. U3 Animations OFF switch + Drawer collapse/expand & tabbed drawer.
  bool motion_signal_off = false;
  QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::animations_enabled_changed,
                   [&](bool on) { motion_signal_off = !on; });
  w->set_animations_enabled(false);
  check(motion_signal_off && !w->animations_enabled(), "Motion OFF switch disables animations");
  w->set_drawer_collapsed(true);
  check(w->drawer_collapsed() && w->last_drawer_anim_duration_ms() == 0,
        "Drawer collapse snaps at 0 ms when animations are OFF");
  w->set_drawer_collapsed(false);
  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
  check(w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::OpenGaps,
        "Drawer switches cleanly to Open Gaps tab");
  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Inspector);

  // 5. Ctrl+K commands & F1 shortcuts (incl. Motion & Safe Share).
  const auto cmds = screen.commands();
  bool found_sanctum_cmd = false;
  bool found_thalassa_cmd = false;
  bool found_mech_cmd = false;
  bool found_motion_cmd = false;
  bool found_safe_cmd = false;
  bool found_nudge_cmd = false;
  for (const auto& cmd : cmds) {
    if (cmd.id == "atlas.pin.sovereign_sanctum") found_sanctum_cmd = true;
    if (cmd.id == "atlas.who.thalassa") found_thalassa_cmd = true;
    if (cmd.id == "atlas.motion") found_motion_cmd = true;
    if (cmd.id == "atlas.safe_share") found_safe_cmd = true;
    if (cmd.id == "atlas.nudge") found_nudge_cmd = true;
    if (cmd.id == "atlas.filter.mechanics") {
      found_mech_cmd = true;
      cmd.invoke();
    }
  }
  check(found_sanctum_cmd && found_thalassa_cmd && found_mech_cmd && found_motion_cmd &&
            found_safe_cmd && found_nudge_cmd,
        "Ctrl+K exposes dynamic pins, characters, mechanics, motion, safe_share, and nudge");
  check(w->show_mechanics() && w->mechanics_section_visible(),
        "Ctrl+K mechanics toggle reveals GDD/Mechanics section");
  check(screen.shortcuts().size() >= 7, "F1 shortcuts list Atlas bindings");

  // 6. Pin-nudge workbench (#263) still works seamlessly inside the reworked drawer.
  w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
  w->set_nudge_mode(true);
  check(w->nudge_mode() && w->map_widget()->nudge_mode() && w->nudge_workbench() != nullptr &&
            w->plate_pyramid() != nullptr,
        "Nudge pins turns on the workbench and the map's nudge mode");
  w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
  check(!w->nudge_mode() && !w->map_widget()->nudge_mode(), "switching to Graph ends nudging");

  // 7. LayoutStore persistence (incl. Motion OFF & Safe Share) + on_layout_reset().
  w->set_undecided_only(true);
  w->set_safe_share(true);
  w->set_search_query("Sanctum");
  {
    rp::dashboard::atlas_shell::AtlasScreen screen2;
    auto* w2 = screen2.atlas_widget();
    check(w2->undecided_only() && w2->safe_share() && !w2->animations_enabled() &&
              w2->search_query() == "Sanctum" &&
              w2->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Graph,
          "LayoutStore restores Atlas view, undecided, safe_share, motion, and search");
    screen2.on_layout_reset();
    check(!w2->undecided_only() && !w2->show_mechanics() && !w2->safe_share() &&
              w2->animations_enabled() && !w2->drawer_collapsed() &&
              w2->search_query().isEmpty() &&
              w2->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map,
          "on_layout_reset restores clean Atlas defaults (Motion ON, GDD OFF, Safe Share OFF)");
  }

  // 7b. Saved Views (#295): save, LayoutStore reload, deep link #/atlas?view=<name>,
  //     Ctrl+K "Go to view:", rename, missing-pin/building notice, and delete.
  {
    w->clear_saved_views();
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
    w->set_animations_enabled(false);
    w->set_safe_share(true);
    w->set_undecided_only(true);
    w->set_show_mechanics(false);
    w->select_pin(QStringLiteral("iron_conservatory"), false);
    w->map_widget()->set_region_art_enabled(false);
    w->map_widget()->set_pin_portraits_enabled(false);
    w->map_widget()->set_buildings_enabled(true);
    w->map_widget()->set_view_state(rp::dashboard::atlas::MapView{3.2, -920.0, -210.0});

    QString save_err;
    check(w->save_current_view(QStringLiteral("Causeway Focus"), &save_err),
          "save_current_view saves current Map camera, layers, selection, and Safe Share");
    check(!w->save_current_view(QStringLiteral("graph"), &save_err),
          "save_current_view rejects reserved mode keyword 'graph'");

    const QString link = w->saved_view_deep_link(QStringLiteral("Causeway Focus"));
    check(link == QStringLiteral("#/atlas?view=Causeway%20Focus"),
          "saved_view_deep_link formats URL-encoded #/atlas?view=<name>");

    // Fresh AtlasScreen reloads saved views from LayoutStore automatically.
    {
      rp::dashboard::atlas_shell::AtlasScreen probe_screen;
      auto* pw = probe_screen.atlas_widget();
      check(pw->saved_views().size() == 1 && pw->saved_views()[0].name == "Causeway Focus",
            "Fresh AtlasScreen loads persisted Saved Views from LayoutStore");
    }

    // Scramble live state completely, then reopen via deep link #/atlas?view=Causeway%20Focus.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
    w->set_safe_share(false);
    w->set_undecided_only(false);
    w->map_widget()->set_region_art_enabled(true);
    w->map_widget()->set_pin_portraits_enabled(true);
    w->map_widget()->set_view_state(rp::dashboard::atlas::MapView{1.0, 0.0, 0.0});
    w->select_pin(QStringLiteral("sovereign_sanctum"), false);

    w->apply_navigation(rp::dashboard::parse_navigation_uri(link.toStdString()));
    check(w->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map,
          "Deep link #/atlas?view=<name> restores Map mode");
    check(std::fabs(w->map_widget()->view_state().zoom - 3.2) < 0.05,
          "Deep link restores saved map zoom");
    check(!w->map_widget()->region_art_enabled() && !w->map_widget()->pin_portraits_enabled() &&
              w->map_widget()->buildings_enabled(),
          "Deep link restores map layer toggles");
    check(w->safe_share() && w->undecided_only() && !w->show_mechanics(),
          "Deep link restores Safe Share and filter toggles");
    check(w->selected_id() == QStringLiteral("iron_conservatory"),
          "Deep link restores selected pin");
    check(!w->saved_view_notice_visible(), "Opening valid saved view displays no warning notice");

    // Ctrl+K exposes "Go to view: Causeway Focus" and invokes it cleanly.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
    bool invoked_saved_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.label == "Go to view: Causeway Focus") {
        cmd.invoke();
        invoked_saved_cmd = true;
        break;
      }
    }
    check(invoked_saved_cmd && w->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map,
          "Ctrl+K 'Go to view:' command restores saved view");

    // Rename view and verify updated deep link works while old name reports a notice.
    QString rename_err;
    check(w->rename_saved_view(QStringLiteral("Causeway Focus"),
                               QStringLiteral("Causeway Review"), &rename_err),
          "rename_saved_view renames persisted view");
    w->apply_navigation(rp::dashboard::parse_navigation_uri("#/atlas?view=Causeway%20Focus"));
    check(w->saved_view_notice_visible(),
          "Deep-linking removed/old view name shows non-blocking notice");
    w->apply_navigation(rp::dashboard::parse_navigation_uri("#/atlas?view=Causeway%20Review"));
    check(!w->saved_view_notice_visible() &&
              w->active_saved_view_name() == QStringLiteral("Causeway Review"),
          "Deep-linking renamed view opens cleanly and clears notice");

    // Stale view whose pin/building no longer exists still opens cleanly with a notice (#295).
    {
      auto views = w->saved_views();
      rp::dashboard::atlas_shell::SavedAtlasView stale;
      stale.name = "Stale Site";
      stale.mode = rp::dashboard::atlas_shell::AtlasViewMode::Map;
      stale.zoom = 2.6;
      stale.safe_share = true;
      stale.region_art_enabled = false;
      stale.selected_pin_id = "deleted_isle";
      stale.selected_building_region_id = "deleted_isle";
      stale.selected_building_id = "missing_tower";
      rp::dashboard::atlas_shell::upsert_saved_view(views, stale);
      auto settings = rp::dashboard::common::LayoutStore::make_settings();
      settings->setValue(
          QStringLiteral("atlas/saved_views/json"),
          QString::fromStdString(rp::dashboard::atlas_shell::serialize_saved_views_json(views)));
      settings->sync();
    }
    w->set_safe_share(false);
    w->map_widget()->set_region_art_enabled(true);
    w->apply_navigation(rp::dashboard::parse_navigation_uri("#/atlas?view=Stale%20Site"));
    check(w->safe_share() && !w->map_widget()->region_art_enabled() &&
              std::fabs(w->map_widget()->view_state().zoom - 2.6) < 0.05,
          "Saved view with deleted pin/building still restores camera, layers, and Safe Share");
    check(w->saved_view_notice_visible() &&
              w->last_saved_view_notice().contains(QStringLiteral("missing_tower")),
          "Saved view with deleted building shows clear non-blocking notice");

    // Delete both saved views.
    check(w->delete_saved_view(QStringLiteral("Causeway Review")) &&
              w->delete_saved_view(QStringLiteral("Stale Site")) && w->saved_views().empty(),
          "delete_saved_view removes views from LayoutStore");
    w->dismiss_saved_view_notice();
  }

  // 8. Empty state on third /lore/index response.
  w->reload();
  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Empty; });
  check(w->status_strip()->state() == StripState::Empty,
        "ScreenStatusStrip enters Empty state when /lore/index returns 0 entities");

  server.stop();

  // 9. Server-down transport error on closed port.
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
