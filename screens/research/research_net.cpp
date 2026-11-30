#include "research_net.hpp"

#include <QCoreApplication>
#include <QMetaObject>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPointer>
#include <QUrl>

#include "research_model.hpp"

namespace rp::dashboard::research {

namespace {
constexpr int kCacheEntries = 48;
}

ResearchClient::ResearchClient(QObject* parent) : QObject(parent) {
  pool_.setMaxThreadCount(2);
}

ResearchClient::~ResearchClient() { pool_.waitForDone(); }

void ResearchClient::set_endpoint(const QString& base_url, const QString& auth_header) {
  QString b = base_url;
  while (b.endsWith('/')) b.chop(1);
  if (!b.isEmpty()) base_url_ = b;
  auth_header_ = auth_header;
}

void ResearchClient::set_transfer_timeout_ms(int ms) { timeout_ms_ = ms > 0 ? ms : 0; }

void ResearchClient::get(const QString& path, QObject* context, HttpCallback cb) {
  send("GET", path, {}, context, std::move(cb));
}

void ResearchClient::post(const QString& path, const std::string& json, QObject* context,
                          HttpCallback cb) {
  send("POST", path, QByteArray::fromStdString(json), context, std::move(cb));
}

void ResearchClient::put(const QString& path, const std::string& json, QObject* context,
                         HttpCallback cb) {
  send("PUT", path, QByteArray::fromStdString(json), context, std::move(cb));
}

void ResearchClient::send(const QByteArray& verb, const QString& path, const QByteArray& body,
                          QObject* context, HttpCallback cb) {
  const QString clean = path.startsWith('/') ? path : ("/" + path);
  QNetworkRequest req(QUrl(base_url_ + clean));
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setRawHeader("Cache-Control", "no-store");
  if (timeout_ms_ > 0) req.setTransferTimeout(timeout_ms_);
  if (!auth_header_.isEmpty()) req.setRawHeader("Authorization", auth_header_.toUtf8());
  if (verb != "GET") req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
  QNetworkReply* reply = verb == "GET" ? nam_.get(req) : nam_.sendCustomRequest(req, verb, body);
  ++in_flight_;
  QPointer<QObject> guard(context ? context : this);
  const int timeout_ms = timeout_ms_;
  connect(reply, &QNetworkReply::finished, this, [this, reply, guard, timeout_ms, cb = std::move(cb)]() {
    --in_flight_;
    HttpResult r;
    r.status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
    if (reply->isOpen()) r.body = reply->readAll();  // an aborted reply is closed
    r.ok = r.status >= 200 && r.status < 300;
    if (!r.ok) {
      const std::string msg = server_error_message(r.body_str());
      // Qt reports its own transfer-timeout abort as TimeoutError (OperationCanceledError
      // in older releases).
      r.timed_out = r.status == 0 && timeout_ms > 0 &&
                    (reply->error() == QNetworkReply::TimeoutError ||
                     reply->error() == QNetworkReply::OperationCanceledError);
      if (r.timed_out) {
        r.error = QStringLiteral("Control server did not answer within %1 s (request aborted)")
                      .arg(QString::number(timeout_ms / 1000.0, 'g', 3));
      } else if (r.status == 0) {
        r.error = QStringLiteral("Control server unreachable (%1)").arg(reply->errorString());
      } else if (!msg.empty()) {
        r.error = QStringLiteral("HTTP %1: %2").arg(r.status).arg(QString::fromStdString(msg));
      } else {
        r.error = QStringLiteral("HTTP %1: %2").arg(r.status).arg(reply->errorString());
      }
    }
    reply->deleteLater();
    if (guard && cb) cb(r);
  });
}

void ResearchClient::cache_put(const QString& key, const QByteArray& bytes) {
  if (cache_.contains(key)) {
    cache_order_.removeAll(key);
  }
  cache_.insert(key, bytes);
  cache_order_.append(key);
  while (cache_order_.size() > kCacheEntries) {
    cache_.remove(cache_order_.takeFirst());
  }
}

void ResearchClient::load_image(const QString& path, QSize max_size, QObject* context,
                                ImageCallback cb) {
  if (auto it = cache_.constFind(path); it != cache_.constEnd()) {
    decode_async(it.value(), max_size, context, std::move(cb));
    return;
  }
  QPointer<QObject> guard(context ? context : this);
  get(path, this, [this, path, max_size, guard, cb = std::move(cb)](const HttpResult& r) {
    if (!guard) return;
    if (!r.ok) {
      if (cb) cb(QImage(), r.error);
      return;
    }
    cache_put(path, r.body);
    decode_async(r.body, max_size, guard.data(), cb);
  });
}

void ResearchClient::decode_async(const QByteArray& bytes, QSize max_size, QObject* context,
                                  ImageCallback cb) {
  QPointer<QObject> guard(context ? context : this);
  pool_.start([bytes, max_size, guard, cb = std::move(cb)]() {
    QImage img;
    QString err;
    if (!img.loadFromData(bytes)) {
      err = QStringLiteral("not a readable image");
    } else if (max_size.isValid() &&
               (img.width() > max_size.width() || img.height() > max_size.height())) {
      img = img.scaled(max_size, Qt::KeepAspectRatio, Qt::SmoothTransformation);
    }
    // Deliver on the UI thread; qApp outlives every screen, and the guard is
    // checked there, so a tile deleted meanwhile is never touched.
    QMetaObject::invokeMethod(
        QCoreApplication::instance(),
        [guard, cb, img = std::move(img), err]() {
          if (guard && cb) cb(img, err);
        },
        Qt::QueuedConnection);
  });
}

void ResearchClient::wait_for_decodes() { pool_.waitForDone(); }

}  // namespace rp::dashboard::research
