#pragma once

// Check counting and the fake control server of the GUI tests: it answers every request
// with a captured reply (see cast_fixtures.hpp) and records what was asked.

#include <QBuffer>
#include <QHash>
#include <QImage>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>

#include <iostream>
#include <utility>
#include <vector>

#include "cast_fixtures.hpp"
#include "dashboard/core/api/api_client.hpp"

namespace cast_test {

using rp::dashboard::ApiCallback;
using rp::dashboard::ApiRequest;
using rp::dashboard::ApiResponse;

inline int g_failures = 0;

inline void check(bool ok, const char* what, int line) {
  if (ok) return;
  std::cerr << "FAIL [line " << line << "]: " << what << "\n";
  ++g_failures;
}

#define CHECK(cond) cast_test::check((cond), #cond, __LINE__)

inline ApiResponse reply(int status, const QByteArray& body) {
  ApiResponse out;
  out.status = status;
  out.ok = status >= 200 && status < 300;
  out.raw_body = body;
  if (status == 0) out.transport_error = QStringLiteral("Connection refused");
  return out;
}

// A fixture with its `data` object changed by `edit`.
template <typename Edit>
QByteArray edited(const char* name, Edit edit) {
  QJsonObject envelope = QJsonDocument::fromJson(fixture(name)).object();
  QJsonObject data = envelope.value("data").toObject();
  edit(data);
  envelope["data"] = data;
  return QJsonDocument(envelope).toJson();
}

struct FakeServer {
  std::vector<ApiRequest> asked;
  int fail_status = -1;  // >= 0: every request gets this answer instead
  QByteArray fail_body;
  QString unlisted;  // a card /cast/meta does not list yet
  QHash<QString, QByteArray> instead;  // path -> body sent in place of the fixture
  bool long_names = false;             // longer made-up names, for the layout checks
  QString hold;                        // answers to this path wait for release()
  std::vector<std::pair<ApiCallback, ApiResponse>> held;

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
    return edited("meta", [&id](QJsonObject& data) {
      QJsonArray kept;
      for (const auto& c : data.value("characters").toArray()) {
        if (c.toObject().value("id").toString() != id) kept.append(c);
      }
      data["characters"] = kept;
    });
  }

  void send(const ApiRequest& request, const ApiCallback& done, ApiResponse response) {
    if (long_names) {
      response.raw_body.replace("Fixture Alder", "Fixture Alder Wintergreen");
      response.raw_body.replace("Fixture Birch", "Fixture Birch Marshmallow");
    }
    if (request.path == hold) {
      held.emplace_back(done, response);
    } else {
      done(response);
    }
  }

  void release() {
    const auto waiting = std::move(held);
    held.clear();
    for (const auto& [done, response] : waiting) done(response);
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
    if (instead.contains(path)) {
      send(request, done, reply(200, instead.value(path)));
    } else if (name && path == "/cast/meta" && !unlisted.isEmpty()) {
      send(request, done, reply(200, meta_without(unlisted)));
    } else if (name) {
      send(request, done, reply(200, fixture(name)));
    } else if (path.startsWith("/cast/art?")) {
      done(reply(200, png()));
    } else {
      send(request, done, reply(404, fixture("error_unknown")));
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

}  // namespace cast_test
