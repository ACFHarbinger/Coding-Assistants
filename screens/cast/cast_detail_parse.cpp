// Profile, health, composition and designer replies (see cast_model.hpp).

#include "dashboard/screens/cast/cast_model.hpp"

#include "dashboard/screens/cast/cast_parse_common.hpp"

namespace rp::dashboard::cast {

using namespace detail;

namespace {

ArtRow art_row(const QJsonObject& a) {
  ArtRow out;
  out.id = str(a, "id");
  out.label = str(a, "label");
  out.category = str(a, "category");
  out.status = str(a, "status");
  out.tier = str(a, "tier");
  for (const auto& l : objects(a, "locks")) {
    const QJsonValue take = l.value(QStringLiteral("take"));
    out.locks.push_back({str(l, "path"), str(l, "form"), str(l, "expression"),
                         take.isNull() ? QString() : value_text(take), str(l, "state")});
  }
  out.expressions = strings(a.value(QStringLiteral("expressions")));
  out.expressions_missing = strings(a.value(QStringLiteral("expressions_missing")));
  return out;
}

Issue issue(const QJsonObject& i) {
  return {str(i, "severity"), str(i, "code"), str(i, "id"), str(i, "label"), str(i, "message")};
}

// Profile neighbours carry per-feature detail; what-if neighbours carry ready-made lines.
Neighbour neighbour(const QJsonObject& n) {
  Neighbour out;
  out.id = str(n, "id");
  out.label = str(n, "label");
  out.score = number(n, "score");
  out.contexts = strings(n.value(QStringLiteral("contexts")));
  out.shared = strings(n.value(QStringLiteral("shared")));
  for (const auto& f : objects(n, "features")) {
    const SharedFeature feature = shared_feature(f);
    if (!feature.shared.isEmpty()) {
      out.shared << feature.name + QStringLiteral(": ") +
                        feature.shared.join(QStringLiteral(", "));
    }
  }
  return out;
}

std::vector<CharacterRef> characters(const QJsonObject& o, const char* key) {
  std::vector<CharacterRef> out;
  for (const auto& c : objects(o, key)) out.push_back(character(c));
  return out;
}

std::vector<TraitValue> trait_values(const QJsonObject& o, const char* key) {
  std::vector<TraitValue> out;
  for (const auto& t : objects(o, key)) {
    out.push_back({str(t, "path"), value_text(t.value(QStringLiteral("value")))});
  }
  return out;
}

}  // namespace

Profile parse_profile(const QJsonObject& data) {
  Profile out;
  out.id = str(data, "id");
  out.label = str(data, "label");
  out.category = str(data, "category");
  out.file = str(data, "file");
  out.card = obj(data, "card");
  for (const auto& f : objects(data, "forms")) {
    out.forms.push_back({str(f, "id"), str(f, "label"), str(f, "kind")});
  }
  for (const auto& n : objects(data, "neighbours")) out.neighbours.push_back(neighbour(n));
  const QJsonObject rarity = obj(data, "rarity");
  out.rarity_bits = maybe_number(rarity, "bits");
  const QJsonObject rarest = obj(rarity, "rarest");
  if (!rarest.isEmpty()) {
    out.rarest = field_label(str(rarest, "path")) + QStringLiteral(": ") +
                 value_text(rarest.value(QStringLiteral("value")));
  }
  out.undecided_known = data.value(QStringLiteral("undecided")).isObject();
  const QJsonObject undecided = obj(data, "undecided");
  out.undecided = strings(undecided.value(QStringLiteral("null")));
  out.open_with_value = strings(undecided.value(QStringLiteral("open_with_value")));
  if (data.value(QStringLiteral("art")).isObject()) out.art = art_row(obj(data, "art"));
  for (const auto& i : objects(data, "issues")) out.issues.push_back(issue(i));
  for (const auto& p : objects(obj(out.card, "romance"), "pairs")) {
    out.pairs.push_back({str(p, "with"), str(p, "gate"), str(p, "status")});
  }
  return out;
}

Health parse_health(const QJsonObject& data) {
  Health out;
  for (const auto& i : objects(data, "issues")) out.issues.push_back(issue(i));
  out.errors = integer(data, "errors");
  out.warnings = integer(data, "warnings");
  out.locks = integer(data, "locks");
  out.locks_ok = integer(data, "locks_ok");
  for (const auto& a : objects(data, "art")) out.art.push_back(art_row(a));
  out.expressions = strings(data.value(QStringLiteral("expressions")));
  return out;
}

Composition parse_composition(const QJsonObject& data) {
  Composition out;
  for (const auto& s : objects(data, "squads")) {
    Squad squad;
    squad.squad = value_text(s.value(QStringLiteral("squad")));
    squad.members = characters(s, "members");
    for (const auto& f : objects(s, "fields")) {
      KitField kit;
      kit.path = str(f, "path");
      const QJsonObject held = obj(f, "held");
      for (auto it = held.begin(); it != held.end(); ++it) {
        kit.held.push_back({it.key(), strings(it.value())});
      }
      kit.undecided = strings(f.value(QStringLiteral("undecided")));
      kit.missing = strings(f.value(QStringLiteral("missing")));
      squad.fields.push_back(std::move(kit));
    }
    out.squads.push_back(std::move(squad));
  }
  for (const auto& w : objects(data, "wings")) {
    out.wings.push_back({str(w, "id"), str(w, "name"), characters(w, "cards"),
                         strings(w.value(QStringLiteral("residents"))),
                         strings(w.value(QStringLiteral("residents_without_card")))});
  }
  return out;
}

Sketch parse_sketch(const QJsonObject& data) {
  Sketch out;
  out.score = maybe_number(data, "score");
  out.traits = obj(data, "traits");
  for (const auto& n : objects(data, "neighbours")) out.neighbours.push_back(neighbour(n));
  for (const auto& d : objects(data, "diversity")) {
    out.diversity.push_back(
        {str(d, "path"), number(d, "before"), number(d, "after"), number(d, "delta")});
  }
  out.fills_gaps = trait_values(data, "fills_gaps");
  out.adds_to_crowded = trait_values(data, "adds_to_crowded");
  out.total_gain = number(data, "total_gain");
  return out;
}

Suggestions parse_suggestions(const QJsonObject& data) {
  Suggestions out;
  out.seed = integer(data, "seed");
  for (const auto& s : objects(data, "suggestions")) out.sketches.push_back(parse_sketch(s));
  return out;
}

}  // namespace rp::dashboard::cast
