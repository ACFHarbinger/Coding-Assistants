// Real-window verification & screenshot capture harness for Atlas Shell (#264).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_shell_demo --repo <repo_root> --capture-dir ~/RoguePlay-Data/screenshots/gemini-2

#include <QApplication>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QPixmap>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace {

// Faithful /lore/index v0 snapshot matching Kimi Cross's contract fixture so real-window
// screenshots work even when the control server is not running.
constexpr const char* kDemoIndexJson = R"json({
  "index_version": 0,
  "plate": {
    "asset_id": "world_map.plate.base_map_locked",
    "path": "game/art/concepts/world-map/base-map-locked.png",
    "size": [1672, 941],
    "sha256": "0d3271d37000668d2325ae4ede69a70fe5898e4fc5c719748157a398db2ae4be"
  },
  "regions": [
    {
      "id": "iron_conservatory",
      "title": "The Iron Conservatory",
      "aliases": ["Iron Conservatory"],
      "description": "Stage 1. Nocturnal duelling academy and velvet salon. Placed on the island on the causeway between the Europe-like and Asia-like continents (overseer, chat 2026-11-28); exact spots are a Rogue Play draft.",
      "world_uv": [0.598, 0.243],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {"id": "thalassa", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_1_brief.md (stage-1 boss of The Iron Conservatory)"},
        {"id": "rose", "role": "encounter", "confidence": "inferred", "source": "docs/design/bibles/lore_bible.md §4.2"},
        {"id": "cord_bound_bailiff", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/character_6_brief.md"}
      ]
    },
    {
      "id": "quicksilver_gallery",
      "title": "The Quicksilver Gallery",
      "aliases": ["Quicksilver Gallery"],
      "description": "Stage 2. High-society mirrored gallery and alchemy hall on the causeway island (overseer, chat 2026-11-28); exact spots are a Rogue Play draft.",
      "world_uv": [0.606, 0.258],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {"id": "aster", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_2_brief.md"},
        {"id": "circlet_guard", "role": "encounter", "confidence": "doc", "source": "docs/design/bibles/lore_bible.md §6.2a"}
      ]
    },
    {
      "id": "annex",
      "title": "The Annex",
      "aliases": ["Annex"],
      "description": "Squad home base; recruited examiners live here. Placed on the island on the causeway between the Europe-like and Asia-like continents (overseer, chat 2026-11-28); exact spots are a Rogue Play draft.",
      "world_uv": [0.627, 0.260],
      "placement_confidence": "overseer",
      "coord_confidence": "drafted",
      "source": "overseer (chat 2026-11-28), exact spot drafted",
      "characters": [
        {"id": "verity", "role": "residence", "confidence": "overseer", "source": "docs/design/bibles/lore_bible.md §2"},
        {"id": "aster", "role": "residence", "confidence": "overseer", "source": "docs/design/bibles/lore_bible.md §2"},
        {"id": "circlet_guard", "role": "residence", "confidence": "overseer", "source": "docs/design/bibles/lore_bible.md §2"}
      ]
    },
    {
      "id": "sovereign_sanctum",
      "title": "The Sovereign Sanctum",
      "aliases": ["Sanctum", "Sovereign Sanctum"],
      "description": "Stage 3. Position inferred: the eastern empire lies 'beyond' it, so placed west of the empire.",
      "world_uv": [0.664, 0.347],
      "placement_confidence": "inferred",
      "coord_confidence": "drafted",
      "source": "inferred (Rogue Play draft)",
      "characters": [
        {"id": "vaelen", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_3_brief.md"},
        {"id": "nyxara", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_3_brief.md"},
        {"id": "michiko", "role": "", "confidence": "doc", "source": "docs/design/bibles/lore_bible.md §6.4"}
      ]
    },
    {
      "id": "safe_harbour",
      "title": "Safe Harbour",
      "aliases": [],
      "description": "Coastal port town on the western continent.",
      "world_uv": [0.398, 0.312],
      "placement_confidence": "overseer",
      "coord_confidence": "overseer_reviewed",
      "source": "docs/design/bibles/lore_bible.md §2.1",
      "characters": [
        {"id": "charlotte", "role": "origin", "confidence": "doc", "source": "docs/design/bibles/lore_bible.md §2.1"}
      ]
    },
    {
      "id": "eastern_empire",
      "title": "The Eastern Empire",
      "aliases": ["Eastern Empire"],
      "description": "Imperial homeland beyond the Sovereign Sanctum.",
      "world_uv": [0.772, 0.365],
      "placement_confidence": "overseer",
      "coord_confidence": "overseer_reviewed",
      "source": "docs/design/bibles/lore_bible.md §2.1",
      "characters": [
        {"id": "tsubaki", "role": "origin", "confidence": "doc", "source": "docs/design/bibles/lore_bible.md §2.1"}
      ]
    },
    {
      "id": "southern_archipelago",
      "title": "Southern Archipelago",
      "aliases": [],
      "description": "Warm southern isles.",
      "world_uv": [0.542, 0.625],
      "placement_confidence": "overseer",
      "coord_confidence": "overseer_reviewed",
      "source": "docs/design/bibles/lore_bible.md §2.1",
      "characters": []
    }
  ],
  "characters": [
    {
      "id": "thalassa",
      "name": "Thalassa",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Grand Arbiter Thalassa", "Thalassa, the Iron Tide"],
      "brief": {"file": "docs/design/characters/boss_1_brief.md", "anchor": "#boss-1-design-brief--grand-arbiter-thalassa--draft", "quote": "Grand Arbiter Thalassa", "line": null},
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#61-grand-arbiter-thalassa-the-iron-tide--demo-boss", "quote": "**Name:** **Thalassa** (Greek, the sea)", "line": null},
      "links": [{"region_id": "iron_conservatory", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_1_brief.md"}]
    },
    {
      "id": "charlotte",
      "name": "Charlotte",
      "kind": "playable",
      "squad": 1,
      "confidence": "overseer",
      "aliases": ["Charlotte"],
      "brief": {"file": "docs/design/characters/character_1_brief.md", "anchor": "", "quote": "Charlotte", "line": null},
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#51-charlotte", "quote": "Charlotte", "line": null},
      "links": [{"region_id": "safe_harbour", "role": "origin", "confidence": "doc", "source": "docs/design/bibles/lore_bible.md §2.1"}]
    },
    {
      "id": "aster",
      "name": "Aster Kensington",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Aster Kensington, PhD"],
      "brief": {"file": "docs/design/characters/boss_2_brief.md", "anchor": "", "quote": "Aster Kensington, PhD", "line": null},
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#62-aster-kensington-phd--stage-2", "quote": "a doctor, mad scientist and engineer", "line": null},
      "links": [
        {"region_id": "quicksilver_gallery", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_2_brief.md"},
        {"region_id": "annex", "role": "residence", "confidence": "overseer", "source": "docs/design/bibles/lore_bible.md §2"}
      ]
    },
    {
      "id": "vaelen",
      "name": "Vaelen",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Vaelen, the Ivory Reliquary"],
      "brief": {"file": "docs/design/characters/boss_3_brief.md", "anchor": "", "quote": "The Twin Sovereigns, Vaelen and Nyxara", "line": null},
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#63-the-twin-sovereigns-vaelen-and-nyxara--stage-3", "quote": "Vaelen, the Ivory Reliquary", "line": null},
      "links": [{"region_id": "sovereign_sanctum", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_3_brief.md"}]
    },
    {
      "id": "nyxara",
      "name": "Nyxara",
      "kind": "boss",
      "squad": null,
      "confidence": "doc",
      "aliases": ["Nyxara"],
      "brief": {"file": "docs/design/characters/boss_3_brief.md", "anchor": "", "quote": "The Twin Sovereigns, Vaelen and Nyxara", "line": null},
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#63-the-twin-sovereigns-vaelen-and-nyxara--stage-3", "quote": "Nyxara", "line": null},
      "links": [{"region_id": "sovereign_sanctum", "role": "encounter", "confidence": "doc", "source": "docs/design/characters/boss_3_brief.md"}]
    },
    {
      "id": "michiko",
      "name": "Michiko",
      "kind": "elite",
      "squad": null,
      "confidence": "doc",
      "aliases": [],
      "brief": null,
      "lore": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#64-michiko", "quote": "Michiko", "line": null},
      "links": []
    }
  ],
  "factions": [
    {
      "id": "charlottes_squad",
      "name": "Charlotte's squad",
      "confidence": "inferred",
      "members": ["charlotte", "thalassa"],
      "source": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#41-charlottes-squad--inferred-grouping", "quote": "A military team including Charlotte and Thalassa", "line": null}
    }
  ],
  "graph": {
    "source_anchor": "#7-relationship-map",
    "nodes": [
      {"id": "charlotte", "display": "Charlotte", "mermaid_id": "Charlotte", "kind": "playable", "subgraph": "playable", "line": null},
      {"id": "thalassa", "display": "Thalassa", "mermaid_id": "Thalassa", "kind": "boss", "subgraph": "bosses", "line": null},
      {"id": "aster", "display": "Aster Kensington", "mermaid_id": "Aster", "kind": "boss", "subgraph": "bosses", "line": null},
      {"id": "vaelen", "display": "Vaelen", "mermaid_id": "Vaelen", "kind": "boss", "subgraph": "bosses", "line": null},
      {"id": "nyxara", "display": "Nyxara", "mermaid_id": "Nyxara", "kind": "boss", "subgraph": "bosses", "line": null}
    ],
    "edges": [
      {"id": "e01", "key": "k01", "from": "thalassa", "to": "charlotte", "label": "mentor, then adversary", "style": "solid", "source": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#7-relationship-map", "quote": "Thalassa -->|mentor| Charlotte", "line": null}},
      {"id": "e02", "key": "k02", "from": "charlotte", "to": "thalassa", "label": "guilt over the leaving", "style": "solid", "source": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#7-relationship-map", "quote": "Charlotte -->|guilt over the leaving| Thalassa", "line": null}},
      {"id": "e03", "key": "k03", "from": "thalassa", "to": "aster", "label": "fellow Conservatory examiner", "style": "dashed", "source": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#7-relationship-map", "quote": "Thalassa -.->|fellow examiner| Aster", "line": null}},
      {"id": "e04", "key": "k04", "from": "vaelen", "to": "nyxara", "label": "Twin Sovereigns", "style": "bidirectional", "source": {"file": "docs/design/bibles/lore_bible.md", "anchor": "#7-relationship-map", "quote": "Vaelen <-->|Twin Sovereigns| Nyxara", "line": null}}
    ],
    "subgraphs": []
  }
})json";

const char* kVelvetStylesheet = R"(
  QWidget { background: #140d0a; color: #f0e2d0; }
  QLineEdit, QListWidget, QTableWidget, QPlainTextEdit, QScrollArea {
    background: #221711; border: 1px solid #463022; padding: 4px; border-radius: 3px;
  }
  QHeaderView::section {
    background: #2b1d16; color: #f0e2d0; border: 1px solid #463022; padding: 4px 6px; font-weight: bold;
  }
  QGroupBox {
    border: 1px solid #463022; border-radius: 6px; margin-top: 10px; padding-top: 12px; font-weight: bold;
  }
  QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
  QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; border-radius: 4px; font-weight: bold; }
  QPushButton:hover { background: #e06a5c; }
  QPushButton:checked { background: #f6d37b; color: #180f0a; }
)";

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(kVelvetStylesheet);

  std::filesystem::path repo_root = std::filesystem::current_path();
  QString capture_dir;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--repo") repo_root = argv[++i];
    if (arg == "--capture-dir") capture_dir = QString::fromLocal8Bit(argv[++i]);
  }

  // Isolate QSettings during demo capture so user layout isn't modified.
  const auto demo_ini = std::filesystem::temp_directory_path() / "rp_atlas_shell_demo_layout.ini";
  rp::dashboard::common::LayoutStore::set_backing_file(QString::fromStdString(demo_ini.string()));
  rp::dashboard::common::LayoutStore::clear_all();

  rp::dashboard::atlas_shell::AtlasScreen screen;
  rp::dashboard::ScreenContext ctx;
  ctx.repo_root = repo_root.string();
  screen.attach(ctx);

  auto* w = screen.atlas_widget();
  w->setWindowTitle("Rogue Play Dashboard — Lore Atlas (#264)");
  w->resize(1380, 840);
  w->load_index_json(kDemoIndexJson);
  w->show();

  if (capture_dir.isEmpty()) {
    return app.exec();
  }

  QDir().mkpath(capture_dir);
  auto grab = [&](const QString& filename) {
    app.processEvents();
    app.processEvents();
    const QPixmap pm = w->grab();
    const QString out = QDir(capture_dir).filePath(filename);
    pm.save(out, "PNG");
    std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
              << ")\n";
  };

  QTimer::singleShot(350, [&]() {
    std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";

    // 1. Overview with base-map-locked.png + Causeway Island (3) cluster.
    w->fit_map();
    grab("264_01_atlas_map_overview.png");

    // 2. Causeway Island (3) click list + The Annex selected.
    w->open_causeway_cluster_list();
    w->select_pin("annex", true);
    grab("264_02_causeway_click_list.png");

    // 3. #/atlas?pin=sovereign_sanctum showing inferred confidence + untyped Michiko link ("?").
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?pin=sovereign_sanctum"));
    grab("264_03_sanctum_inferred_panel.png");

    // 4. #/atlas?who=thalassa with GDD/Mechanics toggled ON.
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
    w->set_show_mechanics(true);
    grab("264_04_character_who_thalassa.png");

    // 5. Relationship Graph view.
    w->set_show_mechanics(false);
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
    grab("264_05_relationship_graph.png");

    // 6. Server-down error banner with Retry on ScreenStatusStrip.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
    w->simulate_fetch_error(500, "lore index is not servable");
    grab("264_06_status_error_banner.png");

    app.quit();
  });

  return app.exec();
}
