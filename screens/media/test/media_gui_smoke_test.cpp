#include "media_screen.hpp"

#include <QApplication>
#include <cassert>
#include <clocale>
#include "dashboard/testutil/isolated_settings.hpp"

using namespace rp::dashboard::media;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    MediaWidget w;
    w.set_base_url("http://127.0.0.1:1");
    w.apply_roots_json(R"({"roots":[{"id":"concepts","present":true},{"id":"clips","present":true}]})");
    w.apply_unreviewed_json(R"({"counts":{"concepts":2,"clips":0}})");
    w.apply_listing_json(R"({
      "root":"concepts",
      "path":"hero",
      "dirs":["v2"],
      "files":[
        {"name":"pose_1.png","kind":"image","size":1024,"mtime":10,"seen":false,"reviewed":false},
        {"name":"pose_2.png","kind":"image","size":2048,"mtime":20,"seen":true,"reviewed":true}
      ],
      "truncated":false
    })");
    assert(w.listing().dirs.size() == 1);
    assert(w.visible_files().size() == 2);
    return 0;
}
