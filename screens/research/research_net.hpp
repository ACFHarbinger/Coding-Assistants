#pragma once

// Small async HTTP helper for the Research screen: JSON GET/POST/PUT against
// the loopback control server, plus PNG loading where both the transfer and
// the decode/scale stay off the UI thread (decode runs on a private
// QThreadPool; the result is delivered back on the UI thread).

#include <QByteArray>
#include <QHash>
#include <QImage>
#include <QNetworkAccessManager>
#include <QObject>
#include <QSize>
#include <QString>
#include <QStringList>
#include <QThreadPool>

#include <functional>
#include <string>

namespace rp::dashboard::research {

struct HttpResult {
  int status = 0;        // HTTP status (0 on transport error)
  bool ok = false;       // 2xx
  bool timed_out = false;  // no byte moved for the transfer timeout; the request was aborted
  QByteArray body;
  QString error;         // plain-language error when !ok
  std::string body_str() const { return std::string(body.constData(), static_cast<size_t>(body.size())); }
};

using HttpCallback = std::function<void(const HttpResult&)>;
using ImageCallback = std::function<void(const QImage& image, const QString& error)>;

class ResearchClient : public QObject {
  Q_OBJECT

 public:
  explicit ResearchClient(QObject* parent = nullptr);
  ~ResearchClient() override;

  void set_endpoint(const QString& base_url, const QString& auth_header = QString());
  QString base_url() const { return base_url_; }
  QString auth_header() const { return auth_header_; }

  // Every request is aborted when no byte moves for this long, and its callback
  // runs with status 0 and `timed_out`. Without it one hung request never
  // finishes, and a poller waiting for it stops for good.
  void set_transfer_timeout_ms(int ms);
  int transfer_timeout_ms() const { return timeout_ms_; }

  // `context` guards the callback: it is not called once context is destroyed.
  void get(const QString& path, QObject* context, HttpCallback cb);
  void post(const QString& path, const std::string& json, QObject* context, HttpCallback cb);
  void put(const QString& path, const std::string& json, QObject* context, HttpCallback cb);

  // Fetches a PNG and decodes it off the UI thread. `max_size` (if valid)
  // scales the image down, keeping the aspect ratio. Raw bytes are cached
  // (small LRU) so a zoom after a thumbnail does not refetch.
  void load_image(const QString& path, QSize max_size, QObject* context, ImageCallback cb);

  int in_flight() const { return in_flight_; }
  void wait_for_decodes();  // tests only

 private:
  void send(const QByteArray& verb, const QString& path, const QByteArray& body, QObject* context,
            HttpCallback cb);
  void decode_async(const QByteArray& bytes, QSize max_size, QObject* context, ImageCallback cb);
  void cache_put(const QString& key, const QByteArray& bytes);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QString auth_header_;
  QNetworkAccessManager nam_;
  QThreadPool pool_;
  QHash<QString, QByteArray> cache_;
  QStringList cache_order_;
  int in_flight_ = 0;
  int timeout_ms_ = 20000;
};

}  // namespace rp::dashboard::research
