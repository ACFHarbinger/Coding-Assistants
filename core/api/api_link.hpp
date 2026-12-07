#pragma once

// A screen's way to the control server: the app's shared ApiClient, or, for a widget built
// without one (as the screen tests do), a client of its own on the default URL that sends
// no token. Header-only; needs the `dashboard_api` library.

#include <QObject>
#include <QPointer>

#include <utility>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/url_policy.hpp"

namespace rp::dashboard {

class ApiLink {
 public:
  // `owner` is the widget: replies are dropped once it is gone.
  explicit ApiLink(QObject* owner) : owner_(owner) {}

  void use(ApiClient* shared) { shared_ = shared; }
  bool has_shared() const { return !shared_.isNull(); }

  ApiClient* client() {
    if (shared_) return shared_;
    if (!own_) {
      own_ = new ApiClient(ApiTarget{validate_control_url(kDefaultControlUrl).url, {}}, owner_);
    }
    return own_;
  }

  std::string origin() { return client()->base_url().origin; }

  void send(const ApiRequest& request, ApiCallback callback) {
    client()->send(request, owner_, std::move(callback));
  }

  // GET with a JSON reply; GET with a binary reply; POST of an already serialised body.
  void get(const QString& path, ApiCallback callback) {
    ApiRequest request;
    request.path = path;
    send(request, std::move(callback));
  }
  void get_bytes(const QString& path, ApiCallback callback) {
    ApiRequest request;
    request.path = path;
    request.parse_json = false;
    send(request, std::move(callback));
  }
  void post(const QString& path, const QByteArray& body, ApiCallback callback,
            const QByteArray& content_type = "application/json") {
    ApiRequest request;
    request.verb = "POST";
    request.path = path;
    request.body = body;
    request.content_type = content_type;
    send(request, std::move(callback));
  }

 private:
  QObject* owner_;
  QPointer<ApiClient> shared_;
  ApiClient* own_ = nullptr;  // child of owner_
};

}  // namespace rp::dashboard
