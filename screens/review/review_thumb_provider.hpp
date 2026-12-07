#pragma once

// Off-UI-thread thumbnail generation with a two-level cache (memory + disk)
// for the native dashboard Review screen (#240). Local media roots are decoded
// directly at the requested size; anything unresolved falls back to the
// control server's loopback HTTP. All results arrive via thumbReady(); the
// widget keeps QPointer guards on its cells.

#include <QHash>
#include <QImage>
#include <QMap>
#include <QMutex>
#include <QObject>
#include <QSet>
#include <QString>

#include <optional>

#include "dashboard/core/api/api_client.hpp"

namespace rp::dashboard::review {

class ThumbnailProvider : public QObject {
  Q_OBJECT

 public:
  explicit ThumbnailProvider(QObject* parent = nullptr);
  ~ThumbnailProvider() override;

  // Empty dir disables the disk cache (memory only).
  void set_disk_cache_dir(const QString& dir);
  // Root id (library_id()/packs) -> absolute directory; ids mapping to "" or
  // absent ids fall back to HTTP.
  void set_local_roots(const QMap<QString, QString>& roots);
  // Where unresolved thumbnails are fetched from; unset means no HTTP fallback.
  void set_http_fallback(const rp::dashboard::ApiTarget& target) { target_ = target; }

  // Enqueue a thumbnail. `mtime` <= 0 skips the disk cache (memory only) and
  // pins the key to "unknown version" — used for packs listings that carry no
  // mtime. The returned key identifies the request; exactly one thumbReady()
  // follows per request (memory/disk hits arrive almost immediately).
  QString request(const QString& root, const QString& rel, long long mtime, int px);

  void clear_memory_cache();

 signals:
  void thumbReady(const QString& key, const QImage& image);

 private slots:
  void deliver(const QString& key, const QImage& image);

 private:
  QString cache_file_for(const QString& key) const;
  void prune_disk_cache();

  QMap<QString, QString> roots_;
  QString cache_dir_;
  std::optional<rp::dashboard::ApiTarget> target_;
  QHash<QString, QImage> memory_;
  QSet<QString> pending_;
  QMutex mutex_;
};

}  // namespace rp::dashboard::review
