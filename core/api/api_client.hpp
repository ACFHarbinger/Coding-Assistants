#pragma once

#include <QByteArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QNetworkAccessManager>
#include <QObject>
#include <QString>

#include <filesystem>
#include <functional>
#include <string>

#include "dashboard/core/auth.hpp"
#include "dashboard/core/url_policy.hpp"

namespace rp::dashboard {

struct ApiResponse {
  int status = 0;  // HTTP status code (0 on network/transport error)
  bool ok = false;
  QJsonDocument json;
  QByteArray raw_body;
  QString error;
};

using ApiCallback = std::function<void(const ApiResponse&)>;

// Loopback-only JSON + binary HTTP client for the Python control server
// (`http://127.0.0.1:8877`). Uses `dashboard/core/url_policy` and `dashboard/core/auth`
// so requests never leave loopback and match `control/src/artlab/accounts.py`.
class ApiClient : public QObject {
  Q_OBJECT

 public:
  explicit ApiClient(std::filesystem::path data_root, QObject* parent = nullptr);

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

  void check_health(ApiCallback callback);

 signals:
  void auth_error(const QString& message);

 private:
  void send_request(const QByteArray& verb,
                    const QString& path,
                    const QByteArray& body,
                    const QByteArray& content_type,
                    bool parse_json,
                    ApiCallback callback);

  std::filesystem::path data_root_;
  ParsedControlUrl base_url_;
  AuthResolution auth_;
  QNetworkAccessManager nam_;
};

}  // namespace rp::dashboard
