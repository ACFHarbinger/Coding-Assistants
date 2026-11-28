// Off-UI-thread thumbnail generation with memory + disk caching (#240).
#include "review_thumb_provider.hpp"

#include <QDir>
#include <QEventLoop>
#include <QFile>
#include <QFileInfo>
#include <QImageReader>
#include <QImageWriter>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QSize>
#include <QThreadPool>
#include <QUrl>

#include <utility>

#include "review_model.hpp"

namespace rp::dashboard::review {

namespace {

// Runs on a pool thread: disk cache -> local scaled decode -> HTTP fallback.
class ThumbTask : public QRunnable {
 public:
  ThumbTask(ThumbnailProvider* provider, QString key, QString root, QString rel, long long mtime,
            int px, QString base_url, QMap<QString, QString> roots, QString cache_file)
      : provider_(provider),
        key_(std::move(key)),
        root_(std::move(root)),
        rel_(std::move(rel)),
        mtime_(mtime),
        px_(px),
        base_url_(std::move(base_url)),
        roots_(std::move(roots)),
        cache_file_(std::move(cache_file)) {}

  void run() override {
    QImage image;
    // 1. Disk cache (skipped for unknown-version requests).
    if (!cache_file_.isEmpty()) {
      QFileInfo info(cache_file_);
      if (info.isFile() && info.size() > 0) {
        QImageReader reader(cache_file_);
        image = reader.read();
      }
    }
    // 2. Local scaled decode.
    if (image.isNull()) {
      const QString dir = roots_.value(root_);
      if (!dir.isEmpty()) {
        const QString path = dir + QLatin1Char('/') + rel_;
        QFileInfo info(path);
        if (info.isFile()) {
          QImageReader reader(path);
          reader.setAutoTransform(true);
          const QSize full = reader.size();
          if (full.isValid()) {
            // Cap the largest side at px; decode-time scaling keeps big
            // concept PNGs cheap.
            const int w = full.width();
            const int h = full.height();
            const int longest = w > h ? w : h;
            if (longest > px_) {
              const qreal factor = static_cast<qreal>(px_) / static_cast<qreal>(longest);
              reader.setScaledSize(
                  QSize(qMax(1, static_cast<int>(w * factor)),
                        qMax(1, static_cast<int>(h * factor))));
            }
          }
          image = reader.read();
        }
      }
    }
    // 3. HTTP fallback (packs without local roots, foreign servers).
    if (image.isNull() && !base_url_.isEmpty()) {
      QNetworkAccessManager nam;
      const QString sep = rel_.startsWith(QLatin1Char('/')) ? QString() : QStringLiteral("/");
      QNetworkRequest request{QUrl(base_url_ + QStringLiteral("/media/file?root=") + root_ +
                                   QStringLiteral("&path=") +
                                   QString::fromStdString(url_encode(stdstr(rel_))))};
      QNetworkReply* reply = nam.get(request);
      QEventLoop loop;
      QObject::connect(reply, &QNetworkReply::finished, &loop, &QEventLoop::quit);
      loop.exec();
      const QByteArray bytes = reply->readAll();
      reply->deleteLater();
      QImage decoded;
      if (decoded.loadFromData(bytes)) {
        const int w = decoded.width();
        const int h = decoded.height();
        const int longest = w > h ? w : h;
        if (longest > px_) {
          const qreal factor = static_cast<qreal>(px_) / static_cast<qreal>(longest);
          decoded = decoded.scaled(
              qMax(1, static_cast<int>(w * factor)), qMax(1, static_cast<int>(h * factor)),
              Qt::KeepAspectRatio, Qt::SmoothTransformation);
        }
        image = decoded;
      }
    }
    // Persist to the disk cache (best effort; unknown-version entries skip).
    if (!image.isNull() && !cache_file_.isEmpty()) {
      QImageWriter writer(cache_file_);
      writer.write(image);
    }
    QMetaObject::invokeMethod(provider_, "deliver", Qt::QueuedConnection,
                              Q_ARG(QString, key_), Q_ARG(QImage, image));
  }

 private:
  static std::string stdstr(const QString& s) { return s.toStdString(); }

  ThumbnailProvider* provider_;
  QString key_;
  QString root_;
  QString rel_;
  long long mtime_;
  int px_;
  QString base_url_;
  QMap<QString, QString> roots_;
  QString cache_file_;
};

constexpr int kDiskCacheMaxFiles = 4000;

}  // namespace

ThumbnailProvider::ThumbnailProvider(QObject* parent) : QObject(parent) {}

ThumbnailProvider::~ThumbnailProvider() {
  // Pending tasks hold `this`; let the pool drain before members die.
  QThreadPool::globalInstance()->waitForDone(10000);
}

void ThumbnailProvider::set_disk_cache_dir(const QString& dir) {
  cache_dir_ = dir;
  if (!cache_dir_.isEmpty()) {
    QDir().mkpath(cache_dir_);
    prune_disk_cache();
  }
}

void ThumbnailProvider::set_local_roots(const QMap<QString, QString>& roots) { roots_ = roots; }

void ThumbnailProvider::set_http_fallback_base(const QString& base_url) { base_url_ = base_url; }

QString ThumbnailProvider::cache_file_for(const QString& key) const {
  if (cache_dir_.isEmpty()) return QString();
  return cache_dir_ + QLatin1Char('/') +
         QString::fromStdString(thumb_cache_filename(key.toStdString()));
}

QString ThumbnailProvider::request(const QString& root, const QString& rel, long long mtime,
                                   int px) {
  const QString key = QString::fromStdString(
      thumb_cache_key(root.toStdString(), rel.toStdString(), mtime, px));
  {
    QMutexLocker lock(&mutex_);
    const auto hit = memory_.constFind(key);
    if (hit != memory_.constEnd()) {
      const QImage image = hit.value();
      QMetaObject::invokeMethod(this, "deliver", Qt::QueuedConnection, Q_ARG(QString, key),
                                Q_ARG(QImage, image));
      return key;
    }
    if (pending_.contains(key)) return key;  // one in-flight task per key
    pending_.insert(key);
  }
  const QString cache_file = mtime > 0 ? cache_file_for(key) : QString();
  auto* task = new ThumbTask(this, key, root, rel, mtime, px, base_url_, roots_, cache_file);
  QThreadPool::globalInstance()->start(task);
  return key;
}

void ThumbnailProvider::deliver(const QString& key, const QImage& image) {
  if (!image.isNull()) {
    QMutexLocker lock(&mutex_);
    if (memory_.size() > 600) memory_.clear();
    memory_.insert(key, image);
    pending_.remove(key);
  } else {
    QMutexLocker lock(&mutex_);
    pending_.remove(key);
  }
  emit thumbReady(key, image);
}

void ThumbnailProvider::clear_memory_cache() {
  QMutexLocker lock(&mutex_);
  memory_.clear();
}

void ThumbnailProvider::prune_disk_cache() {
  QDir dir(cache_dir_);
  const QFileInfoList entries =
      dir.entryInfoList({QStringLiteral("*.png")}, QDir::Files, QDir::Time);
  if (entries.size() <= kDiskCacheMaxFiles) return;
  for (int i = 0; i < entries.size() - kDiskCacheMaxFiles; ++i) {
    QFile::remove(entries.at(i).absoluteFilePath());
  }
}

}  // namespace rp::dashboard::review
