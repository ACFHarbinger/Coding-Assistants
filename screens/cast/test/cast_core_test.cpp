// Model tests over replies captured from the statistics service (see cast_fixtures.hpp).

#include <QJsonArray>
#include <QJsonDocument>

#include <iostream>

#include "cast_fixtures.hpp"
#include "dashboard/screens/cast/cast_model.hpp"
#include "dashboard/screens/cast/cast_reply.hpp"

using namespace rp::dashboard::cast;
using cast_test::fixture;

namespace {

int g_failures = 0;

void check(bool ok, const char* what, int line) {
  if (ok) return;
  std::cerr << "FAIL [line " << line << "]: " << what << "\n";
  ++g_failures;
}

#define CHECK(cond) check((cond), #cond, __LINE__)

QJsonObject data(const char* name) {
  const Reply reply = read_reply(200, fixture(name), {});
  if (!reply.ok()) qFatal("fixture %s is not an ok reply", name);
  return reply.data;
}

void test_meta() {
  const Meta meta = parse_meta(data("meta"));
  CHECK(meta.cards == 5 && meta.forms == 2);
  CHECK((meta.categories == QStringList{"playable", "staff", "boss"}));
  CHECK(meta.category_order().size() == 6 && meta.category_order().indexOf("boss") == 4);
  CHECK(meta.characters.size() == 5 && meta.characters.front().id == "alder");
  CHECK(meta.field("stats.features") && meta.field("stats.features")->kind == "multi");
  CHECK(meta.field("squad") && meta.field("squad")->values.first().isDouble());
  CHECK(meta.swatches.value("black") == "#1c1c1e");
}

void test_view() {
  const View view = parse_view(data("view_all"));
  CHECK(view.n == 5 && view.records.size() == 5);
  CHECK(view.by_category.value("playable") == 2 && view.by_category.value("boss") == 1);
  CHECK(view.label("alder") == "Fixture Alder" && view.label("nobody") == "nobody");
  CHECK(!view.counts.empty() && !view.coverage.empty() && !view.diversity.empty());
  CHECK(view.ages.size() == 9);
  CHECK(view.matrix_ids.size() == 5 && view.matrix.size() == 5 && view.matrix[0].size() == 5);
  CHECK(!view.matrix[0][0].has_value());
  CHECK(!view.closest.empty() && view.closest.front().a == "alder" &&
        view.closest.front().b == "birch" && view.closest.front().flagged);
  CHECK(view.map.size() == 5 && view.cluster_order.size() == 5);
  CHECK(view.edges.size() == 1 && view.edges.front().gate == "First Light" &&
        view.edges.front().mirrored && view.unpaired.size() == 3);
  CHECK(!view.clashes.empty() && view.clashes.front().shared_named.contains("jet black"));
  CHECK(view.tbd_total > 0 && !view.take.empty() && !view.avoid.empty());
  CHECK(view.rarity.contains("dune"));

  const View forms = parse_view(data("view_forms"));
  CHECK(forms.n == 7 && forms.record("alder/storm") && forms.record("alder/storm")->base_id ==
                                                           "alder");
  const View staff = parse_view(data("view_staff"));
  CHECK(staff.n == 2 && staff.by_category.size() == 1 && staff.by_category.contains("staff"));
}

void test_profile() {
  const Profile profile = parse_profile(data("profile_alder"));
  CHECK(profile.id == "alder" && profile.category == "playable" && profile.file == "alder.md");
  CHECK(profile.forms.size() == 1 && profile.forms.front().id == "alder/storm");
  CHECK(!profile.neighbours.empty() && profile.neighbours.front().id == "birch");
  CHECK(profile.neighbours.front().shared.contains("hair colour: black"));
  CHECK(profile.neighbours.front().contexts.contains("paired"));
  CHECK(profile.art && profile.art->locks.size() == 2 && profile.art->locks[0].state == "ok" &&
        profile.art->locks[1].state == "missing");
  CHECK(profile.issues.size() == 1 && profile.issues.front().code == "lock_missing");
  CHECK(profile.pairs.size() == 1 && profile.pairs.front().with == "birch");
  CHECK(profile.undecided_known && profile.undecided.contains("psych.wants"));
  CHECK(profile.rarity_bits.has_value());

  bool has_hair = false;
  bool has_art = false;
  for (const auto& [path, value] : card_traits(profile.card)) {
    has_hair = has_hair || (path == "stats.hair_colour" && value.toString() == "black");
    has_art = has_art || path.startsWith("art") || path == "romance.pairs";
  }
  CHECK(has_hair && !has_art);
  const Profile storm = parse_profile(data("profile_alder_storm"));
  CHECK(storm.id == "alder/storm");
  CHECK(!storm.undecided_known);  // the service sends no list for a form
}

void test_health_and_composition() {
  const Health health = parse_health(data("health"));
  CHECK(health.errors == 1 && health.warnings == 1 && health.locks == 2 && health.locks_ok == 1);
  CHECK(health.issues.size() == 2 && health.issues.front().severity == "error");
  CHECK(health.art.size() == 5 && health.expressions.size() == 6);
  CHECK(health.art.front().expressions_missing.size() == 5);

  const Composition composition = parse_composition(data("composition"));
  CHECK(composition.squads.size() == 1 && composition.squads.front().squad == "1");
  CHECK(composition.squads.front().members.size() == 2);
  const KitField& role = composition.squads.front().fields.front();
  CHECK(role.held.size() == 1 && role.held.front().value == "striker" &&
        role.held.front().ids.size() == 2 && role.missing.contains("tank"));
  CHECK(composition.wings.size() == 2 &&
        composition.wings.back().residents_without_card == QStringList{"stranger"});
}

void test_designer_replies() {
  const Sketch sketch = parse_sketch(data("whatif"));
  CHECK(sketch.neighbours.size() == 4 && sketch.neighbours.front().id == "alder");
  CHECK(sketch.neighbours.front().shared.contains("build: slim"));
  CHECK(!sketch.adds_to_crowded.empty() && sketch.total_gain < 0 && !sketch.score);
  const Suggestions suggestions = parse_suggestions(data("suggest"));
  CHECK(suggestions.seed == 4 && suggestions.sketches.size() == 3);
  CHECK(suggestions.sketches.front().score.has_value());
  CHECK(suggestions.sketches.front().traits.value("stats.hair_colour").toString() == "silver");
  CHECK(data("stub").value("markdown").toString().startsWith("---\n"));
}

void test_failures() {
  const Reply unreachable = read_reply(0, {}, "Connection refused");
  CHECK(unreachable.failure == Failure::Unreachable && unreachable.message == "Connection refused");
  // An old server answers an unknown route with its own body, not the service envelope.
  CHECK(read_reply(404, "{\"error\": \"not found\"}", {}).failure == Failure::ServerTooOld);
  CHECK(read_reply(404, "", {}).failure == Failure::ServerTooOld);
  const Reply unknown = read_reply(404, fixture("error_unknown"), {});
  CHECK(unknown.failure == Failure::NotFound && unknown.message.contains("nobody"));
  CHECK(read_reply(400, fixture("error_unknown"), {}).failure == Failure::BadRequest);
  const Reply invalid = read_reply(422, fixture("error_invalid_cards"), {});
  CHECK(invalid.failure == Failure::InvalidCards && invalid.problems.size() == 2 &&
        invalid.problems.front().startsWith("flint.md"));
  const Reply missing = read_reply(503, fixture("error_missing_dependency"), {});
  CHECK(missing.failure == Failure::MissingDependency && missing.message.contains("yaml"));
  CHECK(read_reply(401, "{\"error\": \"unauthorised\"}", {}).failure == Failure::Unauthorized);
  CHECK(read_reply(500, "oops", {}).failure == Failure::Server);
  CHECK(read_reply(200, "{\"ok\": true, \"contract\": 2, \"data\": {}}", {}).failure ==
        Failure::Contract);
}

void test_requests_and_text() {
  CHECK(view_path("all", false) == "/cast/view?category=all&forms=0");
  CHECK(view_path("staff", true) == "/cast/view?category=staff&forms=1");
  CHECK(profile_path("alder/storm") == "/cast/profile?id=alder%2Fstorm");
  CHECK(art_path("alder", 1) == "/cast/art?id=alder&index=1");
  CHECK(art_path("alder", 1, true) == "/cast/art?id=alder&index=1&safe=1");
  const QJsonObject traits{{"stats.build", "slim"}};
  CHECK(whatif_body(traits, "all", true).value("forms").toBool());
  CHECK(suggest_body(traits, 3, 4, "staff", false).value("fixed").toObject() == traits);
  CHECK(suggest_body(traits, 3, 4, "staff", false).value("seed").toInt() == 4);
  CHECK(stub_body(traits, "boss").value("category").toString() == "boss");

  CHECK(field_label("stats.hair_colour") == "hair colour");
  CHECK(is_colour_field("stats.hair_colour") && is_colour_field("stats.palette_main"));
  CHECK(!is_colour_field("stats.build"));
  CHECK(field_label("art.status") == "art status");
  CHECK(value_text(QJsonValue()) == "TBD" && value_text(QJsonArray{}) == "none");
  CHECK(value_text(QJsonArray{"a", "b"}) == "a, b" && value_text(2) == "2");
  const QMap<QString, QString> swatches{{"black", "#000000"}, {"blue", "#0000ff"}};
  CHECK(swatch_for("blue-black", swatches) == "#000000");
  CHECK(swatch_for("auburn", swatches).isEmpty());
  CHECK(matches_selection("alder", "alder") && matches_selection("alder", "alder/storm"));
  CHECK(matches_selection("alder/storm", "alder") && !matches_selection("alder/storm",
                                                                        "alder/calm"));
  CHECK(!matches_selection("", "alder") && !matches_selection("alder", "birch"));
}

// stub_picked is the service's stub for a sheet with squad, wing and a trait of every group.
void test_traits_the_stub_leaves_out() {
  const QString markdown = data("stub_picked").value("markdown").toString();
  const QJsonObject traits{{"squad", 1},
                           {"wing", "command"},
                           {"species", "human"},
                           {"apparent_age", "30s"},
                           {"stats.build", "slim"},
                           {"stats.hair_colour", "silver"},
                           {"stats.features", QJsonArray{"glasses"}},
                           {"abilities.element", "physical"},
                           {"personality.archetype", "kuudere"}};
  CHECK((traits_not_in_stub(markdown, traits) == QStringList{"squad", "wing"}));
  CHECK(traits_not_in_stub(markdown, {}).isEmpty());
  CHECK((traits_not_in_stub(markdown, {{"stats.eye_colour", "blue"}}) ==
         QStringList{"stats.eye_colour"}));  // written as null
}

}  // namespace

int main() {
  test_meta();
  test_view();
  test_profile();
  test_health_and_composition();
  test_designer_replies();
  test_failures();
  test_requests_and_text();
  test_traits_the_stub_leaves_out();
  if (g_failures) {
    std::cerr << g_failures << " check(s) failed\n";
    return 1;
  }
  std::cout << "cast_core_tests: all checks passed\n";
  return 0;
}
