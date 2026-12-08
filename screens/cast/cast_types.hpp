#pragma once

// Plain data of the /cast replies. Field names follow the JSON of
// dashboard/tools/statistics/charstats/service.py.

#include <QJsonArray>
#include <QJsonObject>
#include <QMap>
#include <QString>
#include <QStringList>

#include <optional>
#include <vector>

namespace rp::dashboard::cast {

struct Field {
  QString path;
  QString kind;  // "enum", "multi" or "tags"
  QJsonArray values;
};

struct CharacterRef {
  QString id;
  QString label;
  QString category;
};

struct Meta {
  QString schema;
  QStringList categories;  // categories that have at least one card
  int cards = 0;
  int forms = 0;
  std::vector<Field> fields;
  QMap<QString, QString> swatches;  // colour word -> "#rrggbb"
  std::vector<CharacterRef> characters;

  const Field* field(const QString& path) const;
  // Every category the schema allows, so a colour never moves when one is filtered out.
  QStringList category_order() const;
};

struct Record {
  QString id;
  QString base_id;
  QString label;
  QString category;
  QString form;
  QJsonObject values;
};

struct SharedFeature {
  QString name;
  double match = 0.0;
  QStringList shared;
};

struct LookPair {
  QString a;
  QString b;
  QString a_label;
  QString b_label;
  double score = 0.0;
  QStringList contexts;
  std::vector<SharedFeature> features;
  bool flagged = false;
};

struct ValueCount {
  QString value;
  int count = 0;
  QMap<QString, int> by_category;
  QStringList ids;
};

struct FieldCounts {
  QString path;
  QString kind;
  int n = 0;
  int decided = 0;
  std::vector<ValueCount> values;
  ValueCount tbd;
  ValueCount unset;
};

struct Crowd {
  QString value;
  int count = 0;
  double share = 0.0;
};

struct Coverage {
  QString path;
  bool judged = false;
  QStringList gaps;
  std::vector<Crowd> crowded;
};

struct Diversity {
  QString path;
  std::optional<double> score;  // empty when too few have decided the field
  int decided = 0;
  int possible = 0;
  int used = 0;
};

struct AgeBand {
  QString label;
  int count = 0;
  int estimated = 0;
  QMap<QString, int> by_category;
  QStringList ids;
};

struct Take {
  QString path;
  QJsonArray values;
  double gain = 0.0;
  std::optional<double> diversity;
  bool unused = false;
};

struct Avoid {
  QString path;
  QString value;
  int count = 0;
  double share = 0.0;
};

struct MapPoint {
  QString id;
  double x = 0.0;
  double y = 0.0;
};

struct PaletteClash {
  QString a;
  QString b;
  QString a_label;
  QString b_label;
  QStringList where;
  QStringList shared_named;
  QString same_main;
};

struct RomanceNode {
  QString id;
  QString label;
  QString category;
  int degree = 0;
};

struct RomanceEdge {
  QString a;
  QString b;
  QString a_label;
  QString b_label;
  QString gate;
  QString status;
  bool mirrored = false;
  bool gate_match = true;
};

struct Listing {  // a pairing listed on one card only, or naming a card that does not exist
  QString from;
  QString to;
  QString gate;
};

struct View {
  int n = 0;
  QMap<QString, int> by_category;
  std::vector<Record> records;
  std::vector<FieldCounts> counts;
  std::vector<Coverage> coverage;
  std::vector<Diversity> diversity;  // lowest score first, as sent
  std::vector<AgeBand> ages;
  QStringList matrix_ids;
  QStringList matrix_labels;
  std::vector<std::vector<std::optional<double>>> matrix;
  std::vector<LookPair> closest;
  std::vector<LookPair> flagged;
  int skipped_pairs = 0;
  std::vector<MapPoint> map;
  std::optional<double> explained;
  QStringList cluster_order;
  std::vector<PaletteClash> clashes;
  std::vector<RomanceNode> nodes;
  std::vector<RomanceEdge> edges;
  QStringList unpaired;
  std::vector<Listing> one_sided;
  std::vector<Listing> missing_targets;
  int tbd_total = 0;
  std::vector<Take> take;
  std::vector<Avoid> avoid;
  QStringList empty_age_bands;  // the ones worth designing for
  QMap<QString, double> rarity;

  const Record* record(const QString& id) const;
  QString label(const QString& id) const;  // the id itself when it is not in this view
};

struct ArtLock {
  QString path;
  QString form;
  QString expression;
  QString take;
  QString state;  // ok, changed, unhashed, missing, outside
};

struct ArtRow {
  QString id;
  QString label;
  QString category;
  QString status;
  QString tier;
  std::vector<ArtLock> locks;
  QStringList expressions;
  QStringList expressions_missing;
};

struct Issue {
  QString severity;  // "error" or "warning"
  QString code;
  QString id;
  QString label;
  QString message;
};

struct Neighbour {
  QString id;
  QString label;
  double score = 0.0;
  QStringList contexts;
  QStringList shared;  // "hair colour: black"
};

struct FormRef {
  QString id;
  QString label;
  QString kind;
};

struct Pairing {
  QString with;
  QString gate;
  QString status;
};

struct Profile {
  QString id;
  QString label;
  QString category;
  QString file;
  QJsonObject card;
  std::vector<FormRef> forms;
  std::vector<Neighbour> neighbours;
  std::optional<double> rarity_bits;
  QString rarest;
  // False when the service sends no list at all (it does for forms): that is not "none".
  bool undecided_known = false;
  QStringList undecided;
  QStringList open_with_value;
  std::optional<ArtRow> art;
  std::vector<Issue> issues;
  std::vector<Pairing> pairs;
};

struct Health {
  std::vector<Issue> issues;  // errors first, as sent
  int errors = 0;
  int warnings = 0;
  int locks = 0;
  int locks_ok = 0;
  std::vector<ArtRow> art;
  QStringList expressions;
};

struct Held {
  QString value;
  QStringList ids;
};

struct KitField {
  QString path;
  std::vector<Held> held;
  QStringList undecided;
  QStringList missing;
};

struct Squad {
  QString squad;
  std::vector<CharacterRef> members;
  std::vector<KitField> fields;
};

struct Wing {
  QString id;
  QString name;
  std::vector<CharacterRef> cards;
  QStringList residents;
  QStringList residents_without_card;
};

struct Composition {
  std::vector<Squad> squads;
  std::vector<Wing> wings;
};

struct DiversityDelta {
  QString path;
  double before = 0.0;
  double after = 0.0;
  double delta = 0.0;
};

struct TraitValue {
  QString path;
  QString value;
};

struct Sketch {
  std::optional<double> score;  // suggestions only
  QJsonObject traits;
  std::vector<Neighbour> neighbours;
  std::vector<DiversityDelta> diversity;
  std::vector<TraitValue> fills_gaps;
  std::vector<TraitValue> adds_to_crowded;
  double total_gain = 0.0;
};

struct Suggestions {
  int seed = 0;
  std::vector<Sketch> sketches;
};

}  // namespace rp::dashboard::cast
