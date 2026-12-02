#include "dashboard/core/api/api_client.hpp"

#include <QNetworkReply>
#include <QNetworkRequest>
#include <QUrl>

#include <utility>

namespace rp::dashboard {

ApiClient::ApiClient(std::filesystem::path data_root, QObject* parent)
    : QObject(parent), data_root_(std::move(data_root)) {
  const auto resolved = resolve_control_url();
  if (resolved.ok) {
    base_url_ = resolved.url;
  } else {
    base_url_ = validate_control_url(kDefaultControlUrl).url;
  }
  refresh_auth();
}

bool ApiClient::set_base_url(const std::string& raw_url, std::string* error_out) {
  const auto res = validate_control_url(raw_url);
  if (!res.ok) {
    if (error_out) *error_out = res.error;
    return false;
  }
  base_url_ = res.url;
  return true;
}

AuthResolution ApiClient::refresh_auth() {
  auth_ = resolve_auth(data_root_);
  if (!auth_.error.empty()) {
    emit auth_error(QString::fromStdString(auth_.error));
  }
  return auth_;
}

void ApiClient::get_json(const QString& path, ApiCallback callback) {
  send_request("GET", path, {}, {}, true, std::move(callback));
}

void ApiClient::post_json(const QString& path, const QJsonObject& payload, ApiCallback callback) {
  send_request("POST", path, QJsonDocument(payload).toJson(QJsonDocument::Compact),
               "application/json", true, std::move(callback));
}

void ApiClient::put_json(const QString& path, const QJsonObject& payload, ApiCallback callback) {
  send_request("PUT", path, QJsonDocument(payload).toJson(QJsonDocument::Compact),
               "application/json", true, std::move(callback));
}

void ApiClient::patch_json(const QString& path, const QJsonObject& payload, ApiCallback callback) {
  send_request("PATCH", path, QJsonDocument(payload).toJson(QJsonDocument::Compact),
               "application/json", true, std::move(callback));
}

void ApiClient::delete_json(const QString& path, ApiCallback callback) {
  send_request("DELETE", path, {}, {}, true, std::move(callback));
}

void ApiClient::get_bytes(const QString& path, ApiCallback callback) {
  send_request("GET", path, {}, {}, false, std::move(callback));
}

void ApiClient::post_bytes(const QString& path, const QByteArray& body, const RawHeaders& headers,
                           ApiCallback callback) {
  send_request("POST", path, body, "application/octet-stream", true, std::move(callback), headers);
}

void ApiClient::post_device(const QString& path, QIODevice* device, const RawHeaders& headers,
                            ApiCallback callback) {
  send_request("POST", path, {}, "application/octet-stream", true, std::move(callback), headers,
               device);
}

void ApiClient::check_health(ApiCallback callback) {
  get_json("/health", std::move(callback));
}

void ApiClient::send_request(const QByteArray& verb,
                             const QString& path,
                             const QByteArray& body,
                             const QByteArray& content_type,
                             bool parse_json,
                             ApiCallback callback,
                             const RawHeaders& extra_headers,
                             QIODevice* device) {
  const QString clean_path = path.startsWith('/') ? path : ("/" + path);
  const QUrl url(QString::fromStdString(base_url_.origin) + clean_path);
  QNetworkRequest req(url);
  req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                   QNetworkRequest::ManualRedirectPolicy);
  req.setRawHeader("Cache-Control", "no-store");
  if (!content_type.isEmpty()) {
    req.setHeader(QNetworkRequest::ContentTypeHeader, content_type);
  }
  if (!auth_.authorization_header.empty()) {
    req.setRawHeader("Authorization",
                     QByteArray::fromStdString(auth_.authorization_header));
  }

  for (const auto& h : extra_headers) req.setRawHeader(h.first, h.second);

  QNetworkReply* reply = nullptr;
  if (device && verb == "POST") {
    reply = nam_.post(req, device);
    device->setParent(reply);
  } else if (verb == "GET") {
    reply = nam_.get(req);
  } else if (verb == "POST") {
    reply = nam_.post(req, body);
  } else if (verb == "PUT") {
    reply = nam_.put(req, body);
  } else if (verb == "DELETE") {
    reply = nam_.deleteResource(req);
  } else {
    reply = nam_.sendCustomRequest(req, verb, body);
  }

  QObject::connect(reply, &QNetworkReply::finished, this,
                   [reply, parse_json, cb = std::move(callback)]() {
                     ApiResponse out;
                     out.status =
                         reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
                     out.raw_body = reply->readAll();
                     if (parse_json && !out.raw_body.isEmpty()) {
                       QJsonParseError perr {};
                       out.json = QJsonDocument::fromJson(out.raw_body, &perr);
                     }
                     const bool http_ok = out.status >= 200 && out.status < 300;
                     if (reply->error() == QNetworkReply::NoError && http_ok) {
                       out.ok = true;
                     } else {
                       out.ok = false;
                       if (out.json.isObject() && out.json.object().contains("error")) {
                         out.error = out.json.object().value("error").toString();
                       } else if (out.status > 0) {
                         out.error = QString("HTTP %1: %2").arg(out.status).arg(reply->errorString());
                       } else {
                         out.error = reply->errorString();
                       }
                     }
                     reply->deleteLater();
                     if (cb) cb(out);
                   });
}

}  // namespace rp::dashboard
