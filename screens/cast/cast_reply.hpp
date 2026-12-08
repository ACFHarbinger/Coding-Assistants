#pragma once

// The /cast routes: what to ask, and what an answer that is not data means.

#include <QByteArray>
#include <QJsonObject>
#include <QString>
#include <QStringList>

namespace rp::dashboard::cast {

inline constexpr int kContract = 1;

enum class Failure {
  None,
  Unreachable,        // no HTTP answer
  ServerTooOld,       // 404 that is not the service's envelope: the route is missing
  NotFound,           // unknown character or lock
  BadRequest,
  InvalidCards,       // `problems` lists them
  MissingDependency,  // the server's Python lacks a package
  Unauthorized,
  Contract,           // an envelope this screen does not understand
  Server,
};

struct Reply {
  Failure failure = Failure::None;
  QString title;
  QString message;
  QStringList problems;
  QJsonObject data;

  bool ok() const { return failure == Failure::None; }
};

// `status` is 0 when there was no HTTP answer; `transport_error` describes why.
Reply read_reply(int status, const QByteArray& body, const QString& transport_error);

QString meta_path();
QString view_path(const QString& category, bool forms);
QString profile_path(const QString& id);
QString health_path();
QString composition_path();
QString art_path(const QString& id, int index, bool safe = false);

QJsonObject whatif_body(const QJsonObject& traits, const QString& category, bool forms);
QJsonObject suggest_body(const QJsonObject& fixed, int count, int seed, const QString& category,
                         bool forms);
QJsonObject stub_body(const QJsonObject& traits, const QString& category);

}  // namespace rp::dashboard::cast
