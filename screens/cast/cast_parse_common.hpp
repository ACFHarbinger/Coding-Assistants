#pragma once

// JSON accessors shared by cast_model.cpp and cast_detail_parse.cpp.

#include <QJsonArray>
#include <QJsonObject>

#include <vector>

#include "dashboard/screens/cast/cast_model.hpp"

namespace rp::dashboard::cast::detail {

inline QString str(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toString();
}
inline int integer(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toInt();
}
inline double number(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toDouble();
}
inline std::optional<double> maybe_number(const QJsonObject& o, const char* key) {
  const QJsonValue v = o.value(QLatin1String(key));
  return v.isDouble() ? std::optional<double>(v.toDouble()) : std::nullopt;
}
inline bool flag(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toBool();
}
inline QJsonObject obj(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toObject();
}
inline QJsonArray arr(const QJsonObject& o, const char* key) {
  return o.value(QLatin1String(key)).toArray();
}
inline std::vector<QJsonObject> objects(const QJsonObject& o, const char* key) {
  std::vector<QJsonObject> out;
  const QJsonArray items = arr(o, key);
  for (const auto& item : items) out.push_back(item.toObject());
  return out;
}
inline QStringList strings(const QJsonValue& v) {
  QStringList out;
  const QJsonArray items = v.toArray();
  for (const auto& item : items) out << value_text(item);
  return out;
}
inline QMap<QString, int> int_map(const QJsonObject& o) {
  QMap<QString, int> out;
  for (auto it = o.begin(); it != o.end(); ++it) out.insert(it.key(), it.value().toInt());
  return out;
}
inline CharacterRef character(const QJsonObject& c) {
  return {str(c, "id"), str(c, "label"), str(c, "category")};
}
inline SharedFeature shared_feature(const QJsonObject& f) {
  return {str(f, "name"), number(f, "match"), strings(f.value(QStringLiteral("shared")))};
}

}  // namespace rp::dashboard::cast::detail
