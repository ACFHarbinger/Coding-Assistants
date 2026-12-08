#include "dashboard/screens/cast/cast_reply.hpp"

#include <QJsonArray>
#include <QJsonDocument>
#include <QUrl>

namespace rp::dashboard::cast {
namespace {

QString encoded(const QString& value) {
  return QString::fromLatin1(QUrl::toPercentEncoding(value));
}

Reply failed(Failure failure, const QString& title, const QString& message) {
  Reply reply;
  reply.failure = failure;
  reply.title = title;
  reply.message = message;
  return reply;
}

}  // namespace

Reply read_reply(int status, const QByteArray& body, const QString& transport_error) {
  if (status <= 0) {
    return failed(Failure::Unreachable, QStringLiteral("The control server did not answer"),
                  transport_error);
  }
  const QJsonObject envelope = QJsonDocument::fromJson(body).object();
  const bool is_envelope = envelope.value(QStringLiteral("ok")).isBool() &&
                           envelope.value(QStringLiteral("contract")).isDouble();
  if (status == 401 || status == 403) {
    return failed(Failure::Unauthorized, QStringLiteral("Not signed in to the control server"),
                  envelope.value(QStringLiteral("error")).toString());
  }
  if (!is_envelope) {
    if (status == 404) {
      return failed(Failure::ServerTooOld,
                    QStringLiteral("This control server is too old for the Cast screen"),
                    QStringLiteral("It has no /cast routes. Restart it from an up-to-date "
                                   "checkout, then reload."));
    }
    const QString said = envelope.value(QStringLiteral("error")).toString();
    return failed(Failure::Server, QStringLiteral("Unexpected answer from the control server"),
                  said.isEmpty() ? QStringLiteral("HTTP %1").arg(status) : said);
  }
  const int contract = envelope.value(QStringLiteral("contract")).toInt();
  if (contract != kContract) {
    return failed(Failure::Contract, QStringLiteral("The server speaks another Cast contract"),
                  QStringLiteral("Server contract %1, this dashboard understands %2.")
                      .arg(contract)
                      .arg(kContract));
  }
  if (envelope.value(QStringLiteral("ok")).toBool() && status >= 200 && status < 300) {
    Reply reply;
    reply.data = envelope.value(QStringLiteral("data")).toObject();
    return reply;
  }
  const QString code = envelope.value(QStringLiteral("error")).toString();
  const QString message = envelope.value(QStringLiteral("message")).toString();
  if (code == QStringLiteral("invalid_cards")) {
    Reply reply = failed(Failure::InvalidCards,
                         QStringLiteral("Some character cards are invalid"), message);
    for (const auto& problem : envelope.value(QStringLiteral("problems")).toArray()) {
      reply.problems << problem.toString();
    }
    return reply;
  }
  if (code == QStringLiteral("missing_dependency")) {
    return failed(Failure::MissingDependency,
                  QStringLiteral("The server is missing a Python package"), message);
  }
  if (status == 404) return failed(Failure::NotFound, QStringLiteral("Not found"), message);
  if (code == QStringLiteral("bad_request")) {
    return failed(Failure::BadRequest, QStringLiteral("The server refused the request"), message);
  }
  return failed(Failure::Server, QStringLiteral("The control server failed"),
                message.isEmpty() ? QStringLiteral("HTTP %1").arg(status) : message);
}

QString meta_path() { return QStringLiteral("/cast/meta"); }

QString view_path(const QString& category, bool forms) {
  return QStringLiteral("/cast/view?category=%1&forms=%2")
      .arg(encoded(category.isEmpty() ? QStringLiteral("all") : category),
           forms ? QStringLiteral("1") : QStringLiteral("0"));
}

QString profile_path(const QString& id) {
  return QStringLiteral("/cast/profile?id=") + encoded(id);
}

QString health_path() { return QStringLiteral("/cast/health"); }

QString composition_path() { return QStringLiteral("/cast/composition"); }

QString art_path(const QString& id, int index, bool safe) {
  return QStringLiteral("/cast/art?id=%1&index=%2").arg(encoded(id)).arg(index) +
         (safe ? QStringLiteral("&safe=1") : QString());
}

QJsonObject whatif_body(const QJsonObject& traits, const QString& category, bool forms) {
  return {{QStringLiteral("traits"), traits},
          {QStringLiteral("category"), category},
          {QStringLiteral("forms"), forms}};
}

QJsonObject suggest_body(const QJsonObject& fixed, int count, int seed, const QString& category,
                         bool forms) {
  return {{QStringLiteral("fixed"), fixed},
          {QStringLiteral("count"), count},
          {QStringLiteral("seed"), seed},
          {QStringLiteral("category"), category},
          {QStringLiteral("forms"), forms}};
}

QJsonObject stub_body(const QJsonObject& traits, const QString& category) {
  return {{QStringLiteral("traits"), traits}, {QStringLiteral("category"), category}};
}

}  // namespace rp::dashboard::cast
