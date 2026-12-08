#include "dashboard/screens/cast/cast_model.hpp"

#include <QSet>

#include "dashboard/screens/cast/cast_parse_common.hpp"

namespace rp::dashboard::cast {

using namespace detail;

const Field* Meta::field(const QString& path) const {
  for (const auto& f : fields) {
    if (f.path == path) return &f;
  }
  return nullptr;
}

QStringList Meta::category_order() const {
  QStringList out;
  if (const Field* f = field(QStringLiteral("category"))) {
    for (const auto& v : f->values) out << v.toString();
  }
  for (const auto& c : categories) {
    if (!out.contains(c)) out << c;
  }
  return out;
}

const Record* View::record(const QString& id) const {
  for (const auto& r : records) {
    if (r.id == id) return &r;
  }
  return nullptr;
}

QString View::label(const QString& id) const {
  const Record* r = record(id);
  return r ? r->label : id;
}

Meta parse_meta(const QJsonObject& data) {
  Meta out;
  out.schema = str(data, "schema");
  out.categories = strings(data.value(QStringLiteral("categories")));
  out.cards = integer(data, "cards");
  out.forms = integer(data, "forms");
  for (const auto& f : objects(data, "fields")) {
    out.fields.push_back({str(f, "path"), str(f, "kind"), arr(f, "values")});
  }
  const QJsonObject swatches = obj(data, "swatches");
  for (auto it = swatches.begin(); it != swatches.end(); ++it) {
    out.swatches.insert(it.key(), it.value().toString());
  }
  for (const auto& c : objects(data, "characters")) out.characters.push_back(character(c));
  return out;
}

namespace {

ValueCount value_count(const QJsonObject& row) {
  ValueCount out;
  out.value = value_text(row.value(QStringLiteral("value")));
  out.count = integer(row, "count");
  out.by_category = int_map(obj(row, "by_category"));
  out.ids = strings(row.value(QStringLiteral("ids")));
  return out;
}

LookPair look_pair(const QJsonObject& p) {
  LookPair out;
  out.a = str(p, "a");
  out.b = str(p, "b");
  out.a_label = str(p, "a_label");
  out.b_label = str(p, "b_label");
  out.score = number(p, "score");
  out.contexts = strings(p.value(QStringLiteral("contexts")));
  for (const auto& f : objects(p, "features")) out.features.push_back(shared_feature(f));
  out.flagged = flag(p, "flagged");
  return out;
}

Listing listing(const QJsonObject& l) { return {str(l, "from"), str(l, "to"), str(l, "gate")}; }

void parse_counts(const QJsonObject& view, View* out) {
  const QJsonObject counts = obj(view, "counts");
  for (auto it = counts.begin(); it != counts.end(); ++it) {
    const QJsonObject c = it.value().toObject();
    FieldCounts fc;
    fc.path = str(c, "path");
    fc.kind = str(c, "kind");
    fc.n = integer(c, "n");
    fc.decided = integer(c, "decided");
    for (const auto& row : objects(c, "values")) fc.values.push_back(value_count(row));
    fc.tbd = value_count(obj(c, "tbd"));
    fc.unset = value_count(obj(c, "unset"));
    out->counts.push_back(std::move(fc));
  }
  const QJsonObject coverage = obj(view, "coverage");
  for (auto it = coverage.begin(); it != coverage.end(); ++it) {
    const QJsonObject c = it.value().toObject();
    Coverage cov;
    cov.path = str(c, "path");
    cov.judged = flag(c, "judged");
    for (const auto& gap : arr(c, "gaps")) cov.gaps << value_text(gap);
    for (const auto& row : objects(c, "crowded")) {
      cov.crowded.push_back({value_text(row.value(QStringLiteral("value"))), integer(row, "count"),
                             number(row, "share")});
    }
    out->coverage.push_back(std::move(cov));
  }
  for (const auto& d : objects(view, "diversity")) {
    out->diversity.push_back({str(d, "path"), maybe_number(d, "score"), integer(d, "decided"),
                              integer(d, "possible"), integer(d, "used")});
  }
}

void parse_relations(const QJsonObject& view, View* out) {
  const QJsonObject look = obj(view, "lookalikes");
  out->matrix_ids = strings(look.value(QStringLiteral("ids")));
  out->matrix_labels = strings(look.value(QStringLiteral("labels")));
  for (const auto& row : arr(look, "matrix")) {
    std::vector<std::optional<double>> cells;
    for (const auto& cell : row.toArray()) {
      cells.push_back(cell.isDouble() ? std::optional<double>(cell.toDouble()) : std::nullopt);
    }
    out->matrix.push_back(std::move(cells));
  }
  for (const auto& p : objects(look, "closest")) out->closest.push_back(look_pair(p));
  for (const auto& p : objects(look, "flagged")) out->flagged.push_back(look_pair(p));
  out->skipped_pairs = integer(look, "skipped");

  const QJsonObject map = obj(view, "map");
  for (const auto& p : objects(map, "points")) {
    out->map.push_back({str(p, "id"), number(p, "x"), number(p, "y")});
  }
  out->explained = maybe_number(map, "explained");
  out->cluster_order = strings(obj(view, "clusters").value(QStringLiteral("order")));

  for (const auto& c : objects(obj(view, "palettes"), "clashes")) {
    out->clashes.push_back({str(c, "a"), str(c, "b"), str(c, "a_label"), str(c, "b_label"),
                            strings(c.value(QStringLiteral("where"))),
                            strings(c.value(QStringLiteral("shared_named"))),
                            str(c, "same_main")});
  }
  const QJsonObject romance = obj(view, "romance");
  for (const auto& n : objects(romance, "nodes")) {
    out->nodes.push_back({str(n, "id"), str(n, "label"), str(n, "category"), integer(n, "degree")});
  }
  for (const auto& e : objects(romance, "edges")) {
    out->edges.push_back({str(e, "a"), str(e, "b"), str(e, "a_label"), str(e, "b_label"),
                          str(e, "gate"), str(e, "status"), flag(e, "mirrored"),
                          flag(e, "gate_match")});
  }
  out->unpaired = strings(romance.value(QStringLiteral("unpaired")));
  for (const auto& l : objects(romance, "one_sided")) out->one_sided.push_back(listing(l));
  for (const auto& l : objects(romance, "missing_targets")) {
    out->missing_targets.push_back(listing(l));
  }
}

}  // namespace

View parse_view(const QJsonObject& data) {
  const QJsonObject view = obj(data, "view");
  View out;
  out.n = integer(view, "n");
  out.by_category = int_map(obj(view, "by_category"));
  for (const auto& r : objects(data, "records")) {
    out.records.push_back({str(r, "id"), str(r, "base_id"), str(r, "label"), str(r, "category"),
                           str(r, "form"), obj(r, "values")});
  }
  parse_counts(view, &out);
  const QJsonObject age = obj(view, "age");
  for (const auto& b : objects(age, "bands")) {
    out.ages.push_back({str(b, "label"), integer(b, "count"), integer(b, "estimated"),
                        int_map(obj(b, "by_category")),
                        strings(b.value(QStringLiteral("ids")))});
  }
  parse_relations(view, &out);
  out.tbd_total = integer(obj(view, "tbd"), "total");
  const QJsonObject next = obj(view, "design_next");
  for (const auto& t : objects(next, "take")) {
    out.take.push_back({str(t, "path"), arr(t, "values"), number(t, "gain"),
                        maybe_number(t, "diversity"), flag(t, "unused")});
  }
  for (const auto& a : objects(next, "avoid")) {
    out.avoid.push_back({str(a, "path"), value_text(a.value(QStringLiteral("value"))),
                         integer(a, "count"), number(a, "share")});
  }
  out.empty_age_bands = strings(next.value(QStringLiteral("empty_age_bands")));
  for (const auto& r : objects(view, "rarity")) out.rarity.insert(str(r, "id"), number(r, "bits"));
  return out;
}

QString field_label(const QString& path) {
  QString out = path.startsWith(QStringLiteral("art.")) ? path
                                                        : path.section(QLatin1Char('.'), -1);
  out.replace(QLatin1Char('_'), QLatin1Char(' '));
  out.replace(QLatin1Char('.'), QLatin1Char(' '));
  return out;
}

QString value_text(const QJsonValue& value) {
  switch (value.type()) {
    case QJsonValue::String:
      return value.toString();
    case QJsonValue::Double:
      return QString::number(value.toDouble(), 'g', 12);
    case QJsonValue::Bool:
      return value.toBool() ? QStringLiteral("yes") : QStringLiteral("no");
    case QJsonValue::Array: {
      QStringList parts;
      for (const auto& item : value.toArray()) {
        if (item.isObject()) {
          QStringList fields;
          const QJsonObject o = item.toObject();
          for (auto it = o.begin(); it != o.end(); ++it) {
            fields << it.key() + QStringLiteral(": ") + value_text(it.value());
          }
          parts << fields.join(QStringLiteral(", "));
        } else {
          parts << value_text(item);
        }
      }
      return parts.isEmpty() ? QStringLiteral("none") : parts.join(QStringLiteral(", "));
    }
    case QJsonValue::Null:
      return QStringLiteral("TBD");
    default:
      return QString();
  }
}

bool is_colour_field(const QString& path) {
  return path.contains(QStringLiteral("colour")) || path.contains(QStringLiteral("palette"));
}

QString swatch_for(const QString& word, const QMap<QString, QString>& swatches) {
  const QString lower = word.toLower();
  QString best;
  for (auto it = swatches.begin(); it != swatches.end(); ++it) {
    if (it.key().size() > best.size() && lower.contains(it.key())) best = it.key();
  }
  return best.isEmpty() ? QString() : swatches.value(best);
}

QStringList traits_not_in_stub(const QString& markdown, const QJsonObject& traits) {
  // The front matter is block-style YAML at most two levels deep: "key:" or "  key: value".
  QSet<QString> written;
  QString group;
  int fences = 0;
  for (const QString& line : markdown.split(QLatin1Char('\n'))) {
    if (line == QStringLiteral("---")) {
      if (++fences == 2) break;
      continue;
    }
    const int colon = static_cast<int>(line.indexOf(QLatin1Char(':')));
    const QString key = line.left(colon).trimmed();
    if (colon < 0 || key.startsWith(QLatin1Char('-'))) continue;
    const bool nested = line.startsWith(QLatin1Char(' '));
    if (!nested) group = key;
    if (line.mid(colon + 1).trimmed() == QStringLiteral("null")) continue;
    written.insert(nested ? group + QLatin1Char('.') + key : key);
  }
  QStringList out;
  for (const QString& path : traits.keys()) {
    if (!written.contains(path)) out << path;
  }
  return out;
}

QString base_id_of(const QString& id) { return id.section(QLatin1Char('/'), 0, 0); }

bool matches_selection(const QString& selected, const QString& id) {
  if (selected.isEmpty() || id.isEmpty()) return false;
  return selected == id || selected == base_id_of(id) || base_id_of(selected) == id;
}

std::vector<std::pair<QString, QJsonValue>> card_traits(const QJsonObject& card) {
  // The header shows the identity fields; art, forms and pairings have their own sections.
  static const QSet<QString> skip = {"version", "id", "name", "category", "art", "forms",
                                     "romance.pairs"};
  static const QStringList groups = {"stats",    "physical",    "abilities", "personality",
                                     "preferences", "psych",     "romance"};
  std::vector<std::pair<QString, QJsonValue>> out;
  QStringList top = card.keys();
  for (const auto& key : top) {
    if (skip.contains(key) || groups.contains(key)) continue;
    out.emplace_back(key, card.value(key));
  }
  for (const auto& group : groups) {
    const QJsonObject o = card.value(group).toObject();
    for (auto it = o.begin(); it != o.end(); ++it) {
      const QString path = group + QLatin1Char('.') + it.key();
      if (!skip.contains(path)) out.emplace_back(path, it.value());
    }
  }
  return out;
}

}  // namespace rp::dashboard::cast
