#pragma once

#include <QByteArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QIODevice>
#include <QList>
#include <QNetworkAccessManager>
#include <QPair>
#include <QObject>
#include <QString>
#include <QtGlobal>

#include <filesystem>
#include <functional>
#include <string>

#include "core/auth.hpp"
#include "core/url_policy.hpp"

class QNetworkReply;

namespace rp::dashboard {

struct ApiResponse {
  int status = 0;  // HTTP status code (0 on network/transport error)
  bool ok = false;
  QJsonDocument json;
  QByteArray raw_body;
  QString error;            // the server's "error" text when it sent one, else a summary
  QString transport_error;  // Qt's description of a failed request; empty on success
  bool timed_out = false;   // aborted after ApiRequest::timeout_ms without a byte moving
};

using ApiCallback = std::function<void(const ApiResponse&)>;

// Where a client talks to and as whom. A plain value: take it on the client's own thread
// and hand it to a worker, which builds its own ApiClient from it.
struct ApiTarget {
  ParsedControlUrl url;
  AuthResolution auth;
};

// One request for `ApiClient::send`. `body` goes out as given, under `content_type`.
struct ApiRequest {
  QByteArray verb = "GET";
  QString path;
  QByteArray body;
  QByteArray content_type;
  QList<QPair<QByteArray, QByteArray>> headers;
  int timeout_ms = 0;      // 0 = no transfer timeout
  bool parse_json = true;  // false for images and other binary replies
};

// JSON + binary HTTP client for the Python control server (default
// `http://127.0.0.1:8878`). Uses `dashboard/src/core/url_policy` and `dashboard/src/core/auth`
// to match `control/src/server/accounts.py`. A non-loopback control URL sends the
// bearer token over plain HTTP (no TLS yet).
class ApiClient : public QObject {
  Q_OBJECT

 public:
  explicit ApiClient(std::filesystem::path data_root, QObject* parent = nullptr);
  // A client with a fixed target that reads no accounts store (workers and tests).
  explicit ApiClient(ApiTarget target, QObject* parent = nullptr);

  ApiTarget target() const { return {base_url_, auth_}; }

  bool set_base_url(const std::string& raw_url, std::string* error_out = nullptr);
  const ParsedControlUrl& base_url() const { return base_url_; }

  // Re-reads `<data_root>/accounts/accounts.json` (and ROGUE_PLAY_DASHBOARD_TOKEN).
  AuthResolution refresh_auth();
  const AuthResolution& auth() const { return auth_; }

  void get_json(const QString& path, ApiCallback callback);
  void post_json(const QString& path, const QJsonObject& payload, ApiCallback callback);
  void put_json(const QString& path, const QJsonObject& payload, ApiCallback callback);
  void patch_json(const QString& path, const QJsonObject& payload, ApiCallback callback);
  void delete_json(const QString& path, ApiCallback callback);
  void get_bytes(const QString& path, ApiCallback callback);

  // Raw (non-JSON) POST with custom headers, e.g. media uploads. The response is
  // still parsed as JSON. `body` is sent as application/octet-stream.
  using RawHeaders = QList<QPair<QByteArray, QByteArray>>;
  void post_bytes(const QString& path, const QByteArray& body, const RawHeaders& headers,
                  ApiCallback callback);
  // Streams `device` (already open for reading) so large files are not copied
  // into memory; the client takes ownership and deletes it with the reply.
  void post_device(const QString& path, QIODevice* device, const RawHeaders& headers,
                   ApiCallback callback);

  // Streams a GET response body into `device` (already open for writing) as it
  // arrives, so large downloads never sit in memory. The client takes ownership
  // of `device`, closes it before `callback` runs and deletes it with the reply.
  // On success `raw_body` is empty; on an HTTP error the (small, capped) error
  // body is parsed into the response and nothing is written to `device`.
  // `progress(received, total)` is optional (total is -1 when unknown). Returns
  // the reply so the caller can `abort()` it (callback then reports an error);
  // hold it in a QPointer, it is deleted after the callback.
  using ProgressCallback = std::function<void(qint64, qint64)>;
  QNetworkReply* get_to_device(const QString& path, QIODevice* device, ProgressCallback progress,
                               ApiCallback callback);

  void check_health(ApiCallback callback);

  // The general form of the calls above. With a `context`, the callback is dropped if
  // that object is destroyed before the reply arrives.
  void send(const ApiRequest& request, QObject* context, ApiCallback callback);

 signals:
  void auth_error(const QString& message);

 private:
  void send_request(const QByteArray& verb,
                    const QString& path,
                    const QByteArray& body,
                    const QByteArray& content_type,
                    bool parse_json,
                    ApiCallback callback,
                    const RawHeaders& extra_headers = {},
                    QIODevice* device = nullptr,
                    QObject* context = nullptr,
                    int timeout_ms = 0);

  std::filesystem::path data_root_;
  ParsedControlUrl base_url_;
  AuthResolution auth_;
  QNetworkAccessManager nam_;
};

}  // namespace rp::dashboard
