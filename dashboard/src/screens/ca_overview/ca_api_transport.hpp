#pragma once

// The Qt side of the CA screens' seam (ca_common.hpp): sends through the dashboard's shared
// ApiClient. With no client attached it sends nothing and answers "no API client", so a
// screen never falls back to the default control URL (port 8877 is Rogue Play's).
// Header-only; needs the `dashboard_api` library.

#include <QObject>
#include <QPointer>
#include <QString>

#include <string>
#include <utility>

#include "net/api_client.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_overview_ops {

class ApiTransport : public CaTransport {
 public:
  // `owner` is the widget: replies are dropped once it is gone.
  explicit ApiTransport(QObject* owner) : owner_(owner) {}

  void use(rp::dashboard::ApiClient* api) { api_ = api; }
  bool attached() const { return !api_.isNull(); }

  void send(const std::string& verb, const std::string& path, const std::string& json_body,
            CaReplyFn done) override {
    if (!api_) {
      done(CaReply{0, {}, "no API client attached"});
      return;
    }
    rp::dashboard::ApiRequest request;
    request.verb = QByteArray::fromStdString(verb);
    request.path = QString::fromStdString(path);
    if (verb != "GET") {
      request.body = QByteArray::fromStdString(json_body.empty() ? std::string("{}") : json_body);
      request.content_type = "application/json";
    }
    request.timeout_ms = timeout_ms_;
    request.parse_json = false;  // the screens parse raw_body themselves
    api_->send(request, owner_, [done = std::move(done)](const rp::dashboard::ApiResponse& res) {
      done(CaReply{res.status, res.raw_body.toStdString(), res.transport_error.toStdString()});
    });
  }

  // Aborts a request after this long without a byte moving (quota reads run processes).
  void set_timeout_ms(int ms) { timeout_ms_ = ms; }

 private:
  QObject* owner_;
  QPointer<rp::dashboard::ApiClient> api_;
  int timeout_ms_ = 30000;
};

}  // namespace rp::dashboard::ca_overview_ops
