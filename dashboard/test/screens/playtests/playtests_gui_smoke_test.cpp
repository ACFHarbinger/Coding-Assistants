// Offscreen GUI smoke for the Playtests screen, driven against an in-process
// mock of the /playtests API (QTcpServer on loopback).

#include <QApplication>
#include <QElapsedTimer>
#include <QFileInfo>
#include <QImage>
#include <QTableWidget>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTemporaryDir>
#include <QTemporaryFile>
#include <QBuffer>
#include <QJsonDocument>
#include <QJsonObject>
#include <functional>
#include <iostream>

#include "screens/playtests/compare_view.hpp"
#include "screens/playtests/media_panel.hpp"
#include "screens/playtests/playtests_screen.hpp"
#include "screens/playtests/register.hpp"
#include "screens/playtests/telemetry_panel.hpp"
#include "net/api_client.hpp"
#include "support/isolated_settings.hpp"

namespace {

struct Seen {
  QByteArray method, path;
  QMap<QByteArray, QByteArray> headers;
  QByteArray body;
};

class MockServer : public QObject {
 public:
  QTcpServer server;
  QList<Seen> seen;
  QString notes = "hello";
  int media_count = 0;
  bool fail_everything = false;
  bool with_video = false;
  static constexpr int kVideoBytes = 3 * 1024 * 1024;
  QByteArray video_payload() const {
    QByteArray v(kVideoBytes, '\0');
    for (int i = 0; i < v.size(); ++i) v[i] = static_cast<char>(i * 31 + 7);
    return v;
  }

  MockServer() {
    server.listen(QHostAddress::LocalHost, 0);
    QObject::connect(&server, &QTcpServer::newConnection, this, [this] {
      while (auto* s = server.nextPendingConnection()) {
        auto* buf = new QByteArray();
        QObject::connect(s, &QTcpSocket::readyRead, s, [this, s, buf] {
          buf->append(s->readAll());
          handle(s, buf);
        });
      }
    });
  }
  int port() const { return server.serverPort(); }

  QByteArray session_json() const {
    QString media;
    if (media_count > 0)
      media = R"({"id":"aaaaaaaaaaaa","kind":"image","filename":"a.png","content_type":"image/png","bytes":10,"caption":"c","timestamp_s":null,"thumb":"x"})";
    if (with_video) {
      if (!media.isEmpty()) media += ",";
      media += R"({"id":"bbbbbbbbbbbb","kind":"video","filename":"clip.mp4","content_type":"video/mp4","bytes":3145728,"caption":"v","timestamp_s":null,"thumb":""})";
    }
    return QString(R"({"id":"0123456789abcdef0123456789abcdef","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z",
      "status":"draft","build":{"commit":"abc","version":"1"},"platform":"linux","tester":"t1","prototype":"P-A","duration_s":60,
      "notes":"%1","scores":{"fun":7,"clarity":null,"difficulty":null,"pacing":null,"appeal":null,"would_replay":null},
      "custom_scores":[],"media":[%2],"telemetry":[]})").arg(notes, media).toUtf8();
  }

  void respond(QTcpSocket* s, int code, const QByteArray& body, const QByteArray& type = "application/json") {
    s->write("HTTP/1.1 " + QByteArray::number(code) + " X\r\nContent-Type: " + type +
             "\r\nContent-Length: " + QByteArray::number(body.size()) + "\r\nConnection: close\r\n\r\n" + body);
    s->disconnectFromHost();
  }

  void handle(QTcpSocket* s, QByteArray* buf) {
    const int end = buf->indexOf("\r\n\r\n");
    if (end < 0) return;
    const QList<QByteArray> lines = buf->left(end).split('\n');
    Seen r;
    const auto first = lines[0].trimmed().split(' ');
    r.method = first[0];
    r.path = first[1];
    for (int i = 1; i < lines.size(); ++i) {
      const int c = lines[i].indexOf(':');
      if (c > 0) r.headers[lines[i].left(c).trimmed().toLower()] = lines[i].mid(c + 1).trimmed();
    }
    const int len = r.headers.value("content-length", "0").toInt();
    if (buf->size() < end + 4 + len) return;
    r.body = buf->mid(end + 4, len);
    buf->clear();
    seen << r;
    if (fail_everything) return respond(s, 404, "Not Found", "text/plain");
    const QByteArray p = r.path;
    if (p.startsWith("/playtests/sessions?"))
      return respond(s, 200, R"({"sessions":[{"id":"0123456789abcdef0123456789abcdef","created_at":"2026-01-01T00:00:00Z","build":{"commit":"abc","version":"1"},"tester":"t1","prototype":"P-A","status":"draft","score_avg":7,"media_count":0,"telemetry_count":0}],"total":1})");
    if (p.startsWith("/playtests/compare"))
      return respond(s, 200, R"({"groups":[{"key":"1","sessions":1,"n":1,"mean":{"avg":7,"fun":7},"first_at":"2026-01-01"},{"key":"2","sessions":1,"n":1,"mean":{"avg":8,"fun":8},"first_at":"2026-02-01"}]})");
    if (p.startsWith("/playtests/telemetry/candidates"))
      return respond(s, 200, R"({"folder":"/x","runs":[{"path_name":"a.jsonl","run_id":"r","bytes":3,"mtime":1}]})");
    if (r.method == "PATCH" && p.endsWith("0123456789abcdef0123456789abcdef")) {
      notes = QJsonDocument::fromJson(r.body).object().value("notes").toString();
      return respond(s, 200, session_json());
    }
    if (r.method == "POST" && p.endsWith("/media")) {
      ++media_count;
      return respond(s, 201, R"({"id":"aaaaaaaaaaaa","kind":"image"})");
    }
    if (r.method == "POST" && p.endsWith("/telemetry"))
      return respond(s, 201, R"({"id":"bbbbbbbbbbbb"})");
    if (p.contains("/media/bbbbbbbbbbbb")) {
      // Written in 64 KiB chunks so the client sees several readyRead/progress events.
      const QByteArray v = video_payload();
      s->write("HTTP/1.1 200 OK\r\nContent-Type: video/mp4\r\nContent-Length: " +
               QByteArray::number(v.size()) + "\r\nConnection: close\r\n\r\n");
      for (int off = 0; off < v.size(); off += 65536) s->write(v.constData() + off, qMin(65536, v.size() - off));
      s->disconnectFromHost();
      return;
    }
    if (p.contains("/media/aaaaaaaaaaaa")) {
      QImage img(8, 8, QImage::Format_RGB32);
      img.fill(Qt::red);
      QByteArray png;
      QBuffer b(&png);
      b.open(QIODevice::WriteOnly);
      img.save(&b, "PNG");
      return respond(s, 200, png, "image/png");
    }
    if (r.method == "GET" && p.contains("/playtests/sessions/")) return respond(s, 200, session_json());
    respond(s, 404, R"({"error":"nope"})");
  }
};

int failures = 0;
void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
    ++failures;
  }
}
bool wait_for(const std::function<bool()>& cond, int ms = 5000) {
  QElapsedTimer t;
  t.start();
  while (!cond() && t.elapsed() < ms) QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
  return cond();
}
const Seen* find_seen(const MockServer& m, const char* method, const QByteArray& frag) {
  for (const auto& s : m.seen)
    if (s.method == method && s.path.contains(frag)) return &s;
  return nullptr;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  using namespace rp::dashboard::playtests;

  auto screen = create_playtests_screen();
  check(screen->descriptor().id == "playtests", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");
  auto* pt = dynamic_cast<PlaytestsScreen*>(screen.get())->playtests_widget();

  // Without an API client the screen must still construct and reload safely.
  pt->reload_list();

  QTemporaryDir data;
  MockServer mock;
  rp::dashboard::ApiClient api(std::filesystem::path(data.path().toStdString()));
  std::string err;
  check(api.set_base_url("http://127.0.0.1:" + std::to_string(mock.port()), &err), "base url");
  pt->set_api(&api);
  pt->show();

  pt->reload_list();
  check(wait_for([&] { return pt->row_count() == 1; }), "session list loads");

  pt->open_session("0123456789abcdef0123456789abcdef");
  check(wait_for([&] { return pt->current_id() == "0123456789abcdef0123456789abcdef"; }), "session opens");
  auto s = pt->collect_session();
  check(s.tester == "t1" && s.scores[0] && *s.scores[0] == 7 && !s.scores[1], "form populated");

  // Save with edited notes goes out as PATCH with the notes.
  QApplication::processEvents();
  pt->show_session(s);
  pt->save_session();
  check(wait_for([&] { return find_seen(mock, "PATCH", "0123456789abcdef0123456789abcdef") != nullptr; }),
        "PATCH sent");
  const auto* patch = find_seen(mock, "PATCH", "0123456789abcdef");
  check(patch && QJsonDocument::fromJson(patch->body).object().contains("custom_scores"), "patch body");

  // Upload: a valid PNG is accepted, a .gif and an oversize name are rejected client-side.
  QTemporaryDir files;
  const QString png = files.filePath("shot.png");
  QImage img(4, 4, QImage::Format_RGB32);
  img.fill(Qt::blue);
  img.save(png, "PNG");
  const QString gif = files.filePath("x.gif");
  { QFile gf(gif); if (!gf.open(QIODevice::WriteOnly)) ++failures; gf.write("GIF89a"); }
  auto* media = pt->media_panel();
  check(media->upload_files({gif}) == 0, "gif rejected client side");
  check(media->upload_files({png}) == 1, "png accepted");
  check(wait_for([&] { return find_seen(mock, "POST", "/media") != nullptr; }), "media POST sent");
  const auto* up = find_seen(mock, "POST", "/media");
  check(up && up->headers.value("x-file-name") == "shot.png", "X-File-Name header");
  check(up && up->body.startsWith("\x89PNG"), "raw png bytes sent");
  check(up && up->headers.value("content-type") == "application/octet-stream", "octet-stream");
  check(wait_for([&] { return media->item_count() == 1; }), "gallery refreshed after upload");

  // Video: streamed to a temp file in chunks (progress, empty raw_body), never a
  // whole-file QByteArray, and the file is deleted when the selection changes.
  {
    QTemporaryDir dl;
    auto* out = new QFile(dl.filePath("direct.bin"));
    check(out->open(QIODevice::WriteOnly), "open direct download file");
    int progress_calls = 0;
    qint64 last_got = 0;
    bool done = false, ok = false;
    qint64 body_size = -1;
    api.get_to_device("/playtests/sessions/0123456789abcdef0123456789abcdef/media/bbbbbbbbbbbb", out,
                      [&](qint64 got, qint64) { ++progress_calls; last_got = got; },
                      [&](const rp::dashboard::ApiResponse& r) {
                        ok = r.ok;
                        body_size = r.raw_body.size();
                        done = true;
                    });
    check(wait_for([&] { return done; }), "streamed download finished");
    check(ok && body_size == 0, "streamed response keeps no body in memory");
    check(progress_calls > 0 && last_got == MockServer::kVideoBytes, "download progress reported");
    QFile in(dl.filePath("direct.bin"));
    check(in.open(QIODevice::ReadOnly) && in.size() == MockServer::kVideoBytes &&
              in.readAll() == mock.video_payload(), "streamed file content matches");
  }
  // Exercise the playback handoff without sending synthetic bytes to a host media backend.
  QObject receiver;
  QStringList ready_files;
  check(QObject::disconnect(media, &MediaPanel::video_ready, media, nullptr),
        "replace local playback with the test receiver");
  QObject::connect(media, &MediaPanel::video_ready, &receiver, [&](const QString& path) {
    QFile downloaded(path);
    check(downloaded.open(QIODevice::ReadOnly) && downloaded.readAll() == mock.video_payload(),
          "playback receives the complete video");
    ready_files << path;
  });
  mock.with_video = true;
  pt->open_session("0123456789abcdef0123456789abcdef");
  check(wait_for([&] { return media->item_count() == 2; }), "gallery lists the video");
  media->select_index(1);
  check(wait_for([&] { return ready_files.size() == 1; }),
        "video file streamed into temp dir");
  const QString vfile = media->current_video_file();
  check(ready_files.value(0) == vfile, "first playback receives selected file");
  check(vfile.startsWith(media->temp_dir_path()), "video file lives in the panel temp dir");
  check(QFileInfo::exists(vfile), "video temp file exists while selected");
  check(find_seen(mock, "GET", "/media/bbbbbbbbbbbb") != nullptr, "video GET sent");
  media->select_index(0);
  check(!QFileInfo::exists(vfile) && media->current_video_file().isEmpty(), "temp video removed on reselect");
  media->select_index(1);
  check(wait_for([&] { return ready_files.size() == 2; }),
        "video re-streamed");
  const QString vfile2 = media->current_video_file();
  check(ready_files.value(1) == vfile2 && vfile2 != vfile, "reselection receives new file");
  media->clear();
  check(!QFileInfo::exists(vfile2), "temp video removed when session closes");
  mock.with_video = false;

  // Telemetry: import newest uses {"auto":true}; candidates list loads.
  pt->telemetry_panel()->import_newest();
  check(wait_for([&] { return find_seen(mock, "POST", "/telemetry") != nullptr; }), "telemetry POST");
  const auto* tp = find_seen(mock, "POST", "/telemetry");
  check(tp && QJsonDocument::fromJson(tp->body).object().value("auto").toBool(), "auto import body");
  pt->telemetry_panel()->refresh_candidates();
  check(wait_for([&] { return find_seen(mock, "GET", "/telemetry/candidates") != nullptr; }), "candidates GET");

  // Compare view renders points.
  pt->compare_view()->reload();
  check(wait_for([&] { return pt->compare_view()->chart()->points().size() == 2; }), "compare chart points");
  pt->compare_view()->grab();  // exercises paintEvent

  // Degrades gracefully when the server answers an error.
  mock.fail_everything = true;
  pt->reload_list();
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < 300) QCoreApplication::processEvents();
  check(pt->isVisible(), "still alive after server errors");

  if (failures == 0) std::cout << "playtests_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
