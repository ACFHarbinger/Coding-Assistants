#include "gallery_screen.hpp"

#include <QApplication>
#include <cassert>
#include <clocale>
#include "dashboard/testutil/isolated_settings.hpp"

using namespace rp::dashboard::gallery;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    GalleryWidget w;
    w.set_base_url("http://127.0.0.1:1");
    w.apply_listing_json(R"({
      "path": "pack_01",
      "dirs": ["sub", "PRIVATE"],
      "images": [{"name": "img_10.png"}, {"name": "img_2.png"}],
      "truncated": false
    })");
    assert(w.browser().dirs().size() == 1);
    assert(w.browser().visible_images().size() == 2);
    assert(w.browser().visible_images()[0].name == "img_2.png");
    return 0;
}
