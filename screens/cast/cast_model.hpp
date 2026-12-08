#pragma once

// `data` objects of the /cast replies, parsed into cast_types.hpp, and the small
// text rules the views share.

#include <QJsonObject>
#include <QJsonValue>
#include <QString>

#include "dashboard/screens/cast/cast_types.hpp"

namespace rp::dashboard::cast {

Meta parse_meta(const QJsonObject& data);
View parse_view(const QJsonObject& data);
Profile parse_profile(const QJsonObject& data);
Health parse_health(const QJsonObject& data);
Composition parse_composition(const QJsonObject& data);
Sketch parse_sketch(const QJsonObject& data);
Suggestions parse_suggestions(const QJsonObject& data);

// "stats.hair_colour" -> "hair colour"; "art.status" keeps its group: "art status".
QString field_label(const QString& path);
// A card value as one line: lists are joined, null reads "TBD".
QString value_text(const QJsonValue& value);
// Fields whose values are colour words, so they get a swatch.
bool is_colour_field(const QString& path);
// The swatch whose word is the longest one found in `word`; empty when there is none.
QString swatch_for(const QString& word, const QMap<QString, QString>& swatches);

// The picked trait paths that a card stub's front matter has no value for (the service
// writes no squad or wing, for one), so that the screen does not claim to have copied them.
QStringList traits_not_in_stub(const QString& markdown, const QJsonObject& traits);

// "alder/storm" -> "alder"
QString base_id_of(const QString& id);
// A character and its forms highlight together; two forms of one character do not.
bool matches_selection(const QString& selected, const QString& id);

// Flat card rows for the profile: dotted path and value, forms and art left out.
std::vector<std::pair<QString, QJsonValue>> card_traits(const QJsonObject& card);

}  // namespace rp::dashboard::cast
