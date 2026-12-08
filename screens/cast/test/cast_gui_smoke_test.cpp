// Offscreen smoke test of the Cast screen. A fake transport answers every request with a
// captured reply (see cast_fixtures.hpp) and records what was asked; nothing leaves the
// process, and settings go to a temporary file.

#include <QApplication>
#include <QBuffer>
#include <QClipboard>
#include <QImage>
#include <QJsonArray>
#include <QJsonDocument>
#include <QKeyEvent>
#include <QPushButton>
#include <QTableWidget>
#include <QTreeWidget>

#include <clocale>
#include <iostream>
#include <vector>

#include "cast_fixtures.hpp"
#include "dashboard/screens/cast/cast_characters_view.hpp"
#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_health_view.hpp"
#include "dashboard/screens/cast/cast_lookalikes_view.hpp"
#include "dashboard/screens/cast/cast_overview_view.hpp"
#include "dashboard/screens/cast/cast_profile_panel.hpp"
#include "dashboard/screens/cast/cast_relations_view.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"
#include "dashboard/screens/cast/cast_squads_view.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::cast;
using rp::dashboard::ApiCallback;
using rp::dashboard::ApiRequest;
using rp::dashboard::ApiResponse;
using cast_test::fixture;

namespace {

int g_failures = 0;

void check(bool ok, const char* what, int line) {
  if (ok) return;
  std::cerr << "FAIL [line " << line << "]: " << what << "\n";
  ++g_failures;
}

#define CHECK(cond) check((cond), #cond, __LINE__)

ApiResponse reply(int status, const QByteArray& body) {
  ApiResponse out;
  out.status = status;
  out.ok = status >= 200 && status < 300;
  out.raw_body = body;
  if (status == 0) out.transport_error = QStringLiteral("Connection refused");
  return out;
}

struct FakeServer {
  std::vector<ApiRequest> asked;
  int fail_status = -1;  // >= 0: every request gets this answer instead
  QByteArray fail_body;
  QString unlisted;  // a card /cast/meta does not list yet

  QByteArray png() const {
    QImage image(40, 60, QImage::Format_RGB32);
    image.fill(Qt::darkCyan);
    QByteArray out;
    QBuffer buffer(&out);
    buffer.open(QIODevice::WriteOnly);
    image.save(&buffer, "PNG");
    return out;
  }

  static QByteArray meta_without(const QString& id) {
    QJsonObject envelope = QJsonDocument::fromJson(fixture("meta")).object();
    QJsonObject data = envelope.value("data").toObject();
    QJsonArray kept;
    for (const auto& c : data.value("characters").toArray()) {
      if (c.toObject().value("id").toString() != id) kept.append(c);
    }
    data["characters"] = kept;
    envelope["data"] = data;
    return QJsonDocument(envelope).toJson();
  }

  void answer(const ApiRequest& request, const ApiCallback& done) {
    asked.push_back(request);
    if (fail_status >= 0) {
      done(reply(fail_status, fail_body));
      return;
    }
    const QString path = request.path;
    const char* name = nullptr;
    if (path == "/cast/meta") name = "meta";
    else if (path == "/cast/view?category=all&forms=0") name = "view_all";
    else if (path == "/cast/view?category=all&forms=1") name = "view_forms";
    else if (path == "/cast/view?category=staff&forms=0") name = "view_staff";
    else if (path == "/cast/profile?id=alder") name = "profile_alder";
    else if (path == "/cast/profile?id=alder%2Fstorm") name = "profile_alder_storm";
    else if (path == "/cast/health") name = "health";
    else if (path == "/cast/composition") name = "composition";
    else if (path == "/cast/whatif") name = "whatif";
    else if (path == "/cast/suggest") name = "suggest";
    else if (path == "/cast/stub") name = "stub";
    else if (path == "/cast/html") name = "html";
    if (name && path == "/cast/meta" && !unlisted.isEmpty()) {
      done(reply(200, meta_without(unlisted)));
    } else if (name) {
      done(reply(200, fixture(name)));
    } else if (path.startsWith("/cast/art?")) {
      done(reply(200, png()));
    } else {
      done(reply(404, fixture("error_unknown")));
    }
  }

  int count(const QString& path) const {
    int n = 0;
    for (const auto& r : asked) n += r.path == path ? 1 : 0;
    return n;
  }

  QJsonObject last_body(const QString& path) const {
    for (auto it = asked.rbegin(); it != asked.rend(); ++it) {
      if (it->path == path) return QJsonDocument::fromJson(it->body).object();
    }
    return {};
  }
};

void press(QWidget* widget, int key) {
  QKeyEvent event(QEvent::KeyPress, key, Qt::NoModifier);
  QApplication::sendEvent(widget, &event);
}

bool bold_row(const QTableWidget* table, const QString& text) {
  for (int row = 0; row < table->rowCount(); ++row) {
    for (int column = 0; column < table->columnCount(); ++column) {
      const auto* item = table->item(row, column);
      if (item && item->text() == text) return item->font().bold();
    }
  }
  return false;
}

void test_loading_and_views(CastWidget& cast, FakeServer& server) {
  cast.reload();
  CHECK(cast.failure() == Failure::None);
  CHECK(server.count("/cast/meta") == 1 && server.count("/cast/view?category=all&forms=0") == 1);
  CHECK(server.count("/cast/health") == 1 && server.count("/cast/composition") == 1);
  CHECK(cast.status_strip()->state() == rp::dashboard::common::ScreenStatusStrip::State::Hidden);
  CHECK(cast.view() && cast.view()->n == 5);
  CHECK(cast.characters()->list()->rowCount() == 5);
  CHECK(cast.lookalikes()->map()->dots().size() == 5);
  CHECK(cast.lookalikes()->matrix()->ordered_ids().size() == 5);
  CHECK(cast.lookalikes()->pairs()->rowCount() > 0);
  CHECK(cast.relations()->graph()->nodes().size() == 2);
  CHECK(cast.relations()->clashes()->rowCount() == 1);
  CHECK(cast.squads()->squads()->topLevelItemCount() == 1);
  CHECK(cast.squads()->wings()->topLevelItemCount() == 2);
  CHECK(cast.health()->issues()->rowCount() == 2);
  CHECK(cast.health()->issues()->item(0, 0)->text() == "error");
  CHECK(cast.health()->locks()->rowCount() == 2);
  CHECK(cast.health()->expressions()->columnCount() == 7);

  // Every view paints at the smallest supported content size.
  for (int i = 0; i < kTabCount; ++i) {
    cast.show_tab(static_cast<Tab>(i));
    QApplication::processEvents();
    CHECK(!cast.grab().isNull());
  }
  CHECK(cast.minimumSizeHint().width() <= 1040 && cast.minimumSizeHint().height() <= 620);
}

void test_selection_everywhere(CastWidget& cast, FakeServer& server) {
  cast.show_tab(Tab::Lookalikes);
  QApplication::processEvents();
  ScatterChart* map = cast.lookalikes()->map();
  CHECK(!map->marks().empty());
  MatrixChart* matrix = cast.lookalikes()->matrix();
  CHECK(!matrix->marks().empty());

  // Keyboard: walk to a mark and highlight it with Space.
  QString picked;
  QObject listener;
  QObject::connect(map, &Chart::character_picked, &listener,
                   [&picked](const QString& id) { picked = id; });
  press(map, Qt::Key_Home);
  press(map, Qt::Key_Space);
  CHECK(!picked.isEmpty() || map->marks().front().ids.size() > 1);

  cast.select_character("alder");
  CHECK(cast.selected_id() == "alder");
  CHECK(map->selected_id() == "alder" && matrix->selected_id() == "alder");
  CHECK(cast.relations()->graph()->selected_id() == "alder");
  CHECK(bold_row(cast.characters()->list(), "Fixture Alder"));
  CHECK(!bold_row(cast.characters()->list(), "Fixture Dune"));
  CHECK(bold_row(cast.lookalikes()->pairs(), "Fixture Alder"));
  CHECK(bold_row(cast.relations()->pairings(), "Fixture Alder"));
  CHECK(bold_row(cast.health()->issues(), "Fixture Alder"));
  int marked = 0;
  for (const auto* item :
       cast.squads()->squads()->findItems("Fixture Alder", Qt::MatchExactly | Qt::MatchRecursive)) {
    marked += item->font(0).bold() ? 1 : 0;
  }
  CHECK(marked > 0);
  // No profile is fetched until it is on screen.
  CHECK(server.count("/cast/profile?id=alder") == 0);
}

void test_profile(CastWidget& cast, FakeServer& server) {
  cast.open_character("alder");
  CHECK(cast.current_tab() == Tab::Characters);
  ProfilePanel* profile = cast.characters()->profile();
  CHECK(server.count("/cast/profile?id=alder") == 1);
  CHECK(profile->profile_id() == "alder");
  CHECK(profile->art_count() == 2 && profile->art_loaded(0) && !profile->art_loaded(1));
  CHECK(server.count("/cast/art?id=alder&index=0") == 1);
  CHECK(server.count("/cast/art?id=alder&index=1") == 0);  // listed as missing
  CHECK(profile->neighbours()->rowCount() == 3);
  CHECK(profile->neighbours()->item(0, 0)->text() == "Fixture Birch");
  CHECK(profile->pairs()->rowCount() == 1 && profile->issues()->rowCount() == 1);
  CHECK(profile->undecided_text().contains("psych.wants"));
  CHECK(profile->traits()->rowCount() > 15);
  CHECK(!cast.grab().isNull());
}

void test_filters_and_links(CastWidget& cast, FakeServer& server) {
  cast.set_category("staff");
  CHECK(server.count("/cast/view?category=staff&forms=0") == 1);
  CHECK(cast.characters()->list()->rowCount() == 2);
  CHECK(cast.health()->issues()->rowCount() == 0);  // the category filter covers health too
  CHECK(cast.designer()->stub_category() == "staff");

  // A link to someone outside the filter widens it; a form turns forms on.
  rp::dashboard::NavigationRequest link{"cast", {{"who", "alder/storm"}}};
  cast.apply_navigation(link);
  CHECK(cast.category() == "all" && cast.include_forms());
  CHECK(cast.current_tab() == Tab::Characters && cast.selected_id() == "alder/storm");
  CHECK(server.count("/cast/profile?id=alder%2Fstorm") == 1);
  CHECK(cast.characters()->profile()->profile_id() == "alder/storm");
  CHECK(cast.characters()->list()->rowCount() == 7);

  link.params["who"] = "not_a_card";
  cast.apply_navigation(link);
  CHECK(cast.selected_id().isEmpty());
  CHECK(cast.characters()->profile()->profile_id().isEmpty());
  CHECK(cast.characters()->profile()->message().contains("not_a_card"));
  cast.set_include_forms(false);
}

// A link can arrive before the first load, or before the card it names is listed.
void test_waiting_links(FakeServer& server) {
  CastWidget fresh;
  fresh.set_transport([&server](const ApiRequest& request, ApiCallback done) {
    server.answer(request, done);
  });
  const rp::dashboard::NavigationRequest link{"cast", {{"who", "alder"}}};
  fresh.apply_navigation(link);
  CHECK(fresh.selected_id().isEmpty());
  server.unlisted = "alder";
  fresh.reload();
  CHECK(fresh.selected_id().isEmpty());
  CHECK(fresh.characters()->profile()->message().contains("alder"));
  server.unlisted.clear();
  fresh.reload();
  CHECK(fresh.selected_id() == "alder");
  CHECK(fresh.characters()->profile()->profile_id() == "alder");
  // Once the user has picked someone else, a reload leaves their choice alone.
  server.unlisted = "alder";
  fresh.apply_navigation(link);
  fresh.reload();
  fresh.select_character("birch");
  server.unlisted.clear();
  fresh.reload();
  CHECK(fresh.selected_id() == "birch");
}

void test_designer(CastWidget& cast, FakeServer& server) {
  cast.show_tab(Tab::Designer);
  DesignerView* designer = cast.designer();
  designer->set_trait("stats.hair_colour", "silver");
  designer->set_trait("stats.features", QJsonArray{"glasses"});
  designer->set_trait("squad", 1);
  designer->flush_whatif();
  const QJsonObject whatif = server.last_body("/cast/whatif");
  const QJsonObject traits = whatif.value("traits").toObject();
  CHECK(traits.value("stats.hair_colour").toString() == "silver");
  CHECK(traits.value("stats.features").toArray() == QJsonArray{"glasses"});
  CHECK(traits.value("squad").isDouble());  // numbers stay numbers
  CHECK(whatif.value("category").toString() == "all" && whatif.value("forms").isBool());
  CHECK(designer->neighbours()->rowCount() == 4);
  CHECK(designer->whatif_summary().contains("Joins crowds"));

  designer->request_suggestions();
  CHECK(server.last_body("/cast/suggest").value("seed").toInt(-1) == 0);
  CHECK(server.last_body("/cast/suggest").value("count").toInt() == 3);
  CHECK(server.last_body("/cast/suggest").value("fixed").toObject() == designer->traits());
  designer->reroll();
  CHECK(designer->seed() == 1 && server.last_body("/cast/suggest").value("seed").toInt() == 1);
  CHECK(designer->suggestion_tree()->topLevelItemCount() == 3);

  designer->copy_stub();
  CHECK(server.last_body("/cast/stub").value("category").toString() == designer->stub_category());
  CHECK(!server.last_body("/cast/stub").value("traits").toObject().isEmpty());
  CHECK(QApplication::clipboard()->text().startsWith("---\nversion:"));
  CHECK(designer->status().contains("copied"));

  designer->use_suggestion();
  CHECK(designer->traits().value("stats.hair_colour").toString() == "silver");
  CHECK(designer->traits().size() > 5);

  QString opened;
  cast.set_opener([&opened](const QString& path) {
    opened = path;
    return true;
  });
  cast.open_html_explorer();
  CHECK(opened == "/fixture-repo/temp/character_stats/character_stats.html");
  CHECK(server.count("/cast/html") == 1 && server.last_body("/cast/html").isEmpty());
}

void test_failures(CastWidget& cast, FakeServer& server) {
  server.fail_status = 422;
  server.fail_body = fixture("error_invalid_cards");
  cast.reload();
  CHECK(cast.failure() == Failure::InvalidCards);
  CHECK(cast.notice_problems().size() == 2);

  server.fail_status = 404;
  server.fail_body = "{\"error\": \"not found\"}";
  cast.reload();
  CHECK(cast.failure() == Failure::ServerTooOld);
  CHECK(cast.notice_title().contains("too old") && cast.notice_problems().isEmpty());

  server.fail_status = 503;
  server.fail_body = fixture("error_missing_dependency");
  cast.reload();
  CHECK(cast.failure() == Failure::MissingDependency);

  server.fail_status = 0;
  server.fail_body.clear();
  cast.reload();
  CHECK(cast.failure() == Failure::Unreachable);
  CHECK(cast.status_strip()->state() == rp::dashboard::common::ScreenStatusStrip::State::Error);

  server.fail_status = -1;
  auto* retry = cast.findChild<QPushButton*>("cast_retry");
  CHECK(retry != nullptr);
  if (retry) retry->click();
  CHECK(cast.failure() == Failure::None && cast.notice_title().isEmpty());
}

void test_screen_registration() {
  CastScreen screen;
  CHECK(screen.descriptor().id == "cast" && screen.descriptor().label == "Cast");
  CHECK(screen.descriptor().group == "Command & Telemetry");
  CHECK(screen.commands().size() >= 12 && !screen.shortcuts().empty());
  delete screen.widget();
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  FakeServer server;
  CastWidget cast;
  cast.set_transport([&server](const ApiRequest& request, ApiCallback done) {
    server.answer(request, done);
  });
  cast.resize(1060, 620);  // the content area of a 1280x720 window
  cast.show();

  test_loading_and_views(cast, server);
  test_selection_everywhere(cast, server);
  test_profile(cast, server);
  test_filters_and_links(cast, server);
  test_designer(cast, server);
  test_failures(cast, server);
  test_waiting_links(server);
  test_screen_registration();

  if (g_failures) {
    std::cerr << g_failures << " check(s) failed\n";
    return 1;
  }
  std::cout << "cast_gui_smoke_test: all checks passed\n";
  return 0;
}
