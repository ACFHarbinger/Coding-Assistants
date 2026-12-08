#include <QAction>
#include <QApplication>
#include <QBuffer>
#include <QClipboard>
#include <QDialog>
#include <QImage>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QShortcut>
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
#include "dashboard/screens/atlas/graph/atlas_graph_widget.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_commit_diff_dialog.hpp"
#include "dashboard/screens/atlas/shell/atlas_completeness_card.hpp"
#include "dashboard/screens/atlas/shell/atlas_connection_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_decisions_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_docs_health_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_mentions_section.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_retired_names_panel.hpp"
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
      ],
      "buildings": [
        {
          "id": "academy_courtyard",
          "title": "Academy Courtyard",
          "kind": "courtyard",
          "world_uv": [0.594, 0.241],
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "docs/design/characters/boss_1_brief.md (academy courtyard)"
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
  "retired_names": [
    {
      "name": "Starlit Weaver-Duelist",
      "former_of": "charlotte",
      "source": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#1-canon-rules",
        "line": null,
        "quote": "Charlotte's \"Starlit Weaver-Duelist\""
      }
    },
    {
      "name": "Lady Séraphine",
      "former_of": "thalassa",
      "source": {
        "file": "docs/design/bibles/lore_bible.md",
        "anchor": "#1-canon-rules",
        "line": null,
        "quote": "Boss 2's Lady Séraphine / Quicksilver Mirror"
      }
    }
  ],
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

constexpr const char* kEntityChangesJson = R"json({
  "head": "ef02c0640123456789abcdef0123456789abcdef",
  "entities": [
    {
      "id": "charlotte",
      "kind": "character",
      "source_file": "docs/design/characters/character_1_brief.md",
      "last_commit": {
        "sha": "111122223333444455556666777788889999aaaa",
        "date": "2026-11-28T16:43:37+00:00",
        "author": "Gemini Cross B",
        "subject": "docs(lore): refine Charlotte brief"
      }
    },
    {
      "id": "sovereign_sanctum",
      "kind": "region",
      "source_file": "game/data/world_map/world_map.json",
      "last_commit": {
        "sha": "aaaa1111bbbb2222cccc3333dddd4444eeee5555",
        "date": "2026-11-20T10:12:00+00:00",
        "author": "Overseer Cross",
        "subject": "feat(map): review Sovereign Sanctum pin"
      }
    },
    {
      "id": "academy_courtyard",
      "kind": "building",
      "source_file": "game/data/world_map/world_map.json",
      "last_commit": {
        "sha": "aaaa1111bbbb2222cccc3333dddd4444eeee5555",
        "date": "2026-11-20T10:12:00+00:00",
        "author": "Overseer Cross",
        "subject": "feat(map): add Academy Courtyard building"
      }
    },
    {
      "id": "thalassa",
      "kind": "character",
      "source_file": "docs/design/characters/boss_1_brief.md",
      "last_commit": null
    }
  ]
})json";

constexpr const char* kRecentChangesJson = R"json({
  "since": "HEAD~20",
  "head": "ef02c0640123456789abcdef0123456789abcdef",
  "changes": [
    {
      "commit": "111122223333444455556666777788889999aaaa",
      "date": "2026-11-28T16:43:37+00:00",
      "author": "Gemini Cross B",
      "subject": "docs(lore): refine Charlotte brief",
      "files": ["docs/design/characters/character_1_brief.md"],
      "entities": [{"id": "charlotte", "kind": "character"}]
    },
    {
      "commit": "aaaa1111bbbb2222cccc3333dddd4444eeee5555",
      "date": "2026-11-20T10:12:00+00:00",
      "author": "Overseer Cross",
      "subject": "feat(map): add Academy Courtyard building",
      "files": ["game/data/world_map/world_map.json"],
      "entities": [
        {"id": "academy_courtyard", "kind": "building"},
        {"id": "sovereign_sanctum", "kind": "region"}
      ]
    }
  ]
})json";

constexpr const char* kConcordanceJson = R"json({
  "entities": [
    {
      "id": "charlotte",
      "name": "Charlotte",
      "group": "characters",
      "aliases": ["Charlotte"],
      "occurrences": [
        {
          "file": "docs/design/characters/character_1_brief.md",
          "anchor": "#charlotte",
          "line": 2,
          "context": "Charlotte is the squad leader of Squad 1.",
          "text": "Charlotte"
        },
        {
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#51-charlotte",
          "line": 2,
          "context": "Charlotte leads the squad into The Iron Conservatory.",
          "text": "Charlotte"
        }
      ]
    },
    {
      "id": "academy_courtyard",
      "name": "Academy Courtyard",
      "group": "buildings",
      "aliases": ["academy courtyard"],
      "occurrences": [
        {
          "file": "docs/design/characters/boss_1_brief.md",
          "anchor": "#courtyard",
          "line": 2,
          "context": "The academy courtyard sits inside the Conservatory.",
          "text": "academy courtyard"
        }
      ]
    },
    {
      "id": "iron_conservatory",
      "name": "The Iron Conservatory",
      "group": "regions",
      "aliases": ["Iron Conservatory"],
      "occurrences": [
        {
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#iron-conservatory",
          "line": 1,
          "context": "The Iron Conservatory stands on the causeway island.",
          "text": "Iron Conservatory"
        }
      ]
    },
    {
      "id": "thalassa",
      "name": "Thalassa",
      "group": "characters",
      "aliases": ["Thalassa"],
      "occurrences": []
    }
  ],
  "findings": [
    {
      "kind": "near_miss",
      "file": "docs/design/bibles/lore_bible.md",
      "anchor": "#51-charlotte",
      "line": 2,
      "context": "Possible misspelling Charlote noted in draft.",
      "text": "Charlote",
      "entity_ids": ["charlotte"]
    }
  ]
})json";

constexpr const char* kOpenQuestionsJson = R"json({
  "head": "fc45aa12",
  "files_scanned": 2,
  "lint_ok": true,
  "lint_error": null,
  "counts": {
    "questions": 3,
    "groups": 2,
    "aged": 3,
    "markers": {"todo-overseer": 2, "open": 1, "hypothesis": 0, "question-mark": 0, "lint-gap": 0},
    "lint_gaps": 0
  },
  "groups": [
    {
      "id": "charlotte",
      "label": "Charlotte",
      "oldest": "2026-11-07T10:00:53Z",
      "questions": [
        {
          "file": "docs/design/bibles/lore_bible.md",
          "line": 4,
          "anchor": "#charlotte",
          "quote": "TODO(overseer) — Charlotte origin region still open.",
          "markers": ["todo-overseer"],
          "source": "doc",
          "age": {"commit": "bff57685", "date": "2026-11-07T10:00:53Z", "subject": "add brief"}
        },
        {
          "file": "docs/design/bibles/lore_bible.md",
          "line": 3,
          "anchor": "#charlotte",
          "quote": "Still open for review.",
          "markers": ["open"],
          "source": "doc",
          "age": {"commit": "cb1edc88", "date": "2026-11-25T10:00:00Z", "subject": "recheck"}
        }
      ]
    },
    {
      "id": "sovereign_sanctum",
      "label": "The Sovereign Sanctum",
      "oldest": "2026-11-28T05:11:39Z",
      "questions": [
        {
          "file": "docs/design/characters/boss_1_brief.md",
          "line": 2,
          "anchor": "sovereign_sanctum",
          "quote": "TODO(overseer): confirm Sovereign Sanctum placement.",
          "markers": ["todo-overseer"],
          "source": "json",
          "age": {"commit": "84705441", "date": "2026-11-28T05:11:39Z", "subject": "draft pins"}
        }
      ]
    }
  ]
})json";

constexpr const char* kDocsLinksJson = R"json({
  "counts": {
    "documents": 12,
    "local_links": 40,
    "fragments": 12,
    "art_citations": 2,
    "missing-anchor": 2,
    "missing-file": 2,
    "broken": 4,
    "new": 1,
    "baseline": 3
  },
  "findings": [
    {
      "source": "docs/design/bibles/lore_bible.md",
      "line": 2,
      "kind": "missing-anchor",
      "target": "#broken-charlotte-anchor",
      "baseline": false
    },
    {
      "source": "docs/planning/research/sample.md",
      "line": 14,
      "kind": "missing-file",
      "target": "MISSING.md",
      "baseline": true
    },
    {
      "source": "docs/archive/old_notes.md",
      "line": 9,
      "kind": "missing-file",
      "target": "gone.md",
      "baseline": true
    },
    {
      "source": "docs/TROUBLESHOOTING.md",
      "line": 5,
      "kind": "missing-anchor",
      "target": "#ignored-root-doc",
      "baseline": true
    }
  ]
})json";

// Loopback mock server serving /lore/index, /lore/portrait/<id>, /lore/changes, /lore/concordance, /lore/open-questions, and /lore/docs-links.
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
  int concordance_requests() const { return concordance_requests_.load(); }
  void set_fail_concordance(bool fail) { fail_concordance_.store(fail); }
  void set_fail_docs_links(bool fail) { fail_docs_links_.store(fail); }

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
        } else if (req.find("GET /lore/changes/111122223333444455556666777788889999aaaa/diff") !=
                   std::string::npos) {
          code = 200;
          body = R"json({
            "commit": "111122223333444455556666777788889999aaaa",
            "date": "2026-11-28T16:43:37+00:00",
            "author": "Gemini Cross B",
            "subject": "docs(lore): refine Charlotte brief",
            "truncated": false,
            "files": [
              {
                "path": "docs/design/bibles/lore_bible.md",
                "added": 1,
                "removed": 1,
                "truncated": false,
                "hunks": [
                  {
                    "header": "@@ -1,4 +1,4 @@ # Lore Bible",
                    "old_start": 1,
                    "old_count": 4,
                    "new_start": 1,
                    "new_count": 4,
                    "lines": [
                      {"op": "context", "old_line": 1, "new_line": 1, "text": "# Lore Bible"},
                      {"op": "remove", "old_line": 2, "new_line": null, "text": "Old draft sentence."},
                      {"op": "add", "old_line": null, "new_line": 2, "text": "**Charlotte** leads Squad 1."}
                    ]
                  }
                ]
              }
            ]
          })json";
        } else if (req.find("GET /lore/changes/deadbeef00000000000000000000000000000001/diff") !=
                   std::string::npos) {
          code = 200;
          body = R"({"commit":"deadbeef00000000000000000000000000000001","truncated":false,"files":[]})";
        } else if (req.find("GET /lore/changes/404040404040/diff") != std::string::npos) {
          code = 404;
          body = R"({"error":"commit not found"})";
        } else if (req.find("GET /lore/changes?since=nonexistent_rev") != std::string::npos) {
          code = 400;
          body = R"({"error":"lore changes not servable: bad revision 'nonexistent_rev..HEAD'"})";
        } else if (req.find("GET /lore/changes?since=HEAD~200") != std::string::npos) {
          // Simulate a short repo where HEAD~200 fails and AtlasChangesPanel steps down to HEAD~50.
          code = 400;
          body = R"({"error":"lore changes not servable: bad revision 'HEAD~200..HEAD'"})";
        } else if (req.find("GET /lore/changes?since=HEAD~1") != std::string::npos) {
          code = 200;
          body = R"({"since":"HEAD~1","head":"ef02c0640123456789abcdef0123456789abcdef","changes":[]})";
        } else if (req.find("GET /lore/changes?since=") != std::string::npos) {
          code = 200;
          body = kRecentChangesJson;
        } else if (req.find("GET /lore/decisions") != std::string::npos) {
          code = 200;
          body = R"json({
            "count": 4,
            "decisions": [
              {
                "date": "2026-11-16",
                "text": "Earlier Charlotte uniform note.",
                "quote": "Earlier Charlotte uniform note (overseer, 2026-11-16).",
                "file": "docs/design/bibles/lore_bible.md",
                "anchor": "#charlotte",
                "line": 2,
                "entity_ids": ["charlotte"]
              },
              {
                "date": "2026-11-28",
                "text": "Charlotte leads Squad 1; this replaces the earlier uniform note.",
                "quote": "Charlotte leads Squad 1 (overseer, 2026-11-28; replaces earlier).",
                "file": "docs/design/bibles/lore_bible.md",
                "anchor": "#charlotte",
                "line": 4,
                "entity_ids": ["charlotte", "iron_conservatory"],
                "supersedes": ["docs/design/bibles/lore_bible.md:2"]
              },
              {
                "date": "2026-11-24",
                "text": "Thalassa rules the Iron Conservatory exam floor.",
                "quote": "Thalassa rules the Iron Conservatory exam floor (overseer, 2026-11-24).",
                "file": "docs/design/bibles/lore_bible.md",
                "anchor": "#61-grand-arbiter-thalassa",
                "line": 3,
                "entity_ids": ["thalassa", "iron_conservatory"]
              },
              {
                "date": null,
                "text": "Retired fiction: old names stay retired.",
                "quote": "5. Retired fiction: old names stay retired.",
                "file": "docs/design/bibles/lore_bible.md",
                "anchor": "#1-canon-rules",
                "line": 1,
                "entity_ids": ["charlotte"]
              }
            ]
          })json";
        } else if (req.find("GET /lore/open-questions?format=json") != std::string::npos) {
          code = 200;
          body = kOpenQuestionsJson;
        } else if (req.find("GET /lore/open-questions") != std::string::npos) {
          code = 200;
          content_type = "text/markdown; charset=utf-8";
          body = "# Lore open questions\n";
        } else if (req.find("GET /lore/changes ") != std::string::npos) {
          code = 200;
          body = kEntityChangesJson;
        } else if (req.find("GET /lore/concordance") != std::string::npos) {
          ++concordance_requests_;
          if (fail_concordance_.load()) {
            code = 500;
            body = R"({"error":"lore concordance is not servable: simulated failure"})";
          } else {
            code = 200;
            body = kConcordanceJson;
          }
        } else if (req.find("GET /lore/docs-links") != std::string::npos) {
          if (fail_docs_links_.load()) {
            code = 500;
            body = R"({"error":"docs links report unavailable"})";
          } else {
            code = 200;
            body = kDocsLinksJson;
          }
        } else if (idx_pos < index_responses_.size()) {
          code = index_responses_[idx_pos].first;
          body = index_responses_[idx_pos].second;
          ++idx_pos;
        } else {
          code = 200;
          body = R"({"index_version":0,"regions":[],"characters":[],"factions":[],"graph":{"nodes":[],"edges":[]}})";
        }

        const std::string status_text =
            (code == 200) ? "OK" : ((code == 400) ? "Bad Request" : "Internal Server Error");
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
  std::atomic<int> concordance_requests_{0};
  std::atomic<bool> fail_concordance_{false};
  std::atomic<bool> fail_docs_links_{false};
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

  // 4b. #296 Lore change feed: Inspector "Last changed" (character, region, building, null->?)
  //     + "Recent changes" drawer tab (rev, ISO date fallback, copy SHA, chip jump, empty, error).
  wait_until(app, [&]() { return !w->inspector_last_changed_sha().isEmpty(); });
  check(w->inspector_last_changed_sha() == "111122223333444455556666777788889999aaaa" &&
            w->inspector_last_changed_summary().contains("2026-11-28") &&
            w->inspector_last_changed_summary().contains("Gemini Cross B") &&
            w->inspector_last_changed_summary().contains("refine Charlotte brief"),
        "Character inspector shows Last changed date, author, subject, and full commit SHA");

  w->select_pin("sovereign_sanctum", false);
  check(w->inspector_last_changed_sha() == "aaaa1111bbbb2222cccc3333dddd4444eeee5555" &&
            w->inspector_last_changed_summary().contains("Overseer Cross"),
        "Region inspector shows Last changed commit metadata");

  check(w->select_building("iron_conservatory", "academy_courtyard", false),
        "select_building selects building inside parent region");
  check(w->selection_kind() == rp::dashboard::atlas_shell::SelectionKind::Building &&
            w->inspector_title() == "Academy Courtyard" &&
            w->inspector_last_changed_sha() == "aaaa1111bbbb2222cccc3333dddd4444eeee5555" &&
            w->inspector_last_changed_summary().contains("Academy Courtyard"),
        "Building inspector shows building title and Last changed provenance");

  w->select_character("thalassa", false);
  check(w->inspector_last_changed_sha().isEmpty() &&
            w->inspector_last_changed_summary().contains("?"),
        "Entity with null last_commit renders '?' cleanly (Rule 5)");

  // Switch to Recent Changes tab: auto-loads /lore/changes?since=HEAD~20.
  auto* cp = w->changes_panel();
  check(cp != nullptr, "AtlasWidget exposes AtlasChangesPanel");
  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
  wait_until(app, [&]() { return cp->displayed_commit_count() == 2; });
  check(cp->displayed_commit_count() == 2 &&
            cp->status_strip()->state() == StripState::Hidden,
        "Recent changes tab loads 2 commits from /lore/changes?since=HEAD~20");

  // Click a short SHA pill inside Recent changes -> copies full 40-char SHA + emits signal.
  QString copied_sha;
  QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::commit_hash_copied,
                   [&](const QString& sha) { copied_sha = sha; });
  bool clicked_sha_btn = false;
  for (auto* btn : cp->findChildren<QPushButton*>()) {
    if (btn->text() == "11112222") {
      btn->click();
      clicked_sha_btn = true;
      break;
    }
  }
  check(clicked_sha_btn && copied_sha == "111122223333444455556666777788889999aaaa" &&
            w->last_copied_commit_sha() == copied_sha,
        "Clicking commit hash pill copies full 40-char SHA and emits commit_hash_copied");

  // Click affected-entity chip ("Academy Courtyard") -> jumps to that building in Inspector!
  bool clicked_entity_chip = false;
  for (auto* btn : cp->findChildren<QPushButton*>()) {
    if (btn->text() == "Academy Courtyard") {
      btn->click();
      clicked_entity_chip = true;
      break;
    }
  }
  check(clicked_entity_chip &&
            w->selection_kind() == rp::dashboard::atlas_shell::SelectionKind::Building &&
            w->selected_id() == "academy_courtyard" &&
            w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::Inspector,
        "Clicking affected building chip in Recent changes jumps straight to Building Inspector");

  // ISO date filter ("2026-11-27"): HEAD~200 returns 400, panel falls back to HEAD~50 and filters to 1 commit.
  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
  cp->set_since_input("2026-11-27", true);
  wait_until(app, [&]() {
    return cp->status_strip()->state() == StripState::Hidden && cp->displayed_commit_count() == 1;
  });
  check(cp->displayed_commit_count() == 1 &&
            cp->displayed_changes()[0].commit == "111122223333444455556666777788889999aaaa",
        "ISO date filter falls back from HEAD~200 to HEAD~50 on 400 and filters commits by date");

  // Empty state on HEAD~1.
  cp->set_since_input("HEAD~1", true);
  wait_until(app, [&]() { return cp->status_strip()->state() == StripState::Empty; });
  check(cp->status_strip()->state() == StripState::Empty && cp->displayed_commit_count() == 0,
        "Recent changes panel enters Empty state when 0 lore commits match");

  // Error state on invalid revision (HTTP 400).
  cp->set_since_input("nonexistent_rev", true);
  wait_until(app, [&]() { return cp->status_strip()->state() == StripState::Error; });
  check(cp->status_strip()->state() == StripState::Error &&
            cp->status_strip()->text().contains("bad revision"),
        "Recent changes panel surfaces HTTP 400 bad-revision error in ScreenStatusStrip");

  // Restore clean default since filter before Ctrl+K / LayoutStore checks.
  cp->set_since_input("HEAD~20", true);
  wait_until(app, [&]() { return cp->displayed_commit_count() == 2; });
  w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Inspector);

  // 5. Ctrl+K commands & F1 shortcuts (incl. Motion & Safe Share).
  const auto cmds = screen.commands();
  bool found_sanctum_cmd = false;
  bool found_thalassa_cmd = false;
  bool found_mech_cmd = false;
  bool found_motion_cmd = false;
  bool found_safe_cmd = false;
  bool found_nudge_cmd = false;
  bool found_changes_cmd = false;
  for (const auto& cmd : cmds) {
    if (cmd.id == "atlas.pin.sovereign_sanctum") found_sanctum_cmd = true;
    if (cmd.id == "atlas.who.thalassa") found_thalassa_cmd = true;
    if (cmd.id == "atlas.motion") found_motion_cmd = true;
    if (cmd.id == "atlas.safe_share") found_safe_cmd = true;
    if (cmd.id == "atlas.nudge") found_nudge_cmd = true;
    if (cmd.id == "atlas.drawer.changes") found_changes_cmd = true;
    if (cmd.id == "atlas.filter.mechanics") {
      found_mech_cmd = true;
      cmd.invoke();
    }
  }
  check(found_sanctum_cmd && found_thalassa_cmd && found_mech_cmd && found_motion_cmd &&
            found_safe_cmd && found_nudge_cmd && found_changes_cmd,
        "Ctrl+K exposes dynamic pins, characters, mechanics, motion, safe_share, nudge, and changes");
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

  // 7c. Concordance "Mentions (N)" section (#301): fetch-once cache, file grouping, Open Source,
  //     near-miss warning row ("possible misspelling"), empty state, and error + Retry recovery.
  {
    auto* ms = w->mentions_section();
    check(ms != nullptr, "AtlasWidget exposes collapsible Mentions section");
    wait_until(app, [&]() { return w->concordance_loaded(); });
    check(w->concordance_loaded(), "/lore/concordance fetched and cached on reload()");
    const int reqs_before = server.concordance_requests();

    // Select Charlotte -> 2 mentions across 2 files + 1 near-miss warning ("possible misspelling").
    w->select_character(QStringLiteral("charlotte"), false);
    check(ms->occurrence_count() == 2 && ms->file_group_count() == 2 && ms->near_miss_count() == 1,
          "Charlotte Mentions counts 2 occurrences across 2 files and 1 near-miss warning");
    check(!ms->is_expanded() && ms->header_text().contains("Mentions (2)") &&
              ms->header_text().contains("1 warning"),
          "Mentions starts collapsed with occurrence + warning count in header");

    ms->set_expanded(true);
    check(ms->is_expanded() && ms->status_strip()->state() == StripState::Hidden,
          "Expanded Mentions clears status strip when occurrences exist");
    bool saw_misspelling_badge = false;
    for (auto* lbl : ms->findChildren<QLabel*>()) {
      if (lbl->text() == QStringLiteral("possible misspelling")) {
        saw_misspelling_badge = true;
        break;
      }
    }
    check(saw_misspelling_badge,
          "Near-miss finding renders report-only 'possible misspelling' warning badge");

    // Click an Open Source button inside Mentions -> opens read-only preview at exact line.
    bool clicked_open = false;
    for (auto* btn : ms->findChildren<QPushButton*>()) {
      if (btn->text() == QStringLiteral("Open Source")) {
        btn->click();
        clicked_open = true;
        break;
      }
    }
    check(clicked_open && !w->last_opened_source_file().isEmpty() && w->last_opened_source_line() > 0,
          "Clicking Open Source on a Mentions row opens read-only source preview at exact line");
    if (w->active_source_dialog()) w->active_source_dialog()->close();

    // Switch to building ("academy_courtyard") -> 1 mention across 1 file, ZERO extra HTTP fetches!
    w->select_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_courtyard"),
                       false);
    check(ms->occurrence_count() == 1 && ms->file_group_count() == 1 && ms->near_miss_count() == 0,
          "Building Inspector shows grouped Mentions for academy_courtyard");

    // Switch to entity with 0 mentions ("thalassa") -> Empty state via shared ScreenStatusStrip.
    w->select_character(QStringLiteral("thalassa"), false);
    check(ms->occurrence_count() == 0 && ms->status_strip()->state() == StripState::Empty,
          "Entity with 0 mentions displays Empty state in Mentions ScreenStatusStrip");

    // Confirm client-side cache: switching across Charlotte, building, and Thalassa sent 0 extra requests!
    check(server.concordance_requests() == reqs_before,
          "/lore/concordance is cached client-side across entity switches");

    // Error + Retry recovery via shared ScreenStatusStrip.
    server.set_fail_concordance(true);
    w->refresh_concordance();
    wait_until(app, [&]() { return ms->status_strip()->state() == StripState::Error; });
    check(ms->status_strip()->state() == StripState::Error &&
              ms->status_strip()->text().contains("HTTP 500"),
          "Mentions ScreenStatusStrip surfaces HTTP 500 error on /lore/concordance failure");

    server.set_fail_concordance(false);
    emit ms->status_strip()->retry_clicked();
    wait_until(app, [&]() { return w->concordance_loaded(); });
    w->select_character(QStringLiteral("charlotte"), false);
    check(w->concordance_loaded() && ms->occurrence_count() == 2 &&
              ms->status_strip()->state() == StripState::Hidden,
          "Mentions Retry button recovers cleanly from error state");
    ms->set_expanded(false);
  }

  // 7d. Open Questions in Gaps tab & Inspector (#302): grouped oldest-first, age formatting,
  //     Inspector summary link -> Gaps focus, row click -> entity select, Open Source, and error.
  {
    w->set_search_query({});
    auto* oqp = w->open_questions_panel();
    check(oqp != nullptr, "AtlasWidget exposes AtlasOpenQuestionsPanel in Gaps tab");
    oqp->set_reference_date_override(QStringLiteral("2026-11-29"));
    wait_until(app, [&]() { return w->open_questions_total_count() == 3; });
    check(w->open_questions_total_count() == 3 && oqp->visible_group_count() == 2 &&
              oqp->status_strip()->state() == StripState::Hidden,
          "Open questions sub-list loads 3 questions across 2 groups from /lore/open-questions");
    check(w->open_gaps_count() >= 2,
          "Existing lint gaps in the Gaps tab remain intact alongside Open questions");

    // Inspector shows "Open questions: 2 (oldest 22 days)" for Charlotte and links into Gaps.
    w->select_character(QStringLiteral("charlotte"), false);
    check(w->inspector_open_questions_summary().contains(
              QStringLiteral("Open questions: 2 (oldest 22 days)")),
          "Charlotte Inspector displays exact Open questions count and oldest age");

    w->open_entity_open_questions(QStringLiteral("charlotte"));
    check(w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::OpenGaps &&
              oqp->focused_group_id() == QStringLiteral("charlotte") &&
              oqp->visible_group_count() == 1 && oqp->visible_question_row_count() == 2,
          "Inspector open-questions link switches to Gaps tab focused on Charlotte's group");

    // Clicking a question row for sovereign_sanctum selects it on map/graph while staying on Gaps.
    oqp->clear_entity_focus();
    check(oqp->visible_group_count() == 2, "Show all restores all open-question groups");
    emit oqp->question_row_clicked(QStringLiteral("sovereign_sanctum"),
                                   QStringLiteral("The Sovereign Sanctum"),
                                   QStringLiteral("sovereign_sanctum"));
    check(w->selection_kind() == rp::dashboard::atlas_shell::SelectionKind::Region &&
              w->selected_id() == QStringLiteral("sovereign_sanctum") &&
              w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::OpenGaps,
          "Clicking an open-question row selects the entity on map/graph without leaving Gaps");

    // Clicking Open Source on a question row opens read-only preview at the exact line.
    bool clicked_oq_open = false;
    for (auto* btn : oqp->findChildren<QPushButton*>()) {
      if (btn->text() == QStringLiteral("Open Source")) {
        btn->click();
        clicked_oq_open = true;
        break;
      }
    }
    check(clicked_oq_open && w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md") &&
              w->last_opened_source_line() == 4 && w->active_source_dialog() != nullptr,
          "Open Source on an open-question row opens read-only preview at the exact file:line");
    if (w->active_source_dialog()) w->active_source_dialog()->close();
  }

  // 7e. "Changed since…" map highlight + single-commit selection from Changes tab (#303).
  {
    auto* mw = w->map_widget();
    check(mw != nullptr, "map_widget present for #303 checks");
    if (mw) {
      w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
      w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
      check(cp->displayed_commit_count() == 2, "Changes panel has 2 commits loaded");

      // Turning on Layers "Changed since…" maps all commits in the Changes tab feed.
      mw->set_changed_since_enabled(true);
      check(mw->changed_since_enabled(), "Changed since layer toggles ON");
      check(!mw->change_highlights().empty(), "Map change highlights populated from Changes tab");
      const size_t full_pins = mw->change_highlights().pins.size();
      const size_t full_bldgs = mw->change_highlights().buildings.size();
      check(full_pins >= 1 || full_bldgs >= 1,
            "At least one pin or building highlighted across Changes window");

      // Selecting the second commit in Changes tab restricts map highlight to ONLY that commit.
      const QString second_sha = QString::fromStdString(cp->displayed_changes()[1].commit);
      mw->set_changed_since_enabled(false);
      cp->set_selected_commit_sha(second_sha);
      check(mw->changed_since_enabled(),
            "Selecting a commit in Changes tab automatically enables map highlight");
      check(mw->change_highlights().has_selected_commit() &&
                QString::fromStdString(mw->change_highlights().selected_commit_sha) == second_sha,
            "Map highlights restricted to selected commit SHA");

      // Clearing the commit filter restores the full Changes-tab window.
      cp->clear_selected_commit();
      check(!mw->change_highlights().has_selected_commit() &&
                mw->change_highlights().pins.size() == full_pins &&
                mw->change_highlights().buildings.size() == full_bldgs,
            "Clearing commit filter restores full Changes-tab ref highlights");

      // Ctrl+K command toggles map Changed Since highlight.
      bool found_changed_cmd = false;
      for (const auto& cmd : screen.commands()) {
        if (cmd.id == "atlas.map.changed_since") {
          found_changed_cmd = true;
          cmd.invoke();
          break;
        }
      }
      check(found_changed_cmd && !mw->changed_since_enabled(),
            "Ctrl+K 'atlas.map.changed_since' command toggles highlight OFF");
    }
  }

  // 7f. "Docs health" sub-list in the Gaps tab (#307): design/planning default scope, archive
  //     hidden behind toggle, entity filtering via #301 concordance cache, Open Source, & Retry.
  {
    auto* dhp = w->docs_health_panel();
    check(dhp != nullptr, "AtlasWidget exposes Docs health panel in the Gaps tab");
    wait_until(app, [&]() { return w->docs_health_loaded(); });
    check(w->docs_health_loaded(), "/lore/docs-links fetched on reload()");

    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
    dhp->clear_entity_filter();
    check(!dhp->include_archive(), "Docs health hides archive by default");
    check(dhp->visible_finding_count() == 2 && dhp->visible_file_count() == 2 &&
              dhp->hidden_archive_count() == 1,
          "Docs health default view shows only docs/design/ & docs/planning/ and tracks 1 hidden archive");

    // Toggle archive ON -> reveals docs/archive/old_notes.md (3 findings across 3 files).
    dhp->set_include_archive(true);
    check(dhp->visible_finding_count() == 3 && dhp->visible_file_count() == 3 &&
              dhp->hidden_archive_count() == 0,
          "Docs health Archive toggle reveals docs/archive/ findings");
    dhp->set_include_archive(false);

    // Selecting Charlotte filters Docs health via cached concordance to docs mentioning Charlotte!
    const int conc_reqs_before = server.concordance_requests();
    w->select_character(QStringLiteral("charlotte"), false);
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
    check(dhp->entity_filter_active() && dhp->entity_filter_id() == QStringLiteral("charlotte") &&
              dhp->visible_finding_count() == 1 && dhp->visible_file_count() == 1,
          "Selecting Charlotte filters Docs health to docs/design/bibles/lore_bible.md via concordance cache");
    check(server.concordance_requests() == conc_reqs_before,
          "Docs health entity filtering reuses cached /lore/concordance with 0 extra HTTP requests");

    // Open Source on the Charlotte-mentioned broken link opens read-only preview at exact line 2.
    bool clicked_dh_open = false;
    for (auto* btn : dhp->findChildren<QPushButton*>()) {
      if (btn->text() == QStringLiteral("Open Source")) {
        btn->click();
        clicked_dh_open = true;
        break;
      }
    }
    check(clicked_dh_open &&
              w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md") &&
              w->last_opened_source_line() == 2 && w->active_source_dialog() != nullptr,
          "Open Source on a Docs health row opens read-only preview at the exact file:line");
    if (w->active_source_dialog()) w->active_source_dialog()->close();

    // Selecting Thalassa (0 mentions) -> Empty state strip ("No broken links in docs mentioning...").
    w->select_character(QStringLiteral("thalassa"), false);
    check(dhp->visible_finding_count() == 0 && dhp->status_strip()->state() == StripState::Empty,
          "Entity with no broken-link docs enters Empty state in Docs health ScreenStatusStrip");

    // Clearing entity filter restores all design/planning broken links.
    dhp->clear_entity_filter();
    check(!dhp->entity_filter_active() && dhp->visible_finding_count() == 2,
          "Show all clears entity filter and restores all design/planning broken links");

    // Error + Retry recovery via shared ScreenStatusStrip.
    server.set_fail_docs_links(true);
    w->refresh_docs_health();
    wait_until(app, [&]() { return dhp->status_strip()->state() == StripState::Error; });
    check(dhp->status_strip()->state() == StripState::Error &&
              dhp->status_strip()->text().contains("HTTP 500"),
          "Docs health ScreenStatusStrip surfaces HTTP 500 error");
    server.set_fail_docs_links(false);
    emit dhp->status_strip()->retry_clicked();
    wait_until(app, [&]() { return w->docs_health_loaded(); });
    check(w->docs_health_loaded() && dhp->visible_finding_count() == 2,
          "Docs health Retry recovers cleanly from HTTP 500");
  }

  // 7g. Changes tab filters, entity-less merge commit hiding, LayoutStore persistence,
  //     and #303 map-highlight coupling (#308).
  {
    constexpr const char* kFilteredChangesJson = R"json({
      "since": "HEAD~50",
      "head": "33c878200123456789abcdef0123456789abcdef",
      "changes": [
        {
          "commit": "deadbeef00000000000000000000000000000001",
          "date": "2026-11-29T12:00:00+00:00",
          "author": "ACFHarbinger",
          "subject": "Merge branch 'agent/cursor' into main",
          "files": [],
          "entities": []
        },
        {
          "commit": "111122223333444455556666777788889999aaaa",
          "date": "2026-11-28T16:43:37+00:00",
          "author": "Gemini Cross B",
          "subject": "docs(lore): refine Charlotte brief",
          "files": ["docs/design/characters/character_1_brief.md"],
          "entities": [{"id": "charlotte", "kind": "character"}]
        },
        {
          "commit": "22223333444455556666777788889999aaaabbbb",
          "date": "2026-11-27T11:20:00+00:00",
          "author": "Rogue Play Cross",
          "subject": "docs(bible): update Thalassa entry",
          "files": ["docs/design/bibles/lore_bible.md"],
          "entities": [{"id": "thalassa", "kind": "character"}]
        },
        {
          "commit": "aaaa1111bbbb2222cccc3333dddd4444eeee5555",
          "date": "2026-11-20T10:12:00+00:00",
          "author": "Overseer Cross",
          "subject": "feat(map): add Academy Courtyard building",
          "files": ["game/data/world_map/world_map.json"],
          "entities": [
            {"id": "academy_courtyard", "kind": "building"},
            {"id": "sovereign_sanctum", "kind": "region"}
          ]
        }
      ]
    })json";

    auto* mw = w->map_widget();
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
    std::string load_err;
    check(cp->load_recent_changes_json(kFilteredChangesJson, {}, &load_err),
          "#308 mixed Changes payload loads cleanly");
    check(!cp->show_entityless(), "#308 entity-less commits hidden by default");
    check(cp->entityless_in_window_count() == 1 && cp->hidden_entityless_count() == 1,
          "#308 reports 1 entity-less merge commit hidden");
    check(cp->displayed_commit_count() == 3,
          "#308 hides merge commit with no entities (3 of 4 shown)");
    check(cp->feed_summary().contains(QStringLiteral("1 entity-less hidden")),
          "#308 summary notes hidden entity-less commits");

    // Toggle entity-less ON reveals the merge commit.
    cp->set_show_entityless(true);
    check(cp->displayed_commit_count() == 4 && cp->hidden_entityless_count() == 0,
          "#308 toggling Show entity-less reveals merge commit (4 shown)");
    cp->set_show_entityless(false);
    check(cp->displayed_commit_count() == 3,
          "#308 toggling Show entity-less OFF hides merge commit again");

    // Current selection updates the Changes tab entity chip and drives #303 map highlight.
    w->select_pin(QStringLiteral("sovereign_sanctum"), false);
    check(cp->current_selection_id() == QStringLiteral("sovereign_sanctum") &&
              cp->current_selection_kind() == QStringLiteral("region"),
          "#308 Changes panel tracks current Atlas pin selection for entity chip");

    if (mw) mw->set_changed_since_enabled(true);
    cp->set_entity_filter(QStringLiteral("region"), QStringLiteral("sovereign_sanctum"));
    check(cp->displayed_commit_count() == 1,
          "#308 entity filter narrows Changes tab to sovereign_sanctum commit");
    if (mw) {
      check(mw->change_highlights().find_pin("sovereign_sanctum") != nullptr &&
                mw->change_highlights().find_pin("iron_conservatory") == nullptr &&
                mw->change_highlights().buildings.empty(),
            "#308 entity filter drives #303 map highlight strictly to sovereign_sanctum");
    }
    cp->clear_entity_filter();
    check(cp->displayed_commit_count() == 3, "#308 clearing entity filter restores 3 commits");

    // File category filter (Briefs / Lore bible / world_map.json) drives #303 map highlight.
    cp->set_file_category_filter(rp::dashboard::atlas_shell::ChangeFileCategory::LoreBible);
    check(cp->displayed_commit_count() == 1 &&
              cp->displayed_changes()[0].commit.rfind("22223333", 0) == 0,
          "#308 Lore bible file filter matches lore_bible.md commit only");
    if (mw) {
      // Thalassa links to iron_conservatory in mock index; sovereign_sanctum is excluded.
      check(mw->change_highlights().find_pin("iron_conservatory") != nullptr &&
                mw->change_highlights().find_pin("sovereign_sanctum") == nullptr,
            "#308 Lore bible filter drives #303 map highlight to Thalassa's linked pin only");
    }

    cp->set_file_category_filter(rp::dashboard::atlas_shell::ChangeFileCategory::WorldMap);
    check(cp->displayed_commit_count() == 1 &&
              cp->displayed_changes()[0].commit.rfind("aaaa1111", 0) == 0,
          "#308 world_map.json filter matches world_map.json commit only");
    if (mw) {
      check(mw->change_highlights().find_pin("sovereign_sanctum") != nullptr &&
                mw->change_highlights().find_building("iron_conservatory", "academy_courtyard") !=
                    nullptr,
            "#308 world_map.json filter drives #303 map highlight to region & building");
    }

    cp->set_file_category_filter(rp::dashboard::atlas_shell::ChangeFileCategory::Briefs);
    check(cp->displayed_commit_count() == 1 &&
              cp->displayed_changes()[0].commit.rfind("11112222", 0) == 0,
          "#308 Briefs filter matches character_1_brief.md commit only");

    // Author filter + LayoutStore persistence round-trip.
    cp->set_file_category_filter(rp::dashboard::atlas_shell::ChangeFileCategory::All);
    cp->set_author_filter(QStringLiteral("Rogue Play Cross"));
    check(cp->displayed_commit_count() == 1 &&
              cp->displayed_changes()[0].author == "Rogue Play Cross",
          "#308 author filter narrows Changes tab to Rogue Play Cross");
    if (mw) {
      check(mw->change_highlights().find_pin("iron_conservatory") != nullptr &&
                mw->change_highlights().find_pin("sovereign_sanctum") == nullptr,
            "#308 author filter drives #303 map highlight");
    }

    // Persist combination of filters and verify a fresh AtlasChangesPanel restores all of them.
    cp->set_show_entityless(true);
    cp->set_entity_filter(QStringLiteral("character"), QStringLiteral("thalassa"));
    cp->set_file_category_filter(rp::dashboard::atlas_shell::ChangeFileCategory::LoreBible);
    {
      rp::dashboard::atlas_shell::AtlasChangesPanel restored_panel;
      check(restored_panel.show_entityless(), "#308 LayoutStore persists show_entityless");
      check(restored_panel.entity_filter_id() == QStringLiteral("thalassa") &&
                restored_panel.entity_filter_kind() == QStringLiteral("character"),
            "#308 LayoutStore persists entity filter");
      check(restored_panel.author_filter() == QStringLiteral("Rogue Play Cross"),
            "#308 LayoutStore persists author filter");
      check(restored_panel.file_category_filter() ==
                rp::dashboard::atlas_shell::ChangeFileCategory::LoreBible,
            "#308 LayoutStore persists file category filter");
    }

    // Reset layout restores all #308 filters cleanly back to defaults.
    cp->reset_layout();
    check(!cp->show_entityless() && cp->entity_filter_id().isEmpty() &&
              cp->author_filter().isEmpty() &&
              cp->file_category_filter() == rp::dashboard::atlas_shell::ChangeFileCategory::All,
          "#308 reset_layout clears all persisted Changes filters back to defaults");
    if (mw) mw->set_changed_since_enabled(false);
  }

  // 7h. Character sheet PNG export (#309): Inspector button visibility, snapshot Safe Share,
  //     open-questions count inclusion, and Ctrl+K command presence.
  {
    w->select_pin(QStringLiteral("iron_conservatory"), false);
    check(!w->export_character_sheet_button_visible(),
          "Export character sheet button hidden when a region pin is selected");
    check(!w->show_in_cast_button_visible() && !w->show_selected_in_cast(),
          "Show in Cast is not offered for a region");

    w->select_character(QStringLiteral("charlotte"), false);
    check(w->export_character_sheet_button_visible(),
          "Export character sheet button visible when a character is selected");
    {
      rp::dashboard::NavigationRequest sent;
      w->set_navigate_callback(
          [&sent](const rp::dashboard::NavigationRequest& request) { sent = request; });
      w->select_pin(QStringLiteral("iron_conservatory"), false);
      w->select_character(QStringLiteral("charlotte"), false);
      check(w->show_in_cast_button_visible(), "Show in Cast is offered for a character");
      check(w->show_selected_in_cast() && sent.screen_id == "cast" &&
                sent.params["who"] == "charlotte" && sent.params["tab"] == "characters",
            "Show in Cast asks for that character's profile on the Cast screen");
      w->set_navigate_callback(nullptr);
    }

    w->set_safe_share(true);
    const auto snap = w->capture_character_sheet_snapshot(QStringLiteral("charlotte"));
    check(snap.data.id == "charlotte" && snap.safe_share &&
              snap.data.portrait_state == rp::dashboard::atlas_shell::PortraitVisualState::SafeMasked &&
              snap.data.open_questions_count == 2 &&
              !snap.data.source_citations.empty(),
          "Character sheet snapshot carries Safe Share mask, #302 open questions, and citations");

    bool found_sheet_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.id == "atlas.export_char_sheet") {
        found_sheet_cmd = true;
        break;
      }
    }
    check(found_sheet_cmd, "Ctrl+K exposes 'atlas.export_char_sheet' command");
    w->set_safe_share(false);
  }

  // 7k. (runs before 7i, which swaps in the full lore fixture) Cast batch sheet + contact sheet export (#315): Tools ▾ entry, Ctrl+K command,
  //     kind/squad filtering, and Safe Share propagation across captured cast snapshots.
  {
    check(w->tools_export_cast_action() != nullptr &&
              w->tools_export_cast_action()->text().contains(QStringLiteral("Export cast sheets")),
          "Tools menu exposes 'Export cast sheets…' action (#315)");

    bool found_cast_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.id == "atlas.export_cast_sheets") {
        found_cast_cmd = true;
        break;
      }
    }
    check(found_cast_cmd, "Ctrl+K exposes 'atlas.export_cast_sheets' command (#315)");

    w->select_pin(QStringLiteral("iron_conservatory"), false);
    w->set_safe_share(true);
    const auto all_snaps = w->capture_cast_sheet_snapshots();
    check(all_snaps.size() == 2 && all_snaps[0].data.id == "charlotte" &&
              all_snaps[1].data.id == "thalassa",
          "capture_cast_sheet_snapshots returns deterministic Playable-then-Boss cast order");
    check(all_snaps[0].safe_share &&
              all_snaps[0].data.portrait_state ==
                  rp::dashboard::atlas_shell::PortraitVisualState::SafeMasked &&
              all_snaps[1].safe_share &&
              all_snaps[1].data.portrait_state ==
                  rp::dashboard::atlas_shell::PortraitVisualState::Missing,
          "capture_cast_sheet_snapshots propagates Safe Share (masks Charlotte, preserves Missing Thalassa)");

    rp::dashboard::atlas_shell::CastExportFilter boss_only;
    boss_only.kind = "boss";
    const auto boss_snaps = w->capture_cast_sheet_snapshots(boss_only);
    check(boss_snaps.size() == 1 && boss_snaps[0].data.id == "thalassa",
          "capture_cast_sheet_snapshots honors kind='boss' filter");

    rp::dashboard::atlas_shell::CastExportFilter squad1_only;
    squad1_only.squad = 1;
    const auto s1_snaps = w->capture_cast_sheet_snapshots(squad1_only);
    check(s1_snaps.size() == 1 && s1_snaps[0].data.id == "charlotte",
          "capture_cast_sheet_snapshots honors squad=1 filter");
    w->set_safe_share(false);
  }

  // 7l. (runs before 7i, which swaps in the full lore fixture) Inspector "What's missing"
  //     completeness checklist & Gaps-tab "Most missing" sort toggle (#318).
  {
    auto* card = w->completeness_card();
    check(card != nullptr, "#318 exposes AtlasCompletenessCard");

    w->select_character(QStringLiteral("charlotte"), false);
    app.processEvents();
    check(!card->isHidden() && card->rendered_row_count() == 8 &&
              card->completeness().id == "charlotte" &&
              card->header_text().contains(QStringLiteral("What's missing")),
          "#318 shows 8-item 'What's missing' checklist for character Charlotte");

    // Clicking an Open Source button inside the checklist opens read-only preview.
    bool clicked_open = false;
    for (auto* btn : card->findChildren<QPushButton*>()) {
      if (btn->objectName() == QStringLiteral("atlasCompletenessOpenSourceBtn")) {
        btn->click();
        clicked_open = true;
        break;
      }
    }
    app.processEvents();
    check(clicked_open && !w->last_opened_source_file().isEmpty(),
          "#318 completeness Open Source button opens cited file read-only");
    if (auto* dlg = w->active_source_dialog()) dlg->close();
    app.processEvents();

    // Region & Building selections update checklist with kind-appropriate rows.
    w->select_pin(QStringLiteral("sovereign_sanctum"), false);
    app.processEvents();
    check(card->completeness().kind == rp::dashboard::atlas_shell::CompletenessEntityKind::Region &&
              card->rendered_row_count() == 6 && card->completeness().missing_count >= 2,
          "#318 evaluates inferred/drafted region sovereign_sanctum cleanly");

    w->select_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_courtyard"),
                       false);
    app.processEvents();
    check(card->completeness().kind ==
                  rp::dashboard::atlas_shell::CompletenessEntityKind::Building &&
              card->rendered_row_count() == 5,
          "#318 evaluates building academy_courtyard cleanly");

    // Gaps-tab "Most missing" sort toggle + Ctrl+K command.
    bool found_sort_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.id == "atlas.gaps.sort_missing") {
        found_sort_cmd = true;
        cmd.invoke();
        break;
      }
    }
    app.processEvents();
    check(found_sort_cmd && w->gaps_sort_by_missing() &&
              w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::OpenGaps,
          "#318 Ctrl+K toggles Gaps-tab 'Most missing' sort");
    const QStringList ranked_rows = w->gaps_list_items();
    check(!ranked_rows.isEmpty() && ranked_rows.first().contains(QStringLiteral("missing")),
          "#318 Gaps-tab 'Most missing' lists entities sorted by missing count");

    w->set_gaps_sort_by_missing(false);
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Inspector);
    app.processEvents();
    check(!w->gaps_sort_by_missing(), "#318 disabling 'Most missing' restores lint gaps");
  }

  // 7m. (runs before 7i, which swaps in the full lore fixture) Canon Decisions drawer tab (#319):
  //     newest-first ordering, superseded/retired marks, selection-driven entity filter chip,
  //     date-range filter, LayoutStore persistence, Ctrl+K command, and read-only Open Source.
  {
    auto* dp = w->decisions_panel();
    check(dp != nullptr, "#319 exposes AtlasDecisionsPanel");
    if (dp) {
      w->select_character(QStringLiteral("charlotte"), false);
      check(dp->current_selection_id() == QStringLiteral("charlotte"),
            "#319 Decisions panel tracks current Atlas selection for entity chip");

      bool found_dec_cmd = false;
      for (const auto& cmd : screen.commands()) {
        if (cmd.id == "atlas.drawer.decisions") {
          found_dec_cmd = true;
          cmd.invoke();
          break;
        }
      }
      check(found_dec_cmd && w->drawer_tab() == rp::dashboard::atlas_shell::DrawerTab::Decisions,
            "#319 Ctrl+K 'atlas.drawer.decisions' opens Decisions tab");

      wait_until(app, [&]() {
        return dp->loaded_once() && dp->status_strip()->state() == StripState::Hidden &&
               dp->displayed_decisions_count() == 4;
      });
      check(dp->displayed_decisions_count() == 4,
            "#319 loads all 4 decisions from GET /lore/decisions");
      check(dp->displayed_decisions()[0].date.has_value() &&
                *dp->displayed_decisions()[0].date == "2026-11-28" &&
                dp->displayed_decisions()[0].has_supersedes(),
            "#319 sorts newest dated decision first with supersedes metadata");
      check(dp->displayed_decisions()[2].is_superseded() &&
                dp->displayed_decisions()[3].is_canon_rule() &&
                dp->displayed_decisions()[3].mentions_retired,
            "#319 computes reverse Superseded mark and Retired §1 canon rule mark");

      // Filter by entity ("thalassa") narrows to 1 decision.
      dp->set_entity_filter(QStringLiteral("thalassa"));
      check(dp->displayed_decisions_count() == 1 &&
                dp->displayed_decisions()[0].date.has_value() &&
                *dp->displayed_decisions()[0].date == "2026-11-24",
            "#319 entity filter narrows decisions to selected entity");
      dp->clear_entity_filter();
      check(dp->displayed_decisions_count() == 4,
            "#319 clearing entity filter restores all 4 decisions");

      // Filter by date range excludes undated §1 rules and out-of-range dates.
      dp->set_date_range(QStringLiteral("2026-11-20"), QStringLiteral("2026-11-28"));
      check(dp->displayed_decisions_count() == 2,
            "#319 date-range filter keeps strictly in-range dated decisions (2 of 4)");

      // LayoutStore persistence round-trip.
      dp->set_entity_filter(QStringLiteral("charlotte"));
      {
        rp::dashboard::atlas_shell::AtlasDecisionsPanel restored;
        check(restored.entity_filter_id() == QStringLiteral("charlotte") &&
                  restored.date_from() == QStringLiteral("2026-11-20") &&
                  restored.date_to() == QStringLiteral("2026-11-28"),
              "#319 LayoutStore persists entity and date-range filters");
      }

      // Open Source jumps read-only source preview to exact line.
      emit dp->open_source_requested(QStringLiteral("docs/design/bibles/lore_bible.md"),
                                     QStringLiteral("#charlotte"), 4);
      check(w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md") &&
                w->last_opened_source_line() == 4 && w->active_source_dialog() != nullptr,
            "#319 Open Source opens read-only source preview at exact decision line");
      if (w->active_source_dialog()) w->active_source_dialog()->close();

      // Reset layout clears persisted filters cleanly.
      dp->reset_layout();
      check(dp->entity_filter_id().isEmpty() && dp->date_from().isEmpty() &&
                dp->date_to().isEmpty() && !dp->canon_rules_only() &&
                dp->displayed_decisions_count() == 4,
            "#319 reset_layout restores default Decisions filters");
    }
  }

  // 7n. (runs before 7i, which swaps in the full lore fixture) Retired-fiction panel in Gaps tab
  //     and muted retired-name search / Ctrl+K hits (#320): grouped by name, Open Source at exact
  //     line, jump to current entity, and retired names never resolve as live aliases.
  {
    auto* rp = w->retired_names_panel();
    check(rp != nullptr, "#320 exposes AtlasRetiredNamesPanel in Gaps tab");

    // Inject concordance payload carrying `kind: "retired"` occurrences for both retired names.
    constexpr const char* kRetiredConcJson = R"json({
      "entities": [],
      "findings": [
        {
          "kind": "retired",
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#1-canon-rules",
          "line": 2,
          "context": "Retired fiction stays retired: Charlotte's Starlit Weaver-Duelist and Boss 2's Lady Séraphine.",
          "text": "Lady Séraphine",
          "entity_ids": ["thalassa"]
        },
        {
          "kind": "retired",
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#1-canon-rules",
          "line": 3,
          "context": "Boss 2's Lady Séraphine stays retired.",
          "text": "Lady Séraphine",
          "entity_ids": ["thalassa"]
        },
        {
          "kind": "retired",
          "file": "docs/design/bibles/lore_bible.md",
          "anchor": "#1-canon-rules",
          "line": 4,
          "context": "Charlotte's Starlit Weaver-Duelist stays retired.",
          "text": "Starlit Weaver-Duelist",
          "entity_ids": ["charlotte"]
        }
      ]
    })json";
    check(w->load_concordance_json(kRetiredConcJson), "#320 loads retired-rows concordance payload");
    check(rp->visible_group_count() == 2 && rp->visible_occurrence_count() == 3,
          "#320 Retired Names panel groups 3 retired occurrences across 2 retired names");
    const QStringList titles = rp->group_titles();
    check(titles.size() == 2 && titles[0] == QStringLiteral("Lady Séraphine → now Thalassa") &&
              titles[1] == QStringLiteral("Starlit Weaver-Duelist → now Charlotte"),
          "#320 Retired Names group titles show '<Retired> → now <Current>' ordered by count desc");

    // Verify Open Source button inside Retired Names panel opens exact file & line read-only.
    bool clicked_open = false;
    for (auto* btn : rp->findChildren<QPushButton*>()) {
      if (btn->text() == QStringLiteral("Open Source")) {
        btn->click();
        clicked_open = true;
        break;
      }
    }
    check(clicked_open &&
              w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md") &&
              w->last_opened_source_line() == 2,
          "#320 Open Source in Retired Names panel opens exact file:line read-only");
    if (auto* dlg = w->active_source_dialog()) dlg->close();

    // Hard check: retired name NEVER resolves as a live alias.
    check(rp::dashboard::atlas_shell::find_character(w->index(), "Lady Séraphine") == nullptr &&
              rp::dashboard::atlas_shell::find_character(w->index(), "Starlit Weaver-Duelist") ==
                  nullptr,
          "#320 retired names never resolve via find_character live alias lookup");

    // Blank search shows 0 retired hits in Directory.
    w->set_search_query({});
    bool any_retired_blank = false;
    for (const QString& lbl : w->directory_item_labels()) {
      if (lbl.startsWith(QStringLiteral("Retired ·"))) any_retired_blank = true;
    }
    check(!any_retired_blank, "#320 empty search shows no retired hits in Directory");

    // Typing ASCII "Lady Seraphine" shows muted retired hit and clicking it jumps to Thalassa.
    w->select_character(QStringLiteral("charlotte"), false);
    w->set_search_query(QStringLiteral("Lady Seraphine"));
    int retired_row = -1;
    const QStringList labels = w->directory_item_labels();
    for (int i = 0; i < labels.size(); ++i) {
      if (labels[i].contains(QStringLiteral("retired: was Boss 2's name → Thalassa"))) {
        retired_row = i;
        break;
      }
    }
    check(retired_row >= 0,
          "#320 ASCII search 'Lady Seraphine' surfaces muted 'retired: was Boss 2's name → Thalassa' hit");
    check(w->click_directory_item_at(retired_row) &&
              w->selected_id() == QStringLiteral("thalassa"),
          "#320 clicking muted retired search hit jumps directly to current entity");

    // Ctrl+K exposes retired-name command jumping to current entity.
    w->select_character(QStringLiteral("charlotte"), false);
    bool invoked_retired_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.id == "atlas.retired.lady_seraphine" && cmd.category == "Atlas — Retired") {
        cmd.invoke();
        invoked_retired_cmd = true;
        break;
      }
    }
    check(invoked_retired_cmd && w->selected_id() == QStringLiteral("thalassa"),
          "#320 Ctrl+K retired command jumps directly to current entity");

    // Restore clean search & original synthetic concordance before 7i.
    w->set_search_query({});
    w->load_concordance_json(kConcordanceJson);
  }

  // 7i. §7 Graph "How are they connected?" shortest-path finder (#313):
  //     Ctrl+K "Connect X and Y", 2D graph path highlight, side-panel edge label/style/quote,
  //     decided-only toggle, 3-hop ties vs plain no-path, and clear/reset.
  {
    auto* conn = w->connection_panel();
    auto* gw = w->graph_widget();
    check(conn != nullptr && gw != nullptr, "#313 exposes AtlasConnectionPanel and AtlasGraphWidget");

    // Load the real lore_index_v0.json fixture to verify full §7 topology end-to-end.
    const std::filesystem::path repo_root =
        std::filesystem::path(__FILE__)
            .parent_path()
            .parent_path()
            .parent_path()
            .parent_path()
            .parent_path()
            .parent_path();
    const std::filesystem::path lore_fix =
        repo_root / "control" / "test" / "fixtures" / "lore_index_v0.json";
    std::ifstream in(lore_fix, std::ios::binary);
    const std::string lore_json((std::istreambuf_iterator<char>(in)),
                                std::istreambuf_iterator<char>());
    std::string parse_err;
    check(!lore_json.empty() && w->load_index_json(lore_json, &parse_err),
          "#313 loaded lore_index_v0.json into AtlasWidget: " + parse_err);

    // Ctrl+K exposes Connect dialog command + direct "Connect Scarlett and Thalassa" command.
    bool found_dialog_cmd = false;
    bool found_scarlett_thalassa_cmd = false;
    for (const auto& cmd : screen.commands()) {
      if (cmd.id == "atlas.graph.connect") found_dialog_cmd = true;
      if (cmd.id == "atlas.connect.scarlett.thalassa") {
        found_scarlett_thalassa_cmd = true;
        cmd.invoke();
      }
    }
    app.processEvents();
    check(found_dialog_cmd && found_scarlett_thalassa_cmd,
          "#313 Ctrl+K exposes Connect dialog and 'Connect Scarlett and Thalassa'");
    check(w->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Graph &&
              !conn->isHidden() && conn->isVisibleTo(w) && conn->has_active_query(),
          "#313 Connect command switches to 2D Graph and opens side-panel connection card");
    check(conn->result().found && conn->result().hop_count == 1 &&
              gw->has_highlighted_paths() && gw->highlighted_edge_count() == 1 &&
              gw->highlighted_node_count() == 2,
          "#313 highlights Scarlett <-> Thalassa 1-hop §7 path on the graph");

    // Verify rendered side-panel card carries label, decided style, and source quote.
    bool saw_label = false;
    bool saw_style = false;
    bool saw_quote = false;
    for (auto* lbl : conn->findChildren<QLabel*>()) {
      const QString t = lbl->text();
      if (t.contains(QStringLiteral("contract on"))) saw_label = true;
      if (t.contains(QStringLiteral("decided · solid"))) saw_style = true;
      if (t.contains(QStringLiteral("Scarlett -->|contract on| Thalassa"))) saw_quote = true;
    }
    check(saw_label && saw_style && saw_quote && conn->rendered_edge_card_count() == 1,
          "#313 side panel displays edge label, decided/solid style pill, and verbatim source quote");

    // Clicking Open Source on the path edge card opens lore_bible.md read-only.
    bool clicked_open_src = false;
    for (auto* btn : conn->findChildren<QPushButton*>()) {
      if (btn->objectName() == QStringLiteral("atlasConnectOpenSourceBtn")) {
        btn->click();
        clicked_open_src = true;
        break;
      }
    }
    app.processEvents();
    check(clicked_open_src &&
              w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md"),
          "#313 Open Source on path edge card opens lore_bible.md read-only");
    if (auto* dlg = w->active_source_dialog()) dlg->close();
    app.processEvents();

    // 3-hop shortest-path ties vs decided-only plain no-path: childhood_friend <-> vaelen.
    w->connect_entities(QStringLiteral("childhood_friend"), QStringLiteral("vaelen"), false);
    app.processEvents();
    check(conn->result().found && conn->result().hop_count == 3 &&
              conn->result().paths.size() == 2 && gw->highlighted_edge_count() >= 5,
          "#313 highlights both tied 3-hop paths for childhood_friend <-> vaelen");

    conn->set_decided_only(true);
    app.processEvents();
    check(!conn->result().found && conn->result().paths.empty() &&
              gw->highlighted_edge_count() == 0 &&
              conn->summary_text().contains(QStringLiteral("No decided-only")),
          "#313 decided-only reports no path plainly and highlights zero edges (never infers one)");

    // Clear & reset layout leave graph and panel clean.
    w->clear_entity_connection();
    app.processEvents();
    check(!conn->has_active_query() && !gw->has_highlighted_paths(),
          "#313 clear_entity_connection removes graph highlight");

    w->reset_layout();
    app.processEvents();
    check(w->view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map &&
              conn->isHidden() && !gw->has_highlighted_paths(),
          "#313 reset_layout restores Map view and hides connection panel");
  }

  // 7j. Commit diff preview in the Changes tab (#314): clicking a commit opens read-only
  //     unified hunks, Open Source at new line, large-diff per-file collapse, empty merge
  //     commit notice, and HTTP 404 error handling.
  {
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
    emit cp->commit_diff_requested(
        QStringLiteral("111122223333444455556666777788889999aaaa"),
        QStringLiteral("2026-11-28T16:43:37+00:00"),
        QStringLiteral("Gemini Cross B"),
        QStringLiteral("docs(lore): refine Charlotte brief"));

    auto* dlg = w->active_commit_diff_dialog();
    check(dlg != nullptr && dlg->isVisible(),
          "#314 clicking a commit in Changes tab opens read-only AtlasCommitDiffDialog");
    if (dlg) {
      wait_until(app, [&]() {
        return dlg->file_count() == 1 && dlg->status_strip()->state() == StripState::Hidden;
      });
      check(dlg->file_count() == 1 && !dlg->is_file_collapsed(0),
            "#314 single-file lore diff loads 1 expanded file with unified hunks");
      check(dlg->payload().total_added() == 1 && dlg->payload().total_removed() == 1,
            "#314 diff counts +1 / -1 lines accurately");

      // Open Source from diff preview jumps read-only source preview to the exact new line.
      emit dlg->open_source_requested(QStringLiteral("docs/design/bibles/lore_bible.md"), 2);
      check(w->last_opened_source_file() == QStringLiteral("docs/design/bibles/lore_bible.md") &&
                w->last_opened_source_line() == 2 && w->active_source_dialog() != nullptr,
            "#314 Open Source in commit diff opens read-only source preview at exact new line");
      if (w->active_source_dialog()) w->active_source_dialog()->close();

      // Large multi-file diff collapses per file automatically, with Expand/Collapse all.
      constexpr const char* kLargeDiffJson = R"json({
        "commit": "bbbb11112222",
        "truncated": true,
        "cap_bytes": 65536,
        "files": [
          {"path": "docs/design/bibles/lore_bible.md", "hunks": [{"old_start":1,"old_count":1,"new_start":1,"new_count":1,"lines":["+line a"]}]},
          {"path": "docs/design/characters/character_1_brief.md", "hunks": [{"old_start":1,"old_count":1,"new_start":1,"new_count":1,"lines":["+line b"]}]},
          {"path": "docs/design/characters/character_2_brief.md", "hunks": [{"old_start":1,"old_count":1,"new_start":1,"new_count":1,"lines":["+line c"]}]},
          {"path": "game/data/world_map/world_map.json", "hunks": [{"old_start":1,"old_count":1,"new_start":1,"new_count":1,"lines":["+line d"]}]}
        ]
      })json";
      std::string derr;
      check(dlg->load_diff_json(kLargeDiffJson, &derr), "#314 large multi-file diff loads");
      check(dlg->file_count() == 4 && dlg->is_truncated(),
            "#314 large diff tracks 4 files and truncation flag");
      check(!dlg->is_file_collapsed(0) && dlg->is_file_collapsed(1) && dlg->is_file_collapsed(3),
            "#314 large diff automatically collapses subsequent files per file");
      dlg->expand_all_files();
      check(!dlg->is_file_collapsed(1) && !dlg->is_file_collapsed(3),
            "#314 Expand all opens collapsed files");
      dlg->collapse_all_files();
      check(dlg->is_file_collapsed(0) && dlg->is_file_collapsed(3),
            "#314 Collapse all collapses every file");

      // Empty merge commit diff shows Empty ScreenStatusStrip cleanly.
      dlg->load_commit(QStringLiteral("deadbeef00000000000000000000000000000001"),
                       QStringLiteral("2026-11-29T12:00:00+00:00"),
                       QStringLiteral("ACFHarbinger"),
                       QStringLiteral("Merge branch 'agent/cursor' into main"), true);
      wait_until(app, [&]() { return dlg->status_strip()->state() == StripState::Empty; });
      check(dlg->status_strip()->state() == StripState::Empty && dlg->file_count() == 0,
            "#314 merge/non-lore commit enters Empty state with 0 lore files");

      // HTTP 404 shows clear Error state on ScreenStatusStrip.
      dlg->load_commit(QStringLiteral("404040404040"), {}, {}, {}, true);
      wait_until(app, [&]() { return dlg->status_strip()->state() == StripState::Error; });
      check(dlg->status_strip()->state() == StripState::Error,
            "#314 HTTP 404 on /lore/changes/<sha>/diff enters Error state");

      // Invalid non-hex SHA refused client-side before sending HTTP request.
      dlg->load_commit(QStringLiteral("../bad-sha"), {}, {}, {}, true);
      check(dlg->status_strip()->state() == StripState::Error,
            "#314 non-hex SHA refused client-side");

      dlg->close();
      app.processEvents();
    }
  }

  // 7k. Atlas Shell header bar ergonomics, keyboard shortcuts (/, Esc, \),
  //     and Region Inspector "Enter Street View" action.
  {
    w->resize(1280, 760);
    w->show();
    w->activateWindow();
    app.processEvents();

    auto fire_shortcut = [&](const QKeySequence& seq) -> bool {
      for (auto* sc : w->findChildren<QShortcut*>()) {
        if (sc->key() == seq) {
          emit sc->activated();
          app.processEvents();
          return true;
        }
      }
      return false;
    };

    // Header bar keeps search_edit_ comfortably usable at 1280 px.
    auto* search = w->search_edit();
    check(search != nullptr && search->width() >= 140,
          "Atlas header bar keeps search box usable (>=140 px) at 1280 px width");

    // '/' focuses & selects search_edit_; Esc clears text and returns focus to active canvas.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
    w->set_search_query(QStringLiteral("Conservatory"));
    if (w->map_widget()) w->map_widget()->setFocus();
    app.processEvents();
    check(fire_shortcut(QKeySequence(Qt::Key_Slash)),
          "'/' shortcut is registered on AtlasWidget");
    check(search && search->hasFocus() && search->selectedText() == QStringLiteral("Conservatory"),
          "'/' shortcut focuses and selects search_edit_");

    QKeyEvent esc_ev(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
    QApplication::sendEvent(search, &esc_ev);
    app.processEvents();
    check(w->search_query().isEmpty() && !search->hasFocus() &&
              w->map_widget() != nullptr && w->map_widget()->hasFocus(),
          "Esc inside search_edit_ clears search text and returns focus to Map canvas");

    // '\' toggles right Inspector drawer collapsed <-> expanded.
    w->set_animations_enabled(false);
    w->set_drawer_collapsed(false);
    app.processEvents();
    check(fire_shortcut(QKeySequence(Qt::Key_Backslash)) && w->drawer_collapsed(),
          "'\\' shortcut collapses the right Inspector drawer");
    check(fire_shortcut(QKeySequence(Qt::Key_Backslash)) && !w->drawer_collapsed(),
          "'\\' shortcut re-expands the right Inspector drawer");

    // F1 shortcuts list accurately documents '/' and '\'.
    bool has_slash_hint = false;
    bool has_backslash_hint = false;
    for (const auto& sh : screen.shortcuts()) {
      if (sh.keys == "/") has_slash_hint = true;
      if (sh.keys == "\\") has_backslash_hint = true;
    }
    check(has_slash_hint && has_backslash_hint,
          "F1 shortcuts list reflects '/' search and '\\' inspector drawer shortcuts");

    // "Enter Street View" button & Tools action are hidden/disabled for non-region selection,
    // visible/enabled for a selected region, and enter the 3D placeholder scene.
    auto* street_btn = w->enter_street_view_button();
    auto* street_act = w->tools_street_view_action();
    check(street_btn != nullptr && street_act != nullptr,
          "Atlas exposes Enter Street View button and Tools menu action");

    w->select_character(QStringLiteral("charlotte"), false);
    app.processEvents();
    check(street_btn->isHidden() && !street_act->isEnabled(),
          "Enter Street View is hidden/disabled when a character (non-region) is selected");

    check(w->select_pin(QStringLiteral("iron_conservatory"), false),
          "Selects Iron Conservatory region before Street View test");
    app.processEvents();
    check(!street_btn->isHidden(),
          "Enter Street View button is visible when a Region is selected");
#ifdef RP_ATLAS_HAS_SCENE_VIEW
    check(street_btn->isEnabled() && street_act->isEnabled(),
          "Enter Street View button & Tools action are enabled for a selected Region");
    street_btn->click();
    app.processEvents();
    check(w->is_in_placeholder_scene(),
          "Clicking Enter Street View enters the 3D placeholder scene");

    // Toggling the drawer with '\' while in Street View must keep Street View active.
    check(fire_shortcut(QKeySequence(Qt::Key_Backslash)) && w->drawer_collapsed() &&
              w->is_in_placeholder_scene(),
          "Collapsing inspector drawer in Street View keeps placeholder scene active");
    fire_shortcut(QKeySequence(Qt::Key_Backslash));

    w->exit_placeholder_scene(4.0);
    app.processEvents();
    check(!w->is_in_placeholder_scene(),
          "exit_placeholder_scene cleanly returns to Map view");
#endif
    w->set_animations_enabled(true);
  }

  // 8. Empty state on third /lore/index response.
  w->reload();
  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Empty; });
  check(w->status_strip()->state() == StripState::Empty,
        "ScreenStatusStrip enters Empty state when /lore/index returns 0 entities");

  server.stop();

  // 9. Server-down transport error on closed port (both /lore/index and /lore/changes).
  w->reload();
  wait_until(app, [&]() { return w->status_strip()->state() == StripState::Error; });
  check(w->status_strip()->state() == StripState::Error,
        "ScreenStatusStrip enters Error state when control server is down");
  cp->refresh();
  wait_until(app, [&]() { return cp->status_strip()->state() == StripState::Error; });
  check(cp->status_strip()->state() == StripState::Error,
        "Recent changes ScreenStatusStrip enters Error state when control server is down");
  w->refresh_open_questions();
  wait_until(app, [&]() {
    return w->open_questions_panel()->status_strip()->state() == StripState::Error;
  });
  check(w->open_questions_panel()->status_strip()->state() == StripState::Error,
        "Open questions ScreenStatusStrip enters Error state when control server is down");
  w->refresh_docs_health();
  wait_until(app, [&]() {
    return w->docs_health_panel()->status_strip()->state() == StripState::Error;
  });
  check(w->docs_health_panel()->status_strip()->state() == StripState::Error,
        "Docs health ScreenStatusStrip enters Error state when control server is down");
  if (auto* dp = w->decisions_panel()) {
    dp->refresh();
    wait_until(app, [&]() { return dp->status_strip()->state() == StripState::Error; });
    check(dp->status_strip()->state() == StripState::Error,
          "Decisions ScreenStatusStrip enters Error state when control server is down");
  }

  std::filesystem::remove_all(tmp, ec);
  if (g_failures > 0) {
    std::cerr << "atlas_shell_gui_smoke FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_shell_gui_smoke: PASS\n";
  return 0;
}
