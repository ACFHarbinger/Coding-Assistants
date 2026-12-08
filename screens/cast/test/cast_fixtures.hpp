#pragma once

// Replies captured from dashboard/tools/statistics/charstats/service.py over a temporary
// copy of the made-up cards in dashboard/tools/statistics/test/fixtures/valid (Alder with
// two art locks, one of them missing; one brief absent; two wings). Machine paths in
// html.json and error_missing_dependency.json are replaced with made-up ones.

#include <QByteArray>
#include <QFile>
#include <QString>
#include <QtGlobal>

namespace cast_test {

inline QByteArray fixture(const char* name) {
  QFile file(QStringLiteral(CAST_FIXTURE_DIR "/%1.json").arg(QLatin1String(name)));
  if (!file.open(QIODevice::ReadOnly)) qFatal("missing fixture %s", name);
  return file.readAll();
}

}  // namespace cast_test
