#pragma once

// Small Qt <-> json_lite bridge shared by the Playtests Qt panels.

#include <QJsonDocument>
#include <QJsonObject>
#include <QString>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::playtests {

inline bool response_value(const rp::dashboard::ApiResponse& r, json_lite::Value& out) {
  if (r.json.isNull()) return false;
  return json_lite::parse(r.json.toJson(QJsonDocument::Compact).toStdString(), out);
}

inline QJsonObject to_qjson(const json_lite::Value& v) {
  return QJsonDocument::fromJson(QByteArray::fromStdString(json_lite::dump(v))).object();
}

// Human-readable failure text; degrades gracefully when the back end lacks the routes.
inline QString error_text(const rp::dashboard::ApiResponse& r) {
  if (r.status == 404 && !r.json.isObject()) {
    return QStringLiteral("Playtests API not available on this control server (HTTP 404)");
  }
  if (r.status == 401 || r.status == 403) {
    return QStringLiteral("Overseer sign-in required (HTTP %1)").arg(r.status);
  }
  if (r.status == 0 && r.error.isEmpty()) return QStringLiteral("Cannot reach the control server");
  return r.error.isEmpty() ? QStringLiteral("request failed (HTTP %1)").arg(r.status) : r.error;
}

}  // namespace rp::dashboard::playtests
